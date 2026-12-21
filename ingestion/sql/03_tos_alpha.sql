-- Alpha (T1, T2) : CSV, séparateur ',', UTF-8. Toutes les colonnes en texte, telles que reçues (ADR 004).
-- Créé par le chargeur avec TOP_LOADER (décision 2 du J6). CREATE ... IF NOT EXISTS : ne modifie
-- jamais une table existante ; un changement de colonnes passe par un script de migration relu.

CREATE TABLE IF NOT EXISTS TOP_RAW.TOS_ALPHA.MOVES (
    MOVE_ID           VARCHAR,
    MOVE_CODE         VARCHAR,
    MOVE_STATUS       VARCHAR,
    CONTAINER_NO      VARCHAR,
    ISO_TYPE          VARCHAR,
    WEIGHT_KG         VARCHAR,
    FROM_LOC          VARCHAR,
    TO_LOC            VARCHAR,
    CHE_CODE          VARCHAR,
    CALL_NO           VARCHAR,
    START_TIME        VARCHAR,
    END_TIME          VARCHAR,
    CORRECTED_FROM_ID VARCHAR,
    SEAL_NUMBER       VARCHAR       COMMENT 'Ajoutée sans préavis en fin de ligne : T2 à partir du 27 octobre, T1 à partir du 16 novembre ; NULL avant',
    SOURCE_FILE       VARCHAR       NOT NULL COMMENT 'METADATA$FILENAME : chemin du fichier sous le stage LANDING',
    SOURCE_ROW_NUMBER NUMBER        NOT NULL COMMENT 'METADATA$FILE_ROW_NUMBER : numéro de ligne dans le fichier',
    LOADED_AT         TIMESTAMP_TZ  NOT NULL COMMENT 'Heure de chargement (début du run)',
    LOAD_ID           VARCHAR(36)   NOT NULL COMMENT 'Exécution du chargeur, clé de TOP_RAW.INGESTION.LOAD_LOG'
)
COMMENT = 'Alpha, mouvements : données telles que reçues';

CREATE TABLE IF NOT EXISTS TOP_RAW.TOS_ALPHA.VESSEL_CALLS (
    CALL_NO           VARCHAR,
    VESSEL_IMO        VARCHAR,
    VESSEL_NAME       VARCHAR,
    VOYAGE            VARCHAR,
    ETA               VARCHAR,
    ATA               VARCHAR,
    BERTHED_AT        VARCHAR,
    DEPARTED_AT       VARCHAR,
    SOURCE_FILE       VARCHAR       NOT NULL COMMENT 'METADATA$FILENAME : chemin du fichier sous le stage LANDING',
    SOURCE_ROW_NUMBER NUMBER        NOT NULL COMMENT 'METADATA$FILE_ROW_NUMBER : numéro de ligne dans le fichier',
    LOADED_AT         TIMESTAMP_TZ  NOT NULL COMMENT 'Heure de chargement (début du run)',
    LOAD_ID           VARCHAR(36)   NOT NULL COMMENT 'Exécution du chargeur, clé de TOP_RAW.INGESTION.LOAD_LOG'
)
COMMENT = 'Alpha, escales : données telles que reçues';

CREATE TABLE IF NOT EXISTS TOP_RAW.TOS_ALPHA.EQUIPMENT (
    CHE_CODE          VARCHAR,
    CHE_TYPE          VARCHAR,
    MODEL             VARCHAR,
    IN_SERVICE_SINCE  VARCHAR,
    STATUS            VARCHAR,
    SOURCE_FILE       VARCHAR       NOT NULL COMMENT 'METADATA$FILENAME : chemin du fichier sous le stage LANDING',
    SOURCE_ROW_NUMBER NUMBER        NOT NULL COMMENT 'METADATA$FILE_ROW_NUMBER : numéro de ligne dans le fichier',
    LOADED_AT         TIMESTAMP_TZ  NOT NULL COMMENT 'Heure de chargement (début du run)',
    LOAD_ID           VARCHAR(36)   NOT NULL COMMENT 'Exécution du chargeur, clé de TOP_RAW.INGESTION.LOAD_LOG'
)
COMMENT = 'Alpha, engins : données telles que reçues';

CREATE TABLE IF NOT EXISTS TOP_RAW.TOS_ALPHA.DOWNTIMES (
    DOWNTIME_ID       VARCHAR,
    CHE_CODE          VARCHAR,
    DOWNTIME_TYPE     VARCHAR,
    START_TIME        VARCHAR,
    END_TIME          VARCHAR,
    REASON            VARCHAR,
    SOURCE_FILE       VARCHAR       NOT NULL COMMENT 'METADATA$FILENAME : chemin du fichier sous le stage LANDING',
    SOURCE_ROW_NUMBER NUMBER        NOT NULL COMMENT 'METADATA$FILE_ROW_NUMBER : numéro de ligne dans le fichier',
    LOADED_AT         TIMESTAMP_TZ  NOT NULL COMMENT 'Heure de chargement (début du run)',
    LOAD_ID           VARCHAR(36)   NOT NULL COMMENT 'Exécution du chargeur, clé de TOP_RAW.INGESTION.LOAD_LOG'
)
COMMENT = 'Alpha, arrêts : données telles que reçues';

CREATE TABLE IF NOT EXISTS TOP_RAW.TOS_ALPHA.YARD_CHECK (
    CHECK_DATE        VARCHAR,
    CONTAINER_COUNT   VARCHAR,
    TEU_COUNT         VARCHAR,
    SOURCE_FILE       VARCHAR       NOT NULL COMMENT 'METADATA$FILENAME : chemin du fichier sous le stage LANDING',
    SOURCE_ROW_NUMBER NUMBER        NOT NULL COMMENT 'METADATA$FILE_ROW_NUMBER : numéro de ligne dans le fichier',
    LOADED_AT         TIMESTAMP_TZ  NOT NULL COMMENT 'Heure de chargement (début du run)',
    LOAD_ID           VARCHAR(36)   NOT NULL COMMENT 'Exécution du chargeur, clé de TOP_RAW.INGESTION.LOAD_LOG'
)
COMMENT = 'Alpha, contrôle du parc : données telles que reçues';

CREATE TABLE IF NOT EXISTS TOP_RAW.TOS_ALPHA.INITIAL_STOCK (
    CONTAINER_NO      VARCHAR,
    ISO_TYPE          VARCHAR,
    WEIGHT_KG         VARCHAR,
    IN_YARD_SINCE     VARCHAR,
    SOURCE_FILE       VARCHAR       NOT NULL COMMENT 'METADATA$FILENAME : chemin du fichier sous le stage LANDING',
    SOURCE_ROW_NUMBER NUMBER        NOT NULL COMMENT 'METADATA$FILE_ROW_NUMBER : numéro de ligne dans le fichier',
    LOADED_AT         TIMESTAMP_TZ  NOT NULL COMMENT 'Heure de chargement (début du run)',
    LOAD_ID           VARCHAR(36)   NOT NULL COMMENT 'Exécution du chargeur, clé de TOP_RAW.INGESTION.LOAD_LOG'
)
COMMENT = 'Alpha, stock initial au 1er octobre 2026 : données telles que reçues';
