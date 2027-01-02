# ADR 007 - Export Parquet vers S3

Statut : accepté le 2 janvier 2027

## Contexte

L'équipe CDP reçoit chaque jour les mouvements en Parquet dans S3, un fichier par terminal et par journée d'exploitation, avec un manifeste. Le format vient de la charte ; le découpage permet de corriger un terminal sans toucher aux autres. Restent à fixer la réécriture, les journées et les lignes à exporter, et l'emplacement.

- Rejouer une journée ne doit créer aucun doublon.
- Une correction arrive souvent dans le fichier du lendemain : une journée change encore après sa première livraison.
- Un mouvement planifié, en cours ou annulé n'a pas de `business_date` (ADR 002).
- `COPY INTO <location>` avec `PARTITION BY` refuse `OVERWRITE = TRUE` et met l'identifiant de la requête dans le nom des fichiers.

## Options

### Réécriture d'une partition

| Option | Pour | Contre |
|--------|------|--------|
| A. Vider le préfixe, puis exporter | Accepte plusieurs fichiers par partition | Droit de suppression sur la zone de livraison, partition vide pendant l'export |
| B. Un dossier par run, désigné par un manifeste | Les anciennes livraisons restent lisibles | Le consommateur doit lire le manifeste avant les données, et les dossiers s'accumulent |
| C. Un fichier unique au nom fixe, réécrit | Un seul fichier par partition, toujours au même chemin | Un `COPY INTO` par partition |

### Journées à exporter

| Option | Pour | Contre |
|--------|------|--------|
| A. La journée D seulement | 3 fichiers par run | Les corrections du lendemain ne sont jamais livrées |
| B. D et les 7 journées précédentes | Couvre le délai de dépôt de l'accord | 24 fichiers par run, inchangés pour la plupart |
| C. Les journées dont le contenu a changé | Livre toutes les corrections, et elles seules | Une empreinte à calculer et à conserver |

### Lignes à exporter

| Option | Pour | Contre |
|--------|------|--------|
| A. Mouvements `COMPLETED` | Seul statut compté dans les KPI, toujours daté | Les mouvements planifiés et annulés ne sont pas livrés |
| B. Tous, avec une partition à part pour ceux sans date | Livraison complète | Une partition sans journée, réécrite à chaque run |

### Emplacement

| Option | Pour | Contre |
|--------|------|--------|
| A. `cdp_export/tic_moves/v1/` | Même niveau que `landing/`, conforme à Terraform | - |
| B. `terminal_ops/cdp_export/tic_moves/v1/` | Permet à plusieurs projets de partager le bucket | Le bucket n'a qu'un projet |

## Décision

Option C pour la réécriture, option C pour les journées, option A pour les lignes et l'emplacement.

```text
s3://<bucket>/cdp_export/tic_moves/v1/
    terminal_id=T1/business_date=2026-10-13/data.parquet
    terminal_id=T1/business_date=2026-10-13/_manifest.json
```

1. **Un `COPY INTO` par partition**, avec `SINGLE = TRUE`, `OVERWRITE = TRUE`, `HEADER = TRUE` et la liste explicite des colonnes du contrat.
2. **Une partition est exportée si son empreinte diffère du dernier export réussi.** L'empreinte est un `HASH_AGG` des colonnes, sans `source_file` ni `loaded_at` : ces deux colonnes changent à chaque rechargement, même à contenu égal.
3. **Le manifeste est écrit en dernier.** Il décrit le fichier de données présent à côté de lui.
4. **Un export à zéro ligne est un échec.** Il est journalisé, et le manifeste n'est pas réécrit.
5. **La partition d'un terminal dont le dépôt manque n'est pas exportée** (ADR 009).

## Conséquences

- **Une partition livrée remplace entièrement la précédente.** Une correction d'Alpha annule une ligne et en crée une autre : l'ancien `move_id` disparaît du fichier. Le contrat doit le dire, et le consommateur ne doit pas ajouter les lignes à celles déjà chargées.
- **Un export en échec est repris au run suivant**, puisque son empreinte n'est pas enregistrée comme livrée. Une journée en retard part de la même façon dès que son dépôt est chargé.
- **Le premier run livre tout l'historique** : environ 93 partitions, une demi-seconde chacune.
- **Changer une colonne exportée ou `mapping_version` relance toutes les partitions.** C'est voulu : leur contenu a changé.
- **Le nombre de lignes ne suffit pas à contrôler une livraison.** Une correction laisse souvent le même compte. Entre la réécriture des données et celle du manifeste, un consommateur pourrait lire un couple dépareillé : le manifeste devra porter une valeur vérifiable sur le fichier, à choisir avec l'exporteur.
- **`terminal_id` et `business_date` sont dans le chemin et dans le fichier.** Un fichier isolé reste compréhensible ; un outil qui lit les partitions du chemin peut voir ces colonnes deux fois.
- **Limite de taille** : `SINGLE = TRUE` écrit un seul fichier. La plus grosse partition fait 470 Ko, pour une taille cible par défaut de 16 Mo.
- Les anciennes versions d'un fichier restent dans S3, grâce au versioning du bucket.

## Vérifié sur Snowflake

Essais du 2 janvier 2027 dans `TOP_DEV`, vers un stage interne, avec la plus grosse partition d'octobre : T1, 13 octobre, 6 523 mouvements terminés.

| Cas | Résultat |
|-----|----------|
| Deux exports de suite | Un seul fichier |
| Export avec 10 lignes de moins | Fichier remplacé, 6 513 lignes |
| Export à zéro ligne | Aucune erreur, aucun fichier écrit, **l'ancien fichier reste en place** |
| Export sans `OVERWRITE` | Refusé : fichier déjà présent |
| `PARTITION BY`, deux fois | Deux fichiers, donc des doublons |
| Relecture avec pyarrow | Contenu identique à la table |
| Même contenu exporté deux fois | Empreinte MD5 du fichier différente : elle ne permet pas de détecter un changement |

| Type Snowflake | Type Parquet |
|----------------|--------------|
| `VARCHAR` | `String` |
| `NUMBER(10,2)` | `Decimal(10,2)` |
| `DATE` | `Date` |
| `BOOLEAN` | `Boolean` |
| `TIMESTAMP_NTZ` | Horodatage à la milliseconde, marqué UTC |

Les noms de colonnes sortent en majuscules. Les heures reçues n'ont pas de fraction de seconde : la milliseconde ne fait rien perdre.

Partitions à exporter, mesurées en reconstruisant la Silver aux runs des 28, 29 et 30 octobre :

| Run | Nouvelles | Modifiées | Total existant |
|-----|-----------|-----------|----------------|
| 29 octobre | 3 | 3 | 87 |
| 30 octobre | 3 | 4 | 90 |

Aucune des sept partitions modifiées n'a changé de nombre de lignes. Sur les 30 journées, une correction arrive au plus deux jours après le mouvement.

Lignes exportées : 331 595 mouvements terminés sur 334 972. Les 3 377 autres n'ont pas de `business_date` : 2 640 annulés, 720 planifiés, 17 en cours.

Droits dans S3 : `s3:DeleteObject` n'est pas nécessaire. Une page de Snowflake le demande pour décharger des données, une autre ne le lie qu'à `PURGE` et `REMOVE`. Essai du 2 janvier 2027 vers `cdp_export/`, avec l'intégration `TOP_S3_CDP_EXPORT` et un rôle IAM sans ce droit :

| Cas | Résultat |
|-----|----------|
| Export de 13 lignes, puis de 8 au même chemin | Un seul fichier, 8 lignes relues. Le bucket garde l'ancienne version |
| Export vers `landing/` | Refusé par l'intégration, aucun fichier écrit |

## Sources

- [COPY INTO location](https://docs.snowflake.com/en/sql-reference/sql/copy-into-location)
- [Types et fichiers au déchargement](https://docs.snowflake.com/en/user-guide/data-unload-considerations)
- [Décharger vers S3](https://docs.snowflake.com/en/user-guide/data-unload-s3)
- [Intégration de stockage S3](https://docs.snowflake.com/en/user-guide/data-load-s3-config-storage-integration)
