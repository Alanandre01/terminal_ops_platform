{# Numéro de conteneur normalisé : majuscules, sans espace ni tiret. Aucun caractère n'est corrigé. #}
{% macro normalize_container_number(column) -%}
    UPPER(REPLACE(REPLACE({{ column }}, ' ', ''), '-', ''))
{%- endmacro %}

{#
  Vrai si le onzième caractère est le chiffre de contrôle ISO 6346 des dix premiers. Attend un numéro normalisé.
  - Valeur d'un caractère : sa position dans la chaîne ci-dessous, en partant de 0. Les tirets bas occupent les
    valeurs 11, 22 et 33, que la norme saute : A vaut 10, B vaut 12, K vaut 21, L vaut 23.
  - Le caractère de rang i (de 0 à 9) est multiplié par 2 puissance i. Le chiffre est la somme modulo 11 ; un
    reste de 10 donne 0.
  - Un numéro qui n'a pas quatre lettres puis sept chiffres est faux, jamais vide. Un numéro absent reste vide.
#}
{% macro is_check_digit_valid(column) -%}
    CASE
        WHEN {{ column }} IS NULL THEN NULL
        WHEN NOT REGEXP_LIKE({{ column }}, '[A-Z]{4}[0-9]{7}') THEN FALSE
        ELSE
            MOD(MOD(
                {%- for i in range(10) %}
                {% if not loop.first %}+ {% endif -%}
                (POSITION(SUBSTR({{ column }}, {{ i + 1 }}, 1) IN '0123456789A_BCDEFGHIJK_LMNOPQRSTU_VWXYZ') - 1) * {{ 2 ** i }}
                {%- endfor %},
                11
            ), 10)::VARCHAR = SUBSTR({{ column }}, 11, 1)
    END
{%- endmacro %}
