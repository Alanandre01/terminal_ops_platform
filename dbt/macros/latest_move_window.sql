{# Fenêtre des lignes d'un même mouvement, la plus récente en premier. Utilisée par int_moves_versioned. #}
{% macro latest_move_window() -%}
    PARTITION BY source_system, terminal_id, is_unidentified, version_group
    ORDER BY file_business_date DESC, file_version DESC, source_version DESC NULLS LAST
{%- endmacro %}
