"""Unit tests for the data-cleaning rules that are easiest to get silently wrong."""
import numpy as np
import pandas as pd
import pytest

from ingest_essen import clean_zensus_counts
from ingest_warsaw import precinct_from_unit_id
from parse_ep_online import in_amsterdam
from extract_osm import classify, is_green
from compute_flood import wet_land
from publish_to_postgres import engine_from_env
from ingest_air import station_class
from compute_air import idw


def test_zensus_dash_means_zero():
    s = pd.Series(["3", "–", None, " 12 "])
    assert clean_zensus_counts(s).tolist() == [3, 0, 0, 12]


def test_warsaw_precinct_code():
    ids = pd.Series(["146510_8.0306.48.1_BUD.13_LOK", "146501_8.0102.7_BUD.1_LOK", "garbage"])
    out = precinct_from_unit_id(ids)
    assert out[0] == "WAW_146510_8.0306"
    assert out[1] == "WAW_146501_8.0102"
    assert pd.isna(out[2])


@pytest.mark.parametrize("pc,expected", [
    ("1011AB", True),    # Amsterdam centre
    ("1119XX", True),    # upper bound
    ("1382AA", True),    # Weesp (part of Amsterdam since 2022)
    ("1120AA", False),
    ("2901PB", False),   # Capelle aan den IJssel
    (None, False), ("", False), ("ABCD", False),
])
def test_amsterdam_postcode_filter(pc, expected):
    assert in_amsterdam(pc) is expected


def test_osm_classification():
    assert classify({"railway": "station"}.items()) == "rail_station"
    assert classify({"station": "subway"}.items()) == "rail_station"
    assert classify({"highway": "bus_stop"}.items()) == "transit_stop"
    assert classify({"amenity": "pharmacy"}.items()) == "health"
    assert classify({"shop": "supermarket"}.items()) == "supermarket"
    assert classify({"amenity": "bench"}.items()) is None
    assert is_green({"leisure": "park"}.items())
    assert not is_green({"landuse": "residential"}.items())


def test_flood_excludes_permanent_water_and_nodata():
    depth = np.array([[0.0, 1.5, -9999.0], [2.0, 0.5, 0.0]])
    water = np.array([[np.nan, 1.0, np.nan], [np.nan, np.nan, np.nan]])
    wet = wet_land(depth, -9999.0, water)
    # 1.5 m pixel is a canal (water layer = 1) -> not counted; nodata never counted
    assert wet.tolist() == [[False, False, False], [True, True, False]]
    assert wet_land(depth, -9999.0).sum() == 3  # without the mask, the canal counts


def test_missing_env_values_stop_the_upload(tmp_path):
    env = tmp_path / ".env"
    env.write_text("POSTGRES_USER = 'u'\n")
    with pytest.raises(SystemExit, match="Missing in .env"):
        engine_from_env(env)


@pytest.mark.parametrize("raw,expected", [
    ("Urbana tráfico", "traffic"), ("urban area / traffic", "traffic"), ("komunikacyjna", "traffic"),
    ("Traffic", "traffic"), ("Urbana fondo", "background"), ("Suburbana", "background"), ("tło", "background"),
    ("Municipal", "background"), ("urban area / industry", "industrial"), ("przemysłowa", "industrial"),
    ("Other", "other"),
])
def test_station_classes(raw, expected):
    assert station_class(raw) == expected


def test_idw_is_weighted_towards_the_nearest_station():
    stations = np.array([[0.0, 0.0], [10_000.0, 0.0]])       # metres
    values = np.array([10.0, 30.0])
    est, near = idw(np.array([[1_000.0, 0.0], [5_000.0, 0.0], [50_000.0, 0.0]]), stations, values)
    assert 10 < est[0] < 11                    # 1 km from the 10-station, 9 km from the 30-station
    assert est[1] == pytest.approx(20.0)       # exactly halfway -> plain average
    assert np.isnan(est[2])                    # > 15 km from every station -> no estimate
    assert near[0] == pytest.approx(1.0)


def test_tableau_price_fields_within_city():
    from export_for_tableau import add_price_fields
    f = pd.DataFrame({"city": ["A", "A", "A", "B", "B"], "price_eur_m2": [100.0, 200.0, 300.0, 10.0, np.nan]})
    out = add_price_fields(f)
    assert out["price_index_city"].round(6).tolist()[:4] == [50.0, 100.0, 150.0, 100.0]
    assert out["price_pctile_city"].iloc[2] == 100.0 and np.isnan(out["price_pctile_city"].iloc[4])


def test_tableau_pillar_weights_match_dbt():
    import yaml
    from pathlib import Path
    from export_for_tableau import WEIGHTS_S1, pillars_long
    cfg = yaml.safe_load((Path(__file__).resolve().parents[1] / "dbt" / "dbt_project.yml").read_text(encoding="utf-8"))
    assert WEIGHTS_S1 == cfg["vars"]["cevs_scenarios"]["s1"]
    f = pd.DataFrame({"unit_id": ["u"], "city": ["A"], "unit_name": ["n"], "cevs_s1": [50.0], "grade_s1": ["C"],
                      "pillar_building": [40.0], "pillar_banking": [60.0], "pillar_location": [56.0]})
    long = pillars_long(f)
    assert len(long) == 3 and abs(long["contribution_s1"].sum() - 0.45 * 40 - 0.30 * 60 - 0.25 * 56) < 1e-9
