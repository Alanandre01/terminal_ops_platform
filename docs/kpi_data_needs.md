# Besoins en données des KPI

Données que les sources doivent fournir pour calculer les cinq KPI du projet. Ce document sert à écrire la spécification du générateur (`generator/SPEC.md`). Les définitions complètes des KPI iront dans `docs/kpi_specs.md`.

Sauf mention contraire, "les 3 TOS" veut dire que chaque TOS fournit le champ dans son propre format. Le "jour" est la journée d'exploitation définie par l'ADR 002.

## Vue d'ensemble

| KPI | Grain | Unité | Sources |
|-----|-------|-------|---------|
| Mouvements par jour | Terminal, jour, catégorie | Nombre de mouvements | Mouvements |
| Productivité brute des portiques | Portique, escale | Mouvements par heure | Mouvements, escales |
| Durée à quai | Escale | Heures | Escales |
| Occupation du parc | Terminal, jour | % de la capacité en TEU | Stock initial, mouvements, contrôle du parc, configuration |
| Disponibilité des engins | Terminal, type d'engin, jour | % du temps calendaire | Liste des engins, arrêts |

## 1. Mouvements par jour

Nombre de mouvements terminés, pour chacune des six catégories : `LOAD`, `DISCHARGE`, `RESTOW`, `YARD_SHIFT`, `GATE_IN`, `GATE_OUT`. Un total quai additionne `LOAD`, `DISCHARGE` et `RESTOW`.

| Entité | Champ | Unité ou valeurs | Fourni par |
|--------|-------|------------------|------------|
| Move | Identifiant source | Stable d'un fichier à l'autre | 3 TOS |
| Move | Code de mouvement | Code propre au TOS | 3 TOS |
| Move | Signal de restow | Sixième code dans Alpha et Gamma, champ booléen dans Beta | 3 TOS |
| Move | Statut | Planifié, en cours, terminé, annulé | 3 TOS |
| Move | Début, fin | Horodatage | 3 TOS |
| Terminal | Identifiant | T1 à T4 | Chemin du fichier |

Règles :

- Un restow donne deux lignes, une par levage : le déchargement puis le rechargement sur la même escale. Les déplacements à bord du navire ne sont pas simulés.
- Un fichier contient une ligne par mouvement, avec son statut en fin de journée. Un mouvement non terminé revient dans le fichier suivant avec le même identifiant et son nouveau statut.
- Un mouvement planifié n'a ni début ni fin. Un mouvement en cours a un début sans fin.

## 2. Productivité brute des portiques

Mouvements de quai terminés d'un portique sur une escale, divisés par le temps entre le début du premier et la fin du dernier. Les pauses sont incluses.

| Entité | Champ | Unité ou valeurs | Fourni par |
|--------|-------|------------------|------------|
| Move | Champs du KPI 1 | - | 3 TOS |
| Move | Engin | Code de l'engin dans le TOS | 3 TOS |
| Move | Numéro d'escale | Vide pour les mouvements de parc et de porte | 3 TOS |
| CHE | Type | Portique de quai ou cavalier | 3 TOS |

Règles :

- Un portique lève un seul conteneur à la fois. Les levages doubles (twin-lift) existent dans les vrais terminaux ; leur absence est une simplification voulue.
- Les sources ne signalent ni pause ni attente. La productivité nette est hors périmètre.
- Un mouvement de quai sans escale (anomalie prévue dans Gamma) ne peut pas entrer dans ce KPI tant qu'il n'est pas rattaché. Il reste compté dans le KPI 1.

## 3. Durée à quai

Départ moins accostage, par escale.

| Entité | Champ | Unité ou valeurs | Fourni par |
|--------|-------|------------------|------------|
| Vessel Call | Numéro d'escale du TOS | Texte | 3 TOS |
| Vessel Call | Numéro IMO, nom du navire, voyage | Texte | 3 TOS |
| Vessel Call | ETA, ATA | Horodatage | 3 TOS |
| Vessel Call | Accostage et départ réels | Horodatage | 3 TOS |

Règles :

- Une escale apparaît dans le fichier de chaque jour tant que le navire n'est pas parti. Les heures pas encore connues sont vides.
- Sans départ réel, la durée n'est pas calculée.

## 4. Occupation du parc

TEU en parc en fin de journée, divisés par la capacité du terminal en TEU.

| Entité | Champ | Unité ou valeurs | Fourni par |
|--------|-------|------------------|------------|
| Move | Champs du KPI 1 | - | 3 TOS |
| Move | Origine, destination | Navire, parc ou porte | 3 TOS |
| Container | Numéro | ISO 6346, dans le format du TOS | 3 TOS |
| Container | Code taille-type | ISO 6346 | 3 TOS, sur chaque mouvement |
| Stock initial | Numéro, code taille-type | Une ligne par conteneur en parc au début du 1er octobre 2026 | 3 TOS, une seule fois |
| Contrôle du parc | Conteneurs et TEU en parc | Une ligne par jour, en fin de journée | 3 TOS |
| Terminal | Capacité | TEU, valeur fixe | `cfg_terminals` |

Règles :

- Le stock du jour est le stock de la veille, plus les entrées, moins les sorties. Le contrôle du parc ne sert pas au calcul : il révèle une dérive, par exemple après une journée manquante.
- Un 20 pieds compte 1 TEU, un 40 pieds 2 TEU, un 45 pieds 2,25 TEU. Les données contiennent les trois longueurs, et le contrôle du parc suit la même règle.
- L'origine et la destination donnent le sens de chaque ligne de restow, que le code seul n'indique pas dans Alpha et Gamma.

## 5. Disponibilité des engins

1 moins le temps en panne divisé par le temps calendaire, par type d'engin.

| Entité | Champ | Unité ou valeurs | Fourni par |
|--------|-------|------------------|------------|
| CHE | Code, type, statut en fin de journée | Portique de quai ou cavalier | 3 TOS, liste complète chaque jour |
| Arrêt | Identifiant source, engin | - | 3 TOS |
| Arrêt | Type | Panne ou maintenance planifiée | 3 TOS |
| Arrêt | Début, fin, motif | Horodatage, texte | 3 TOS |

Règles :

- Seules les pannes réduisent la disponibilité. La maintenance est fournie pour expliquer un écart avec l'ancien reporting.
- La liste quotidienne contient tous les engins, même sans arrêt : un engin jamais en panne compte pour 100 %.
- Un arrêt encore ouvert a une fin vide et revient dans le fichier suivant. Deux arrêts du même engin peuvent se chevaucher ; leur temps commun ne compte qu'une fois.

## Configuration par terminal

Ces valeurs vont dans le seed `cfg_terminals`, pas dans les fichiers des TOS.

| Terminal | Shifts (début, heure locale) | Fuseau | Capacité en TEU |
|----------|------------------------------|--------|-----------------|
| T1, T2 | 6 h, 14 h, 22 h | Europe/Paris | À fixer dans la spec |
| T3 | 7 h, 19 h | Europe/Paris | À fixer dans la spec |
| T4 | 5 h, 13 h, 21 h | Europe/Paris | À fixer dans la spec |

Le shift d'un mouvement se déduit de son heure.

## Ce que le générateur doit ajouter

| Donnée | Fréquence |
|--------|-----------|
| Sixième code ou champ de restow, statut, début et fin, origine et destination, code taille-type | Dans le fichier des mouvements |
| Fichier des escales | Chaque jour |
| Liste des engins et fichier des arrêts | Chaque jour |
| Contrôle du parc | Chaque jour |
| Stock initial | Une fois |

Hors anomalies injectées, les données doivent rester cohérentes entre elles :

- un conteneur ne sort du parc que s'il y est ;
- les mouvements de quai d'une escale ont lieu entre l'accostage et le départ ;
- un engin en arrêt ne fait aucun mouvement ;
- le stock ne dépasse pas la capacité ;
- certaines escales sont déjà à quai le 1er octobre, et d'autres pas encore parties le 30 novembre.

## Extraits de l'ancien reporting

La comparaison se fait par terminal, jour et KPI. Pour chaque valeur, l'extrait donne aussi le numérateur et le dénominateur, sinon un écart ne peut pas être expliqué.

| KPI | Une ligne par | Colonnes |
|-----|---------------|----------|
| Mouvements par jour | Terminal, jour, catégorie | Nombre de mouvements |
| Productivité brute | Portique, escale | Jour, mouvements, heures, productivité |
| Durée à quai | Escale | Jour, accostage, départ, durée en heures |
| Occupation du parc | Terminal, jour | TEU en parc, capacité, taux |
| Disponibilité des engins | Terminal, type d'engin, jour | Heures de panne, heures calendaires, taux |

Les escales y portent le numéro d'escale du TOS. Les règles de calcul de l'ancien reporting ne sont pas décrites ici : les retrouver est le but du shadow run.

L'ordre des versions d'un même enregistrement et la forme du fichier rectificatif de Gamma sont fixés dans `docs/interface_agreement.md`.

## Points à trancher plus tard

| Point | Où |
|-------|----|
| Forme des corrections à l'intérieur d'un fichier (ligne annulée dans Alpha, numéro de version dans Beta) | `generator/SPEC.md`, Sprint 1 |
| Capacité de chaque terminal et niveau du stock initial | `generator/SPEC.md`, Sprint 1 |
| Affectation des engins, utile à leur historisation | `generator/SPEC.md`, Sprint 1 |
| Conteneur en restow : compté ou non dans le stock du parc entre ses deux levages | `docs/kpi_specs.md`, Sprint 4 |
