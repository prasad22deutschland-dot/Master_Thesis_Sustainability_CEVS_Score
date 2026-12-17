"""Load data/raw_tables/*.parquet into a local DuckDB file as raw_<table> - an exact local mirror of what
publish_to_postgres.py uploads. Lets the whole dbt project run offline (dbt target `local`).

DuckDB file: env var CEVS_LOCAL_DB (default data/cevs_local.duckdb)
"""
from pathlib import Path
import os
import duckdb

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "data" / "raw_tables"
DB = Path(os.environ.get("CEVS_LOCAL_DB", ROOT / "data" / "cevs_local.duckdb"))


def main():
    files = sorted(SRC.glob("*.parquet"))
    if not files:
        raise SystemExit(f"No Parquet files in {SRC} - run the export stage first")
    DB.parent.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(DB))
    for f in files:
        con.execute(f"create or replace table main.raw_{f.stem} as select * from read_parquet('{f.as_posix()}')")
    print(f"loaded {len(files)} raw_* tables into {DB}")
    con.close()


if __name__ == "__main__":
    main()
