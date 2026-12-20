# Fiche de profilage - TOS Gamma (T4)

Fichier généré par `ingestion/profiling/profile_sources.py`. Ne pas le modifier à la main : relancer le script. La lecture des chiffres est dans [lecture.md](lecture.md).

## 1. Dépôts

Le délai se mesure sur `deposited_at_utc` du manifeste `v01`, en heures après minuit de J+1, heure de Paris.
L'heure limite est J+1 à 4 h (accord d'interface, section 7).

| Terminal | Journées | Fichiers de données | Manifestes | Versions des manifestes | Taille (Mo) | Délai min / médiane / max (h) | Dépôts après 4 h | Journées livrées à J+2 ou plus |
|---|---|---|---|---|---|---|---|---|
| T4 | 61 | 309 | 64 | v01 : 61, v02 : 2, v03 : 1 | 13,9 | 0,6 / 2,0 / 9,5 | 2 | 0 |

Format des fichiers de données (accord d'interface : UTF-8 sans BOM pour Alpha et Beta, Windows-1252 pour Gamma, fins de ligne LF) :

| Terminal | Fichiers de données | Illisibles en UTF-8 | Avec BOM | Avec fins de ligne CRLF |
|---|---|---|---|---|
| T4 | 309 | 125 | 0 | 0 |

## 2. Volumes

Toutes versions déposées. La dernière colonne ne garde, pour chaque journée, que la version la plus haute du flux.

| Terminal | Flux | Fichiers | Lignes | Lignes par fichier min / moy / max | Lignes de la dernière version |
|---|---|---|---|---|---|
| T4 | `downtimes` | 62 | 350 | 1 / 5 / 10 | 340 |
| T4 | `equipment` | 61 | 1 209 | 19 / 19 / 20 | 1 209 |
| T4 | `initial_stock` | 1 | 3 748 | 3 748 / 3 748 / 3 748 | 3 748 |
| T4 | `moves` | 63 | 147 224 | 1 080 / 2 336 / 3 442 | 143 406 |
| T4 | `vessel_calls` | 61 | 441 | 5 / 7 / 10 | 441 |
| T4 | `yard_check` | 61 | 61 | 1 / 1 / 1 | 61 |

## 3. Clés candidates

Une clé candidate est testée sur toutes les lignes reçues du terminal. "Répétée dans un fichier" compte les lignes dont la clé est déjà dans le même fichier ; "sur plusieurs journées" et "sur plusieurs versions" comptent les valeurs de clé qui reviennent (un mouvement non terminé revient chaque jour).

| Flux | Terminal | Clé | Lignes | Valeurs distinctes | Clé absente | Répétée dans un fichier | Sur plusieurs journées | Sur plusieurs versions |
|---|---|---|---|---|---|---|---|---|
| `moves` | T4 | `NUM_MVT` | 147 224 | 115 278 | 0 | 0 | 27 119 | 3 799 |
| `vessel_calls` | T4 | `NUM_ESCALE` | 441 | 95 | 0 | 0 | 92 | 0 |
| `equipment` | T4 | `CODE_ENGIN` | 1 209 | 20 | 0 | 0 | 20 | 0 |
| `downtimes` | T4 | `NUM_ARRET` | 350 | 271 | 0 | 0 | 70 | 9 |
| `yard_check` | T4 | `DATE_CONTROLE` | 61 | 61 | 0 | 0 | 0 | 0 |
| `initial_stock` | T4 | `NUM_CONTENEUR` | 3 748 | 3 748 | 0 | 0 | 0 | 0 |
| `initial_stock` | T4 | `container_norm` | 3 748 | 3 748 | 0 | 0 | 0 | 0 |

## 4. Colonnes

Une ligne par colonne source, tous terminaux du TOS confondus. Valeurs absentes : champ vide ou `null`. Jusqu'à 25 valeurs distinctes, la colonne est décrite par ses valeurs (`valeur` (lignes)) ; au-delà, par ses formes (chiffre 9, majuscule A, minuscule a, le reste tel quel) et leur part.

### Mouvements (`moves`)

| Colonne | Absentes | Distinctes | Valeurs ou formes |
|---|---|---|---|
| `NUM_MVT` | 0 (0 %) | 115 278 | numérique, min 500001, médiane 558327,5, max 615278 ; formes `999999` 100 % |
| `CODE_MVT` | 0 (0 %) | 6 | `20` (44 358), `10` (33 503), `30` (24 511), `40` (20 828), `50` (20 640), `60` (3 384) |
| `STATUT` | 0 (0 %) | 4 | `TERMINÉ` (117 805), `PLANIFIÉ` (28 757), `ANNULÉ` (497), `EN COURS` (165) |
| `NUM_CONTENEUR` | 0 (0 %) | 54 899 | formes `aaaa9999999` 95,0 %, `aaaa 999999 9` 5,0 % |
| `TYPE_ISO` | 0 (0 %) | 6 | `45G1` (51 805), `22G1` (51 470), `42G1` (22 289), `L5G1` (7 437), `22R1` (7 323), `45R1` (6 900) |
| `POIDS_LB` | 0 (0 %) | 23 211 | numérique, min 4411, médiane 35466, max 66139 ; formes `99999` 90,9 %, `9999` 9,1 % |
| `ORIGINE` | 0 (0 %) | 3 | `PARC` (91 351), `NAVIRE` (35 045), `PORTE` (20 828) |
| `DESTINATION` | 0 (0 %) | 3 | `PARC` (80 384), `NAVIRE` (46 200), `PORTE` (20 640) |
| `ENGIN` | 530 (0,4 %) | 20 | `GRUE_D` (23 274), `GRUE_C` (21 956), `GRUE_B` (19 953), `GRUE_A` (15 532), `CAVALIER_11` (4 309), `CAVALIER_04` (4 268), `CAVALIER_14` (4 240), `CAVALIER_06` (4 239), `CAVALIER_08` (4 225), `CAVALIER_15` (4 223), `CAVALIER_05` (4 219), `CAVALIER_01` (4 207), `CAVALIER_10` (4 202), `CAVALIER_02` (4 162), `CAVALIER_07` (4 149), `CAVALIER_13` (4 116), `CAVALIER_12` (4 063), `CAVALIER_09` (4 022), `CAVALIER_03` (3 940), `CAVALIER_16` (3 395) |
| `NUM_ESCALE` | 66 771 (45,4 %) | 89 | formes `AAA9999/9999` 100 % |
| `DEBUT_MS` | 29 254 (19,9 %) | 112 774 | formes `9999999999999` 100 % |
| `FIN_MS` | 29 419 (20,0 %) | 112 768 | formes `9999999999999` 100 % |

### Escales (`vessel_calls`)

| Colonne | Absentes | Distinctes | Valeurs ou formes |
|---|---|---|---|
| `NUM_ESCALE` | 0 (0 %) | 95 | formes `AAA9999/9999` 100 % |
| `IMO` | 0 (0 %) | 40 | numérique, min 1017294, médiane 1555519, max 1969643 ; formes `9999999` 100 % |
| `NOM_NAVIRE` | 0 (0 %) | 40 | formes `AAAAAA AAAAAA` 17,2 %, `AAAAAAA AAAAAA` 11,3 %, `AAAAAAA AAAAA` 10,9 % et 12 autres |
| `VOYAGE` | 0 (0 %) | 95 | formes `999A` 100 % |
| `ETA_MS` | 0 (0 %) | 95 | formes `9999999999999` 100 % |
| `ATA_MS` | 268 (60,8 %) | 89 | formes `9999999999999` 100 % |
| `ACCOSTAGE_MS` | 275 (62,4 %) | 88 | formes `9999999999999` 100 % |
| `DEPART_MS` | 355 (80,5 %) | 85 | formes `9999999999999` 100 % |

### Engins (`equipment`)

| Colonne | Absentes | Distinctes | Valeurs ou formes |
|---|---|---|---|
| `CODE_ENGIN` | 0 (0 %) | 20 | `CAVALIER_01` (61), `CAVALIER_02` (61), `CAVALIER_03` (61), `CAVALIER_04` (61), `CAVALIER_05` (61), `CAVALIER_06` (61), `CAVALIER_07` (61), `CAVALIER_08` (61), `CAVALIER_09` (61), `CAVALIER_10` (61), `CAVALIER_11` (61), `CAVALIER_12` (61), `CAVALIER_13` (61), `CAVALIER_14` (61), `CAVALIER_15` (61), `GRUE_A` (61), `GRUE_B` (61), `GRUE_C` (61), `GRUE_D` (61), `CAVALIER_16` (50) |
| `TYPE_ENGIN` | 0 (0 %) | 2 | `CAVALIER` (965), `PORTIQUE` (244) |
| `MODELE` | 0 (0 %) | 4 | `SCR-3` (488), `SCR-4` (477), `QCX-50` (122), `QCX-65` (122) |
| `MISE_EN_SERVICE` | 0 (0 %) | 20 | `05/01/2025` (61), `05/05/2017` (61), `06/06/2008` (61), `08/01/2025` (61), `11/02/2013` (61), `12/05/2019` (61), `12/11/2021` (61), `14/08/2020` (61), `15/03/2025` (61), `15/06/2012` (61), `15/09/2018` (61), `16/02/2008` (61), `20/11/2020` (61), `21/04/2020` (61), `22/12/2009` (61), `24/12/2015` (61), `29/01/2020` (61), `29/12/2021` (61), `30/09/2009` (61), `11/05/2021` (50) |
| `STATUT` | 0 (0 %) | 3 | `DISPONIBLE` (1 139), `EN PANNE` (60), `EN MAINTENANCE` (10) |

### Arrêts (`downtimes`)

| Colonne | Absentes | Distinctes | Valeurs ou formes |
|---|---|---|---|
| `NUM_ARRET` | 0 (0 %) | 271 | numérique, min 9001, médiane 9141,5, max 9271 ; formes `9999` 100 % |
| `CODE_ENGIN` | 0 (0 %) | 20 | `CAVALIER_03` (28), `CAVALIER_09` (26), `CAVALIER_07` (22), `CAVALIER_12` (22), `CAVALIER_13` (21), `CAVALIER_16` (21), `CAVALIER_02` (18), `CAVALIER_01` (17), `CAVALIER_15` (17), `GRUE_B` (17), `GRUE_C` (17), `GRUE_D` (17), `CAVALIER_11` (15), `CAVALIER_04` (14), `CAVALIER_06` (14), `CAVALIER_14` (14), `GRUE_A` (14), `CAVALIER_10` (13), `CAVALIER_05` (12), `CAVALIER_08` (11) |
| `TYPE_ARRET` | 0 (0 %) | 2 | `PANNE` (299), `MAINTENANCE` (51) |
| `DEBUT_MS` | 0 (0 %) | 271 | formes `9999999999999` 100 % |
| `FIN_MS` | 71 (20,3 %) | 271 | formes `9999999999999` 100 % |
| `MOTIF` | 0 (0 %) | 9 | `Autre` (53), `Entretien programmé` (51), `Défaut spreader` (46), `Défaut de freinage` (45), `Panne électrique` (39), `Erreur logiciel de commande` (35), `Pneu endommagé` (35), `Défaut hydraulique` (34), `Câble de levage endommagé` (12) |

### Contrôle du parc (`yard_check`)

| Colonne | Absentes | Distinctes | Valeurs ou formes |
|---|---|---|---|
| `DATE_CONTROLE` | 0 (0 %) | 61 | formes `99/99/9999` 100 % |
| `NB_CONTENEURS` | 0 (0 %) | 58 | numérique, min 3249, médiane 3802, max 4915 ; formes `9999` 100 % |
| `TEU` | 0 (0 %) | 60 | numérique, min 5241,5, médiane 6185, max 7943,5 ; formes `9999.99` 100 % |

### Stock initial (`initial_stock`)

| Colonne | Absentes | Distinctes | Valeurs ou formes |
|---|---|---|---|
| `NUM_CONTENEUR` | 0 (0 %) | 3 748 | formes `aaaa9999999` 95,3 %, `aaaa 999999 9` 4,7 % |
| `TYPE_ISO` | 0 (0 %) | 6 | `45G1` (1 355), `22G1` (1 242), `42G1` (546), `22R1` (217), `L5G1` (196), `45R1` (192) |
| `POIDS_LB` | 0 (0 %) | 3 521 | numérique, min 4451, médiane 34957,5, max 66119 ; formes `99999` 90,9 %, `9999` 9,1 % |
| `ENTREE_PARC_MS` | 0 (0 %) | 3 742 | formes `9999999999999` 100 % |

## 5. Formats de date et d'heure

Les colonnes dont la forme dominante est une date ou une heure connue. "Hors format" : valeurs présentes dont la forme diffère de la forme dominante. Les bornes sont dans le format d'origine ; l'epoch est converti en UTC.

| Flux | Colonne | Format | Part | Hors format | Plus ancienne | Plus récente |
|---|---|---|---|---|---|---|
| `moves` | `DEBUT_MS` | epoch en millisecondes | 100 % | 0 | 2026-09-30T21:59:07Z | 2026-11-30T22:59:47Z |
| `moves` | `FIN_MS` | epoch en millisecondes | 100 % | 0 | 2026-09-30T22:00:08Z | 2026-11-30T22:59:52Z |
| `vessel_calls` | `ETA_MS` | epoch en millisecondes | 100 % | 0 | 2026-09-30T12:00:00Z | 2026-12-03T22:30:00Z |
| `vessel_calls` | `ATA_MS` | epoch en millisecondes | 100 % | 0 | 2026-09-30T15:01:00Z | 2026-11-30T18:20:00Z |
| `vessel_calls` | `ACCOSTAGE_MS` | epoch en millisecondes | 100 % | 0 | 2026-09-30T16:11:00Z | 2026-11-30T18:13:00Z |
| `vessel_calls` | `DEPART_MS` | epoch en millisecondes | 100 % | 0 | 2026-10-01T11:34:00Z | 2026-11-30T10:36:00Z |
| `equipment` | `MISE_EN_SERVICE` | JJ/MM/AAAA | 100 % | 0 | 16/02/2008 | 15/03/2025 |
| `downtimes` | `DEBUT_MS` | epoch en millisecondes | 100 % | 0 | 2026-09-30T16:57:36Z | 2026-11-30T21:04:26Z |
| `downtimes` | `FIN_MS` | epoch en millisecondes | 100 % | 0 | 2026-10-01T04:21:47Z | 2026-11-30T21:11:54Z |
| `yard_check` | `DATE_CONTROLE` | JJ/MM/AAAA | 100 % | 0 | 01/10/2026 | 30/11/2026 |
| `initial_stock` | `ENTREE_PARC_MS` | epoch en millisecondes | 100 % | 0 | 2026-08-27T22:22:13Z | 2026-09-30T21:58:34Z |

## 6. Contrôles de contenu

### 6.1 Numéros de conteneur

| Flux | Lignes | Formes reçues (lignes) | Chiffre de contrôle faux après normalisation |
|---|---|---|---|
| `moves` | 147 224 | `aaaa9999999` 139 846, `aaaa 999999 9` 7 378 | 271 (0,2 %) |
| `initial_stock` | 3 748 | `aaaa9999999` 3 571, `aaaa 999999 9` 177 | 1 (< 0,1 %) |

### 6.2 Numéros IMO des escales

441 lignes, 40 numéros distincts ; chiffre de contrôle faux : 0 numéros (0 lignes). Formes : `9999999` 441.

### 6.3 Manifestes

Constat seulement, aucun rejet : lignes lues par ce script contre `row_count`, taille et somme SHA-256 de chaque fichier listé. Le contrôle qui refuse un dépôt est celui de la story 8.

| Terminal | Fichiers listés | Absents | Lignes lues différentes de `row_count` | Taille différente | Somme SHA-256 fausse |
|---|---|---|---|---|---|
| T4 | 309 | 0 | 0 | 0 | 0 |

### 6.4 Engins absents une partie de la période ou changeant de modèle

| Terminal | Engin | Première journée | Dernière journée | Journées présent | Modèles distincts |
|---|---|---|---|---|---|
| T4 | `CAVALIER_16` | 2026-10-01 | 2026-11-19 | 50 sur 61 | 1 |

## 7. Anomalies retrouvées dans les fichiers

Détecteurs qui lisent seulement `landing/` (jamais la vérité terrain). Une ligne qui figure en `v01` et en `v02` avec le même contenu compte une fois. Le rapprochement avec la vérité est dans [rapprochement_anomalies.md](rapprochement_anomalies.md).

| Type | Terminal | Trouvées | Unité |
|---|---|---|---|
| `bad_check_digit` | T4 | 264 | ligne |
| `late_deposit` | T4 | 1 | fichier |
| `quay_move_without_call` | T4 | 773 | ligne |
| `rectification_added` | T4 | 20 | ligne |
| `rectification_modified` | T4 | 78 | ligne |
| `rectification_removed` | T4 | 20 | ligne |
