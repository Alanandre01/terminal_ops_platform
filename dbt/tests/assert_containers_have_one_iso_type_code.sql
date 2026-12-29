-- Conteneurs cités avec plusieurs codes taille-type. silver_containers garde le plus récent : le TEU peut être faux tant
-- que le TOS n'a pas corrigé la ligne qui porte un mauvais numéro.
-- Alerte seulement : une faute de saisie d'un TOS ne doit pas arrêter la publication.
{{ config(severity='warn') }}

SELECT
    container_number,
    COUNT(DISTINCT iso_type_code) AS nb_iso_type_codes,
    LISTAGG(DISTINCT iso_type_code, ', ') WITHIN GROUP (ORDER BY iso_type_code) AS iso_type_codes
FROM {{ ref('int_container_sightings') }}
GROUP BY container_number
HAVING COUNT(DISTINCT iso_type_code) > 1
