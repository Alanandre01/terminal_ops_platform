SELECT
    {{ canonical_key('source_record_id') }} AS vessel_call_id,
    * EXCLUDE (is_current)
FROM {{ ref('int_vessel_calls_versioned') }}
WHERE NOT is_current
