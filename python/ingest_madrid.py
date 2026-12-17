"""Ingest Madrid raw data into DuckDB (schema raw).

Sources (in ../raw):
  - 300087-0-indicadores-distritos-csv.csv   Panel de indicadores de distritos y barrios (datos.madrid.es, CC BY 4.0)
  - Barrios.zip                              Barrios municipales de Madrid, shapefile (EPSG:25830)

Output tables:
  raw.mad_barrio_indicators   one row per barrio, latest panel (wide: one column per indicator)
  raw.mad_barrio_geom         one row per barrio, WKT geometry in EPSG:25830
"""
from pathlib import Path
import os
import pandas as pd
import geopandas as gpd
import duckdb

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "raw"
DB = Path(os.environ.get("CEVS_DB", ROOT / "data" / "cevs.duckdb"))

INDICATORS = {
    "Valor catastral medio por inmueble de uso residencial": "avg_cadastral_value_eur",
    "Superficie media construida (m2) inmuebles de uso residencial": "avg_built_area_m2",
    "Año medio de construcción de inmuebles de uso residencial": "avg_build_year",
    "Número de inmuebles de uso residencial": "residential_units",
    "Superficie media de la vivienda (m2) en transacción": "avg_area_sold_m2",
    "Renta media disponible por persona": "avg_disposable_income_eur",
}


def main():
    d = pd.read_csv(RAW / "300087-0-indicadores-distritos-csv.csv", sep=";", encoding="utf-8", dtype=str)
    d.columns = [c.strip() for c in d.columns]
    d = d[d["cod_barrio"].fillna("").str.strip() != ""]
    d["indicador_completo"] = d["indicador_completo"].str.strip()
    d = d[d["indicador_completo"].isin(INDICATORS)]
    latest = d["Periodo panel"].max()
    d = d[d["Periodo panel"] == latest].copy()
    d["value"] = pd.to_numeric(d["valor_indicador"].str.replace(".", "", regex=False)
                               .str.replace(",", ".", regex=False), errors="coerce")
    wide = d.pivot_table(index=["cod_distrito", "distrito", "cod_barrio", "barrio"],
                         columns="indicador_completo", values="value", aggfunc="first").reset_index()
    wide = wide.rename(columns=INDICATORS)
    years = d.groupby("indicador_completo")["año"].first().rename(index=INDICATORS).to_dict()
    wide["panel_period"] = latest
    wide["value_year_cadastral"] = years.get("avg_cadastral_value_eur")
    wide["barrio_code"] = "MAD_" + wide["cod_barrio"].str.strip().str.lstrip("0")

    g = gpd.read_file(f"zip://{RAW / 'Barrios.zip'}")
    geom = pd.DataFrame({"barrio_code": "MAD_" + g["COD_BAR"].astype(str).str.strip().str.lstrip("0"),
                         "barrio_name": g["NOMBRE"], "geom_wkt_25830": g.geometry.to_wkt()})

    con = duckdb.connect(str(DB))
    con.execute("create schema if not exists raw")
    con.register("w", wide); con.execute("create or replace table raw.mad_barrio_indicators as select * from w")
    con.register("g", geom); con.execute("create or replace table raw.mad_barrio_geom as select * from g")
    print(f"raw.mad_barrio_indicators: {len(wide)} barrios (panel {latest}, cadastral value year {years.get('avg_cadastral_value_eur')})")
    print(f"raw.mad_barrio_geom: {len(geom)} barrios; codes matched: {wide['barrio_code'].isin(geom['barrio_code']).sum()}")
    con.close()


if __name__ == "__main__":
    main()
