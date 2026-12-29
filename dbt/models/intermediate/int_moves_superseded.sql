SELECT
    {{ canonical_key('source_record_id') }} AS move_id,
    * EXCLUDE (is_current)
FROM {{ ref('int_moves_versioned') }}
WHERE NOT is_current
