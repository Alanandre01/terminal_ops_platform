-- La ligne est choisie avant la vérification des codes : si la plus récente a un code inconnu, le mouvement est incomplet.
-- Une ligne plus ancienne n'est jamais publiée à sa place.
WITH current_rows AS (
    SELECT *
    FROM {{ ref('int_moves_versioned') }}
    WHERE is_current
),

-- Version commune aux trois seeds (assert_mapping_version_is_shared). Portée aussi par une ligne sans correspondance.
mapping_release AS (
    SELECT MAX(mapping_version) AS mapping_version
    FROM {{ ref('mapping_move_categories') }}
),

mapped_rows AS (
    SELECT
        current_rows.*,
        categories.move_category,
        statuses.move_status,
        origins.location AS from_location,
        destinations.location AS to_location,
        mapping_release.mapping_version
    FROM current_rows
    CROSS JOIN mapping_release
    LEFT JOIN {{ ref('mapping_move_categories') }} AS categories
        ON
            current_rows.source_system = categories.source_system
            AND current_rows.source_move_code = categories.source_code
            AND current_rows.source_restow_flag IS NOT DISTINCT FROM categories.restow_flag
    LEFT JOIN {{ ref('mapping_move_statuses') }} AS statuses
        ON
            current_rows.source_system = statuses.source_system
            AND current_rows.source_move_status = statuses.source_code
    LEFT JOIN {{ ref('mapping_locations') }} AS origins
        ON
            current_rows.source_system = origins.source_system
            AND current_rows.source_from_location = origins.source_code
    LEFT JOIN {{ ref('mapping_locations') }} AS destinations
        ON
            current_rows.source_system = destinations.source_system
            AND current_rows.source_to_location = destinations.source_code
)

SELECT
    {{ canonical_key('source_record_id') }} AS move_id,
    move_category,
    move_status,
    container_number,
    {{ canonical_key('source_call_number') }} AS vessel_call_id,
    {{ canonical_key('source_che_code') }} AS che_id,
    from_location,
    to_location,
    started_at_utc,
    ended_at_utc,
    {{ business_date('ended_at_utc') }} AS business_date,
    gross_weight_kg,
    corrects_source_record_id,
    has_ambiguous_time,
    source_system,
    terminal_id,
    source_record_id,
    source_file,
    loaded_at,
    mapping_version,
    (
        source_record_id IS NOT NULL
        AND move_category IS NOT NULL
        AND move_status IS NOT NULL
        AND from_location IS NOT NULL
        AND to_location IS NOT NULL
    ) AS is_complete,
    source_move_code,
    source_restow_flag,
    source_move_status,
    source_from_location,
    source_to_location,
    source_che_code,
    source_call_number,
    iso_type_code,
    is_check_digit_valid,
    file_business_date,
    source_row_number
FROM mapped_rows
