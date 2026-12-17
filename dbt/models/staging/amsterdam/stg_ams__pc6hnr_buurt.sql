select postcode, cast(house_number as integer) as house_number, buurt_code
from {{ source('raw_ams', 'ams_pc6hnr_buurt') }}
