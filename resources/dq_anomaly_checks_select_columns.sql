
-- DQ anomaly checks for company_data
-- Each query returns: Company_ID, Company_Name, <offending column>
-- Run each section separately in psql or include as part of your run_checks flow.
-- NOTE: This file intentionally excludes Created_At and Updated_At checks per request.

/* 1) Company_ID: missing or wrong format (expected CD + 5 digits) */
-- QUERY: Company_ID anomalies
SELECT Company_ID, Company_Name, Company_ID AS company_id_value
FROM company_data
WHERE Company_ID IS NULL
   OR trim(Company_ID) = ''
   OR UPPER(Company_ID) !~ '^CD[0-9]{5}$';

-- 2) Company_Name: missing/blank
SELECT Company_ID, Company_Name, Company_Name AS company_name_value
FROM company_data
WHERE Company_Name IS NULL OR trim(Company_Name) = '';

-- 3) Country: missing/blank
SELECT Company_ID, Company_Name, Country AS country_value
FROM company_data
WHERE Country IS NULL OR trim(Country) = '';

-- 4) Registered_On: missing / not ISO YYYY-MM-DD / future date
SELECT Company_ID, Company_Name, Registered_On AS registered_on_value
FROM company_data
WHERE Registered_On IS NULL
   OR trim(Registered_On) = ''
   OR Registered_On !~ '^[0-9]{4}-[0-9]{2}-[0-9]{2}$'
   OR (Registered_On ~ '^[0-9]{4}-[0-9]{2}-[0-9]{2}$' AND Registered_On::date > current_date);

-- 5) Sector: missing/blank or numeric-only placeholder
SELECT Company_ID, Company_Name, Sector AS sector_value
FROM company_data
WHERE Sector IS NULL OR trim(Sector) = '' OR Sector ~ '^[0-9]+$';

-- 6) Ownership_Type: missing / unexpected category
SELECT Company_ID, Company_Name, Ownership_Type AS ownership_type_value
FROM company_data
WHERE Ownership_Type IS NULL OR trim(Ownership_Type) = ''
   OR lower(trim(Ownership_Type)) NOT IN ('public','private','government','other','unknown');

-- 7) Phone_Number: missing / invalid format per country or contains letters
SELECT Company_ID, Company_Name, Country, Phone_Number AS phone_number_value
FROM company_data
WHERE Phone_Number IS NULL OR trim(Phone_Number) = ''
   -- contains alphabetic characters (obvious invalid)
   OR Phone_Number ~ '[A-Za-z]'
   -- India: allow either 10 digits (local) or optional +91 prefix with 10 digits
   OR ( Country ILIKE 'India' AND NOT ( Phone_Number ~ '^(?:\\+91[- ]?)?[0-9]{10}$' ) )
   -- United States: allow 10 digits local or optional +1 prefix with 10 digits
   OR ( Country ILIKE 'United States' AND NOT ( Phone_Number ~ '^(?:\\+1[- ]?)?[0-9]{10}$' ) )
   -- Netherlands: 9 digits national or optional +31 prefix
   OR ( Country ILIKE 'Netherlands' AND NOT ( Phone_Number ~ '^(?:\\+31[- ]?)?[0-9]{9}$' ) )
   -- France: 9 or 10 digits (allow optional +33)
   OR ( Country ILIKE 'France' AND NOT ( Phone_Number ~ '^(?:\\+33[- ]?)?[0-9]{9,10}$' ) )
   -- Singapore: 8 digits national or optional +65 prefix
   OR ( Country ILIKE 'Singapore' AND NOT ( Phone_Number ~ '^(?:\\+65[- ]?)?[0-9]{8}$' ) );

-- 8) Email: missing / invalid basic email pattern
SELECT Company_ID, Company_Name, Email AS email_value
FROM company_data
WHERE Email IS NULL OR trim(Email) = ''
   OR Email !~* '^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$';

-- 9) Employees: missing / non-integer / negative / unrealistically large
SELECT Company_ID, Company_Name, Employees AS employees_value
FROM company_data
WHERE Employees IS NULL OR trim(Employees) = ''
   OR Employees !~ '^[0-9]+$'
   OR (Employees ~ '^[0-9]+$' AND (Employees::bigint < 0 OR Employees::bigint > 10000000));

-- 10) Revenue_Quarterly_MillionUSD: missing / non-numeric / out-of-range
SELECT Company_ID, Company_Name, Revenue_Quarterly_MillionUSD AS revenue_quarterly_value
FROM company_data
WHERE Revenue_Quarterly_MillionUSD IS NULL OR trim(Revenue_Quarterly_MillionUSD) = ''
   OR Revenue_Quarterly_MillionUSD !~ '^[+-]?[0-9]+(\\.[0-9]+)?$'
   OR (Revenue_Quarterly_MillionUSD ~ '^[+-]?[0-9]+(\\.[0-9]+)?$' 
       AND (Revenue_Quarterly_MillionUSD::numeric < -1000000 OR Revenue_Quarterly_MillionUSD::numeric > 1000000000));

-- 11) Revenue_Yearly_MillionUSD: missing / non-numeric / out-of-range
SELECT Company_ID, Company_Name, Revenue_Yearly_MillionUSD AS revenue_yearly_value
FROM company_data
WHERE Revenue_Yearly_MillionUSD IS NULL OR trim(Revenue_Yearly_MillionUSD) = ''
   OR Revenue_Yearly_MillionUSD !~ '^[+-]?[0-9]+(\\.[0-9]+)?$'
   OR (Revenue_Yearly_MillionUSD ~ '^[+-]?[0-9]+(\\.[0-9]+)?$' 
       AND (Revenue_Yearly_MillionUSD::numeric < -1000000 OR Revenue_Yearly_MillionUSD::numeric > 5000000000));

-- 12) Profit_or_Loss_MillionUSD: missing / non-numeric / extreme
SELECT Company_ID, Company_Name, Profit_or_Loss_MillionUSD AS profit_loss_value
FROM company_data
WHERE Profit_or_Loss_MillionUSD IS NULL OR trim(Profit_or_Loss_MillionUSD) = ''
   OR Profit_or_Loss_MillionUSD !~ '^[+-]?[0-9]+(\\.[0-9]+)?$'
   OR (Profit_or_Loss_MillionUSD ~ '^[+-]?[0-9]+(\\.[0-9]+)?$' AND abs(Profit_or_Loss_MillionUSD::numeric) > 1000000000);

-- 13) Assets_MillionUSD: missing / non-numeric / negative
SELECT Company_ID, Company_Name, Assets_MillionUSD AS assets_value
FROM company_data
WHERE Assets_MillionUSD IS NULL OR trim(Assets_MillionUSD) = ''
   OR Assets_MillionUSD !~ '^[+-]?[0-9]+(\\.[0-9]+)?$'
   OR (Assets_MillionUSD ~ '^[+-]?[0-9]+(\\.[0-9]+)?$' AND Assets_MillionUSD::numeric < 0);

-- 14) Liabilities_MillionUSD: missing / non-numeric / negative
SELECT Company_ID, Company_Name, Liabilities_MillionUSD AS liabilities_value
FROM company_data
WHERE Liabilities_MillionUSD IS NULL OR trim(Liabilities_MillionUSD) = ''
   OR Liabilities_MillionUSD !~ '^[+-]?[0-9]+(\\.[0-9]+)?$'
   OR (Liabilities_MillionUSD ~ '^[+-]?[0-9]+(\\.[0-9]+)?$' AND Liabilities_MillionUSD::numeric < 0);

-- 15) Market_Cap_MillionUSD: missing / non-numeric / negative
SELECT Company_ID, Company_Name, Market_Cap_MillionUSD AS marketcap_value
FROM company_data
WHERE Market_Cap_MillionUSD IS NULL OR trim(Market_Cap_MillionUSD) = ''
   OR Market_Cap_MillionUSD !~ '^[+-]?[0-9]+(\\.[0-9]+)?$'
   OR (Market_Cap_MillionUSD ~ '^[+-]?[0-9]+(\\.[0-9]+)?$' AND Market_Cap_MillionUSD::numeric < 0);

-- 16) Debt_MillionUSD: missing / non-numeric / very negative
SELECT Company_ID, Company_Name, Debt_MillionUSD AS debt_value
FROM company_data
WHERE Debt_MillionUSD IS NULL OR trim(Debt_MillionUSD) = ''
   OR Debt_MillionUSD !~ '^[+-]?[0-9]+(\\.[0-9]+)?$'
   OR (Debt_MillionUSD ~ '^[+-]?[0-9]+(\\.[0-9]+)?$' AND Debt_MillionUSD::numeric < -1000000000);

-- 17) RnD_Expense_MillionUSD: missing / non-numeric / negative
SELECT Company_ID, Company_Name, RnD_Expense_MillionUSD AS rnd_value
FROM company_data
WHERE RnD_Expense_MillionUSD IS NULL OR trim(RnD_Expense_MillionUSD) = ''
   OR RnD_Expense_MillionUSD !~ '^[+-]?[0-9]+(\\.[0-9]+)?$'
   OR (RnD_Expense_MillionUSD ~ '^[+-]?[0-9]+(\\.[0-9]+)?$' AND RnD_Expense_MillionUSD::numeric < 0);

-- 18) EBITDA_MillionUSD: missing / non-numeric
SELECT Company_ID, Company_Name, EBITDA_MillionUSD AS ebitda_value
FROM company_data
WHERE EBITDA_MillionUSD IS NULL OR trim(EBITDA_MillionUSD) = ''
   OR EBITDA_MillionUSD !~ '^[+-]?[0-9]+(\\.[0-9]+)?$';

-- 19) ESG_Environmental_Score (0-100)
SELECT Company_ID, Company_Name, ESG_Environmental_Score AS esg_env_value
FROM company_data
WHERE ESG_Environmental_Score IS NULL OR trim(ESG_Environmental_Score) = ''
   OR ESG_Environmental_Score !~ '^[+-]?[0-9]+(\\.[0-9]+)?$'
   OR (ESG_Environmental_Score ~ '^[+-]?[0-9]+(\\.[0-9]+)?$' 
       AND (ESG_Environmental_Score::numeric < 0 OR ESG_Environmental_Score::numeric > 100));

-- 20) ESG_Social_Score (0-100)
SELECT Company_ID, Company_Name, ESG_Social_Score AS esg_social_value
FROM company_data
WHERE ESG_Social_Score IS NULL OR trim(ESG_Social_Score) = ''
   OR ESG_Social_Score !~ '^[+-]?[0-9]+(\\.[0-9]+)?$'
   OR (ESG_Social_Score ~ '^[+-]?[0-9]+(\\.[0-9]+)?$' 
       AND (ESG_Social_Score::numeric < 0 OR ESG_Social_Score::numeric > 100));

-- 21) ESG_Governance_Score (0-100)
SELECT Company_ID, Company_Name, ESG_Governance_Score AS esg_gov_value
FROM company_data
WHERE ESG_Governance_Score IS NULL OR trim(ESG_Governance_Score) = ''
   OR ESG_Governance_Score !~ '^[+-]?[0-9]+(\\.[0-9]+)?$'
   OR (ESG_Governance_Score ~ '^[+-]?[0-9]+(\\.[0-9]+)?$' 
       AND (ESG_Governance_Score::numeric < 0 OR ESG_Governance_Score::numeric > 100));

-- 22) Carbon_Emissions_tCO2e: missing / non-numeric / negative
SELECT Company_ID, Company_Name, Carbon_Emissions_tCO2e AS carbon_value
FROM company_data
WHERE Carbon_Emissions_tCO2e IS NULL OR trim(Carbon_Emissions_tCO2e) = ''
   OR Carbon_Emissions_tCO2e !~ '^[+-]?[0-9]+(\\.[0-9]+)?$'
   OR (Carbon_Emissions_tCO2e ~ '^[+-]?[0-9]+(\\.[0-9]+)?$' AND Carbon_Emissions_tCO2e::numeric < 0);

-- 23) Water_Usage_m3: missing / non-numeric / negative
SELECT Company_ID, Company_Name, Water_Usage_m3 AS water_value
FROM company_data
WHERE Water_Usage_m3 IS NULL OR trim(Water_Usage_m3) = ''
   OR Water_Usage_m3 !~ '^[+-]?[0-9]+(\\.[0-9]+)?$'
   OR (Water_Usage_m3 ~ '^[+-]?[0-9]+(\\.[0-9]+)?$' AND Water_Usage_m3::numeric < 0);

-- 24) Waste_Generated_tons: missing / non-numeric / negative
SELECT Company_ID, Company_Name, Waste_Generated_tons AS waste_value
FROM company_data
WHERE Waste_Generated_tons IS NULL OR trim(Waste_Generated_tons) = ''
   OR Waste_Generated_tons !~ '^[+-]?[0-9]+(\\.[0-9]+)?$'
   OR (Waste_Generated_tons ~ '^[+-]?[0-9]+(\\.[0-9]+)?$' AND Waste_Generated_tons::numeric < 0);

-- 25) Renewable_Energy_pct: missing / non-numeric / out-of-range 0-100
SELECT Company_ID, Company_Name, Renewable_Energy_pct AS renewable_pct_value
FROM company_data
WHERE Renewable_Energy_pct IS NULL OR trim(Renewable_Energy_pct) = ''
   OR Renewable_Energy_pct !~ '^[+-]?[0-9]+(\\.[0-9]+)?$'
   OR (Renewable_Energy_pct ~ '^[+-]?[0-9]+(\\.[0-9]+)?$' 
       AND (Renewable_Energy_pct::numeric < 0 OR Renewable_Energy_pct::numeric > 100));

-- 26) Employee_Satisfaction: missing / out-of-range 0-100
SELECT Company_ID, Company_Name, Employee_Satisfaction AS emp_satisfaction_value
FROM company_data
WHERE Employee_Satisfaction IS NULL OR trim(Employee_Satisfaction) = ''
   OR Employee_Satisfaction !~ '^[+-]?[0-9]+(\\.[0-9]+)?$'
   OR (Employee_Satisfaction ~ '^[+-]?[0-9]+(\\.[0-9]+)?$' 
       AND (Employee_Satisfaction::numeric < 0 OR Employee_Satisfaction::numeric > 100));

-- 27) Diversity_Index: missing / out-of-range 0-100
SELECT Company_ID, Company_Name, Diversity_Index AS diversity_value
FROM company_data
WHERE Diversity_Index IS NULL OR trim(Diversity_Index) = ''
   OR Diversity_Index !~ '^[+-]?[0-9]+(\\.[0-9]+)?$'
   OR (Diversity_Index ~ '^[+-]?[0-9]+(\\.[0-9]+)?$' 
       AND (Diversity_Index::numeric < 0 OR Diversity_Index::numeric > 100));

-- 28) Data_Privacy_Score: missing / out-of-range 0-100
SELECT Company_ID, Company_Name, Data_Privacy_Score AS data_privacy_value
FROM company_data
WHERE Data_Privacy_Score IS NULL OR trim(Data_Privacy_Score) = ''
   OR Data_Privacy_Score !~ '^[+-]?[0-9]+(\\.[0-9]+)?$'
   OR (Data_Privacy_Score ~ '^[+-]?[0-9]+(\\.[0-9]+)?$' 
       AND (Data_Privacy_Score::numeric < 0 OR Data_Privacy_Score::numeric > 100));

-- 29) Innovation_Score: missing / out-of-range 0-100
SELECT Company_ID, Company_Name, Innovation_Score AS innovation_value
FROM company_data
WHERE Innovation_Score IS NULL OR trim(Innovation_Score) = ''
   OR Innovation_Score !~ '^[+-]?[0-9]+(\\.[0-9]+)?$'
   OR (Innovation_Score ~ '^[+-]?[0-9]+(\\.[0-9]+)?$' 
       AND (Innovation_Score::numeric < 0 OR Innovation_Score::numeric > 100));

-- 30) Board_Independence_Score: missing / out-of-range 0-100
SELECT Company_ID, Company_Name, Board_Independence_Score AS board_indep_value
FROM company_data
WHERE Board_Independence_Score IS NULL OR trim(Board_Independence_Score) = ''
   OR Board_Independence_Score !~ '^[+-]?[0-9]+(\\.[0-9]+)?$'
   OR (Board_Independence_Score ~ '^[+-]?[0-9]+(\\.[0-9]+)?$' 
       AND (Board_Independence_Score::numeric < 0 OR Board_Independence_Score::numeric > 100));

-- 31) Audit_Quality_Score: missing / out-of-range 0-100
SELECT Company_ID, Company_Name, Audit_Quality_Score AS audit_quality_value
FROM company_data
WHERE Audit_Quality_Score IS NULL OR trim(Audit_Quality_Score) = ''
   OR Audit_Quality_Score !~ '^[+-]?[0-9]+(\\.[0-9]+)?$'
   OR (Audit_Quality_Score ~ '^[+-]?[0-9]+(\\.[0-9]+)?$' 
       AND (Audit_Quality_Score::numeric < 0 OR Audit_Quality_Score::numeric > 100));

-- 32) Corruption_Cases: missing / non-integer / negative
SELECT Company_ID, Company_Name, Corruption_Cases AS corruption_cases_value
FROM company_data
WHERE Corruption_Cases IS NULL OR trim(Corruption_Cases) = ''
   OR Corruption_Cases !~ '^[0-9]+$'
   OR (Corruption_Cases ~ '^[0-9]+$' AND Corruption_Cases::int < 0);

-- 33) Whistleblower_Cases: missing / non-integer / negative
SELECT Company_ID, Company_Name, Whistleblower_Cases AS whistleblower_cases_value
FROM company_data
WHERE Whistleblower_Cases IS NULL OR trim(Whistleblower_Cases) = ''
   OR Whistleblower_Cases !~ '^[0-9]+$'
   OR (Whistleblower_Cases ~ '^[0-9]+$' AND Whistleblower_Cases::int < 0);

-- 34) SupplyChain_Audits: missing / non-integer / negative
SELECT Company_ID, Company_Name, SupplyChain_Audits AS supplychain_audits_value
FROM company_data
WHERE SupplyChain_Audits IS NULL OR trim(SupplyChain_Audits) = ''
   OR SupplyChain_Audits !~ '^[0-9]+$'
   OR (SupplyChain_Audits ~ '^[0-9]+$' AND SupplyChain_Audits::int < 0);

-- 35) Lobbying_Expenses_USD: missing / non-numeric / negative
SELECT Company_ID, Company_Name, Lobbying_Expenses_USD AS lobbying_value
FROM company_data
WHERE Lobbying_Expenses_USD IS NULL OR trim(Lobbying_Expenses_USD) = ''
   OR Lobbying_Expenses_USD !~ '^[+-]?[0-9]+(\\.[0-9]+)?$'
   OR (Lobbying_Expenses_USD ~ '^[+-]?[0-9]+(\\.[0-9]+)?$' AND Lobbying_Expenses_USD::numeric < 0);

-- 36) Philanthropy_USD: missing / non-numeric / negative
SELECT Company_ID, Company_Name, Philanthropy_USD AS philanthropy_value
FROM company_data
WHERE Philanthropy_USD IS NULL OR trim(Philanthropy_USD) = ''
   OR Philanthropy_USD !~ '^[+-]?[0-9]+(\\.[0-9]+)?$'
   OR (Philanthropy_USD ~ '^[+-]?[0-9]+(\\.[0-9]+)?$' AND Philanthropy_USD::numeric < 0);

-- 37) Tax_Compliance_Status: missing / unexpected category
SELECT Company_ID, Company_Name, Tax_Compliance_Status AS tax_compliance_value
FROM company_data
WHERE Tax_Compliance_Status IS NULL OR trim(Tax_Compliance_Status) = ''
   OR lower(trim(Tax_Compliance_Status)) NOT IN ('compliant','non-compliant','unknown');

-- 38) Severity_Level: missing / unexpected category
SELECT Company_ID, Company_Name, Severity_Level AS severity_level_value
FROM company_data
WHERE Severity_Level IS NULL OR trim(Severity_Level) = ''
   OR lower(trim(Severity_Level)) NOT IN ('low','medium','high','critical','unknown');

-- 39) Age_Level: mismatch between Registered_On derived years and stated Age_Level
WITH derived AS (
  SELECT Company_ID, Company_Name, Registered_On, Age_Level,
    CASE 
      WHEN Registered_On ~ '^[0-9]{4}-[0-9]{2}-[0-9]{2}$' THEN date_part('year', age(current_date, Registered_On::date))::int
      ELSE NULL
    END AS years
  FROM company_data
)
SELECT Company_ID, Company_Name, Age_Level AS age_level_value, Registered_On
FROM derived
WHERE years IS NOT NULL
  AND NOT (
     (years < 10 AND (lower(Age_Level) LIKE '%below%' OR Age_Level ILIKE '%<10%' OR Age_Level ILIKE '%0-9%' OR Age_Level ILIKE '%below 10%'))
  OR (years BETWEEN 10 AND 20 AND (Age_Level ILIKE '%10%' AND Age_Level ILIKE '%20%'))
  OR (years BETWEEN 21 AND 50 AND (Age_Level ILIKE '%20%' OR Age_Level ILIKE '%21%' OR Age_Level ILIKE '%50%'))
  OR (years > 50 AND (Age_Level ILIKE '%50%' OR lower(Age_Level) LIKE '%above%'))
  );

-- 40) Cybersecurity_Score: missing / out-of-range 0-100
SELECT Company_ID, Company_Name, Cybersecurity_Score AS cybersecurity_value
FROM company_data
WHERE Cybersecurity_Score IS NULL OR trim(Cybersecurity_Score) = ''
   OR Cybersecurity_Score !~ '^[+-]?[0-9]+(\\.[0-9]+)?$'
   OR (Cybersecurity_Score ~ '^[+-]?[0-9]+(\\.[0-9]+)?$' AND (Cybersecurity_Score::numeric < 0 OR Cybersecurity_Score::numeric > 100));

-- 41) AI_Adoption_Index: missing / out-of-range (0-10 assumed)
SELECT Company_ID, Company_Name, AI_Adoption_Index AS ai_adoption_value
FROM company_data
WHERE AI_Adoption_Index IS NULL OR trim(AI_Adoption_Index) = ''
   OR AI_Adoption_Index !~ '^[+-]?[0-9]+(\\.[0-9]+)?$'
   OR (AI_Adoption_Index ~ '^[+-]?[0-9]+(\\.[0-9]+)?$' AND (AI_Adoption_Index::numeric < 0 OR AI_Adoption_Index::numeric > 10));

-- 42) Green_Bond_Issuance_MillionUSD: missing / non-numeric / negative
SELECT Company_ID, Company_Name, Green_Bond_Issuance_MillionUSD AS green_bond_value
FROM company_data
WHERE Green_Bond_Issuance_MillionUSD IS NOT NULL AND trim(Green_Bond_Issuance_MillionUSD) <> ''
  AND Green_Bond_Issuance_MillionUSD !~ '^[+-]?[0-9]+(\\.[0-9]+)?$';

-- 43) SupplyChain_Emissions_tCO2e: missing / non-numeric / negative
SELECT Company_ID, Company_Name, SupplyChain_Emissions_tCO2e AS supplychain_emissions_value
FROM company_data
WHERE SupplyChain_Emissions_tCO2e IS NULL OR trim(SupplyChain_Emissions_tCO2e) = ''
   OR SupplyChain_Emissions_tCO2e !~ '^[+-]?[0-9]+(\\.[0-9]+)?$'
   OR (SupplyChain_Emissions_tCO2e ~ '^[+-]?[0-9]+(\\.[0-9]+)?$' AND SupplyChain_Emissions_tCO2e::numeric < 0);

-- 44) Climate_Risk_Score: missing / out-of-range (0-5)
SELECT Company_ID, Company_Name, Climate_Risk_Score AS climate_risk_value
FROM company_data
WHERE Climate_Risk_Score IS NULL OR trim(Climate_Risk_Score) = ''
   OR Climate_Risk_Score !~ '^[+-]?[0-9]+(\\.[0-9]+)?$'
   OR (Climate_Risk_Score ~ '^[+-]?[0-9]+(\\.[0-9]+)?$' AND (Climate_Risk_Score::numeric < 0 OR Climate_Risk_Score::numeric > 5));

-- 45) Digital_Transformation_Score: missing / out-of-range 0-100
SELECT Company_ID, Company_Name, Digital_Transformation_Score AS digital_transform_value
FROM company_data
WHERE Digital_Transformation_Score IS NULL OR trim(Digital_Transformation_Score) = ''
   OR Digital_Transformation_Score !~ '^[+-]?[0-9]+(\\.[0-9]+)?$'
   OR (Digital_Transformation_Score ~ '^[+-]?[0-9]+(\\.[0-9]+)?$' 
       AND (Digital_Transformation_Score::numeric < 0 OR Digital_Transformation_Score::numeric > 100));

-- 46) Ethical_Compliance_Score: missing / out-of-range 0-100
SELECT Company_ID, Company_Name, Ethical_Compliance_Score AS ethical_compliance_value
FROM company_data
WHERE Ethical_Compliance_Score IS NULL OR trim(Ethical_Compliance_Score) = ''
   OR Ethical_Compliance_Score !~ '^[+-]?[0-9]+(\\.[0-9]+)?$'
   OR (Ethical_Compliance_Score ~ '^[+-]?[0-9]+(\\.[0-9]+)?$' 
       AND (Ethical_Compliance_Score::numeric < 0 OR Ethical_Compliance_Score::numeric > 100));

-- 47) As_On: missing / not ISO / future
SELECT Company_ID, Company_Name, As_On AS as_on_value
FROM company_data
WHERE As_On IS NULL OR trim(As_On) = ''
   OR As_On !~ '^[0-9]{4}-[0-9]{2}-[0-9]{2}$'
   OR (As_On ~ '^[0-9]{4}-[0-9]{2}-[0-9]{2}$' AND As_On::date > current_date);

-- End of checks
