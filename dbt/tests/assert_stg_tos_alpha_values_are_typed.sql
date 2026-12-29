-- Une heure ou un poids reçu mais illisible devient NULL au staging, comme une valeur absente : le mouvement
-- passerait pour planifié ou en cours. Le chargeur ne contrôle pas ces formats ; ce test est le seul à le faire.
-- Bloquant : l'accord d'interface (section 8) refuse un changement de format.
{{ config(severity='error') }}

WITH untyped_moves AS (
    SELECT
        'moves' AS feed,
        staged.source_file,
        staged.source_row_number
    FROM {{ ref('stg_tos_alpha__moves') }} AS staged
    INNER JOIN {{ source('tos_alpha', 'moves') }} AS received
        ON
            staged.source_file = received.source_file
            AND staged.source_row_number = received.source_row_number
    WHERE
        (TRIM(received.start_time) != '' AND staged.started_at_utc IS NULL)
        OR (TRIM(received.end_time) != '' AND staged.ended_at_utc IS NULL)
        OR (TRIM(received.weight_kg) != '' AND staged.gross_weight_kg IS NULL)
),

untyped_vessel_calls AS (
    SELECT
        'vessel_calls' AS feed,
        staged.source_file,
        staged.source_row_number
    FROM {{ ref('stg_tos_alpha__vessel_calls') }} AS staged
    INNER JOIN {{ source('tos_alpha', 'vessel_calls') }} AS received
        ON
            staged.source_file = received.source_file
            AND staged.source_row_number = received.source_row_number
    WHERE
        (TRIM(received.eta) != '' AND staged.eta_port_utc IS NULL)
        OR (TRIM(received.ata) != '' AND staged.ata_port_utc IS NULL)
        OR (TRIM(received.berthed_at) != '' AND staged.berthed_at_utc IS NULL)
        OR (TRIM(received.departed_at) != '' AND staged.departed_at_utc IS NULL)
)

SELECT * FROM untyped_moves
UNION ALL
SELECT * FROM untyped_vessel_calls
