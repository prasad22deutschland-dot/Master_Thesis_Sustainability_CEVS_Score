# From the MBA thesis to real data — what changed and why

The MBA thesis (FOM Hochschule, Essen, 2025) designed the **Composite ESG Valuation Score (CEVS)** and demonstrated it on
a **synthetic** dataset of 3,050 properties. This project keeps the framework idea — three pillars combined into a
0–100 score and tested against prices in Amsterdam, Essen, Madrid and Warsaw — and rebuilds it on real open data.

## Summary

| | Thesis (synthetic data) | This project (real data) |
|---|---|---|
| Data | 3,050 simulated homes | ~15 public sources (CBS, EP-Online, BORIS-NRW, Zensus 2022, Madrid open data, GUGiK RCN, OSM, JRC, air-quality networks) |
| Unit | Single property | Neighbourhood: 517 buurten, 453 Essen price zones, 131 barrios, 686 Warsaw precincts |
| Price | One transaction price | Four measures: WOZ (Amsterdam), BORIS reference value (Essen), cadastral value (Madrid), sale prices (Warsaw) |
| Building pillar | EPC, renewables, certification | Real energy labels in Amsterdam; proxies elsewhere (building age/heating, build year, new-build share) |
| Banking pillar | Taxonomy alignment, transition and physical risk | Transition risk (poor labels / fossil heating) + JRC river-flood exposure |
| Location pillar | Transit, air, flood, social | OSM transit, rail, schools, health, shops, green space; NO₂ and PM2.5 from monitoring stations |
| Weights | Expert panel (AHP) | Thesis scenarios 45/30/25, 35/35/30, 30/30/40; no expert panel |
| Scaling | Across the sample | Min–max 0–100 **within each city** (scores rank units inside a city) |
| Grades | 80 / 65 / 50 / 35 bands | Equal bands: A ≥ 80, B ≥ 60, C ≥ 40, D ≥ 20, E < 20 |
| Models | Hedonic OLS, spatial lag | + city fixed effects, distance-to-centre controls (north–south in Essen), HC3 errors, spatial error model, robustness checks |
| Tooling | Script in the appendix | Python → PostgreSQL → dbt (models + tests), pytest, Tableau, one-command pipeline |

## Why the changes were needed
- **Real data instead of simulated data.** Results from simulated data show what the simulation assumed. The empirical
  claim of the thesis needed a real test.
- **Neighbourhoods instead of homes.** Open data linking a home's energy certificate to its sale price does not exist
  in Germany, Spain or Poland, and Dutch prices are published only as neighbourhood averages.
- **Different price measures.** Each country publishes something different, so prices are only compared within a city
  (city fixed effects; on the dashboard, a price rank 0–100 within the city).
- **Proxies.** Only Amsterdam has open energy labels for every home. Elsewhere the best available, documented proxy is used.
- **No expert panel.** An expert-weighting exercise that cannot be documented does not belong in a public repository;
  the thesis weighting scenarios are used and compared instead.
- **Location controls.** Newer, greener housing sits on the outskirts, where land is cheaper. Without controls, ESG
  quality and location are mixed up — a pattern the synthetic data did not contain.

## Results compared

| | Thesis (synthetic) | Real data |
|---|---|---|
| CEVS → price | +1.24 % per point (≈ +12 % per 10 points), p < 0.001 | −2.5 % per 10 points without controls; **−0.3 % (p = 0.49) with location controls** |
| Building / energy | EPC A/B +18.6 % | Not significant in any city |
| Location | Strongest effect | Only clearly priced pillar (+3.2 % per 10 points) |
| Banking / transition risk | Lowers value | Opposite sign in Amsterdam and Essen (old central housing is sought after) |
| Spatial models | CEVS stays significant | Small positive effect only in Essen and Madrid |
| Hypotheses | H1, H2, H3 supported | H2 supported; H1 not; H3 not robustly |

## How to read the difference
- **The framework stands.** CEVS could be built for 1,787 real neighbourhoods across four countries.
- **The empirical claim is not confirmed.** At neighbourhood level, once location is controlled for, the composite score
  carries no robust price premium. This is the first real test of the claim — not one study overturning another.
- **What it does not show.** That energy efficiency never matters for prices. Property-level studies find green premiums;
  testing the building pillar properly needs home-level data linking energy labels to sale prices.
