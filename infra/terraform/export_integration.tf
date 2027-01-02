# Liaison Snowflake - S3 pour l'export du contrat (ADR 007).
# Une intégration et un rôle IAM à part : le chargement ne peut pas écrire dans cdp_export/,
# et l'export ne peut ni lire ni écrire dans landing/.
# Deux barrières indépendantes : storage_allowed_locations côté Snowflake, la politique du rôle côté AWS.

locals {
  export_prefix                 = "cdp_export"
  snowflake_s3_export_role_name = "ostrea-terminals-snowflake-cdp-export"
  snowflake_s3_export_role_arn  = "arn:aws:iam::${data.aws_caller_identity.current.account_id}:role/${local.snowflake_s3_export_role_name}"
}

resource "snowflake_storage_integration_aws" "cdp_export" {
  name                      = "TOP_S3_CDP_EXPORT"
  comment                   = "Export du contrat vers cdp_export/, seul préfixe autorisé"
  enabled                   = true
  storage_provider          = "S3"
  storage_allowed_locations = ["s3://${aws_s3_bucket.data.bucket}/${local.export_prefix}/"]
  storage_aws_role_arn      = local.snowflake_s3_export_role_arn
}

resource "aws_iam_role" "snowflake_cdp_export" {
  name        = local.snowflake_s3_export_role_name
  description = "Endossé par Snowflake (intégration TOP_S3_CDP_EXPORT) pour écrire dans cdp_export/"

  # Le boundary doit déjà autoriser cdp_export/ (bootstrap/aws_boundary_policy.json), sinon l'export est refusé.
  permissions_boundary = local.iam_boundary_arn

  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Principal = { AWS = snowflake_storage_integration_aws.cdp_export.describe_output[0].iam_user_arn }
      Action    = "sts:AssumeRole"
      Condition = {
        StringEquals = { "sts:ExternalId" = snowflake_storage_integration_aws.cdp_export.describe_output[0].external_id }
      }
    }]
  })
}

# Écriture, et lecture pour contrôler le fichier après l'export. Pas de s3:DeleteObject : un fichier livré
# est remplacé sur place, jamais supprimé (décision 24 du Sprint 3).
resource "aws_iam_role_policy" "snowflake_cdp_export" {
  name = "export-cdp"
  role = aws_iam_role.snowflake_cdp_export.id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Sid      = "EcrireEtRelireLExport"
        Effect   = "Allow"
        Action   = ["s3:PutObject", "s3:GetObject"]
        Resource = "${aws_s3_bucket.data.arn}/${local.export_prefix}/*"
      },
      {
        Sid      = "ListerLExport"
        Effect   = "Allow"
        Action   = ["s3:ListBucket", "s3:GetBucketLocation"]
        Resource = aws_s3_bucket.data.arn
        Condition = {
          StringLike = { "s3:prefix" = ["${local.export_prefix}/*"] }
        }
      },
    ]
  })
}

resource "snowflake_grant_privileges_to_account_role" "transformer_export_integration_usage" {
  account_role_name = snowflake_account_role.this["TOP_TRANSFORMER"].name
  privileges        = ["USAGE"]

  on_account_object {
    object_type = "INTEGRATION"
    object_name = snowflake_storage_integration_aws.cdp_export.name
  }
}
