-- Une ligne par mention d'un conteneur : mouvement publié et non annulé, ou stock initial. Une ligne annulée porte parfois
-- le numéro d'un autre conteneur (docs/semantic_dictionary.md, section 5).
WITH move_rows AS (
    SELECT
        source_system,
        terminal_id,
        source_record_id,
        container_number,
        iso_type_code,
        is_check_digit_valid,
        file_business_date,
        source_file,
        loaded_at,
        TRUE AS is_move,
        COALESCE(ended_at_utc, started_at_utc) AS seen_at_utc
    FROM {{ ref('int_moves_mapped') }}
    WHERE
        is_complete
        AND move_status != 'CANCELLED'
),

stock_rows AS (
    SELECT
        source_system,
        terminal_id,
        source_record_id,
        container_number,
        iso_type_code,
        is_check_digit_valid,
        file_business_date,
        source_file,
        loaded_at
    FROM {{ ref('stg_tos_alpha__initial_stock') }}
    UNION ALL
    SELECT
        source_system,
        terminal_id,
        source_record_id,
        container_number,
        iso_type_code,
        is_check_digit_valid,
        file_business_date,
        source_file,
        loaded_at
    FROM {{ ref('stg_tos_beta__initial_stock') }}
),

-- Les mouvements sont déjà filtrés dans int_moves_unioned.
active_stock_rows AS (
    SELECT
        stock_rows.*,
        FALSE AS is_move,
        NULL::TIMESTAMP_NTZ AS seen_at_utc
    FROM stock_rows
    INNER JOIN {{ ref('cfg_terminals') }} AS terminals
        ON stock_rows.terminal_id = terminals.terminal_id
    WHERE terminals.is_active
)

SELECT * FROM move_rows
UNION ALL
SELECT * FROM active_stock_rows
