-- Warsaw cadastral precincts with >= 20 clean sales. EUR conversion at a fixed 4.28 PLN/EUR
-- (approx. 2023-2026 average) only for display; models standardise prices within each city.
select
    unit_id,
    'Warsaw'                                     as city,
    min(district_code)                     as district_code,
    count(*)                                     as sales_n,
    {{ median('price_pln_m2') }}                         as price_pln_m2,
    {{ median('price_pln_m2') }} / 4.28                  as price_eur_m2,
    avg(case when is_new_build then 1 else 0 end) as share_new_build,
    {{ median('floor_area_m2') }}                        as median_floor_area_m2,
    {{ median('floor_level') }}                          as median_floor_level
from {{ ref('stg_waw__sales') }}
group by unit_id
having count(*) >= 20
