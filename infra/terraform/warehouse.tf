# Créé par le bootstrap : affecter un resource monitor exige ACCOUNTADMIN.
# Terraform l'importe puis gère sa taille et son arrêt automatique.
import {
  to = snowflake_warehouse.top_wh
  id = "\"TOP_WH\""
}

resource "snowflake_warehouse" "top_wh" {
  name           = "TOP_WH"
  comment        = "Warehouse unique du projet : chargement, dbt et développement"
  warehouse_size = "XSMALL"
  auto_suspend   = 60
  auto_resume    = "true"

  lifecycle {
    prevent_destroy = true
    ignore_changes  = [resource_monitor]
  }
}
