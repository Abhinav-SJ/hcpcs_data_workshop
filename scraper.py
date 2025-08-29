import asyncio
import aiohttp, os, requests, json
from bs4 import BeautifulSoup
import pandas as pd
from datetime import datetime, date
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

SLACK_WEBHOOK_URL = os.getenv("SLACK_WEBHOOK_URL")

def send_slack_alert(message: str):
    if not SLACK_WEBHOOK_URL:
        print("Slack Webhook URL not found!")
        return
    payload = {"text": message}
    try:
        requests.post(SLACK_WEBHOOK_URL, json=payload)
    except Exception as e:
        print(f"Failed to send slack alert: {e}")

BASE_URL = "https://www.hcpcsdata.com/Codes"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                  "AppleWebKit/537.36 (KHTML, like Gecko) "
                  "Chrome/91.0.4472.124 Safari/537.36"
}

async def fetch(session, url):
    try:
        async with session.get(url, headers=HEADERS, timeout=30) as response:
            return await response.text()
    except Exception as e:
        print(f"Error fetching {url}: {e}")
        return None


def parse_detail_page(html):
    """Extract short description and effective date from detail page"""
    soup = BeautifulSoup(html, "html.parser")
    detail_table = soup.find("table", {"id": "codeDetail"})
    short_desc, effective_date = None, None
    if detail_table:
        for row in detail_table.find_all("tr"):
            cols = row.find_all("td")
            if len(cols) == 2:
                key = cols[0].get_text(strip=True)
                val = cols[1].get_text(strip=True)
                if key == "Short Description":
                    short_desc = val
                elif key == "HCPCS Action Effective Date":
                    effective_date = val
    return short_desc, effective_date


async def parse_category(session, group_code, category_name, base_link, id_start):
    """Scrape all pages of a category (with pagination)"""
    page = 1
    data = []
    id_counter = id_start

    while True:
        link = f"{base_link}?page={page}"
        html = await fetch(session, link)
        if not html:
            break

        soup = BeautifulSoup(html, "html.parser")
        cat_table = soup.find("table", {"class": "table"})
        if not cat_table:
            break

        rows = cat_table.find("tbody").find_all("tr")
        if not rows:
            break

        # Fetch details concurrently for each code on this page
        tasks = []
        for row in rows:
            code_link = row.find("td").find("a")["href"]
            detail_url = "https://www.hcpcsdata.com" + code_link
            tasks.append(fetch(session, detail_url))

        detail_pages = await asyncio.gather(*tasks)

        for row, detail_html in zip(rows, detail_pages):
            cols = row.find_all("td")
            hcpcs_code = cols[0].text.strip()
            long_desc = cols[1].text.strip()
            short_desc, effective_date = (None, None)
            if detail_html:
                short_desc, effective_date = parse_detail_page(detail_html)

            data.append({
                "id": id_counter,
                "group_code": group_code,
                "category_name": category_name,
                "hcpcs_code": hcpcs_code,
                "long_description": long_desc,
                "short_description": short_desc,
                "effective_date": effective_date,
                "end_date": None
            })
            id_counter += 1

        print(f"Scraped {len(rows)} codes from {group_code} page {page}")

        pagination = soup.find("ul", class_="pagination")
        if not pagination or not pagination.find("a", string="Next"):
            break

        page += 1

    return data, id_counter


async def scrape_hcpcs():
    async with aiohttp.ClientSession() as session:
        homepage = await fetch(session, BASE_URL)
        soup = BeautifulSoup(homepage, "html.parser")

        categories = []
        table = soup.find("table", {"class": "table"})
        for row in table.find("tbody").find_all("tr"):
            cols = row.find_all("td")
            group_code = cols[0].text.strip()[1]
            category_name = cols[2].text.strip()
            categories.append((group_code, category_name, BASE_URL + "/" + group_code))

        all_data = []
        id_counter = 1
        for group_code, category_name, link in categories:
            print(f"\nScraping group {group_code} - {category_name}")
            cat_data, id_counter = await parse_category(session, group_code, category_name, link, id_counter)
            all_data.extend(cat_data)

        df = pd.DataFrame(all_data)

        df["effective_date"] = pd.to_datetime(df["effective_date"], errors="coerce").dt.date
        df["effective_date"] = df["effective_date"].fillna(date.today())

        df["end_date"] = pd.to_datetime(df["end_date"], errors="coerce").dt.date
        df = df.where(pd.notnull(df), None)

        df.to_csv("hcpcs_codes.csv", index=False)
        return df

if __name__ == "__main__":
    try:
        df = asyncio.run(scrape_hcpcs())
        print(df.head(20))
        print(f"Saved {len(df)} rows to hcpcs_codes.csv")
    except Exception as e:
        send_slack_alert(f"Scraper failed: {e}")
        raise