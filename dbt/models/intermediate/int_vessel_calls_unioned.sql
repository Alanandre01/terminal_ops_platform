-- Colonnes nommées une à une : un UNION ALL associe les colonnes par position, un ordre différent les mélangerait.
WITH all_vessel_calls AS (
    SELECT
        source_system,
        terminal_id,
        source_record_id,
        source_version,
        imo_number,
        vessel_name,
        voyage_number,
        eta_port_utc,
        ata_port_utc,
        berthed_at_utc,
        departed_at_utc,
        has_ambiguous_time,
        file_business_date,
        file_version,
        source_file,
        source_row_number,
        received_row_count,
        loaded_at,
        load_id
    FROM {{ ref('stg_tos_alpha__vessel_calls') }}
    UNION ALL
    SELECT
        source_system,
        terminal_id,
        source_record_id,
        source_version,
        imo_number,
        vessel_name,
        voyage_number,
        eta_port_utc,
        ata_port_utc,
        berthed_at_utc,
        departed_at_utc,
        has_ambiguous_time,
        file_business_date,
        file_version,
        source_file,
        source_row_number,
        received_row_count,
        loaded_at,
        load_id
    FROM {{ ref('stg_tos_beta__vessel_calls') }}
)

SELECT all_vessel_calls.*
FROM all_vessel_calls
INNER JOIN {{ ref('cfg_terminals') }} AS terminals
    ON all_vessel_calls.terminal_id = terminals.terminal_id
WHERE terminals.is_active
