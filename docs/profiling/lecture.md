# Lecture des fiches de profilage

Ce fichier est écrit à la main. Il explique comment lire les chiffres des fiches (`fiche_alpha.md`, `fiche_beta.md`, `fiche_gamma.md`, `rapprochement_anomalies.md`), qui sont générées par `ingestion/profiling/profile_sources.py` et ne se modifient pas à la main. Les chiffres cités viennent de la génération `--start 2026-10-01 --days 61 --seed 42` ; si le générateur change, relancer le script et relire ce fichier.

## 1. Ce que le profilage établit

- Les trois TOS ont chacun une clé de ligne distincte, mais aucune n'est unique à elle seule dans les fichiers reçus : un mouvement non terminé revient chaque jour, et Beta et Gamma renvoient des lignes corrigées sous le même identifiant. La déduplication en Silver ne peut donc pas se contenter d'un `unique` sur l'identifiant source.
- Alpha : `move_id` est partagé par T1 et T2 (211 249 valeurs communes). La clé canonique doit contenir le terminal, ce que fixe l'ADR 003.
- Les formats de date sont tous homogènes dans leur colonne (0 valeur hors format) : heure locale sans offset pour Alpha, ISO 8601 UTC pour Beta, epoch en millisecondes et `JJ/MM/AAAA` pour Gamma.
- Les numéros de conteneur arrivent sous trois formes (`AAAA9999999`, `AAAA 999999-9`, `aaaa 999999 9` pour Gamma, qui mélange aussi `aaaa9999999`). Une normalisation commune est nécessaire avant tout contrôle du chiffre de contrôle ISO 6346. Ce choix de règle appartient au mapping (zone rouge), pas au profilage.
- Les numéros IMO des escales sont tous valides (0 faux sur les trois TOS).
- Les manifestes sont cohérents avec les fichiers : lignes, taille et SHA-256, sauf le dépôt T1 du 21 octobre (une somme fausse), qui est l'anomalie injectée.
- Gamma est le seul TOS dont les fichiers ne sont pas lisibles en UTF-8 (125 fichiers sur 309). C'est le Windows-1252 de l'accord d'interface. Les 184 autres fichiers ne contiennent que de l'ASCII, lisible dans les deux encodages. Aucun fichier n'a de BOM ni de fins de ligne CRLF.

## 2. Comment lire le rapprochement avec la vérité terrain

Le script retrouve les anomalies à partir de `landing/` seul, puis les compare à `_truth/anomalies.csv`. Résultat : 10 266 lignes attendues, 10 263 retrouvées, 3 non retrouvées, 4 trouvées en plus sans explication. Les écarts qui ne sont pas des erreurs :

| Colonne du rapprochement | Pourquoi l'écart existe |
|---|---|
| Lignes de la vérité plus nombreuses que les lignes distinctes attendues (`beta_version` : 4 067 contre 3 882) | La vérité écrit une ligne par fichier et par version. Une ligne présente en `v01` et en `v02` avec le même contenu compte une fois. |
| Autre apparition du même enregistrement (`quay_move_without_call` T4 : 280) | Un mouvement planifié revient dans les fichiers des jours suivants avec le même identifiant. La vérité ne nomme que le fichier de la ligne finale. |
| Mouvement corrigé ensuite par Alpha (`bad_check_digit` T1 : 625, T2 : 441) | La vérité classe ces lignes sous `alpha_correction` (le TOS les corrige plus tard), pas sous `bad_check_digit`. Elles ont pourtant bien un chiffre de contrôle faux dans le fichier d'origine. |
| Fichier `v01` ou `v02` | Le jumeau `v02` d'un dépôt refusé (T1, 21 octobre) ou rectifié (T4, 8 octobre et 12 novembre) a le même contenu et la vérité cite la `v02`. Le rapprochement ignore le suffixe de version. |

La définition de `quay_move_without_call` repose sur NAVIRE comme origine ou destination, avec `NUM_ESCALE` vide. Elle retrouve aussi les 23 mouvements de restow (code 60) que la vérité compte, ce qu'un critère sur le code de mouvement manquait.

## 3. Les 7 écarts restants, tous sur l'heure ambiguë du 25 octobre

Alpha écrit l'heure locale sans offset. La tranche 2 h - 3 h existe deux fois ce jour-là, et rien dans la ligne n'indique laquelle des deux occurrences est écrite. Seul un mouvement dont la fin est écrite avant le début trahit un passage d'une occurrence à l'autre.

- **3 mouvements non retrouvés sur T2** (`1080890`, `1080891`, `1080892`). Ils commencent vers 2 h 02 pendant la première occurrence et finissent entre 2 h 12 et 2 h 16 pendant la seconde. Écrits en heure locale, la fin semble postérieure au début : le texte ne les distingue pas d'un mouvement normal de quelques minutes. Aucune règle fondée sur le texte seul ne peut les retrouver sans fausser les autres. Seule une heure avec offset les distinguerait. C'est une limite des données à documenter, pas un défaut du script ; le traitement de cette tranche relève de l'ADR 002.
- **4 mouvements trouvés en plus** (T1 `1115555`, `1115569` ; T2 `1080046`, `1080889`). Début vers 2 h 5x, fin vers 2 h 0x : la fin est écrite avant le début, donc ils passent d'une occurrence à l'autre. Ils ne figurent pas dans la vérité, car le générateur n'y inscrit que les mouvements qu'il a tirés exprès pour cette anomalie (`feeds.py`, balise `ambiguous_hour`). Hypothèse à ce stade : ce sont des mouvements ordinaires du flux qui tombent sur la tranche sans avoir été tirés pour l'anomalie. Je ne l'ai pas vérifié mouvement par mouvement.

Conséquence pour la suite : la règle « fin avant début » donne une borne basse du nombre de mouvements à cheval, pas leur compte exact. Dans la tranche, T1 compte 310 mouvements (30 avec la fin avant le début) et T2 187 (27). Sur les 25 heures du 25 octobre, 7 arrêts de T1 et 3 de T2 couvrent toute la tranche, ce qui sert de repère pour l'ADR 002.

## 4. Points à retenir pour les stories suivantes

- Story 7 (chargement) : lire les fichiers Gamma en Windows-1252, le séparateur `;` et les fichiers Alpha avec la colonne `seal_number` présente seulement à partir du 27 octobre (T2) et du 16 novembre (T1) : le `COPY INTO` doit tolérer un en-tête qui change.
- Story 8 (contrôles de complétude) : le script ne rejette rien. Il mesure les manifestes et les retards, et ces mesures peuvent servir de valeurs de référence aux contrôles.
- Silver : les identifiants source ne sont pas uniques dans une couche reçue. Le dédoublonnage et la fenêtre de retraitement sont des choix à prendre (zone rouge) avec ces chiffres en main : `move_id + move_status` est presque unique pour T1 et T2 mais pas tout à fait.
