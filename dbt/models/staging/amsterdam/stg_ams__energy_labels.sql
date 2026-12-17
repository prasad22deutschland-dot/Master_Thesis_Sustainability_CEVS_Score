select
    upper(replace(postcode, ' ', ''))                 as postcode,
    case when huisnummer ~ '^[0-9]+(\.0)?$' then cast(cast(huisnummer as double precision) as integer) end   as house_number,
    Energieklasse                                     as energy_class,
    -- ordinal score: G = 1 ... A = 7, A+ = 8 ... A++++ = 11
    case Energieklasse
        when 'G' then 1 when 'F' then 2 when 'E' then 3 when 'D' then 4 when 'C' then 5 when 'B' then 6
        when 'A' then 7 when 'A+' then 8 when 'A++' then 9 when 'A+++' then 10 when 'A++++' then 11
    end                                               as energy_class_score,
    case when Bouwjaar between 1500 and 2026 then Bouwjaar end as build_year,
    GebruiksoppervlakteThermischeZone                 as floor_area_m2,
    PrimaireFossieleEnergie                           as primary_fossil_kwh_m2,
    AandeelHernieuwbareEnergie                        as renewable_share_pct,
    BerekendeCO2Emissie                               as co2_kg_m2,
    {{ parse_date('registratiedatum', 'YYYYMMDD', '%Y%m%d') }}        as registered_on
from {{ source('raw_ams', 'ams_energy_labels') }}
where Energieklasse is not null
