-- Gamma (T4) : CSV, séparateur ';', Windows-1252. Toutes les colonnes en texte, telles que reçues (ADR 004).
-- Créé par le chargeur avec TOP_LOADER (décision 2 du J6). CREATE ... IF NOT EXISTS : ne modifie
-- jamais une table existante ; un changement de colonnes passe par un script de migration relu.

CREATE TABLE IF NOT EXISTS TOP_RAW.TOS_GAMMA.MOVES (
    NUM_MVT           VARCHAR,
    CODE_MVT          VARCHAR,
    STATUT            VARCHAR,
    NUM_CONTENEUR     VARCHAR,
    TYPE_ISO          VARCHAR,
    POIDS_LB          VARCHAR,
    ORIGINE           VARCHAR,
    DESTINATION       VARCHAR,
    ENGIN             VARCHAR,
    NUM_ESCALE        VARCHAR,
    DEBUT_MS          VARCHAR,
    FIN_MS            VARCHAR,
    SOURCE_FILE       VARCHAR       NOT NULL COMMENT 'METADATA$FILENAME : chemin du fichier sous le stage LANDING',
    SOURCE_ROW_NUMBER NUMBER        NOT NULL COMMENT 'METADATA$FILE_ROW_NUMBER : numéro de ligne dans le fichier',
    LOADED_AT         TIMESTAMP_TZ  NOT NULL COMMENT 'Heure de chargement (début du run)',
    LOAD_ID           VARCHAR(36)   NOT NULL COMMENT 'Exécution du chargeur, clé de TOP_RAW.INGESTION.LOAD_LOG'
)
COMMENT = 'Gamma, mouvements : données telles que reçues';

CREATE TABLE IF NOT EXISTS TOP_RAW.TOS_GAMMA.VESSEL_CALLS (
    NUM_ESCALE        VARCHAR,
    IMO               VARCHAR,
    NOM_NAVIRE        VARCHAR,
    VOYAGE            VARCHAR,
    ETA_MS            VARCHAR,
    ATA_MS            VARCHAR,
    ACCOSTAGE_MS      VARCHAR,
    DEPART_MS         VARCHAR,
    SOURCE_FILE       VARCHAR       NOT NULL COMMENT 'METADATA$FILENAME : chemin du fichier sous le stage LANDING',
    SOURCE_ROW_NUMBER NUMBER        NOT NULL COMMENT 'METADATA$FILE_ROW_NUMBER : numéro de ligne dans le fichier',
    LOADED_AT         TIMESTAMP_TZ  NOT NULL COMMENT 'Heure de chargement (début du run)',
    LOAD_ID           VARCHAR(36)   NOT NULL COMMENT 'Exécution du chargeur, clé de TOP_RAW.INGESTION.LOAD_LOG'
)
COMMENT = 'Gamma, escales : données telles que reçues';

CREATE TABLE IF NOT EXISTS TOP_RAW.TOS_GAMMA.EQUIPMENT (
    CODE_ENGIN        VARCHAR,
    TYPE_ENGIN        VARCHAR,
    MODELE            VARCHAR,
    MISE_EN_SERVICE   VARCHAR,
    STATUT            VARCHAR,
    SOURCE_FILE       VARCHAR       NOT NULL COMMENT 'METADATA$FILENAME : chemin du fichier sous le stage LANDING',
    SOURCE_ROW_NUMBER NUMBER        NOT NULL COMMENT 'METADATA$FILE_ROW_NUMBER : numéro de ligne dans le fichier',
    LOADED_AT         TIMESTAMP_TZ  NOT NULL COMMENT 'Heure de chargement (début du run)',
    LOAD_ID           VARCHAR(36)   NOT NULL COMMENT 'Exécution du chargeur, clé de TOP_RAW.INGESTION.LOAD_LOG'
)
COMMENT = 'Gamma, engins : données telles que reçues';

CREATE TABLE IF NOT EXISTS TOP_RAW.TOS_GAMMA.DOWNTIMES (
    NUM_ARRET         VARCHAR,
    CODE_ENGIN        VARCHAR,
    TYPE_ARRET        VARCHAR,
    DEBUT_MS          VARCHAR,
    FIN_MS            VARCHAR,
    MOTIF             VARCHAR,
    SOURCE_FILE       VARCHAR       NOT NULL COMMENT 'METADATA$FILENAME : chemin du fichier sous le stage LANDING',
    SOURCE_ROW_NUMBER NUMBER        NOT NULL COMMENT 'METADATA$FILE_ROW_NUMBER : numéro de ligne dans le fichier',
    LOADED_AT         TIMESTAMP_TZ  NOT NULL COMMENT 'Heure de chargement (début du run)',
    LOAD_ID           VARCHAR(36)   NOT NULL COMMENT 'Exécution du chargeur, clé de TOP_RAW.INGESTION.LOAD_LOG'
)
COMMENT = 'Gamma, arrêts : données telles que reçues';

CREATE TABLE IF NOT EXISTS TOP_RAW.TOS_GAMMA.YARD_CHECK (
    DATE_CONTROLE     VARCHAR,
    NB_CONTENEURS     VARCHAR,
    TEU               VARCHAR,
    SOURCE_FILE       VARCHAR       NOT NULL COMMENT 'METADATA$FILENAME : chemin du fichier sous le stage LANDING',
    SOURCE_ROW_NUMBER NUMBER        NOT NULL COMMENT 'METADATA$FILE_ROW_NUMBER : numéro de ligne dans le fichier',
    LOADED_AT         TIMESTAMP_TZ  NOT NULL COMMENT 'Heure de chargement (début du run)',
    LOAD_ID           VARCHAR(36)   NOT NULL COMMENT 'Exécution du chargeur, clé de TOP_RAW.INGESTION.LOAD_LOG'
)
COMMENT = 'Gamma, contrôle du parc : données telles que reçues';

CREATE TABLE IF NOT EXISTS TOP_RAW.TOS_GAMMA.INITIAL_STOCK (
    NUM_CONTENEUR     VARCHAR,
    TYPE_ISO          VARCHAR,
    POIDS_LB          VARCHAR,
    ENTREE_PARC_MS    VARCHAR,
    SOURCE_FILE       VARCHAR       NOT NULL COMMENT 'METADATA$FILENAME : chemin du fichier sous le stage LANDING',
    SOURCE_ROW_NUMBER NUMBER        NOT NULL COMMENT 'METADATA$FILE_ROW_NUMBER : numéro de ligne dans le fichier',
    LOADED_AT         TIMESTAMP_TZ  NOT NULL COMMENT 'Heure de chargement (début du run)',
    LOAD_ID           VARCHAR(36)   NOT NULL COMMENT 'Exécution du chargeur, clé de TOP_RAW.INGESTION.LOAD_LOG'
)
COMMENT = 'Gamma, stock initial au 1er octobre 2026 : données telles que reçues';
