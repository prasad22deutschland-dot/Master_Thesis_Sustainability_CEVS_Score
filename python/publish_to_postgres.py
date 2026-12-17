"""Upload the slim raw tables (data/raw_tables/*.parquet) to PostgreSQL as raw_<table> in POSTGRES_SCHEMA.

Connection details come from the git-ignored .env file in the project root:
  POSTGRES_USER, POSTGRES_PASS, POSTGRES_HOST, POSTGRES_PORT, POSTGRES_DB, POSTGRES_SCHEMA

Usage (from the project root, in the VS Code terminal):
    python python/publish_to_postgres.py            # upload all tables
    python python/publish_to_postgres.py units waw_sales   # upload selected tables only
"""
from pathlib import Path
import sys, time
import pandas as pd
from dotenv import dotenv_values
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "data" / "raw_tables"
PREFIX = "raw_"


def engine_from_env(env_path=ROOT / ".env"):
    env = dotenv_values(env_path)
    missing = [k for k in ("POSTGRES_USER", "POSTGRES_PASS", "POSTGRES_HOST", "POSTGRES_PORT", "POSTGRES_DB",
                           "POSTGRES_SCHEMA") if not env.get(k)]
    if missing:
        sys.exit(f"Missing in .env: {', '.join(missing)} (see .env.example)")
    url = URL.create("postgresql+psycopg2", username=env["POSTGRES_USER"], password=env["POSTGRES_PASS"],
                     host=env["POSTGRES_HOST"], port=int(env["POSTGRES_PORT"]), database=env["POSTGRES_DB"])
    return create_engine(url, pool_pre_ping=True), env["POSTGRES_SCHEMA"]


def main(selected):
    engine, schema = engine_from_env()
    files = sorted(SRC.glob("*.parquet"))
    if selected:
        files = [f for f in files if f.stem in selected]
    if not files:
        sys.exit(f"No Parquet files found in {SRC} - run python/export_raw_tables.py first")
    with engine.connect() as con:
        print("connected to", con.execute(text("select current_database()")).scalar(), "| schema:", schema)
    for f in files:
        t0 = time.time()
        df = pd.read_parquet(f)
        df.to_sql(PREFIX + f.stem, engine, schema=schema, if_exists="replace", index=False,
                  chunksize=10_000, method="multi")
        print(f"{schema}.{PREFIX}{f.stem:24s} {len(df):>8,} rows  {time.time()-t0:5.1f}s")


if __name__ == "__main__":
    main(sys.argv[1:])
