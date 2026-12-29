-- Une heure, un poids ou une version reçus mais illisibles deviennent NULL au staging, comme une valeur absente.
-- Une heure sans suffixe Z est dans ce cas : l'accord d'interface (section 4) prévoit l'UTC. Le chargeur ne contrôle
-- pas ces formats ; ce test est le seul à le faire. Bloquant : l'accord (section 8) refuse un changement de format.
-- Un indicateur restow illisible n'est pas testé ici : sans correspondance, la ligne part en quarantaine.
{{ config(severity='error') }}

WITH untyped_moves AS (
    SELECT
        'moves' AS feed,
        staged.source_file,
        staged.source_row_number
    FROM {{ ref('stg_tos_beta__moves') }} AS staged
    INNER JOIN {{ source('tos_beta', 'moves') }} AS received
        ON
            staged.source_file = received.source_file
            AND staged.source_row_number = received.source_row_number
    WHERE
        (TRIM(received.record:version::VARCHAR) != '' AND staged.source_version IS NULL)
        OR (TRIM(received.record:started_at::VARCHAR) != '' AND staged.started_at_utc IS NULL)
        OR (TRIM(received.record:completed_at::VARCHAR) != '' AND staged.ended_at_utc IS NULL)
        OR (TRIM(received.record:container.weight_t::VARCHAR) != '' AND staged.gross_weight_kg IS NULL)
),

untyped_vessel_calls AS (
    SELECT
        'vessel_calls' AS feed,
        staged.source_file,
        staged.source_row_number
    FROM {{ ref('stg_tos_beta__vessel_calls') }} AS staged
    INNER JOIN {{ source('tos_beta', 'vessel_calls') }} AS received
        ON
            staged.source_file = received.source_file
            AND staged.source_row_number = received.source_row_number
    WHERE
        (TRIM(received.record:version::VARCHAR) != '' AND staged.source_version IS NULL)
        OR (TRIM(received.record:eta::VARCHAR) != '' AND staged.eta_port_utc IS NULL)
        OR (TRIM(received.record:ata::VARCHAR) != '' AND staged.ata_port_utc IS NULL)
        OR (TRIM(received.record:berthed_at::VARCHAR) != '' AND staged.berthed_at_utc IS NULL)
        OR (TRIM(received.record:departed_at::VARCHAR) != '' AND staged.departed_at_utc IS NULL)
)

SELECT * FROM untyped_moves
UNION ALL
SELECT * FROM untyped_vessel_calls
