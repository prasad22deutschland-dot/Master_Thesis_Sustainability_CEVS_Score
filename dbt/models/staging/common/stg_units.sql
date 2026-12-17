select unit_id, city, unit_name, area_km2 from {{ source('raw_common', 'units') }}
