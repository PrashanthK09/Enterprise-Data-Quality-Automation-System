# refresh.py
import psycopg2
from db_config import get_db_connection

def refresh_dq_anomalies_staging():
    try:
        conn = get_db_connection()
        cursor = conn.cursor()

        # Get last dq_id (numeric part only)
        cursor.execute("""
            SELECT COALESCE(MAX(CAST(REGEXP_REPLACE(dq_id, '\\D', '', 'g') AS INTEGER)), 0)
            FROM dq_anomalies_staging;
        """)
        last_dq_num = cursor.fetchone()[0]

        # Fetch new records from dq_anomalies where completed = 0
        cursor.execute("""
            SELECT dq_id, rule_description, column_name, value_found, completed
            FROM dq_anomalies
            WHERE CAST(REGEXP_REPLACE(dq_id, '\\D', '', 'g') AS INTEGER) > %s
              AND COALESCE(NULLIF(TRIM(completed), '')::INT, 0) = 0
            ORDER BY CAST(REGEXP_REPLACE(dq_id, '\\D', '', 'g') AS INTEGER);
        """, (last_dq_num,))
        new_records = cursor.fetchall()

        if not new_records:
            print("No new anomalies found to refresh.")
            return

        # Insert new records into dq_anomalies_staging
        insert_query = """
            INSERT INTO dq_anomalies_staging (dq_id, rule_description, column_name, value, completed)
            VALUES (%s, %s, %s, %s, %s);
        """
        cursor.executemany(insert_query, new_records)
        conn.commit()

        print(f"Refresh completed successfully. {cursor.rowcount} new records inserted.")

    except Exception as e:
        print("Error during refresh:", e)
        if conn:
            conn.rollback()
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()

if __name__ == "__main__":
    refresh_dq_anomalies_staging()
