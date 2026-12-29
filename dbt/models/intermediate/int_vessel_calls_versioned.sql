-- La ligne gardée est celle de la journée couverte la plus récente, puis de la version de fichier la plus haute, puis de
-- la version Beta la plus haute (docs/interface_agreement.md, section 6). L'heure de chargement ne compte pas.
WITH identified_rows AS (
    SELECT
        *,
        -- Sans identifiant, rien ne dit que deux lignes parlent de la même escale : chacune reste seule.
        COALESCE(source_record_id, source_file || '#' || source_row_number) AS version_group,
        source_record_id IS NULL AS is_unidentified
    FROM {{ ref('int_vessel_calls_unioned') }}
),

ranked_rows AS (
    SELECT
        *,
        ROW_NUMBER() OVER ({{ latest_row_window() }}) AS version_rank,
        FIRST_VALUE(file_business_date) OVER ({{ latest_row_window() }}) AS kept_file_business_date,
        FIRST_VALUE(source_version) OVER ({{ latest_row_window() }}) AS kept_source_version,
        FIRST_VALUE(source_file) OVER ({{ latest_row_window() }}) AS kept_source_file,
        FIRST_VALUE(source_row_number) OVER ({{ latest_row_window() }}) AS kept_source_row_number
    FROM identified_rows
)

SELECT
    * EXCLUDE (version_group, is_unidentified, version_rank, kept_file_business_date, kept_source_version),
    version_rank = 1 AS is_current,
    -- Pas de ELSE : une ligne écartée pour une autre raison n'a pas de motif, et un test bloque.
    CASE
        WHEN version_rank = 1 THEN NULL
        WHEN file_business_date < kept_file_business_date THEN 'NEWER_BUSINESS_DATE'
        WHEN source_version < kept_source_version THEN 'NEWER_SOURCE_VERSION'
    END AS superseded_reason
FROM ranked_rows
