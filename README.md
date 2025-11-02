**Enterprise Data Quality (EDQ) Automation System**



A fully automated Data Quality \& Company Scoring System integrating PostgreSQL, Power BI, and Python (PyQt5 UI) — designed to detect anomalies, manage data quality workflows, and compute company-level performance scores dynamically.



**Overview**



The EDQ Automation System provides an end-to-end solution for managing and visualizing company-level data quality and scoring:



* Database Layer (PostgreSQL) – Core tables for company data, anomalies, scores, and history tracking.
* Automation Layer (Python) – PyQt5-based desktop app with real-time update triggers, anomaly correction UI, and scheduled recalculations.
* Visualization Layer (Power BI) – Interactive dashboards:



&nbsp;	- 📊 DQ Overview (Anomaly trends, reviewed vs. pending)

&nbsp;	- 📈 Company Scoring Dashboard (Profitability, ESG, Digital Maturity, Trust)



**Scoring Model**



| Score Type           | Formula / Basis                                       | Normalized (0–100) |

| -------------------- | ----------------------------------------------------- | ------------------ |

| \*\*Profitability\*\*    | Profit or Loss ÷ Yearly Revenue                       | ✅                  |

| \*\*ESG Score\*\*        | Average of Environmental, Social, Governance          | ✅                  |

| \*\*Digital Maturity\*\* | Average of AI Adoption \& Digital Transformation Index | ✅                  |

| \*\*Trust Index\*\*      | 0.4×Profitability + 0.3×ESG + 0.3×Digital Maturity    | ✅                  |





All scores are clamped between 0–100 using COALESCE defaults.





**Repository Structure**



**EDQ/**

**│**

**├── main.py                        # Entry point (UI launcher)**

**├── Enterprise\_Data\_Quality\_EDQ\_Automation\_System.md  # Detailed documentation**

**├── Dataflow\_Details.md            # Dataflow and DAX mapping documentation**

**├── synthetic\_companies.csv        # Sample dataset (dummy data for demo)**

**│**

**├── resources/**

**│   ├── dashboard.pbix             # Power BI dashboard (2 pages)**

**│   ├── export.py, analytics.py, ... # App logic scripts**

**│   ├── assets/                    # Icons, UI assets**

**│**

**└── README.md                      # Overview document (this file)**





**Dataset**

* **Name: synthetic\_companies.csv**
* **Type: Dummy data (synthetic \& anonymized).**
* **Purpose: Demonstrate data ingestion and scoring automation.**



**⚠️ This dataset is not real — created solely for demonstration and testing.**





**Dashboards**



**DQ Overview Dashboard:**

Tracks anomaly trends, review progress, and rule-based issues.



**Company Scoring Dashboard:**

Displays normalized scores, rankings, radar views, and trust indicators.







**Tech Stack**

**Database:** PostgreSQL

**Backend / Logic:** Python (PyQt5, psycopg2)

**Visualization:** Power BI

**Automation:** SQL triggers, pgAgent / CRON

**Version Control:** Git + GitHub



**Contributors**

**Author:** Prashanth K

**GitHub:** https://github.com/PrashanthK09



**References**

* For automation logic: see **Enterprise Data Quality (EDQ) Automation System.md.**
* For DAX and Power BI layer: see **DataFlow\_Details\_(README).**
* For data structure examples: see **synthetic\_companies.csv**
