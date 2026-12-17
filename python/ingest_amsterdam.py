"""Ingest Amsterdam raw data into DuckDB (schema raw).

Sources (in ../raw unless noted):
  - kwb 2025.xlsx                                   CBS Kerncijfers wijken en buurten 2025 (CC BY 4.0)
  - WijkBuurtkaart_2025_v2.zip                      CBS/Kadaster Wijk- en Buurtkaart 2025 v2 (EPSG:28992)
  - 2025-cbs-pc6huisnr20250801_buurt.zip            CBS buurt per postcode + huisnummer, 1 Aug 2025
  - data/ep_online_amsterdam.parquet                output of parse_ep_online.py (EP-Online energy labels)

Output tables:
  raw.ams_kwb_buurten      one row per Amsterdam buurt, CBS key figures ('.' = not published -> NULL)
  raw.ams_buurt_geom       one row per Amsterdam land buurt, WKT geometry in EPSG:28992
  raw.ams_pc6hnr_buurt     postcode + house number -> buurt code, Amsterdam (gemeente 0363) only
  raw.ams_energy_labels    residential energy labels, Amsterdam-area postcodes
"""
from pathlib import Path
import io, os, zipfile
import pandas as pd
import pyogrio
import duckdb

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "raw"
DB = Path(os.environ.get("CEVS_DB", ROOT / "data" / "cevs.duckdb"))
TMP = ROOT / "data" / "_tmp"
LABELS = ROOT / "data" / "ep_online_amsterdam.parquet"
GM = "0363"  # CBS municipality code Amsterdam (incl. Weesp since 2022)

KWB_COLS = {
    "gwb_code_10": "buurt_code", "regio": "buurt_name", "a_inw": "residents", "a_woning": "dwellings",
    "g_wozbag": "avg_woz_k_eur", "p_koopw": "pct_owner_occupied", "p_huurw": "pct_rented",
    "p_wcorpw": "pct_social_housing", "p_stadsv": "pct_district_heating", "g_gas": "avg_gas_m3",
    "g_ele": "avg_electricity_kwh", "bev_dich": "pop_density_km2", "g_ink_pi": "avg_income_k_eur",
    "p_hh_li": "pct_low_income_households", "g_afs_hp": "dist_gp_km", "g_afs_gs": "dist_supermarket_km",
    "g_afs_kv": "dist_daycare_km", "g_afs_sc": "dist_school_km", "a_opp_ha": "area_ha",
    "a_lan_ha": "land_ha", "a_wat_ha": "water_ha", "ste_oad": "address_density",
}


def main():
    con = duckdb.connect(str(DB))
    con.execute("create schema if not exists raw")

    # 1. CBS key figures per buurt
    kwb = pd.read_excel(RAW / "kwb 2025.xlsx", dtype=str)
    kwb = kwb[(kwb["gm_naam"] == "Amsterdam") & (kwb["recs"] == "Buurt")]
    kwb = kwb[list(KWB_COLS)].rename(columns=KWB_COLS)
    for c in kwb.columns[2:]:
        kwb[c] = pd.to_numeric(kwb[c].str.replace(",", ".", regex=False).replace(".", None), errors="coerce")
    con.register("kwb", kwb)
    con.execute("create or replace table raw.ams_kwb_buurten as select * from kwb")
    print(f"raw.ams_kwb_buurten: {len(kwb)} buurten")

    # 2. Buurt boundaries
    TMP.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(RAW / "WijkBuurtkaart_2025_v2.zip") as z:
        gpkg = next(n for n in z.namelist() if n.endswith(".gpkg"))
        z.extract(gpkg, TMP)
    g = pyogrio.read_dataframe(TMP / gpkg, layer="buurten",
                               where=f"gemeentecode='GM{GM}' AND water='NEE'",
                               columns=["buurtcode", "buurtnaam", "wijkcode"])
    geom = pd.DataFrame({"buurt_code": g["buurtcode"], "buurt_name": g["buurtnaam"], "wijk_code": g["wijkcode"],
                         "geom_wkt_28992": g.geometry.to_wkt()})
    con.register("geom", geom)
    con.execute("create or replace table raw.ams_buurt_geom as select * from geom")
    print(f"raw.ams_buurt_geom: {len(geom)} land buurten")

    # 3. Postcode + house number -> buurt (Amsterdam only)
    parts = []
    with zipfile.ZipFile(RAW / "2025-cbs-pc6huisnr20250801_buurt.zip") as z, \
            z.open("pc6hnr20250801_gwb.csv") as fh:
        for chunk in pd.read_csv(io.TextIOWrapper(fh, encoding="latin-1"), sep=";", dtype=str, chunksize=1_000_000):
            parts.append(chunk[chunk["Gemeente2025"] == GM])
    pc = pd.concat(parts, ignore_index=True).rename(columns={
        "PC6": "postcode", "Huisnummer": "house_number", "Buurt2025": "buurt_code_8"})
    pc["buurt_code"] = "BU" + pc["buurt_code_8"]
    pc = pc[["postcode", "house_number", "buurt_code"]]
    con.register("pc", pc)
    con.execute("create or replace table raw.ams_pc6hnr_buurt as select * from pc")
    print(f"raw.ams_pc6hnr_buurt: {len(pc):,} addresses")

    # 4. Energy labels
    con.execute(f"create or replace table raw.ams_energy_labels as select * from read_parquet('{LABELS.as_posix()}')")
    print("raw.ams_energy_labels:", con.execute("select count(*) from raw.ams_energy_labels").fetchone()[0], "labels")
    con.close()


if __name__ == "__main__":
    main()
