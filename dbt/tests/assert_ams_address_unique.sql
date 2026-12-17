-- each postcode + house number maps to exactly one buurt
select postcode, house_number, count(*) as n
from {{ ref('stg_ams__pc6hnr_buurt') }}
group by 1, 2
having count(*) > 1
