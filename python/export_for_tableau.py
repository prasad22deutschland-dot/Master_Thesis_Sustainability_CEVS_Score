"""Export the dbt mart for Tableau.

  data/tableau/cevs_unit_features.csv     one row per unit (all indicators + CEVS scores) - for Tableau tables/charts
  data/tableau/cevs_units.geojson         unit shapes (EPSG:4326) with the same fields - for Tableau maps
  data/tableau/cevs_pillars_long.csv      one row per unit x pillar (score, s1 weight, contribution) - pillar breakdown
Both unit files carry price_index_city (100 = city median) and price_pctile_city, because price measures differ by city.

Usage: python python/export_for_tableau.py --target postgres|local
  postgres : reads <POSTGRES_SCHEMA>.fct_unit_features, fct_unit_cevs and raw_units from the course server (.env)
  local    : reads the same tables from the local DuckDB mirror (CEVS_LOCAL_DB)
"""
from pathlib import Path
import argparse, os
import pandas as pd
import geopandas as gpd
from shapely import wkt

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "tableau"


CEVS_COLS = "s_building_energy, s_flood, s_transition, s_transit, s_rail, s_school, s_health, s_supermarket, " \
            "s_green, s_no2, s_pm25, pillar_building, pillar_banking, pillar_location, " \
            "cevs_s1, cevs_s2, cevs_s3, grade_s1, grade_s2, grade_s3"


def read_tables(target):
    if target == "postgres":
        from publish_to_postgres import engine_from_env
        engine, schema = engine_from_env()
        feats = pd.read_sql(f'select * from "{schema}".fct_unit_features', engine)
        cevs = pd.read_sql(f'select unit_id, {CEVS_COLS} from "{schema}".fct_unit_cevs', engine)
        units = pd.read_sql(f'select unit_id, geom_wkt_3035 from "{schema}".raw_units', engine)
    else:
        import duckdb
        db = Path(os.environ.get("CEVS_LOCAL_DB", ROOT / "data" / "cevs_local.duckdb"))
        con = duckdb.connect(str(db), read_only=True)
        feats = con.sql("select * from main.fct_unit_features").df()
        cevs = con.sql(f"select unit_id, {CEVS_COLS} from main.fct_unit_cevs").df()
        units = con.sql("select unit_id, geom_wkt_3035 from main.raw_units").df()
        con.close()
    return feats.merge(cevs, on="unit_id", how="left", validate="1:1"), units


PILLARS = ["building", "banking", "location"]
WEIGHTS_S1 = {"building": 0.45, "banking": 0.30, "location": 0.25}  # must match cevs_scenarios.s1 in dbt_project.yml


def add_price_fields(feats):
    """Price on a common scale within each city (price measures differ by city):
    price_index_city = 100 x price / city median; price_pctile_city = 0-100 rank within city."""
    f = feats.copy()
    by_city = f.groupby("city")["price_eur_m2"]
    f["price_index_city"] = 100 * f["price_eur_m2"] / by_city.transform("median")
    f["price_pctile_city"] = 100 * by_city.rank(pct=True)
    return f


def pillars_long(feats):
    """One row per unit x pillar, with the pillar's weighted contribution to CEVS s1 (for stacked bars)."""
    long = feats.melt(id_vars=["unit_id", "city", "unit_name", "cevs_s1", "grade_s1"],
                      value_vars=[f"pillar_{p}" for p in PILLARS], var_name="pillar", value_name="pillar_score")
    long["pillar"] = long["pillar"].str.removeprefix("pillar_").str.capitalize()
    long["weight_s1"] = long["pillar"].str.lower().map(WEIGHTS_S1)
    long["contribution_s1"] = long["weight_s1"] * long["pillar_score"]
    return long


def main(target):
    feats, units = read_tables(target)
    feats = add_price_fields(feats)
    OUT.mkdir(parents=True, exist_ok=True)
    feats.to_csv(OUT / "cevs_unit_features.csv", index=False)
    pillars_long(feats).to_csv(OUT / "cevs_pillars_long.csv", index=False)
    g = gpd.GeoDataFrame(units[["unit_id"]], geometry=units["geom_wkt_3035"].map(wkt.loads), crs=3035)
    g = g.merge(feats, on="unit_id", how="inner").to_crs(4326)
    g["geometry"] = g.geometry.simplify(0.00005)  # ~5 m, keeps the file light for Tableau
    # write the text ourselves (overwrites in place; GDAL would delete + recreate the file)
    (OUT / "cevs_units.geojson").write_text(g.to_json(na="null", drop_id=True), encoding="utf-8")
    print(f"Tableau export: {len(feats)} units -> {OUT}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--target", choices=["postgres", "local"], default="postgres")
    main(ap.parse_args().target)
