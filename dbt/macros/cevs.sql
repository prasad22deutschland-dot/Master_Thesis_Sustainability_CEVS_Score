{# Helpers for the CEVS scoring model (fct_unit_cevs). Portable: plain window functions, PostgreSQL + DuckDB. #}

{# Within-city min-max score 0-100, oriented so that 100 = best.
   Null input stays null; an indicator with no spread inside a city gives null (it carries no information there). #}
{% macro minmax_score(column, higher_is_better=true, partition_by='city') -%}
    {%- set x = 'cast(' ~ column ~ ' as double precision)' -%}
    {%- set lo = 'min(' ~ x ~ ') over (partition by ' ~ partition_by ~ ')' -%}
    {%- set hi = 'max(' ~ x ~ ') over (partition by ' ~ partition_by ~ ')' -%}
    {%- if higher_is_better -%}
        100.0 * ({{ x }} - {{ lo }}) / nullif({{ hi }} - {{ lo }}, 0)
    {%- else -%}
        100.0 * ({{ hi }} - {{ x }}) / nullif({{ hi }} - {{ lo }}, 0)
    {%- endif -%}
{%- endmacro %}

{# Mean of the non-null values among the given columns; null if all are null. #}
{% macro row_mean(columns) -%}
    ({% for c in columns %}coalesce({{ c }}, 0.0){% if not loop.last %} + {% endif %}{% endfor %})
    / nullif({% for c in columns %}(case when {{ c }} is not null then 1 else 0 end){% if not loop.last %} + {% endif %}{% endfor %}, 0)
{%- endmacro %}

{# Grade A-E from a 0-100 score, fixed bands: A >= 80, B >= 60, C >= 40, D >= 20, else E. #}
{% macro cevs_grade(score) -%}
    case
        when {{ score }} is null then null
        when {{ score }} >= 80 then 'A'
        when {{ score }} >= 60 then 'B'
        when {{ score }} >= 40 then 'C'
        when {{ score }} >= 20 then 'D'
        else 'E'
    end
{%- endmacro %}
