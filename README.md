# CEVS on real data — ESG and residential prices in Amsterdam, Essen, Madrid and Warsaw

**Status:** work in progress (Dec 2026 – Feb 2027) · Author: Prasad Natuskar

## Why this project
My MBA thesis (FOM Hochschule, 2025) designed the **Composite ESG Valuation Score (CEVS)**, a 0–100 score that combines
building-level energy performance, bank-relevant climate and transition risk, and location quality, and tested
it on a *synthetic* dataset. This project rebuilds the framework on **real open data** for the same four cities,
using a reproducible data pipeline, and reports what the real data actually shows.

## Unit of analysis
Open data that links each home's energy certificate to its sale price does not exist in Germany, Spain or Poland,
so the analysis runs at **neighbourhood / price-zone level**:

| City | Unit | Price measure | Energy performance |
|---|---|---|---|
| Amsterdam | CBS *buurt* (2025) | Average WOZ value (CBS Kerncijfers wijken en buurten 2025) | Real energy labels (EP-Online) |
| Essen | BORIS-NRW apartment price zone (2026) | Immobilienrichtwert, EUR/m² (expert value derived from sales) | Proxy: Zensus 2022 building age + heating source |
| Madrid | *barrio* (131) | Average cadastral value per built m² (Panel de indicadores 2026, values 2025) | Proxy: average construction year |
| Warsaw | cadastral precinct (686 with ≥ 20 sales) | Median sale price per m², 2023–2026 (GUGiK RCN, 92k sales) | Proxy: share of new-build sales |

Price measures differ by city, so models use city fixed effects or within-city standardisation.

## Pipeline
```
raw/ (downloads, not in git)
  └─ python/  ingest + spatial processing (geopandas, rasterio, pyosmium, DuckDB)  → data/raw_tables/*.parquet
       └─ publish_to_postgres.py  → PostgreSQL raw_* tables
            └─ dbt: stg_* → int_* → fct_unit_features → fct_unit_cevs (CEVS scoring; 47 models + data tests)
                 └─ notebooks (OLS + spatial models) → Tableau dashboard
```
Python logic is covered by pytest (`python -m pytest`), data by dbt tests. The dbt models use portable SQL
(macros in `dbt/macros/portable.sql`) and run unchanged on PostgreSQL and DuckDB.

**Run everything:** `python pipeline.py` (course PostgreSQL) or `python pipeline.py --target local` (offline).
The project is set up for Claude in VS Code (`CLAUDE.md`, slash commands in `.claude/commands/`). See **SETUP.md**.

## Data sources and licences
- BORIS-NRW Immobilienrichtwerte — Datenlizenz Deutschland Zero 2.0
- Zensus 2022 Gitterdaten (Statistische Ämter des Bundes und der Länder) — Datenlizenz Deutschland Namensnennung 2.0
- CBS Kerncijfers wijken en buurten 2025; Wijk- en Buurtkaart 2025 v2 (source: CBS and Kadaster); Buurt/wijk/gemeente per postcode-huisnummer — CC BY 4.0
- EP-Online openbare data energielabels (RVO)
- Ayuntamiento de Madrid, Panel de indicadores de distritos y barrios; Barrios municipales — CC BY 4.0
- GUGiK, Rejestr Cen Nieruchomości (WFS mapy.geoportal.gov.pl/wss/service/rcn)
- © OpenStreetMap contributors (ODbL), extracts by Geofabrik
- JRC / Copernicus EMS, River flood hazard maps for Europe and the Mediterranean Basin (ODbL)
- Air quality 2024 annual means: Luchtmeetnet (RIVM / GGD Amsterdam), Umweltbundesamt, Ayuntamiento de Madrid
  (Calidad del aire), GIOŚ (Główny Inspektorat Ochrony Środowiska)

## Findings so far
- **Essen:** BORIS reference values describe a *standard* apartment (fixed build year and size) per zone, so they
  measure **location value** and deliberately strip out building characteristics. As expected, zone prices barely
  correlate with the share of old or fossil-heated buildings (Spearman ≈ 0.0–0.1). In Essen the building pillar can
  only be judged as a risk indicator, not as a price driver — a limitation the synthetic thesis data could not reveal.

- **Amsterdam:** 96% of energy labels (373,001 of 388,052) were matched to a 2025 *buurt* through the CBS
  postcode-house-number table; label coverage is about 73% of dwellings in the median buurt (421 of 517 buurten
  have 30+ labels and a published WOZ value). The raw correlation runs the "wrong" way: buurten with more
  E–G labels have *higher* prices (Spearman +0.43), because the historic centre combines old, poorly insulated
  buildings with the best locations. Separating the building effect from location is the job of the regression
  with location controls, which is the next step.

- **All four cities — the centrality trap:** raw correlations between price and the building proxy are negative
  everywhere (Spearman −0.04 to −0.37), and green space also correlates negatively with price. Newer, more
  efficient and greener housing sits further from the centre, where land is cheaper. Distance to the centre
  correlates with price at −0.67 (Amsterdam), −0.69 (Warsaw) and −0.44 (Madrid). **Essen is different (+0.05):**
  its price gradient runs north–south (the A40 "social equator"), not centre–periphery, so it needs a
  north–south control. Any ESG price effect must be estimated with these location controls in place.

- **CEVS vs price (models, `notebooks/03_models.ipynb`):** without controls, a 10-point higher CEVS goes with a 2.5 %
  *lower* price. With city fixed effects and location controls (distance to centre; northing in Essen) the effect
  is zero (−0.3 % per 10 points, p = 0.49), under all three thesis weightings. Only the location pillar is priced
  (+3.2 % per 10 points, mostly Warsaw). The banking pillar's transition-risk part (poor labels, fossil heating)
  has a *negative* sign in Amsterdam and Essen, because old stock lies in sought-after areas. Residuals are
  strongly spatially clustered (Moran's I 0.26–0.73). Spatial lag/error models leave a small positive CEVS effect in
  Essen (+0.7 to +1.3 %) and a weak one in Madrid; none in Amsterdam or Warsaw. **On real neighbourhood data the
  composite score does not carry a robust price premium.**

## Location pillar (all cities)
OpenStreetMap (Geofabrik extracts, 15 Dec 2026, ODbL): public-transport stops within 500 m, distance to the nearest
rail/metro station, school, health facility and supermarket, and green-space share within 500 m — all measured from
each unit's centre. Flood: JRC/Copernicus EMS river flood hazard map, 1-in-100-year return period (v3.1.1, ODbL);
share of each unit that floods. River floods only; local dikes are not modelled, so Amsterdam is overstated.

## Air quality
EEA's interpolated maps were offline (Dec 2026), so NO₂ and PM2.5 come from official monitoring stations, 2024
annual means: Luchtmeetnet / RIVM / GGD Amsterdam (17 NO₂, 9 PM2.5 stations), Umweltbundesamt (Essen area, 23 / 8),
Ayuntamiento de Madrid (24 / 8), GIOŚ (Warsaw, 6 / 9). Values are interpolated to each unit with inverse-distance
weighting from background stations (kerbside traffic stations overstate neighbourhood air; an all-stations variant
is kept). Coverage is thin in places — Essen's background NO₂ barely varies (17.7–20.0 µg/m³) and Warsaw has one
traffic NO₂ station — so air quality carries limited within-city signal.

## Limitations
Neighbourhood-level (ecological) analysis; energy proxies outside Amsterdam; different price measures per city;
weights from the thesis literature review, not from an expert panel.
