-- Objets communs du chargement dans TOP_RAW.INGESTION (décisions 2 et 9 du J6).
-- Créés par le chargeur avec TOP_LOADER, hors de toute transaction. CREATE ... IF NOT EXISTS :
-- un objet existant n'est jamais modifié ; un changement passe par un ALTER relu.

-- Stage unique sur landing/, lu à travers l'intégration TOP_S3_LANDING (Terraform), limitée à landing/.
CREATE STAGE IF NOT EXISTS TOP_RAW.INGESTION.LANDING
    URL = 's3://ostrea-terminals-data/landing/'
    STORAGE_INTEGRATION = TOP_S3_LANDING
    COMMENT = 'Dépôts des TOS, en lecture seule (accord d''interface)';

-- Alpha : CSV, séparateur ',', UTF-8 sans BOM, en-tête. Champ vide = NULL ; aucun texte reçu
-- (NULL, \N) n'est transformé en NULL (décision 8 du J6). Le nombre de champs de chaque ligne
-- est contrôlé en Python avant le chargement.
CREATE FILE FORMAT IF NOT EXISTS TOP_RAW.INGESTION.ALPHA_CSV
    TYPE = CSV
    FIELD_DELIMITER = ','
    SKIP_HEADER = 1
    FIELD_OPTIONALLY_ENCLOSED_BY = '"'
    ENCODING = 'UTF8'
    EMPTY_FIELD_AS_NULL = TRUE
    NULL_IF = ()
    TRIM_SPACE = FALSE
    COMMENT = 'Alpha (T1, T2)';

-- Gamma : CSV, séparateur ';', Windows-1252 (accord d'interface, section 4).
CREATE FILE FORMAT IF NOT EXISTS TOP_RAW.INGESTION.GAMMA_CSV
    TYPE = CSV
    FIELD_DELIMITER = ';'
    SKIP_HEADER = 1
    FIELD_OPTIONALLY_ENCLOSED_BY = '"'
    ENCODING = 'WINDOWS1252'
    EMPTY_FIELD_AS_NULL = TRUE
    NULL_IF = ()
    TRIM_SPACE = FALSE
    COMMENT = 'Gamma (T4)';

-- Beta : JSON lines, un objet par ligne, valeurs null conservées.
CREATE FILE FORMAT IF NOT EXISTS TOP_RAW.INGESTION.BETA_JSONL
    TYPE = JSON
    STRIP_OUTER_ARRAY = FALSE
    STRIP_NULL_VALUES = FALSE
    COMMENT = 'Beta (T3)';

-- Manifestes : un document JSON par fichier.
CREATE FILE FORMAT IF NOT EXISTS TOP_RAW.INGESTION.MANIFEST_JSON
    TYPE = JSON
    STRIP_OUTER_ARRAY = FALSE
    STRIP_NULL_VALUES = FALSE
    COMMENT = 'Manifestes des dépôts';
