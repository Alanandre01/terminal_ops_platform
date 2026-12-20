# Référentiels (seeds)

Deux référentiels externes sont versionnés comme seeds dbt, avec le préfixe `ref_` (décision du 20 décembre 2026). Ils servent à valider les codes reçus des sources. Les descriptions et les tests sont dans `dbt/seeds/schema.yml`.

| Seed | Lignes | Clé | Source | Récupéré le |
|---|---|---|---|---|
| `ref_unlocode` | 4 | `locode` | UN/LOCODE (UNECE), via le miroir `datasets/un-locode` | 20 décembre 2026 |
| `ref_iso_size_type` | 6 | `iso_type_code` | ISO 6346, tableaux de codes du BIC et de Hapag-Lloyd | 20 décembre 2026 |

## 1. `ref_unlocode`

**Source.** Le fichier `data/code-list.csv` du dépôt GitHub `datasets/un-locode`, qui republie la liste de l'UNECE (`https://unlocode.unece.org/downloads/unlocode-latest.zip`). Dernière modification du fichier dans le miroir : commit `80ec01709bdd021998e3e5e72ef948e3b79e1f7e` du 1er décembre 2026 ("Update data from the UNECE release"). Somme SHA-256 du fichier téléchargé : `1dc3bf5baf762ae644ec4247fefcb58f92cb1720fa84170417d71598b77843f0` (116 476 lignes, dont 14 417 pour la France).

**Périmètre.** Les quatre ports du projet, `FRLEH`, `FRFOS`, `FRDKK` et `FRMTX` : 4 lignes. Un premier choix, les 815 ports maritimes français, a été réduit le 20 décembre 2026 à cause de la licence des données (voir plus bas). Le script échoue si l'un des quatre ports manque dans le fichier source ou n'a pas la fonction de port maritime (premier caractère `1`). Le fichier source n'est pas dans le repo (7 Mo). Le seed se reconstruit avec :

```powershell
python ingestion/referentials/build_ref_unlocode.py <chemin>\code-list.csv
```

Le script est déterministe : le même fichier source donne le même seed, à l'octet près.

**Colonnes.** `locode` (pays + lieu, clé), `country_code`, `location_code`, `name`, `name_without_diacritics`, `subdivision`, `status`, `function`, `coordinates`, `last_update_yymm`. Les colonnes `Change`, `IATA` et `Remarks` du fichier source ne sont pas gardées. Toutes les colonnes sont typées `varchar` dans `schema.yml` : `subdivision` (`04`) et `last_update_yymm` (`0212`) perdraient leur zéro de tête avec un typage automatique.

**Les quatre ports vérifiés dans le fichier source :**

| Terminal | Locode | Nom | Subdivision | Statut | Fonction | Mise à jour |
|---|---|---|---|---|---|---|
| T1 | `FRLEH` | Le Havre | 76 | AF | `12345---` | 1901 |
| T2 | `FRFOS` | Fos-sur-Mer | 13 | AF | `123---7-` | 2101 |
| T3 | `FRDKK` | Dunkerque | 59 | AF | `12--5---` | 1901 |
| T4 | `FRMTX` | Montoir-de-Bretagne | 44 | AF | `123-----` | 0212 |

**Licence.** Pas de réponse claire. Les conditions d'utilisation de l'ONU limitent le téléchargement à un usage personnel et non commercial, sans redistribution. Le pied de page du site UN/LOCODE annonce que les standards UN/CEFACT sont libres sous CC BY 4.0, sans dire si la liste des codes en fait partie. Le miroir place ses propres scripts et sa structure sous ODC-PDDL 1.0, juge la licence des données floue et conseille de demander un accord écrit à l'UNECE. Décision du 20 décembre 2026 : seed réduit aux quatre ports de l'issue n° 10, soit 4 lignes publiées (faits : un code, un nom, une subdivision), avec un risque jugé très faible mais pas nul. Le fichier complet n'est pas redistribué et se récupère à la source. Si le projet devient commercial, demander l'accord de l'UNECE.

## 2. `ref_iso_size_type`

**Source.** Les tableaux de codes taille-type ISO 6346 du BIC (`https://bic-code.org/size-type-code/`) et de Hapag-Lloyd (`https://www.hapag-lloyd.com/es/services-information/cargo-fleet/container/container-type-groups.html`). Le texte de la norme est payant et n'a pas été lu ; les valeurs sont celles que ces deux tableaux publient. Saisi à la main le 20 décembre 2026.

**Périmètre.** Les six codes que le générateur produit (`generator/config.py`, `ISO_TYPES`) et que les fiches de profilage retrouvent dans les trois TOS : `22G1`, `22R1`, `42G1`, `45G1`, `45R1`, `L5G1`. Un code d'une source qui n'est pas dans cette liste doit faire échouer un test : le seed n'est volontairement pas la table ISO complète.

| Code | Longueur (pieds) | Hauteur (pieds) | Groupe | TEU |
|---|---|---|---|---|
| `22G1` | 20 | 8,5 | G1, usage général | 1 |
| `22R1` | 20 | 8,5 | R1, réfrigéré | 1 |
| `42G1` | 40 | 8,5 | G1 | 2 |
| `45G1` | 40 | 9,5 (high cube) | G1 | 2 |
| `45R1` | 40 | 9,5 (high cube) | R1 | 2 |
| `L5G1` | 45 | 9,5 (high cube) | G1 | 2,25 |

Le TEU suit la règle du projet : 1 pour 20 pieds, 2 pour 40 pieds, 2,25 pour 45 pieds. Cette règle est celle du projet, pas une règle de la norme.

## 3. Préfixes propriétaires `OSTU`, `NRVU`, `QLNU`, `KZRU`, `ZPHU`

Ces cinq préfixes sont ceux que le générateur donne aux numéros de conteneur. Vérification faite le 18 décembre 2026 sur `bic-code.org` : les cinq renvoient "No code found", donc aucun n'est enregistré dans le registre BIC et aucun numéro simulé ne correspond à un vrai propriétaire. `VTZU`, qui a été essayé, est enregistré et a été écarté ; la recherche de contrôle `MSCU` renvoie bien MSC. Aucun remplacement n'est nécessaire. La vérification se refait à la main sur le site (pas d'API) si le jeu de préfixes change.

## 4. Tests

- Sur Snowflake (`dbt test`) : `unique` et `not_null` sur `locode` et `iso_type_code`, `not_null` sur les autres colonnes obligatoires, `accepted_values` sur `length_ft` (20, 40, 45) et `teu` (1, 2, 2,25). Passés le 20 décembre 2026 sur `TOP_DEV.DBT_ALAN` (rôle `TOP_DEVELOPER`) : `dbt seed --select ref_unlocode ref_iso_size_type --target dev` puis `dbt test --select ref_unlocode ref_iso_size_type --target dev`, 14 tests sur 14 réussis, avec la première version du seed (815 lignes). À relancer sur la version à 4 lignes.
- En local (`pytest`) : les mêmes contrôles sur les fichiers CSV, plus la règle de construction du seed UN/LOCODE et l'accord entre le seed taille-type et les codes du générateur (`ingestion/referentials/tests/`).
