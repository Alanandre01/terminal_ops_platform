-- Aucune ligne reçue ne disparaît sans trace : par fichier lu, la somme de received_row_count redonne le nombre de
-- lignes de TOP_RAW. Le nombre de doublons retirés est la somme de (received_row_count - 1).
-- Bloquant : un écart veut dire que le staging perd ou répète des lignes.
{{ config(severity='error') }}

WITH received_moves AS (
    SELECT
        {{ source_file_terminal('source_file') }} AS terminal_id,
        {{ source_file_business_date('source_file') }} AS file_business_date,
        {{ source_file_version('source_file') }} AS file_version,
        source_file,
        COUNT(*) AS nb_received
    FROM {{ source('tos_beta', 'moves') }}
    GROUP BY source_file
),

expected_moves AS (
    SELECT *
    FROM received_moves
    WHERE {{ dev_period_filter('file_business_date', is_dev_target()) }}
    QUALIFY {{ is_latest_file_version() }}
),

staged_moves AS (
    SELECT
        source_file,
        SUM(received_row_count) AS nb_counted
    FROM {{ ref('stg_tos_beta__moves') }}
    GROUP BY source_file
),

received_vessel_calls AS (
    SELECT
        {{ source_file_terminal('source_file') }} AS terminal_id,
        {{ source_file_business_date('source_file') }} AS file_business_date,
        {{ source_file_version('source_file') }} AS file_version,
        source_file,
        COUNT(*) AS nb_received
    FROM {{ source('tos_beta', 'vessel_calls') }}
    GROUP BY source_file
),

expected_vessel_calls AS (
    SELECT *
    FROM received_vessel_calls
    WHERE {{ dev_period_filter('file_business_date', is_dev_target()) }}
    QUALIFY {{ is_latest_file_version() }}
),

staged_vessel_calls AS (
    SELECT
        source_file,
        SUM(received_row_count) AS nb_counted
    FROM {{ ref('stg_tos_beta__vessel_calls') }}
    GROUP BY source_file
),

received_initial_stock AS (
    SELECT
        {{ source_file_terminal('source_file') }} AS terminal_id,
        {{ source_file_business_date('source_file') }} AS file_business_date,
        {{ source_file_version('source_file') }} AS file_version,
        source_file,
        COUNT(*) AS nb_received
    FROM {{ source('tos_beta', 'initial_stock') }}
    GROUP BY source_file
),

expected_initial_stock AS (
    SELECT *
    FROM received_initial_stock
    QUALIFY {{ is_latest_file_version() }}
),

staged_initial_stock AS (
    SELECT
        source_file,
        SUM(received_row_count) AS nb_counted
    FROM {{ ref('stg_tos_beta__initial_stock') }}
    GROUP BY source_file
)

SELECT
    'moves' AS feed,
    COALESCE(expected_moves.source_file, staged_moves.source_file) AS source_file,
    expected_moves.nb_received,
    staged_moves.nb_counted
FROM expected_moves
FULL OUTER JOIN staged_moves
    ON expected_moves.source_file = staged_moves.source_file
WHERE expected_moves.nb_received IS DISTINCT FROM staged_moves.nb_counted
UNION ALL
SELECT
    'vessel_calls' AS feed,
    COALESCE(expected_vessel_calls.source_file, staged_vessel_calls.source_file) AS source_file,
    expected_vessel_calls.nb_received,
    staged_vessel_calls.nb_counted
FROM expected_vessel_calls
FULL OUTER JOIN staged_vessel_calls
    ON expected_vessel_calls.source_file = staged_vessel_calls.source_file
WHERE expected_vessel_calls.nb_received IS DISTINCT FROM staged_vessel_calls.nb_counted
UNION ALL
SELECT
    'initial_stock' AS feed,
    COALESCE(expected_initial_stock.source_file, staged_initial_stock.source_file) AS source_file,
    expected_initial_stock.nb_received,
    staged_initial_stock.nb_counted
FROM expected_initial_stock
FULL OUTER JOIN staged_initial_stock
    ON expected_initial_stock.source_file = staged_initial_stock.source_file
WHERE expected_initial_stock.nb_received IS DISTINCT FROM staged_initial_stock.nb_counted
