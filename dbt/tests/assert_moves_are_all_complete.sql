-- Provisoire, jusqu'à quarantine_moves (Sprint 2, story 8) : liste les mouvements exclus de la Silver parce qu'un code n'a
-- pas de correspondance ou que l'identifiant source est vide.
-- Bloquant : sans quarantaine, rien d'autre ne signalerait la perte.
{{ config(severity='error') }}

SELECT
    source_system,
    terminal_id,
    source_record_id,
    source_move_code,
    source_restow_flag,
    source_move_status,
    source_from_location,
    source_to_location,
    source_file,
    source_row_number
FROM {{ ref('int_moves_mapped') }}
WHERE NOT is_complete
