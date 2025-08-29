import os, requests, json
import pandas as pd
from sqlalchemy import create_engine, text, inspect
from datetime import date

from dotenv import load_dotenv

# Load environment variables
load_dotenv()

SLACK_WEBHOOK_URL = os.getenv("SLACK_WEBHOOK_URL")

def send_slack_alert(message: str):
    """Send error message to Slack channel via webhook"""
    if not SLACK_WEBHOOK_URL:
        print("Slack Webhook URL not found!")
        return
    payload = {"text": message}
    try:
        requests.post(SLACK_WEBHOOK_URL, json=payload)
    except Exception as e:
        print(f"Failed to send slack alert: {e}")

csv_file = "hcpcs_codes.csv"
df_new = pd.read_csv(csv_file)

df_new["effective_date"] = pd.to_datetime(df_new["effective_date"], errors="coerce").dt.date

df_new["end_date"] = pd.to_datetime(df_new["end_date"], errors="coerce").dt.date

df_new = df_new.where(pd.notnull(df_new), None)

host = os.getenv("DB_HOST")
name = os.getenv("DB_NAME")
user = os.getenv("DB_USER")
password = os.getenv("DB_PASS")
port = os.getenv("DB_PORT")

engine = create_engine(f"postgresql+psycopg2://{user}:{password}@{host}:{port}/{name}")

inspector = inspect(engine)
if not inspector.has_table("hcpcs_codes"):
    create_table_sql = """
    CREATE TABLE hcpcs_codes (
        id BIGSERIAL PRIMARY KEY,
        group_code CHAR(1) NOT NULL,
        category_name VARCHAR(255) NOT NULL,
        hcpcs_code VARCHAR(10) NOT NULL,
        long_description TEXT NOT NULL,
        short_description TEXT NOT NULL,
        effective_date DATE DEFAULT CURRENT_DATE,
        end_date DATE
    );
    """
    with engine.begin() as conn:
        conn.execute(text(create_table_sql))
    print("Table hcpcs_codes created.")
else:
    print("Table hcpcs_codes already exists.")

with engine.begin() as conn:
    for _, row in df_new.iterrows():
        hcpcs_code = row['hcpcs_code']
        long_desc = row['long_description']

        existing_sql = text("""
            SELECT id, long_description, end_date
            FROM hcpcs_codes
            WHERE hcpcs_code = :hcpcs_code
            ORDER BY id DESC
        """)
        existing_records = conn.execute(existing_sql, {"hcpcs_code": hcpcs_code}).mappings().all()

        duplicate_found = any(r['long_description'] == long_desc for r in existing_records)

        if duplicate_found:
            print(f"Duplicate record skipped for hcpcs_code={hcpcs_code} with same long_description.")
            send_slack_alert(f"Loading to the table failed: Duplicate records found")
        else:
            if existing_records:
                latest_id = existing_records[0]['id']
                if existing_records[0]['end_date'] is None:
                    update_sql = text("""
                        UPDATE hcpcs_codes
                        SET end_date = :today
                        WHERE id = :latest_id
                    """)
                    conn.execute(update_sql, {"today": date.today(), "latest_id": latest_id})

            insert_sql = text("""
                INSERT INTO hcpcs_codes 
                (id, group_code, category_name, hcpcs_code, long_description, short_description, effective_date, end_date)
                VALUES (:id, :group_code, :category_name, :hcpcs_code, :long_desc, :short_desc, :effective_date, NULL)
            """)
            conn.execute(insert_sql, {
                "id": row['id'],
                "group_code": row['group_code'],
                "category_name": row['category_name'],
                "hcpcs_code": hcpcs_code,
                "long_desc": long_desc,
                "short_desc": row['short_description'],
                "effective_date": row['effective_date']
            })
            print("Record inserted.")
