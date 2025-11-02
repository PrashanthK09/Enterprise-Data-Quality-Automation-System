#!/usr/bin/env python3
"""
dq_anomaly_detector_fixed.py

Corrected full anomaly detection + insertion script.
Key fixes vs prior version:
 - Uses db_config.get_db_connection() if available (fall back to embedded settings).
 - Checks EVERY column present in company_data (dynamic), not only a fixed list.
 - Extensive/expanded legal-ending regex for company names (avoids false positives like SA, LLC, PLC, S.A., GmbH, etc.).
 - All numeric checks use safe conversion (safe_float). Non-numeric values get flagged as Invalid/Missing.
 - If a column has a dedicated checker it runs that; otherwise a blank check is performed (produces an anomaly).
 - Generates dq_id sequence properly and expands width beyond 5 digits as needed.
 - IMPORTANT: does NOT modify or insert values into `error_type`, `comments`, or `reviewed_date` columns.
   those columns are left as NULL in the INSERT (per your request).
 - `completed` is set to 0 for every inserted anomaly.
 - Copies `as_on`, `created_at`, `updated_at` straight from company_data (no new timestamps).
 - Each failing rule creates a separate alert/row.
 - Value inserted in `value_found` is the raw value from company_data (may be None / blank).
 - At the end prints only a success summary line.

Save and run this file from the same folder as your project (where db_config.py exists, if you use it).
"""

import os
import re
import math
from datetime import datetime, date

# Try to use your db config if present; otherwise fallback to built-in config.
try:
    from db_config import get_db_connection
except Exception:
    import psycopg2
    def get_db_connection():
        return psycopg2.connect(
            host="localhost",
            port="5432",
            database="companydb",
            user="postgres",
            password="Asd@123"
        )

# Optional pycountry for robust country validation
try:
    import pycountry
    def country_is_valid(name):
        if name is None or str(name).strip() == "":
            return False
        try:
            pycountry.countries.lookup(str(name))
            return True
        except Exception:
            return False
except Exception:
    # fallback light check
    COMMON_COUNTRIES = {"india","united states","usa","united kingdom","uk","germany","france","singapore","china","japan","australia"}
    def country_is_valid(name):
        if name is None or str(name).strip() == "":
            return False
        return str(name).strip().lower() in COMMON_COUNTRIES

# -------------------------
# Helpers
# -------------------------
def _is_blank(v):
    return v is None or (isinstance(v, str) and v.strip() == "")

def safe_float(v):
    """Return float if convertible; return None for blank or non-numeric values."""
    if v is None:
        return None
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        return float(v)
    s = str(v).strip()
    if s == "" or s.lower() in ("null","none","nan","n/a"):
        return None
    try:
        return float(s.replace(",",""))
    except Exception:
        return None

def safe_int(v):
    f = safe_float(v)
    return None if f is None else int(f)

def make_dq_id(n):
    """Create DQ id with expandable width: minimum 5 digits, expands as n grows."""
    width = max(5, len(str(n)))
    return f"DQ{str(n).zfill(width)}"

def as_text(v):
    return None if v is None else str(v)

# Expanded legal endings regex to avoid false positives; includes many international suffixes.
LEGAL_ENDINGS_RE = re.compile(
    r'\b('
    r'ltd|limited|plc|inc|corp|corporation|llc|gmbh|sarl|bv|nv|ag|spa|oy|ab|as|pte|pty|pte ltd|pty ltd|pte limited|private|'
    r'spa|s\.a\.|sa|srl|s\.r\.l\.|co|co\.|co\.ltd|limited liability company'
    r')\b', re.I
)

# -------------------------
# Column-specific check functions
# Each returns: None or (error_type_string, rule_description_string)
# Note: we DO NOT write to `error_type` column in DB (user requested to leave error_type untouched).
#       We'll therefore not set it in the INSERT; instead we keep it NULL.
#       The returned "error_type" value here is used only to label the rule_description text.
# -------------------------
def check_company_id(v):
    if _is_blank(v):
        return ("Missing", "Company_ID missing")
    s = str(v).strip()
    # enforce CD + at least 5 digits (expandable)
    if not re.match(r"^CD\d{5,}$", s):
        return ("Invalid", "Company_ID must start with 'CD' followed by at least 5 digits (e.g. CD00001)")
    return None

def check_company_name(v):
    if _is_blank(v):
        return ("Missing", "Company_Name missing")
    s = str(v).strip()
    if not LEGAL_ENDINGS_RE.search(s):
        return ("Invalid", "Company_Name missing legal ending (e.g. Ltd, Limited, PLC, Inc, LLC, GmbH, SA, Sarl, NV, BV, AG, SPA, PTE, PTY)")
    return None

def check_country(v):
    if _is_blank(v):
        return ("Missing", "Country missing")
    if not country_is_valid(v):
        return ("Invalid", f"Country not recognized: {v}")
    return None

def check_registered_on(v):
    if _is_blank(v):
        return ("Missing", "Registered_On missing")
    s = str(v).strip()
    # Accept multiple common formats
    for fmt in ("%d-%m-%Y","%Y-%m-%d","%d/%m/%Y","%d.%m.%Y"):
        try:
            d = datetime.strptime(s, fmt).date()
            if d > date.today():
                return ("Invalid", "Registered_On date is in the future")
            if d.year == 0:
                return ("Invalid", "Registered_On year is invalid (0000)")
            return None
        except Exception:
            continue
    return ("Invalid", "Registered_On invalid format (expected DD-MM-YYYY or YYYY-MM-DD)")

VALID_SECTORS = {'telecom','finance','manufacturing','mining','utilities','energy','healthcare','technology','retail','transport'}
def check_sector(v):
    if _is_blank(v):
        return ("Missing", "Sector missing")
    s = str(v).strip().lower()
    if s.isnumeric():
        return ("Invalid", "Sector value appears numeric")
    if s not in VALID_SECTORS:
        return ("Invalid", f"Sector unknown/invalid: {v}")
    return None

VALID_OWN = {'other','private','public','state owned','state-owned','state','government','self-owned','joint venture'}
def check_ownership_type(v):
    if _is_blank(v):
        return ("Missing", "Ownership_Type missing")
    s = str(v).strip().lower()
    if s not in VALID_OWN:
        return ("Invalid", f"Ownership_Type not in allowed list: {v}")
    return None

COUNTRY_PHONE_LEN = {'india':10, 'singapore':8, 'germany':11, 'usa':10, 'united states':10, 'uk':10}
def check_phone_number(v, country=None):
    if _is_blank(v):
        return ("Missing", "Phone_Number missing")
    s = str(v).strip()
    digits = re.sub(r'\D', '', s)
    if digits == "":
        return ("Invalid", "Phone_Number contains no digits")
    if len(digits) < 7 or len(digits) > 15:
        return ("Invalid", f"Phone_Number length suspicious: {s}")
    if country:
        exp = COUNTRY_PHONE_LEN.get(str(country).strip().lower())
        if exp and len(digits) != exp:
            return ("Invalid", f"Phone length {len(digits)} != expected {exp} for {country}")
    return None

EMAIL_RE = re.compile(r'^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$')
def check_email(v):
    if _is_blank(v):
        return ("Missing", "Email missing")
    s = str(v).strip()
    if " " in s:
        return ("Invalid", "Email contains spaces")
    if not EMAIL_RE.match(s):
        return ("Invalid", f"Email invalid format: {s}")
    return None

def check_employees(v):
    f = safe_float(v)
    if f is None:
        return ("Missing", "Employees missing or non-numeric")
    if f < 0:
        return ("Invalid", "Employees cannot be negative")
    if f > 1e8:
        return ("OutOfRange", "Employees improbably large (>100,000,000)")
    return None

def check_revenue_quarterly(v):
    f = safe_float(v)
    if f is None:
        return ("Missing", "Revenue_Quarterly_MillionUSD missing or invalid")
    if abs(f) > 1e7:
        return ("OutOfRange", "Revenue_Quarterly_MillionUSD implausibly large (>10 million MUSD)")
    return None

def check_revenue_yearly(v):
    f = safe_float(v)
    if f is None:
        return ("Missing", "Revenue_Yearly_MillionUSD missing or invalid")
    if f < 0:
        return ("Invalid", "Revenue_Yearly_MillionUSD cannot be negative")
    if f > 5e6:
        return ("OutOfRange", "Revenue_Yearly_MillionUSD suspiciously large")
    return None

def check_profit_or_loss(v, related_yearly=None):
    f = safe_float(v)
    if f is None:
        return ("Missing", "Profit_or_Loss_MillionUSD missing or invalid")
    if abs(f) > 5e6:
        return ("OutOfRange", "Profit_or_Loss_MillionUSD exceeds expected magnitude")
    if related_yearly is not None and safe_float(related_yearly) is not None:
        if abs(f) > safe_float(related_yearly) * 2:
            return ("OutOfRange", "Profit/Loss magnitude exceeds 2x yearly revenue")
    return None

def check_assets(v):
    f = safe_float(v)
    if f is None:
        return ("Missing", "Assets_MillionUSD missing or invalid")
    if f < 0:
        return ("Invalid", "Assets_MillionUSD cannot be negative")
    return None

def check_liabilities(v):
    f = safe_float(v)
    if f is None:
        return ("Missing", "Liabilities_MillionUSD missing or invalid")
    if f < 0:
        return ("Invalid", "Liabilities_MillionUSD cannot be negative")
    return None

def check_market_cap(v):
    f = safe_float(v)
    if f is None:
        return ("Missing", "Market_Cap_MillionUSD missing or invalid")
    if f < 0:
        return ("Invalid", "Market_Cap_MillionUSD cannot be negative")
    return None

def check_debt(v, related_assets=None):
    f = safe_float(v)
    if f is None:
        return ("Missing", "Debt_MillionUSD missing or invalid")
    if f < 0:
        return ("Invalid", "Debt_MillionUSD cannot be negative")
    if related_assets is not None and safe_float(related_assets) is not None:
        if f > safe_float(related_assets) * 2:
            return ("OutOfRange", "Debt exceeds 2x assets")
    return None

def check_rnd_expense(v, related_yearly=None):
    f = safe_float(v)
    if f is None:
        return ("Missing", "RnD_Expense_MillionUSD missing or invalid")
    if f < 0:
        return ("Invalid", "RnD_Expense_MillionUSD cannot be negative")
    if related_yearly is not None and safe_float(related_yearly) is not None:
        if f > safe_float(related_yearly) * 0.5:
            return ("OutOfRange", "R&D expense exceeds 50% of yearly revenue")
    return None

def check_ebitda(v, related_yearly=None):
    f = safe_float(v)
    if f is None:
        return ("Missing", "EBITDA_MillionUSD missing or invalid")
    if related_yearly is not None and safe_float(related_yearly) is not None:
        if abs(f) > safe_float(related_yearly):
            return ("OutOfRange", "EBITDA magnitude exceeds yearly revenue")
    return None

def check_esg_generic(v, label):
    f = safe_float(v)
    if f is None:
        return ("Missing", f"{label} missing or invalid")
    if f < 0 or f > 100:
        return ("OutOfRange", f"{label} must be between 0 and 100")
    return None

def check_carbon_emissions(v):
    f = safe_float(v)
    if f is None:
        return ("Missing", "Carbon_Emissions_tCO2e missing or invalid")
    if f < 0:
        return ("Invalid", "Carbon_Emissions_tCO2e cannot be negative")
    return None

def check_water_usage(v):
    f = safe_float(v)
    if f is None:
        return ("Missing", "Water_Usage_m3 missing or invalid")
    if f < 0:
        return ("Invalid", "Water_Usage_m3 cannot be negative")
    return None

def check_waste_generated(v):
    f = safe_float(v)
    if f is None:
        return ("Missing", "Waste_Generated_tons missing or invalid")
    if f < 0:
        return ("Invalid", "Waste_Generated_tons cannot be negative")
    return None

def check_renewable_energy(v):
    f = safe_float(v)
    if f is None:
        return ("Missing", "Renewable_Energy_pct missing or invalid")
    if f < 0 or f > 100:
        return ("OutOfRange", "Renewable_Energy_pct must be between 0 and 100")
    return None

def check_employee_satisfaction(v):
    f = safe_float(v)
    if f is None:
        return ("Missing", "Employee_Satisfaction missing or invalid")
    if f < 0 or f > 100:
        return ("OutOfRange", "Employee_Satisfaction must be between 0 and 100")
    return None

def check_diversity_index(v):
    f = safe_float(v)
    if f is None:
        return ("Missing", "Diversity_Index missing or invalid")
    # treat as 0-100
    if f < 0 or f > 100:
        return ("OutOfRange", "Diversity_Index must be between 0 and 100")
    return None

def check_corruption_cases(v):
    f = safe_float(v)
    if f is None:
        return ("Missing", "Corruption_Cases missing or invalid")
    if f < 0 or f > 100:
        return ("OutOfRange", "Corruption_Cases should be 0-100")
    return None

def check_whistleblower_cases(v):
    f = safe_float(v)
    if f is None:
        return ("Missing", "Whistleblower_Cases missing or invalid")
    if f < 0 or f > 100:
        return ("OutOfRange", "Whistleblower_Cases should be 0-100")
    return None

def check_supplychain_audits(v):
    f = safe_float(v)
    if f is None:
        return ("Missing", "SupplyChain_Audits missing or invalid")
    if f < 0 or f > 100:
        return ("OutOfRange", "SupplyChain_Audits should be 0-100")
    return None

def check_money_positive_with_threshold(v, label, threshold=1e8):
    f = safe_float(v)
    if f is None:
        return ("Missing", f"{label} missing or invalid")
    if f < 0:
        return ("Invalid", f"{label} cannot be negative")
    if f > threshold:
        return ("OutOfRange", f"{label} suspiciously large (>{threshold})")
    return None

def check_tax_compliance_status(v):
    if _is_blank(v):
        return ("Missing", "Tax_Compliance_Status missing")
    s = str(v).strip().lower()
    if s not in ("compliant","non-compliant","unknown"):
        return ("Invalid", "Tax_Compliance_Status must be one of compliant/non-compliant/unknown")
    return None

VALID_SEVERITY = {"low","medium","high"}
def check_severity_level(v):
    if _is_blank(v):
        return ("Missing", "Severity_Level missing")
    s = str(v).strip().lower()
    if s not in VALID_SEVERITY:
        return ("Invalid", "Severity_Level must be one of Low/Medium/High")
    return None

VALID_AGE_LEVELS = {"5-10 years", "20+ years", "<5 years", "10-20 years"}
def derive_age_level_from_registered_on(reg):
    if _is_blank(reg): return None
    for fmt in ("%d-%m-%Y","%Y-%m-%d","%d/%m/%Y","%d.%m.%Y"):
        try:
            d = datetime.strptime(str(reg).strip(), fmt).date()
            yrs = (date.today() - d).days / 365.25
            if yrs < 5:
                return "<5 years"
            if 5 <= yrs < 10:
                return "5-10 years"
            if 10 <= yrs < 20:
                return "10-20 years"
            return "20+ years"
        except Exception:
            continue
    return None

def check_age_level(v, registered_on_val):
    if _is_blank(v):
        return ("Missing", "Age_Level missing")
    s = str(v).strip()
    if s not in VALID_AGE_LEVELS:
        return ("Invalid", f"Age_Level invalid: {v}")
    derived = derive_age_level_from_registered_on(registered_on_val)
    if derived and derived != s:
        return ("Invalid", f"Age_Level inconsistent with Registered_On (derived='{derived}')")
    return None

def check_cybersecurity_score(v):
    return check_esg_generic(v, "Cybersecurity_Score")

def check_ai_adoption_index(v):
    return check_esg_generic(v, "AI_Adoption_Index")

def check_green_bond_issuance_millionusd(v):
    f = safe_float(v)
    if f is None:
        return ("Missing", "Green_Bond_Issuance_MillionUSD missing or invalid")
    if f < 0:
        return ("Invalid", "Green_Bond_Issuance_MillionUSD cannot be negative")
    if f > 1e6:
        return ("OutOfRange", "Green_Bond_Issuance_MillionUSD suspiciously large")
    return None

def check_supplychain_emissions_tco2e(v):
    f = safe_float(v)
    if f is None:
        return ("Missing", "SupplyChain_Emissions_tCO2e missing or invalid")
    if f < 0:
        return ("Invalid", "SupplyChain_Emissions_tCO2e cannot be negative")
    return None

def check_climate_risk_score(v):
    return check_esg_generic(v, "Climate_Risk_Score")

def check_digital_transformation_score(v):
    return check_esg_generic(v, "Digital_Transformation_Score")

def check_ethical_compliance_score(v):
    return check_esg_generic(v, "Ethical_Compliance_Score")

# -------------------------
# Mapping of column names to checkers (these are the 46 columns you provided)
# For checkers that need extra context (registered_on, revenue_yearly, assets) we will pass those in special logic.
# -------------------------
COLUMN_CHECKS = {
    "company_id": check_company_id,
    "company_name": check_company_name,
    "country": check_country,
    "registered_on": check_registered_on,
    "sector": check_sector,
    "ownership_type": check_ownership_type,
    "phone_number": check_phone_number,           # will be called with country param
    "email": check_email,
    "employees": check_employees,
    "revenue_quarterly_millionusd": check_revenue_quarterly,
    "revenue_yearly_millionusd": check_revenue_yearly,
    "profit_or_loss_millionusd": check_profit_or_loss,  # called with yearly revenue
    "assets_millionusd": check_assets,
    "liabilities_millionusd": check_liabilities,
    "market_cap_millionusd": check_market_cap,
    "debt_millionusd": check_debt,                     # called with assets
    "rnd_expense_millionusd": check_rnd_expense,       # called with yearly revenue
    "ebitda_millionusd": check_ebitda,                 # called with yearly revenue
    "esg_environmental_score": lambda v: check_esg_generic(v, "ESG_Environmental_Score"),
    "esg_social_score": lambda v: check_esg_generic(v, "ESG_Social_Score"),
    "esg_governance_score": lambda v: check_esg_generic(v, "ESG_Governance_Score"),
    "carbon_emissions_tco2e": check_carbon_emissions,
    "water_usage_m3": check_water_usage,
    "waste_generated_tons": check_waste_generated,
    "renewable_energy_pct": check_renewable_energy,
    "employee_satisfaction": check_employee_satisfaction,
    "diversity_index": check_diversity_index,
    "data_privacy_score": lambda v: check_esg_generic(v, "Data_Privacy_Score"),
    "innovation_score": lambda v: check_esg_generic(v, "Innovation_Score"),
    "board_independence_score": lambda v: check_esg_generic(v, "Board_Independence_Score"),
    "audit_quality_score": lambda v: check_esg_generic(v, "Audit_Quality_Score"),
    "corruption_cases": check_corruption_cases,
    "whistleblower_cases": check_whistleblower_cases,
    "supplychain_audits": check_supplychain_audits,
    "lobbying_expenses_usd": lambda v: check_money_positive_with_threshold(v, "Lobbying_Expenses_USD", threshold=1e8),
    "philanthropy_usd": lambda v: check_money_positive_with_threshold(v, "Philanthropy_USD", threshold=1e8),
    "tax_compliance_status": check_tax_compliance_status,
    "severity_level": check_severity_level,
    "age_level": check_age_level,   # special: will be called with registered_on
    "cybersecurity_score": check_cybersecurity_score,
    "ai_adoption_index": check_ai_adoption_index,
    "green_bond_issuance_millionusd": check_green_bond_issuance_millionusd,
    "supplychain_emissions_tco2e": check_supplychain_emissions_tco2e,
    "climate_risk_score": check_climate_risk_score,
    "digital_transformation_score": check_digital_transformation_score,
    "ethical_compliance_score": check_ethical_compliance_score
}

# -------------------------
# Main runner
# -------------------------
def run():
    conn = get_db_connection()
    cur = conn.cursor()

    # fetch company_data rows and columns dynamically
    cur.execute("SELECT * FROM company_data;")
    rows = cur.fetchall()
    cols = [d[0] for d in cur.description]

    # determine starting dq counter from existing table
    cur.execute("SELECT MAX(dq_id) FROM dq_anomalies;")
    row = cur.fetchone()
    max_dq = row[0] if row else None
    if max_dq:
        try:
            dq_counter = int(str(max_dq).replace("DQ",""))
        except Exception:
            dq_counter = 0
    else:
        dq_counter = 0

    inserted = 0

    # For each company row, run checks for each column
    for r in rows:
        row_dict = dict(zip(cols, r))

        # convenience values for context
        country = row_dict.get("country")
        registered_on = row_dict.get("registered_on")
        yearly_rev = row_dict.get("revenue_yearly_millionusd")
        assets_val = row_dict.get("assets_millionusd")

        # iterate the expected company columns (46) — but we will also loop any extra columns present
        # build set of columns to validate: use the keys we defined in COLUMN_CHECKS plus any other columns present in row_dict
        # but we will preserve the original schema insertion payload by using all company_data columns when inserting.
        all_columns_to_check = list(COLUMN_CHECKS.keys())
        # ensure we only check columns actually present in DB
        all_columns_to_check = [c for c in all_columns_to_check if c in row_dict]

        # also check any remaining columns in the row that we don't have dedicated checks for (blank check)
        remaining_cols = [c for c in row_dict.keys() if c not in all_columns_to_check and c not in ("as_on","created_at","updated_at")]

        # first run dedicated checks
        for col in all_columns_to_check:
            checker = COLUMN_CHECKS.get(col)
            value = row_dict.get(col)

            # call checker with extra context where needed
            if col == "phone_number":
                res = checker(value, country)
            elif col == "profit_or_loss_millionusd":
                res = checker(value, yearly_rev)
            elif col == "debt_millionusd":
                res = checker(value, assets_val)
            elif col == "rnd_expense_millionusd":
                res = checker(value, yearly_rev)
            elif col == "ebitda_millionusd":
                res = checker(value, yearly_rev)
            elif col == "age_level":
                res = checker(value, registered_on)
            else:
                res = checker(value)

            if res is not None:
                # res is (label, rule_desc) — we will use rule_desc, but NOT write label into error_type column per your request.
                _, rule_desc = res
                # generate dq id and insert
                dq_counter += 1
                dq_id = make_dq_id(dq_counter)

                # Compose insert: keep error_type, comments, reviewed_date as NULL (do not touch)
                insert_sql = """
                    INSERT INTO dq_anomalies (
                        dq_id, company_id, company_name, country, registered_on, sector, ownership_type,
                        phone_number, email, employees, revenue_quarterly_millionusd, revenue_yearly_millionusd,
                        profit_or_loss_millionusd, assets_millionusd, liabilities_millionusd, market_cap_millionusd,
                        debt_millionusd, rnd_expense_millionusd, ebitda_millionusd,
                        esg_environmental_score, esg_social_score, esg_governance_score,
                        carbon_emissions_tco2e, water_usage_m3, waste_generated_tons,
                        renewable_energy_pct, employee_satisfaction, diversity_index,
                        data_privacy_score, innovation_score, board_independence_score,
                        audit_quality_score, corruption_cases, whistleblower_cases, supplychain_audits,
                        lobbying_expenses_usd, philanthropy_usd, tax_compliance_status, severity_level,
                        age_level, cybersecurity_score, ai_adoption_index, green_bond_issuance_millionusd,
                        supplychain_emissions_tco2e, climate_risk_score, digital_transformation_score,
                        ethical_compliance_score, as_on, created_at, updated_at,
                        error_type, comments, reviewed_date, completed, rule_description, column_name, value_found
                    ) VALUES (
                        %(dq_id)s, %(company_id)s, %(company_name)s, %(country)s, %(registered_on)s, %(sector)s, %(ownership_type)s,
                        %(phone_number)s, %(email)s, %(employees)s, %(revenue_quarterly_millionusd)s, %(revenue_yearly_millionusd)s,
                        %(profit_or_loss_millionusd)s, %(assets_millionusd)s, %(liabilities_millionusd)s, %(market_cap_millionusd)s,
                        %(debt_millionusd)s, %(rnd_expense_millionusd)s, %(ebitda_millionusd)s,
                        %(esg_environmental_score)s, %(esg_social_score)s, %(esg_governance_score)s,
                        %(carbon_emissions_tco2e)s, %(water_usage_m3)s, %(waste_generated_tons)s,
                        %(renewable_energy_pct)s, %(employee_satisfaction)s, %(diversity_index)s,
                        %(data_privacy_score)s, %(innovation_score)s, %(board_independence_score)s,
                        %(audit_quality_score)s, %(corruption_cases)s, %(whistleblower_cases)s, %(supplychain_audits)s,
                        %(lobbying_expenses_usd)s, %(philanthropy_usd)s, %(tax_compliance_status)s, %(severity_level)s,
                        %(age_level)s, %(cybersecurity_score)s, %(ai_adoption_index)s, %(green_bond_issuance_millionusd)s,
                        %(supplychain_emissions_tco2e)s, %(climate_risk_score)s, %(digital_transformation_score)s,
                        %(ethical_compliance_score)s, %(as_on)s, %(created_at)s, %(updated_at)s,
                        NULL, NULL, NULL, 0, %(rule_description)s, %(column_name)s, %(value_found)s
                    )
                """
                # prepare payload from row_dict for all expected fields; missing keys will be None
                payload = {k: row_dict.get(k) for k in [
                    "company_id","company_name","country","registered_on","sector","ownership_type",
                    "phone_number","email","employees","revenue_quarterly_millionusd","revenue_yearly_millionusd",
                    "profit_or_loss_millionusd","assets_millionusd","liabilities_millionusd","market_cap_millionusd",
                    "debt_millionusd","rnd_expense_millionusd","ebitda_millionusd",
                    "esg_environmental_score","esg_social_score","esg_governance_score",
                    "carbon_emissions_tco2e","water_usage_m3","waste_generated_tons",
                    "renewable_energy_pct","employee_satisfaction","diversity_index",
                    "data_privacy_score","innovation_score","board_independence_score",
                    "audit_quality_score","corruption_cases","whistleblower_cases","supplychain_audits",
                    "lobbying_expenses_usd","philanthropy_usd","tax_compliance_status","severity_level",
                    "age_level","cybersecurity_score","ai_adoption_index","green_bond_issuance_millionusd",
                    "supplychain_emissions_tco2e","climate_risk_score","digital_transformation_score",
                    "ethical_compliance_score","as_on","created_at","updated_at"
                ]}
                payload.update({
                    "dq_id": dq_id,
                    "rule_description": rule_desc,
                    "column_name": col,
                    "value_found": row_dict.get(col)
                })
                cur.execute(insert_sql, payload)
                inserted += 1

        # now run blank-checks for additional columns present in row that we didn't have dedicated checks for
        for col in remaining_cols:
            val = row_dict.get(col)
            if _is_blank(val):
                dq_counter += 1
                dq_id = make_dq_id(dq_counter)
                rule_desc = f"{col} missing"
                insert_sql = """
                    INSERT INTO dq_anomalies (
                        dq_id, company_id, company_name, country, registered_on, sector, ownership_type,
                        phone_number, email, employees, revenue_quarterly_millionusd, revenue_yearly_millionusd,
                        profit_or_loss_millionusd, assets_millionusd, liabilities_millionusd, market_cap_millionusd,
                        debt_millionusd, rnd_expense_millionusd, ebitda_millionusd,
                        esg_environmental_score, esg_social_score, esg_governance_score,
                        carbon_emissions_tco2e, water_usage_m3, waste_generated_tons,
                        renewable_energy_pct, employee_satisfaction, diversity_index,
                        data_privacy_score, innovation_score, board_independence_score,
                        audit_quality_score, corruption_cases, whistleblower_cases, supplychain_audits,
                        lobbying_expenses_usd, philanthropy_usd, tax_compliance_status, severity_level,
                        age_level, cybersecurity_score, ai_adoption_index, green_bond_issuance_millionusd,
                        supplychain_emissions_tco2e, climate_risk_score, digital_transformation_score,
                        ethical_compliance_score, as_on, created_at, updated_at,
                        error_type, comments, reviewed_date, completed, rule_description, column_name, value_found
                    ) VALUES (
                        %(dq_id)s, %(company_id)s, %(company_name)s, %(country)s, %(registered_on)s, %(sector)s, %(ownership_type)s,
                        %(phone_number)s, %(email)s, %(employees)s, %(revenue_quarterly_millionusd)s, %(revenue_yearly_millionusd)s,
                        %(profit_or_loss_millionusd)s, %(assets_millionusd)s, %(liabilities_millionusd)s, %(market_cap_millionusd)s,
                        %(debt_millionusd)s, %(rnd_expense_millionusd)s, %(ebitda_millionusd)s,
                        %(esg_environmental_score)s, %(esg_social_score)s, %(esg_governance_score)s,
                        %(carbon_emissions_tco2e)s, %(water_usage_m3)s, %(waste_generated_tons)s,
                        %(renewable_energy_pct)s, %(employee_satisfaction)s, %(diversity_index)s,
                        %(data_privacy_score)s, %(innovation_score)s, %(board_independence_score)s,
                        %(audit_quality_score)s, %(corruption_cases)s, %(whistleblower_cases)s, %(supplychain_audits)s,
                        %(lobbying_expenses_usd)s, %(philanthropy_usd)s, %(tax_compliance_status)s, %(severity_level)s,
                        %(age_level)s, %(cybersecurity_score)s, %(ai_adoption_index)s, %(green_bond_issuance_millionusd)s,
                        %(supplychain_emissions_tco2e)s, %(climate_risk_score)s, %(digital_transformation_score)s,
                        %(ethical_compliance_score)s, %(as_on)s, %(created_at)s, %(updated_at)s,
                        NULL, NULL, NULL, 0, %(rule_description)s, %(column_name)s, %(value_found)s
                    )
                """
                payload = {k: row_dict.get(k) for k in [
                    "company_id","company_name","country","registered_on","sector","ownership_type",
                    "phone_number","email","employees","revenue_quarterly_millionusd","revenue_yearly_millionusd",
                    "profit_or_loss_millionusd","assets_millionusd","liabilities_millionusd","market_cap_millionusd",
                    "debt_millionusd","rnd_expense_millionusd","ebitda_millionusd",
                    "esg_environmental_score","esg_social_score","esg_governance_score",
                    "carbon_emissions_tco2e","water_usage_m3","waste_generated_tons",
                    "renewable_energy_pct","employee_satisfaction","diversity_index",
                    "data_privacy_score","innovation_score","board_independence_score",
                    "audit_quality_score","corruption_cases","whistleblower_cases","supplychain_audits",
                    "lobbying_expenses_usd","philanthropy_usd","tax_compliance_status","severity_level",
                    "age_level","cybersecurity_score","ai_adoption_index","green_bond_issuance_millionusd",
                    "supplychain_emissions_tco2e","climate_risk_score","digital_transformation_score",
                    "ethical_compliance_score","as_on","created_at","updated_at"
                ]}
                payload.update({
                    "dq_id": dq_id,
                    "rule_description": rule_desc,
                    "column_name": col,
                    "value_found": row_dict.get(col)
                })
                cur.execute(insert_sql, payload)
                inserted += 1

    conn.commit()
    cur.close()
    conn.close()

    print(f"✅ DQ anomaly detection completed successfully. {inserted} anomalies inserted.")

if __name__ == "__main__":
    run()
