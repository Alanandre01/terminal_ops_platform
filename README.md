# terminal_ops_platform

Plateforme de données pour un opérateur de terminaux à conteneurs fictif (Ostrea Terminals). Projet de portfolio Data Engineering : ingestion de sources hétérogènes, modélisation dbt (Silver TIC 4.0, Gold KPI), data contract ODCS, export S3 et orchestration Airflow.

Sprint 1 en cours : sources simulées et ingestion. Les décisions sont dans [docs/adr](docs/adr), l'infrastructure dans [infra/terraform](infra/terraform/README.md).

## Générateur de sources

Le générateur produit les dépôts simulés des trois TOS (`generator/output/landing/`), les extraits de l'ancien reporting (`generator/output/legacy/`) et la vérité terrain (`generator/output/_truth/`). Sa spécification est dans [generator/SPEC.md](generator/SPEC.md).

```powershell
python generator/generate.py --start 2026-10-01 --days 61 --seed 42
```

```powershell
python -m pytest
```

Pour les conventions de travail, les zones IA et la description de la stack, voir [CLAUDE.md](CLAUDE.md).
