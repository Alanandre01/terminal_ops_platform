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

  # Sans ces deux lignes, Snowflake choisit la génération 2 (1,35 crédit par heure en XS
  # sur AWS, contre 1) et la Query Acceleration, facturée hors du resource monitor.
  generation                = "1"
  enable_query_acceleration = "false"

  lifecycle {
    prevent_destroy = true
    ignore_changes  = [resource_monitor]
  }
}
