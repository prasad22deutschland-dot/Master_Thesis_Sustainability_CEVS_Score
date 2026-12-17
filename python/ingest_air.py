"""Air quality from official monitoring stations, reference year 2024 (EEA interpolated maps were unavailable).

Sources (in ../raw):
  Amsterdam  air_stations_amsterdam_2024.csv  Luchtmeetnet open API (RIVM/GGD Amsterdam), hourly values 2024 averaged
  Essen      air_stations_essen_2024.csv      Umweltbundesamt Air Data API v3, annual balances 2024
  Madrid     air_stations_madrid_2024.csv     Ayuntamiento de Madrid, daily values 2024 (valid days only)
  Warsaw     Statystyki z lat 2000-2025.xlsx + Metadane oraz kody stacji i stanowisk pomiarowych.xlsx (GIOS)

Output: raw.air_stations  (city, station_id, station_name, station_class, lon, lat, pollutant, annual_mean_ugm3)
station_class: traffic | background | industrial | other
"""
from pathlib import Path
import os
import pandas as pd
import duckdb

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "raw"
DB = Path(os.environ.get("CEVS_DB", ROOT / "data" / "cevs.duckdb"))
WARSAW_BBOX = (20.80, 52.06, 21.33, 52.40)  # lon/lat, city + ~5 km
MIN_COMPLETENESS = 75.0                       # % of the year


def station_class(raw_type: str) -> str:
    t = str(raw_type).lower()
    if any(k in t for k in ("traffic", "tráfico", "trafico", "komunikacyj")):
        return "traffic"
    if any(k in t for k in ("industr", "przemysł", "przemysl")):
        return "industrial"
    if any(k in t for k in ("background", "fondo", "suburbana", "tło", "tlo", "municipal", "regional")):
        return "background"
    return "other"


def warsaw_from_gios() -> pd.DataFrame:
    meta = pd.read_excel(RAW / "Metadane oraz kody stacji i stanowisk pomiarowych.xlsx", sheet_name="STACJE")
    meta = meta.rename(columns={"Kod stacji": "station_id", "Nazwa stacji": "station_name", "Typ stacji": "raw_type",
                                "WGS84 φ N": "lat", "WGS84 λ E": "lon"})
    rows = []
    for sheet, pol in [("NO2", "NO2"), ("PM2,5", "PM25")]:
        s = pd.read_excel(RAW / "Statystyki z lat 2000-2025.xlsx", sheet_name=sheet, skiprows=[1])
        s.columns = [str(c).strip() for c in s.columns]
        s = s[(s["Rok"] == 2024) & (s["Kompletność"] >= MIN_COMPLETENESS)]
        # one value per station: the series with the highest completeness (1-hour or 24-hour sampler)
        s = s.sort_values("Kompletność", ascending=False).drop_duplicates("Kod stacji")
        s = s.merge(meta, left_on="Kod stacji", right_on="station_id")
        x0, y0, x1, y1 = WARSAW_BBOX
        s = s[s.lon.between(x0, x1) & s.lat.between(y0, y1)]
        rows.append(pd.DataFrame({"city": "Warsaw", "station_id": s.station_id, "station_name": s.station_name,
                                  "raw_type": s.raw_type, "lon": s.lon, "lat": s.lat, "pollutant": pol,
                                  "annual_mean_ugm3": s["Średnia"].round(2)}))
    return pd.concat(rows, ignore_index=True)


def main():
    frames = []
    for city, f, type_col in [("Amsterdam", "air_stations_amsterdam_2024.csv", "station_type"),
                              ("Essen", "air_stations_essen_2024.csv", "station_type"),
                              ("Madrid", "air_stations_madrid_2024.csv", "station_type")]:
        p = RAW / f
        if not p.exists():
            print(f"WARNING: {f} missing - {city} gets no air-quality values")
            continue
        d = pd.read_csv(p)
        frames.append(d.rename(columns={type_col: "raw_type"})[
            ["city", "station_id", "station_name", "raw_type", "lon", "lat", "pollutant", "annual_mean_ugm3"]])
    if (RAW / "Statystyki z lat 2000-2025.xlsx").exists():
        frames.append(warsaw_from_gios())
    df = pd.concat(frames, ignore_index=True).dropna(subset=["annual_mean_ugm3", "lon", "lat"])
    df["station_class"] = df["raw_type"].map(station_class)
    con = duckdb.connect(str(DB))
    con.execute("create schema if not exists raw")
    con.register("df", df)
    con.execute("create or replace table raw.air_stations as select * from df")
    con.close()
    print(df.groupby(["city", "pollutant", "station_class"]).size().unstack(fill_value=0))


if __name__ == "__main__":
    main()
