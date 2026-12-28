# Alignement avec TIC 4.0

Pour chaque terme du [dictionnaire sémantique](semantic_dictionary.md), ce fichier donne le terme TIC 4.0 correspondant, ou l'écart voulu et sa raison.

TIC 4.0 (Terminal Industry Committee 4.0) est une association d'opérateurs de terminaux et de fournisseurs qui publie un vocabulaire commun pour la manutention portuaire. Le projet s'aligne sur un sous-ensemble de ce vocabulaire. Il ne prétend pas être conforme à TIC 4.0.

## 1. Sources et limites

- Les définitions viennent de l'espace public [TIC40Definitions](https://tic40.atlassian.net/wiki/spaces/TIC40Definitions/). Elles sont résumées en français, pas recopiées. Chaque section cite la page, sa version et la date de consultation.
- La spécification PAS 4000, publiée par BSI en 2026 et parrainée par TIC 4.0, n'a pas été consultée. Aucune correspondance de ce fichier ne s'appuie sur elle.

| Statut | Sens |
|--------|------|
| Aligné | Même notion que TIC 4.0, le nom peut différer |
| Écart voulu | La notion ou la valeur diffère, la raison est donnée |
| Hors TIC 4.0 | Champ propre au projet, ou sans équivalent trouvé dans les pages consultées |
| Hors périmètre | Notion TIC 4.0 que le projet ne modélise pas |

## 2. Terminal

Source : [Terminal](https://tic40.atlassian.net/wiki/spaces/TIC40Definitions/pages/2092171265/Terminal), version 2026.020 du 24 août 2026, consultée le 28 décembre 2026.

Pour TIC 4.0, un terminal est une installation où la marchandise est reçue, stockée pour un temps, triée, puis transférée ou expédiée d'un mode de transport à un autre. Trois informations sont obligatoires : l'identifiant (UN/LOCODE), le type et le lieu.

| Dictionnaire | TIC 4.0 | Statut | Explication |
|--------------|---------|--------|-------------|
| Terminal | `terminal` | Aligné | Limité ici aux terminaux à conteneurs, entre le navire et la route |
| `terminal_id` | `id` (UN/LOCODE) | Écart voulu | Un UN/LOCODE désigne un port, qui peut avoir plusieurs terminaux. La clé reste `T1` à `T4` (ADR 003) |
| `port_unlocode` | `location` | Aligné | Le lieu est donné par le code du port, vérifié dans `ref_unlocode` |
| Absent | `type` | Écart voulu | Les quatre terminaux sont du même type : la colonne serait constante |
| `terminal_name` | - | Hors TIC 4.0 | La page Terminal n'exige pas de nom |
| `source_system`, `timezone`, `yard_capacity_teu` | - | Hors TIC 4.0 | Besoins de la plateforme et du KPI d'occupation |

## 3. Vessel Call

Sources, consultées le 28 décembre 2026 :

| Page | Version |
|------|---------|
| [CarrierVisit](https://tic40.atlassian.net/wiki/spaces/TIC40Definitions/pages/878641169/CarrierVisit) | 2021.003 du 15 janvier 2022 |
| [CarrierVisit Events](https://tic40.atlassian.net/wiki/spaces/TIC40Definitions/pages/999718925/CarrierVisit+Events) | Aucune version affichée |
| [Arrival](https://tic40.atlassian.net/wiki/spaces/TIC40Definitions/pages/3173157110/Arrival+2026.021) et [Departure](https://tic40.atlassian.net/wiki/spaces/TIC40Definitions/pages/3173157284/Departure+2026.021) | 2026.021 du 23 novembre 2026 |
| [Carrier](https://tic40.atlassian.net/wiki/spaces/TIC40Definitions/pages/3173157238/Carrier+2026.021) | 2026.021 |
| [Gross Berth Hours](https://tic40.atlassian.net/wiki/spaces/TIC40Definitions/pages/1515913217/Gross+Berth+Hours+GBH) | Version affichée : 20241120 |

Pour TIC 4.0, `carriervisit` est le passage d'un moyen de transport (navire, barge, camion ou train) dans un terminal. "Call" et "vessel visit" figurent parmi les synonymes. Pour un navire, le processus commence à la fin du trajet en mer, à l'entrée de la zone du port, et se termine quand le navire en ressort.

| Dictionnaire | TIC 4.0 | Statut | Explication |
|--------------|---------|--------|-------------|
| Vessel Call | `carriervisit`, pour un `carrier` de type navire | Écart voulu | Nom du projet gardé (ADR 003). L'escale se limite aux navires et s'arrête au départ du quai, pas à la sortie du port |
| `vessel_call_id` | `carriervisit.id` | Aligné | Un identifiant par passage dans un terminal |
| `imo_number` | `carrier.id` | Aligné | L'exemple TIC 4.0 écrit le numéro avec le préfixe `IMO` ; ici, les 7 chiffres seuls |
| `vessel_name` | `carrier.name` | Aligné | |
| `voyage_number` | - | Hors TIC 4.0 | Aucun champ équivalent trouvé dans les pages consultées |
| `eta_port_utc` | `carriervisit.arrival.start`, estimé | Aligné | Entrée dans la zone du port. Les sources disent "arrivée prévue", sans préciser le lieu : elles sont lues comme l'arrivée au port |
| `ata_port_utc` | `carriervisit.arrival.start`, réel | Aligné | Ce n'est pas l'ATA de Gross Berth Hours, qui est l'arrivée à quai. D'où le lieu dans le nom |
| `berthed_at_utc` | `carriervisit.arrival.mooring.firstline`, réel | Aligné | Première amarre fixée, début de Gross Berth Hours |
| `departed_at_utc` | `carriervisit.departure.mooring.lastline`, réel | Aligné | Dernière amarre larguée, fin de Gross Berth Hours |
| `business_date`, `has_ambiguous_time` | - | Hors TIC 4.0 | Règles de l'ADR 002 |
| Absent | `terminaloperations`, `carrierreadytowork`, remorquage, pilotage | Hors périmètre | Les TOS simulés ne fournissent pas ces événements |

**Les pages TIC 4.0 ne s'accordent pas sur l'heure de départ.** Gross Berth Hours place l'ATD à la dernière amarre larguée, alors que CarrierVisit Events l'associe à la première amarre du départ. Le projet suit Gross Berth Hours, car c'est l'indicateur qui correspond à la durée à quai.

## 4. Move

Sources, consultées le 28 décembre 2026 :

| Page | Version |
|------|---------|
| [Move](https://tic40.atlassian.net/wiki/spaces/TIC40Definitions/pages/444891137/Move) | TIC_Q3_2021 du 30 août 2021 |
| [Cycle](https://tic40.atlassian.net/wiki/spaces/TIC40Definitions/pages/1065353217/Cycle+2023.008) | 2023.008 du 20 juin 2023 |
| [Job Instruction](https://tic40.atlassian.net/wiki/spaces/TIC40Definitions/pages/2461499644/Job+Instruction+2026.019) | 2026.019 |
| [Cargo](https://tic40.atlassian.net/wiki/spaces/TIC40Definitions/pages/1092321281/Cargo+2023.009) | Titre 2023.009, version affichée 2021.003 du 15 janvier 2022 |

Pour TIC 4.0, `move` est l'action de déplacer une charge. Elle s'inscrit dans un `cycle`, le processus de l'engin, qui commence avant la prise du conteneur. Un même cycle peut déplacer plusieurs conteneurs : le compteur distingue donc les cycles des conteneurs. La liste des types de mouvement se trouve dans Job Instruction ; elle est donnée à titre d'exemple et reste ouverte.

| Dictionnaire | TIC 4.0 | Statut | Explication |
|--------------|---------|--------|-------------|
| Move | `cycle.move`, compté en conteneurs (`box`) | Écart voulu | Une ligne par conteneur, pas par cycle. Les levages multiples ne sont pas simulés : ici, les deux comptes sont égaux |
| `started_at_utc`, `ended_at_utc` | `cycle.start`, `cycle.end` | Écart voulu | Les TOS ne disent pas quel geste ouvre ou ferme un mouvement. Les heures sont reprises telles quelles |
| `container_number` | `cargo.id` | Aligné | Numéro ISO 6346 |
| `vessel_call_id` | `carriervisit.id` | Aligné | Voir la section 3 |
| `che_id` | `che.id` | Aligné | |
| `gross_weight_kg` | `cargo.weight.gross` | Aligné | En kilogrammes ici, en tonnes dans l'exemple TIC 4.0 |
| `from_location`, `to_location` | Concepts `loading` et `unloading` du cycle | Écart voulu | TIC 4.0 donne un sens par rapport au terminal ; le projet nomme les deux lieux, comme les TOS |
| `business_date`, `has_ambiguous_time`, `corrects_source_record_id` | - | Hors TIC 4.0 | ADR 002 et corrections d'Alpha |

### Catégories

| Dictionnaire | Job Instruction | Statut | Explication |
|--------------|-----------------|--------|-------------|
| `LOAD` | `load` | Aligné | |
| `DISCHARGE` | `discharge` | Aligné | |
| `RESTOW` | `restow` | Écart voulu | Même notion, mais le projet écrit une ligne par levage |
| `YARD_MOVE` | `yard move` | Aligné | Contient aussi les remaniements de pile (`shuffle/rehandle`), que les TOS ne distinguent pas |
| `RECEIVAL` | `receival` | Aligné | TIC 4.0 parle d'export reçu d'un camion ; les TOS ne donnent pas le sens commercial |
| `DELIVERY` | `delivery` | Aligné | TIC 4.0 parle d'import remis à un camion ; même remarque |
| Absent | `rail load`, `rail discharge`, `shift on board`, `transfer` | Hors périmètre | Ni train, ni déplacement à bord, ni transfert entre terminaux dans les données simulées |

Les noms `YARD_SHIFT`, `GATE_IN` et `GATE_OUT`, prévus au départ, ont été remplacés. "Shift" désigne en effet un déplacement à bord du navire dans la liste TIC 4.0.

### Statuts

Les pages consultées décrivent des états et des événements, pas une liste fermée de statuts.

| Dictionnaire | Job Instruction | Statut |
|--------------|-----------------|--------|
| `PLANNED` | Entre `creation` et `start` | Écart voulu : TIC 4.0 détaille cette phase (affecté, transmis, reçu), pas les TOS |
| `IN_PROGRESS` | `inprogress` | Aligné |
| `COMPLETED` | `end` | Aligné |
| `CANCELLED` | `cancel` | Écart voulu : contient aussi les lignes remplacées par une correction d'Alpha |

## 5. Container

Source : [Cargo](https://tic40.atlassian.net/wiki/spaces/TIC40Definitions/pages/1092321281/Cargo+2023.009), titre 2023.009, version affichée 2021.003 du 15 janvier 2022, consultée le 28 décembre 2026.

Pour TIC 4.0, `cargo` désigne les marchandises transportées et manutentionnées par les terminaux. Un conteneur, vide ou plein, est un `cargo` non divisible. La page renvoie à ISO 6346 pour son identifiant.

| Dictionnaire | TIC 4.0 | Statut | Explication |
|--------------|---------|--------|-------------|
| Container | `cargo` | Écart voulu | Limité aux conteneurs. TIC 4.0 couvre aussi le vrac et les colis |
| `container_number` | `cargo.id` | Aligné | Numéro ISO 6346 |
| `iso_type_code` | `cargo.isotypecode` | Aligné | |
| `length_ft` | `cargo.size.lenght` (sic) | Aligné | En pieds dans les deux cas |
| `teu` | `cargo.size.teu` | Aligné | La valeur 2,25 pour un 45 pieds est une règle du projet. La page consultée ne donne qu'un exemple, 2 TEU pour un 40 pieds |
| `owner_prefix`, `is_check_digit_valid` | - | Hors TIC 4.0 | Tirés d'ISO 6346 |
| Absent | `cargovisit` | Hors périmètre | Le séjour d'un conteneur dans un terminal n'est pas modélisé |
| Absent | `cargo.typereefer` | Hors périmètre | Se déduit du code taille-type, aucun KPI ne l'utilise |

## 6. Shift

Les pages consultées se servent du shift pour découper un indicateur, sans dire à quel jour appartient un shift de nuit. Aucune définition de "shift" n'a été trouvée : la règle de `shift_date` est propre au projet.
