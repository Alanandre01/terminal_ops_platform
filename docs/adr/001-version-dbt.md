# ADR 001 - Version de dbt

Statut : accepté le 17 décembre 2026

## Contexte

dbt transforme les données de la couche brute jusqu'à la Gold. Le projet dure jusqu'à la fin mars 2027 environ et utilise les contrats de modèles, les versions de modèles, les snapshots, les unit tests et les stratégies incrémentales `merge` et `microbatch`.

dbt existe en deux générations :

- dbt v1, écrite en Python (`dbt-core` et `dbt-snowflake`), dernière version stable 1.12.8 ;
- dbt v2, réécrite en Rust, disponible depuis le 14 septembre 2026, dernière version stable 2.0.20. Elle existe en deux distributions : `dbt` et `dbt-oss`.

La 1.11 n'est plus supportée après le 18 décembre 2026. Elle est écartée.

## Options

| Critère | A. dbt Core 1.12 | B. dbt v2, `dbt` | C. dbt v2, `dbt-oss` |
|---------|------------------|------------------|----------------------|
| Support actif | Jusqu'au 15 juillet 2027 | Jusqu'au 13 septembre 2027 | Jusqu'au 13 septembre 2027 |
| Licence | Apache 2.0 | Propriétaire, usage local gratuit et sans compte | Apache 2.0 |
| `dbt_utils`, `dbt-audit-helper`, Elementary | Compatibles | Compatibles (`require-dbt-version` inférieur à 3.0.0) | Compatibles |
| Linting SQL | `sqlfluff` et son templater dbt | `dbt lint`, qui lit le fichier `.sqlfluff` | Aucun outil stable : `dbt lint` est refusé |
| Dépendances Python | `dbt-core`, l'adaptateur et leurs dépendances | Aucune, un seul exécutable | Aucune, un seul exécutable |
| Recul | Plusieurs années | Trois mois, correctifs fréquents | Trois mois, correctifs fréquents |

`sqlfluff-templater-dbt` exige `dbt-core` inférieur à 2. Le templater `sqlfluff` prévu pour la v2 est expérimental.

datacontract-cli ne dépend pas de dbt et ne départage pas les options.

## Vérification

Essai du 17 décembre 2026 sur un mini-projet : un seed, un modèle incrémental `merge` en deux versions sous contrat (la première avec une `deprecation_date`), un modèle `microbatch` avec `lookback`, un snapshot, un unit test et deux tests de colonne.

| Test | Résultat |
|------|----------|
| `dbt parse` en 2.0.20, profil Snowflake | Réussi |
| `dbt build` en 2.0.20, sur DuckDB | 10 éléments sur 10 réussis |
| `dbt parse` en 1.12.8, même projet | Réussi |
| Installation de la 2.0.20 sous Windows, Python 3.12 | Réussie |

L'exécution sur Snowflake est décrite plus bas.

## Décision

Option B : dbt v2, distribution `dbt`, figée en 2.0.20 dans `requirements.txt` et dans l'image Airflow.

Le projet part de zéro : il n'y a aucun code à migrer, et commencer sur l'ancienne génération créerait une migration à faire plus tard. Les fonctions nécessaires ont passé l'essai.

## Conséquences

- `dbt-core`, `dbt-snowflake`, `sqlfluff` et `sqlfluff-templater-dbt` sortent de `requirements.txt`. `dbt-core` et `dbt` ne doivent pas être installés dans le même venv : le venv est à recréer sur chaque poste.
- `dbt lint` remplace `sqlfluff`, en local et dans la CI. Les règles restent dans `.sqlfluff`.
- La version est la même en local et dans l'image Airflow. Elle ne change que par pull request, avec un `dbt build` complet.
- Au premier lancement, dbt v2 télécharge le pilote de connexion à Snowflake. L'image Airflow et la CI ont besoin de cet accès réseau.
- La licence propriétaire n'empêche pas de lancer le projet gratuitement. Le code du repo n'en dépend pas.
- Repli : si une fonction échoue sur Snowflake, revenir à dbt Core 1.12. Les modèles de l'essai passent dans les deux versions ; il faudrait remettre `sqlfluff`.

## Vérification sur Snowflake (17 décembre 2026)

Essai avec dbt 2.0.20, le rôle `TOP_DEVELOPER` et la clé RSA du PC 2.

| Test | Résultat |
|------|----------|
| `dbt debug` | Connexion réussie |
| Modèle incrémental `merge` sous contrat, exécuté deux fois | 3 lignes après chaque exécution, statut mis à jour par un `MERGE` |
| Modèle dont une colonne n'a pas le type du contrat | Refusé, aucune table créée |

Reste à faire : `dbt debug` sur le PC 1. Les snapshots et `microbatch` seront exécutés sur Snowflake au sprint qui les utilise.

## Sources

- [Versions de dbt et dates de support](https://docs.getdbt.com/docs/dbt-versions/core)
- [Guide de passage à la v2](https://docs.getdbt.com/docs/dbt-versions/dbt-upgrade/upgrading-to-v2)
- [Comparaison de dbt et dbt-oss](https://docs.getdbt.com/blog/comparing-dbt-and-dbt-oss)
- [sqlfluff-templater-dbt](https://pypi.org/project/sqlfluff-templater-dbt/)
