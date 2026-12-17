select
    zone_id,
    'Essen'                          as city,
    stadtteil,
    cast(price_eur_m2 as double precision)     as price_eur_m2,     -- expert reference value, EUR per m2 living area
    {{ parse_date('reference_date', 'DD.MM.YYYY', '%d.%m.%Y') }} as reference_date,
    cast(norm_baujahr as integer)    as norm_baujahr,
    cast(norm_wohnflaeche_m2 as double precision) as norm_wohnflaeche_m2
from {{ source('raw', 'essen_irw_zones') }}
