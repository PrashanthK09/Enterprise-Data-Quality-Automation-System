**Enterprise Data Quality (EDQ) Automation System**



Author: Prashanth K

Stack: PostgreSQL 17 · Python (PyQt5, psycopg2) · Power BI

Purpose: End-to-end automation for company-level data quality — anomaly detection, correction workflows, versioned history, normalized company scoring (Profitability / ESG / Digital Maturity / Trust), and interactive Power BI visualizations.







Table of contents



1. Overview
2. Architecture \& Data Flow
3. PostgreSQL: Tables, Triggers \& Functions
4. Python Automation Layer (PyQt5 UI + Update Utility)
5. Power BI Layer — Model \& Measures (Extracted)
6. How to run locally
7. Repository structure \& recommendations
8. Next steps / Roadmap





1\. Overview



* This project orchestrates a production-capable Data Quality (DQ) pipeline with these capabilities:
* Centralized master table company\_data holding financial, ESG, and digital metrics.
* Row-level history tracking (company\_data\_history) for auditability.
* Automated anomaly detection workflows (dq\_anomalies\_staging → dq\_anomalies) and a human-review process.
* Score computation (Profitability, ESG, Digital Maturity, Trust) stored in company\_scores, automatically recalculated via triggers.
* A PyQt5 desktop utility and dashboard for analysts to review anomalies and push corrections through a safe, audited process.
* A Power BI reporting layer with two primary dashboards: DQ Overview (anomaly monitoring) and Company Scoring Dashboard (scores, rankings, trends).





2\. Architecture \& Data Flow



&nbsp;         \[Analyst UI (PyQt5 Dashboard) - main.py]

&nbsp;               │                ▲

&nbsp;               ▼                │

&nbsp;        \[Update Utility / check.py / update.py]   ← Analyst actions

&nbsp;               │

&nbsp;               ▼

&nbsp;      PostgreSQL (companydb)

&nbsp;      ├─ company\_data (master)

&nbsp;      ├─ company\_data\_history (audit)

&nbsp;      ├─ dq\_anomalies\_staging (proposed corrections)

&nbsp;      ├─ dq\_anomalies (validated anomalies)

&nbsp;      └─ company\_scores (normalized KPIs)

&nbsp;               │

&nbsp;               ▼

&nbsp;          Power BI (DirectQuery / Views)

&nbsp;          ├─ DQ Overview Dashboard

&nbsp;          └─ Company Scoring Dashboard







Flow summary:



1. Raw or updated company records live in company\_data.
2. Triggers log versions in company\_data\_history.
3. Automated DQ checks populate dq\_anomalies\_staging.
4. Analysts review and mark rows as completed; the Update Utility syncs dq\_anomalies\_staging → dq\_anomalies.
5. Once anomalies are validated, the Update Utility applies corrections to company\_data using unique\_ref.
6. update\_company\_scores() trigger recalculates the values in company scores.
7. Power BI consumes company\_scores and dq\_anomalies for reporting.







3\. PostgreSQL: Tables, Triggers \& Functions

Core tables (short form)



* company\_data — Master table with company\_id, company\_name, financials, ESG scores, digital scores, metadata, unique\_ref, created\_at, updated\_at, etc. (many fields are text in your current table).
* company\_data\_history — Archive copy of prior rows plus moved\_at and archived\_at.
* dq\_anomalies\_staging — User-proposed corrections waiting review.
* dq\_anomalies — Validated anomalies ready to be applied to master table.
* company\_scores — Numeric normalized metrics used for visualization.



Note: I provided CREATE TABLE outputs for company\_data, company\_data\_history, and company\_scores — these are included verbatim in the sql/ directory of the repo.





Key triggers \& functions (you provided — included with comments)

update\_company\_scores() (trigger function)



Recalculates company\_scores for a company whenever company\_data changes.



Important parts of the function (condensed \& explained):



-- Deletes any existing score row for the company and inserts recalculated values

DELETE FROM company\_scores WHERE company\_id = NEW.company\_id;



INSERT INTO company\_scores (

&nbsp;   company\_id, company\_name, country, registered\_on,

&nbsp;   profitability\_score, esg\_score, digital\_maturity\_score, trust\_score

)

SELECT c.company\_id, c.company\_name, c.country, c.registered\_on,



&nbsp; -- Profitability: normalized to 0–100 safely (uses COALESCE and NULLIF)

&nbsp; ROUND(LEAST(100, GREATEST(0,

&nbsp;     100 \* ((COALESCE(NULLIF(TRIM(c.profit\_or\_loss\_millionusd),'')::numeric,0)

&nbsp;         / NULLIF(COALESCE(NULLIF(TRIM(c.revenue\_yearly\_millionusd),'')::numeric,0),0)

&nbsp;     ) + 1) / 2)

&nbsp; ),2) AS profitability\_score,



&nbsp; -- ESG: average of 3 ESG component scores

&nbsp; ROUND(LEAST(100, GREATEST(0,

&nbsp;     (COALESCE(NULLIF(TRIM(c.esg\_environmental\_score),'')::numeric,0)

&nbsp;     + COALESCE(NULLIF(TRIM(c.esg\_social\_score),'')::numeric,0)

&nbsp;     + COALESCE(NULLIF(TRIM(c.esg\_governance\_score),'')::numeric,0)) / 3)

&nbsp; ),2) AS esg\_score,



&nbsp; -- Digital maturity: avg(ai\_adoption\_index, digital\_transformation\_score)

&nbsp; ROUND(LEAST(100, GREATEST(0,

&nbsp;     (COALESCE(NULLIF(TRIM(c.ai\_adoption\_index),'')::numeric,0)

&nbsp;     + COALESCE(NULLIF(TRIM(c.digital\_transformation\_score),'')::numeric,0)) / 2)

&nbsp; ),2) AS digital\_maturity\_score,



&nbsp; -- Trust composite score (weighted): 0.4 \* Profitability + 0.3 \* ESG + 0.3 \* Digital Maturity

&nbsp; ROUND(LEAST(100, GREATEST(0,

&nbsp;     0.4 \* (100 \* ((COALESCE(NULLIF(TRIM(c.profit\_or\_loss\_millionusd),'')::numeric,0)

&nbsp;         / NULLIF(COALESCE(NULLIF(TRIM(c.revenue\_yearly\_millionusd),'')::numeric,0),0)

&nbsp;     ) + 1) / 2)

&nbsp;     + 0.3 \* ((COALESCE(NULLIF(TRIM(c.esg\_environmental\_score),'')::numeric,0)

&nbsp;         + COALESCE(NULLIF(TRIM(c.esg\_social\_score),'')::numeric,0)

&nbsp;         + COALESCE(NULLIF(TRIM(c.esg\_governance\_score),'')::numeric,0)) / 3)

&nbsp;     + 0.3 \* ((COALESCE(NULLIF(TRIM(c.ai\_adoption\_index),'')::numeric,0)

&nbsp;         + COALESCE(NULLIF(TRIM(c.digital\_transformation\_score),'')::numeric,0)) / 2)

&nbsp; )),2) AS trust\_score



FROM company\_data c

WHERE c.company\_id = NEW.company\_id;





--- Trigger:



CREATE TRIGGER trg\_update\_company\_scores

AFTER INSERT OR UPDATE ON company\_data

FOR EACH ROW

EXECUTE FUNCTION update\_company\_scores();





move\_old\_row\_to\_history() (trigger function): Stores the old row into company\_data\_history before updates, only if the meaningful content changed (hashes compared). moved\_at and archived\_at are set to NOW().

(Full function present in your DB and included in sql/functions.sql.)



assign\_global\_unique\_ref() / assign\_unique\_ref\_company\_data() (trigger functions): Auto-populates unique\_ref fields when missing using nextval('global\_unique\_ref\_seq'), ensuring globally unique traceable IDs for records across tables.



trg\_update\_sector() (trigger function): Keeps sector synced in company\_scores when company\_data updates. Handles numeric sector values by mapping them to 'NA' if necessary.





4\. Python Automation Layer (PyQt5 UI + Update Utility)



Purpose:-

The Python layer provides:



* A PyQt5 dashboard (main.py) that analysts use to view, filter, and mark anomalies for review.
* A small utility (UpdateUtility.py — code you provided) that performs two safe actions:

&nbsp;	1. Staging → DQ Anomalies: moves completed, reviewed corrections from dq\_anomalies\_staging into dq\_anomalies.

&nbsp;	2. DQ Anomalies → Company Data: applies validated corrections from dq\_anomalies to company\_data using unique\_ref.



What happens when a button is clicked (under-the-hood)



Both buttons spawn a background QThread (UpdateWorker) to keep the UI responsive. Worker steps:



A. Update Correct Value (Staging → Anomalies) (action\_type "update\_correct")



* Ensure last\_moved\_at column exists on dq\_anomalies\_staging and dq\_anomalies. If missing, add ALTER TABLE ... ADD COLUMN last\_moved\_at TIMESTAMP NULL.
* Query staging rows where completed is true and reviewed\_date is newer than last\_moved\_at.
* For each row:

&nbsp;	1. Update the corresponding dq\_anomalies row with correct\_value, error\_type, comments, reviewed\_date, completed.

&nbsp;	2. Stamp the staging row: UPDATE dq\_anomalies\_staging SET last\_moved\_at = NOW() WHERE dq\_id = %s;.

&nbsp;	3. Emit progress events to the UI progress bar.



* Save last run time locally (last\_run.txt) for fast skip on subsequent runs.



B. Update to Main Table (Anomalies → Company Data) (action\_type "update\_main")



1. Query dq\_anomalies rows where completed='1' and reviewed\_date is newer than last\_moved\_at.
2. Validate column\_name is within a whitelist of allowed columns (valid\_company\_columns).
3. Pull corrected value from dq\_anomalies, then:

&nbsp;	UPDATE company\_data

&nbsp;	SET {column\_name} = %s, updated\_at = %s

&nbsp;	WHERE unique\_ref = %s;

4\. Stamp dq\_anomalies with last\_moved\_at = NOW() to prevent reprocessing.

5\. Emit progress and show completion message.





Safety \& design choices

* Column whitelist prevents SQL injection and invalid updates.
* Per-row commits ensure partial progress is saved even if a later row fails (you can alter this to use large transactions if desired).
* last\_moved\_at prevents duplicate processing.
* unique\_ref is used to ensure updates never rely on mutable primary keys.





5\. Power BI Layer — Model \& Measures (extracted)



Table: company\_data — Measures



* Total\_Companies

&nbsp;	DISTINCTCOUNT(company\_data\[Company\_ID])

&nbsp;	Counts unique companies.



* Total\_Anomaly\_Companies

&nbsp;	CALCULATE(DISTINCTCOUNT(company\_data\[Company\_ID]), company\_data\[Anomaly\_Flag] = 1)

&nbsp;	Counts unique companies that have at least one anomaly flagged.



* Anomaly\_Rate\_Pct

&nbsp;	DIVIDE(\[Total\_Anomaly\_Companies], \[Total\_Companies], 0) \* 100

&nbsp;	Percent of companies with anomalies.



* DQ\_Avg

&nbsp;	Aggregate quality indicator — average of chosen DQ measures (exact DAX available if needed).



* Avg\_Trust\_Score

&nbsp;	Average of Trust scores across companies.



* Avg\_Quality\_Score

&nbsp;	Composite/average quality metric (calc details in model).



* Anomalies\_Sector

&nbsp;	Measure to compute anomalies grouped by sector (used by visuals).



* Rank\_Quality

&nbsp;	Ranking ordinal based on DQ or quality score.



* Rank\_Anomalies

&nbsp;	Ranking based on anomalies count or severity.



* Anomalies\_Over\_Time

&nbsp;	Time-based trend of anomalies (used in the trend visual).





**Table: company\_scores — Measures**



* Average ESG

&nbsp;	AVERAGEX(company\_scores, company\_scores\[esg\_score])

&nbsp;	Average of per-company ESG score.



* Average Trust

&nbsp;	AVERAGEX(company\_scores, company\_scores\[trust\_score])

&nbsp;	Average Trust across companies.



* Average Profitability

&nbsp;	AVERAGEX(company\_scores, company\_scores\[profitability\_score])

&nbsp;	Average Profitability across companies.



* Average Digital

&nbsp;	AVERAGEX(company\_scores, company\_scores\[digital\_maturity\_score])

&nbsp;	Average digital maturity score.



* Target Trust

&nbsp;	A metric representing target or threshold for Trust score used in gauge visuals.



* Overall Average Score

&nbsp;	AVERAGEX(company\_scores, (company\_scores\[profitability\_score]\*0.6 + company\_scores\[trust\_score]\*0.4))

&nbsp;	A composite used for some ranking visuals (weights shown in DAX).



* Financial Stability

&nbsp;	Calculated metric for financial stability (custom DAX).



* Sustainability Index

&nbsp;	AVERAGEX(company\_scores, company\_scores\[esg\_score])

&nbsp;	Another name for ESG aggregated index used in visuals.



* Total Companies

&nbsp;	DISTINCTCOUNT(company\_scores\[company\_id])

&nbsp;	Total company count in score table.



**Other Tables**



* LocalDateTable\_... — Date/calendar helper table used for time intelligence.
* Anomaly\_Rank\_Table — Helper table for ranking visuals.
* Other small helper tables — used for slicers and UI improvements.



**How these map to visuals (summary)**



**DQ Overview Dashboard**



Cards: Total\_Anomalies, Total\_Companies, % Reviewed (= Anomaly\_Rate\_Pct), High/Medium/Low Severity measures



* Pie / Donut: Anomalies by Severity (High/Medium/Low)
* Map: Anomalies by Country (aggregated measure by country)
* Bar charts: Top 10 Companies by Anomalies (uses Rank\_Anomalies)
* Trend: Anomalies Trend Over Time (uses Anomalies\_Over\_Time)



Company Scoring Dashboard



* KPI cards: Average ESG, Average Trust, Average Profitability
* Gauge: Trust Score (uses Avg\_Trust\_Score / Target Trust)
* Bar chart: Trust Score by Company (top N via sorting)
* Treemap: Company Distribution by Sector
* Table: Overall Data shows top rows from company\_scores with profitability, esg, digital maturity, trust
* slicers: Country, Sectors, Review Status, and a date range slider.



**6. How to run locally**





1. Clone repo



git clone https://github.com/<your-username>/EDQ\_Automation\_System.git

cd EDQ\_Automation\_System





2\. Create / activate venv



python -m venv venv

\# Windows:

venv\\Scripts\\activate

\# macOS / Linux:

source venv/bin/activate





3\. Install dependencies

* pip install -r requirements.txt
* Key packages: PyQt5, psycopg2-binary, pandas (if used), etc.



4\. Database config

&nbsp;	Edit resources/configuration.py (or db.py) with connection:

&nbsp;	DB\_CONFIG = {

&nbsp;	  "dbname": "companydb",

&nbsp;	  "user": "postgres",

&nbsp;	  "password": "Asd@123",

&nbsp;	  "host": "localhost",

&nbsp;	  "port": 5432

&nbsp;	}

* Run SQL scripts in sql/ to create tables, functions, triggers, and seq (global\_unique\_ref\_seq).



**5. Start app**

&nbsp;	python - main.py





6\. Power BI

* Open the .pbix file in the powerbi/ folder (if included) or connect to companydb using DirectQuery/Import as your workflow requires.
* If using DirectQuery, refresh visuals to pick up the latest company\_scores and dq\_anomalies.







7\. Repository structure \& recommendations



EDQ\_Automation\_System/

├── main.py

├── resources/

│   ├── analytics.py

│   ├── check.py

│   ├── db.py

│   ├── configuration.py

│   ├── export.py

│   ├── fetch.py

│   ├── refresh.py

│   ├── update.py

│   ├── column.py

│   └── assets/

├── powerbi/

│   ├── DQ\_Overview.pbix

│   └── Company\_Scoring.pbix

├── sql/

│   ├── tables.sql

│   ├── functions.sql

│   ├── triggers.sql

│   └── seed\_data.sql

├── docs/

│   ├── DataFlow\_Details\_(README).md

│   └── PowerBI\_Documentation.md  # optional: extracted measures + mapping

├── requirements.txt

├── .gitignore

└── README.md



Important: Do not commit your virtual environment (VNUV / venv). Add the following .gitignore entries:



venv/

VNUV/

.venv/

\_\_pycache\_\_/

\*.pyc

\*.pyo

\*.pyd

.env

.DS\_Store



