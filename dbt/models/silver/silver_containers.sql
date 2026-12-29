-- Un conteneur est décrit par sa mention la plus récente : journée couverte, mouvement avant stock initial, heure la plus
-- tardive, puis identifiant source et terminal pour que le résultat ne change pas d'un build à l'autre.
WITH latest_sightings AS (
    SELECT *
    FROM {{ ref('int_container_sightings') }}
    QUALIFY ROW_NUMBER() OVER (
        PARTITION BY container_number
        ORDER BY
            file_business_date DESC,
            is_move DESC,
            seen_at_utc DESC NULLS LAST,
            source_record_id DESC,
            terminal_id DESC
    ) = 1
),

mapping_release AS (
    SELECT MAX(mapping_version) AS mapping_version
    FROM {{ ref('mapping_move_categories') }}
)

SELECT
    latest_sightings.container_number,
    latest_sightings.iso_type_code,
    size_types.length_ft::NUMBER(2, 0) AS length_ft,
    size_types.teu::NUMBER(3, 2) AS teu,
    LEFT(latest_sightings.container_number, 4) AS owner_prefix,
    latest_sightings.is_check_digit_valid,
    latest_sightings.source_system,
    latest_sightings.terminal_id,
    latest_sightings.source_record_id,
    latest_sightings.source_file,
    latest_sightings.loaded_at,
    mapping_release.mapping_version
FROM latest_sightings
CROSS JOIN mapping_release
LEFT JOIN {{ ref('ref_iso_size_type') }} AS size_types
    ON latest_sightings.iso_type_code = size_types.iso_type_code
