{#
  Horodatage ISO 8601 déjà en UTC, suffixe Z obligatoire, vers TIMESTAMP_NTZ. Aucune conversion de fuseau.
  Le format est imposé : lu sans format, 2026-10-25T02:30:00+02:00 devient 02:30:00 et l'offset est perdu sans erreur.
  Toute autre forme donne NULL, et un test bloquant sur le staging échoue.
#}
{% macro utc_text_to_timestamp(column) -%}
    TRY_TO_TIMESTAMP_NTZ({{ column }}, 'YYYY-MM-DD"T"HH24:MI:SS"Z"')
{%- endmacro %}
