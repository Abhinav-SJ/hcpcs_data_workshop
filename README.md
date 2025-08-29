# HCPCS ETL Pipeline

End‑to‑end pipeline that **scrapes & parses** HCPCS codes, **loads** them into PostgreSQL with **SCD‑2** handling, **validates** the table, and **orchestrates** everything with **Prefect** (with Slack alerts).

---

## 📁 Repository Layout

```
.
├── scraper.py        # Extract: scrapes hcpcsdata.com and writes hcpcs_codes.csv
├── loader.py         # Load: SCD‑2 upsert into Postgres (duplicate/changed description logic)
├── validate.py       # Validate: runs quality checks / analysis queries
├── flow_prefect.py        # Orchestration: runs scraper -> loader -> validate + Slack alerts
├── requirements.txt  # Python dependencies
├── .env      # Example environment variables (copy to .env)
└── README.md         # This file
```

---

## 🧠 What Each Component Does

### `scraper.py` (Extract)

* Scrapes **all 17 HCPCS group codes** with pagination.
* For each code, captures: `groupcode`, `category`, `hcpcs_code`, `long_description`, `short_description`, `effective_date`, `end_date=None`.
* Writes a single CSV: **`hcpcs_codes.csv`**.

### `loader.py` (Load + SCD‑2)

* Reads `hcpcs_codes.csv` and **loads into Postgres** table `hcpcs_codes`.
* Creates the table if it doesn’t exist:

  ```sql
  CREATE TABLE IF NOT EXISTS hcpcs_codes (
    id              BIGSERIAL PRIMARY KEY,
    group_code      CHAR(1) NOT NULL,
    category_name   VARCHAR(255) NOT NULL,
    hcpcs_code      VARCHAR(10) NOT NULL,
    long_description TEXT NOT NULL,
    short_description TEXT NOT NULL,
    effective_date  DATE DEFAULT CURRENT_DATE,
    end_date        DATE
  );
  ```
* **Insert rule**:

  1. If `hcpcs_code` not present → **insert**.
  2. If `hcpcs_code` exists **and** `long_description` **differs** from the latest version → **close** the latest row (`end_date = CURRENT_DATE`) and **insert** new row.
  3. If `hcpcs_code` exists **and** `long_description` is the **same** → **skip** (reported back to Prefect/Slack).
* Ensures only the **latest row** for a code is open (`end_date IS NULL`).

### `validate.py` (Data Quality / Analysis)

Runs checks such as:

* Row count.
* Duplicate `hcpcs_code` (multiple open versions) — should be zero.
* Codes with **description changes** over time.
* Codes **active in 2022** but **expired before 2024**:

  ```sql
  SELECT hcpcs_code, long_description, effective_date, end_date
  FROM hcpcs_codes
  WHERE effective_date <= '2022-12-31'
    AND end_date IS NOT NULL
    AND end_date < '2024-01-01';
  ```

Returns a structured result to Prefect and can post summaries to Slack.

### `prefect.py` (Orchestration + Alerts)

* Flow order: **scraper → loader → validate**.

---

