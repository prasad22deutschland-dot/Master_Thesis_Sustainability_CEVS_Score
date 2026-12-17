-- Building-level indicators per Amsterdam buurt from real energy labels.
with labels as (
    select l.*, a.buurt_code
    from {{ ref('stg_ams__energy_labels') }} l
    join {{ ref('stg_ams__pc6hnr_buurt') }} a
      on l.postcode = a.postcode and l.house_number = a.house_number
), agg as (
    select
        buurt_code,
        count(*)                                                   as labels_n,
        avg(energy_class_score)                                    as avg_label_score,
        avg(case when energy_class_score >= 6 then 1 else 0 end)   as share_label_ab,
        avg(case when energy_class_score >= 8 then 1 else 0 end)   as share_label_a_plus,
        avg(case when energy_class_score <= 3 then 1 else 0 end)   as share_label_efg,
        avg(case when build_year < 1980 then 1 else 0 end)         as share_pre1980,
        avg(case when build_year >= 2010 then 1 else 0 end)        as share_2010_plus,
        {{ median('floor_area_m2') }}                                      as median_floor_area_m2,
        avg(primary_fossil_kwh_m2)                                 as avg_primary_fossil_kwh_m2,
        avg(renewable_share_pct)                                   as avg_renewable_share_pct
    from labels
    group by buurt_code
)
select
    k.buurt_code,
    k.city,
    k.buurt_name,
    k.dwellings,
    k.avg_woz_eur,
    agg.median_floor_area_m2,
    -- approximate EUR per m2: average WOZ per dwelling / median labelled floor area
    k.avg_woz_eur / nullif(agg.median_floor_area_m2, 0)            as price_eur_m2,
    agg.labels_n,
    cast(agg.labels_n as double precision) / nullif(k.dwellings, 0)                          as label_coverage,
    agg.avg_label_score,
    agg.share_label_ab,
    agg.share_label_a_plus,
    agg.share_label_efg,
    agg.share_pre1980,
    agg.share_2010_plus,
    agg.avg_primary_fossil_kwh_m2,
    agg.avg_renewable_share_pct,
    k.pct_district_heating / 100.0                                 as share_district_heating,
    k.pct_social_housing / 100.0                                   as share_social_housing,
    k.avg_income_k_eur,
    k.dist_school_km,
    k.dist_supermarket_km,
    k.dist_gp_km
from {{ ref('stg_ams__kwb_buurten') }} k
left join agg using (buurt_code)
