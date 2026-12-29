{#
  Terminal, journée couverte et version, lus dans le chemin du fichier (docs/interface_agreement.md, section 3) :
  landing/tos=alpha/terminal=T1/date=2026-10-05/T1_moves_20261005_v01.csv
#}
{% macro source_file_terminal(column) -%}
    REGEXP_SUBSTR({{ column }}, 'terminal=([^/]+)/', 1, 1, 'e', 1)
{%- endmacro %}

{% macro source_file_business_date(column) -%}
    TO_DATE(REGEXP_SUBSTR({{ column }}, 'date=([^/]+)/', 1, 1, 'e', 1), 'YYYY-MM-DD')
{%- endmacro %}

{% macro source_file_version(column) -%}
    TO_NUMBER(REGEXP_SUBSTR({{ column }}, '_v([0-9]+)[.]', 1, 1, 'e', 1))
{%- endmacro %}

{#
  Condition d'un QUALIFY : garde la version la plus haute du flux, par terminal et journée couverte. Un fichier
  rectificatif est complet, donc une ligne absente de la dernière version disparaît (accord, section 6).
  Limite : une version sans aucune ligne ne laisse pas de trace dans TOP_RAW, la précédente resterait lue.
#}
{% macro is_latest_file_version() -%}
    file_version = MAX(file_version) OVER (PARTITION BY terminal_id, file_business_date)
{%- endmacro %}
