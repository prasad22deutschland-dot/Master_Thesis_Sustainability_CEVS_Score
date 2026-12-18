# CEVS on real data: does ESG quality show up in neighbourhood prices?

**Amsterdam · Essen · Madrid · Warsaw** — Prasad Natuskar

My MBA thesis (FOM Hochschule, 2025) designed the **Composite ESG Valuation Score (CEVS)**: a 0–100 score that
combines building energy performance, bank-relevant climate and transition risk, and location quality. The thesis
demonstrated it on *synthetic* data. This project rebuilds the framework on **real open data** for the same four
cities, with a reproducible pipeline (Python → PostgreSQL → dbt → Tableau), and reports what the real data shows.

## Key result
**Not robustly.** Without location controls, a 10-point higher CEVS goes with a **2.5 % lower** price — greener, newer
neighbourhoods tend to be on the periphery. Once distance to the centre is controlled for, the pooled effect is
**−0.3 % per 10 points (p = 0.49)**, under all three weighting scenarios. Only the **location pillar** is clearly priced
(+3.2 % per 10 points). Spatial models leave a small positive CEVS effect in Essen and, weakly, Madrid.
How this compares with the thesis: [docs/thesis_vs_real_data.md](docs/thesis_vs_real_data.md).

## Dashboard
![CEVS dashboard](docs/images/dashboard.png)

**Interactive version on Tableau Public: [CEVS on Real Data](https://public.tableau.com/shared/4Q9H99Y7N)**. Build guide: [docs/tableau_dashboard.md](docs/tableau_dashboard.md).

## Data and unit of analysis
Open data linking a home's energy certificate to its sale price does not exist in Germany, Spain or Poland, so the
analysis runs at **neighbourhood level** (1,787 units). Price measures differ by city, so prices are only compared
within a city (city fixed effects; price rank within the city on the dashboard).

| City | Unit | Price measure | Building pillar |
|---|---|---|---|
| Amsterdam | CBS *buurt* 2025 (517) | Average WOZ value per dwelling ÷ median labelled floor area | Real energy labels (EP-Online, 373k matched) |
| Essen | BORIS-NRW apartment price zone 2026 (453) | Immobilienrichtwert €/m² (standard apartment) | Proxy: Zensus 2022 building age + heating source |
| Madrid | *barrio* (131) | Average cadastral value per built m² (2025) | Proxy: average construction year |
| Warsaw | Cadastral precinct with ≥ 20 sales (686) | Median sale price €/m², 2023–2026 (GUGiK RCN, 92k sales) | Proxy: share of new-build sales |

## How CEVS is built
- **Building pillar:** energy performance (labels or proxy).
- **Banking pillar:** transition risk (share of poor labels / fossil heating) and 1-in-100-year river-flood exposure
  (JRC, permanent water masked).
- **Location pillar:** public-transport stops within 500 m; distance to rail/metro, school, health facility,
  supermarket; green space within 500 m (OpenStreetMap); NO₂ and PM2.5 2024 annual means interpolated from
  monitoring stations.
- Every indicator is scaled **0–100 within its city** (100 = best); a pillar is the mean of its indicators.
- Pillar weights (thesis scenarios): **45/30/25** building-led, **35/35/30** balanced, **30/30/40** location-led.
- Grades A–E in equal bands (A ≥ 80 … E < 20). Distance to the centre is *not* part of the score; it is the control
  in the models.

## Models (`notebooks/03_models.ipynb`)
ln(price) on CEVS (per 10 points) with city fixed effects, city-specific ln(distance to centre) and, for Essen,
northing (its price gradient runs north–south). Heteroskedasticity-robust (HC3) errors; per-city OLS; Moran's I;
spatial lag and spatial error models (k = 6, robustness k = 10).

| Model | CEVS effect per 10 points | p |
|---|---|---|
| M0: CEVS + city fixed effects | −2.5 % | < 0.001 |
| M1: + location controls | −0.3 % | 0.49 |
| M2: pillars + controls | building −0.3 % · banking +0.1 % · **location +3.2 %** | 0.24 · 0.81 · **< 0.001** |

Residuals are strongly spatially clustered (Moran's I 0.26–0.73), so the spatial models matter: they leave
+0.7 to +1.3 % in Essen, +3 to +4 % in Madrid (weak, 131 units) and zero in Amsterdam and Warsaw.

## Pipeline
```
raw/ (downloads, not in git)
  └─ python/  ingest + spatial processing (pandas, geopandas, rasterio, pyosmium, DuckDB) → data/raw_tables/*.parquet
       └─ publish_to_postgres.py → PostgreSQL raw_* tables
            └─ dbt: stg_* → int_* → fct_unit_features → fct_unit_cevs (models + data tests)
                 └─ notebooks/03_models.ipynb (OLS + spatial models) · export_for_tableau.py → Tableau
```
- **One command:** `python pipeline.py` (PostgreSQL) or `python pipeline.py --target local` (offline DuckDB);
  `--rebuild` re-runs the processing from the raw downloads. Setup: [SETUP.md](SETUP.md).
- **Tests:** pytest for the Python cleaning rules, dbt tests for keys, value ranges and weights.
- **Portable SQL:** the dbt models run unchanged on PostgreSQL and DuckDB (`dbt/macros/portable.sql`).
- **Claude in VS Code:** `CLAUDE.md` and slash commands in `.claude/commands/`.

```
python/      ingest, spatial processing, upload, exports      dbt/        models, macros, tests
notebooks/   03_models.ipynb                                    tests/      pytest unit tests
docs/        dashboard guide, thesis comparison, images         tableau/    workbook generator output
pipeline.py  single entry point                                  SETUP.md    how to run it
```

## Data notes
- **Amsterdam:** 96 % of energy labels matched to a buurt via the CBS postcode–house-number table; 92 buurten have no
  published WOZ value.
- **Essen:** BORIS values describe a *standard* apartment per zone, so they measure location value; a building effect
  can only appear through area quality.
- **Air quality:** EEA's interpolated maps were offline (Dec 2026), so NO₂/PM2.5 come from monitoring stations
  (Luchtmeetnet, Umweltbundesamt, Madrid, GIOŚ), inverse-distance weighted from background stations. Within-city
  variation is small in places (Essen NO₂, Amsterdam PM2.5).
- **Flood:** river floods only; local dikes are not modelled, so Amsterdam's exposure is overstated.
- **Warsaw:** no open building-age source with usable coverage; the share of new-build sales is the proxy.

## Limitations
Neighbourhood-level (ecological) analysis; building proxies outside Amsterdam; four different price measures;
pillar weights from the thesis scenarios rather than an expert panel; air quality from sparse station networks.
Testing the building pillar properly would need home-level data linking energy labels to sale prices.

## Data sources and licences
- CBS Kerncijfers wijken en buurten 2025; Wijk- en Buurtkaart 2025 v2 (CBS and Kadaster); buurt per postcode–huisnummer — CC BY 4.0
- EP-Online openbare data energielabels (RVO)
- BORIS-NRW Immobilienrichtwerte — Datenlizenz Deutschland Zero 2.0
- Zensus 2022 Gitterdaten (Statistische Ämter des Bundes und der Länder) — Datenlizenz Deutschland Namensnennung 2.0
- Ayuntamiento de Madrid: Panel de indicadores de distritos y barrios; Barrios municipales; Calidad del aire — CC BY 4.0
- GUGiK Rejestr Cen Nieruchomości (WFS mapy.geoportal.gov.pl/wss/service/rcn)
- © OpenStreetMap contributors (ODbL), extracts by Geofabrik
- JRC / Copernicus EMS river flood hazard maps for Europe (ODbL)
- Air quality 2024: Luchtmeetnet (RIVM / GGD Amsterdam), Umweltbundesamt, Ayuntamiento de Madrid, GIOŚ

Raw and processed data are not stored in this repository; the pipeline rebuilds them from the sources above.
