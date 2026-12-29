{{ config(severity='warn') }}

SELECT
    terminal_id,
    file_business_date,
    COUNT(*) AS nb_moves,
    COUNT_IF(NOT is_check_digit_valid) AS nb_wrong_check_digits
FROM {{ ref('int_moves_mapped') }}
WHERE move_status IS DISTINCT FROM 'CANCELLED'
GROUP BY terminal_id, file_business_date
HAVING COUNT_IF(NOT is_check_digit_valid) > COUNT(*) * {{ var('check_digit_warn_rate') }}
