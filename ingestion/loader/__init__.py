"""Chargement des dépôts de `landing/` dans `TOP_RAW` (story 7, ADR 004).

Modules sans accès réseau, testés par `pytest` : `contract`, `schedule`, `deposit`, `checks`, `sql`.
Modules qui parlent à S3 ou à Snowflake : `landing`, `warehouse`, `settings`.
Commandes : `python -m ingestion.upload_landing` et `python -m ingestion.load_raw`.
"""
