WITH source_rows AS (
    SELECT
        {{ source_file_terminal('source_file') }} AS terminal_id,
        {{ source_file_business_date('source_file') }} AS file_business_date,
        {{ source_file_version('source_file') }} AS file_version,
        source_file,
        source_row_number,
        loaded_at,
        load_id,
        {{ blank_to_null('call_no') }} AS call_no,
        {{ blank_to_null('vessel_imo') }} AS vessel_imo,
        {{ blank_to_null('vessel_name') }} AS vessel_name,
        {{ blank_to_null('voyage') }} AS voyage,
        {{ blank_to_null('eta') }} AS eta,
        {{ blank_to_null('ata') }} AS ata,
        {{ blank_to_null('berthed_at') }} AS berthed_at,
        {{ blank_to_null('departed_at') }} AS departed_at
    FROM {{ source('tos_alpha', 'vessel_calls') }}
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
        TRY_TO_TIMESTAMP_NTZ(latest_rows.eta, 'YYYY-MM-DD HH24:MI:SS') AS eta_port_local,
        TRY_TO_TIMESTAMP_NTZ(latest_rows.ata, 'YYYY-MM-DD HH24:MI:SS') AS ata_port_local,
        TRY_TO_TIMESTAMP_NTZ(latest_rows.berthed_at, 'YYYY-MM-DD HH24:MI:SS') AS berthed_at_local,
        TRY_TO_TIMESTAMP_NTZ(latest_rows.departed_at, 'YYYY-MM-DD HH24:MI:SS') AS departed_at_local
    FROM latest_rows
    LEFT JOIN {{ ref('cfg_terminals') }} AS terminals
        ON latest_rows.terminal_id = terminals.terminal_id
),

-- Arrivée, accostage, départ : chaque étape se compare à la précédente, déjà en UTC (ADR 002).
arrived_rows AS (
    SELECT
        *,
        {{ local_to_utc('eta_port_local', 'timezone') }} AS eta_port_utc,
        {{ local_to_utc('ata_port_local', 'timezone') }} AS ata_port_utc
    FROM typed_rows
),

berthed_rows AS (
    SELECT
        *,
        {{ local_to_utc('berthed_at_local', 'timezone', not_before_utc='ata_port_utc') }} AS berthed_at_utc
    FROM arrived_rows
)

SELECT
    'TOS_ALPHA' AS source_system,
    terminal_id,
    call_no AS source_record_id,
    NULL::NUMBER(38, 0) AS source_version,
    vessel_imo AS imo_number,
    vessel_name,
    voyage AS voyage_number,
    eta_port_utc,
    ata_port_utc,
    berthed_at_utc,
    {{ local_to_utc('departed_at_local', 'timezone', not_before_utc='berthed_at_utc') }} AS departed_at_utc,
    (
        {{ is_ambiguous_local_time('eta_port_local', 'timezone') }}
        OR {{ is_ambiguous_local_time('ata_port_local', 'timezone') }}
        OR {{ is_ambiguous_local_time('berthed_at_local', 'timezone') }}
        OR {{ is_ambiguous_local_time('departed_at_local', 'timezone') }}
    ) AS has_ambiguous_time,
    file_business_date,
    file_version,
    source_file,
    source_row_number,
    1::NUMBER(18, 0) AS received_row_count,
    CONVERT_TIMEZONE('UTC', loaded_at)::TIMESTAMP_NTZ AS loaded_at,
    load_id
FROM berthed_rows
