"""
dataset_loader.py
-----------------
Downloads open-source datasets and loads them into DuckDB.

Datasets used:
  - NYC TLC Taxi Trips 2023 (Parquet via public URL — DuckDB reads directly)
  - Seaborn 'titanic' CSV (small, good for demos)
  - Seaborn 'tips' CSV
  - Seaborn 'flights' CSV (monthly airline passengers)

All loaded as views/tables into a persistent DuckDB file: data/warehouse.duckdb
"""

import duckdb
import os
import urllib.request
import pandas as pd

DB_PATH = "data/warehouse.duckdb"

# Public dataset URLs (all freely available)
DATASETS = {
    "titanic": {
        "url": "https://raw.githubusercontent.com/mwaskom/seaborn-data/master/titanic.csv",
        "description": "Titanic passenger survival data (891 rows)",
        "local": "data/raw/titanic.csv",
    },
    "tips": {
        "url": "https://raw.githubusercontent.com/mwaskom/seaborn-data/master/tips.csv",
        "description": "Restaurant tipping data (244 rows)",
        "local": "data/raw/tips.csv",
    },
    "flights": {
        "url": "https://raw.githubusercontent.com/mwaskom/seaborn-data/master/flights.csv",
        "description": "Monthly airline passengers 1949–1960 (144 rows)",
        "local": "data/raw/flights.csv",
    },
    "diamonds": {
        "url": "https://raw.githubusercontent.com/mwaskom/seaborn-data/master/diamonds.csv",
        "description": "Diamond prices and attributes (53,940 rows)",
        "local": "data/raw/diamonds.csv",
    },
    "penguins": {
        "url": "https://raw.githubusercontent.com/mwaskom/seaborn-data/master/penguins.csv",
        "description": "Palmer penguins morphology (344 rows)",
        "local": "data/raw/penguins.csv",
    },
}


def ensure_dirs():
    os.makedirs("data/raw", exist_ok=True)
    os.makedirs("data", exist_ok=True)


def download_dataset(name: str, info: dict) -> bool:
    local = info["local"]
    if os.path.exists(local):
        print(f"  ✓ {name} already downloaded")
        return True
    try:
        print(f"  ↓ Downloading {name}...")
        urllib.request.urlretrieve(info["url"], local)
        print(f"  ✓ {name} saved to {local}")
        return True
    except Exception as e:
        print(f"  ✗ Failed to download {name}: {e}")
        return False


def load_into_duckdb(con: duckdb.DuckDBPyConnection, name: str, info: dict):
    local = info["local"]
    if not os.path.exists(local):
        return
    con.execute(f"""
        CREATE OR REPLACE TABLE {name} AS
        SELECT * FROM read_csv_auto('{local}', header=True)
    """)
    count = con.execute(f"SELECT COUNT(*) FROM {name}").fetchone()[0]
    print(f"  ✓ Table '{name}' loaded — {count:,} rows")


def get_schema_info(con: duckdb.DuckDBPyConnection) -> dict:
    """Returns a dict of table_name -> list of (col_name, col_type)"""
    schema = {}
    tables = con.execute("SHOW TABLES").fetchall()
    for (table,) in tables:
        cols = con.execute(f"DESCRIBE {table}").fetchall()
        schema[table] = [(c[0], c[1]) for c in cols]
    return schema


def format_schema_for_prompt(schema: dict) -> str:
    """Formats schema as a clean string for the LLM system prompt."""
    lines = ["Available tables in DuckDB:\n"]
    for table, columns in schema.items():
        lines.append(f"TABLE: {table}")
        for col_name, col_type in columns:
            lines.append(f"  - {col_name} ({col_type})")
        lines.append("")
    return "\n".join(lines)


def setup(verbose: bool = True) -> duckdb.DuckDBPyConnection:
    """Full setup: download + load all datasets. Returns open DuckDB connection."""
    ensure_dirs()
    if verbose:
        print("📦 Setting up datasets...\n")

    for name, info in DATASETS.items():
        if verbose:
            print(f"[{name}] {info['description']}")
        download_dataset(name, info)

    con = duckdb.connect(DB_PATH)

    if verbose:
        print("\n🦆 Loading into DuckDB...\n")

    for name, info in DATASETS.items():
        load_into_duckdb(con, name, info)

    if verbose:
        print(f"\n✅ DuckDB warehouse ready at: {DB_PATH}\n")

    return con


if __name__ == "__main__":
    con = setup()
    schema = get_schema_info(con)
    print("\n📊 Schema overview:")
    print(format_schema_for_prompt(schema))
    con.close()