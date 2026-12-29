-- Le numérateur se lit dans quarantine_moves : rattaché à int_moves_mapped seul, ce test empêcherait dbt de reconstruire la
-- quarantaine au moment où il faut la consulter.
{{ config(severity='error') }}

WITH kept_moves AS (
    SELECT
        terminal_id,
        file_business_date,
        COUNT(*) AS nb_moves
    FROM {{ ref('int_moves_mapped') }}
    GROUP BY terminal_id, file_business_date
),

rejected_moves AS (
    SELECT
        terminal_id,
        file_business_date,
        COUNT(*) AS nb_rejected
    FROM {{ ref('quarantine_moves') }}
    GROUP BY terminal_id, file_business_date
)

SELECT
    kept_moves.terminal_id,
    kept_moves.file_business_date,
    kept_moves.nb_moves,
    rejected_moves.nb_rejected
FROM kept_moves
INNER JOIN rejected_moves
    ON
        kept_moves.terminal_id = rejected_moves.terminal_id
        AND kept_moves.file_business_date = rejected_moves.file_business_date
WHERE rejected_moves.nb_rejected > kept_moves.nb_moves * {{ var('quarantine_error_rate') }}
