select
    barrio_code                                        as unit_id,
    'Madrid'                                           as city,
    barrio                                             as barrio_name,
    avg_cadastral_value_eur,
    avg_built_area_m2,
    -- cadastral (assessed) value per built m2; well below market level, but comparable within Madrid
    avg_cadastral_value_eur / nullif(avg_built_area_m2, 0) as price_eur_m2,
    avg_build_year,
    residential_units,
    avg_disposable_income_eur,
    value_year_cadastral
from {{ source('raw_common', 'mad_barrio_indicators') }}
