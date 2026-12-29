SELECT
    move_id,
    move_category,
    move_status,
    container_number,
    vessel_call_id,
    che_id,
    from_location,
    to_location,
    started_at_utc,
    ended_at_utc,
    business_date,
    gross_weight_kg,
    corrects_source_record_id,
    has_ambiguous_time,
    source_system,
    terminal_id,
    source_record_id,
    source_file,
    loaded_at,
    mapping_version
FROM {{ ref('int_moves_mapped') }}
WHERE is_complete
