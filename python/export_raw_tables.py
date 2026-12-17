"""Export the processed raw tables from the local DuckDB file to slim Parquet files (data/raw_tables/).
These files are what gets uploaded to PostgreSQL (publish_to_postgres.py) - the heavy source files
(census grids, 8.5 GB label XML, OSM, flood raster) stay local.

Column names are lower-cased so the same dbt SQL works in DuckDB and PostgreSQL.
"""
from pathlib import Path
import os
import duckdb

ROOT = Path(__file__).resolve().parents[1]
DB = Path(os.environ.get("CEVS_DB", ROOT / "data" / "cevs.duckdb"))
OUT = ROOT / "data" / "raw_tables"

# table -> optional column list (None = all columns); geometry WKT is only kept on `units`
TABLES = {
    "essen_irw_zones": ["zone_id", "NUMZ", "stadtteil", "PLZ", "price_eur_m2", "reference_date", "norm_baujahr",
                        "norm_wohnflaeche_m2"],
    "essen_zensus_baujahr": None,
    "essen_zensus_energie": None,
    "ams_kwb_buurten": None,
    "ams_pc6hnr_buurt": None,
    "ams_energy_labels": ["Postcode", "Huisnummer", "Energieklasse", "Bouwjaar", "GebruiksoppervlakteThermischeZone",
                          "PrimaireFossieleEnergie", "AandeelHernieuwbareEnergie", "BerekendeCO2Emissie",
                          "Registratiedatum"],
    "mad_barrio_indicators": None,
    "waw_sales": ["gid", "TERYT", "precinct_code", "district_code", "DOK_DATA", "TRAN_RODZAJ_TRANS",
                  "TRAN_RODZAJ_RYNKU", "LOK_CENA_BRUTTO", "LOK_POW_UZYT", "LOK_LICZBA_IZB", "LOK_NR_KOND",
                  "units_in_transaction", "x_2180", "y_2180"],
    "units": None,
    "unit_location": None,
    "unit_flood": None,
    "unit_air": None,
    "air_stations": None,
}


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(DB), read_only=True)
    for table, cols in TABLES.items():
        names = cols or [r[0] for r in con.execute(f"describe raw.{table}").fetchall()]
        select = ", ".join(f'"{c}" as {c.lower()}' for c in names)
        path = OUT / f"{table}.parquet"
        con.execute(f"copy (select {select} from raw.{table}) to '{path.as_posix()}' (format parquet, compression zstd)")
        n = con.execute(f"select count(*) from raw.{table}").fetchone()[0]
        print(f"{table:24s} {n:>8,} rows  {path.stat().st_size/1e6:6.1f} MB")
    con.close()


if __name__ == "__main__":
    main()
