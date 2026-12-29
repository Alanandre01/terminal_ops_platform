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
    FROM {{ source('tos_beta', 'moves') }}
),

period_rows AS (
    SELECT *
    FROM source_rows
    WHERE {{ dev_period_filter('file_business_date', is_dev_target()) }}
),

latest_rows AS (
    SELECT *
    FROM period_rows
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
        {{ blank_to_null('record:event_id::VARCHAR') }} AS event_id,
        {{ blank_to_null('record:version::VARCHAR') }} AS record_version,
        {{ blank_to_null('record:type::VARCHAR') }} AS move_type,
        {{ blank_to_null('record:restow::VARCHAR') }} AS restow,
        {{ blank_to_null('record:status::VARCHAR') }} AS move_status,
        {{ blank_to_null('record:container.number::VARCHAR') }} AS container_number_received,
        {{ blank_to_null('record:container.iso::VARCHAR') }} AS container_iso,
        {{ blank_to_null('record:container.weight_t::VARCHAR') }} AS container_weight_t,
        {{ blank_to_null('record:route.from::VARCHAR') }} AS route_from,
        {{ blank_to_null('record:route.to::VARCHAR') }} AS route_to,
        {{ blank_to_null('record:equipment::VARCHAR') }} AS equipment,
        {{ blank_to_null('record:visit_id::VARCHAR') }} AS visit_id,
        {{ blank_to_null('record:started_at::VARCHAR') }} AS started_at,
        {{ blank_to_null('record:completed_at::VARCHAR') }} AS completed_at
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
    event_id AS source_record_id,
    TRY_TO_NUMBER(record_version) AS source_version,
    move_type AS source_move_code,
    TRY_TO_BOOLEAN(restow) AS source_restow_flag,
    move_status AS source_move_status,
    container_number,
    {{ is_check_digit_valid('container_number') }} AS is_check_digit_valid,
    container_iso AS iso_type_code,
    {{ weight_to_kg('container_weight_t', 't') }} AS gross_weight_kg,
    route_from AS source_from_location,
    route_to AS source_to_location,
    equipment AS source_che_code,
    visit_id AS source_call_number,
    {{ utc_text_to_timestamp('started_at') }} AS started_at_utc,
    {{ utc_text_to_timestamp('completed_at') }} AS ended_at_utc,
    FALSE AS has_ambiguous_time,
    NULL::VARCHAR AS corrects_source_record_id,
    file_business_date,
    file_version,
    source_file,
    source_row_number,
    received_row_count,
    CONVERT_TIMEZONE('UTC', loaded_at)::TIMESTAMP_NTZ AS loaded_at,
    load_id
FROM normalized_rows
