-- Beta (T3) : JSON lines, un objet par ligne, chargé tel quel en VARIANT (ADR 004).
-- Créé par le chargeur avec TOP_LOADER (décision 2 du J6). CREATE ... IF NOT EXISTS : ne modifie
-- jamais une table existante ; un changement de colonnes passe par un script de migration relu.

CREATE TABLE IF NOT EXISTS TOP_RAW.TOS_BETA.MOVES (
    RECORD            VARIANT       COMMENT 'Objet JSON de la ligne, tel que reçu',
    SOURCE_FILE       VARCHAR       NOT NULL COMMENT 'METADATA$FILENAME : chemin du fichier sous le stage LANDING',
    SOURCE_ROW_NUMBER NUMBER        NOT NULL COMMENT 'METADATA$FILE_ROW_NUMBER : numéro de ligne dans le fichier',
    LOADED_AT         TIMESTAMP_TZ  NOT NULL COMMENT 'Heure de chargement (début du run)',
    LOAD_ID           VARCHAR(36)   NOT NULL COMMENT 'Exécution du chargeur, clé de TOP_RAW.INGESTION.LOAD_LOG'
)
COMMENT = 'Beta, mouvements : données telles que reçues';

CREATE TABLE IF NOT EXISTS TOP_RAW.TOS_BETA.VESSEL_CALLS (
    RECORD            VARIANT       COMMENT 'Objet JSON de la ligne, tel que reçu',
    SOURCE_FILE       VARCHAR       NOT NULL COMMENT 'METADATA$FILENAME : chemin du fichier sous le stage LANDING',
    SOURCE_ROW_NUMBER NUMBER        NOT NULL COMMENT 'METADATA$FILE_ROW_NUMBER : numéro de ligne dans le fichier',
    LOADED_AT         TIMESTAMP_TZ  NOT NULL COMMENT 'Heure de chargement (début du run)',
    LOAD_ID           VARCHAR(36)   NOT NULL COMMENT 'Exécution du chargeur, clé de TOP_RAW.INGESTION.LOAD_LOG'
)
COMMENT = 'Beta, escales : données telles que reçues';

CREATE TABLE IF NOT EXISTS TOP_RAW.TOS_BETA.EQUIPMENT (
    RECORD            VARIANT       COMMENT 'Objet JSON de la ligne, tel que reçu',
    SOURCE_FILE       VARCHAR       NOT NULL COMMENT 'METADATA$FILENAME : chemin du fichier sous le stage LANDING',
    SOURCE_ROW_NUMBER NUMBER        NOT NULL COMMENT 'METADATA$FILE_ROW_NUMBER : numéro de ligne dans le fichier',
    LOADED_AT         TIMESTAMP_TZ  NOT NULL COMMENT 'Heure de chargement (début du run)',
    LOAD_ID           VARCHAR(36)   NOT NULL COMMENT 'Exécution du chargeur, clé de TOP_RAW.INGESTION.LOAD_LOG'
)
COMMENT = 'Beta, engins : données telles que reçues';

CREATE TABLE IF NOT EXISTS TOP_RAW.TOS_BETA.DOWNTIMES (
    RECORD            VARIANT       COMMENT 'Objet JSON de la ligne, tel que reçu',
    SOURCE_FILE       VARCHAR       NOT NULL COMMENT 'METADATA$FILENAME : chemin du fichier sous le stage LANDING',
    SOURCE_ROW_NUMBER NUMBER        NOT NULL COMMENT 'METADATA$FILE_ROW_NUMBER : numéro de ligne dans le fichier',
    LOADED_AT         TIMESTAMP_TZ  NOT NULL COMMENT 'Heure de chargement (début du run)',
    LOAD_ID           VARCHAR(36)   NOT NULL COMMENT 'Exécution du chargeur, clé de TOP_RAW.INGESTION.LOAD_LOG'
)
COMMENT = 'Beta, arrêts : données telles que reçues';

CREATE TABLE IF NOT EXISTS TOP_RAW.TOS_BETA.YARD_CHECK (
    RECORD            VARIANT       COMMENT 'Objet JSON de la ligne, tel que reçu',
    SOURCE_FILE       VARCHAR       NOT NULL COMMENT 'METADATA$FILENAME : chemin du fichier sous le stage LANDING',
    SOURCE_ROW_NUMBER NUMBER        NOT NULL COMMENT 'METADATA$FILE_ROW_NUMBER : numéro de ligne dans le fichier',
    LOADED_AT         TIMESTAMP_TZ  NOT NULL COMMENT 'Heure de chargement (début du run)',
    LOAD_ID           VARCHAR(36)   NOT NULL COMMENT 'Exécution du chargeur, clé de TOP_RAW.INGESTION.LOAD_LOG'
)
COMMENT = 'Beta, contrôle du parc : données telles que reçues';

CREATE TABLE IF NOT EXISTS TOP_RAW.TOS_BETA.INITIAL_STOCK (
    RECORD            VARIANT       COMMENT 'Objet JSON de la ligne, tel que reçu',
    SOURCE_FILE       VARCHAR       NOT NULL COMMENT 'METADATA$FILENAME : chemin du fichier sous le stage LANDING',
    SOURCE_ROW_NUMBER NUMBER        NOT NULL COMMENT 'METADATA$FILE_ROW_NUMBER : numéro de ligne dans le fichier',
    LOADED_AT         TIMESTAMP_TZ  NOT NULL COMMENT 'Heure de chargement (début du run)',
    LOAD_ID           VARCHAR(36)   NOT NULL COMMENT 'Exécution du chargeur, clé de TOP_RAW.INGESTION.LOAD_LOG'
)
COMMENT = 'Beta, stock initial au 1er octobre 2026 : données telles que reçues';
