{#
  Poids reçu en texte vers des kilogrammes, NUMBER(10,2). Lecture en décimal exact, jamais en FLOAT.
  Unités : kg (Alpha), t (Beta). Une valeur illisible donne NULL. Les livres de Gamma viendront au Sprint 4.
#}
{% macro weight_to_kg(column, unit) -%}
    {%- if unit == 'kg' -%}
        TRY_TO_DECIMAL({{ column }}, 10, 2)
    {%- elif unit == 't' -%}
        (TRY_TO_DECIMAL({{ column }}, 10, 5) * 1000)::NUMBER(10, 2)
    {%- else -%}
        {{ exceptions.raise_compiler_error("weight_to_kg : unité inconnue '" ~ unit ~ "'") }}
    {%- endif -%}
{%- endmacro %}
