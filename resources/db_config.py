# db_config.py
import psycopg2

DB_CONFIG = {
    "dbname": "companydb",
    "user": "postgres",
    "password": "Asd@123",
    "host": "localhost",
    "port": 5432
}

def get_db_connection():
    return psycopg2.connect(**DB_CONFIG)
