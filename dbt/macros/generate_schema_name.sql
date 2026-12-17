{#
  Nom du schéma où dbt crée un modèle.
  prod : le nom configuré, tel quel (STAGING, SILVER...).
  Autres cibles : préfixé par le schéma du profil (DBT_ALAN_STAGING...).
#}
{% macro generate_schema_name(custom_schema_name, node) -%}
    {%- if custom_schema_name is none -%}
        {{ target.schema }}
    {%- elif target.name == 'prod' -%}
        {{ custom_schema_name | trim }}
    {%- else -%}
        {{ target.schema }}_{{ custom_schema_name | trim }}
    {%- endif -%}
{%- endmacro %}
