{#
  Clé canonique d'un objet d'un TOS : hash de source_system, terminal_id et de l'identifiant source, dans cet ordre
  (ADR 003). L'identifiant reste du texte. Sans identifiant, la clé est NULL : generate_surrogate_key donnerait le même
  hash à tous les enregistrements sans identifiant.
  Le modèle doit exposer source_system et terminal_id.
#}
{% macro canonical_key(source_id) -%}
    IFF(
        {{ source_id }} IS NULL,
        NULL,
        {{ dbt_utils.generate_surrogate_key(['source_system', 'terminal_id', source_id]) }}
    )
{%- endmacro %}
