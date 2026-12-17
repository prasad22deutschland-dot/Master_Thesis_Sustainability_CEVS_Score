-- CEVS (Composite ESG Valuation Score) per analysis unit.
-- Every indicator is min-max scaled 0-100 *within its city* (100 = best), because the inputs and price measures
-- differ by city; scores therefore rank units inside a city and are not comparable across cities.
--   Building  = the city's building_energy_proxy (energy labels / Zensus age + heating / build year / new-build share)
--   Banking   = mean of physical risk (JRC RP100 flood share, inverted) and transition risk (share of poor energy:
--               EFG labels in Amsterdam, fossil heating in Essen; not available for Madrid and Warsaw -> flood only)
--   Location  = mean of transit stops within 500 m, distance to rail / school / health / supermarket (inverted),
--               green share within 500 m, background NO2 and PM2.5 (inverted).
--               Distance to the centre is deliberately NOT in the score: it is the main control in the price models.
-- A pillar is the mean of its available indicators. CEVS is null when any pillar is null (no reweighting).
-- Pillar weights per scenario: var cevs_scenarios in dbt_project.yml. Grades: fixed bands A>=80 ... E<20.
{%- set scenarios = var('cevs_scenarios') %}

with indicators as (
    select
        unit_id, city, unit_name, price_eur_m2, dist_center_km,
        {{ minmax_score('building_energy_proxy') }}                    as s_building_energy,
        {{ minmax_score('flood_share_rp100', false) }}                 as s_flood,
        {{ minmax_score('share_poor_energy', false) }}                 as s_transition,
        {{ minmax_score('transit_stops_500m') }}                       as s_transit,
        {{ minmax_score('dist_rail_km', false) }}                      as s_rail,
        {{ minmax_score('dist_school_km', false) }}                    as s_school,
        {{ minmax_score('dist_health_km', false) }}                    as s_health,
        {{ minmax_score('dist_supermarket_km', false) }}               as s_supermarket,
        {{ minmax_score('green_share_500m') }}                         as s_green,
        {{ minmax_score('no2_ugm3', false) }}                          as s_no2,
        {{ minmax_score('pm25_ugm3', false) }}                         as s_pm25
    from {{ ref('fct_unit_features') }}
),

pillars as (
    select
        *,
        s_building_energy                                                          as pillar_building,
        {{ row_mean(['s_flood', 's_transition']) }}                                as pillar_banking,
        {{ row_mean(['s_transit', 's_rail', 's_school', 's_health', 's_supermarket',
                     's_green', 's_no2', 's_pm25']) }}                             as pillar_location
    from indicators
),

scored as (
    select
        *,
        {%- for name, w in scenarios.items() %}
        case when pillar_building is not null and pillar_banking is not null and pillar_location is not null
             then {{ w.building }} * pillar_building + {{ w.banking }} * pillar_banking + {{ w.location }} * pillar_location
        end as cevs_{{ name }}{{ ',' if not loop.last }}
        {%- endfor %}
    from pillars
)

select
    *,
    {%- for name in scenarios.keys() %}
    {{ cevs_grade('cevs_' ~ name) }} as grade_{{ name }}{{ ',' if not loop.last }}
    {%- endfor %}
from scored
