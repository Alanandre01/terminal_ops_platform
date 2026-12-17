terraform {
  required_version = ">= 1.11.0, < 2.0.0"

  required_providers {
    snowflake = {
      source  = "snowflakedb/snowflake"
      version = "2.25.0"
    }
    aws = {
      source  = "hashicorp/aws"
      version = "6.75.0"
    }
  }

  # Bucket créé à la main avant le premier terraform init (voir README.md).
  backend "s3" {
    bucket       = "ostrea-terminals-tfstate"
    key          = "terminal_ops_platform/terraform.tfstate"
    region       = "eu-west-1"
    encrypt      = true
    use_lockfile = true
  }
}
