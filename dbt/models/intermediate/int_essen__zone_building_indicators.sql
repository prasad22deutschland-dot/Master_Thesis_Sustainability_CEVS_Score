-- Building-level ESG proxies per Essen price zone (Germany has no open EPC register).
with age as (
    select zone_id,
           sum(buildings_total)     as buildings_total,
           sum(buildings_pre1980)   as buildings_pre1980,
           sum(buildings_2010_plus) as buildings_2010_plus
    from {{ ref('stg_essen__zensus_baujahr') }}
    group by zone_id
), heat as (
    select zone_id,
           sum(buildings_total)              as buildings_heat_total,
           sum(buildings_fossil_heating)     as buildings_fossil,
           sum(buildings_district_heating)   as buildings_district,
           sum(buildings_renewable_heating)  as buildings_renewable
    from {{ ref('stg_essen__zensus_energie') }}
    group by zone_id
)
select
    z.zone_id,
    z.city,
    z.stadtteil,
    z.price_eur_m2,
    a.buildings_total,
    cast(a.buildings_pre1980 as double precision)   / nullif(a.buildings_total, 0)      as share_pre1980,
    cast(a.buildings_2010_plus as double precision) / nullif(a.buildings_total, 0)      as share_2010_plus,
    cast(h.buildings_fossil as double precision)    / nullif(h.buildings_heat_total, 0) as share_fossil_heating,
    cast(h.buildings_district as double precision)  / nullif(h.buildings_heat_total, 0) as share_district_heating,
    cast(h.buildings_renewable as double precision) / nullif(h.buildings_heat_total, 0) as share_renewable_heating
from {{ ref('stg_essen__irw_zones') }} z
left join age  a using (zone_id)
left join heat h using (zone_id)
