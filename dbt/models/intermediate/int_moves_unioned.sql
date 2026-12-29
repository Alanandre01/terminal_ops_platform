-- Colonnes nommées une à une : un UNION ALL associe les colonnes par position, un ordre différent les mélangerait.
WITH all_moves AS (
    SELECT
        source_system,
        terminal_id,
        source_record_id,
        source_version,
        source_move_code,
        source_restow_flag,
        source_move_status,
        container_number,
        is_check_digit_valid,
        iso_type_code,
        gross_weight_kg,
        source_from_location,
        source_to_location,
        source_che_code,
        source_call_number,
        started_at_utc,
        ended_at_utc,
        has_ambiguous_time,
        corrects_source_record_id,
        file_business_date,
        file_version,
        source_file,
        source_row_number,
        received_row_count,
        loaded_at,
        load_id
    FROM {{ ref('stg_tos_alpha__moves') }}
    UNION ALL
    SELECT
        source_system,
        terminal_id,
        source_record_id,
        source_version,
        source_move_code,
        source_restow_flag,
        source_move_status,
        container_number,
        is_check_digit_valid,
        iso_type_code,
        gross_weight_kg,
        source_from_location,
        source_to_location,
        source_che_code,
        source_call_number,
        started_at_utc,
        ended_at_utc,
        has_ambiguous_time,
        corrects_source_record_id,
        file_business_date,
        file_version,
        source_file,
        source_row_number,
        received_row_count,
        loaded_at,
        load_id
    FROM {{ ref('stg_tos_beta__moves') }}
)

SELECT all_moves.*
FROM all_moves
INNER JOIN {{ ref('cfg_terminals') }} AS terminals
    ON all_moves.terminal_id = terminals.terminal_id
WHERE terminals.is_active
