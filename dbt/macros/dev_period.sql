{#
  En dev, le staging ne lit que la période dev_start_date - dev_end_date (ADR 008). Ailleurs, il lit tout.
  Le modèle passe lui-même is_dev_target() : un unit test ne peut remplacer qu'une macro que le modèle appelle
  directement.
#}
{% macro is_dev_target() -%}
    {{ return(target.name == 'dev') }}
{%- endmacro %}

{% macro dev_period_filter(column, is_dev) -%}
    {%- if is_dev -%}
        {{ column }} BETWEEN '{{ var("dev_start_date") }}'::DATE AND '{{ var("dev_end_date") }}'::DATE
    {%- else -%}
        TRUE
    {%- endif -%}
{%- endmacro %}
