# CEVS on real data — instructions for Claude in VS Code

Portfolio project of Prasad Natuskar (Data Analyst profile). It rebuilds his FOM MBA thesis framework, the
**Composite ESG Valuation Score (CEVS)**, on real open data for **Amsterdam, Essen, Madrid and Warsaw**.
The thesis used synthetic data; this project reports what real data shows — including weak or "wrong-sign"
results. Never tune the analysis to reproduce the thesis numbers.

## Repository
GitHub: https://github.com/prasad22deutschland-dot/Master_Thesis_Sustainability_CEVS_Score (public, branch `main`).
The Git repo lives in this project folder itself (do not clone elsewhere: `raw/` and `data/` are local-only).
First push: `git init` → `git branch -M main` → `git remote add origin <url above>` → commit → `git push -u origin main`.

## How to run
Always use the project venv (`.venv\Scripts\python.exe` on Windows; create it with
`python -m venv .venv` + `pip install -r requirements.txt` if missing).

| Task | Command |
|---|---|
| Full pipeline on the course PostgreSQL | `python pipeline.py` |
| Full pipeline offline (DuckDB) | `python pipeline.py --target local` |
| Re-run heavy processing from `raw/` first | `python pipeline.py --rebuild` |
| Selected stages | `python pipeline.py --only dbt tableau` |
| Unit tests only | `python -m pytest` |
| dbt only | `cd dbt` then `dbt build --profiles-dir . --target postgres` (env vars) or `--target local` |

Stages: check → test → (process → export with --rebuild) → load → dbt → tableau. Logs: `data/logs/`.
Expected: 27 pytest tests pass, `dbt build` = 47 PASS, Tableau files in `data/tableau/`.

## Rules
- **Never read, print, cat, echo or log `.env`** or any password/key. `pipeline.py` and
  `python/publish_to_postgres.py` load it themselves. To check it exists, run `python pipeline.py --only check`.
- Never commit `raw/`, `data/`, `.env`, `.venv/` (see `.gitignore`). Run `git status` before every commit.
- dbt SQL must run on **both PostgreSQL and DuckDB**: use `{{ median() }}` / `{{ parse_date() }}` from
  `dbt/macros/portable.sql`; write `double precision` (not `double`); cast before dividing integers;
  no `select * exclude`, `any_value`, `strptime`, `try_cast`.
- No custom schemas: the course server only allows the user's own schema (`POSTGRES_SCHEMA`).
  Raw tables are named `raw_<table>`; dbt models `stg_*`, `int_*`, `fct_*`.
- Keep the course server lean: only `data/raw_tables/*.parquet` (~8 MB) is uploaded; heavy files stay local.
- After any code change: `python -m pytest` and `python pipeline.py --target local` must pass before pushing.
- Data licences must be credited in README (CBS + Kadaster for buurt maps, © OpenStreetMap contributors, etc.).

## Project layout
```
raw/                 downloaded source files (not in git; ~2 GB)
python/              ingest_*.py, parse_ep_online.py, build_units.py, extract_osm.py, compute_location.py,
                     compute_flood.py, export_raw_tables.py, publish_to_postgres.py, load_local_duckdb.py,
                     export_for_tableau.py
data/raw_tables/     slim processed tables (Parquet) = input of the database stage
data/tableau/        cevs_unit_features.csv + cevs_units.geojson (EPSG:4326)
dbt/                 dbt project (profiles.yml: targets local + postgres); models staging/intermediate/marts
tests/               pytest unit tests for the cleaning rules
pipeline.py          single entry point
```

## Data facts (what the numbers mean)
- Unit of analysis = neighbourhood, not single home: Amsterdam CBS buurt (517), Essen BORIS apartment price zone
  (453), Madrid barrio (131), Warsaw cadastral precinct with ≥20 sales (686). Mart: `fct_unit_features` (1,787).
- Price differs by city: Amsterdam avg WOZ / labelled floor area; Essen BORIS Immobilienrichtwert (standard
  apartment → measures location value only); Madrid cadastral value / built m²; Warsaw median RCN sale price
  (PLN ÷ 4.28). → Always compare **within city** (city fixed effects or within-city standardisation).
- Building proxy differs by city: Amsterdam real energy labels (EP-Online); Essen Zensus 2022 building age +
  fossil heating; Madrid average construction year; Warsaw share of new-build sales (no build year available).
- Location: OSM (stops within 500 m, distance to rail/school/health/supermarket, green share within 500 m),
  distance to centre. Flood: JRC RP100 river flood share, permanent water masked; dikes not modelled.
- Key finding so far: raw correlations of price with building quality and green space are negative in every
  city — newer/greener stock is peripheral. Distance to centre vs price: Amsterdam −0.67, Warsaw −0.69,
  Madrid −0.44, Essen +0.05 (Essen's gradient is north–south, the A40 "social equator"). Models need these
  location controls.

## Status and next steps
Done: data collection, ingest, location + flood pillar, dbt models + tests, pytest, pipeline, Tableau export,
CEVS scoring model `fct_unit_cevs` (17 Dec 2026). CEVS design (decided by Prasad):
- Every indicator min–max 0–100 **within city**, 100 = best (macros in `dbt/macros/cevs.sql`); pillar = mean of
  its available indicators; CEVS null if a pillar is missing (47 Amsterdam, 7 Essen units), no reweighting.
- Building = `building_energy_proxy`. Banking = inverted flood share + inverted `share_poor_energy` (transition
  risk; Madrid/Warsaw flood only). Location = transit, distances to rail/school/health/supermarket, green, NO2,
  PM2.5. **Distance to centre is excluded from the score** — it stays a regression control.
- Weight scenarios s1/s2/s3 = var `cevs_scenarios` in `dbt_project.yml`; grades A–E fixed bands (≥80/60/40/20).
- First result: CEVS correlates with price at −0.30 (Amsterdam), −0.02 (Essen), −0.26 (Madrid), −0.07 (Warsaw),
  Spearman within city; the location pillar is +0.43/+0.44 in Madrid/Warsaw but −0.26 in Amsterdam.
- Models notebook `notebooks/03_models.ipynb` (17 Dec 2026), reads `fct_unit_cevs` from local DuckDB (env
  `CEVS_TARGET=postgres` for the course server); result tables → `data/models/*.csv`. Spec: ln(price) on CEVS per
  10 pts, city FE + city-specific ln(dist centre) + Essen northing, HC3; per-city OLS; Moran's I (kNN k=6);
  ML spatial lag (GM/2SLS gave ρ>1) with k=10 and spatial-error robustness. Result: no CEVS price effect after
  location controls (pooled −0.3 %/10 pts, p=0.49, all 3 weightings ≈0); location pillar +3.2 % (Warsaw-driven);
  banking pillar negative in Amsterdam/Essen (old stock = good areas); spatial models leave small positive CEVS
  effect in Essen (+0.7–1.3 %) and Madrid (+3–4 %, n=131, weak). Residual Moran's I 0.26–0.73.
Tableau dashboard built by Prasad (17 Dec 2026) from `tableau/CEVS_dashboard_starter.twb`. README rewritten as the
final project page; `docs/thesis_vs_real_data.md` added.
Published on Tableau Public (18 Dec 2026) as "CEVS on Real Data: Does ESG Quality Show Up in Neighbourhood Prices?"
from `tableau/CEVS_dashboard_starter.twbx` (packaged, git-ignored) via the free Tableau Desktop Public Edition
(licensed Desktop cannot publish to Public; the browser editor cannot open a workbook):
https://public.tableau.com/shared/4Q9H99Y7N (linked in README; profile: public.tableau.com/app/profile/prasad.natuskar).
`docs/images/dashboard.png` = screenshot of the published version. Colours and grade palette accepted as final by
Prasad (18 Dec 2026): no further dashboard changes planned. To update the viz later: edit the .twbx in Tableau Public
Desktop and use File → Save to Tableau Public (same link).
**Project status: complete.** Remaining:
1. Push the latest README/CLAUDE.md/dashboard image with `/publish-github`.
2. Optional: open data gaps (checked 17 Dec 2026, still open; the project is complete without them):
   - EEA 1 km interpolated PM2.5 grid (GeoTIFF, EPSG:3035, CC BY 4.0; sdi.eea.europa.eu catalogue): EEA services show
     "Temporary disruption". Retry later; station-based IDW stays in use until then.
   - Warsaw building age: no usable open source. City WFS `wms2.um.warszawa.pl/geoserver/wfs/wfs` layer `wfs:budynki`
     has only ID, type, floors; OSM year tags cover 0.2 % of residential buildings (314 of 197,601); NSP 2021 1 km
     grid has counts only (login needed); NSP construction period only by district (18 units, too coarse).
     Keep the share of new-build sales as Warsaw's building proxy.
