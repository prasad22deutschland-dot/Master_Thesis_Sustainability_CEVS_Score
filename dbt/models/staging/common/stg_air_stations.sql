select city, station_id, station_name, station_class, lon, lat, pollutant, annual_mean_ugm3
from {{ source('raw_common', 'air_stations') }}
