-- Mouvements exclus de silver_tic_moves, avec les valeurs reçues. La table est reconstruite à chaque run : une ligne en
-- sort d'elle-même quand la correspondance manquante est ajoutée ou que le TOS corrige le mouvement.
SELECT
    move_id,
    rejection_reasons,
    source_move_code,
    source_restow_flag,
    source_move_status,
    source_from_location,
    source_to_location,
    container_number,
    gross_weight_kg,
    started_at_utc,
    ended_at_utc,
    file_business_date,
    source_system,
    terminal_id,
    source_record_id,
    source_file,
    source_row_number,
    loaded_at,
    mapping_version
FROM {{ ref('int_moves_mapped') }}
WHERE NOT is_complete
