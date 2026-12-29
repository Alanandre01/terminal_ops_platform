-- La longueur et le TEU publiés sont exactement ceux du référentiel. Un unit test ne suffit pas : dbt convertit la valeur
-- attendue dans le type de la colonne, donc un type trop court qui arrondit 2,25 à 2 y passe inaperçu.
-- Bloquant : un TEU faux fausse l'occupation du parc.
{{ config(severity='error') }}

SELECT
    containers.container_number,
    containers.iso_type_code,
    containers.length_ft,
    containers.teu
FROM {{ ref('silver_containers') }} AS containers
INNER JOIN {{ ref('ref_iso_size_type') }} AS size_types
    ON containers.iso_type_code = size_types.iso_type_code
WHERE
    containers.length_ft IS DISTINCT FROM size_types.length_ft
    OR containers.teu IS DISTINCT FROM size_types.teu
