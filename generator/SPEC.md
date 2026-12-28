# Spécification du générateur de sources

Version 1, 18 décembre 2026, relue le même jour. Issue n° 7.

Ce document dit tout ce que le générateur doit produire, pour qu'il soit écrit sans rien deviner. Il complète trois documents qu'il ne répète pas :

| Document | Ce qu'il fixe |
|----------|---------------|
| `docs/kpi_data_needs.md` | Contenu attendu de chaque flux et règles de cohérence |
| `docs/interface_agreement.md` | Emplacement, nom, format, manifeste, versions et délais des dépôts |
| ADR 002 et 003 | Journée d'exploitation, fuseaux horaires, identifiants |

Les sources sont simulées : seuls les ports et les référentiels (codes taille-type ISO 6346, chiffres de contrôle ISO 6346 et IMO) sont réels.

## 1. Périmètre et exécution

| Paramètre | Valeur |
|-----------|--------|
| Journées | Du 1er octobre au 30 novembre 2026 inclus, soit 61 journées d'exploitation |
| Terminaux | T1 Le Havre et T2 Fos-sur-Mer (Alpha), T3 Dunkerque (Beta), T4 Montoir-de-Bretagne (Gamma) |
| Sorties | `generator/output/landing/` (même arborescence que `landing/` dans S3) et `generator/output/legacy/` |
| Vérité terrain | `generator/output/_truth/` : liste des anomalies injectées et stock calculé par jour, jamais déposés dans S3 |
| Commande | `python generator/generate.py --start 2026-10-01 --days 61 --seed 42` |

Le dépôt dans S3 n'est pas fait par le générateur : il arrive avec le chargement (story 7).

### Déterminisme

Deux exécutions avec le même `--seed` donnent des fichiers aux sommes SHA-256 identiques. Pour cela :

- un seul générateur aléatoire, initialisé par `--seed`, puis dérivé par terminal et par flux dans un ordre fixe ;
- aucune lecture de l'heure réelle : `deposited_at_utc` est simulé (section 7) ;
- ordre des lignes, ordre des clés JSON, format des nombres et fins de ligne (LF) fixés ;
- les dates et taux des anomalies (section 8) ne dépendent pas du `--seed` : seules les lignes touchées en dépendent.

## 2. Volumes

### Mouvements

Moyenne visée par terminal, pour un jour du lundi au samedi, toutes catégories. Ce sont des mouvements distincts : un mouvement qui revient dans le fichier suivant (section 3) ne compte qu'une fois. Les fichiers ont donc environ 10 à 15 % de lignes en plus.

| Terminal | Mouvements par jour |
|----------|---------------------|
| T1 | 5 000 |
| T2 | 3 500 |
| T3 | 3 000 |
| T4 | 2 000 |

- Écart de plus ou moins 15 % d'un jour à l'autre, dimanche à -30 %.
- Le 25 octobre dure 25 heures : le volume visé est multiplié par 25/24.
- Environ 790 000 mouvements sur les 61 jours (9 dimanches à -30 % : facteur moyen de 0,956).

Répartition par catégorie, en part des lignes :

| Catégorie | Part |
|-----------|------|
| `LOAD` | 22 % |
| `DISCHARGE` | 22 % |
| `RESTOW` | 2 % : deux lignes par conteneur, soit environ un conteneur en restow pour 100 lignes |
| `YARD_SHIFT` | 20 % |
| `GATE_IN` | 17 % |
| `GATE_OUT` | 17 % |

Les mouvements de quai découlent des escales ; la taille des escales est tirée pour approcher la part visée. Les mouvements de porte ont lieu de 5 h à 23 h, heure de Paris ; ceux de quai et de parc, à toute heure.

### Escales

| Terminal | Escales accostées par jour | Mouvements de quai par escale : moyenne (bornes) |
|----------|----------------------------|--------------------------------------------------|
| T1 | 2 à 3 | 900 (300 à 2 500) |
| T2 | 2 à 3 | 650 (200 à 1 800) |
| T3 | 2 | 700 (200 à 1 500) |
| T4 | 1 à 2 | 600 (150 à 1 000) |

La taille suit une distribution asymétrique : beaucoup de petites escales, quelques grosses. Contrôle pour T1 : 2,5 escales x 900 mouvements, soit environ 2 300 mouvements de quai par jour (46 % de 5 000).

| Terminal | Portiques par escale | Escales à quai en même temps, au plus | Escales à quai le 1er octobre à 0 h |
|----------|----------------------|---------------------------------------|-------------------------------------|
| T1 | 2 à 4 | 3 | 2 à 3 |
| T2 | 2 à 3 | 3 | 2 |
| T3 | 1 à 3 | 2 | 2 |
| T4 | 1 à 2 | 2 | 1 |

- Affectation des portiques : une escale reçoit le nombre de portiques tiré, plafonné par les portiques libres et hors arrêt, avec au moins un. Un portique ne passe à une autre escale qu'une fois libéré.
- Productivité brute de 22 à 30 mouvements par heure et par portique.
- Durée à quai : temps de travail (mouvements divisés par le nombre de portiques et par la productivité), plus 2 à 6 heures d'amarrage, de saisissage et d'attente. Au moins 10 heures, au plus 48 heures. Si une escale dépasse 48 heures, le générateur ajoute un portique s'il en reste un de libre, sinon il réduit la taille de l'escale.
- Capacité au plus fort : T4 traite 2 escales x 2 portiques x 25 mouvements par heure x 24 heures = 2 400 mouvements par jour, pour une cible de 920 ; T3 en traite 3 600 pour 1 380.
- Le 30 novembre à minuit, 1 à 2 escales par terminal ne sont pas encore parties.
- Une escale apparaît dans les fichiers 3 jours avant son ETA. L'ETA ne change jamais.

### Engins

| Terminal | Portiques | Cavaliers |
|----------|-----------|-----------|
| T1 | 10 | 40 (39 à partir du 2 novembre) |
| T2 | 8 | 30 (31 à partir du 2 novembre) |
| T3 | 6 (7 à partir du 19 octobre) | 24 |
| T4 | 4 | 16 (15 à partir du 20 novembre) |

| Arrêt | Fréquence | Durée |
|-------|-----------|-------|
| Panne | Environ une par engin tous les 5 jours | 2 à 12 heures |
| Maintenance planifiée | Une par engin et par mois | 4 à 8 heures |

Disponibilité attendue : environ 94 %. Deux arrêts du même engin peuvent se chevaucher.

## 3. Règles de simulation

### Contenu d'un fichier quotidien

| Flux | Lignes du fichier de la journée J |
|------|-----------------------------------|
| `moves` | Chaque mouvement créé ou modifié pendant J, avec son statut à la fin de J, plus chaque mouvement encore ni terminé ni annulé, même s'il n'a pas changé. Un tel mouvement revient donc dans chaque fichier quotidien, avec le même identifiant, jusqu'à son statut final |
| `vessel_calls` | Chaque escale dont l'ETA tombe dans les 3 jours suivants, à quai pendant J, ou partie pendant J. Les heures pas encore connues sont vides |
| `equipment` | Tous les engins du terminal, avec leur statut à la fin de J |
| `downtimes` | Chaque arrêt commencé, terminé ou en cours pendant J. Un arrêt encore ouvert a une fin vide et revient le lendemain |
| `yard_check` | Une ligne : conteneurs et TEU en parc à la fin de J |
| `initial_stock` | Une fois, avec la journée du 1er octobre : conteneurs en parc le 1er octobre à 0 h |

### Cycle de vie d'un mouvement

| Statut | Début | Fin | Quand |
|--------|-------|-----|-------|
| Planifié | Vide | Vide | Mouvement de quai créé à l'arrivée du navire (ATA), pas encore commencé |
| En cours | Rempli | Vide | Commencé, pas fini à minuit |
| Terminé | Rempli | Rempli | Cas normal |
| Annulé | Selon l'avancement | Vide | 1 % des mouvements planifiés, plus les corrections d'Alpha (section 6) |

Les mouvements de parc et de porte sont créés au moment où ils commencent.

### Restow

Un restow donne deux lignes, avec chacune son identifiant : le déchargement (du navire vers le parc), puis le rechargement (du parc vers le même navire, même escale). Dans Alpha et Gamma, les deux lignes ont le même code ; le sens se lit dans l'origine et la destination. Dans Beta, ce sont une ligne `DS` puis une ligne `LD`, avec `restow: true`.

### Conteneurs

| Paramètre | Valeur |
|-----------|--------|
| Préfixes (fictifs) | `OSTU` 40 %, `NRVU` 15 %, `QLNU` 15 %, `KZRU` 15 %, `ZPHU` 15 % |
| Numéro de série | 6 chiffres. Les séries dont le chiffre de contrôle vaudrait 10 ne sont pas utilisées, comme le recommande la norme |
| Chiffre de contrôle | ISO 6346, toujours juste hors anomalie (section 8) |
| Unicité | Un conteneur n'est que sur un terminal à la fois |

Les cinq préfixes ont été cherchés dans le registre BIC (recherche publique par code sur bic-code.org) le 18 décembre 2026 : aucun n'y figure.

Codes taille-type et leur part :

| Code | Longueur | TEU | Part |
|------|----------|-----|------|
| `22G1` | 20 pieds | 1 | 35 % |
| `22R1` | 20 pieds | 1 | 5 % |
| `42G1` | 40 pieds | 2 | 15 % |
| `45G1` | 40 pieds (high cube) | 2 | 35 % |
| `45R1` | 40 pieds (high cube) | 2 | 5 % |
| `L5G1` | 45 pieds | 2,25 | 5 % |

Soit environ 1,6 TEU par conteneur. Attention : `45G1` est un 40 pieds ; un 45 pieds a un code qui commence par `L`.

Poids brut entre 2 et 30 tonnes, exprimé dans l'unité du TOS (section 5).

### Navires

Noms fictifs, numéros IMO de 7 chiffres entre 1 000 000 et 1 999 999 avec un chiffre de contrôle juste. Cette plage est hors de la numérotation historique, qui commence à 5 ; elle n'a pas été vérifiée dans la base GISIS de l'OMI.

### Parc

| Terminal | Capacité (TEU) | Stock initial (environ 65 %) |
|----------|----------------|------------------------------|
| T1 | 24 000 | 15 600 TEU |
| T2 | 18 000 | 11 700 TEU |
| T3 | 15 000 | 9 750 TEU |
| T4 | 9 000 | 5 850 TEU |

- L'occupation reste entre 55 et 85 %, sauf une exception voulue : T4 monte vers 88 % autour du 15 novembre, pour que le KPI montre un pic. La spec ne fixe aucun seuil d'alerte de capacité ; s'il en faut un, il se décidera avec les KPI (Sprint 4).
- Le générateur ne dépasse jamais 95 % : au-delà, il retarde les entrées.
- La capacité va dans le seed `cfg_terminals`, jamais dans les fichiers des TOS.
- Un conteneur en restow est physiquement dans le parc entre ses deux levages : le contrôle du parc le compte. Son traitement dans le KPI se décidera dans `docs/kpi_specs.md`.

### Cohérence

Hors anomalies injectées, les cinq règles de `docs/kpi_data_needs.md` sont tenues :

1. Un conteneur ne sort du parc que s'il y est.
2. Les mouvements de quai d'une escale ont lieu entre l'accostage et le départ.
3. Un engin en arrêt ne fait aucun mouvement.
4. Le stock ne dépasse pas la capacité.
5. Des escales sont déjà à quai le 1er octobre, d'autres pas encore parties le 30 novembre.

S'y ajoutent : un portique ne travaille que sur une escale à la fois ; le contrôle du parc est égal au stock de la veille, plus les entrées, moins les sorties.

### Historique des engins

| Date | Terminal | Événement |
|------|----------|-----------|
| 19 octobre | T3 | Mise en service du portique `STS-7` |
| 29 octobre | T3 | Le cavalier `SC-05` change de modèle après une remise à neuf (`SCR-4` devient `SCR-4E`) |
| 2 novembre | T1, T2 | Le cavalier `SC27` quitte T1 (dernier jour dans la liste : 1er novembre) et arrive à T2 sous le code `SC41` |
| 20 novembre | T4 | Le cavalier `CAVALIER_16` est retiré : il n'est plus dans la liste |

Les modèles sont des codes fictifs (`QCX-65` pour un portique, `SCR-4` pour un cavalier).

## 4. Codes par TOS

### Mouvements

| Catégorie | Alpha | Beta | Gamma |
|-----------|-------|------|-------|
| `LOAD` | `LOAD` | `LD` | `20` |
| `DISCHARGE` | `DSCH` | `DS` | `10` |
| `RESTOW` | `RSTW` | `DS` ou `LD`, avec `restow: true` | `60` |
| `YARD_SHIFT` | `YARD` | `SH` | `30` |
| `GATE_IN` | `RECV` | `GI` | `40` |
| `GATE_OUT` | `DLVR` | `GO` | `50` |

Ces catégories sont les noms internes du générateur. Dans la Silver, `YARD_SHIFT` devient `YARD_MOVE`, `GATE_IN` devient `RECEIVAL` et `GATE_OUT` devient `DELIVERY` (`docs/semantic_dictionary.md`).

### Statuts des mouvements

| Statut | Alpha | Beta | Gamma |
|--------|-------|------|-------|
| Planifié | `PLANNED` | `PLN` | `PLANIFIÉ` |
| En cours | `IN_PROGRESS` | `WIP` | `EN COURS` |
| Terminé | `DONE` | `CMP` | `TERMINÉ` |
| Annulé | `CANCELLED` | `CNL` | `ANNULÉ` |

### Origine et destination

| Lieu | Alpha | Beta | Gamma |
|------|-------|------|-------|
| Navire | `VESSEL` | `VSL` | `NAVIRE` |
| Parc | `YARD` | `YRD` | `PARC` |
| Porte | `GATE` | `GTE` | `PORTE` |

### Engins

| | Alpha | Beta | Gamma |
|---|-------|------|-------|
| Type portique | `QC` | `STS` | `PORTIQUE` |
| Type cavalier | `SC` | `SC` | `CAVALIER` |
| Codes | T1 : `QC01` à `QC10`, `SC01` à `SC40`. T2 : `QC01` à `QC08`, `SC01` à `SC30`, puis `SC41` à partir du 2 novembre | `STS-1` à `STS-7`, `SC-01` à `SC-24` | `GRUE_A` à `GRUE_D`, `CAVALIER_01` à `CAVALIER_16` |
| Statut disponible | `AVAILABLE` | `OK` | `DISPONIBLE` |
| Statut en panne | `DOWN` | `KO` | `EN PANNE` |
| Statut en maintenance | `MAINT` | `PM` | `EN MAINTENANCE` |
| Type d'arrêt panne | `BRK` | `FAILURE` | `PANNE` |
| Type d'arrêt maintenance | `PM` | `PLANNED` | `MAINTENANCE` |

Les codes de T1 et de T2 se chevauchent volontairement, comme les identifiants de mouvements : `che_id` contient le terminal (ADR 003).

Pour un engin à la fois en panne et en maintenance à minuit, le statut est celui de la panne.

### Motifs d'arrêt

Texte libre, tiré de cette liste :

| Cause | Alpha et Beta | Gamma |
|-------|---------------|-------|
| Hydraulique | `Hydraulic failure` | `Défaut hydraulique` |
| Spreader | `Spreader fault` | `Défaut spreader` |
| Câble de levage (portiques) | `Hoist rope damage` | `Câble de levage endommagé` |
| Électrique | `Electrical fault` | `Panne électrique` |
| Freins | `Brake failure` | `Défaut de freinage` |
| Pneus (cavaliers) | `Tyre damage` | `Pneu endommagé` |
| Logiciel | `Control software error` | `Erreur logiciel de commande` |
| Autre | `Other` | `Autre` |
| Maintenance planifiée | `Scheduled maintenance` | `Entretien programmé` |

### Identifiants

| Identifiant | Alpha | Beta | Gamma |
|-------------|-------|------|-------|
| Mouvement | Entier à partir de `1000001`, compteur propre à chaque terminal : T1 et T2 ont les mêmes numéros | Texte de 9 chiffres avec zéros de tête (`000123456`) | Entier à partir de `500001` |
| Escale | `C` + année sur 2 chiffres + 5 chiffres (`C2600412`) | `VC-` + 6 chiffres (`VC-000412`) | `ESC` + année + `/` + 4 chiffres (`ESC2026/0412`) |
| Arrêt | `D` + 6 chiffres (`D000123`) | `DT-` + 6 chiffres | Entier à partir de `9001` |

Règles de l'ADR 003 : un identifiant est stable d'un fichier à l'autre et n'est jamais réutilisé. Les zéros de tête de Beta testent la règle "identifiant haché tel que reçu, en texte".

## 5. Colonnes

L'ordre des colonnes est celui des tableaux. Le terminal n'est dans aucun fichier : il se lit dans le chemin. Les formats d'horodatage et de valeur absente sont ceux de l'accord d'interface (section 4).

| | Alpha | Beta | Gamma |
|---|-------|------|-------|
| Horodatage | `AAAA-MM-JJ HH:MM:SS`, heure de Paris sans offset | `AAAA-MM-JJTHH:MM:SSZ` | Epoch en millisecondes |
| Date seule | `AAAA-MM-JJ` | `AAAA-MM-JJ` | `JJ/MM/AAAA` |
| Poids | kg, entier | tonnes, 3 décimales | livres, entier |
| Numéro de conteneur | `OSTU1234563` | `OSTU 123456-3` | `ostu1234563` ; 5 % avec des espaces (`ostu 123456 3`) |

Les minuscules et les espaces de Gamma sont son format normal, pas une anomalie : ils ne figurent pas dans `_truth/anomalies.csv`, et la mise en forme se fait en staging. Le profilage les retrouve par leurs motifs de format.

### 5.1 Alpha (T1, T2) - CSV, séparateur `,`, UTF-8

`moves`

| # | Colonne | Contenu |
|---|---------|---------|
| 1 | `move_id` | Identifiant du mouvement |
| 2 | `move_code` | Code de mouvement |
| 3 | `move_status` | Statut |
| 4 | `container_no` | Numéro de conteneur |
| 5 | `iso_type` | Code taille-type |
| 6 | `weight_kg` | Poids brut |
| 7 | `from_loc` | Origine |
| 8 | `to_loc` | Destination |
| 9 | `che_code` | Engin : le portique pour un mouvement de quai, le cavalier sinon |
| 10 | `call_no` | Numéro d'escale, vide hors quai |
| 11 | `start_time` | Début |
| 12 | `end_time` | Fin |
| 13 | `corrected_from_id` | Identifiant de la ligne corrigée, vide sinon (section 6) |
| 14 | `seal_number` | Numéro de scellé. Seulement à partir du 27 octobre (T2) et du 16 novembre (T1), sans préavis (section 8) |

`vessel_calls`

| # | Colonne | Contenu |
|---|---------|---------|
| 1 | `call_no` | Numéro d'escale |
| 2 | `vessel_imo` | Numéro IMO |
| 3 | `vessel_name` | Nom du navire |
| 4 | `voyage` | Numéro de voyage |
| 5 | `eta` | Arrivée prévue |
| 6 | `ata` | Arrivée réelle au port |
| 7 | `berthed_at` | Accostage réel |
| 8 | `departed_at` | Départ réel |

`equipment`

| # | Colonne | Contenu |
|---|---------|---------|
| 1 | `che_code` | Code de l'engin |
| 2 | `che_type` | Type |
| 3 | `model` | Modèle |
| 4 | `in_service_since` | Date de mise en service |
| 5 | `status` | Statut à la fin de la journée |

`downtimes`

| # | Colonne | Contenu |
|---|---------|---------|
| 1 | `downtime_id` | Identifiant de l'arrêt |
| 2 | `che_code` | Engin |
| 3 | `downtime_type` | Panne ou maintenance |
| 4 | `start_time` | Début |
| 5 | `end_time` | Fin, vide si l'arrêt est encore ouvert |
| 6 | `reason` | Motif |

`yard_check`

| # | Colonne | Contenu |
|---|---------|---------|
| 1 | `check_date` | Journée contrôlée |
| 2 | `container_count` | Conteneurs en parc à la fin de la journée |
| 3 | `teu_count` | TEU en parc, 2 décimales |

`initial_stock`

| # | Colonne | Contenu |
|---|---------|---------|
| 1 | `container_no` | Numéro de conteneur |
| 2 | `iso_type` | Code taille-type |
| 3 | `weight_kg` | Poids brut |
| 4 | `in_yard_since` | Entrée en parc |

### 5.2 Beta (T3) - JSON lines, UTF-8

Un objet par ligne, clés dans l'ordre ci-dessous. Une valeur absente vaut `null` ; la clé est toujours présente.

`moves`

```json
{"event_id": "000123456", "version": 1, "type": "DS", "restow": false, "status": "CMP", "container": {"number": "OSTU 123456-3", "iso": "45G1", "weight_t": 24.180}, "route": {"from": "VSL", "to": "YRD"}, "equipment": "STS-3", "visit_id": "VC-000412", "started_at": "2026-10-05T08:12:44Z", "completed_at": "2026-10-05T08:14:31Z"}
```

`vessel_calls`

```json
{"visit_id": "VC-000412", "version": 1, "vessel": {"imo": "1234567", "name": "NORDIC ALDER", "voyage": "042N"}, "eta": "2026-10-05T04:00:00Z", "ata": "2026-10-05T03:40:00Z", "berthed_at": "2026-10-05T06:05:00Z", "departed_at": null}
```

`equipment`

```json
{"equipment_id": "SC-05", "kind": "SC", "model": "SCR-4", "in_service_since": "2019-03-01", "state": "OK"}
```

`downtimes`

```json
{"downtime_id": "DT-000123", "equipment_id": "STS-2", "category": "FAILURE", "from": "2026-10-05T20:00:00Z", "to": null, "cause": "Spreader fault"}
```

`yard_check`

```json
{"as_of": "2026-10-05T22:00:00Z", "boxes": 6012, "teu": 9711.25}
```

`as_of` est la fin de la journée d'exploitation, en UTC.

`initial_stock`

```json
{"container": {"number": "OSTU 123456-3", "iso": "22G1", "weight_t": 11.500}, "in_yard_since": "2026-09-27T14:02:00Z"}
```

### 5.3 Gamma (T4) - CSV, séparateur `;`, Windows-1252

`moves`

| # | Colonne | Contenu |
|---|---------|---------|
| 1 | `NUM_MVT` | Identifiant du mouvement |
| 2 | `CODE_MVT` | Code de mouvement |
| 3 | `STATUT` | Statut |
| 4 | `NUM_CONTENEUR` | Numéro de conteneur |
| 5 | `TYPE_ISO` | Code taille-type |
| 6 | `POIDS_LB` | Poids brut |
| 7 | `ORIGINE` | Origine |
| 8 | `DESTINATION` | Destination |
| 9 | `ENGIN` | Engin : le portique pour un mouvement de quai, le cavalier sinon |
| 10 | `NUM_ESCALE` | Numéro d'escale, vide hors quai |
| 11 | `DEBUT_MS` | Début |
| 12 | `FIN_MS` | Fin |

`vessel_calls`

| # | Colonne | Contenu |
|---|---------|---------|
| 1 | `NUM_ESCALE` | Numéro d'escale |
| 2 | `IMO` | Numéro IMO |
| 3 | `NOM_NAVIRE` | Nom du navire |
| 4 | `VOYAGE` | Numéro de voyage |
| 5 | `ETA_MS` | Arrivée prévue |
| 6 | `ATA_MS` | Arrivée réelle au port |
| 7 | `ACCOSTAGE_MS` | Accostage réel |
| 8 | `DEPART_MS` | Départ réel |

`equipment`

| # | Colonne | Contenu |
|---|---------|---------|
| 1 | `CODE_ENGIN` | Code de l'engin |
| 2 | `TYPE_ENGIN` | Type |
| 3 | `MODELE` | Modèle |
| 4 | `MISE_EN_SERVICE` | Date de mise en service |
| 5 | `STATUT` | Statut à la fin de la journée |

`downtimes`

| # | Colonne | Contenu |
|---|---------|---------|
| 1 | `NUM_ARRET` | Identifiant de l'arrêt |
| 2 | `CODE_ENGIN` | Engin |
| 3 | `TYPE_ARRET` | Panne ou maintenance |
| 4 | `DEBUT_MS` | Début |
| 5 | `FIN_MS` | Fin, vide si l'arrêt est encore ouvert |
| 6 | `MOTIF` | Motif |

`yard_check`

| # | Colonne | Contenu |
|---|---------|---------|
| 1 | `DATE_CONTROLE` | Journée contrôlée |
| 2 | `NB_CONTENEURS` | Conteneurs en parc à la fin de la journée |
| 3 | `TEU` | TEU en parc, 2 décimales (point décimal) |

`initial_stock`

| # | Colonne | Contenu |
|---|---------|---------|
| 1 | `NUM_CONTENEUR` | Numéro de conteneur |
| 2 | `TYPE_ISO` | Code taille-type |
| 3 | `POIDS_LB` | Poids brut |
| 4 | `ENTREE_PARC_MS` | Entrée en parc |

### 5.4 Correspondance avec les besoins des KPI

Chaque champ de `docs/kpi_data_needs.md` et sa colonne dans chaque TOS :

| Entité | Champ | Alpha | Beta | Gamma |
|--------|-------|-------|------|-------|
| Move | Identifiant source | `move_id` | `event_id` | `NUM_MVT` |
| Move | Code de mouvement | `move_code` | `type` | `CODE_MVT` |
| Move | Signal de restow | `move_code` = `RSTW` | `restow` | `CODE_MVT` = `60` |
| Move | Statut | `move_status` | `status` | `STATUT` |
| Move | Début, fin | `start_time`, `end_time` | `started_at`, `completed_at` | `DEBUT_MS`, `FIN_MS` |
| Move | Engin | `che_code` | `equipment` | `ENGIN` |
| Move | Numéro d'escale | `call_no` | `visit_id` | `NUM_ESCALE` |
| Move | Origine, destination | `from_loc`, `to_loc` | `route.from`, `route.to` | `ORIGINE`, `DESTINATION` |
| Container | Numéro | `container_no` | `container.number` | `NUM_CONTENEUR` |
| Container | Code taille-type | `iso_type` | `container.iso` | `TYPE_ISO` |
| Vessel Call | Numéro d'escale | `call_no` | `visit_id` | `NUM_ESCALE` |
| Vessel Call | IMO, nom, voyage | `vessel_imo`, `vessel_name`, `voyage` | `vessel.imo`, `vessel.name`, `vessel.voyage` | `IMO`, `NOM_NAVIRE`, `VOYAGE` |
| Vessel Call | ETA, ATA | `eta`, `ata` | `eta`, `ata` | `ETA_MS`, `ATA_MS` |
| Vessel Call | Accostage, départ réels | `berthed_at`, `departed_at` | `berthed_at`, `departed_at` | `ACCOSTAGE_MS`, `DEPART_MS` |
| Stock initial | Numéro, code taille-type | `container_no`, `iso_type` | `container.number`, `container.iso` | `NUM_CONTENEUR`, `TYPE_ISO` |
| Contrôle du parc | Conteneurs, TEU | `container_count`, `teu_count` | `boxes`, `teu` | `NB_CONTENEURS`, `TEU` |
| CHE | Code, type, statut | `che_code`, `che_type`, `status` | `equipment_id`, `kind`, `state` | `CODE_ENGIN`, `TYPE_ENGIN`, `STATUT` |
| Arrêt | Identifiant, engin | `downtime_id`, `che_code` | `downtime_id`, `equipment_id` | `NUM_ARRET`, `CODE_ENGIN` |
| Arrêt | Type | `downtime_type` | `category` | `TYPE_ARRET` |
| Arrêt | Début, fin, motif | `start_time`, `end_time`, `reason` | `from`, `to`, `cause` | `DEBUT_MS`, `FIN_MS`, `MOTIF` |
| Terminal | Identifiant | Chemin du fichier | Chemin du fichier | Chemin du fichier |
| Terminal | Capacité | `cfg_terminals` | `cfg_terminals` | `cfg_terminals` |

## 6. Corrections dans un fichier normal

Ces corrections ne créent pas de nouvelle version du fichier (accord d'interface, section 6).

### Alpha : ligne annulée et nouvelle ligne

- La ligne fausse revient avec `move_status` = `CANCELLED`. Une nouvelle ligne la remplace, avec un nouvel identifiant et `corrected_from_id` égal à l'identifiant de la ligne fausse.
- Les deux lignes sont dans le fichier du jour où la correction est faite (le jour même ou le lendemain du mouvement).
- Taux : 0,5 % des mouvements terminés. Erreurs corrigées : numéro de conteneur (dont une partie des chiffres de contrôle faux de la section 8) ou engin.
- Une vraie annulation a `corrected_from_id` vide et n'a pas de ligne de remplacement.

### Beta : numéro de version

- `version` commence à 1. Une correction renvoie l'enregistrement complet, avec le même identifiant et `version + 1`.
- Une fois sur deux, la nouvelle version est dans le même fichier que la précédente ; sinon, dans le fichier suivant.
- Taux : 2 % des mouvements en version 2, 0,2 % en version 3 ; 3 % des escales.
- Une correction change un seul champ. Mouvement : numéro de conteneur (40 %), engin (40 %), ou fin décalée de 1 à 20 minutes (20 %), ce qui peut changer la journée de rattachement près de minuit. Escale : départ décalé de 30 minutes à 6 heures, en traversant minuit dans un tiers des cas, pour que la journée de rattachement change.
- Exception à "une ligne par mouvement" (`docs/kpi_data_needs.md`) : un fichier Beta peut contenir plusieurs versions d'un même `event_id`, et des doublons exacts (section 8).
- Engins, arrêts, contrôle du parc et stock initial n'ont pas de version.

## 7. Dépôts

Le manifeste, les noms et les versions suivent l'accord d'interface. `deposited_at_utc` est simulé, et tiré en UTC sur l'intervalle qui correspond aux heures de Paris ci-dessous. Le 25 octobre au matin, l'heure de 2 h à 3 h existe deux fois : le dépôt de la journée du 24 octobre peut y tomber sans ambiguïté, puisque l'heure est tirée en UTC.

| Cas | Heure de dépôt (heure de Paris) |
|-----|---------------------------------|
| Normal | Entre 0 h 30 et 3 h 30 à J+1 |
| Après l'heure limite | Liste fixe ci-dessous |
| Journée en retard | Section 8 |
| Rectificatif ou dépôt refusé | Section 8 |

Dépôts après l'heure limite (4 h), aucun sur une date d'anomalie de la section 8 :

| Terminal | Journée | Dépôt | Effet attendu |
|----------|---------|-------|---------------|
| T2 | 6 octobre | 7 octobre à 5 h 10 | Alerte |
| T4 | 16 octobre | 17 octobre à 9 h 30 | Alerte, puis escalade |
| T1 | 3 novembre | 4 novembre à 4 h 25 | Alerte |
| T3 | 19 novembre | 20 novembre à 7 h 15 | Alerte |
| T2 | 26 novembre | 27 novembre à 6 h 40 | Alerte |

## 8. Anomalies injectées

Les dates sont fixes. Les anomalies vérifiées par les stories 7 et 8 tombent en octobre, dans les 30 journées chargées au Sprint 1.

| Anomalie | Où | Quand, combien | Effet attendu |
|----------|----|----------------|---------------|
| Doublons exacts | T3 (Beta), `moves` | 0,5 % des lignes, répétées à l'identique dans le même fichier, à une position au hasard | Dédoublonnage en staging, nombre de doublons tracé |
| Versions corrigées | T3 (Beta) | Section 6 | Garder la dernière version, tracer les versions écartées ; retraiter les deux journées quand un départ change de jour |
| Heure ambiguë | T1 et T2 (Alpha), 25 octobre | Mouvements sur les deux occurrences de 2 h à 3 h. Au moins 20 mouvements par terminal commencés pendant la première et terminés pendant la seconde (fin écrite avant le début), et une panne qui couvre toute la tranche | Règle de l'ADR 002 et indicateur sur les lignes concernées |
| Chiffre de contrôle faux | Les 3 TOS | 0,2 % des lignes de mouvements, tirées une à une ; 0,1 % des lignes du stock initial. Dans Alpha, une partie est corrigée (section 6) | Test sur le numéro ISO 6346, puis quarantaine ou alerte (Sprint 2) |
| Mouvement de quai sans escale | T4 (Gamma) | 1 % des mouvements de quai : `NUM_ESCALE` vide, `ENGIN` rempli | Exclu de la productivité, compté dans le KPI 1. Rattachement possible par le portique et l'heure |
| Rectificatif | T4 (Gamma) | Journée du 8 octobre : `v02` de `moves`, déposée le 10 octobre. Journée du 12 novembre : `v02` de `moves` le 13 novembre, puis `v03` de `downtimes` le 18 novembre. Chaque rectificatif : 2 % de lignes modifiées, 0,5 % retirées, 0,5 % ajoutées, et au moins une de chaque. Pour `downtimes` : une fin d'arrêt corrigée, un arrêt fantôme retiré, une panne oubliée ajoutée | La version la plus haute remplace la précédente ; un rectificatif reste invisible avant son heure de dépôt simulée |
| Colonne ajoutée sans préavis | T2 à partir du 27 octobre, T1 à partir du 16 novembre (Alpha, `moves`) | Colonne `seal_number` en fin de ligne, remplie sur 90 % des lignes | Dépôt chargé, alerte au contrôle de l'en-tête |
| Journée en retard | T3 (Beta), journée du 14 octobre | `v01` complète, déposée le 19 octobre vers 10 h (J+5) | Signalée par le contrôle de complétude jusqu'à sa livraison ; le contrôle du parc de T3 montre une dérive tant qu'elle manque |
| Dépôt refusé | T1 (Alpha), journée du 21 octobre | En `v01`, le manifeste porte une somme SHA-256 fausse pour `moves`. Une `v02` complète (cinq fichiers et le manifeste) arrive 2 heures plus tard | `v01` refusée en entier, `v02` chargée |

Le générateur écrit chaque anomalie dans `_truth/anomalies.csv` : type, terminal, journée, fichier, identifiant de la ligne touchée (vide pour une anomalie qui porte sur un fichier ou un dépôt entier : journée en retard, dépôt refusé, dépôt après l'heure limite, colonne ajoutée). Le profilage (story 5) s'en sert pour vérifier qu'il les retrouve toutes.

## 9. Extraits de l'ancien reporting

### Fichiers

Un format commun aux quatre terminaux, comme un export Excel du groupe. Un fichier par extrait, par terminal et par journée, sur toute la période :

```text
legacy/terminal=<terminal>/date=<AAAA-MM-JJ>/<terminal>_<extrait>_<AAAAMMJJ>.csv
```

| Élément | Valeur |
|---------|--------|
| Encodage | UTF-8 sans BOM |
| Séparateur | `;` |
| Décimales | Virgule |
| Horodatage | `JJ/MM/AAAA HH:MM`, heure de Paris sans offset |
| Date | `JJ/MM/AAAA` |
| En-tête | Oui |
| Manifeste | Aucun |

La date du dossier est celle du rapport selon l'ancien système. La virgule décimale est une différence de format connue, à traiter au chargement. Les règles de calcul de l'ancien reporting ne sont pas décrites ici.

### Colonnes

| Extrait | Une ligne par | Colonnes, dans l'ordre |
|---------|---------------|------------------------|
| `moves_daily` | Terminal, jour, catégorie | `terminal`, `date_exploitation`, `categorie`, `nb_mouvements` |
| `qc_productivity` | Portique, escale | `terminal`, `date_exploitation`, `escale`, `portique`, `nb_mouvements`, `heures_travail`, `mvts_par_heure` |
| `berth_time` | Escale | `terminal`, `date_exploitation`, `escale`, `accostage`, `depart`, `duree_quai_h` |
| `yard_occupancy` | Terminal, jour | `terminal`, `date_exploitation`, `teu_parc`, `capacite_teu`, `taux_occupation_pct` |
| `equipment_availability` | Terminal, type d'engin, jour | `terminal`, `date_exploitation`, `type_engin`, `heures_panne`, `heures_calendaires`, `taux_dispo_pct` |

| Élément | Valeur |
|---------|--------|
| Catégories | `Chargement`, `Déchargement`, `Restow`, `Transfert parc`, `Entrée porte`, `Sortie porte` |
| Types d'engin | `Portique`, `Cavalier` |
| `escale`, `portique` | Codes du TOS du terminal |
| Heures | 2 décimales |
| Taux | Pourcentage de 0 à 100, 1 décimale |
| Numérateur et dénominateur | Toujours fournis à côté du taux |

### Module `legacy_quirks/`

Le module est écrit dans une conversation séparée et n'est pas relu avant le Sprint 5. Son interface :

- entrée : les données simulées d'un terminal (mouvements, escales, engins, arrêts, stock), avant leur mise au format du TOS ;
- sortie : les cinq extraits ci-dessus, au format de cette section ;
- déterministe pour un même `--seed`.

Les tests d'interface vérifient les colonnes, les types et le déterminisme, jamais les valeurs.

## 10. Points renvoyés à plus tard

| Point | Où |
|-------|----|
| Statut de fin de journée des engins dans le SCD2 ou non | Sprint 2 |
| Chiffre de contrôle faux : quarantaine ou alerte | Sprint 2 |
| Conteneur en restow compté ou non dans l'occupation | `docs/kpi_specs.md`, Sprint 4 |
