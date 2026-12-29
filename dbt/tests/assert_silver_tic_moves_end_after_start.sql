-- Mouvements dont la fin tombe avant le début. Les heures sont publiées telles que le TOS les déclare.
-- Alerte seulement : Beta corrige en général ce cas dans la version suivante, et le mouvement a bien eu lieu.
{{ config(severity='warn') }}

SELECT
    move_id,
    terminal_id,
    source_record_id,
    started_at_utc,
    ended_at_utc
FROM {{ ref('silver_tic_moves') }}
WHERE ended_at_utc < started_at_utc
