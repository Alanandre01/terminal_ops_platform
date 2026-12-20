# Fiche de profilage - TOS Beta (T3)

Fichier généré par `ingestion/profiling/profile_sources.py`. Ne pas le modifier à la main : relancer le script. La lecture des chiffres est dans [lecture.md](lecture.md).

## 1. Dépôts

Le délai se mesure sur `deposited_at_utc` du manifeste `v01`, en heures après minuit de J+1, heure de Paris.
L'heure limite est J+1 à 4 h (accord d'interface, section 7).

| Terminal | Journées | Fichiers de données | Manifestes | Versions des manifestes | Taille (Mo) | Délai min / médiane / max (h) | Dépôts après 4 h | Journées livrées à J+2 ou plus |
|---|---|---|---|---|---|---|---|---|
| T3 | 61 | 306 | 61 | v01 : 61 | 80,1 | 0,5 / 2,0 / 105,8 | 3 | 1 |

Format des fichiers de données (accord d'interface : UTF-8 sans BOM pour Alpha et Beta, Windows-1252 pour Gamma, fins de ligne LF) :

| Terminal | Fichiers de données | Illisibles en UTF-8 | Avec BOM | Avec fins de ligne CRLF |
|---|---|---|---|---|
| T3 | 306 | 0 | 0 | 0 |

## 2. Volumes

Toutes versions déposées. La dernière colonne ne garde, pour chaque journée, que la version la plus haute du flux.

| Terminal | Flux | Fichiers | Lignes | Lignes par fichier min / moy / max | Lignes de la dernière version |
|---|---|---|---|---|---|
| T3 | `downtimes` | 61 | 517 | 3 / 8 / 17 | 517 |
| T3 | `equipment` | 61 | 1 873 | 30 / 30 / 31 | 1 873 |
| T3 | `initial_stock` | 1 | 6 329 | 6 329 / 6 329 / 6 329 | 6 329 |
| T3 | `moves` | 61 | 248 667 | 2 455 / 4 076 / 5 461 | 248 667 |
| T3 | `vessel_calls` | 61 | 637 | 9 / 10 / 12 | 637 |
| T3 | `yard_check` | 61 | 61 | 1 / 1 / 1 | 61 |

## 3. Clés candidates

Une clé candidate est testée sur toutes les lignes reçues du terminal. "Répétée dans un fichier" compte les lignes dont la clé est déjà dans le même fichier ; "sur plusieurs journées" et "sur plusieurs versions" comptent les valeurs de clé qui reviennent (un mouvement non terminé revient chaque jour).

| Flux | Terminal | Clé | Lignes | Valeurs distinctes | Clé absente | Répétée dans un fichier | Sur plusieurs journées | Sur plusieurs versions |
|---|---|---|---|---|---|---|---|---|
| `moves` | T3 | `event_id` | 248 667 | 184 808 | 0 | 3 364 | 56 317 | 0 |
| `moves` | T3 | `event_id + version` | 248 667 | 188 870 | 0 | 1 269 | 54 992 | 0 |
| `vessel_calls` | T3 | `visit_id` | 637 | 130 | 0 | 2 | 128 | 0 |
| `vessel_calls` | T3 | `visit_id + version` | 637 | 135 | 0 | 0 | 127 | 0 |
| `equipment` | T3 | `equipment_id` | 1 873 | 31 | 0 | 0 | 31 | 0 |
| `downtimes` | T3 | `downtime_id` | 517 | 403 | 0 | 0 | 114 | 0 |
| `yard_check` | T3 | `as_of` | 61 | 61 | 0 | 0 | 0 | 0 |
| `initial_stock` | T3 | `container_number` | 6 329 | 6 329 | 0 | 0 | 0 | 0 |
| `initial_stock` | T3 | `container_norm` | 6 329 | 6 329 | 0 | 0 | 0 | 0 |

## 4. Colonnes

Une ligne par colonne source, tous terminaux du TOS confondus. Valeurs absentes : champ vide ou `null`. Jusqu'à 25 valeurs distinctes, la colonne est décrite par ses valeurs (`valeur` (lignes)) ; au-delà, par ses formes (chiffre 9, majuscule A, minuscule a, le reste tel quel) et leur part.

### Mouvements (`moves`)

| Colonne | Absentes | Distinctes | Valeurs ou formes |
|---|---|---|---|
| `event_id` | 0 (0 %) | 184 808 | numérique, min 100001, médiane 189067, max 284808 ; formes `999999999` 100 % |
| `version` | 0 (0 %) | 3 | `1` (244 584), `2` (3 721), `3` (362) |
| `type` | 0 (0 %) | 5 | `LD` (83 415), `DS` (67 559), `SH` (36 324), `GI` (30 748), `GO` (30 621) |
| `restow` | 0 (0 %) | 2 | `false` (242 402), `true` (6 265) |
| `status` | 0 (0 %) | 4 | `CMP` (187 570), `PLN` (59 901), `CNL` (938), `WIP` (258) |
| `container_number` | 0 (0 %) | 82 761 | formes `AAAA 999999-9` 100 % |
| `container_iso` | 0 (0 %) | 6 | `45G1` (86 817), `22G1` (86 568), `42G1` (37 707), `L5G1` (12 589), `45R1` (12 526), `22R1` (12 460) |
| `container_weight_t` | 0 (0 %) | 26 506 | numérique, min 2, médiane 15,968, max 30 ; formes `99.999` 71,3 %, `9.999` 28,7 % |
| `route_from` | 0 (0 %) | 3 | `YRD` (150 360), `VSL` (67 559), `GTE` (30 748) |
| `route_to` | 0 (0 %) | 3 | `YRD` (134 631), `VSL` (83 415), `GTE` (30 621) |
| `equipment` | 1 103 (0,4 %) | 31 | formes `AAA-9` 60,5 %, `AA-99` 39,5 % |
| `visit_id` | 97 693 (39,3 %) | 124 | formes `AA-999999` 100 % |
| `started_at` | 60 839 (24,5 %) | 179 132 | formes `9999-99-99A99:99:99A` 100 % |
| `completed_at` | 61 097 (24,6 %) | 180 117 | formes `9999-99-99A99:99:99A` 100 % |

### Escales (`vessel_calls`)

| Colonne | Absentes | Distinctes | Valeurs ou formes |
|---|---|---|---|
| `visit_id` | 0 (0 %) | 130 | formes `AA-999999` 100 % |
| `version` | 0 (0 %) | 2 | `1` (632), `2` (5) |
| `vessel_imo` | 0 (0 %) | 55 | numérique, min 1002457, médiane 1519400, max 1947994 ; formes `9999999` 100 % |
| `vessel_name` | 0 (0 %) | 55 | formes `AAAAAA AAAAAAA` 14,1 %, `AAAAAA AAAAA` 10,8 %, `AAAAAAA AAAAA` 10,0 % et 20 autres |
| `vessel_voyage` | 0 (0 %) | 129 | formes `999A` 100 % |
| `eta` | 0 (0 %) | 127 | formes `9999-99-99A99:99:99A` 100 % |
| `ata` | 371 (58,2 %) | 124 | formes `9999-99-99A99:99:99A` 100 % |
| `berthed_at` | 406 (63,7 %) | 123 | formes `9999-99-99A99:99:99A` 100 % |
| `departed_at` | 511 (80,2 %) | 126 | formes `9999-99-99A99:99:99A` 100 % |

### Engins (`equipment`)

| Colonne | Absentes | Distinctes | Valeurs ou formes |
|---|---|---|---|
| `equipment_id` | 0 (0 %) | 31 | formes `AA-99` 78,2 %, `AAA-9` 21,8 % |
| `kind` | 0 (0 %) | 2 | `SC` (1 464), `STS` (409) |
| `model` | 0 (0 %) | 5 | `SCR-4` (943), `SCR-3` (488), `QCX-65` (287), `QCX-50` (122), `SCR-4E` (33) |
| `in_service_since` | 0 (0 %) | 31 | formes `9999-99-99` 100 % |
| `state` | 0 (0 %) | 3 | `OK` (1 759), `KO` (94), `PM` (20) |

### Arrêts (`downtimes`)

| Colonne | Absentes | Distinctes | Valeurs ou formes |
|---|---|---|---|
| `downtime_id` | 0 (0 %) | 403 | formes `AA-999999` 100 % |
| `equipment_id` | 0 (0 %) | 31 | formes `AA-99` 79,7 %, `AAA-9` 20,3 % |
| `category` | 0 (0 %) | 2 | `FAILURE` (434), `PLANNED` (83) |
| `from` | 0 (0 %) | 403 | formes `9999-99-99A99:99:99A` 100 % |
| `to` | 115 (22,2 %) | 402 | formes `9999-99-99A99:99:99A` 100 % |
| `cause` | 0 (0 %) | 9 | `Scheduled maintenance` (83), `Hydraulic failure` (68), `Control software error` (67), `Spreader fault` (67), `Electrical fault` (59), `Brake failure` (53), `Other` (51), `Tyre damage` (47), `Hoist rope damage` (22) |

### Contrôle du parc (`yard_check`)

| Colonne | Absentes | Distinctes | Valeurs ou formes |
|---|---|---|---|
| `as_of` | 0 (0 %) | 61 | formes `9999-99-99A99:99:99A` 100 % |
| `boxes` | 0 (0 %) | 59 | numérique, min 5335, médiane 6006, max 6857 ; formes `9999` 100 % |
| `teu` | 0 (0 %) | 61 | numérique, min 8638,25, médiane 9706,25, max 11071,5 ; formes `9999.99` 57,4 %, `99999.99` 42,6 % |

### Stock initial (`initial_stock`)

| Colonne | Absentes | Distinctes | Valeurs ou formes |
|---|---|---|---|
| `container_number` | 0 (0 %) | 6 329 | formes `AAAA 999999-9` 100 % |
| `container_iso` | 0 (0 %) | 6 | `45G1` (2 229), `22G1` (2 185), `42G1` (929), `22R1` (361), `45R1` (324), `L5G1` (301) |
| `container_weight_t` | 0 (0 %) | 5 650 | numérique, min 2,003, médiane 15,817, max 29,998 ; formes `99.999` 71,1 %, `9.999` 28,9 % |
| `in_yard_since` | 0 (0 %) | 6 323 | formes `9999-99-99A99:99:99A` 100 % |

## 5. Formats de date et d'heure

Les colonnes dont la forme dominante est une date ou une heure connue. "Hors format" : valeurs présentes dont la forme diffère de la forme dominante. Les bornes sont dans le format d'origine ; l'epoch est converti en UTC.

| Flux | Colonne | Format | Part | Hors format | Plus ancienne | Plus récente |
|---|---|---|---|---|---|---|
| `moves` | `started_at` | ISO 8601 UTC, suffixe Z | 100 % | 0 | 2026-09-30T21:58:54Z | 2026-11-30T22:59:43Z |
| `moves` | `completed_at` | ISO 8601 UTC, suffixe Z | 100 % | 0 | 2026-09-30T22:00:26Z | 2026-11-30T22:59:13Z |
| `vessel_calls` | `eta` | ISO 8601 UTC, suffixe Z | 100 % | 0 | 2026-09-30T11:30:00Z | 2026-12-03T16:00:00Z |
| `vessel_calls` | `ata` | ISO 8601 UTC, suffixe Z | 100 % | 0 | 2026-09-30T12:39:00Z | 2026-11-30T16:23:00Z |
| `vessel_calls` | `berthed_at` | ISO 8601 UTC, suffixe Z | 100 % | 0 | 2026-09-30T13:31:00Z | 2026-11-30T14:16:00Z |
| `vessel_calls` | `departed_at` | ISO 8601 UTC, suffixe Z | 100 % | 0 | 2026-10-01T03:08:00Z | 2026-11-30T04:01:00Z |
| `equipment` | `in_service_since` | AAAA-MM-JJ | 100 % | 0 | 2008-02-24 | 2026-10-19 |
| `downtimes` | `from` | ISO 8601 UTC, suffixe Z | 100 % | 0 | 2026-09-30T16:45:13Z | 2026-11-30T16:53:41Z |
| `downtimes` | `to` | ISO 8601 UTC, suffixe Z | 100 % | 0 | 2026-09-30T23:56:41Z | 2026-11-30T22:05:21Z |
| `yard_check` | `as_of` | ISO 8601 UTC, suffixe Z | 100 % | 0 | 2026-10-01T22:00:00Z | 2026-11-30T23:00:00Z |
| `initial_stock` | `in_yard_since` | ISO 8601 UTC, suffixe Z | 100 % | 0 | 2026-08-27T22:12:24Z | 2026-09-30T21:59:41Z |

## 6. Contrôles de contenu

### 6.1 Numéros de conteneur

| Flux | Lignes | Formes reçues (lignes) | Chiffre de contrôle faux après normalisation |
|---|---|---|---|
| `moves` | 248 667 | `AAAA 999999-9` 248 667 | 522 (0,2 %) |
| `initial_stock` | 6 329 | `AAAA 999999-9` 6 329 | 9 (0,1 %) |

### 6.2 Numéros IMO des escales

637 lignes, 55 numéros distincts ; chiffre de contrôle faux : 0 numéros (0 lignes). Formes : `9999999` 637.

### 6.3 Manifestes

Constat seulement, aucun rejet : lignes lues par ce script contre `row_count`, taille et somme SHA-256 de chaque fichier listé. Le contrôle qui refuse un dépôt est celui de la story 8.

| Terminal | Fichiers listés | Absents | Lignes lues différentes de `row_count` | Taille différente | Somme SHA-256 fausse |
|---|---|---|---|---|---|
| T3 | 306 | 0 | 0 | 0 | 0 |

### 6.4 Engins absents une partie de la période ou changeant de modèle

| Terminal | Engin | Première journée | Dernière journée | Journées présent | Modèles distincts |
|---|---|---|---|---|---|
| T3 | `SC-05` | 2026-10-01 | 2026-11-30 | 61 sur 61 | 2 |
| T3 | `STS-7` | 2026-10-19 | 2026-11-30 | 43 sur 61 | 1 |

## 7. Anomalies retrouvées dans les fichiers

Détecteurs qui lisent seulement `landing/` (jamais la vérité terrain). Une ligne qui figure en `v01` et en `v02` avec le même contenu compte une fois. Le rapprochement avec la vérité est dans [rapprochement_anomalies.md](rapprochement_anomalies.md).

| Type | Terminal | Trouvées | Unité |
|---|---|---|---|
| `bad_check_digit` | T3 | 530 | ligne |
| `beta_version` | T3 | 3 882 | ligne |
| `duplicate_line` | T3 | 1 269 | ligne |
| `late_day` | T3 | 1 | fichier |
| `late_deposit` | T3 | 1 | fichier |
