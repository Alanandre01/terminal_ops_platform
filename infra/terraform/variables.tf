variable "snowflake_organization_name" {
  description = "Première partie de l'identifiant de compte (<organisation>-<compte>)."
  type        = string
}

variable "snowflake_account_name" {
  description = "Seconde partie de l'identifiant de compte."
  type        = string
}

variable "snowflake_user" {
  description = "Utilisateur humain qui lance Terraform et développe avec TOP_DEVELOPER."
  type        = string
}

variable "snowflake_private_key_path" {
  description = "Chemin de la clé privée de cet utilisateur, propre à chaque poste."
  type        = string
}

variable "data_bucket_name" {
  description = "Bucket des dépôts (landing/) et de l'export du contrat (cdp_export/)."
  type        = string
  default     = "ostrea-terminals-data"
}
