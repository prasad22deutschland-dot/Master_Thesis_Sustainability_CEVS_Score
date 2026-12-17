"""River flood exposure per analysis unit from the JRC/Copernicus EMS river flood hazard map, 1-in-100-year
return period (Europe_RP100_filled_depth.tif, v3.1.1, ~90 m, EPSG:4326, ODbL).
  flood_share_rp100   share of the unit's area that is inundated (depth > 0) in a 1-in-100-year river flood
  flood_mean_depth_m  mean water depth over the inundated part (0 if none)
Permanent water bodies (canals, rivers, lakes) are patched into the JRC maps; if
Europe_permanent_water_bodies.tif is present they are removed, so only land that floods is counted.
Note: river (fluvial) flooding only - pluvial and coastal flooding are not covered, and the JRC maps do not
model local flood defences (dikes), so exposure in protected areas such as Amsterdam is overstated.
Output: raw.unit_flood
"""
from pathlib import Path
import os
import numpy as np
import pandas as pd
import geopandas as gpd
import rasterio
from rasterio.windows import from_bounds
from rasterio.features import geometry_mask
import duckdb

ROOT = Path(__file__).resolve().parents[1]
DB = Path(os.environ.get("CEVS_DB", ROOT / "data" / "cevs.duckdb"))
WORK = Path(os.environ.get("CEVS_WORK", ROOT / "data"))
TIF = ROOT / "raw" / "Europe_RP100_filled_depth.tif"
WATER = ROOT / "raw" / "Europe_permanent_water_bodies.tif"  # JRC layer used to patch the hazard maps


def wet_land(depth: np.ndarray, nodata, water=None) -> np.ndarray:
    """Pixels flooded (depth > 0, not nodata) that are not permanent water (water layer: 1 = water, NaN else)."""
    wet = (depth > 0) & (depth != nodata)
    if water is not None:
        wet &= ~(water == 1)
    return wet


def main():
    units = gpd.read_parquet(WORK / "units.parquet").to_crs(4326)
    rows = []
    water_src = rasterio.open(WATER) if WATER.exists() else None
    print("permanent water mask:", "applied" if water_src else "NOT available - water bodies count as flooded")
    with rasterio.open(TIF) as src:
        for city, u in units.groupby("city"):
            minx, miny, maxx, maxy = u.total_bounds
            win = from_bounds(minx, miny, maxx, maxy, src.transform).round_offsets().round_lengths()
            arr = src.read(1, window=win)
            tr = src.window_transform(win)
            water = None
            if water_src is not None:
                wwin = from_bounds(*src.window_bounds(win), water_src.transform).round_offsets().round_lengths()
                water = water_src.read(1, window=wwin, boundless=True, fill_value=0)[:arr.shape[0], :arr.shape[1]]
            wet = wet_land(arr, src.nodata, water)
            for uid, geom in zip(u.unit_id, u.geometry):
                inside = ~geometry_mask([geom], out_shape=arr.shape, transform=tr, all_touched=False)
                if inside.sum() == 0:  # unit smaller than one pixel: use the pixel under its centre
                    inside = ~geometry_mask([geom.representative_point().buffer(0.0005)], out_shape=arr.shape,
                                            transform=tr, all_touched=True)
                n = inside.sum(); w = (wet & inside).sum()
                rows.append((uid, city, w / n if n else np.nan,
                             float(arr[wet & inside].mean()) if w else 0.0))
            sub = pd.DataFrame([r for r in rows if r[1] == city], columns=["u", "c", "s", "d"])
            print(city, f"units with any RP100 flooding: {(sub.s > 0).mean():.1%}, mean share {sub.s.mean():.3f}")
    df_note = "water_masked" if water_src is not None else "water_not_masked"
    df = pd.DataFrame(rows, columns=["unit_id", "city", "flood_share_rp100", "flood_mean_depth_m"])
    con = duckdb.connect(str(DB))
    df["flood_method"] = df_note
    con.register("df", df)
    con.execute("create or replace table raw.unit_flood as select * from df")
    con.close()


if __name__ == "__main__":
    main()
