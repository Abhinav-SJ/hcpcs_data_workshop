import os, requests
from sqlalchemy import create_engine, text, inspect
import pandas as pd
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

def get_db_connection():
    """
    Create a SQLAlchemy DB connection using environment variables.
    """
    host = os.getenv("DB_HOST")
    name = os.getenv("DB_NAME")
    user = os.getenv("DB_USER")
    password = os.getenv("DB_PASS")
    port = os.getenv("DB_PORT")

    engine = create_engine(f"postgresql+psycopg2://{user}:{password}@{host}:{port}/{name}")
    return engine


def validate_table(table_name: str):
    engine = get_db_connection()
    # Load data into DataFrame
    df = pd.read_sql(f"SELECT * FROM {table_name}", con=engine)

    errors = []

    # Validation checks
    if df.empty:
        errors.append("Table is empty")

    if "id" in df.columns:
        if df["id"].isnull().any():
            errors.append("Null values found in 'id' column")
        if df["id"].duplicated().any():
            errors.append("Duplicate IDs found")


    if "id" not in df.columns:
        errors.append("Missing required column: id")

    if errors:
        send_slack_alert("Validation failed:\n" + "\n".join(errors))
        raise Exception("Validation failed:\n" + "\n".join(errors))
    else:
        print("Validation passed successfully!")


if __name__ == "__main__":
    validate_table("hcpcs_codes")
