# ADR 006 - Contrat de données v1

Statut : accepté le 2 janvier 2027

## Contexte

L'équipe CDP reçoit chaque jour les mouvements de T1, T2 et T3. Elle doit savoir ce que contient chaque colonne, quand les données arrivent, et être prévenue d'un changement.

Le contrat existe à deux niveaux :

- dans dbt, `contract: enforced` empêche de construire une table dont les colonnes ou les types diffèrent ;
- dans `contracts/`, un fichier ODCS (Open Data Contract Standard) décrit les données au consommateur et se teste avec `datacontract-cli`.

Quatre points sont déjà fixés :

- les types sont imposés sur `silver_tic_moves`, `silver_vessel_calls` et `silver_containers`, mais seule `silver_tic_moves` a une version, un fichier ODCS et un export ;
- un schéma publié ne contient que des tables, et les droits du lecteur s'accordent table par table (ADR 009) ;
- seuls les mouvements `COMPLETED` sont exportés (ADR 007) ;
- un changement cassant demande une nouvelle version du modèle.

## Options

### Ce que décrit le contrat

| Option | Pour | Contre |
|--------|------|--------|
| A. La table, tous statuts | Le test contrôle la table avant l'export, et couvre aussi la lecture dans Snowflake | `business_date` est déclarée facultative |
| B. Les fichiers livrés | `business_date` obligatoire | La table échoue au test : 3 377 lignes n'ont pas de date |

### Colonnes de traçabilité publiées

| Option | Pour | Contre |
|--------|------|--------|
| A. Les six | Traçabilité complète | Publie un chemin interne. L'empreinte de l'export ignore `source_file` et `loaded_at` : leurs valeurs livrées seraient périmées après un rechargement |
| B. `source_system`, `terminal_id`, `source_record_id`, `mapping_version` | Permet de retrouver la ligne dans le TOS | Une nouvelle `mapping_version` relance toutes les partitions |
| C. Aucune | Contrat plus court | `terminal_id` est nécessaire, et `corrects_source_record_id` ne renvoie plus à rien |

### Version d'ODCS

| Option | Pour | Contre |
|--------|------|--------|
| A. v3.1.0 | Plus de recul | Aucun champ standard pour décrire chaque valeur d'un code |
| B. v3.2.0 | Version courante, `enum` donne une définition par valeur et l'outil la teste | Publiée en septembre 2026 |

### Nom de la table versionnée

| Option | Pour | Contre |
|--------|------|--------|
| A. `silver_tic_moves_v1`, sans vue | La version se lit dans le nom | Le consommateur change de nom à la v2 |
| B. Avec la vue `silver_tic_moves` de dbt | Un nom stable | La vue lirait l'ancien schéma après un `SWAP` (ADR 009), et passerait à la v2 sans prévenir |
| C. `silver_tic_moves` jusqu'à la v2 | Rien à renommer aujourd'hui | Renommage imposé au consommateur plus tard |

### Engagement de fraîcheur

| Option | Pour | Contre |
|--------|------|--------|
| A. J+1 à 6 h, heure de Paris | Deux heures après l'heure limite des dépôts | Moins de marge en cas d'incident |
| B. J+1 à 8 h | Plus de marge | Coïncide avec l'escalade vers l'ingestion |
| C. Aucun | Rien à tenir | Le consommateur ne sait pas quand lire |

### Accès dans Snowflake

| Option | Pour | Contre |
|--------|------|--------|
| A. `TOP_CDP_READER` lit la table versionnée seule | Un seul objet à tenir stable | Le lecteur voit aussi deux colonnes hors contrat |
| B. Aussi `quarantine_moves` | Les rejets sont visibles | Publie des codes bruts hors contrat |
| C. S3 seulement | Un seul canal | Le rôle ne sert plus à rien |

## Décision

| Sujet | Option | Décision |
|-------|--------|----------|
| Objet du contrat | A | La table, tous statuts. Les fichiers en sont une partie : les mouvements `COMPLETED` |
| Traçabilité | B | 18 colonnes sous contrat, sur les 20 de la table. `source_file` et `loaded_at` restent internes |
| ODCS | B | v3.2.0, avec `datacontract-cli` 1.3.1 |
| Nom | A | `silver_tic_moves_v1`. La vue, activée par défaut en dbt v2, est désactivée explicitement |
| Fraîcheur | A | J+1 à 6 h, heure de Paris, pour un dépôt arrivé à l'heure |
| Accès | A | Un droit `SELECT` sur la table, jamais un future grant |

## Ce que le contrat dit au consommateur

1. **Une partition livrée remplace la précédente.** Une correction peut retirer un `move_id` déjà livré. Il ne faut donc pas ajouter les lignes à celles déjà chargées.
2. **Un fichier absent ne veut pas dire zéro mouvement.** Le dépôt du terminal est en retard ; il peut arriver jusqu'à J+7.
3. **Un mouvement `COMPLETED` a toujours un début, une fin et une `business_date`.** Ces colonnes restent facultatives pour les autres statuts.
4. **Les noms de colonnes sont en majuscules**, et les horodatages en UTC. Les fichiers les écrivent à la milliseconde.
5. **`vessel_call_id` n'a pas de table jointe dans l'export.** Il sert à regrouper les mouvements d'une même escale.

## Règles de version

| Changement | Exemple | Effet |
|------------|---------|-------|
| Majeur | Colonne renommée ou supprimée, type, grain ou unité changés | Nouveau modèle, nouveau fichier ODCS, nouveau préfixe d'export, `deprecation_date` sur l'ancien |
| Mineur | Colonne ajoutée, nouvelle valeur de code documentée | Même modèle, version mineure du contrat |
| Correctif | Description | Version corrective du contrat |

Chaque changement a une entrée dans `contracts/CHANGELOG.md`.

## Conséquences

- **Les 20 colonnes sont déclarées dans dbt**, puisque `contract: enforced` les exige toutes. Un test Python compare le contrat au modèle et nomme les deux colonnes internes : en ajouter une sans la déclarer fait échouer la CI.
- **dbt impose les types, les tests imposent le contenu.** Les colonnes obligatoires gardent leur test `not_null`, sans contrainte en plus : la table fautive reste lisible dans le schéma à l'écart pour comprendre l'erreur.
- **La fraîcheur est un engagement écrit, pas un test.** L'outil compare `freshness` à l'heure actuelle, ce qui échouerait toujours sur des données simulées. Elle n'est pas mesurée tant qu'aucun run n'est programmé.
- **Ajouter T4 est un changement mineur.** `T4` et `TOS_GAMMA` ne sont pas dans les valeurs permises : les publier sans mettre à jour le contrat bloque la publication.
- **Un lecteur de Snowflake voit plus que les fichiers** : tous les statuts, `source_file`, `loaded_at`, et les quelques lignes d'une journée en retard (ADR 009).
- **Les droits de la table se déclarent avec `grants` de dbt**, en production seulement. D'après sa documentation, dbt aligne les droits sur la liste configurée : `TOP_DEVELOPER` doit y figurer aussi. À prouver avec le Write-Audit-Publish.
- **`datacontract-cli` reste dans un environnement Python à part.** Son connecteur Snowflake doit être inférieur à 5.2, le projet utilise la 5.4.0.

## Vérifié sur Snowflake

Essais du 2 janvier 2027 dans `TOP_DEV`, rôle `TOP_DEVELOPER`, dbt 2.0.20 et `datacontract-cli` 1.3.1.

| Cas | Résultat |
|-----|----------|
| Les trois tables reconstruites sous contrat, trois jours de dépôts | Contenu identique à avant (`HASH_AGG`) |
| Vue `silver_tic_moves` désactivée | Non créée |
| Numéro de conteneur de 12 caractères | Construction refusée par Snowflake, la table précédente reste en place |
| `ended_at_utc` en `TIMESTAMP_TZ`, `gross_weight_kg` en texte | Construction refusée par dbt avant tout calcul |
| `gross_weight_kg` en `NUMBER(12,4)` | **Accepté, et arrondi à deux décimales sans erreur** |
| `datacontract test` | 57 contrôles réussis sur trois jours, puis sur les 30 journées d'octobre (334 972 mouvements) |
| Contrat faussé exprès : longueur, valeur permise, règle sur les dates, colonne obligatoire | Échec dans les quatre cas |

`datacontract-cli` accepte un `TIMESTAMP_TZ` là où le contrat annonce un `TIMESTAMP_NTZ` : seul le contrat dbt arrête ce cas. Son `lint` accepte aussi un champ qui n'existe pas dans la version déclarée.

Non vérifié : la lecture par `TOP_CDP_READER` et les droits posés par `grants`, qui attendent `TOP_ANALYTICS`, et le contrôle des fichiers dans S3, qui attend l'exporteur.

## Sources

- [Contrats de modèles dbt](https://docs.getdbt.com/docs/mesh/govern/model-contracts)
- [`latest_version_pointer`](https://docs.getdbt.com/reference/resource-configs/latest_version_pointer)
- [`grants`](https://docs.getdbt.com/reference/resource-configs/grants)
- [Open Data Contract Standard](https://bitol-io.github.io/open-data-contract-standard/latest/)
- [Niveaux de service dans `datacontract-cli`](https://docs.datacontract.com/service-levels)
