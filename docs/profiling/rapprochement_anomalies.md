# Rapprochement des anomalies trouvées et de la vérité terrain

Fichier généré par `ingestion/profiling/profile_sources.py`. Ne pas le modifier à la main : relancer le script. La lecture des chiffres est dans [lecture.md](lecture.md).

Les détecteurs lisent seulement `landing/`. Leur résultat est comparé à `generator/output/_truth/anomalies.csv`, écrit par le générateur. Une ligne est identifiée par son type, son terminal, son fichier (sans le suffixe de version : un jumeau `v01` / `v02` du même contenu compte une fois) et son identifiant ; vide pour une anomalie qui porte sur un fichier ou un dépôt entier.

## 1. Résumé

| Type | Terminal | Lignes de la vérité | Lignes distinctes attendues | Retrouvées | Non retrouvées | En plus : autre apparition du même enregistrement | En plus : mouvement corrigé ensuite par Alpha | En plus : inexpliquées |
|---|---|---|---|---|---|---|---|---|
| `added_column` | T1 | 15 | 15 | 15 | 0 | 0 | 0 | 0 |
| `added_column` | T2 | 35 | 35 | 35 | 0 | 0 | 0 | 0 |
| `alpha_correction` | T1 | 1 399 | 1 399 | 1 399 | 0 | 0 | 0 | 0 |
| `alpha_correction` | T2 | 1 034 | 1 034 | 1 034 | 0 | 0 | 0 | 0 |
| `ambiguous_hour` | T1 | 28 | 28 | 28 | 0 | 0 | 0 | 2 |
| `ambiguous_hour` | T2 | 28 | 28 | 25 | 3 | 0 | 0 | 2 |
| `bad_check_digit` | T1 | 704 | 704 | 704 | 0 | 0 | 625 | 0 |
| `bad_check_digit` | T2 | 460 | 460 | 460 | 0 | 0 | 441 | 0 |
| `bad_check_digit` | T3 | 530 | 530 | 530 | 0 | 0 | 0 | 0 |
| `bad_check_digit` | T4 | 264 | 264 | 264 | 0 | 0 | 0 | 0 |
| `beta_version` | T3 | 4 067 | 3 882 | 3 882 | 0 | 0 | 0 | 0 |
| `duplicate_line` | T3 | 1 269 | 1 269 | 1 269 | 0 | 0 | 0 | 0 |
| `late_day` | T3 | 1 | 1 | 1 | 0 | 0 | 0 | 0 |
| `late_deposit` | T1 | 1 | 1 | 1 | 0 | 0 | 0 | 0 |
| `late_deposit` | T2 | 2 | 2 | 2 | 0 | 0 | 0 | 0 |
| `late_deposit` | T3 | 1 | 1 | 1 | 0 | 0 | 0 | 0 |
| `late_deposit` | T4 | 1 | 1 | 1 | 0 | 0 | 0 | 0 |
| `quay_move_without_call` | T4 | 493 | 493 | 493 | 0 | 280 | 0 | 0 |
| `rectification_added` | T4 | 20 | 20 | 20 | 0 | 0 | 0 | 0 |
| `rectification_modified` | T4 | 78 | 78 | 78 | 0 | 0 | 0 | 0 |
| `rectification_removed` | T4 | 20 | 20 | 20 | 0 | 0 | 0 | 0 |
| `refused_deposit` | T1 | 1 | 1 | 1 | 0 | 0 | 0 | 0 |

"Lignes de la vérité" compte les lignes du fichier de vérité ; "distinctes attendues" les compte une fois par ligne de fichier (un mouvement peut porter deux anomalies dans la même ligne). Total : 10 266 attendues, 10 263 retrouvées, 3 non retrouvées, 4 en plus et inexpliquées.

## 2. Lignes attendues et non retrouvées

| Type | Terminal | Fichier (version de la vérité) | Enregistrement | Détail de la vérité |
|---|---|---|---|---|
| `ambiguous_hour` | T2 | `T2_moves_20261025_v01.csv` | `1080890` | commencé pendant la première occurrence de 2 h, fini pendant la seconde |
| `ambiguous_hour` | T2 | `T2_moves_20261025_v01.csv` | `1080891` | commencé pendant la première occurrence de 2 h, fini pendant la seconde |
| `ambiguous_hour` | T2 | `T2_moves_20261025_v01.csv` | `1080892` | commencé pendant la première occurrence de 2 h, fini pendant la seconde |

## 3. Lignes trouvées en plus et inexpliquées

| Type | Terminal | Fichier (sans version) | Enregistrement |
|---|---|---|---|
| `ambiguous_hour` | T1 | `T1_moves_20261025.csv` | `1115555` |
| `ambiguous_hour` | T1 | `T1_moves_20261025.csv` | `1115569` |
| `ambiguous_hour` | T2 | `T2_moves_20261025.csv` | `1080046` |
| `ambiguous_hour` | T2 | `T2_moves_20261025.csv` | `1080889` |

## 4. Heure ambiguë du 25 octobre : ce que le texte permet de voir

Alpha écrit l'heure locale sans offset : la tranche 2 h - 3 h existe deux fois ce jour-là et rien dans la ligne ne dit laquelle des deux occurrences est écrite. Seule une fin écrite avant le début trahit un mouvement à cheval.

| Terminal | Mouvements du 25 octobre qui touchent la tranche | Fin écrite avant le début | Autres (ordre du texte normal) | Arrêts qui couvrent toute la tranche |
|---|---|---|---|---|
| T1 | 310 | 30 | 280 | 7 |
| T2 | 187 | 27 | 160 | 3 |
