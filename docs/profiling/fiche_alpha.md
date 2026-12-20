# Fiche de profilage - TOS Alpha (T1, T2)

Fichier généré par `ingestion/profiling/profile_sources.py`. Ne pas le modifier à la main : relancer le script. La lecture des chiffres est dans [lecture.md](lecture.md).

## 1. Dépôts

Le délai se mesure sur `deposited_at_utc` du manifeste `v01`, en heures après minuit de J+1, heure de Paris.
L'heure limite est J+1 à 4 h (accord d'interface, section 7).

| Terminal | Journées | Fichiers de données | Manifestes | Versions des manifestes | Taille (Mo) | Délai min / médiane / max (h) | Dépôts après 4 h | Journées livrées à J+2 ou plus |
|---|---|---|---|---|---|---|---|---|
| T1 | 61 | 311 | 62 | v01 : 61, v02 : 1 | 36,2 | 0,5 / 2,0 / 4,4 | 1 | 0 |
| T2 | 61 | 306 | 61 | v01 : 61 | 26,8 | 0,5 / 2,2 / 6,7 | 2 | 0 |

Format des fichiers de données (accord d'interface : UTF-8 sans BOM pour Alpha et Beta, Windows-1252 pour Gamma, fins de ligne LF) :

| Terminal | Fichiers de données | Illisibles en UTF-8 | Avec BOM | Avec fins de ligne CRLF |
|---|---|---|---|---|
| T1 | 311 | 0 | 0 | 0 |
| T2 | 306 | 0 | 0 | 0 |

## 2. Volumes

Toutes versions déposées. La dernière colonne ne garde, pour chaque journée, que la version la plus haute du flux.

| Terminal | Flux | Fichiers | Lignes | Lignes par fichier min / moy / max | Lignes de la dernière version |
|---|---|---|---|---|---|
| T1 | `downtimes` | 62 | 880 | 8 / 14 / 30 | 869 |
| T1 | `equipment` | 62 | 3 071 | 49 / 49 / 50 | 3 021 |
| T1 | `initial_stock` | 1 | 10 123 | 10 123 / 10 123 / 10 123 | 10 123 |
| T1 | `moves` | 62 | 358 307 | 3 576 / 5 779 / 7 662 | 351 570 |
| T1 | `vessel_calls` | 62 | 731 | 9 / 11 / 15 | 718 |
| T1 | `yard_check` | 62 | 62 | 1 / 1 / 1 | 61 |
| T2 | `downtimes` | 61 | 667 | 5 / 10 / 19 | 667 |
| T2 | `equipment` | 61 | 2 347 | 38 / 38 / 39 | 2 347 |
| T2 | `initial_stock` | 1 | 7 378 | 7 378 / 7 378 / 7 378 | 7 378 |
| T2 | `moves` | 61 | 256 185 | 2 391 / 4 199 / 6 631 | 256 185 |
| T2 | `vessel_calls` | 61 | 703 | 8 / 11 / 15 | 703 |
| T2 | `yard_check` | 61 | 61 | 1 / 1 / 1 | 61 |

## 3. Clés candidates

Une clé candidate est testée sur toutes les lignes reçues du terminal. "Répétée dans un fichier" compte les lignes dont la clé est déjà dans le même fichier ; "sur plusieurs journées" et "sur plusieurs versions" comptent les valeurs de clé qui reviennent (un mouvement non terminé revient chaque jour).

| Flux | Terminal | Clé | Lignes | Valeurs distinctes | Clé absente | Répétée dans un fichier | Sur plusieurs journées | Sur plusieurs versions |
|---|---|---|---|---|---|---|---|---|
| `moves` | T1 | `move_id` | 358 307 | 289 104 | 0 | 0 | 59 265 | 6 737 |
| `moves` | T1 | `move_id + move_status` | 358 307 | 348 530 | 0 | 0 | 3 040 | 6 737 |
| `moves` | T2 | `move_id` | 256 185 | 211 249 | 0 | 0 | 44 065 | 0 |
| `moves` | T2 | `move_id + move_status` | 256 185 | 255 440 | 0 | 0 | 745 | 0 |
| `vessel_calls` | T1 | `call_no` | 731 | 159 | 0 | 0 | 153 | 13 |
| `vessel_calls` | T2 | `call_no` | 703 | 156 | 0 | 0 | 151 | 0 |
| `equipment` | T1 | `che_code` | 3 071 | 50 | 0 | 0 | 50 | 50 |
| `equipment` | T2 | `che_code` | 2 347 | 39 | 0 | 0 | 39 | 0 |
| `downtimes` | T1 | `downtime_id` | 880 | 678 | 0 | 0 | 191 | 11 |
| `downtimes` | T2 | `downtime_id` | 667 | 526 | 0 | 0 | 141 | 0 |
| `yard_check` | T1 | `check_date` | 62 | 61 | 0 | 0 | 0 | 1 |
| `yard_check` | T2 | `check_date` | 61 | 61 | 0 | 0 | 0 | 0 |
| `initial_stock` | T1 | `container_no` | 10 123 | 10 123 | 0 | 0 | 0 | 0 |
| `initial_stock` | T1 | `container_norm` | 10 123 | 10 123 | 0 | 0 | 0 | 0 |
| `initial_stock` | T2 | `container_no` | 7 378 | 7 378 | 0 | 0 | 0 | 0 |
| `initial_stock` | T2 | `container_norm` | 7 378 | 7 378 | 0 | 0 | 0 | 0 |

Valeurs de la première clé présentes dans T1 et dans T2 (ADR 003 : la clé canonique contient le terminal) :

| Flux | Colonne | Valeurs communes |
|---|---|---|
| `moves` | `move_id` | 211 249 |
| `vessel_calls` | `call_no` | 0 |
| `equipment` | `che_code` | 38 |
| `downtimes` | `downtime_id` | 526 |
| `yard_check` | `check_date` | 61 |
| `initial_stock` | `container_no` | 0 |

## 4. Colonnes

Une ligne par colonne source, tous terminaux du TOS confondus. Valeurs absentes : champ vide ou `null`. Jusqu'à 25 valeurs distinctes, la colonne est décrite par ses valeurs (`valeur` (lignes)) ; au-delà, par ses formes (chiffre 9, majuscule A, minuscule a, le reste tel quel) et leur part.

### Mouvements (`moves`)

| Colonne | Absentes | Distinctes | Valeurs ou formes |
|---|---|---|---|
| `move_id` | 0 (0 %) | 289 104 | numérique, min 1000001, médiane 1124642,5, max 1289104 ; formes `9999999` 100 % |
| `move_code` | 0 (0 %) | 6 | `LOAD` (181 197), `DSCH` (147 604), `YARD` (100 886), `DLVR` (86 012), `RECV` (84 519), `RSTW` (14 274) |
| `move_status` | 0 (0 %) | 4 | `DONE` (501 406), `PLANNED` (107 685), `CANCELLED` (4 620), `IN_PROGRESS` (781) |
| `container_no` | 0 (0 %) | 219 174 | formes `AAAA9999999` 100 % |
| `iso_type` | 0 (0 %) | 6 | `45G1` (214 942), `22G1` (214 423), `42G1` (91 260), `45R1` (31 646), `22R1` (31 305), `L5G1` (30 916) |
| `weight_kg` | 0 (0 %) | 27 986 | numérique, min 2000, médiane 16017, max 30000 ; formes `99999` 71,4 %, `9999` 28,6 % |
| `from_loc` | 0 (0 %) | 3 | `YARD` (375 713), `VESSEL` (154 260), `GATE` (84 519) |
| `to_loc` | 0 (0 %) | 3 | `YARD` (339 665), `VESSEL` (188 815), `GATE` (86 012) |
| `che_code` | 2 342 (0,4 %) | 51 | formes `AA99` 100 % |
| `call_no` | 271 417 (44,2 %) | 299 | formes `A9999999` 100 % |
| `start_time` | 109 852 (17,9 %) | 470 172 | formes `9999-99-99 99:99:99` 100 % |
| `end_time` | 113 086 (18,4 %) | 470 728 | formes `9999-99-99 99:99:99` 100 % |
| `corrected_from_id` | 612 039 (99,6 %) | 2 429 | numérique, min 1000140, médiane 1124715, max 1288668 ; formes `9999999` 100 % |
| `seal_number` | 23 145 (10,0 %) | 171 386 | formes `AA9999999` 100 % (colonne présente dans 50 fichiers sur 123) |

### Escales (`vessel_calls`)

| Colonne | Absentes | Distinctes | Valeurs ou formes |
|---|---|---|---|
| `call_no` | 0 (0 %) | 315 | formes `A9999999` 100 % |
| `vessel_imo` | 0 (0 %) | 134 | numérique, min 1008530, médiane 1494557, max 1991696 ; formes `9999999` 100 % |
| `vessel_name` | 0 (0 %) | 119 | formes `AAAAAA AAAAAA` 14,8 %, `AAAAA AAAAAA` 7,9 %, `AAAAAA AAAAA` 7,3 % et 24 autres |
| `voyage` | 0 (0 %) | 301 | formes `999A` 100 % |
| `eta` | 0 (0 %) | 301 | formes `9999-99-99 99:99:99` 100 % |
| `ata` | 907 (63,2 %) | 299 | formes `9999-99-99 99:99:99` 100 % |
| `berthed_at` | 926 (64,6 %) | 299 | formes `9999-99-99 99:99:99` 100 % |
| `departed_at` | 1 138 (79,4 %) | 295 | formes `9999-99-99 99:99:99` 100 % |

### Engins (`equipment`)

| Colonne | Absentes | Distinctes | Valeurs ou formes |
|---|---|---|---|
| `che_code` | 0 (0 %) | 51 | formes `AA99` 100 % |
| `che_type` | 0 (0 %) | 2 | `SC` (4 310), `QC` (1 108) |
| `model` | 0 (0 %) | 4 | `SCR-4` (2 277), `SCR-3` (2 033), `QCX-50` (554), `QCX-65` (554) |
| `in_service_since` | 0 (0 %) | 88 | formes `9999-99-99` 100 % |
| `status` | 0 (0 %) | 3 | `AVAILABLE` (5 088), `DOWN` (284), `MAINT` (46) |

### Arrêts (`downtimes`)

| Colonne | Absentes | Distinctes | Valeurs ou formes |
|---|---|---|---|
| `downtime_id` | 0 (0 %) | 678 | formes `A999999` 100 % |
| `che_code` | 0 (0 %) | 51 | formes `AA99` 100 % |
| `downtime_type` | 0 (0 %) | 2 | `BRK` (1 320), `PM` (227) |
| `start_time` | 0 (0 %) | 1 203 | formes `9999-99-99 99:99:99` 100 % |
| `end_time` | 340 (22,0 %) | 1 197 | formes `9999-99-99 99:99:99` 100 % |
| `reason` | 0 (0 %) | 9 | `Scheduled maintenance` (227), `Hydraulic failure` (196), `Control software error` (190), `Other` (190), `Brake failure` (187), `Electrical fault` (178), `Spreader fault` (174), `Tyre damage` (165), `Hoist rope damage` (40) |

### Contrôle du parc (`yard_check`)

| Colonne | Absentes | Distinctes | Valeurs ou formes |
|---|---|---|---|
| `check_date` | 0 (0 %) | 61 | formes `9999-99-99` 100 % |
| `container_count` | 0 (0 %) | 121 | numérique, min 6491, médiane 8670, max 11045 ; formes `9999` 82,9 %, `99999` 17,1 % |
| `teu_count` | 0 (0 %) | 122 | numérique, min 10441,25, médiane 14031,5, max 17926,25 ; formes `99999.99` 100 % |

### Stock initial (`initial_stock`)

| Colonne | Absentes | Distinctes | Valeurs ou formes |
|---|---|---|---|
| `container_no` | 0 (0 %) | 17 501 | formes `AAAA9999999` 100 % |
| `iso_type` | 0 (0 %) | 6 | `45G1` (6 132), `22G1` (6 118), `42G1` (2 604), `22R1` (908), `45R1` (887), `L5G1` (852) |
| `weight_kg` | 0 (0 %) | 12 991 | numérique, min 2000, médiane 16047, max 29999 ; formes `99999` 71,6 %, `9999` 28,4 % |
| `in_yard_since` | 0 (0 %) | 17 432 | formes `9999-99-99 99:99:99` 100 % |

## 5. Formats de date et d'heure

Les colonnes dont la forme dominante est une date ou une heure connue. "Hors format" : valeurs présentes dont la forme diffère de la forme dominante. Les bornes sont dans le format d'origine ; l'epoch est converti en UTC.

| Flux | Colonne | Format | Part | Hors format | Plus ancienne | Plus récente |
|---|---|---|---|---|---|---|
| `moves` | `start_time` | AAAA-MM-JJ HH:MM:SS, heure locale sans offset | 100 % | 0 | 2026-09-30 23:58:34 | 2026-11-30 23:59:55 |
| `moves` | `end_time` | AAAA-MM-JJ HH:MM:SS, heure locale sans offset | 100 % | 0 | 2026-10-01 00:00:08 | 2026-11-30 23:59:53 |
| `vessel_calls` | `eta` | AAAA-MM-JJ HH:MM:SS, heure locale sans offset | 100 % | 0 | 2026-09-30 15:00:00 | 2026-12-03 14:30:00 |
| `vessel_calls` | `ata` | AAAA-MM-JJ HH:MM:SS, heure locale sans offset | 100 % | 0 | 2026-09-30 13:59:00 | 2026-11-30 18:49:00 |
| `vessel_calls` | `berthed_at` | AAAA-MM-JJ HH:MM:SS, heure locale sans offset | 100 % | 0 | 2026-09-30 15:24:00 | 2026-11-30 19:23:00 |
| `vessel_calls` | `departed_at` | AAAA-MM-JJ HH:MM:SS, heure locale sans offset | 100 % | 0 | 2026-10-01 04:27:00 | 2026-11-30 23:12:00 |
| `equipment` | `in_service_since` | AAAA-MM-JJ | 100 % | 0 | 2008-01-29 | 2025-03-18 |
| `downtimes` | `start_time` | AAAA-MM-JJ HH:MM:SS, heure locale sans offset | 100 % | 0 | 2026-09-30 15:19:39 | 2026-11-30 23:57:48 |
| `downtimes` | `end_time` | AAAA-MM-JJ HH:MM:SS, heure locale sans offset | 100 % | 0 | 2026-10-01 02:52:26 | 2026-11-30 23:15:55 |
| `yard_check` | `check_date` | AAAA-MM-JJ | 100 % | 0 | 2026-10-01 | 2026-11-30 |
| `initial_stock` | `in_yard_since` | AAAA-MM-JJ HH:MM:SS, heure locale sans offset | 100 % | 0 | 2026-08-28 00:00:11 | 2026-09-30 23:59:54 |

## 6. Contrôles de contenu

### 6.1 Numéros de conteneur

| Flux | Lignes | Formes reçues (lignes) | Chiffre de contrôle faux après normalisation |
|---|---|---|---|
| `moves` | 614 492 | `AAAA9999999` 614 492 | 2 252 (0,4 %) |
| `initial_stock` | 17 501 | `AAAA9999999` 17 501 | 10 (< 0,1 %) |

### 6.2 Numéros IMO des escales

1 434 lignes, 134 numéros distincts ; chiffre de contrôle faux : 0 numéros (0 lignes). Formes : `9999999` 1 434.

### 6.3 Manifestes

Constat seulement, aucun rejet : lignes lues par ce script contre `row_count`, taille et somme SHA-256 de chaque fichier listé. Le contrôle qui refuse un dépôt est celui de la story 8.

| Terminal | Fichiers listés | Absents | Lignes lues différentes de `row_count` | Taille différente | Somme SHA-256 fausse |
|---|---|---|---|---|---|
| T1 | 311 | 0 | 0 | 0 | 1 |
| T2 | 306 | 0 | 0 | 0 | 0 |

### 6.4 Engins absents une partie de la période ou changeant de modèle

| Terminal | Engin | Première journée | Dernière journée | Journées présent | Modèles distincts |
|---|---|---|---|---|---|
| T1 | `SC27` | 2026-10-01 | 2026-11-01 | 32 sur 61 | 1 |
| T2 | `SC41` | 2026-11-02 | 2026-11-30 | 29 sur 61 | 1 |

## 7. Anomalies retrouvées dans les fichiers

Détecteurs qui lisent seulement `landing/` (jamais la vérité terrain). Une ligne qui figure en `v01` et en `v02` avec le même contenu compte une fois. Le rapprochement avec la vérité est dans [rapprochement_anomalies.md](rapprochement_anomalies.md).

| Type | Terminal | Trouvées | Unité |
|---|---|---|---|
| `added_column` | T1 | 15 | fichier |
| `added_column` | T2 | 35 | fichier |
| `alpha_correction` | T1 | 1 399 | ligne |
| `alpha_correction` | T2 | 1 034 | ligne |
| `ambiguous_hour` | T1 | 30 | ligne |
| `ambiguous_hour` | T2 | 27 | ligne |
| `bad_check_digit` | T1 | 1 329 | ligne |
| `bad_check_digit` | T2 | 901 | ligne |
| `late_deposit` | T1 | 1 | fichier |
| `late_deposit` | T2 | 2 | fichier |
| `refused_deposit` | T1 | 1 | fichier |
