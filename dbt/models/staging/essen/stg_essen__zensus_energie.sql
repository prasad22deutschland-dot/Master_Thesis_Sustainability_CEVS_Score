select
    gitter_id_100m                  as grid_id,
    zone_id,
    gas + heizoel + holz_holzpellets + biomasse_biogas + solar_geothermie_waermepumpen
      + strom + kohle + fernwaerme + kein_energietraeger as buildings_total,  -- sum of categories (secrecy rounding)
    gas + heizoel + kohle           as buildings_fossil_heating,
    fernwaerme                      as buildings_district_heating,
    solar_geothermie_waermepumpen   as buildings_renewable_heating,
    holz_holzpellets + biomasse_biogas as buildings_biomass_heating,
    strom                           as buildings_electric_heating
from {{ source('raw', 'essen_zensus_energie') }}
