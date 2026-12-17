-- One row per analysis unit, all four cities: price, building-pillar inputs, location and flood indicators.
-- Building inputs differ by city (data availability); "building_energy_proxy" is the per-city best measure,
-- higher = better energy performance. It is normalised within each city in the CEVS scoring step.
with building as (
    select buurt_code as unit_id, price_eur_m2, 'WOZ assessed value / labelled floor area' as price_measure,
           avg_label_score as building_energy_proxy, 'mean energy label (G=1 .. A++++=11)' as building_proxy_measure,
           share_label_efg as share_poor_energy, share_pre1980, labels_n as obs_n
    from {{ ref('int_ams__buurt_building_indicators') }}
    union all
    select zone_id, price_eur_m2, 'BORIS Immobilienrichtwert (standard apartment)',
           1 - (share_pre1980 + share_fossil_heating) / 2, '1 - mean(share pre-1980, share fossil heating)',
           share_fossil_heating, share_pre1980, buildings_total
    from {{ ref('int_essen__zone_building_indicators') }}
    union all
    select unit_id, price_eur_m2, 'cadastral value / built area',
           avg_build_year, 'average construction year', null, null, residential_units
    from {{ ref('stg_mad__barrios') }}
    union all
    select unit_id, price_eur_m2, 'median sale price (RCN), PLN converted at 4.28',
           share_new_build, 'share of sales that are new builds', null, null, sales_n
    from {{ ref('int_waw__precinct_indicators') }}
)
select
    u.unit_id, u.city, u.unit_name, u.area_km2,
    b.price_eur_m2, b.price_measure, b.obs_n,
    b.building_energy_proxy, b.building_proxy_measure, b.share_poor_energy, b.share_pre1980,
    f.flood_share_rp100, f.flood_mean_depth_m, f.flood_method,
    l.transit_stops_500m, l.dist_rail_km, l.dist_school_km, l.dist_health_km, l.dist_supermarket_km,
    l.green_share_500m, l.dist_center_km,
    a.no2_ugm3, a.pm25_ugm3, a.no2_ugm3_incl_traffic, a.pm25_ugm3_incl_traffic,
    a.no2_nearest_km, a.pm25_nearest_km
from {{ ref('stg_units') }} u
join building b using (unit_id)
left join {{ ref('stg_unit_flood') }} f using (unit_id)
left join {{ ref('stg_unit_location') }} l using (unit_id)
left join {{ ref('stg_unit_air') }} a using (unit_id)
