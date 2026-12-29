WITH current_rows AS (
    SELECT *
    FROM {{ ref('int_vessel_calls_versioned') }}
    WHERE is_current
),

-- Version commune aux trois seeds mapping_*. Aucun code d'escale n'est traduit, la colonne sert à la traçabilité.
mapping_release AS (
    SELECT MAX(mapping_version) AS mapping_version
    FROM {{ ref('mapping_move_categories') }}
),

traced_rows AS (
    SELECT
        current_rows.*,
        mapping_release.mapping_version
    FROM current_rows
    CROSS JOIN mapping_release
)

SELECT
    {{ canonical_key('source_record_id') }} AS vessel_call_id,
    imo_number,
    vessel_name,
    voyage_number,
    eta_port_utc,
    ata_port_utc,
    berthed_at_utc,
    departed_at_utc,
    {{ business_date('departed_at_utc') }} AS business_date,
    has_ambiguous_time,
    source_system,
    terminal_id,
    source_record_id,
    source_file,
    loaded_at,
    mapping_version
FROM traced_rows
