# Tableau dashboard — build guide (Tableau Desktop 2026.3 → Tableau Public)

**Starter workbook:** `tableau/CEVS_dashboard_starter.twb` already contains both data sources (sections 1),
the parameters (2) and all calculated fields (3), plus five empty sheets. Open it and start at section 4.

Goal: one dashboard, **"CEVS — does ESG quality show up in neighbourhood prices?"**, with three views
(map of CEVS by city, price vs CEVS, pillar breakdown) plus the model result in one line.
Files come from `python pipeline.py --only tableau` (or `--target local --only tableau`) in `data/tableau/`.

## 1. Data sources
| Source | File | Used for |
|---|---|---|
| **Units** | `cevs_units.geojson` (Connect → Spatial file) | map, scatter, grade bars, KPIs |
| **Pillars** | `cevs_pillars_long.csv` (Connect → Text file) | pillar breakdown |

Both have `unit_id` and `city`. Keep them as **separate data sources** (no join needed), and link the city
selection with the parameter below. Before publishing: *Data → Extract Data* on both (Tableau Public needs extracts).

Key fields (Tableau shows `cevs_s1` as "Cevs S1" etc.):
- `cevs_s1/s2/s3`, `grade_s1/s2/s3`: score 0–100 and grade A–E per weight scenario (45/30/25, 35/35/30, 30/30/40)
- `pillar_building`, `pillar_banking`, `pillar_location`: 0–100 within city, 100 = best
- `price_pctile_city`: price rank 0–100 **within the city**. Use this, not `price_eur_m2`, whenever cities are shown
  together: the price measures differ (WOZ, BORIS, cadastral value, sale price).
- `price_index_city`: 100 = city median (one Amsterdam buurt is at 6, an industrial-area artefact, so prefer the percentile)
- `dist_center_km`: distance to the centre (not part of CEVS; it is the control in the models)

## 2. Parameters (create in the Units source, then *Show Parameter*)
- **p_City** — String, List: `Amsterdam`, `Essen`, `Madrid`, `Warsaw`; current value `Amsterdam`.
- **p_Scenario** — String, List: `45/30/25 (building-led)`, `35/35/30 (balanced)`, `30/30/40 (location-led)`.

## 3. Calculated fields (Units source)
```
// CEVS (selected)
CASE [p_Scenario]
  WHEN "45/30/25 (building-led)" THEN [Cevs S1]
  WHEN "35/35/30 (balanced)"     THEN [Cevs S2]
  ELSE [Cevs S3]
END
```
```
// Grade (selected)
CASE [p_Scenario]
  WHEN "45/30/25 (building-led)" THEN [Grade S1]
  WHEN "35/35/30 (balanced)"     THEN [Grade S2]
  ELSE [Grade S3]
END
```
```
// In selected city      (put on Filters → True, in every sheet of the Units source)
[City] = [p_City]
```
```
// Grade label           (nulls = no building data)
IFNULL([Grade (selected)], "n/a")
```
Pillars source: create the same `In selected city` field there (`[City] = [p_City]`; parameters are workbook-wide).

## 4. Sheets
**4.1 Map — "CEVS by neighbourhood"** (Units)
- Double-click `Geometry`. Filter `In selected city` = True (the map zooms to the city).
- Colour: `AVG(CEVS (selected))`, sequential palette (e.g. *Blue-Teal*), **fixed range 0–100**, null = light grey.
- Tooltip: unit name, CEVS + grade, the three pillars, `price_eur_m2` with `price_measure`, `dist_center_km`.
- Map → Background Maps → *Light*; border colour white, 0.5 opacity on fill ~85 %.

**4.2 Scatter — "Price vs CEVS: the centrality trap"** (Units)
- Columns `AVG(CEVS (selected))`, Rows `AVG(Price Pctile City)`, `Unit Id` on Detail (one dot per unit).
- Colour: `Dist Center Km` (sequential, reversed: dark = central). Shows that high-CEVS units are peripheral.
- Analytics → Trend Line (linear). Filter `In selected city`.
- Optional all-cities version: put `City` on Columns instead of the filter (small multiples), y = percentile.
- Caption: "Without location controls, +10 CEVS points ≈ −2.5 % price. With controls ≈ 0 (p = 0.49)."

**4.3 Pillar breakdown — "What drives the score"** (Pillars)
- Rows `Grade S1`, Columns `AVG(Contribution S1)`, Colour `Pillar` (3 distinct colours, same in every sheet:
  Building / Banking / Location). Stacked bar = average weighted contribution to CEVS s1 per grade.
- Filter `In selected city`, and filter `Grade S1` → exclude **Null** (units without a CEVS). Label: `AVG(Pillar Score)` in the tooltip.
- Note: this sheet uses the 45/30/25 weights only (the long table carries s1 contributions).

**4.4 Grade distribution** (Units)
- Columns `City`, Rows `CNT(unit_id)`, Colour `Grade label`, *Quick Table Calculation → Percent of Total*
  computed along Grade label → 100 % stacked bars for all four cities.
- Ordinal colours A→E (e.g. dark teal → light → orange), `n/a` grey.
- Caption: "Fixed bands (A ≥ 80 … E < 20) on a within-city scale: grades compare units within a city, not cities."

**4.5 KPI tiles** (Units, each a text sheet filtered by `In selected city`)
- Units: `CNT(unit_id)` · Median CEVS: `MEDIAN(CEVS (selected))` · Share A/B: calculated field `Share A/B (selected)` = `SUM(IIF([Grade (selected)] <= "B",1,0)) / COUNT([Grade (selected)])` (denominator = graded units only; 47 Amsterdam units have no grade).

## 5. Dashboard
- Size: **Fixed 1400 × 900** (Tableau Public renders fixed sizes reliably).
- Layout: title + one-sentence finding across the top; parameters `p_City` and `p_Scenario` top right;
  row 1 = Map (left, ~55 %) and Scatter (right); row 2 = Pillar breakdown, Grade distribution, KPI tiles.
- Title: *CEVS on real data: does ESG quality show up in neighbourhood prices?*
- Finding text: *Not robustly. Once distance to the centre is controlled for, the pooled effect is −0.3 % per 10 CEVS
  points (p = 0.49). Spatial models leave only a small positive effect in Essen and Madrid. What prices clearly reward
  is location quality. Source: notebooks/03_models.ipynb.*
- Footer (licences, required): *Data: CBS and Kadaster (CC BY 4.0); EP-Online/RVO; BORIS-NRW (dl-de/zero-2-0);
  Zensus 2022 (dl-de/by-2-0); Ayuntamiento de Madrid (CC BY 4.0); GUGiK RCN; © OpenStreetMap contributors (ODbL);
  JRC/Copernicus EMS flood maps (ODbL); air quality: Luchtmeetnet/RIVM/GGD Amsterdam, Umweltbundesamt, Ayuntamiento de
  Madrid, GIOŚ. Unit = neighbourhood; price measures differ by city.*
- Optional: Dashboard Action → Filter from the Map to the Scatter (select a unit → highlight it).

## 6. Publish
1. *Data → Extract* on both sources (if not done), save the workbook locally as `tableau/CEVS_dashboard.twbx`
   (packaged; keep it out of git if it gets large: the data are already reproducible).
2. *Server → Tableau Public → Save to Tableau Public As…*, sign in, name it *CEVS on real data*.
3. On Tableau Public: Edit details → description + link to the GitHub repo; allow download only if you want.
4. Put the Tableau Public URL into README (Status section) and CLAUDE.md.

Everything on Tableau Public is public. All sources here are open data, and nothing personal is included.
