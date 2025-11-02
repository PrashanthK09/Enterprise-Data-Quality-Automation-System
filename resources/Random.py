import psycopg2
import random
from datetime import datetime, timedelta
import re

DB_CONFIG = {
    "dbname": "companydb",
    "user": "postgres",
    "password": "Asd@123",
    "host": "localhost",
    "port": 5432
}

# ------------------------------------------------------
# Generate a random past date (within last 365 days)
# ------------------------------------------------------
def random_past_date():
    days_back = random.randint(1, 365)
    dt = datetime.now() - timedelta(days=days_back)
    return dt.strftime("%Y-%m-%d")  # use ISO format for DB compatibility


# ------------------------------------------------------
# Generate a random plausible value for a column name
# ------------------------------------------------------
def random_value_for_column(col):
    col = col.lower()
    if "email" in col:
        return f"user{random.randint(100,999)}@example.com"
    elif "phone" in col:
        return f"+91-{random.randint(6000000000,9999999999)}"
    elif any(x in col for x in ["revenue", "profit", "asset", "liabilit", "expense", "cap", "debt", "ebitda"]):
        return round(random.uniform(10.0, 1000.0), 2)
    elif any(x in col for x in ["esg", "score", "index", "ratio", "rate"]):
        return round(random.uniform(0.0, 100.0), 2)
    elif "status" in col:
        return random.choice(["Compliant", "Non-Compliant", "Unknown"])
    elif "country" in col:
        return random.choice(["India", "Germany", "Netherlands", "USA"])
    elif "sector" in col:
        return random.choice(["Finance", "Tech", "Energy", "Retail"])
    else:
        return f"Value{random.randint(100,999)}"


# ------------------------------------------------------
# Main processing logic
# ------------------------------------------------------
def main():
    conn = psycopg2.connect(**DB_CONFIG)
    cur = conn.cursor()

    # Get list of valid columns from dq_anomalies table
    cur.execute("""
        SELECT column_name
        FROM information_schema.columns
        WHERE table_name = 'dq_anomalies'
    """)
    valid_columns = {r[0].lower() for r in cur.fetchall()}

    cur.execute("""
        SELECT dq_id, rule_description
        FROM dq_anomalies
        WHERE reviewed_date IS NULL
    """)
    rows = cur.fetchall()

    update_count = 0
    skipped = 0

    for dq_id, rule_desc in rows:
        if not rule_desc:
            skipped += 1
            continue

        # Skip if rule mentions company_id
        if re.search(r'company[_\s]?id', rule_desc, re.IGNORECASE):
            skipped += 1
            continue

        # Detect column name from rule_description
        match = re.search(r'(?:found values?:|column\s*)([A-Za-z0-9_]+)', rule_desc)
        if not match:
            skipped += 1
            continue

        column = match.group(1).strip().lower()
        if column not in valid_columns:
            print(f"⚠️ Skipped dq_id={dq_id}: column '{column}' not in dq_anomalies")
            skipped += 1
            continue

        new_value = random_value_for_column(column)
        reviewed_date = random_past_date()

        try:
            cur.execute(f"""
                UPDATE dq_anomalies
                SET {column} = %s,
                    reviewed_date = %s
                WHERE dq_id = %s
                  AND reviewed_date IS NULL
            """, (new_value, reviewed_date, dq_id))
            update_count += 1

        except Exception as e:
            print(f"⚠️ Error updating dq_id={dq_id} ({column}): {e}")
            conn.rollback()
            skipped += 1
            continue

    conn.commit()
    cur.close()
    conn.close()

    print(f"Updated {update_count} dq_anomalies rows successfully.")
    print(f"Skipped {skipped} rows (invalid column or parsing error).")


if __name__ == "__main__":
    main()
