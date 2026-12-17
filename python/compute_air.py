"""Interpolate 2024 station annual means (raw.air_stations) to every analysis unit with inverse-distance
weighting (IDW, power 2, up to 8 nearest stations within 15 km of the unit centre, per city).

Two variants per pollutant:
  <pol>_idw_all         all stations (traffic stations sit at kerbside -> overstates neighbourhood air)
  <pol>_idw_background  background (+ industrial) stations only - the preferred neighbourhood measure;
                        falls back to all stations if a city has fewer than 3 background stations
  <pol>_nearest_km      distance to the nearest station used (data-sparsity indicator)
Output: raw.unit_air
"""
from pathlib import Path
import os
import numpy as np
import pandas as pd
import geopandas as gpd
import duckdb

ROOT = Path(__file__).resolve().parents[1]
DB = Path(os.environ.get("CEVS_DB", ROOT / "data" / "cevs.duckdb"))
WORK = Path(os.environ.get("CEVS_WORK", ROOT / "data"))
POWER, K, MAX_KM, MIN_BG = 2, 8, 15.0, 3


def idw(unit_xy: np.ndarray, st_xy: np.ndarray, values: np.ndarray, power=POWER, k=K, max_km=MAX_KM):
    """Return (estimate, nearest distance km) for each unit point. Coordinates in metres."""
    d = np.sqrt(((unit_xy[:, None, :] - st_xy[None, :, :]) ** 2).sum(-1)) / 1000.0
    est, near = np.full(len(unit_xy), np.nan), d.min(axis=1)
    for i in range(len(unit_xy)):
        order = np.argsort(d[i])[:k]
        order = order[d[i, order] <= max_km]
        if len(order) == 0:
            continue
        di = np.maximum(d[i, order], 0.05)  # a station inside the unit: 50 m floor avoids division by zero
        w = 1.0 / di ** power
        est[i] = float((w * values[order]).sum() / w.sum())
    return est, near


def main():
    units = gpd.read_parquet(WORK / "units.parquet")
    con = duckdb.connect(str(DB))
    st = con.sql("select * from raw.air_stations").df()
    out = []
    for city, u in units.groupby("city"):
        res = pd.DataFrame({"unit_id": u.unit_id.values, "city": city})
        pts = u.geometry.representative_point()
        uxy = np.c_[pts.x, pts.y]
        for pol in ("NO2", "PM25"):
            s = st[(st.city == city) & (st.pollutant == pol)]
            if s.empty:
                continue
            sg = gpd.GeoSeries(gpd.points_from_xy(s.lon, s.lat), crs=4326).to_crs(3035)
            sxy, val = np.c_[sg.x, sg.y], s.annual_mean_ugm3.values
            res[f"{pol.lower()}_idw_all"], res[f"{pol.lower()}_nearest_km"] = idw(uxy, sxy, val)
            bg = (s.station_class != "traffic").values
            if bg.sum() >= MIN_BG:
                res[f"{pol.lower()}_idw_background"], _ = idw(uxy, sxy[bg], val[bg])
            else:
                res[f"{pol.lower()}_idw_background"] = res[f"{pol.lower()}_idw_all"]
            print(f"{city:9s} {pol:4s} stations={len(s):2d} (background {bg.sum():2d})  "
                  f"background-IDW range {np.nanmin(res[f'{pol.lower()}_idw_background']):5.1f}-"
                  f"{np.nanmax(res[f'{pol.lower()}_idw_background']):5.1f} µg/m³")
        out.append(res)
    df = pd.concat(out, ignore_index=True)
    con.register("df", df)
    con.execute("create or replace table raw.unit_air as select * from df")
    con.close()


if __name__ == "__main__":
    main()
