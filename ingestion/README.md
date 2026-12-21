# Ingestion

Dépôt des fichiers simulés dans S3, puis chargement dans `TOP_RAW` (story 7, ADR 004). Le profilage (`profiling/`) et les référentiels (`referentials/`) ont leur propre documentation dans `docs/`.

| Élément | Rôle |
|---|---|
| `upload_landing.py` | Joue l'équipe d'ingestion : dépose les fichiers du générateur dans `s3://ostrea-terminals-data/landing/`, sans jamais réécrire un fichier |
| `load_raw.py` | Contrôle les dépôts et les charge dans `TOP_RAW`, un run simulé par journée |
| `verify_copy.py` | Vérifie sur Snowflake le comportement de `COPY INTO` dont dépend le chargeur |
| `loader/` | Contrat des fichiers, heure du run, manifestes, contrôles, requêtes, accès S3 et Snowflake |
| `sql/` | Stage, file formats et tables, créés par le chargeur avec `TOP_LOADER` (`CREATE ... IF NOT EXISTS`) |

## Schéma de `TOP_RAW`

![Schéma de TOP_RAW : intégration S3, stage, MANIFESTS, LOAD_LOG et les 18 tables brutes](../docs/diagrams/top_raw.png)

Généré depuis `ingestion/loader/contract.py` par `docs/diagrams/build_top_raw.py` (source Graphviz `top_raw.dot`). Après un changement de colonnes, relancer :

```powershell
python docs/diagrams/build_top_raw.py
```

Sans Graphviz sur le poste, le script réécrit seulement `top_raw.dot`.

## Commandes

Depuis la racine du repo, venv activé, `.env` du poste renseigné (voir `.env.example`).

```powershell
python -m ingestion.upload_landing --dry-run
```

```powershell
python -m ingestion.upload_landing
```

```powershell
python -m ingestion.load_raw --from 2026-10-01 --to 2026-10-30 --dry-run
```

```powershell
python -m ingestion.load_raw --run-date 2026-10-05
```

```powershell
python -m ingestion.verify_copy
```

`--run-date D` désigne la journée d'exploitation D. Son run simulé a lieu le lendemain à 4 h, heure de Paris (heure limite de l'accord d'interface) : il traite tous les manifestes déposés jusque-là et pas encore traités, y compris les dépôts tardifs et rectificatifs des journées précédentes. `run_day.py --date` aura le même sens.

## Identité et variables

Le chargeur se connecte avec l'utilisateur de service `TOP_SERVICE`, le rôle `TOP_LOADER`, le warehouse `TOP_WH` et la base `TOP_RAW`, en UTC. Il lit `SNOWFLAKE_ACCOUNT`, `TOP_SERVICE_USER`, `TOP_SERVICE_PRIVATE_KEY_PATH`, `AWS_PROFILE` et `AWS_REGION`, jamais `SNOWFLAKE_USER` (ton utilisateur pour dbt). Si une de ces variables existe dans l'environnement du poste avec une autre valeur que dans le `.env`, il refuse de démarrer et cite son nom.

## Déroulé d'un run

1. Lister les manifestes de `landing/` pas encore traités, d'une journée antérieure ou égale à celle du run, dans l'ordre journée, terminal, version.
2. Ignorer ceux dont `deposited_at_utc` est postérieur à l'heure du run : un run suivant les verra.
3. Refuser un manifeste incohérent, ou déposé après J+7 (heure de Paris).
4. Contrôler chaque fichier listé, lu dans S3 : taille, SHA-256 du contenu, BOM, fins de ligne, encodage, en-tête ou clés JSON, nombre de champs de chaque ligne, nombre de lignes. Un seul refus fait refuser tout le dépôt.
5. Charger le dépôt dans une transaction : un `COPY INTO` par fichier (colonnes par position, `FILES`, `ON_ERROR = ABORT_STATEMENT`), le manifeste dans `MANIFESTS`, le comptage des lignes de l'exécution (`LOAD_ID`) contre `row_count`, le journal, puis `COMMIT`. Au moindre écart, `ROLLBACK`.

## `TOP_RAW.INGESTION.LOAD_LOG`

Une ligne par fichier listé et par tentative.

| Statut | Sens | Suite |
|---|---|---|
| `LOADED` | Fichier chargé, lignes égales au manifeste. `ALERT` signale une colonne ou une clé ajoutée sans préavis | Définitif |
| `REFUSED` | Dépôt non conforme : le fichier en cause porte le motif, la valeur attendue et la valeur observée ; les autres renvoient à lui | Définitif : une nouvelle version doit être déposée |
| `FAILED` | Échec de la plateforme (écart de comptage, erreur Snowflake), dépôt annulé | Retenté au run suivant. Le run s'arrête aussitôt, pour ne pas charger une version suivante avant la précédente |

`MANIFESTS` ne contient que les dépôts chargés.

## Comportements vérifiés sur Snowflake (J6, 21 décembre 2026)

| Point | Constat |
|---|---|
| Champ vide non quoté | NULL |
| `""` quoté | Chaîne vide `''`, conservée telle quelle dans la couche brute (décision 15). Le staging décidera de son traitement. Aucun CSV des 61 journées simulées ne contient de guillemet |
| Texte `NULL`, texte `\N`, `a\b` | Conservés tels quels (`NULL_IF = ()`, pas d'échappement hors guillemets) |
| Position absente (`$14` sur une ligne de 13 champs) | NULL, sans erreur : `SEAL_NUMBER` vide avant l'ajout de la colonne |
| `METADATA$FILENAME` | Chemin depuis la racine du bucket, `landing/` compris. `LOAD_LOG.MANIFEST_FILE` est relatif à `landing/` |
| `METADATA$FILE_ROW_NUMBER` | 1 pour la première ligne de données : l'en-tête n'est pas compté |
| `COPY INTO` annulé par `ROLLBACK` | Ni lignes ni trace dans l'historique de chargement : le fichier se recharge sans `FORCE` |
| `COPY INTO` d'un fichier déjà chargé | `LOAD_SKIPPED`, 0 ligne : le comptage par `LOAD_ID` le détecte |
| Durée | Environ 15 s par dépôt sur `TOP_WH` (XS), soit environ 1 min par journée de 4 dépôts |
