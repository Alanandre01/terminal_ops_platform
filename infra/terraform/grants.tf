# --- Warehouse ---------------------------------------------------------------

resource "snowflake_grant_privileges_to_account_role" "warehouse_usage" {
  for_each = toset(["TOP_LOADER", "TOP_TRANSFORMER", "TOP_DEVELOPER", "TOP_CDP_READER"])

  account_role_name = snowflake_account_role.this[each.key].name
  privileges        = ["USAGE"]

  on_account_object {
    object_type = "WAREHOUSE"
    object_name = snowflake_warehouse.top_wh.name
  }
}

# --- Bases -------------------------------------------------------------------

locals {
  database_usage = {
    loader_raw            = { role = "TOP_LOADER", database = snowflake_database.raw.name }
    transformer_raw       = { role = "TOP_TRANSFORMER", database = snowflake_database.raw.name }
    transformer_analytics = { role = "TOP_TRANSFORMER", database = snowflake_database.analytics.name }
    developer_raw         = { role = "TOP_DEVELOPER", database = snowflake_database.raw.name }
    developer_analytics   = { role = "TOP_DEVELOPER", database = snowflake_database.analytics.name }
    # USAGE sur la base seulement : l'accès au schéma suit la publication, et la table est ouverte une par une (ADR 006, 009).
    cdp_reader_analytics = { role = "TOP_CDP_READER", database = snowflake_database.analytics.name }
  }
}

resource "snowflake_grant_privileges_to_account_role" "database_usage" {
  for_each = local.database_usage

  account_role_name = snowflake_account_role.this[each.value.role].name
  privileges        = ["USAGE"]

  on_account_object {
    object_type = "DATABASE"
    object_name = each.value.database
  }
}

# TOP_DEVELOPER crée ses schémas, et seulement dans TOP_DEV.
resource "snowflake_grant_privileges_to_account_role" "developer_dev" {
  account_role_name = snowflake_account_role.this["TOP_DEVELOPER"].name
  privileges        = ["USAGE", "CREATE SCHEMA"]

  on_account_object {
    object_type = "DATABASE"
    object_name = snowflake_database.dev.name
  }
}

# --- Écriture : uniquement les rôles de production -----------------------------

resource "snowflake_grant_privileges_to_account_role" "loader_raw_schemas" {
  for_each = snowflake_schema.raw

  account_role_name = snowflake_account_role.this["TOP_LOADER"].name
  privileges        = ["USAGE", "CREATE TABLE", "CREATE STAGE", "CREATE FILE FORMAT"]

  on_schema {
    schema_name = each.value.fully_qualified_name
  }
}

resource "snowflake_grant_privileges_to_account_role" "transformer_analytics_schemas" {
  for_each = snowflake_schema.analytics

  account_role_name = snowflake_account_role.this["TOP_TRANSFORMER"].name
  privileges        = ["USAGE", "CREATE TABLE", "CREATE VIEW"]

  on_schema {
    schema_name = each.value.fully_qualified_name
  }
}

# --- Lecture -------------------------------------------------------------------

locals {
  read_schemas = merge(
    { for k, s in snowflake_schema.raw : "TOP_TRANSFORMER/RAW/${k}" => { role = "TOP_TRANSFORMER", schema = s.fully_qualified_name } },
    { for k, s in snowflake_schema.raw : "TOP_DEVELOPER/RAW/${k}" => { role = "TOP_DEVELOPER", schema = s.fully_qualified_name } },
    { for k, s in snowflake_schema.analytics : "TOP_DEVELOPER/ANALYTICS/${k}" => { role = "TOP_DEVELOPER", schema = s.fully_qualified_name } },
  )
}

resource "snowflake_grant_privileges_to_account_role" "read_schema_usage" {
  for_each = local.read_schemas

  account_role_name = snowflake_account_role.this[each.value.role].name
  privileges        = ["USAGE"]

  on_schema {
    schema_name = each.value.schema
  }
}

# Les tables et les vues n'existent pas encore : droits sur les objets futurs.
resource "snowflake_grant_privileges_to_account_role" "read_future_tables" {
  for_each = local.read_schemas

  account_role_name = snowflake_account_role.this[each.value.role].name
  privileges        = ["SELECT"]

  on_schema_object {
    future {
      object_type_plural = "TABLES"
      in_schema          = each.value.schema
    }
  }
}

resource "snowflake_grant_privileges_to_account_role" "read_future_views" {
  for_each = local.read_schemas

  account_role_name = snowflake_account_role.this[each.value.role].name
  privileges        = ["SELECT"]

  on_schema_object {
    future {
      object_type_plural = "VIEWS"
      in_schema          = each.value.schema
    }
  }
}
