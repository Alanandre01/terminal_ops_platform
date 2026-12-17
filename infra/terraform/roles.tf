locals {
  roles = {
    TOP_LOADER      = "Charge les dépôts dans TOP_RAW"
    TOP_TRANSFORMER = "Lance dbt en production dans TOP_ANALYTICS"
    TOP_DEVELOPER   = "Développement dans TOP_DEV, lecture seule ailleurs"
    TOP_CDP_READER  = "Équipe CDP : lecture de la Silver (droits au Sprint 3)"
    TOP_BI_READER   = "Reporting : lecture de la Gold (droits au Sprint 4)"
  }
}

resource "snowflake_account_role" "this" {
  for_each = local.roles

  name    = each.key
  comment = each.value
}

# Convention Snowflake : tout rôle remonte à SYSADMIN.
resource "snowflake_grant_account_role" "to_sysadmin" {
  for_each = local.roles

  role_name        = snowflake_account_role.this[each.key].name
  parent_role_name = "SYSADMIN"
}

resource "snowflake_grant_account_role" "developer_to_user" {
  role_name = snowflake_account_role.this["TOP_DEVELOPER"].name
  user_name = var.snowflake_user
}

resource "snowflake_grant_account_role" "to_service" {
  for_each = toset(["TOP_LOADER", "TOP_TRANSFORMER"])

  role_name = snowflake_account_role.this[each.key].name
  user_name = snowflake_service_user.top_service.name
}
