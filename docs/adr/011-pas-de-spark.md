# ADR 011 - Pas de Spark dans ce projet

Statut : accepté le 9 décembre 2026, consigné le 17 décembre 2026

## Contexte

Le projet traite environ un million de mouvements sur deux mois. Les transformations sont des jointures, des dédoublonnages et des agrégats, exprimables en SQL. Spark est souvent demandé dans les offres de Data Engineer : la question de l'intégrer ici s'est posée.

## Options

| Option | Pour | Contre |
|--------|------|--------|
| A. Snowflake et dbt seulement | Un seul moteur à exploiter, suffisant pour ce volume | Pas de Spark dans ce projet |
| B. Un modèle Python dbt, exécuté par Snowpark | API proche de PySpark, sans infrastructure en plus | Un modèle Python dbt ne peut pas porter de contrat |
| C. Un job PySpark entre S3 et Snowflake | Pratique de Spark | Une brique de plus à installer, orchestrer et surveiller, sans gain à ce volume |

## Décision

Option A. Un warehouse Snowflake XS suffit pour ce volume. Ajouter Spark rendrait le pipeline plus complexe sans le rendre plus rapide ni plus fiable.

## Conséquences

- Le `MERGE` idempotent est celui de Snowflake, généré par les modèles incrémentaux dbt.
- Spark et Delta Lake sont pratiqués dans d'autres projets, sur des besoins qui les justifient.
- Le choix serait à revoir si les données ne tenaient plus dans une fenêtre de traitement raisonnable sur Snowflake, ou si un traitement devenait impossible à écrire en SQL.
