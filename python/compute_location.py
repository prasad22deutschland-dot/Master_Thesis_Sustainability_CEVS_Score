"""Location indicators per analysis unit (all four cities), measured from the unit centroid so that units of
different size are comparable:
  transit_stops_500m      public transport stops / platforms within 500 m
  dist_rail_km            distance to the nearest rail / metro station
  dist_school_km, dist_health_km, dist_supermarket_km
  green_share_500m        share of the 500 m circle covered by OSM green areas (parks, forest, grass ...)
  dist_center_km          distance to the city centre (control variable for centrality)
Output: raw.unit_location
"""
from pathlib import Path
import os
import pandas as pd
import geopandas as gpd
import duckdb

ROOT = Path(__file__).resolve().parents[1]
DB = Path(os.environ.get("CEVS_DB", ROOT / "data" / "cevs.duckdb"))
WORK = Path(os.environ.get("CEVS_WORK", ROOT / "data"))
CENTRES = {  # lon, lat of a conventional city-centre point
    "Amsterdam": (4.8932, 52.3731),   # Dam square
    "Essen": (7.0130, 51.4556),       # Kennedyplatz
    "Madrid": (-3.7038, 40.4168),     # Puerta del Sol
    "Warsaw": (21.0067, 52.2318),     # Palace of Culture and Science
}


def main():
    units = gpd.read_parquet(WORK / "units.parquet")  # EPSG:3035 (metres)
    out = []
    for city, u in units.groupby("city"):
        c = u[["unit_id"]].copy()
        cent = gpd.GeoDataFrame(c, geometry=u.geometry.representative_point(), crs=3035)
        pts = gpd.read_parquet(WORK / f"osm_points_{city.lower()}.parquet").to_crs(3035)
        circ = cent.copy(); circ["geometry"] = cent.buffer(500)
        stops = pts[pts.category == "transit_stop"]
        n = gpd.sjoin(stops, circ, predicate="within").groupby("unit_id").size()
        c["transit_stops_500m"] = c.unit_id.map(n).fillna(0).astype(int)
        for cat, col in [("rail_station", "dist_rail_km"), ("school", "dist_school_km"),
                         ("health", "dist_health_km"), ("supermarket", "dist_supermarket_km")]:
            near = gpd.sjoin_nearest(cent, pts[pts.category == cat][["geometry"]], distance_col="d")
            c[col] = c.unit_id.map(near.groupby("unit_id")["d"].min() / 1000).round(3)
        green = gpd.read_parquet(WORK / f"osm_green_{city.lower()}.parquet").to_crs(3035)
        green = green[green.geometry.is_valid | True]
        green["geometry"] = green.geometry.make_valid()
        gi = gpd.overlay(circ, green, how="intersection", keep_geom_type=True)
        gi = gi.dissolve(by="unit_id")  # avoid double counting overlapping green polygons
        c["green_share_500m"] = c.unit_id.map(gi.geometry.area / (3.14159265 * 500 ** 2)).fillna(0).clip(0, 1).round(4)
        centre = gpd.GeoSeries(gpd.points_from_xy([CENTRES[city][0]], [CENTRES[city][1]]), crs=4326).to_crs(3035).iloc[0]
        c["dist_center_km"] = (cent.distance(centre) / 1000).round(3).values
        c["city"] = city
        out.append(c)
        print(city, c.drop(columns=["unit_id", "city"]).median().round(3).to_dict())
    df = pd.concat(out, ignore_index=True)
    con = duckdb.connect(str(DB))
    con.register("df", df)
    con.execute("create or replace table raw.unit_location as select * from df")
    con.close()


if __name__ == "__main__":
    main()
