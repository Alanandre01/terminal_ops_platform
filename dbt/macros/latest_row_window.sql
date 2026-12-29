{#
  Fenêtre des lignes d'un même enregistrement, la plus récente en premier : journée couverte, version de fichier, version
  Beta (docs/interface_agreement.md, section 6). Utilisée par int_moves_versioned et int_vessel_calls_versioned.
#}
{% macro latest_row_window() -%}
    PARTITION BY source_system, terminal_id, is_unidentified, version_group
    ORDER BY file_business_date DESC, file_version DESC, source_version DESC NULLS LAST
{%- endmacro %}
