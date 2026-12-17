# Clés publiques de TOP_SERVICE, une par poste. Une clé publique n'est pas un secret :
# la versionner garantit le même plan sur les deux postes.
locals {
  service_public_keys = {
    pc1 = null # à générer sur le PC 1
    pc2 = "MIIBIjANBgkqhkiG9w0BAQEFAAOCAQ8AMIIBCgKCAQEAsD2iKnYDe0A1x0lH4n++qO5fY8jjabitTBVr1LkzbEqjSiJX0k+NkN64ZekGrJtmITPGavFbckbyIvvPcyMgXC18uAcPzCnMFEDMrYzfYbfTGcM8hvbMFh89pvzLN8GRVmHa+MyT6zjELlsx/IxY2gOfJPYYeLdQjhzRPJPJRlKvr3hR/rxYFe9InrPYzZYtm5Zvgo/y+8ElOCx/ZtBNp1Db4dqt/ko/fYDx0hgP7MoKF/5uln9KdvKncIeFViQH0adh80N2DyCl1qK5LfdGeQCX57EhipK5ZODOBtzoTO8PRAMh9VhgKjnunkDf2Y7X4TO3GS//ylDtAPM5pNU4+wIDAQAB"
  }
}

# Type SERVICE : connexion par clé seulement, ni mot de passe ni accès à Snowsight.
resource "snowflake_service_user" "top_service" {
  name                           = "TOP_SERVICE"
  comment                        = "Exécute run_day.py puis le DAG, avec TOP_LOADER et TOP_TRANSFORMER"
  default_role                   = snowflake_account_role.this["TOP_TRANSFORMER"].name
  default_secondary_roles_option = "NONE"
  default_warehouse              = snowflake_warehouse.top_wh.name
  rsa_public_key                 = local.service_public_keys.pc1
  rsa_public_key_2               = local.service_public_keys.pc2
}
