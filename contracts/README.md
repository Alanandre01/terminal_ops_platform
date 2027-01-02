# Contrats de données

| Fichier | Rôle |
|---------|------|
| `tic_moves-v1.odcs.yaml` | Contrat v1 des mouvements, au format ODCS v3.2.0 |
| `CHANGELOG.md` | Règles de version et changements |
| `requirements.txt` | `datacontract-cli`, version figée |
| `tests/` | Comparaison du contrat et du modèle dbt, lancée par la CI sans connexion |

Les choix sont expliqués dans l'[ADR 006](../docs/adr/006-contrat.md).

## Installer l'outil

L'outil a son propre environnement Python, à la racine du repo :

```powershell
py -3.12 -m venv .venv-datacontract
```

```powershell
.\.venv-datacontract\Scripts\python -m pip install -r contracts\requirements.txt
```

La connexion se lit dans le `.env` du poste : variables `DATACONTRACT_SNOWFLAKE_*` et `SNOWFLAKE_ACCOUNT` de `.env.example`.

## Contrôler

Le fichier respecte le standard, sans connexion :

```powershell
.\.venv-datacontract\Scripts\datacontract lint contracts\tic_moves-v1.odcs.yaml
```

La table de développement respecte le contrat. Nommer le serveur : sans `--server`, l'outil teste `production`.

```powershell
.\.venv-datacontract\Scripts\datacontract test contracts\tic_moves-v1.odcs.yaml --server dev
```

Le contrat et le modèle dbt disent la même chose :

```powershell
python -m pytest contracts
```

`datacontract lint` ne refuse pas un champ inconnu de la version déclarée : vérifier un nouveau champ dans la documentation d'ODCS.
