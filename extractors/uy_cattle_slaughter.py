import pandas as pd
import requests as rq
import ssl
import urllib3
import warnings
import logging
from urllib3.util.ssl_ import create_urllib3_context
from pathlib import Path
from typing import Dict
import os
import sys
from io import BytesIO

# Add the parent directory to the Python path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from import_utils import ensure_datasets_dir, save_dataset

# Offline compatibility (tolerant import).
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from offline_io import track_run, record_series  # noqa: E402
OFFLINE_ENABLED = True

# Disable warnings
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
warnings.simplefilter(action='ignore', category=FutureWarning)
warnings.filterwarnings("ignore")

class TLSAdapter(rq.adapters.HTTPAdapter):
    def init_poolmanager(self, *args, **kwargs):
        context = create_urllib3_context()
        context.check_hostname=True
        context.verify_mode = ssl.CERT_REQUIRED
        kwargs['ssl_context'] = context
        return super(TLSAdapter, self).init_poolmanager(*args, **kwargs)

class UruguayCattleSlaughterExtractor:
    def __init__(self):
        self.headers = {
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8',
            'Accept-Language': 'en-US,en;q=0.9',
            'Connection': 'keep-alive',
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
        }
        self.base_url = 'https://www.inac.uy/innovaportal/file/14989/1/serie-semanal-de-dressing.xlsx'
        self.session = rq.Session()
        self.session.mount('https://', TLSAdapter())

    def extract_data(self) -> pd.DataFrame:
        """Extract Uruguay cattle slaughter data"""
        print('Extracting Uruguay cattle slaughter data...')

        # Download and read the Excel file
        response = self.session.get(self.base_url, verify=True, headers=self.headers)
        if response.status_code != 200:
            raise Exception(f"Failed to download the file: {response.status_code}")

        df = pd.read_excel(BytesIO(response.content), sheet_name='DCP3 BDD', skiprows=6)

        # Select and rename columns
        df = df.filter(['Fin', 'Semana', 'Año', 'Trimestre', 'Mes', 'Categoria', 'Establecimiento', 'Cabezas', 'Peso en pie', 'Peso en 4ta'])
        df.columns = ['Date', 'Week', 'Year', 'Quarter', 'Month', 'Category', 'Company', 'Heads', 'Weight_Live', 'Weight_Underessed']

        # Remove total rows
        df = df[df.Company != 'TOTAL']

        # Convert date column to datetime
        df['Date'] = pd.to_datetime(df['Date'])

        return df

    def save_data(self, data: pd.DataFrame, filename: str = 'UY_CATTLE_SLAUGHTER.csv') -> None:
        """Save the extracted data to a CSV file"""
        print(f'Saving data to {filename}...')
        datasets_dir = ensure_datasets_dir()
        filepath = datasets_dir / filename
        save_dataset(data, filepath, index=False)
        print(f'Data saved to {filepath}')

def run():
    """Entry point with Offline compatibility.

    One row per (Date, Category, Company) with 3 metrics (Heads/Weight_Live/
    Weight_Underessed) emitted as long-format rows. dims carry
    {metric, category, company}. series_id 'UY_CATTLE_SLAUGHTER'.
    """
    with track_run("uy_cattle_slaughter") as stats:
        extractor = UruguayCattleSlaughterExtractor()
        df = extractor.extract_data()
        extractor.save_data(df)
        if df is None or df.empty:
            return df

        metrics = [c for c in ["Heads", "Weight_Live", "Weight_Underessed"] if c in df.columns]
        long_records = []
        for metric in metrics:
            chunk = df[["Date", "Category", "Company", metric]].copy()
            chunk["value"] = pd.to_numeric(chunk[metric], errors="coerce")
            chunk["dims"] = chunk.apply(
                lambda r, m=metric: {
                    "metric": m,
                    "category": str(r["Category"]) if pd.notna(r["Category"]) else "",
                    "company": str(r["Company"]) if pd.notna(r["Company"]) else "",
                },
                axis=1,
            )
            chunk["date"] = pd.to_datetime(chunk["Date"]).dt.date
            long_records.append(chunk[["date", "value", "dims"]])
        long = pd.concat(long_records, ignore_index=True).dropna(subset=["value"])
        if not long.empty:
            result = record_series(long, series_id="UY_CATTLE_SLAUGHTER", run_id=stats["run_id"])
            stats["rows_written"] += result.rows_written
            stats["rows_added"] += result.rows_added
            stats["rows_revised"] += result.rows_revised
        return df


def main():
    """Main function to run the extractor"""
    run()

if __name__ == "__main__":
    main()
