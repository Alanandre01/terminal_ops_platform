# Infrastructure

Objets Snowflake et S3 du projet. Décisions : ADR 004 (ingestion) et ADR 008 (environnements).

| Fichier | Contenu |
|---------|---------|
| `bootstrap/snowflake.sql` | Rôle `TOP_TERRAFORM`, warehouse `TOP_WH` et son plafond, lancé à la main en `ACCOUNTADMIN` |
| `bootstrap/aws_policy.json` | Droits S3 de l'utilisateur AWS, limités aux buckets `ostrea-terminals-*` |
| `databases.tf` | `TOP_RAW`, `TOP_ANALYTICS`, `TOP_DEV` et leurs schémas |
| `roles.tf`, `grants.tf` | Cinq rôles et leurs droits |
| `service_user.tf` | Utilisateur de service `TOP_SERVICE`, une clé RSA par poste |
| `warehouse.tf` | Taille et arrêt automatique de `TOP_WH` |
| `s3.tf` | Bucket des dépôts et de l'export |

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
| `TOP_LOADER` | Écriture | - | - |
| `TOP_TRANSFORMER` | Lecture | Écriture | - |
| `TOP_DEVELOPER` | Lecture | Lecture | Création de schémas |
| `TOP_CDP_READER`, `TOP_BI_READER` | - | Au Sprint 3 et au Sprint 4 | - |

`TOP_TERRAFORM` possède les bases et les schémas. Un rôle de production peut créer des tables, mais pas supprimer un schéma.
