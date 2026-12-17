-- 2024 annual means interpolated from monitoring stations (inverse-distance weighting).
-- *_background uses background/industrial stations only (preferred); *_all includes kerbside traffic stations.
select
    unit_id,
    no2_idw_background   as no2_ugm3,
    pm25_idw_background  as pm25_ugm3,
    no2_idw_all          as no2_ugm3_incl_traffic,
    pm25_idw_all         as pm25_ugm3_incl_traffic,
    no2_nearest_km,
    pm25_nearest_km
from {{ source('raw_common', 'unit_air') }}
