WITH source_rows AS (
    SELECT
        {{ source_file_terminal('source_file') }} AS terminal_id,
        {{ source_file_business_date('source_file') }} AS file_business_date,
        {{ source_file_version('source_file') }} AS file_version,
        source_file,
        source_row_number,
        loaded_at,
        load_id,
        {{ blank_to_null('move_id') }} AS move_id,
        {{ blank_to_null('move_code') }} AS move_code,
        {{ blank_to_null('move_status') }} AS move_status,
        {{ blank_to_null('container_no') }} AS container_no,
        {{ blank_to_null('iso_type') }} AS iso_type,
        {{ blank_to_null('weight_kg') }} AS weight_kg,
        {{ blank_to_null('from_loc') }} AS from_loc,
        {{ blank_to_null('to_loc') }} AS to_loc,
        {{ blank_to_null('che_code') }} AS che_code,
        {{ blank_to_null('call_no') }} AS call_no,
        {{ blank_to_null('start_time') }} AS start_time,
        {{ blank_to_null('end_time') }} AS end_time,
        {{ blank_to_null('corrected_from_id') }} AS corrected_from_id
    FROM {{ source('tos_alpha', 'moves') }}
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

typed_rows AS (
    SELECT
        latest_rows.*,
        terminals.timezone,
        {{ normalize_container_number('latest_rows.container_no') }} AS container_number,
        TRY_TO_TIMESTAMP_NTZ(latest_rows.start_time, 'YYYY-MM-DD HH24:MI:SS') AS started_at_local,
        TRY_TO_TIMESTAMP_NTZ(latest_rows.end_time, 'YYYY-MM-DD HH24:MI:SS') AS ended_at_local
    FROM latest_rows
    LEFT JOIN {{ ref('cfg_terminals') }} AS terminals
        ON latest_rows.terminal_id = terminals.terminal_id
),

started_rows AS (
    SELECT
        *,
        {{ local_to_utc('started_at_local', 'timezone') }} AS started_at_utc
    FROM typed_rows
)

SELECT
    'TOS_ALPHA' AS source_system,
    terminal_id,
    move_id AS source_record_id,
    NULL::NUMBER(38, 0) AS source_version,
    move_code AS source_move_code,
    NULL::BOOLEAN AS source_restow_flag,
    move_status AS source_move_status,
    container_number,
    {{ is_check_digit_valid('container_number') }} AS is_check_digit_valid,
    iso_type AS iso_type_code,
    {{ weight_to_kg('weight_kg', 'kg') }} AS gross_weight_kg,
    from_loc AS source_from_location,
    to_loc AS source_to_location,
    che_code AS source_che_code,
    call_no AS source_call_number,
    started_at_utc,
    {{ local_to_utc('ended_at_local', 'timezone', not_before_utc='started_at_utc') }} AS ended_at_utc,
    (
        {{ is_ambiguous_local_time('started_at_local', 'timezone') }}
        OR {{ is_ambiguous_local_time('ended_at_local', 'timezone') }}
    ) AS has_ambiguous_time,
    corrected_from_id AS corrects_source_record_id,
    file_business_date,
    file_version,
    source_file,
    source_row_number,
    1::NUMBER(18, 0) AS received_row_count,
    CONVERT_TIMEZONE('UTC', loaded_at)::TIMESTAMP_NTZ AS loaded_at,
    load_id
FROM started_rows
