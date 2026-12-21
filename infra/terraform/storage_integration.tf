# Liaison Snowflake - S3 pour le chargement (ADR 004, décision du J6, 21 décembre 2026).
# Snowflake lit landing/ en endossant un rôle IAM dédié : aucune clé AWS n'est stockée dans Snowflake.
# L'intégration est créée avant le rôle IAM : Snowflake ne vérifie pas que le rôle existe à la création,
# et la relation de confiance du rôle a besoin de l'utilisateur IAM et de l'ID externe que Snowflake
# attribue à l'intégration (describe_output). Un seul apply suffit.

data "aws_caller_identity" "current" {}

locals {
  landing_prefix         = "landing"
  snowflake_s3_role_name = "ostrea-terminals-snowflake-landing"
  snowflake_s3_role_arn  = "arn:aws:iam::${data.aws_caller_identity.current.account_id}:role/${local.snowflake_s3_role_name}"
  # Créée une fois par un administrateur (bootstrap/aws_boundary_policy.json) : plafond de tout rôle du projet.
  iam_boundary_arn = "arn:aws:iam::${data.aws_caller_identity.current.account_id}:policy/ostrea-terminals-boundary"
}

# Exige CREATE INTEGRATION pour TOP_TERRAFORM (bootstrap/snowflake.sql, étape 4).
resource "snowflake_storage_integration_aws" "landing" {
  name                      = "TOP_S3_LANDING"
  comment                   = "Lecture seule de landing/ dans le bucket des dépôts"
  enabled                   = true
  storage_provider          = "S3"
  storage_allowed_locations = ["s3://${aws_s3_bucket.data.bucket}/${local.landing_prefix}/"]
  storage_aws_role_arn      = local.snowflake_s3_role_arn
}

resource "aws_iam_role" "snowflake_landing" {
  name        = local.snowflake_s3_role_name
  description = "Endossé par Snowflake (intégration TOP_S3_LANDING) pour lire landing/"

  # Sans ce boundary, data-engineer-dev ne peut ni créer le rôle ni lui donner de politique.
  permissions_boundary = local.iam_boundary_arn

  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Principal = { AWS = snowflake_storage_integration_aws.landing.describe_output[0].iam_user_arn }
      Action    = "sts:AssumeRole"
      Condition = {
        StringEquals = { "sts:ExternalId" = snowflake_storage_integration_aws.landing.describe_output[0].external_id }
      }
    }]
  })
}

# Lecture seule : le chargement n'écrit ni ne supprime jamais rien dans landing/ (accord d'interface).
resource "aws_iam_role_policy" "snowflake_landing_read" {
  name = "lecture-landing"
  role = aws_iam_role.snowflake_landing.id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Sid      = "LireLesDepots"
        Effect   = "Allow"
        Action   = ["s3:GetObject", "s3:GetObjectVersion"]
        Resource = "${aws_s3_bucket.data.arn}/${local.landing_prefix}/*"
      },
      {
        Sid      = "ListerLanding"
        Effect   = "Allow"
        Action   = ["s3:ListBucket", "s3:GetBucketLocation"]
        Resource = aws_s3_bucket.data.arn
        Condition = {
          StringLike = { "s3:prefix" = ["${local.landing_prefix}/*"] }
        }
      },
    ]
  })
}

# Le stage est créé par le chargeur avec TOP_LOADER : il lui faut USAGE sur l'intégration.
resource "snowflake_grant_privileges_to_account_role" "loader_integration_usage" {
  account_role_name = snowflake_account_role.this["TOP_LOADER"].name
  privileges        = ["USAGE"]

  on_account_object {
    object_type = "INTEGRATION"
    object_name = snowflake_storage_integration_aws.landing.name
  }
}
