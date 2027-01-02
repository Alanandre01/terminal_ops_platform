# ADR 009 - Publication et propriété des schémas

Statut : accepté le 2 janvier 2027, complété le même jour (création des schémas et seeds)

## Contexte

Les consommateurs lisent la Silver, puis la Gold à partir du Sprint 4. Une erreur ne doit jamais les atteindre : il faut construire et contrôler à l'écart, puis publier d'un coup (Write-Audit-Publish).

Quatre contraintes pèsent sur le choix :

- dbt reconstruit aujourd'hui la Silver en entier à chaque run ;
- les consommateurs gardent leurs droits de lecture après chaque publication, sans coupure ;
- `ALTER SCHEMA ... SWAP` exige la propriété des deux schémas, alors que l'ADR 008 donnait tous les schémas de production à `TOP_TERRAFORM` ;
- un dépôt peut arriver en retard, jusqu'à J+7 (`docs/interface_agreement.md`, section 7).

## Options

### Mécanisme de publication

| Option | Pour | Contre |
|--------|------|--------|
| A. Cloner le schéma publié à chaque run, puis `SWAP` | L'incrémental part d'une copie à jour | Le clone perd les droits du schéma, les future grants et l'accès géré. Exige `CREATE SCHEMA` sur la base de production |
| B. Deux schémas permanents, puis `SWAP` | Les droits restent en place, rien à créer ni à supprimer à chaque run | Le schéma à l'écart contient la version précédente, pas la dernière |
| C. Remplacer les tables une par une | Aucun schéma en plus | Un échec au milieu laisse des tables de deux runs différents |
| D. Construire en place, puis tester | Le plus simple | L'erreur est déjà en place quand le test la trouve |

### Propriétaire des schémas

| Option | Pour | Contre |
|--------|------|--------|
| A. `TOP_TRANSFORMER` pour les schémas échangés, Terraform pour `AUDIT` | Le rôle de production peut lancer le `SWAP` | Il peut aussi supprimer ces schémas |
| B. Terraform pour tous | Le rôle de production ne peut rien supprimer | Il ne peut plus publier |

### Terminal manquant à l'heure du run

| Option | Pour | Contre |
|--------|------|--------|
| A. Ne rien publier | Aucune journée partielle | Un seul retard bloque tous les terminaux |
| B. Publier les présents, sans fichier pour l'absent, avec une alerte | Chaque terminal a sa partition et ne dépend que de lui | Le consommateur doit savoir qu'une partition peut manquer |
| C. Publier un fichier vide pour l'absent | Toujours le même nombre de fichiers | Fait croire à une journée sans mouvement |

## Décision

Option B pour le mécanisme, option A pour les propriétaires, option B pour un terminal manquant.

1. **Deux schémas permanents.** `SILVER` est publié, `SILVER__WAP` sert à construire et à contrôler. `GOLD` et `GOLD__WAP` suivront la même règle au Sprint 4.
2. **`TOP_TRANSFORMER` possède ces schémas.** Terraform possède `AUDIT`, qui n'est jamais échangé. Ce point remplace le point 4 de l'ADR 008 pour ces schémas.
3. **Un terminal manquant ne bloque pas les autres.** Sa partition n'est pas exportée, et une alerte est levée. Sa présence se lit dans `LOAD_LOG`, jamais dans la Silver. Seuls les terminaux actifs comptent.

## Déroulé d'une publication

1. Vérifier que les lecteurs n'ont pas `USAGE` sur `SILVER__WAP`, et le retirer si un run interrompu l'a laissé.
2. Construire toutes les tables dans `SILVER__WAP`.
3. Contrôler : tests dbt, puis contrat. Au moindre échec, arrêt : `SILVER` n'a pas changé.
4. Donner `USAGE` aux lecteurs sur `SILVER__WAP`.
5. `ALTER SCHEMA SILVER SWAP WITH SILVER__WAP`.
6. Retirer `USAGE` sur le schéma devenu `SILVER__WAP`.

Les droits suivent le schéma pendant l'échange. Donner `USAGE` avant le `SWAP` évite toute coupure. Entre les étapes 4 et 6, les lecteurs peuvent ouvrir les deux schémas, qui ont tous deux passé l'audit.

Pour revenir en arrière, un second `SWAP` suffit, tant que le run suivant n'a pas commencé à reconstruire.

## Conséquences

- **Un schéma publié ne contient que des tables.** dbt écrit le nom complet des objets dans ses vues : après l'échange, une vue lirait l'ancien schéma.
- **Les deux schémas restent identiques**, sauf `USAGE` des lecteurs : accès géré, autres droits et commentaire. Le `SWAP` emporte tout, donc une différence changerait de côté à chaque run.
- **Un future grant ouvre toutes les tables du schéma**, quarantaine comprise. Les tables lues par `TOP_CDP_READER` seront fixées avec le contrat (ADR 006), et leurs droits accordés table par table si la liste est plus courte.
- **Un seul run à la fois.** Deux runs simultanés écriraient dans le même `SILVER__WAP`.
- **`TOP_TRANSFORMER` peut supprimer `SILVER`.** Prix de l'option A, limité : la Silver se recalcule en entier depuis `TOP_RAW`.
- **Terraform n'accorde plus de droits dans ces schémas.** En accès géré, seul le propriétaire ou un rôle avec `MANAGE GRANTS` le peut, et `TOP_TERRAFORM` n'a pas ce privilège. La création des schémas et leurs droits sont fixés dans le complément ci-dessous.
- **Une journée en retard est partielle dans la Silver.** Les corrections des jours suivants y apportent quelques lignes avant le dépôt lui-même. L'export l'écarte ; un lecteur de Snowflake doit consulter le journal des publications.
- **Les vues de `STAGING` et `INTERMEDIATE` sont reconstruites en place**, avant l'audit. Aucun consommateur ne les lit.
- **Silver et Gold demanderont deux `SWAP`**, donc un court instant entre les deux. À traiter au Sprint 4.
- **L'incrémental devra partir de la dernière version publiée**, pas de la précédente. Cloner chaque table dans `SILVER__WAP` est une piste, à trancher par l'ADR 010. Les tables de dbt sont `TRANSIENT` : il faudra `CREATE TRANSIENT TABLE ... CLONE`.

## Vérifié sur Snowflake

Essais du 2 janvier 2027 dans `TOP_DEV`, rôle `TOP_DEVELOPER`, avec la Silver de T1, T2 et T3 sur 30 journées (334 972 mouvements). Droits relevés pour `TOP_CDP_READER` avec `SHOW GRANTS`.

| Cas | Accès géré | `USAGE` | `SELECT` | Future grants |
|-----|-----------|---------|----------|---------------|
| Schéma publié au départ | Oui | Oui | Oui | Oui |
| Clone simple | Non | Non | Oui | Non |
| Clone simple, table reconstruite sans `COPY GRANTS` | Non | Non | Non | Non |
| Clone `WITH MANAGED ACCESS` | Oui | Non | Oui | Non |
| Option A : schéma publié après le `SWAP` | Non | Non | Non | Non |
| Option B : schéma publié après chaque `SWAP`, deux runs de suite | Oui | Oui | Oui | Oui |

- Un `SWAP` dure 0,2 seconde. Un second `SWAP` rend le contenu de départ à l'identique (`HASH_AGG`).
- Après le `SWAP`, une vue au nom complet lit l'ancien schéma, une vue au nom court lit le nouveau.
- La documentation de Snowflake annonce que les future grants sont copiés dans un clone. Ils ne l'ont pas été ici. Le rôle n'a pas `MANAGE GRANTS`, comme `TOP_TRANSFORMER` ; la cause n'est pas établie.
- Sur 30 journées, deux dépôts sont arrivés après leur run : T2 du 6 octobre, au run suivant, et T3 du 14 octobre, cinq runs plus tard. Sans le fichier du 14, T3 aurait 36 mouvements terminés au lieu de 3 204.

Non vérifié : la lecture réelle par `TOP_CDP_READER`, qui n'a pas accès à `TOP_DEV`. Elle sera prouvée sur `TOP_ANALYTICS`.

## Complément du 2 janvier 2027 : création des schémas et seeds

### Créer `SILVER` et `SILVER__WAP`

| Option | Pour | Contre |
|--------|------|--------|
| A. Script SQL versionné, lancé une fois à la main | Aucun droit permanent en plus | `terraform plan` ne voit pas une dérive des droits |
| B. Terraform, avec un second provider en `TOP_TRANSFORMER` | Tout est dans Terraform | `CREATE SCHEMA` permanent sur `TOP_ANALYTICS` pour le rôle de production |
| C. Terraform crée, puis transfère la propriété | Un seul outil | Le provider demande `MANAGE GRANTS`, un droit sur tout le compte |
| D. Le pipeline crée les schémas s'ils manquent | Aucune étape manuelle | Même droit permanent que B |

**Décision : A.** Le script est `infra/terraform/bootstrap/publication_schemas.sql`. `TOP_TERRAFORM` crée les deux schémas vides et les transfère, puis `TOP_TRANSFORMER` accorde les droits.

| Rôle | `SILVER` | `SILVER__WAP` |
|------|----------|---------------|
| `TOP_TRANSFORMER` | Propriétaire | Propriétaire |
| `TOP_DEVELOPER` | Lecture, tables futures comprises | Lecture, tables futures comprises |
| `TOP_CDP_READER` | `USAGE` ; `SELECT` sur la table sous contrat seule (ADR 006) | Rien |

`TOP_DEVELOPER` lit aussi `SILVER__WAP` : après un audit en échec, c'est là que se trouve la table fautive.

Conséquence : la publication devra vérifier, avant chaque `SWAP`, que les droits des deux schémas sont identiques, `USAGE` des lecteurs mis à part.

### Schéma des seeds

Les vues de `STAGING` et `INTERMEDIATE` lisent les seeds par leur nom complet. Dans un schéma échangé, elles liraient la version précédente des seeds après chaque `SWAP`. Les seeds vont donc dans `REFERENCE`, un schéma à part qui appartient à `TOP_TERRAFORM` et n'est jamais échangé. Comme les vues, ils sont mis à jour en place, avant l'audit.

### Vérifié sur Snowflake

`SWAP` n'exige que la propriété des deux schémas. Les essais dans `TOP_DEV` ne le prouvaient pas : `TOP_DEVELOPER` y avait aussi `CREATE SCHEMA`. Essai du 2 janvier 2027 dans `TOP_ANALYTICS`, avec `TOP_SERVICE` et `TOP_TRANSFORMER`, qui n'a pas ce droit, sur les deux schémas encore vides : un `SWAP` échange tout, `USAGE` du lecteur compris, et un second rend l'état de départ à l'identique. 0,2 seconde chacun.

## Sources

- [Guide de la ressource grant_ownership](https://github.com/snowflakedb/terraform-provider-snowflake/blob/v2.25.0/docs/guides/grant_ownership_common_use_cases.md)
- [ALTER SCHEMA](https://docs.snowflake.com/en/sql-reference/sql/alter-schema)
- [Clonage d'objets](https://docs.snowflake.com/en/user-guide/object-clone)
- [CREATE SCHEMA](https://docs.snowflake.com/en/sql-reference/sql/create-schema)
- [GRANT et accès géré](https://docs.snowflake.com/en/sql-reference/sql/grant-privilege)
- [Future grants](https://docs.snowflake.com/en/user-guide/security-access-control-configure)
