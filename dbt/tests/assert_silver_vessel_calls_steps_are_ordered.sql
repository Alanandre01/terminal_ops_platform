-- Escales dont l'accostage tombe avant l'arrivée au port, ou le départ avant l'accostage. Les heures sont publiées telles
-- que le TOS les déclare. Alerte seulement : une version suivante peut corriger l'heure, et l'escale a bien eu lieu.
{{ config(severity='warn') }}

SELECT
    vessel_call_id,
    terminal_id,
    source_record_id,
    ata_port_utc,
    berthed_at_utc,
    departed_at_utc
FROM {{ ref('silver_vessel_calls') }}
WHERE
    berthed_at_utc < ata_port_utc
    OR departed_at_utc < berthed_at_utc
