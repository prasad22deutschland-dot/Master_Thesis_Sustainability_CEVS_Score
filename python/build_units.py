"""Build one table of analysis units for all four cities, in a common CRS (EPSG:3035, ETRS89-LAEA).

  Amsterdam : CBS buurt 2025 (land)                 raw.ams_buurt_geom      EPSG:28992
  Essen     : BORIS-NRW apartment price zone 2026   raw.essen_irw_zones     EPSG:25832
  Madrid    : barrio municipal                      raw.mad_barrio_geom     EPSG:25830
  Warsaw    : cadastral precinct (obreb) with >= MIN_SALES sales; no open polygon layer was used, so the
              unit shape is the convex hull of its sale locations buffered by 100 m        EPSG:2180

Output: raw.units (unit_id, city, unit_name, area_km2, geom_wkt_3035) and $CEVS_WORK/units.parquet (GeoParquet)
"""
from pathlib import Path
import os
import pandas as pd
import geopandas as gpd
from shapely import wkt
import duckdb

ROOT = Path(__file__).resolve().parents[1]
DB = Path(os.environ.get("CEVS_DB", ROOT / "data" / "cevs.duckdb"))
WORK = Path(os.environ.get("CEVS_WORK", ROOT / "data"))
MIN_SALES = 20


def from_wkt(df, col, crs):
    return gpd.GeoDataFrame(df.drop(columns=col), geometry=df[col].map(wkt.loads), crs=crs)


def main():
    con = duckdb.connect(str(DB))
    ams = from_wkt(con.sql("select buurt_code unit_id, buurt_name unit_name, geom_wkt_28992 from raw.ams_buurt_geom").df(),
                   "geom_wkt_28992", 28992)
    ams["city"] = "Amsterdam"
    ess = from_wkt(con.sql("select zone_id unit_id, stadtteil unit_name, geom_wkt_25832 from raw.essen_irw_zones").df(),
                   "geom_wkt_25832", 25832)
    ess["city"] = "Essen"
    mad = from_wkt(con.sql("select barrio_code unit_id, barrio_name unit_name, geom_wkt_25830 from raw.mad_barrio_geom").df(),
                   "geom_wkt_25830", 25830)
    mad["city"] = "Madrid"
    s = con.sql(f"""select precinct_code, district_code, x_2180, y_2180 from raw.waw_sales
                    where precinct_code in (select precinct_code from raw.waw_sales group by 1 having count(*) >= {MIN_SALES})
                      and x_2180 is not null""").df()
    pts = gpd.GeoDataFrame(s, geometry=gpd.points_from_xy(s.x_2180, s.y_2180), crs=2180)
    waw = pts.dissolve(by="precinct_code", aggfunc="first").reset_index()
    waw["geometry"] = waw.geometry.convex_hull.buffer(100)
    waw = waw.rename(columns={"precinct_code": "unit_id", "district_code": "unit_name"})[["unit_id", "unit_name", "geometry"]]
    waw["city"] = "Warsaw"

    units = pd.concat([g.to_crs(3035)[["unit_id", "unit_name", "city", "geometry"]] for g in (ams, ess, mad, waw)],
                      ignore_index=True)
    units = gpd.GeoDataFrame(units, geometry="geometry", crs=3035)
    units["geometry"] = units.geometry.make_valid()
    units["area_km2"] = units.geometry.area / 1e6
    WORK.mkdir(parents=True, exist_ok=True)
    units.to_parquet(WORK / "units.parquet")
    out = pd.DataFrame(units.drop(columns="geometry"))
    out["geom_wkt_3035"] = units.geometry.to_wkt()
    con.register("u", out)
    con.execute("create or replace table raw.units as select * from u")
    print(units.groupby("city").agg(n=("unit_id", "count"), median_km2=("area_km2", "median")).round(3))
    con.close()


if __name__ == "__main__":
    main()
