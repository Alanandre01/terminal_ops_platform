# ADR 004 - Ingestion dans Snowflake

Statut : accepté le 17 décembre 2026, complété le 28 décembre 2026 (fichiers au statut inconnu) et le 2 janvier 2027 (journée du 31 octobre)

## Contexte

Chaque terminal dépose cinq fichiers et un manifeste par jour dans S3, au plus tard à 4 h, heure de Paris (`docs/interface_agreement.md`). Il faut les charger dans `TOP_RAW` :

- après le contrôle du manifeste, parce qu'un dépôt non conforme est refusé en entier ;
- sans doublon si une journée est rejouée ;
- à faible coût, pour environ un million de mouvements sur deux mois.

Les KPI sont quotidiens. Personne n'attend les données dans la minute.

## Options

### Méthode de chargement

| Option | Pour | Contre |
|--------|------|--------|
| A. `COPY INTO` par jour | Part après le contrôle du manifeste, liste exacte des fichiers, se rejoue jour par jour | Utilise un warehouse |
| B. Snowpipe auto-ingest | Aucun warehouse, chargement continu | Charge chaque fichier dès son arrivée, donc avant le contrôle du manifeste |
| C. Tables externes | Aucun chargement | Plus lentes, rien n'est figé dans la couche brute |

Coût estimé sur les 61 jours simulés, à 3,90 USD le crédit :

| Option | Calcul | Coût |
|--------|--------|------|
| A, dans la même session que dbt | Environ 15 secondes de warehouse XS par jour | 0,25 crédit, 1 USD |
| A, avec un démarrage de warehouse à part | Environ 2 minutes facturées par jour | 2 crédits, 8 USD |
| B | 0,0037 crédit par Go, moins de 1 Go | Moins de 0,02 USD |

Snowpipe est le moins cher. L'écart est d'environ 1 USD sur tout le projet si le chargement et dbt s'enchaînent.

### Rejeu d'une journée déjà chargée

| Option | Pour | Contre |
|--------|------|--------|
| A. Ne rien faire, sauf rechargement explicite | Un fichier déposé ne change jamais, `COPY INTO` le saute | Deux chemins de code |
| B. Toujours supprimer puis recharger | Un seul chemin | Réécrit la couche brute sans raison |
| C. Ajouter, dédupliquer en Silver | Couche brute en ajout seul | Doublons, et comptages faussés |

### Forme des tables brutes

| Option | Pour | Contre |
|--------|------|--------|
| A. Une table par TOS et par flux, en texte | Une valeur mal formée se charge quand même, la valeur reçue est conservée | Conversion à faire dans le staging |
| B. Même découpage, colonnes typées | Types prêts à l'emploi | Une valeur invalide fait échouer tout le fichier |
| C. Tout en `VARIANT` | Structure unique | CSV plus pénibles à lire et à profiler |

## Décision

1. **`COPY INTO`, une exécution par journée.** Le contrôle avant chargement vaut plus que 1 USD, et un traitement quotidien n'a pas besoin de chargement continu. Le chargement et dbt s'enchaînent sur le même warehouse, pour ne payer qu'un démarrage.
2. **Un rejeu ordinaire ne change rien.** Une option de rechargement supprime les lignes du fichier puis le recharge avec `FORCE = TRUE`, dans une même transaction.
3. **Une table par TOS et par flux.** Alpha et Gamma arrivent en colonnes `VARCHAR`, Beta dans une colonne `VARIANT`.

## Déroulé d'un chargement

1. Trouver les manifestes de la journée, et ceux des journées précédentes pas encore chargés (dépôts tardifs et rectificatifs, jusqu'à J+7).
2. Contrôler en Python : présence, taille, nombre de lignes, SHA-256, en-tête attendu.
3. Lancer un `COPY INTO` par flux, avec la liste exacte des fichiers (`FILES`), `ON_ERROR = ABORT_STATEMENT` et le rôle `TOP_LOADER`.
4. Comparer le nombre de lignes chargées à `row_count`, fichier par fichier. Un écart est une erreur.

Chaque ligne brute porte le chemin complet du fichier (`METADATA$FILENAME`), son numéro de ligne (`METADATA$FILE_ROW_NUMBER`) et l'heure de chargement.

## Conséquences

- Snowflake garde l'historique de chargement 64 jours, moins que la durée du projet. Au-delà, `COPY INTO` peut sauter un fichier sans erreur. L'étape 4 le détecte, et le rechargement explicite le corrige.
- Les manifestes sont aussi chargés dans une table. Le contrôle de complétude par terminal et par jour s'appuie dessus.
- Toutes les versions d'un fichier sont conservées dans la couche brute. Le choix de la plus récente se fait en aval, selon l'ordre fixé par l'accord d'interface.
- Une colonne ajoutée en fin de ligne dans un CSV est ignorée par un `COPY INTO` qui sélectionne les colonnes par position. C'est le contrôle de l'en-tête, à l'étape 2, qui déclenche l'alerte.
- Si le besoin passait à quelques minutes de délai, Snowpipe redeviendrait le bon choix. Le contrôle du manifeste se ferait alors après le chargement.

## Vérifié au Sprint 1

Mesures et essais des 21 et 24 décembre 2026. Les estimations faites au moment de décider restent telles quelles plus haut.

- `DELETE` et `COPY INTO ... FORCE = TRUE` dans une même transaction : après un échec du comptage et un `ROLLBACK`, les anciennes lignes sont intactes (24 décembre, `ingestion/verify_reload.py`).
- Un `COPY INTO` annulé par `ROLLBACK` se recharge sans `FORCE` (21 décembre, `ingestion/verify_copy.py`).
- Durée mesurée : environ 15 secondes par dépôt sur un warehouse XS, soit 1 minute par journée de quatre dépôts, et non 15 secondes par journée (21 décembre, écarts entre les `LOGGED_AT` de `LOAD_LOG`).
- Coût de l'option A, estimé à partir de cette durée et du même prix du crédit : environ 1 crédit pour 61 journées, de l'ordre de 4 USD au lieu de 1. L'écart avec Snowpipe reste faible, la décision ne change pas.
- `COPY INTO` saute un fichier au statut inconnu quand trois délais dépassent 64 jours : depuis le dépôt du fichier, depuis le premier chargement de la table et, s'il a déjà été chargé, depuis ce chargement (documentation Snowflake, non testé). Le rechargement explicite accepte donc aussi un dépôt jamais chargé, en échec technique.

## Complément du 28 décembre 2026 : fichiers au statut inconnu

Les journées du 31 octobre au 30 novembre restent dans `landing/` jusqu'au shadow run, qui les charge une par une. Déposées le 21 décembre 2026, elles auront alors pu dépasser 64 jours (à partir du 23 février 2027) : `COPY INTO` les sauterait, et chaque dépôt demanderait un rechargement explicite.

| Option | Pour | Contre |
|--------|------|--------|
| A. Les charger tout de suite | Aucun changement de code | Le shadow run n'a plus rien à charger, et la couche brute contient des rectificatifs postérieurs à la journée rejouée |
| B. `LOAD_UNCERTAIN_FILES = TRUE` sur le chargement ordinaire | Supprime l'échéance, garde le chargement jour par jour | Non testable avant 64 jours |
| C. Ne rien changer | Aucun travail | Au-delà de l'échéance, un `--reload` par dépôt |

**Décision : B.** Un fichier connu comme chargé reste sauté. Au-delà de 64 jours, c'est `LOAD_LOG` qui empêche de reprendre un dépôt traité : un manifeste chargé ou refusé n'est plus candidat, et les noms de fichiers portent la version de leur manifeste, donc un autre manifeste ne peut pas les lister. Le rechargement explicite garde `FORCE = TRUE`, sans changement.

## Complément du 2 janvier 2027 : journée du 31 octobre

La journée du 31 octobre est chargée au Sprint 3 par `run_day.py`, pour prouver le passage de `landing/` à `cdp_export/` en une commande. Seules les journées du 1er au 30 novembre attendent le shadow run, qui garde ses 30 journées. La décision du 28 décembre ne change pas.

## Sources

- [COPY INTO table](https://docs.snowflake.com/en/sql-reference/sql/copy-into-table)
- [Historique de chargement](https://docs.snowflake.com/en/user-guide/data-load-considerations-load)
- [Coût de Snowpipe](https://docs.snowflake.com/en/release-notes/2025/other/2025-12-08-snowpipe-simplified-pricing)
