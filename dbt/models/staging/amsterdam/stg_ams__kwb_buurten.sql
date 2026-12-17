select
    buurt_code,
    'Amsterdam'              as city,
    buurt_name,
    residents,
    dwellings,
    avg_woz_k_eur * 1000     as avg_woz_eur,       -- average WOZ (assessed) value per dwelling, peiljaar 2025
    pct_owner_occupied,
    pct_social_housing,
    pct_district_heating,
    avg_gas_m3,
    avg_income_k_eur,
    dist_gp_km,
    dist_supermarket_km,
    dist_school_km,
    land_ha,
    address_density
from {{ source('raw_ams', 'ams_kwb_buurten') }}
