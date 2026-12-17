"""Ingest Warsaw apartment sales (GUGiK Rejestr Cen Nieruchomosci) into DuckDB (schema raw).

Source: raw/warsaw_rcn_lokale_2023_2026.csv  pulled from the RCN WFS (mapy.geoportal.gov.pl/wss/service/rcn),
        residential units (LOK_FUNKCJA = mieszkalna) in the Warsaw bounding box, document date >= 2023-01-01.

Output tables:
  raw.waw_sales       one row per residential unit sale in Warsaw (TERYT 1465), with precinct code and coordinates
"""
from pathlib import Path
import os
import pandas as pd
import duckdb

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "raw"
DB = Path(os.environ.get("CEVS_DB", ROOT / "data" / "cevs.duckdb"))


PRECINCT_RE = r"^(\d{6}_\d\.\d{4})"


def precinct_from_unit_id(unit_ids: pd.Series) -> pd.Series:
    """'146510_8.0306.48.1_BUD.13_LOK' -> 'WAW_146510_8.0306' (TERYT unit + cadastral precinct)."""
    return "WAW_" + unit_ids.str.extract(PRECINCT_RE)[0]


def main():
    d = pd.read_csv(RAW / "warsaw_rcn_lokale_2023_2026.csv", dtype=str, encoding="utf-8-sig")
    d = d[d["TERYT"] == "1465"].copy()  # Warsaw only (bbox also touches neighbouring counties)
    for c in ["TRAN_CENA_BRUTTO", "NIER_CENA_BRUTTO", "LOK_CENA_BRUTTO", "LOK_POW_UZYT", "LOK_POW_PRZYN",
              "LOK_LICZBA_IZB", "LOK_NR_KOND", "x_2180", "y_2180"]:
        d[c] = pd.to_numeric(d[c], errors="coerce")
    # Precinct (obreb ewidencyjny) = first two parts of the unit id, e.g. 146510_8.0306
    d["precinct_code"] = precinct_from_unit_id(d["LOK_ID_LOKALU"])
    d["district_code"] = d["LOK_ID_LOKALU"].str.extract(r"^(\d{6}_\d)")[0]
    # Units sold in the same transaction (multi-unit deals make the unit price unreliable)
    d["units_in_transaction"] = d.groupby("TRAN_OZNACZENIE_TRANS")["gid"].transform("count")
    con = duckdb.connect(str(DB))
    con.execute("create schema if not exists raw")
    con.register("d", d)
    con.execute("create or replace table raw.waw_sales as select * from d")
    print(f"raw.waw_sales: {len(d):,} sales, {d['precinct_code'].nunique()} precincts, "
          f"{d['district_code'].nunique()} districts, precinct parsed for {d['precinct_code'].notna().mean():.1%}")
    con.close()


if __name__ == "__main__":
    main()
