{# Small cross-database helpers so the same models run on PostgreSQL (course server, dbt Cloud)
   and DuckDB (local development). #}

{% macro median(column) -%}
    percentile_cont(0.5) within group (order by {{ column }})
{%- endmacro %}

{% macro parse_date(column, pg_format, duckdb_format) -%}
    {%- if target.type == 'duckdb' -%}
        cast(strptime({{ column }}, '{{ duckdb_format }}') as date)
    {%- else -%}
        to_date({{ column }}, '{{ pg_format }}')
    {%- endif -%}
{%- endmacro %}
