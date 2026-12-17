select
    gitter_id_100m                  as grid_id,
    zone_id,
    -- Zensus secrecy rounding means published totals can differ from the sum of categories;
    -- use the sum of categories as the denominator so shares stay within 0-1
    vor1919 + a1919bis1949 + a1950bis1959 + a1960bis1969 + a1970bis1979
      + a1980bis1989 + a1990bis1999 + a2000bis2009 + a2010bis2015 + a2016undspaeter as buildings_total,
    vor1919 + a1919bis1949 + a1950bis1959 + a1960bis1969 + a1970bis1979 as buildings_pre1980,
    a1980bis1989 + a1990bis1999 + a2000bis2009                          as buildings_1980_2009,
    a2010bis2015 + a2016undspaeter                                      as buildings_2010_plus
from {{ source('raw', 'essen_zensus_baujahr') }}
