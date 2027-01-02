-- Schémas échangés par le Write-Audit-Publish : SILVER (publié) et SILVER__WAP (construction et contrôle).
-- À lancer une seule fois, à la main, dans Snowsight, après le terraform apply du Sprint 3.
-- Aucun ACCOUNTADMIN. Décisions : ADR 009 et son complément du 2 janvier 2027.
--
-- Hors de Terraform : TOP_TRANSFORMER doit posséder ces schémas pour lancer le SWAP, et TOP_TERRAFORM,
-- sans MANAGE GRANTS, ne peut plus rien y accorder ensuite.
-- CREATE SCHEMA sans IF NOT EXISTS : un second lancement s'arrête ici au lieu de toucher à un schéma publié.

-- 1. Création par le propriétaire de la base. Même commentaire des deux côtés : le SWAP l'emporte aussi.
USE ROLE TOP_TERRAFORM;

CREATE SCHEMA TOP_ANALYTICS.SILVER
  WITH MANAGED ACCESS
  COMMENT = 'Silver : deux schémas permanents, échangés à chaque publication (ADR 009)';

CREATE SCHEMA TOP_ANALYTICS.SILVER__WAP
  WITH MANAGED ACCESS
  COMMENT = 'Silver : deux schémas permanents, échangés à chaque publication (ADR 009)';

-- 2. Transfert pendant que les schémas sont vides et sans aucun droit accordé : rien à copier ni à retirer.
GRANT OWNERSHIP ON SCHEMA TOP_ANALYTICS.SILVER TO ROLE TOP_TRANSFORMER;
GRANT OWNERSHIP ON SCHEMA TOP_ANALYTICS.SILVER__WAP TO ROLE TOP_TRANSFORMER;

-- 3. Droits, accordés par le nouveau propriétaire. Identiques des deux côtés pour TOP_DEVELOPER.
--    Tables seulement : un schéma publié ne contient pas de vue.
USE ROLE TOP_TRANSFORMER;

GRANT USAGE ON SCHEMA TOP_ANALYTICS.SILVER TO ROLE TOP_DEVELOPER;
GRANT USAGE ON SCHEMA TOP_ANALYTICS.SILVER__WAP TO ROLE TOP_DEVELOPER;
GRANT SELECT ON FUTURE TABLES IN SCHEMA TOP_ANALYTICS.SILVER TO ROLE TOP_DEVELOPER;
GRANT SELECT ON FUTURE TABLES IN SCHEMA TOP_ANALYTICS.SILVER__WAP TO ROLE TOP_DEVELOPER;

-- 4. Lecteur : le schéma publié seulement. Pas de future grant, qui ouvrirait aussi la quarantaine :
--    SELECT est accordé sur la table sous contrat, et sur elle seule (ADR 006).
GRANT USAGE ON SCHEMA TOP_ANALYTICS.SILVER TO ROLE TOP_CDP_READER;

-- 5. Contrôle : owner TOP_TRANSFORMER et option MANAGED ACCESS sur les deux lignes.
SHOW SCHEMAS LIKE 'SILVER%' IN DATABASE TOP_ANALYTICS;
SHOW GRANTS ON SCHEMA TOP_ANALYTICS.SILVER;
SHOW GRANTS ON SCHEMA TOP_ANALYTICS.SILVER__WAP;
SHOW FUTURE GRANTS IN SCHEMA TOP_ANALYTICS.SILVER;
SHOW FUTURE GRANTS IN SCHEMA TOP_ANALYTICS.SILVER__WAP;

USE ROLE SYSADMIN;
