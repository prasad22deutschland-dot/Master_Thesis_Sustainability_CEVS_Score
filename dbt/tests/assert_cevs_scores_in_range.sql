-- Every indicator, pillar and CEVS score must lie in [0, 100]; returns offending rows.
-- Small tolerance for floating-point rounding at the ends of the min-max scale.
{%- set cols = ['s_building_energy', 's_flood', 's_transition', 's_transit', 's_rail', 's_school', 's_health',
                's_supermarket', 's_green', 's_no2', 's_pm25', 'pillar_building', 'pillar_banking', 'pillar_location'] %}
{%- for name in var('cevs_scenarios').keys() %}{% do cols.append('cevs_' ~ name) %}{% endfor %}
select unit_id, city
from {{ ref('fct_unit_cevs') }}
where {% for c in cols %}({{ c }} < -0.000001 or {{ c }} > 100.000001){% if not loop.last %} or {% endif %}{% endfor %}
