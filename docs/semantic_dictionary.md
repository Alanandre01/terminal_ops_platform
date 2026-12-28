# Dictionnaire sémantique

Définitions des entités et des champs de la Silver canonique : ce qu'est une ligne, ce que contient chaque colonne, dans quelle unité, et ce que veut dire une valeur vide. Une définition est la même pour les quatre terminaux, quel que soit le TOS.

La correspondance avec le vocabulaire TIC 4.0 est dans [tic40_alignment.md](tic40_alignment.md). La correspondance avec les colonnes des TOS sera dans `docs/mapping/field_mapping.csv`.

## 1. Règles communes

| Sujet | Règle | Référence |
|-------|-------|-----------|
| Clés | Hash de `source_system`, `terminal_id` et de l'identifiant source, dans cet ordre, sauf pour les clés naturelles | [ADR 003](adr/003-cles-canoniques.md) |
| Horodatages | En UTC, `TIMESTAMP_NTZ`, suffixe `_utc` | [ADR 002](adr/002-journee-exploitation.md) |
| `business_date` | Date à l'heure de Paris, de minuit inclus à minuit exclu | [ADR 002](adr/002-journee-exploitation.md) |

### Valeurs vides

Une valeur absente vaut `NULL`. Le tableau de chaque entité dit si la colonne peut être vide et ce que ce vide signifie.

- Aucune chaîne vide en Silver.
- Aucune valeur sentinelle, comme `UNKNOWN` ou `1900-01-01` : elle fausserait les durées et les comptages dès qu'un filtre manque.
- Aucune colonne de motif : la raison du vide se lit dans le dictionnaire, souvent à partir d'une autre colonne de la même ligne.

## 2. Terminal

Installation d'Ostrea Terminals où des conteneurs sont reçus, stockés temporairement et transférés entre le navire et la route.

| | |
|---|---|
| Grain | Une ligne par terminal |
| Clé | `terminal_id`, clé naturelle (ADR 003) |
| Origine | Configuration de la plateforme (seed `cfg_terminals`), aucun fichier de TOS |

| Colonne | Type | Définition | Unité ou valeurs | Vide |
|---------|------|------------|------------------|------|
| `terminal_id` | `VARCHAR` | Identifiant du terminal, lu dans le chemin des fichiers déposés | `T1`, `T2`, `T3`, `T4` | Jamais |
| `terminal_name` | `VARCHAR` | Nom lisible, utilisable tel quel dans un rapport | Voir ci-dessous | Jamais |
| `port_unlocode` | `VARCHAR(5)` | Port où se trouve le terminal | UN/LOCODE présent dans `ref_unlocode` | Jamais |
| `source_system` | `VARCHAR` | TOS qui fournit les données du terminal | `TOS_ALPHA`, `TOS_BETA`, `TOS_GAMMA` | Jamais |
| `timezone` | `VARCHAR` | Fuseau horaire du terminal | Nom IANA : `Europe/Paris` pour les quatre | Jamais |
| `yard_capacity_teu` | `NUMBER(10,2)` | Capacité du parc, dénominateur du taux d'occupation. Fixe sur la période du projet | TEU | Jamais |

| `terminal_id` | `terminal_name` | `port_unlocode` | `source_system` |
|---------------|-----------------|-----------------|-----------------|
| `T1` | `Ostrea Le Havre` | `FRLEH` | `TOS_ALPHA` |
| `T2` | `Ostrea Fos-sur-Mer` | `FRFOS` | `TOS_ALPHA` |
| `T3` | `Ostrea Dunkerque` | `FRDKK` | `TOS_BETA` |
| `T4` | `Ostrea Montoir-de-Bretagne` | `FRMTX` | `TOS_GAMMA` |

Le schéma de shifts, l'indicateur actif et la date de mise en service ne figurent pas ici. Ils pilotent le pipeline et ne décrivent pas le terminal pour un consommateur ; ils restent dans `cfg_terminals`.

## 3. Vessel Call

Passage d'un navire à un terminal, de son annonce par le TOS à son départ du quai. Une escale existe dès qu'elle est annoncée, avant l'arrivée du navire.

| | |
|---|---|
| Grain | Une ligne par escale |
| Clé | `vessel_call_id` : hash de `source_system`, `terminal_id` et du numéro d'escale du TOS (ADR 003) |
| Origine | Flux `vessel_calls` des TOS |

| Colonne | Type | Définition | Unité ou valeurs | Vide |
|---------|------|------------|------------------|------|
| `vessel_call_id` | `VARCHAR(32)` | Identifiant canonique de l'escale | Hash | Jamais |
| `imo_number` | `VARCHAR(7)` | Numéro IMO du navire | 7 chiffres, sans le préfixe `IMO` | Jamais |
| `vessel_name` | `VARCHAR` | Nom du navire | Texte | Jamais |
| `voyage_number` | `VARCHAR` | Numéro de voyage donné par le TOS | Texte | Jamais |
| `eta_port_utc` | `TIMESTAMP_NTZ` | Arrivée prévue au port | UTC | Jamais |
| `ata_port_utc` | `TIMESTAMP_NTZ` | Arrivée réelle au port, avant l'accostage | UTC | Navire pas encore arrivé au port |
| `berthed_at_utc` | `TIMESTAMP_NTZ` | Accostage : première amarre fixée | UTC | Navire pas encore à quai |
| `departed_at_utc` | `TIMESTAMP_NTZ` | Départ : dernière amarre larguée | UTC | Navire pas encore parti |
| `business_date` | `DATE` | Jour du départ réel, à l'heure de Paris (ADR 002) | Date | Navire pas encore parti |
| `has_ambiguous_time` | `BOOLEAN` | Vrai si une heure de la ligne, reçue en heure locale, tombe entre 2 h et 3 h le 25 octobre 2026 (ADR 002). Toujours faux pour Beta et Gamma, qui n'envoient pas d'heure locale | Vrai ou faux | Jamais |

S'y ajoutent les colonnes de traçabilité : `source_system`, `terminal_id`, `source_record_id`, `source_file`, `loaded_at`, `mapping_version`. `source_record_id` contient le numéro d'escale tel que reçu.

- **Arrivée au port et accostage sont deux moments différents.** Un navire peut attendre plusieurs heures avant d'avoir un quai. Le nom des colonnes porte donc le lieu, car "ATA" désigne l'arrivée à quai dans d'autres référentiels.
- **Durée à quai** : `departed_at_utc` moins `berthed_at_utc`. Elle va de la première amarre fixée à la dernière larguée, attentes comprises.
- **Convention, pas mesure.** Les TOS disent seulement "accostage réel" et "départ réel". Le rattachement aux amarres est une décision du projet, que les fichiers ne permettent pas de vérifier.
- **Pas de statut d'escale.** Aucun TOS n'en fournit et aucun KPI n'en a besoin. L'état se lit dans les heures remplies : prévue, arrivée, à quai ou partie.

## 4. Move

Déplacement d'un conteneur d'un lieu à un autre par un engin, suivi depuis sa planification.

| | |
|---|---|
| Grain | Une ligne par déplacement d'un conteneur |
| Clé | `move_id` : hash de `source_system`, `terminal_id` et de l'identifiant du mouvement (ADR 003) |
| Origine | Flux `moves` des TOS |

| Colonne | Type | Définition | Unité ou valeurs | Vide |
|---------|------|------------|------------------|------|
| `move_id` | `VARCHAR(32)` | Identifiant canonique du mouvement | Hash | Jamais |
| `move_category` | `VARCHAR` | Nature du mouvement | 6 catégories, ci-dessous | Jamais |
| `move_status` | `VARCHAR` | Avancement du mouvement | 4 statuts, ci-dessous | Jamais |
| `container_number` | `VARCHAR(11)` | Conteneur déplacé, numéro normalisé : majuscules, sans espace ni tiret | `OSTU1234563` | Jamais |
| `vessel_call_id` | `VARCHAR(32)` | Escale du navire chargé ou déchargé | Hash | Mouvement de parc ou de porte, ou numéro d'escale non fourni par le TOS (Gamma) |
| `che_id` | `VARCHAR(32)` | Engin affecté au mouvement | Hash | Aucun engin affecté : mouvement annulé ou planifié |
| `from_location` | `VARCHAR` | Lieu de départ du conteneur | `VESSEL`, `YARD`, `GATE` | Jamais |
| `to_location` | `VARCHAR` | Lieu d'arrivée du conteneur | `VESSEL`, `YARD`, `GATE` | Jamais |
| `started_at_utc` | `TIMESTAMP_NTZ` | Début du mouvement, tel que le TOS le déclare | UTC | Mouvement jamais commencé |
| `ended_at_utc` | `TIMESTAMP_NTZ` | Fin du mouvement, telle que le TOS la déclare | UTC | Mouvement non terminé ou annulé |
| `business_date` | `DATE` | Jour de la fin, à l'heure de Paris (ADR 002) | Date | Comme `ended_at_utc` |
| `gross_weight_kg` | `NUMBER(10,2)` | Poids brut du conteneur au moment du mouvement | Kilogrammes | Jamais |
| `corrects_source_record_id` | `VARCHAR` | Identifiant source de la ligne que celle-ci remplace (Alpha) | Tel que reçu | La ligne n'en remplace aucune autre. Toujours vide pour Beta et Gamma |
| `has_ambiguous_time` | `BOOLEAN` | Même définition que pour Vessel Call | Vrai ou faux | Jamais |

S'y ajoutent les colonnes de traçabilité, comme pour Vessel Call. `source_record_id` contient l'identifiant du mouvement tel que reçu.

### Catégories

| `move_category` | Définition | Départ | Arrivée | Synonyme courant |
|-----------------|------------|--------|---------|------------------|
| `LOAD` | Conteneur chargé sur un navire | `YARD` | `VESSEL` | Chargement |
| `DISCHARGE` | Conteneur déchargé d'un navire | `VESSEL` | `YARD` | Déchargement |
| `RESTOW` | Conteneur déchargé puis rechargé sur le même navire, à la même escale | `VESSEL` ou `YARD` | `YARD` ou `VESSEL` | Restow |
| `YARD_MOVE` | Conteneur déplacé à l'intérieur du parc | `YARD` | `YARD` | Yard shift |
| `RECEIVAL` | Conteneur reçu par la route | `GATE` | `YARD` | Gate in |
| `DELIVERY` | Conteneur remis à un camion | `YARD` | `GATE` | Gate out |

- Un restow donne deux lignes, une par levage, chacune avec son `move_id`. L'origine et la destination disent laquelle est le déchargement et laquelle est le rechargement.
- Les mouvements de quai sont `LOAD`, `DISCHARGE` et `RESTOW`.

### Statuts

| `move_status` | Définition | Début | Fin |
|---------------|------------|-------|-----|
| `PLANNED` | Prévu, pas encore commencé | Vide | Vide |
| `IN_PROGRESS` | Commencé, pas encore terminé | Rempli | Vide |
| `COMPLETED` | Terminé. Seul statut compté dans les KPI | Rempli | Rempli |
| `CANCELLED` | Annulé, ou remplacé par une autre ligne (Alpha) | Selon l'avancement | Vide |

**Une annulation d'Alpha peut être une correction.** Alpha corrige un mouvement en annulant sa ligne et en créant une autre avec un nouvel identifiant. La nouvelle ligne porte alors `corrects_source_record_id`. Pour compter les vraies annulations, il faut écarter les lignes `CANCELLED` dont le `source_record_id` figure dans `corrects_source_record_id` d'une autre ligne du même terminal. Sur T1 et T2, 53 % des annulations simulées sont des corrections.
