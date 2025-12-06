import psycopg2
import os

DB_CONFIG = {
    'host': 'localhost',
    'port': '5432',
    'database': 'postgres',  # Connect to default database first
    'user': 'postgres',
    'password': 'postgres'
}

try:
    conn = psycopg2.connect(**DB_CONFIG)
    print("✓ Connected to PostgreSQL successfully!")
    cursor = conn.cursor()
    cursor.execute("SELECT version();")
    version = cursor.fetchone()
    print(f"PostgreSQL version: {version[0]}")
    cursor.close()
    conn.close()
except Exception as e:
    print(f"❌ Connection failed: {e}")
    print("\nTroubleshooting:")
    print("1. Check if PostgreSQL is running: sudo service postgresql status")
    print("2. Verify password: Try connecting with: psql -U postgres")
    print("3. Check pg_hba.conf settings")