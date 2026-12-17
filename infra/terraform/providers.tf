provider "snowflake" {
  organization_name = var.snowflake_organization_name
  account_name      = var.snowflake_account_name
  user              = var.snowflake_user
  role              = "TOP_TERRAFORM"
  authenticator     = "SNOWFLAKE_JWT"
  private_key       = file(var.snowflake_private_key_path)
}

provider "aws" {
  region = "eu-west-1"

  default_tags {
    tags = {
      project    = "terminal_ops_platform"
      managed_by = "terraform"
    }
  }
}
