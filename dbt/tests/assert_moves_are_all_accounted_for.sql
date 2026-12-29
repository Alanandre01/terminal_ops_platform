-- Par terminal actif : lignes du staging = Silver + quarantaine + lignes écartées. Le staging est relu directement, sans
-- passer par int_moves_unioned, pour qu'une perte dans l'union se voie aussi.
{{ config(severity='error') }}

WITH staged_rows AS (
    SELECT terminal_id
    FROM {{ ref('stg_tos_alpha__moves') }}
    UNION ALL
    SELECT terminal_id
    FROM {{ ref('stg_tos_beta__moves') }}
),

counted_rows AS (
    SELECT
        staged_rows.terminal_id,
        'staging' AS place
    FROM staged_rows
    INNER JOIN {{ ref('cfg_terminals') }} AS terminals
        ON staged_rows.terminal_id = terminals.terminal_id
    WHERE terminals.is_active
    UNION ALL
    SELECT
        terminal_id,
        'silver' AS place
    FROM {{ ref('silver_tic_moves') }}
    UNION ALL
    SELECT
        terminal_id,
        'quarantine' AS place
    FROM {{ ref('quarantine_moves') }}
    UNION ALL
    SELECT
        terminal_id,
        'superseded' AS place
    FROM {{ ref('int_moves_superseded') }}
)

SELECT
    terminal_id,
    COUNT_IF(place = 'staging') AS nb_staging,
    COUNT_IF(place = 'silver') AS nb_silver,
    COUNT_IF(place = 'quarantine') AS nb_quarantine,
    COUNT_IF(place = 'superseded') AS nb_superseded
FROM counted_rows
GROUP BY terminal_id
HAVING COUNT_IF(place = 'staging') != COUNT_IF(place != 'staging')
