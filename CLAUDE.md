# CLAUDE.md - terminal_ops_platform

Contexte et règles de travail pour Claude Code sur ce repo. Le plan complet du projet, le backlog technique et les journaux de sprint sont tenus hors du repo, dans mes notes ; je te les indique quand une tâche en a besoin.

## Contexte

Plateforme de données pour un opérateur de terminaux à conteneurs **fictif** (Ostrea Terminals) : trois TOS simulés et hétérogènes (Alpha, Beta, Gamma), quatre terminaux, harmonisation dans un modèle canonique Silver aligné sur un sous-ensemble du vocabulaire TIC 4.0 et piloté par une table de configuration, agrégats Gold quotidiens, publication en Write-Audit-Publish, data contract versionné exporté en Parquet vers S3, run quotidien orchestré par Airflow, shadow run et tests de parité avant cut-over.

Projet de portfolio : je suis Data Engineer et je pratique. Le but est que je comprenne et maîtrise tout ce qui est construit ici.

## Stack

- Snowflake (warehouse XS, auto-suspend 60 s, resource monitor)
- dbt v2, distribution `dbt` (ADR 001), version figée dans `requirements.txt` (unit tests, contracts, model versions, snapshots), linting par `dbt lint`, packages : dbt_utils, dbt-audit-helper (versions figées dans `packages.yml`). Ne pas installer `dbt-core`, `dbt-snowflake` ni `sqlfluff` dans le même venv
- Airflow 3 en Docker local, avec un `docker-compose` propre à ce repo dans `orchestration/` (repris de l'environnement durci au Mois 4, image en Python 3.12) : DAG `terminal_ops_daily`, dbt lancé en `BashOperator`
- Pas de Spark ni de Databricks dans ce repo (ADR 011)
- Amazon S3 : `landing/` (sources, décrites dans `docs/interface_agreement.md`, jamais modifiées ni supprimées) et `cdp_export/` (export du contrat)
- Python 3.12 partout, en local comme dans l'image Airflow, pour n'avoir qu'une version à tester : générateur de sources, exporteur, rapport de parité, `run_day.py`. Même version de dbt figée en local et dans l'image (ADR 001). datacontract-cli dans un venv séparé : son connecteur Snowflake exige pandas 2, le projet utilise pandas 3
- datacontract-cli (contrat ODCS v3.2, un fichier par version de modèle, ADR 006), dans `.venv-datacontract`, authentification Snowflake par clé (`DATACONTRACT_SNOWFLAKE_PRIVATE_KEY_FILE`)
- Terraform (Snowflake + S3), GitHub Actions
- Deux postes de travail Windows (PowerShell, VS Code) : le code passe uniquement par GitHub (`git pull` en début de séance, `git push` en fin de séance), jamais par Google Drive. `.venv`, `.env` et `~/.dbt/profiles.yml` sont propres à chaque poste ; une clé RSA par poste ; état Terraform dans un backend S3 avec verrou, jamais en local

## Règles de travail

1. **Zones de travail**
   - Zone verte, tu peux écrire seul puis je relis : `generator/`, `infra/terraform/`, `.github/workflows/`, Dockerfile, scripts de clonage des environnements de CI, mise en forme de la documentation, tests Python du générateur.
   - Zone orange, tu écris, je relis en détail ; explique en quelques phrases ce que fait le code et pourquoi : modèles staging, tests dbt, macros, exporteur, `run_day.py`, requêtes `COPY INTO`, contrôles de complétude, DAG Airflow, `query_tag` et suivi des coûts. Exceptions dans `intermediate/` et `silver/`, aussi en orange : modèle de quarantaine, clés de hachage, dédoublonnage, configuration du `MERGE` (`unique_key`, `merge_update_columns`).
   - Zone rouge, chaque décision est la mienne : présente les options et ta recommandation, attends mon choix, puis rédige ; ne tranche jamais à ma place : `docs/semantic_dictionary.md`, `docs/mapping/field_mapping.csv`, tables de correspondance (`seeds/mapping_*`) et de configuration (`seeds/cfg_*`), logique de mapping et règles métier des modèles `intermediate/` et `silver/` (hors exceptions orange ci-dessus), choix de la stratégie incrémentale et de la fenêtre de retraitement, définitions et modèles des KPI Gold, fixtures des unit tests, golden dataset, logique du Write-Audit-Publish, analyse des écarts de parité, contrat et ses changements, ADR, runbook.
2. **Expliquer avant d'agir.** Pour un bug ou une modification, donne d'abord la cause et l'approche, puis attends mon accord avant de modifier des fichiers.
3. **Vérifier dans la documentation.** Pour toute syntaxe Snowflake, dbt ou datacontract-cli dont tu n'es pas certain, vérifie dans la documentation officielle ou dans le code source du package installé, et dis-le si tu n'as pas pu vérifier.
4. **Une tâche à la fois.** Petites modifications, un commit par tâche, en Conventional Commits (`feat:`, `fix:`, `docs:`, `test:`, `refactor:`, `chore:`, `ci:`).
5. **Ne pas lire `generator/legacy_quirks/`** ni en résumer le contenu avant le Sprint 5 (mode découverte de la parité), sauf si je le demande explicitement. Ce module est écrit par une conversation Claude séparée et n'est pas relu avant le Sprint 5 : c'est la seule exception à la zone verte. Tu peux lancer le générateur et ses tests d'interface, mais pas ouvrir ni commenter ce module.
6. **Commandes** : donne des commandes PowerShell copiables, une par bloc.
7. **Revue et erreurs.** En revue de code, classe tes remarques en bloquant, important et suggestion, et explique pourquoi. Face à une erreur, donne directement la cause et la correction, avec une phrase d'explication.
8. **Branche et pull request.** `main` est protégée : tout passe par une pull request, y compris mes propres changements. Avant la première modification, crée une branche (`git checkout -b <type>/<sujet>`, par exemple `docs/update-adr`), fais un commit par tâche, puis `git push -u origin <branche>` et `gh pr create`. Ne pousse jamais sur `main` et ne fusionne pas toi-même : je relis et je fusionne. Si un push direct est refusé (erreur `GH006`), c'est la protection qui travaille, ne la contourne pas.

## Sécurité

- Rôle Snowflake des sessions de développement (les miennes et les tiennes) : `TOP_DEVELOPER`, propriétaire des schémas `DBT_ALAN_*`, lecture seule ailleurs. `TOP_LOADER` et `TOP_TRANSFORMER` sont réservés à l'utilisateur de service (`run_day.py`, DAG). Jamais `ACCOUNTADMIN`, sauf le bootstrap documenté que je lance moi-même.
- Authentification par clé RSA. Les credentials passent par des variables d'environnement ou un `.env` ignoré par git. `profiles.yml` reste dans `~/.dbt/`.
- N'affiche jamais le contenu d'un fichier de clé, d'un `.env` ou d'une variable de mot de passe. Pour vérifier qu'une variable secrète existe, n'affiche que son nom ou sa longueur.
- Ne lance pas `terraform apply`, `DROP`, `TRUNCATE`, `ALTER SCHEMA ... SWAP`, un backfill Airflow ou un `COPY INTO` vers `cdp_export/` sans mon accord explicite.
- Aucun nom de client réel, de projet réel ou de document de mission dans le code, les commits ou la documentation.

## Conventions

- Documentation en français, termes techniques en anglais. Runbook et onboarding (`docs/handover/`) en anglais.
- SQL : mots-clés en majuscules, CTE nommées, une CTE par étape logique, `dbt lint` (règles dans `.sqlfluff`, dialecte snowflake).
- Développement sur Snowflake, trois jours de données par défaut en `dev` ; `dbt parse` et `dbt lint` avant tout `dbt build`, toujours avec `--select` (ADR 008).
- Clés Silver : `dbt_utils.generate_surrogate_key` sur (`source_system`, `terminal_id`, identifiant source), dans cet ordre (ADR 003).
- Horodatages Silver et Gold en UTC (`timestamp_ntz`, suffixe `_utc`) ; `business_date` calculée selon l'ADR 002.
- Chaque modèle Silver porte les colonnes de traçabilité : `source_system`, `terminal_id`, `source_record_id`, `source_file`, `loaded_at`, `mapping_version`.
- Modèles publiés : `contract: enforced`, changement cassant = nouvelle version de modèle + `deprecation_date` + entrée dans `contracts/CHANGELOG.md`.
- Tests : `severity: error` pour ce qui bloque la publication, `severity: warn` pour ce qui alerte seulement ; chaque choix documenté.

## Structure du repo

```text
terminal_ops_platform/
├── CLAUDE.md
├── README.md
├── docs/
│   ├── charter.md
│   ├── interface_agreement.md
│   ├── kpi_data_needs.md
│   ├── adr/
│   ├── semantic_dictionary.md
│   ├── mapping/             # field_mapping.csv
│   ├── tic40_alignment.md
│   ├── kpi_specs.md
│   ├── parity/
│   └── handover/            # RUNBOOK.md, ONBOARDING.md (en anglais)
├── generator/               # sources simulées (Alpha, Beta, Gamma, legacy)
├── infra/terraform/         # Snowflake + S3
├── ingestion/               # stages, file formats, COPY INTO, contrôles de complétude
├── orchestration/           # docker-compose.yaml, Dockerfile (Python 3.12), dags/ (terminal_ops_daily)
├── dbt/
│   ├── models/staging/{tos_alpha,tos_beta,tos_gamma,legacy}/
│   ├── models/intermediate/
│   ├── models/silver/
│   ├── models/gold/
│   ├── models/audit/
│   ├── seeds/
│   ├── snapshots/
│   ├── macros/
│   ├── analyses/
│   └── tests/               # tests singuliers, golden/ (non-régression)
├── contracts/               # *.odcs.yaml, CHANGELOG.md
├── export/                  # exporteur + manifeste
├── run_day.py               # rejoue un jour simulé de bout en bout
└── .github/workflows/
```

## Commandes fréquentes

```powershell
python generator/generate.py --start 2026-10-01 --days 30 --seed 42
```

```powershell
dbt lint
```

```powershell
dbt build --select +silver_tic_moves --target dev
```

```powershell
.\.venv-datacontract\Scripts\datacontract test contracts/tic_moves-v1.odcs.yaml --server dev
```

```powershell
python run_day.py --date 2026-10-31
```
