# Mapping des sources vers la Silver

Deux niveaux de correspondance entre les TOS et le modèle canonique de [semantic_dictionary.md](../semantic_dictionary.md) :

| Niveau | Fichier | Usage |
|--------|---------|-------|
| Champs | `docs/mapping/field_mapping.csv` | Documentation et référence des revues. Aucun modèle ne le lit |
| Codes | `dbt/seeds/mapping_*.csv` | Tables jointes par les modèles |

Périmètre : mouvements, escales et stock initial d'Alpha et de Beta. Gamma s'ajoutera au Sprint 4.

## 1. `field_mapping.csv`

Une ligne par couple colonne source et champ canonique. Une colonne source peut donc occuper plusieurs lignes.

| Colonne | Contenu |
|---------|---------|
| `source_system`, `source_feed`, `source_field` | Colonne reçue. Pour Beta, chemin dans l'objet JSON (`container.number`) |
| `status` | `mapped`, `technical` ou `discarded` |
| `entity`, `canonical_field` | Champ du dictionnaire |
| `rule` | Transformation, sens d'une valeur vide, ou motif si la colonne n'est pas publiée |
| `unit` | Unité du champ canonique, ou de la colonne source si elle est écartée |
| `source_example`, `canonical_example` | Valeurs simulées. Les exemples d'un même flux viennent du même enregistrement |

| `status` | Sens |
|----------|------|
| `mapped` | Alimente un champ de la Silver. Sans `source_field`, le TOS ne fournit pas le champ et la règle donne sa valeur |
| `technical` | Utilisée par le pipeline, non publiée |
| `discarded` | Non utilisée. Reste disponible dans `TOP_RAW` |

`source_system`, `terminal_id`, `source_file`, `loaded_at` et `mapping_version` n'y figurent pas : ces colonnes de traçabilité ne viennent d'aucune colonne des TOS.

## 2. Seeds `mapping_*`

| Seed | Clé | Colonne cible |
|------|-----|---------------|
| `mapping_move_categories` | `source_system`, `source_code`, `restow_flag` | `move_category` |
| `mapping_move_statuses` | `source_system`, `source_code` | `move_status` |
| `mapping_locations` | `source_system`, `source_code` | `location`, pour l'origine et pour la destination |

- **Restow.** Beta envoie `DS` ou `LD` avec `restow` à `true`. L'indicateur fait donc partie de la clé. Il est vide pour Alpha, qui a son propre code : la jointure s'écrit avec `IS NOT DISTINCT FROM`, car `NULL = NULL` n'est jamais vrai.
- **Comparaison exacte.** Ni `UPPER` ni `TRIM` : un code écrit autrement n'a pas de correspondance et part en quarantaine. Un changement de format à la source se voit.
- **Combinaisons absentes.** `SH`, `GI` et `GO` avec `restow` à `true` n'ont jamais été reçus et ne sont pas dans le seed.

## 3. Changer un code

1. Modifier la ligne, ou en ajouter une.
2. Passer `mapping_version` à la valeur suivante (`v2`) sur **toutes** les lignes des **trois** seeds. La Silver n'a qu'une colonne `mapping_version` ; le test `assert_mapping_version_is_shared` échoue si les versions diffèrent.
3. Ouvrir une pull request. Les seeds ne gardent que la version en cours ; git garde les précédentes.
