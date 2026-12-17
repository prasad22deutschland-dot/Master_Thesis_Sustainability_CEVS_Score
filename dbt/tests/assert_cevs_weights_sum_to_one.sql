-- Each CEVS weight scenario in dbt_project.yml must sum to 1; returns the scenarios that do not.
{%- set rows = [] %}
{%- for name, w in var('cevs_scenarios').items() %}
    {%- do rows.append("select '" ~ name ~ "' as scenario, cast(" ~ (w.building + w.banking + w.location) ~ " as double precision) as total") %}
{%- endfor %}
select scenario, total
from ({{ rows | join(' union all ') }}) s
where abs(total - 1.0) > 0.000001
