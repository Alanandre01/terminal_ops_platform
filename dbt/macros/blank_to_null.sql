{#
  Une chaîne vide ou faite d'espaces devient NULL. Toute autre valeur reste telle que reçue, espaces
  compris : un code écrit autrement doit rester visible et partir en quarantaine.
  NULLIF(TRIM(x), '') ne convient pas : il renverrait la valeur sans ses espaces.
#}
{% macro blank_to_null(column) -%}
    IFF(TRIM({{ column }}) = '', NULL, {{ column }})
{%- endmacro %}
