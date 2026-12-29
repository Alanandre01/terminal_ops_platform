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
        {{ blank_to_null('container_no') }} AS container_no,
        {{ blank_to_null('iso_type') }} AS iso_type
    FROM {{ source('tos_alpha', 'initial_stock') }}
),

latest_rows AS (
    SELECT
        *,
        {{ normalize_container_number('container_no') }} AS container_number
    FROM source_rows
    QUALIFY {{ is_latest_file_version() }}
)

SELECT
    'TOS_ALPHA' AS source_system,
    terminal_id,
    container_no AS source_record_id,
    container_number,
    {{ is_check_digit_valid('container_number') }} AS is_check_digit_valid,
    iso_type AS iso_type_code,
    file_business_date,
    file_version,
    source_file,
    source_row_number,
    1::NUMBER(18, 0) AS received_row_count,
    CONVERT_TIMEZONE('UTC', loaded_at)::TIMESTAMP_NTZ AS loaded_at,
    load_id
FROM latest_rows
