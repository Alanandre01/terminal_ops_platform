-- Déposé une seule fois, avec la journée du 1er octobre : lu en entier, même en dev (ADR 008).
WITH source_rows AS (
    SELECT
        {{ source_file_terminal('source_file') }} AS terminal_id,
        {{ source_file_business_date('source_file') }} AS file_business_date,
        {{ source_file_version('source_file') }} AS file_version,
        source_file,
        source_row_number,
        loaded_at,
        load_id,
        record
    FROM {{ source('tos_beta', 'initial_stock') }}
),

latest_rows AS (
    SELECT *
    FROM source_rows
    QUALIFY {{ is_latest_file_version() }}
),

-- Une copie exacte est retirée ; la ligne gardée porte le nombre de copies reçues.
distinct_rows AS (
    SELECT
        *,
        COUNT(*) OVER ({{ exact_copies_window() }}) AS received_row_count
    FROM latest_rows
    QUALIFY ROW_NUMBER() OVER ({{ exact_copies_window() }} ORDER BY source_row_number) = 1
),

flattened_rows AS (
    SELECT
        * EXCLUDE (record),
        {{ blank_to_null('record:container.number::VARCHAR') }} AS container_number_received,
        {{ blank_to_null('record:container.iso::VARCHAR') }} AS container_iso
    FROM distinct_rows
),

normalized_rows AS (
    SELECT
        *,
        {{ normalize_container_number('container_number_received') }} AS container_number
    FROM flattened_rows
)

SELECT
    'TOS_BETA' AS source_system,
    terminal_id,
    container_number_received AS source_record_id,
    container_number,
    {{ is_check_digit_valid('container_number') }} AS is_check_digit_valid,
    container_iso AS iso_type_code,
    file_business_date,
    file_version,
    source_file,
    source_row_number,
    received_row_count,
    CONVERT_TIMEZONE('UTC', loaded_at)::TIMESTAMP_NTZ AS loaded_at,
    load_id
FROM normalized_rows
