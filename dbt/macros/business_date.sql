{#
  Journée d'exploitation : date à l'heure de Paris, pour tous les terminaux (ADR 002). Le fuseau n'est pas lu dans
  cfg_terminals : c'est une règle de l'entreprise, pas un réglage du terminal.
#}
{% macro business_date(utc_column) -%}
    CONVERT_TIMEZONE('UTC', 'Europe/Paris', {{ utc_column }})::DATE
{%- endmacro %}
