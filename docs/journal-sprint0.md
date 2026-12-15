# Journal Sprint 0 : terminal_ops_platform

Journal tenu par Alan. Il ne contient aucune valeur de secret : seulement des noms de variables, des chemins et des décisions.

## Règles de travail

- L'IA rédige et exécute, Alan décide et relit.
- Toute modification du repo passe par une branche et une PR (règle 8 de `CLAUDE.md`).
- Aucun secret dans le repo, les journaux ou les conversations.
- Le rôle Snowflake par défaut est `SYSADMIN`, jamais `ACCOUNTADMIN`.

## Postes et chemins

| Poste | Chemin du repo | OneDrive |
|---|---|---|
| PC 1 | `C:\Users\alana\Documents\de-leaning\terminal_ops_platform` | non |
| PC 2 (alan-pcp) | `C:\Users\alana\Documents\de-leaning\terminal_ops_platform` | non synchronisé |

Le PC 2 a d'abord reçu le repo dans `C:\Users\alana\OneDrive\Documents\de-leaning\...`, un dossier marqué OneDrive mais non synchronisé. Une migration hors d'OneDrive était prévue. Les deux postes doivent ensuite partager le même chemin.

## J1 : sécurité du PC 1

À compléter : date et résultat du contrôle initial. Point acquis : le mot de passe Snowflake a été changé le 14 décembre 2026.

## J2a : poste de travail et repo (PC 2)

**Sécurité**
- Variable utilisateur `SNOWFLAKE_PASSWORD` supprimée.
- Anciens mots de passe retirés de `airflow-sirene\.env`, de `sirene_nantes\.claude\settings.local.json` (7 autorisations) et de `~/.dbt/profiles.yml`.
- `snowflake.txt` garde une ancienne valeur. Elle ne donne plus accès, puisque le mot de passe a changé.

**Clé RSA**
- Le PC 2 partageait la clé du PC 1 (même empreinte pour `RSA_PUBLIC_KEY`).
- Nouvelle clé générée dans `C:\Users\alana\.snowflake\keys\rsa_key_pc2.p8`, hors d'OneDrive, enregistrée dans `RSA_PUBLIC_KEY_2`.
- Connexion testée avec cette clé seule, sans mot de passe.
- La session de test s'est ouverte en `ACCOUNTADMIN`, ce qui contredit la règle du repo. Voir J2b.
- Erreur corrigée : j'avais écrit que la clé du PC 2 était copiée dans OneDrive. C'était faux, OneDrive ne synchronise pas sur ce poste.

**Repo**
- Repo public `Alanandre01/terminal_ops_platform`, branche par défaut `main`.
- Commits : `.gitignore`, squelette du repo, `CLAUDE.md` et README minimal, `requirements.txt` et `.env.example`, puis une relecture de style du README et des commentaires du `.gitignore` (voulue).
- Protection de `main` : PR obligatoire, 0 approbation, règles appliquées aux administrateurs, force push et suppression interdits. Aucun contrôle d'état obligatoire, faute de CI.
- Preuve : un push direct sur `main` est refusé avec `GH006`.
- Règle 8 (branche + PR) ajoutée à `CLAUDE.md` par la PR n° 1, fusionnée (commit `183c7bf`).

**Outils**
- Python 3.12.10 installé et laissé comme version par défaut de `py`. Décision d'Alan.
- Terraform 1.17.3 installé par winget. L'ancienne 1.6.0 était dans le PATH machine et passait avant la nouvelle : retirée par script administrateur, vérifiée dans une nouvelle session.
- dbt 1.12.8 avec dbt-snowflake 1.12.6 (`pip check` propre), Docker 29.5.2, AWS CLI 2.34.40 (accès S3 vérifié), Git 2.38.1, gh 2.88.1.

## J2b : poste de travail (PC 1), 2026-12-15

**Sécurité** : aucun mot de passe trouvé dans les fichiers contrôlés, aucune variable `SNOWFLAKE_PASSWORD` dans les trois portées.

**Versions** : Python 3.12 par défaut, Terraform 1.17.3, dbt aligné sur le PC 2. Docker, AWS CLI, Git et gh sont plus récents que sur le PC 2 :

| Outil | PC 1 | PC 2 |
|---|---|---|
| Python (`py` par défaut) | 3.12.10 | 3.12.10 |
| Terraform | 1.17.3 | 1.17.3 |
| dbt-core / dbt-snowflake | 1.12.8 / 1.12.6 | 1.12.8 / 1.12.6 |
| Docker | 29.6.2 | 29.5.2 |
| AWS CLI | 2.35.12 | 2.34.40 |
| Git | 2.51.0 | 2.38.1 |
| gh | 2.98.0 | 2.88.1 |

**Repo** : cloné d'abord dans `C:\projets`, puis déplacé dans `C:\Users\alana\Documents\de-leaning\terminal_ops_platform` à ma demande. Identité Git locale en adresse `noreply`. Venv recréé avec Python 3.12, `pip check` propre.

**Clé RSA**
- Nouvelle clé générée pour le PC 1 et enregistrée dans `RSA_PUBLIC_KEY`. Elle remplace la clé qui était partagée avec le PC 2.
- Connexion, dbt, Terraform et Airflow validés avec la nouvelle clé.
- Décision : je garde les anciennes clés, y compris les 4 copies locales et celle d'OneDrive. Elles ne sont plus enregistrées dans Snowflake, donc elles n'ouvrent plus d'accès. À contrôler : `DESC USER ALANANDRE19`, empreintes `RSA_PUBLIC_KEY_FP` et `RSA_PUBLIC_KEY_2_FP`.

**Rôle par défaut** : passé de `ACCOUNTADMIN` à `SYSADMIN`, vérifié par une nouvelle connexion.

**Reste à décider** : `DEFAULT_SECONDARY_ROLES`. Avec `ALL`, la session garde les droits d'`ACCOUNTADMIN` même en `SYSADMIN`. Recommandation : `ALTER USER ALANANDRE19 SET DEFAULT_SECONDARY_ROLES = ();`

## Points ouverts

- Migration du PC 2 hors d'OneDrive (copie seulement, ancien dossier gardé quelques semaines).
- Décision sur `DEFAULT_SECONDARY_ROLES`.
- Vider `C:\projets` sur le PC 1 si le repo déplacé s'ouvre bien et que `git status` est propre.
- Ajouter le contrôle d'état obligatoire sur `main` avec le premier workflow CI.
- Compléter J1.
