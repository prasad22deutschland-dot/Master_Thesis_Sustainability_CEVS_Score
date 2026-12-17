-- Arm's-length residential sales with plausible size and unit price
select
    gid                                         as sale_id,
    precinct_code                               as unit_id,
    district_code,
    cast(dok_data as date)                      as sale_date,
    TRAN_RODZAJ_RYNKU = 'rynekPierwotny'        as is_new_build,
    LOK_CENA_BRUTTO                             as price_pln,
    LOK_POW_UZYT                                as floor_area_m2,
    LOK_CENA_BRUTTO / LOK_POW_UZYT              as price_pln_m2,
    LOK_LICZBA_IZB                              as rooms,
    LOK_NR_KOND                                 as floor_level,
    x_2180, y_2180
from {{ source('raw_common', 'waw_sales') }}
where TRAN_RODZAJ_TRANS = 'wolnyRynek'
  and LOK_POW_UZYT between 15 and 250
  and LOK_CENA_BRUTTO / LOK_POW_UZYT between 3000 and 80000
