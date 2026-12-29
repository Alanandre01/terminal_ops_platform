{#
  Vrai si l'heure locale existe deux fois, au passage à l'heure d'hiver. L'heure lue en première occurrence et
  avancée d'une heure en UTC redonne alors la même heure locale. Aucune date n'est écrite ici : la règle suit le
  fuseau. Une heure vide n'est pas ambiguë.
#}
{% macro is_ambiguous_local_time(local_time, timezone) -%}
    COALESCE(
        CONVERT_TIMEZONE(
            'UTC', {{ timezone }}, DATEADD('hour', 1, CONVERT_TIMEZONE({{ timezone }}, 'UTC', {{ local_time }}))
        ) = {{ local_time }},
        FALSE
    )
{%- endmacro %}

{#
  Heure locale vers UTC (ADR 002). Une heure ambiguë est lue en première occurrence : c'est ce que fait
  CONVERT_TIMEZONE, sans que Snowflake le documente ; un unit test le vérifie.
  Avec not_before_utc (l'étape précédente, déjà en UTC), une heure ambiguë qui tomberait avant elle est lue en
  seconde occurrence, une heure plus tard. Une heure non ambiguë n'est jamais déplacée.
#}
{% macro local_to_utc(local_time, timezone, not_before_utc=none) -%}
    {%- set first_occurrence -%}
        CONVERT_TIMEZONE({{ timezone }}, 'UTC', {{ local_time }})
    {%- endset -%}
    {%- if not_before_utc is none -%}
        {{ first_occurrence }}
    {%- else -%}
        DATEADD(
            'hour',
            IFF(
                {{ first_occurrence }} < {{ not_before_utc }}
                AND {{ is_ambiguous_local_time(local_time, timezone) }},
                1, 0
            ),
            {{ first_occurrence }}
        )
    {%- endif -%}
{%- endmacro %}
