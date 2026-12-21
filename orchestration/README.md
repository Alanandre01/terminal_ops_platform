# Orchestration

DAG `terminal_ops_daily` et `docker-compose` d'Airflow : à venir au Sprint 5.

## Variables à fournir au conteneur

Le chargement (`python -m ingestion.load_raw`, puis `run_day.py` et le DAG) se connecte avec l'utilisateur de service, sous des noms qui lui sont propres (décision 13 du J6) :

| Variable | Contenu |
|---|---|
| `SNOWFLAKE_ACCOUNT` | Identifiant du compte, `<organisation>-<compte>` |
| `TOP_SERVICE_USER` | `TOP_SERVICE` |
| `TOP_SERVICE_PRIVATE_KEY_PATH` | Chemin de la clé privée de `TOP_SERVICE` dans le conteneur, monté en lecture seule, jamais copié dans l'image |
| `AWS_PROFILE`, `AWS_REGION` | Profil AWS qui lit `landing/`, et `eu-west-1` |

Il n'y a pas de `.env` dans le conteneur : ces variables viennent de l'environnement d'Airflow. Le rôle (`TOP_LOADER`), le warehouse (`TOP_WH`) et la base (`TOP_RAW`) sont fixés dans le code. `SNOWFLAKE_USER` n'est jamais lu par le chargeur : sur un poste, il désigne l'utilisateur personnel de dbt.
