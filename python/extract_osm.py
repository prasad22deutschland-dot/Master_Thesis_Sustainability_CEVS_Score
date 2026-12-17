"""Extract location features from Geofabrik OpenStreetMap extracts (ODbL, (c) OpenStreetMap contributors).

For one city at a time, keeps only features inside the city's analysis units (bbox + 1 km):
  points : transit_stop, rail_station, school, health, supermarket  (nodes, and centroids of tagged areas)
  areas  : green (parks, gardens, forests, grass, recreation grounds, woods)

Usage: python extract_osm.py <City>
Output: $CEVS_WORK/osm_points_<city>.parquet, $CEVS_WORK/osm_green_<city>.parquet  (EPSG:4326)
"""
from pathlib import Path
import os, sys, time
import osmium
import pandas as pd
import geopandas as gpd
from shapely import wkb as swkb

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "raw"
WORK = Path(os.environ.get("CEVS_WORK", ROOT / "data"))
PBF = {"Amsterdam": "noord-holland", "Essen": "duesseldorf-regbez", "Madrid": "madrid", "Warsaw": "mazowieckie"}


def classify(tags):
    t = dict(tags)
    if t.get("railway") in ("station", "halt") or t.get("station") == "subway":
        return "rail_station"
    if (t.get("highway") == "bus_stop" or t.get("railway") == "tram_stop"
            or t.get("public_transport") == "platform"):
        return "transit_stop"
    if t.get("amenity") in ("school", "kindergarten"):
        return "school"
    if t.get("amenity") in ("doctors", "clinic", "hospital", "pharmacy"):
        return "health"
    if t.get("shop") == "supermarket":
        return "supermarket"
    return None


def is_green(tags):
    t = dict(tags)
    return (t.get("leisure") in ("park", "garden", "nature_reserve", "recreation_ground")
            or t.get("landuse") in ("forest", "grass", "recreation_ground", "meadow", "village_green")
            or t.get("natural") == "wood")


def main(city):
    t0 = time.time()
    units = gpd.read_parquet(WORK / "units.parquet")
    u = units[units.city == city].to_crs(4326)
    minx, miny, maxx, maxy = u.total_bounds
    pad = 0.015  # ~1 km
    box = osmium.osm.Box(osmium.osm.Location(minx - pad, miny - pad), osmium.osm.Location(maxx + pad, maxy + pad))
    pbf = next(RAW.glob(f"{PBF[city]}-*.osm.pbf"))
    fab = osmium.geom.WKBFactory()
    pts, green = [], []
    fp = (osmium.FileProcessor(str(pbf))
          .with_areas()
          .with_filter(osmium.filter.KeyFilter("railway", "station", "highway", "public_transport",
                                               "amenity", "shop", "leisure", "landuse", "natural")))
    for obj in fp:
        if obj.is_node():
            if not box.contains(obj.location):
                continue
            c = classify(obj.tags)
            if c:
                pts.append((c, obj.location.lon, obj.location.lat))
        elif obj.is_area():
            g = is_green(obj.tags); c = classify(obj.tags)
            if not (g or c):
                continue
            try:
                geom = swkb.loads(fab.create_multipolygon(obj), hex=True)
            except Exception:
                continue
            cx, cy = geom.centroid.x, geom.centroid.y
            if not (minx - pad <= cx <= maxx + pad and miny - pad <= cy <= maxy + pad):
                continue
            if g:
                green.append(geom)
            if c:
                pts.append((c, cx, cy))
    p = pd.DataFrame(pts, columns=["category", "lon", "lat"])
    gpd.GeoDataFrame(p, geometry=gpd.points_from_xy(p.lon, p.lat), crs=4326).to_parquet(WORK / f"osm_points_{city.lower()}.parquet")
    gpd.GeoDataFrame(geometry=green, crs=4326).to_parquet(WORK / f"osm_green_{city.lower()}.parquet")
    print(city, p.category.value_counts().to_dict(), "green areas:", len(green), f"{time.time()-t0:.0f}s")


if __name__ == "__main__":
    main(sys.argv[1])
