"""Ingest Essen raw data into DuckDB (schema raw).

Sources (in ../raw):
  - IRW_EPSG25832_Shape.zip         BORIS-NRW Immobilienrichtwerte 2026 (Datenlizenz Deutschland Zero 2.0)
  - Gebaeude_nach_Baujahr_Jahrzehnte.zip, Gebaeude_mit_Wohnraum_nach_Energietraeger_der_Heizung.zip,
    Gebaeude_mit_Wohnraum_nach_ueberwiegender_Heizungsart.zip   Zensus 2022 100 m grid (EPSG:3035)

Output tables (data/cevs.duckdb):
  raw.essen_irw_zones        one row per apartment price zone (Teilmarkt 1 = Eigentumswohnungen), with WKT geometry
  raw.essen_zensus_baujahr   100 m grid cells inside Essen, buildings by construction decade, with zone_id
  raw.essen_zensus_energie   100 m grid cells inside Essen, residential buildings by heating energy source, with zone_id
  raw.essen_zensus_heizart   100 m grid cells inside Essen, residential buildings by heating type, with zone_id
"""
from pathlib import Path
import io, os, zipfile
import pandas as pd
import geopandas as gpd
import duckdb

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "raw"
DB = Path(os.environ.get("CEVS_DB", ROOT / "data" / "cevs.duckdb"))  # override with env var CEVS_DB
TMP = ROOT / "data" / "_tmp"


def clean_zensus_counts(s: pd.Series) -> pd.Series:
    """Zensus 2022 publishes "–" for "exactly zero or set to zero" (secrecy rule); empty means none -> 0."""
    return pd.to_numeric(s.fillna("0").astype(str).str.replace("–", "0", regex=False).str.strip(),
                         errors="coerce").fillna(0)


def load_irw() -> gpd.GeoDataFrame:
    TMP.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(RAW / "IRW_EPSG25832_Shape.zip") as z:
        for n in z.namelist():
            if n.startswith("IRW_") and "_Polygon." in n:
                z.extract(n, TMP)
    shp = next(TMP.glob("IRW_*_Polygon.shp"))
    g = gpd.read_file(shp)
    g = g[(g["GENA"] == "Essen") & (g["TEILMA"].astype(str) == "1")].copy()  # 1 = Eigentumswohnungen
    g["zone_id"] = "ESS_" + g["NUMZ"].astype(str)
    if g["zone_id"].duplicated().any():  # some zones are split into several polygons
        g = g.dissolve(by="zone_id", aggfunc="first").reset_index()
    keep = ["zone_id", "NUMZ", "ORTST", "PLZ", "IMRW", "STAG", "BJ", "WHNFL", "TEILMA", "geometry"]
    g = g[[c for c in keep if c in g.columns]].rename(columns={
        "ORTST": "stadtteil", "IMRW": "price_eur_m2", "STAG": "reference_date",
        "BJ": "norm_baujahr", "WHNFL": "norm_wohnflaeche_m2"})
    g["price_eur_m2"] = pd.to_numeric(g["price_eur_m2"], errors="coerce")
    return g


def load_grid(zip_name: str, member_suffix: str, zones_3035: gpd.GeoDataFrame) -> pd.DataFrame:
    xmin, ymin, xmax, ymax = zones_3035.total_bounds
    parts = []
    with zipfile.ZipFile(RAW / zip_name) as z:
        member = next(n for n in z.namelist() if n.endswith(member_suffix))
        with z.open(member) as fh:
            for chunk in pd.read_csv(io.TextIOWrapper(fh, encoding="utf-8", errors="replace"),
                                     sep=";", chunksize=500_000, dtype=str):
                chunk.columns = [c.lower() for c in chunk.columns]
                x = pd.to_numeric(chunk["x_mp_100m"]); y = pd.to_numeric(chunk["y_mp_100m"])
                parts.append(chunk[(x.between(xmin, xmax)) & (y.between(ymin, ymax))])
    df = pd.concat(parts, ignore_index=True)
    for c in df.columns[3:]:
        df[c] = clean_zensus_counts(df[c])
    pts = gpd.GeoDataFrame(df, geometry=gpd.points_from_xy(df["x_mp_100m"].astype(float),
                                                          df["y_mp_100m"].astype(float)), crs=3035)
    joined = gpd.sjoin(pts, zones_3035[["zone_id", "geometry"]], how="inner", predicate="within")
    return pd.DataFrame(joined.drop(columns=["geometry", "index_right"]))


def main():
    DB.parent.mkdir(parents=True, exist_ok=True)
    zones = load_irw()
    print(f"IRW apartment zones in Essen: {len(zones)}")
    zones_3035 = zones.to_crs(3035)
    grids = {
        "essen_zensus_baujahr": ("Gebaeude_nach_Baujahr_Jahrzehnte.zip", "Baujahr_JZ_100m-Gitter.csv"),
        "essen_zensus_energie": ("Gebaeude_mit_Wohnraum_nach_Energietraeger_der_Heizung.zip", "Heizung_100m-Gitter.csv"),
        "essen_zensus_heizart": ("Gebaeude_mit_Wohnraum_nach_ueberwiegender_Heizungsart.zip", "Heizungsart_100m-Gitter.csv"),
    }
    con = duckdb.connect(str(DB))
    con.execute("create schema if not exists raw")
    z = pd.DataFrame(zones.drop(columns="geometry"))
    z["geom_wkt_25832"] = zones.geometry.to_wkt()
    con.register("z", z)
    con.execute("create or replace table raw.essen_irw_zones as select * from z")
    for table, (zip_name, suffix) in grids.items():
        df = load_grid(zip_name, suffix, zones_3035)
        con.register("df", df)
        con.execute(f"create or replace table raw.{table} as select * from df")
        print(f"raw.{table}: {len(df)} grid cells in {df['zone_id'].nunique()} zones")
    con.close()


if __name__ == "__main__":
    main()
