# ADR 008 - Environnement de développement

Statut : accepté le 17 décembre 2026, complété le 29 décembre 2026 (stock initial) et le 2 janvier 2027 (propriété des schémas échangés)

## Contexte

Les modèles dbt s'appuient sur des fonctions propres à Snowflake : `VARIANT` et `FLATTEN` pour le JSON de Beta, `CONVERT_TIMEZONE` pour la journée d'exploitation, `QUALIFY` pour le dédoublonnage.

Trois contraintes pèsent sur le choix :

- le budget est de 10 à 30 crédits pour tout le projet ;
- une seule personne développe, sur deux postes Windows ;
- une session de développement ne doit pas pouvoir abîmer la production.

## Options

### Moteur de développement

| Option | Pour | Contre |
|--------|------|--------|
| A. Snowflake directement | Même moteur et mêmes fonctions qu'en production | Chaque essai consomme des crédits |
| B. DuckDB en local, Snowflake en production | Gratuit, hors ligne | Deux dialectes SQL à entretenir, fuseaux et JSON non testés sur le vrai moteur |
| C. Une base Snowflake clonée par poste | Isolation complète | Inutile pour une seule personne, plus d'objets à gérer |

### Données lues en développement

| Option | Pour | Contre |
|--------|------|--------|
| A. Trois jours par défaut, période réglable | Peu de lecture, cas difficile toujours couvert | Les KPI de stock sont faux sur trois jours |
| B. Tout l'historique | Même volume qu'en production | Deux mois relus à chaque essai |

## Décision

1. **Snowflake pour tous les environnements.**

| Environnement | Schémas | Rôle | Lancé par |
|---------------|---------|------|-----------|
| `dev` | `DBT_ALAN_*`, dans la base `TOP_DEV` | `TOP_DEVELOPER` | Moi ou Claude Code |
| `ci` | Aucun au Sprint 1, à décider au Sprint 6 | À décider au Sprint 6 | GitHub Actions |
| `prod` | Schémas finaux de `TOP_ANALYTICS` | `TOP_LOADER` pour le chargement, `TOP_TRANSFORMER` pour dbt | Utilisateur de service |

2. **Trois jours de données par défaut en développement**, du 24 au 26 octobre 2026. La période contient le changement d'heure du 25. Une variable dbt l'élargit au besoin.
3. **La protection de la production est un privilège, pas une consigne.** `TOP_DEVELOPER` possède ses schémas `DBT_ALAN_*` et n'a que la lecture ailleurs. Ils sont dans une base à part, `TOP_DEV` : avec le droit de créer des schémas dans `TOP_ANALYTICS`, il pourrait y créer `SILVER` ou `GOLD` avant la production.
4. **Les schémas de production appartiennent à `TOP_TERRAFORM`.** `TOP_LOADER` et `TOP_TRANSFORMER` y créent des tables et des vues, mais ne peuvent pas supprimer un schéma. Exception fixée par l'ADR 009 : `SILVER`, `GOLD` et leurs schémas `__WAP` appartiennent à `TOP_TRANSFORMER`, parce que le `SWAP` qui les publie exige leur propriété. `AUDIT` reste à `TOP_TERRAFORM`.

### Deux postes

| Élément | Règle |
|---------|-------|
| Code | GitHub seulement, même chemin sur les deux postes |
| Clé RSA | Une par poste, sur le même utilisateur Snowflake |
| `.venv`, `.env`, `profiles.yml` | Propres à chaque poste, jamais partagés |
| Schémas `DBT_ALAN_*` | Communs aux deux postes, donc un seul poste lance dbt à la fois |
| État Terraform | Backend S3 avec verrou (`use_lockfile = true`), versioning du bucket activé, jamais en local |

Le verrou par table DynamoDB n'est pas retenu : la documentation de Terraform l'annonce comme obsolète.

## Limiter les crédits

- `dbt parse` et `dbt lint` avant tout `dbt build` : ces deux commandes n'utilisent pas de warehouse.
- `--select` sur le modèle en cours, jamais tout le projet par réflexe.
- Warehouse XS, arrêt automatique après 60 secondes, resource monitor dédié au projet.

Estimation : une séance avec 30 minutes de warehouse allumé coûte 0,5 crédit, environ 2 USD. Trente séances en coûtent 15.

## Conséquences

- Le filtre de période s'applique dans les modèles staging, sur la journée couverte par le fichier, et seulement quand la cible est `dev`. Un test vérifie que la production n'est pas filtrée.
- Exception : le stock initial est toujours lu en entier. Il n'existe que pour la journée du 1er octobre ; filtré, il serait vide en `dev` et ses tests passeraient sans rien vérifier.
- L'occupation du parc a besoin de tout l'historique depuis le 1er octobre. Pour la développer, il faut élargir la période.
- Le bucket de l'état Terraform est créé à la main, avant le premier `terraform init`. C'est une étape du bootstrap documenté.
- La CI du Sprint 1 ne se connecte pas à Snowflake : `pytest`, `dbt parse` et `dbt lint`. La création d'un environnement par pull request reste à décider au Sprint 6.

## Sources

- [Backend S3 de Terraform](https://developer.hashicorp.com/terraform/language/backend/s3)
