# Accord d'interface - dépôts des TOS

Version 1, 17 décembre 2026

Cet accord fixe ce que chaque terminal dépose chaque jour, où, quand et sous quelle forme. Il lie l'équipe d'ingestion, qui extrait les données des TOS, et l'équipe plateforme, qui les charge dans Snowflake. Les deux équipes sont fictives ; les dépôts sont produits par le générateur du projet.

Le contenu attendu de chaque fichier est décrit dans `docs/kpi_data_needs.md`. Les noms de colonnes propres à chaque TOS seront dans `generator/SPEC.md`.

## 1. Fichiers attendus

Chaque terminal dépose cinq fichiers par jour, plus un manifeste. Le stock initial est déposé une seule fois, avec la journée du 1er octobre 2026.

| Flux | Nom dans le fichier | Fréquence |
|------|---------------------|-----------|
| Mouvements | `moves` | Chaque jour |
| Escales | `vessel_calls` | Chaque jour |
| Engins | `equipment` | Chaque jour, liste complète |
| Arrêts | `downtimes` | Chaque jour |
| Contrôle du parc | `yard_check` | Chaque jour, une ligne |
| Stock initial | `initial_stock` | Une fois, état au 1er octobre 2026 à 0 h |
| Manifeste | `manifest` | À chaque dépôt, en dernier |

Les cinq fichiers sont toujours présents. Un flux sans donnée donne un fichier sans ligne de données : l'en-tête seul en CSV, un fichier vide en JSON lines. Un fichier absent est une erreur.

## 2. Journée couverte

Un dépôt couvre une journée d'exploitation au sens de l'ADR 002 : de minuit inclus à minuit exclu, heure de Paris, pour les quatre terminaux. Beta et Gamma, qui n'envoient pas d'heure locale, découpent quand même leurs fichiers à minuit heure de Paris.

La plupart des journées durent 24 heures. Celle du 25 octobre 2026 en dure 25.

## 3. Emplacement et nom

```text
landing/tos=<tos>/terminal=<terminal>/date=<AAAA-MM-JJ>/<terminal>_<flux>_<AAAAMMJJ>_v<NN>.<extension>
```

| Élément | Valeurs |
|---------|---------|
| `tos` | `alpha`, `beta`, `gamma` |
| `terminal` | `T1`, `T2` (Alpha), `T3` (Beta), `T4` (Gamma) |
| `date` | Journée couverte, jamais le jour du dépôt |
| `v<NN>` | Version du dépôt pour cette journée, à partir de `v01` |

Exemple pour la journée du 5 octobre à Montoir, avec un rectificatif des mouvements :

```text
landing/tos=gamma/terminal=T4/date=2026-10-05/T4_moves_20261005_v01.csv
landing/tos=gamma/terminal=T4/date=2026-10-05/T4_vessel_calls_20261005_v01.csv
landing/tos=gamma/terminal=T4/date=2026-10-05/T4_equipment_20261005_v01.csv
landing/tos=gamma/terminal=T4/date=2026-10-05/T4_downtimes_20261005_v01.csv
landing/tos=gamma/terminal=T4/date=2026-10-05/T4_yard_check_20261005_v01.csv
landing/tos=gamma/terminal=T4/date=2026-10-05/T4_manifest_20261005_v01.json
landing/tos=gamma/terminal=T4/date=2026-10-05/T4_moves_20261005_v02.csv
landing/tos=gamma/terminal=T4/date=2026-10-05/T4_manifest_20261005_v02.json
```

Un fichier déposé n'est jamais modifié, écrasé ni supprimé. Toute correction passe par une nouvelle version.

## 4. Format

| | Alpha (T1, T2) | Beta (T3) | Gamma (T4) |
|---|----------------|-----------|------------|
| Extension | `.csv` | `.jsonl` | `.csv` |
| Structure | CSV, séparateur `,` | JSON lines, un objet par ligne | CSV, séparateur `;` |
| Encodage | UTF-8 sans BOM | UTF-8 sans BOM | Windows-1252 |
| En-tête | Oui | Sans objet | Oui |
| Horodatage | Heure locale sans offset | UTC, ISO 8601 | Epoch en millisecondes |
| Valeur absente | Champ vide | `null` | Champ vide |

Communs aux trois TOS : fins de ligne LF, point comme séparateur décimal, pas de compression. En CSV, un champ qui contient le séparateur, un guillemet ou un saut de ligne est placé entre guillemets doubles.

## 5. Manifeste

Le manifeste est un fichier JSON en UTF-8, déposé après tous les autres. Sa présence signale que le dépôt est complet : la plateforme ne lit aucun fichier avant lui.

```json
{
  "tos": "gamma",
  "terminal": "T4",
  "business_date": "2026-10-05",
  "version": 1,
  "period_start_utc": "2026-10-04T22:00:00Z",
  "period_end_utc": "2026-10-05T22:00:00Z",
  "deposited_at_utc": "2026-10-06T00:42:10Z",
  "files": [
    {
      "name": "T4_moves_20261005_v01.csv",
      "feed": "moves",
      "row_count": 4128,
      "size_bytes": 701760,
      "sha256": "<64 caractères hexadécimaux>"
    }
  ]
}
```

L'exemple ne montre qu'un fichier ; le manifeste `v01` en liste cinq, et six le 1er octobre. `row_count` compte les lignes de données, sans l'en-tête.

Avant tout chargement, la plateforme contrôle que chaque fichier listé existe, et que sa taille, son nombre de lignes et sa somme SHA-256 correspondent. Si un seul contrôle échoue, tout le dépôt est refusé.

## 6. Corrections et versions

Un fichier rectificatif est complet : il remplace entièrement la version précédente du même fichier. Une ligne présente en `v01` et absente de `v02` est donc retirée.

| Cas | Dépôt attendu |
|-----|---------------|
| Dépôt normal, à l'heure ou en retard | `v01`, cinq fichiers et le manifeste |
| Rectificatif d'un ou plusieurs fichiers | Version suivante, avec seulement les fichiers corrigés et leur manifeste |
| Dépôt refusé | Version suivante, avec les cinq fichiers et leur manifeste |

Un fichier porte toujours la version de son manifeste. Un flux peut donc passer de `v01` à `v03` si `v02` corrigeait un autre flux.

Quand un même enregistrement figure dans plusieurs fichiers, le plus récent est celui de la journée couverte la plus récente, puis de la version la plus haute. L'heure de chargement ne compte pas. Exemple : un mouvement est en cours le soir du 5 octobre et terminé dans le fichier du 6. Le rectificatif du 5, reçu le 6, le montre encore en cours. Il reste terminé.

Les corrections envoyées dans un fichier normal (ligne annulée puis nouvelle ligne dans Alpha, numéro de version dans Beta) ne créent pas de nouvelle version du fichier. Elles seront décrites dans `generator/SPEC.md`.

## 7. Délais et retards

| Moment | Heure de Paris | Action |
|--------|----------------|--------|
| Heure limite | J+1 à 4 h | Le manifeste de la journée J doit être présent |
| Alerte | J+1 à 4 h | La plateforme prévient l'équipe d'ingestion |
| Escalade | J+1 à 8 h | La plateforme prévient le responsable de l'ingestion |
| Fin du délai | J+7 inclus, jours calendaires | Dernier jour pour un dépôt tardif ou un rectificatif |

Une journée en retard reste due : elle est livrée dans son dossier normal, en `v01`. Après J+7, un dépôt demande l'accord des deux équipes et un retraitement manuel.

L'heure limite de 4 h évite la tranche de 2 h à 3 h, qui existe deux fois le 25 octobre 2026.

Cet accord ne dit pas ce que la plateforme publie quand un terminal manque. Ce choix appartient à l'ADR 009.

## 8. Changements de format

Tout changement est annoncé au moins 10 jours ouvrés à l'avance, avec un fichier d'exemple. Cet accord est alors mis à jour par pull request.

| Changement non annoncé | Réaction de la plateforme |
|------------------------|---------------------------|
| Colonne ajoutée en fin de ligne, ou clé JSON ajoutée | Dépôt chargé, alerte |
| Colonne supprimée, renommée, déplacée ou d'un autre type | Dépôt refusé, alerte |
| Séparateur, encodage ou format d'horodatage modifié | Dépôt refusé, alerte |

Un nouveau code (mouvement, type d'engin, motif d'arrêt) n'est pas un changement de format. Le dépôt est chargé et les lignes concernées sont traitées par la quarantaine de la Silver.

## 9. Responsabilités et contacts

| Rôle | Responsabilité | Contact (fictif) |
|------|----------------|------------------|
| Équipe d'ingestion | Extraire, déposer, corriger ; seule à écrire dans `landing/` | `ingestion@ostrea-terminals.example` |
| Responsable de l'ingestion | Recevoir les escalades, valider les changements | `ingestion-lead@ostrea-terminals.example` |
| Équipe plateforme | Contrôler, charger, alerter ; lecture seule sur `landing/` | `data-platform@ostrea-terminals.example` |

Les fichiers restent dans `landing/` pendant toute la durée du projet, pour pouvoir rejouer n'importe quelle journée.

## 10. Particularités de la simulation

- Le générateur peut écrire deux mois de dépôts en une seule fois. `deposited_at_utc` porte alors l'heure simulée du dépôt, pas l'heure réelle d'écriture dans S3.
- Quand `run_day.py` rejoue une journée, il ignore les manifestes dont `deposited_at_utc` est postérieur à l'heure simulée du run. Sans cette règle, le rectificatif du lendemain serait déjà visible.
- Les retards se mesurent donc sur `deposited_at_utc`. Le contrôle en temps réel arrive avec Airflow, au Sprint 5.
