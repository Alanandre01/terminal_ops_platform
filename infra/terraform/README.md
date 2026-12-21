# Infrastructure

Objets Snowflake et S3 du projet. Décisions : ADR 004 (ingestion) et ADR 008 (environnements).

| Fichier | Contenu |
|---------|---------|
| `bootstrap/snowflake.sql` | Rôle `TOP_TERRAFORM` et son droit `CREATE INTEGRATION`, warehouse `TOP_WH` et son plafond, lancé à la main en `ACCOUNTADMIN` |
| `bootstrap/aws_policy.json` | Droits de l'utilisateur AWS : S3 limité aux buckets `ostrea-terminals-*`, rôles IAM `ostrea-terminals-*` seulement sous le boundary |
| `bootstrap/aws_boundary_policy.json` | Boundary `ostrea-terminals-boundary` : plafond de tout rôle IAM du projet (lecture de `landing/`) |
| `databases.tf` | `TOP_RAW`, `TOP_ANALYTICS`, `TOP_DEV` et leurs schémas (dont `TOP_RAW.INGESTION` : manifestes et journal de chargement) |
| `roles.tf`, `grants.tf` | Cinq rôles et leurs droits |
| `service_user.tf` | Utilisateur de service `TOP_SERVICE`, une clé RSA par poste |
| `warehouse.tf` | Taille et arrêt automatique de `TOP_WH` |
| `s3.tf` | Bucket des dépôts et de l'export |
| `storage_integration.tf` | Intégration `TOP_S3_LANDING` et rôle IAM `ostrea-terminals-snowflake-landing` : Snowflake lit `landing/`, en lecture seule |

## Première installation

1. Avec un administrateur AWS, attacher `bootstrap/aws_policy.json` à l'utilisateur qui lance Terraform.
2. Créer le bucket de l'état :

```powershell
aws s3api create-bucket --bucket ostrea-terminals-tfstate --region eu-west-1 --create-bucket-configuration LocationConstraint=eu-west-1
```

```powershell
aws s3api put-bucket-versioning --bucket ostrea-terminals-tfstate --versioning-configuration Status=Enabled
```

```powershell
aws s3api put-public-access-block --bucket ostrea-terminals-tfstate --public-access-block-configuration BlockPublicAcls=true,IgnorePublicAcls=true,BlockPublicPolicy=true,RestrictPublicBuckets=true
```

3. Lancer `bootstrap/snowflake.sql` dans Snowsight.
4. Copier `terraform.tfvars.example` en `terraform.tfvars` et renseigner les valeurs.

## Ajout du 21 décembre 2026 : lecture de S3 par Snowflake

Sur un compte déjà installé, avant le `terraform apply` qui crée l'intégration :

1. Dans Snowsight, en `ACCOUNTADMIN`, lancer l'étape 4 de `bootstrap/snowflake.sql` (`GRANT CREATE INTEGRATION ON ACCOUNT TO ROLE TOP_TERRAFORM`).
2. Avec un administrateur AWS, créer la politique gérée `ostrea-terminals-boundary` à partir de `bootstrap/aws_boundary_policy.json` (nom exact : Terraform construit son ARN).
3. Toujours en administrateur, remplacer la politique `TopProjectBuckets` de l'utilisateur qui lance Terraform par la nouvelle version de `bootstrap/aws_policy.json`.

Le boundary empêche l'escalade de droits : l'utilisateur de Terraform ne peut créer un rôle `ostrea-terminals-*`, ni lui donner une politique, que si ce boundary y est posé, et il ne peut ni retirer un boundary, ni modifier le boundary ou sa propre politique. Un rôle ne dépasse donc jamais la lecture de `landing/`. L'export du contrat vers `cdp_export/` (Sprint 3) demandera d'élargir le boundary, par un administrateur.

L'intégration est créée avant le rôle IAM, dans le même `apply` : la relation de confiance du rôle reprend l'utilisateur IAM et l'ID externe que Snowflake attribue à l'intégration.

## Utilisation

```powershell
terraform init
```

```powershell
terraform plan
```

`terraform apply` se lance à la main, après relecture du plan. L'état est dans S3 avec un verrou : deux postes ne peuvent pas appliquer en même temps.

## Droits

| Rôle | `TOP_RAW` | `TOP_ANALYTICS` | `TOP_DEV` |
|------|-----------|-----------------|-----------|
| `TOP_LOADER` | Écriture, et `USAGE` sur l'intégration `TOP_S3_LANDING` | - | - |
| `TOP_TRANSFORMER` | Lecture | Écriture | - |
| `TOP_DEVELOPER` | Lecture | Lecture | Création de schémas |
| `TOP_CDP_READER`, `TOP_BI_READER` | - | Au Sprint 3 et au Sprint 4 | - |

`TOP_TERRAFORM` possède les bases et les schémas. Un rôle de production peut créer des tables, mais pas supprimer un schéma.
