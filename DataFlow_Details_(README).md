**#  Data Flow Details (README)**



**## Overview**



This document explains the \*\*end-to-end data flow\*\* of the \*\*Enterprise Data Quality (EDQ) Automation System\*\*, including database architecture, triggers, automation logic, and UI-level interactions.  



The purpose of this system is to ensure every company’s dataset passes through an \*\*automated cycle\*\* of:

1\. Ingestion  

2\. Validation  

3\. Anomaly detection  

4\. Correction  

5\. Scoring  

6\. Visualization in Power BI  



---



\## **System Components**



| Layer | Description |

|-------|--------------|

| \*\*Database\*\* | PostgreSQL (`companydb`) containing all core tables, triggers, and functions. |

| \*\*Automation \& UI\*\* | Python + PyQt5 GUI for data loading, anomaly correction, and update management. |

| \*\*Visualization\*\* | Power BI reports for scoring dashboards and data quality tracking. |



---



\## **Core Database Tables**



| Table | Purpose |

|--------|----------|

| \*\*company\_data\*\* | Stores master company records. This is the \*single source of truth\*. |

| \*\*company\_data\_history\*\* | Tracks every insert/update to company\_data using trigger-based audit logging. |

| \*\*dq\_anomalies\_staging\*\* | Temporary layer for analysts to review and propose corrections to anomalies. |

| \*\*dq\_anomalies\*\* | Holds validated anomalies ready to apply to the main data. |

| \*\*company\_scores\*\* | Stores normalized score metrics (Profitability, ESG, Digital Maturity, Trust). |



--------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------



**## Trigger \& Function Logic**



1. **History Tracking Trigger:**

&nbsp;	Every change to `company\_data` (INSERT or UPDATE) is logged automatically into `company\_data\_history`.



```sql

CREATE OR REPLACE FUNCTION log\_company\_data\_history()

RETURNS TRIGGER AS $$

BEGIN

&nbsp;   INSERT INTO company\_data\_history

&nbsp;   SELECT NEW.\*, NOW() AS history\_timestamp;

&nbsp;   RETURN NEW;

END;

$$ LANGUAGE plpgsql;



CREATE TRIGGER trg\_company\_data\_history

AFTER INSERT OR UPDATE ON company\_data

FOR EACH ROW

EXECUTE FUNCTION log\_company\_data\_history();





**---**



**2. Score Calculation Function**

**Whenever company data changes, scores in company\_scores are recalculated using a normalized 0–100 scale.**



CREATE OR REPLACE FUNCTION update\_company\_scores()

RETURNS VOID AS $$

BEGIN

&nbsp;   INSERT INTO company\_scores (company\_id, profitability, esg, digital\_maturity, trust)

&nbsp;   SELECT

&nbsp;       c.company\_id,

&nbsp;       LEAST(GREATEST(COALESCE((c.profit\_or\_loss\_millionusd / NULLIF(c.revenue\_yearly\_millionusd, 0)) \* 100, 0), 0), 100) AS profitability,

&nbsp;       LEAST(GREATEST(COALESCE((c.esg\_environmental\_score + c.esg\_social\_score + c.esg\_governance\_score)/3, 0), 0), 100) AS esg,

&nbsp;       LEAST(GREATEST(COALESCE((c.ai\_adoption\_index + c.digital\_transformation\_score)/2, 0), 0), 100) AS digital\_maturity,

&nbsp;       LEAST(GREATEST(

&nbsp;           0.4 \* COALESCE((c.profit\_or\_loss\_millionusd / NULLIF(c.revenue\_yearly\_millionusd, 0)) \* 100, 0)

&nbsp;           + 0.3 \* COALESCE((c.esg\_environmental\_score + c.esg\_social\_score + c.esg\_governance\_score)/3, 0)

&nbsp;           + 0.3 \* COALESCE((c.ai\_adoption\_index + c.digital\_transformation\_score)/2, 0),

&nbsp;       0), 100) AS trust

&nbsp;   FROM company\_data c

&nbsp;   ON CONFLICT (company\_id)

&nbsp;   DO UPDATE SET

&nbsp;       profitability = EXCLUDED.profitability,

&nbsp;       esg = EXCLUDED.esg,

&nbsp;       digital\_maturity = EXCLUDED.digital\_maturity,

&nbsp;       trust = EXCLUDED.trust;

END;

$$ LANGUAGE plpgsql;



 **- Trigger**

CREATE TRIGGER trg\_update\_company\_scores

AFTER INSERT OR UPDATE ON company\_data

FOR EACH ROW

EXECUTE FUNCTION update\_company\_scores();



--------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------



**Data Movement Overview**

1.  **Staging → DQ Anomalies**



When data is reviewed and marked as completed in dq\_anomalies\_staging, it is automatically synced into dq\_anomalies using the Update Utility (Python automation).



**Key SQL used:**



SELECT dq\_id, column\_name, correct\_value, error\_type, comments,

&nbsp;      reviewed\_date, completed, last\_moved\_at

FROM dq\_anomalies\_staging

WHERE completed IN ('1', 'true', 'yes', 'done')

&nbsp; AND (

&nbsp;       last\_moved\_at IS NULL OR 

&nbsp;       (TO\_TIMESTAMP(NULLIF(reviewed\_date, ''), 'YYYY-MM-DD HH24:MI:SS') > last\_moved\_at)

&nbsp;     );





&nbsp;- **Then each matching record updates its counterpart in dq\_anomalies:**



UPDATE dq\_anomalies

SET column\_name = %s,

&nbsp;   error\_type = %s,

&nbsp;   comments = %s,

&nbsp;   reviewed\_date = %s,

&nbsp;   completed = %s

WHERE dq\_id = %s;





&nbsp;- **After update, the staging record is stamped with:**



UPDATE dq\_anomalies\_staging SET last\_moved\_at = NOW() WHERE dq\_id = %s;





**2. DQ Anomalies → Company Data**



**Once anomalies are verified, they are synced into company\_data.**

**Logic:** Only completed = '1' rows are considered.



The update only applies if the field exists in the main table and hasn’t been moved since the last review.



Key SQL:



SELECT dq\_id, unique\_ref, column\_name, reviewed\_date, last\_moved\_at

FROM dq\_anomalies

WHERE completed = '1'

&nbsp; AND (

&nbsp;       last\_moved\_at IS NULL OR

&nbsp;       (TO\_TIMESTAMP(NULLIF(reviewed\_date, ''), 'YYYY-MM-DD HH24:MI:SS') > last\_moved\_at)

&nbsp;     );





&nbsp;- **For each matching record:**



UPDATE company\_data

SET column\_name = %s,

&nbsp;   updated\_at = %s

WHERE unique\_ref = %s;





&nbsp;- **and mark completion:**



UPDATE dq\_anomalies SET last\_moved\_at = NOW() WHERE dq\_id = %s;





--------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------



**Python Automation Layer**



The Python Automation Layer (implemented using PyQt5) acts as the bridge between the database and the end user. It provides a clean, GUI-based interface that controls the movement of reviewed data from one table to another without requiring direct SQL execution by the analyst.



User Interface

The application provides two key buttons:



| Button                                              | Action                                                                 | Data Flow |

| --------------------------------------------------- | ---------------------------------------------------------------------- | --------- |

| \*\*Update Correct Value (Staging → Anomalies)\*\*      | Transfers reviewed data from `dq\_anomalies\_staging` to `dq\_anomalies`. | Step 1    |

| \*\*Update to Main Table (Anomalies → Company Data)\*\* | Pushes validated anomaly corrections into `company\_data`.              | Step 2    |





Each button triggers a background threaded worker (QThread) to avoid UI freezing and show progress updates in real time.



------

**Internal Flow Logic:** Here’s what happens internally when each action is triggered:

**Step 1: Update Correct Value (Staging → Anomalies)**



1. The system connects to the PostgreSQL database using psycopg2.
2. It verifies that both tables dq\_anomalies\_staging and dq\_anomalies contain a timestamp column last\_moved\_at. If not, it adds one automatically.
3. It queries all completed staging rows (completed = '1' or 'true' or 'done') that have not yet been transferred, based on reviewed\_date and last\_moved\_at.
4. For each eligible record:
   	- The corresponding anomaly record is updated in dq\_anomalies.
   	- Fields like error\_type, comments, reviewed\_date, and completed are updated.
   	- The staging record’s last\_moved\_at is stamped with NOW() to prevent reprocessing.
5. Progress is shown in the PyQt5 progress bar (QProgressBar).
6. Once all rows are processed, the user sees a popup message (QMessageBox.information) confirming the count of successfully synced records.





**Step 2: Update to Main Table (Anomalies → Company Data)**



1. The system again connects to PostgreSQL.
2. It fetches all anomalies marked as completed (completed = '1') where the correction date is newer than the last update (reviewed\_date > last\_moved\_at).
3. For each record:
   	It validates that the column\_name exists in the company\_data table (checked against a defined whitelist of valid columns).
   	It retrieves the corrected value from dq\_anomalies.
   	It updates the corresponding record in company\_data using the unique\_ref as a key.
   	It updates the updated\_at column to reflect the new change time.
   	It stamps the processed anomaly record with last\_moved\_at = NOW() to avoid re-running it.
4. Progress is continuously shown in the progress bar until completion.
5. On completion, a message confirms the total count of company data records updated.





**Persistence Tracking**



A lightweight file named last\_run.txt is used locally to store the timestamp of the last run.

If the file exists, the script uses that timestamp to determine if any new reviews occurred after the last update, optimizing execution time.



**Thread Management**

* The updates run inside a background QThread (UpdateWorker class), ensuring the UI remains responsive.
* Real-time progress updates are emitted using the progress signal.
* Message dialogs (success/error) are sent through the message signal back to the main window (UpdateDialog).





**Safety \& Consistency**



* All updates occur in transactional mode, meaning each SQL update is committed separately to preserve atomicity.
* Missing columns are added dynamically before processing (self-healing schema handling).
* Invalid columns are skipped gracefully with console logs (no runtime errors).
* UI feedback ensures the user knows exactly what was updated or skipped.



**In Summary**



This automation layer ensures that:

* Analysts only interact with a simple GUI — no SQL commands are typed manually.
* Every correction is tracked, timestamped, and propagated systematically.
* The database remains synchronized across staging, anomaly, and master layers — all in real time.
* Any future automation (e.g., scheduled updates) can reuse this same code logic without modification.
