-- Les trois seeds mapping_* portent la même version : la Silver n'a qu'une colonne mapping_version.
-- Le test échoue et liste les versions trouvées dès qu'il y en a plus d'une.
{{ config(severity='error') }}

WITH all_versions AS (
    SELECT
        'mapping_move_categories' AS seed_name,
        mapping_version
    FROM {{ ref('mapping_move_categories') }}
    UNION ALL
    SELECT
        'mapping_move_statuses' AS seed_name,
        mapping_version
    FROM {{ ref('mapping_move_statuses') }}
    UNION ALL
    SELECT
        'mapping_locations' AS seed_name,
        mapping_version
    FROM {{ ref('mapping_locations') }}
),

version_count AS (
    SELECT COUNT(DISTINCT mapping_version) AS nb_versions
    FROM all_versions
)

SELECT DISTINCT
    all_versions.seed_name,
    all_versions.mapping_version
FROM all_versions
CROSS JOIN version_count
WHERE version_count.nb_versions > 1
