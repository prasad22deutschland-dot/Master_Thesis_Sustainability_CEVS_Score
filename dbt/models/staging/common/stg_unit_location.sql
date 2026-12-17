select unit_id, transit_stops_500m, dist_rail_km, dist_school_km, dist_health_km,
       dist_supermarket_km, green_share_500m, dist_center_km
from {{ source('raw_common', 'unit_location') }}
