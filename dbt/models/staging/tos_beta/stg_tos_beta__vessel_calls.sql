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
    FROM {{ source('tos_beta', 'vessel_calls') }}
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
        {{ blank_to_null('record:visit_id::VARCHAR') }} AS visit_id,
        {{ blank_to_null('record:version::VARCHAR') }} AS record_version,
        {{ blank_to_null('record:vessel.imo::VARCHAR') }} AS vessel_imo,
        {{ blank_to_null('record:vessel.name::VARCHAR') }} AS vessel_name,
        {{ blank_to_null('record:vessel.voyage::VARCHAR') }} AS vessel_voyage,
        {{ blank_to_null('record:eta::VARCHAR') }} AS eta,
        {{ blank_to_null('record:ata::VARCHAR') }} AS ata,
        {{ blank_to_null('record:berthed_at::VARCHAR') }} AS berthed_at,
        {{ blank_to_null('record:departed_at::VARCHAR') }} AS departed_at
    FROM distinct_rows
)

SELECT
    'TOS_BETA' AS source_system,
    terminal_id,
    visit_id AS source_record_id,
    TRY_TO_NUMBER(record_version) AS source_version,
    vessel_imo AS imo_number,
    vessel_name,
    vessel_voyage AS voyage_number,
    {{ utc_text_to_timestamp('eta') }} AS eta_port_utc,
    {{ utc_text_to_timestamp('ata') }} AS ata_port_utc,
    {{ utc_text_to_timestamp('berthed_at') }} AS berthed_at_utc,
    {{ utc_text_to_timestamp('departed_at') }} AS departed_at_utc,
    FALSE AS has_ambiguous_time,
    file_business_date,
    file_version,
    source_file,
    source_row_number,
    received_row_count,
    CONVERT_TIMEZONE('UTC', loaded_at)::TIMESTAMP_NTZ AS loaded_at,
    load_id
FROM flattened_rows
