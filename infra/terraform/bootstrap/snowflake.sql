-- Bootstrap Snowflake du projet terminal_ops_platform.
-- À lancer une seule fois, à la main, dans Snowsight, avec l'utilisateur qui lancera Terraform.
-- Seul script du projet qui utilise ACCOUNTADMIN.

USE ROLE ACCOUNTADMIN;

-- 1. Rôle de Terraform : crée les objets du projet, sans droit sur les anciens projets.
CREATE ROLE IF NOT EXISTS TOP_TERRAFORM
  COMMENT = 'Terraform : crée et possède les bases, les schémas et les rôles TOP_*';

GRANT CREATE DATABASE, CREATE ROLE, CREATE USER ON ACCOUNT TO ROLE TOP_TERRAFORM;
GRANT ROLE TOP_TERRAFORM TO ROLE SYSADMIN;

SET mon_utilisateur = CURRENT_USER();
GRANT ROLE TOP_TERRAFORM TO USER IDENTIFIER($mon_utilisateur);

-- 2. Warehouse et plafond mensuel : 5 crédits, en plus du plafond du compte.
CREATE RESOURCE MONITOR IF NOT EXISTS RM_TOP_WH
  WITH CREDIT_QUOTA = 5
  FREQUENCY = MONTHLY
  START_TIMESTAMP = IMMEDIATELY
  TRIGGERS
    ON 50 PERCENT DO NOTIFY
    ON 75 PERCENT DO NOTIFY
    ON 90 PERCENT DO NOTIFY
    ON 100 PERCENT DO SUSPEND
    ON 110 PERCENT DO SUSPEND_IMMEDIATE;

CREATE WAREHOUSE IF NOT EXISTS TOP_WH
  WAREHOUSE_SIZE = XSMALL
  AUTO_SUSPEND = 60
  AUTO_RESUME = TRUE
  GENERATION = '1'
  ENABLE_QUERY_ACCELERATION = FALSE
  INITIALLY_SUSPENDED = TRUE
  RESOURCE_MONITOR = RM_TOP_WH;

-- 3. Terraform gère ensuite le warehouse, mais ne peut pas retirer son plafond.
GRANT OWNERSHIP ON WAREHOUSE TOP_WH TO ROLE TOP_TERRAFORM COPY CURRENT GRANTS;

-- 4. Ajouté le 21 décembre 2026 (J6) : Terraform crée l'intégration de stockage vers S3
--    (storage_integration.tf). Droit global, limité à la création d'intégrations.
--    Sur un compte déjà installé : USE ROLE ACCOUNTADMIN; puis cette seule ligne.
GRANT CREATE INTEGRATION ON ACCOUNT TO ROLE TOP_TERRAFORM;

USE ROLE SYSADMIN;

-- Contrôle : la colonne resource_monitor doit afficher RM_TOP_WH, et owner TOP_TERRAFORM.
SHOW WAREHOUSES LIKE 'TOP_WH';
