locals {
  raw_schemas = {
    TOS_ALPHA = "Dépôts du TOS Alpha (T1, T2), tels que reçus"
    TOS_BETA  = "Dépôts du TOS Beta (T3), tels que reçus"
    TOS_GAMMA = "Dépôts du TOS Gamma (T4), tels que reçus"
    LEGACY    = "Extraits de l'ancien reporting"
    INGESTION = "Manifestes des dépôts et journal de chargement"
  }

  # SILVER et SILVER__WAP ne sont pas ici : TOP_TRANSFORMER les possède et les échange à chaque
  # publication (ADR 009). Ils viennent de bootstrap/publication_schemas.sql.
  analytics_schemas = {
    STAGING      = "Vues dbt : une par flux source"
    INTERMEDIATE = "Vues dbt : étapes entre le staging et la Silver"
    REFERENCE    = "Seeds dbt : configuration, correspondances et référentiels"
    AUDIT        = "Journal des publications et des exports"
  }
}

resource "snowflake_database" "raw" {
  name                           = "TOP_RAW"
  comment                        = "Couche brute : données telles que reçues des TOS"
  drop_public_schema_on_creation = true

  lifecycle {
    prevent_destroy = true
  }
}

resource "snowflake_database" "analytics" {
  name                           = "TOP_ANALYTICS"
  comment                        = "Production : staging, Silver et Gold"
  drop_public_schema_on_creation = true

  lifecycle {
    prevent_destroy = true
  }
}

resource "snowflake_database" "dev" {
  name                           = "TOP_DEV"
  comment                        = "Développement : schémas DBT_ALAN_*"
  drop_public_schema_on_creation = true
}

# Accès géré : seul le propriétaire du schéma (TOP_TERRAFORM) accorde des droits,
# pas le propriétaire d'une table.
resource "snowflake_schema" "raw" {
  for_each = local.raw_schemas

  database            = snowflake_database.raw.name
  name                = each.key
  comment             = each.value
  with_managed_access = "true"
}

resource "snowflake_schema" "analytics" {
  for_each = local.analytics_schemas

  database            = snowflake_database.analytics.name
  name                = each.key
  comment             = each.value
  with_managed_access = "true"
}
