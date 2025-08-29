from prefect import flow, task
import subprocess,os, requests
from sqlalchemy import create_engine, text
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

# ---------- TASKS ----------
@task
def run_scraper():
    """Run scraper.py and return path to CSV."""
    print("Running scraper...")
    try:
        send_slack_alert("Scraper task started...")
        subprocess.run(["python", "scraper.py"], check=True)
        return "hcpcs_codes.csv"
    except Exception as e:
        send_slack_alert(f"Scraper failed: {e}")
        raise

@task
def run_loader(csv_file):
    """Run loader.py to load CSV into Postgres."""
    print("Running loader...")
    try:
        # pass the file name to loader.py if needed
        send_slack_alert("Loader task started...")
        subprocess.run(["python", "loader.py"], check=True)
        return True
    except Exception as e:
        send_slack_alert(f"Loader failed: {e}")
        raise

@task
def validate():
    """Run validation queries on DB."""
    try:
        send_slack_alert("Validation task started...")
        subprocess.run(["python", "validate.py"], check=True)
        return True
    except Exception as e:
        send_slack_alert(f"Validation failed: {e}")
        raise

# ---------- FLOW ----------
@flow(name="HCPCS ETL Pipeline")
def hcpcs_etl_flow():
    csv_file = run_scraper()
    run_loader(csv_file)
    validate()


# ---------- ENTRY ----------
if __name__ == "__main__":
    hcpcs_etl_flow()
