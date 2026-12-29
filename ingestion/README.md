# Ingestion

Dépôt des fichiers simulés dans S3, puis chargement et rechargement dans `TOP_RAW` (stories 7 et 8, ADR 004). Le profilage (`profiling/`) et les référentiels (`referentials/`) ont leur propre documentation dans `docs/`.

| Élément | Rôle |
|---|---|
| `upload_landing.py` | Joue l'équipe d'ingestion : dépose les fichiers du générateur dans `s3://ostrea-terminals-data/landing/`, sans jamais réécrire un fichier |
| `load_raw.py` | Contrôle les dépôts et les charge dans `TOP_RAW`, un run simulé par journée |
| `verify_copy.py` | Vérifie sur Snowflake le comportement de `COPY INTO` dont dépend le chargeur |
| `verify_reload.py` | Provoque l'échec d'un rechargement sur un vrai dépôt et vérifie que les anciennes lignes sont toujours là |
| `check_completeness.py` | Signale les flux manquants par terminal et par journée close, à l'état d'un run donné |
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

```powershell
python -m ingestion.load_raw --reload tos=gamma/terminal=T4/date=2026-10-16/T4_manifest_20261016_v01.json --reason "motif" --dry-run
```

```powershell
python -m ingestion.verify_reload
```

```powershell
python -m ingestion.check_completeness --run-date 2026-10-14
```

`--run-date D` désigne la journée d'exploitation D. Son run simulé a lieu le lendemain à 4 h, heure de Paris (heure limite de l'accord d'interface) : il traite tous les manifestes déposés jusque-là et pas encore traités, y compris les dépôts tardifs et rectificatifs des journées précédentes. `run_day.py --date` aura le même sens.

### Codes de sortie

| Code | Sens |
|---|---|
| 0 | Terminé. Pour `check_completeness` : complet |
| 1 | Échec : chargement ou rechargement annulé, vérification non tenue, erreur Snowflake |
| 2 | Rien n'a été fait : arguments, configuration, rechargement refusé, ou run absent de `LOAD_LOG` |
| 3 | `check_completeness` seulement : au moins une journée incomplète |

## Identité et variables

Le chargeur se connecte avec l'utilisateur de service `TOP_SERVICE`, le rôle `TOP_LOADER`, le warehouse `TOP_WH` et la base `TOP_RAW`, en UTC. Il lit `SNOWFLAKE_ACCOUNT`, `TOP_SERVICE_USER`, `TOP_SERVICE_PRIVATE_KEY_PATH`, `AWS_PROFILE` et `AWS_REGION`, jamais `SNOWFLAKE_USER` (ton utilisateur pour dbt). Si une de ces variables existe dans l'environnement du poste avec une autre valeur que dans le `.env`, il refuse de démarrer et cite son nom.

## Déroulé d'un run

1. Lister les manifestes de `landing/` pas encore traités, d'une journée antérieure ou égale à celle du run, dans l'ordre journée, terminal, version.
2. Ignorer ceux dont `deposited_at_utc` est postérieur à l'heure du run : un run suivant les verra.
3. Refuser un manifeste incohérent, ou déposé après J+7 (heure de Paris).
4. Contrôler chaque fichier listé, lu dans S3 : taille, SHA-256 du contenu, BOM, fins de ligne, encodage, en-tête ou clés JSON, nombre de champs de chaque ligne, nombre de lignes. Un seul refus fait refuser tout le dépôt.
5. Charger le dépôt dans une transaction : un `COPY INTO` par fichier (colonnes par position, `FILES`, `ON_ERROR = ABORT_STATEMENT`), le manifeste dans `MANIFESTS`, le comptage des lignes de l'exécution (`LOAD_ID`) contre `row_count`, le journal, puis `COMMIT`. Au moindre écart, `ROLLBACK`.

Chaque `COPY INTO` ordinaire porte `LOAD_UNCERTAIN_FILES = TRUE` : passé 64 jours, Snowflake ne connaît plus le statut d'un fichier et le sauterait, même s'il n'a jamais été chargé (les journées de novembre, chargées au shadow run). Un fichier connu comme chargé reste sauté, et un manifeste déjà traité n'est pas repris (`LOAD_LOG`). Le cas au-delà de 64 jours n'a pas pu être essayé sur Snowflake.

## `TOP_RAW.INGESTION.LOAD_LOG`

Une ligne par fichier listé et par tentative.

| Statut | Sens | Suite |
|---|---|---|
| `LOADED` | Fichier chargé, lignes égales au manifeste. `ALERT` signale une colonne ou une clé ajoutée sans préavis | Définitif |
| `REFUSED` | Dépôt non conforme : le fichier en cause porte le motif, la valeur attendue et la valeur observée ; les autres renvoient à lui | Définitif : une nouvelle version doit être déposée |
| `RELOADED` | Rechargement explicite réussi : les lignes du dépôt ont été remplacées. `REASON` porte le motif et le nombre de lignes remplacées | Définitif |
| `RELOAD_FAILED` | Rechargement annulé, écrit après le `ROLLBACK` : l'état d'avant est intact | Aucune : ne dit rien de la présence des données |
| `FAILED` | Échec de la plateforme (écart de comptage, erreur Snowflake), dépôt annulé : tous ses fichiers portent ce statut | Retenté au run suivant. Le run s'arrête aussitôt, pour ne pas charger une version suivante avant la précédente |

`MANIFESTS` ne contient que les dépôts chargés.

Un dépôt est en place dès qu'il a une ligne `LOADED` ou `RELOADED`, quel que soit son statut le plus récent.

## Rechargement explicite

Un run ordinaire ne recharge jamais un dépôt déjà traité. `--reload` remplace un seul dépôt, désigné par son manifeste, avec un motif obligatoire (`--reason`). Il s'applique à un dépôt chargé ou en échec technique (`FAILED`) ; un dépôt refusé demande une nouvelle version.

1. Relire le manifeste et recontrôler tous les fichiers dans S3. Au moindre écart, arrêt : rien n'est supprimé.
2. Dans une seule transaction : un `DELETE` par fichier, sur son chemin exact, les `COPY INTO` avec `FORCE = TRUE`, le comptage, le journal, puis `COMMIT`.
3. En cas d'échec : `ROLLBACK`, puis la trace `RELOAD_FAILED`, hors de la transaction annulée.
4. Comparer l'état du dépôt avant et après : nombre de lignes et empreinte des données (`HASH_AGG`).

`FORCE = TRUE` est toujours nécessaire : un `DELETE` n'efface pas l'historique de chargement, et `COPY INTO` sauterait sinon le fichier dont les lignes viennent d'être supprimées.

`RUN_BUSINESS_DATE` reste celle du run d'origine : un rechargement ne se fait pas passer pour une livraison tardive.

## Complétude

`check_completeness --run-date D` lit `LOAD_LOG`, n'écrit rien, et donne l'état tel qu'il était après le run de la journée D.

- **Attendu** : pour chaque terminal, les cinq flux de chaque journée close, et le stock initial le 1er octobre (`loader/contract.py`). Une journée est close quand son run a eu lieu, à J+1, 4 h, heure de Paris.
- **Présent** : au moins un fichier du flux `LOADED` ou `RELOADED`, quelle que soit la version. `REFUSED` et `FAILED` ne comptent pas, `RELOAD_FAILED` ne retire rien.

| Palier (accord, section 7) | Quand |
|---|---|
| `ALERTE` | La journée vient de se clore sans tous ses flux |
| `ESCALADE` | Elle manque encore aux runs suivants |
| `HORS DÉLAI` | J+7 est passé : accord des deux équipes et retraitement manuel |

Si `LOAD_LOG` ne va pas jusqu'au run demandé, le contrôle sort en code 2 sans rien déclarer incomplet : le run n'a pas eu lieu, ou aucun terminal n'a rien déposé.

Le contrôle alerte, il ne bloque rien. Ce que la plateforme publie quand un terminal manque appartient à l'ADR 009.

## Comportements vérifiés sur Snowflake (21 et 24 décembre 2026)

| Point | Constat |
|---|---|
| Champ vide non quoté | NULL |
| `""` quoté | Chaîne vide `''`, conservée telle quelle dans la couche brute (décision 15). Le staging la transforme en `NULL`, comme une valeur faite d'espaces (macro `blank_to_null`). Aucun CSV des 61 journées simulées ne contient de guillemet |
| Texte `NULL`, texte `\N`, `a\b` | Conservés tels quels (`NULL_IF = ()`, pas d'échappement hors guillemets) |
| Position absente (`$14` sur une ligne de 13 champs) | NULL, sans erreur : `SEAL_NUMBER` vide avant l'ajout de la colonne |
| `METADATA$FILENAME` | Chemin depuis la racine du bucket, `landing/` compris. `LOAD_LOG.MANIFEST_FILE` est relatif à `landing/` |
| `METADATA$FILE_ROW_NUMBER` | 1 pour la première ligne de données : l'en-tête n'est pas compté |
| `COPY INTO` annulé par `ROLLBACK` | Ni lignes ni trace dans l'historique de chargement : le fichier se recharge sans `FORCE` |
| `COPY INTO` d'un fichier déjà chargé | `LOAD_SKIPPED`, 0 ligne : le comptage par `LOAD_ID` le détecte |
| `DELETE` puis `COPY INTO ... FORCE = TRUE`, échec du comptage, `ROLLBACK` | Anciennes lignes intactes, avec leurs `LOADED_AT` et `LOAD_ID` d'origine (`verify_reload`, dépôt T4 du 16 octobre) |
| `DELETE` puis `COPY INTO ... FORCE = TRUE`, `COMMIT` | Mêmes compteurs et même contenu (`HASH_AGG`), aucun doublon |
| Durée | Environ 15 s par dépôt sur `TOP_WH` (XS), soit environ 1 min par journée de 4 dépôts |
