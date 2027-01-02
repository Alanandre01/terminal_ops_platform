# Journal des changements des contrats

Un fichier ODCS par version majeure. La décision est dans l'[ADR 006](../docs/adr/006-contrat.md).

## Règles de version

| Changement | Exemple | Version du contrat | Dans dbt et dans S3 |
|------------|---------|--------------------|---------------------|
| Majeur | Colonne renommée ou supprimée, type, grain ou unité changés | `2.0.0`, dans un nouveau fichier | Nouvelle version du modèle, `deprecation_date` sur l'ancienne, nouveau préfixe d'export |
| Mineur | Colonne ajoutée, nouvelle valeur de code documentée, nouveau terminal | `1.1.0` | Même modèle, même préfixe |
| Correctif | Description, exemple | `1.0.1` | Rien |

- Chaque changement est une pull request qui modifie le contrat et ajoute une entrée ici.
- Un changement majeur laisse les deux versions en service jusqu'à la `deprecation_date`.
- Modifier une règle de qualité est mineur si elle est assouplie ou ajoutée sans changer le sens d'une colonne.

## tic_moves

### 1.0.0 - 2 janvier 2027

Première version. Statut `draft` jusqu'à la première livraison dans `cdp_export/`.

- 18 colonnes de `silver_tic_moves_v1`, pour T1, T2 et T3.
- Fichiers Parquet des mouvements `COMPLETED`, par terminal et par journée d'exploitation.
- Engagement : J+1 à 6 h, heure de Paris, pour un dépôt arrivé à l'heure.
