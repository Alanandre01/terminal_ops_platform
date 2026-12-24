-- Manifestes chargés et journal de chargement (décision 3 du J6).

-- Un manifeste par ligne, chargé dans la même transaction que les fichiers qu'il liste :
-- seuls les dépôts acceptés y figurent. Les refus sont dans LOAD_LOG.
CREATE TABLE IF NOT EXISTS TOP_RAW.INGESTION.MANIFESTS (
    RECORD            VARIANT       COMMENT 'Manifeste, tel que reçu',
    SOURCE_FILE       VARCHAR       NOT NULL COMMENT 'METADATA$FILENAME : chemin du manifeste sous le stage LANDING',
    SOURCE_ROW_NUMBER NUMBER        NOT NULL COMMENT 'METADATA$FILE_ROW_NUMBER',
    LOADED_AT         TIMESTAMP_TZ  NOT NULL COMMENT 'Heure de chargement (début du run)',
    LOAD_ID           VARCHAR(36)   NOT NULL COMMENT 'Exécution du chargeur'
)
COMMENT = 'Manifestes des dépôts chargés';

-- Une ligne par fichier listé et par tentative. LOADED et REFUSED sont définitifs : le chargeur ne
-- reprend plus ce manifeste. FAILED (échec de la plateforme) est retenté au run suivant.
-- RELOADED et RELOAD_FAILED tracent les rechargements explicites. Un dépôt est en place dès qu'il a une
-- ligne LOADED ou RELOADED : un RELOAD_FAILED suit un ROLLBACK et ne retire rien.
CREATE TABLE IF NOT EXISTS TOP_RAW.INGESTION.LOAD_LOG (
    LOAD_ID           VARCHAR(36)   NOT NULL COMMENT 'Exécution du chargeur (un run simulé)',
    RUN_BUSINESS_DATE DATE          NOT NULL COMMENT 'Journée D du run ; le run simulé a lieu à D+1, 4 h, heure de Paris',
    MANIFEST_FILE     VARCHAR       NOT NULL COMMENT 'Chemin du manifeste, relatif à landing/',
    TOS               VARCHAR       NOT NULL,
    TERMINAL          VARCHAR       NOT NULL,
    BUSINESS_DATE     DATE          NOT NULL COMMENT 'Journée couverte par le dépôt',
    VERSION           NUMBER        NOT NULL,
    DEPOSITED_AT_UTC  TIMESTAMP_NTZ COMMENT 'Heure de dépôt simulée, en UTC ; vide si le manifeste est illisible',
    FILE_NAME         VARCHAR       NOT NULL COMMENT 'Fichier listé, ou le manifeste lui-même s''il est en cause',
    FEED              VARCHAR,
    STATUS            VARCHAR       NOT NULL COMMENT 'LOADED, REFUSED ou FAILED',
    REASON            VARCHAR       COMMENT 'Motif lisible du refus ou de l''échec',
    EXPECTED          VARCHAR       COMMENT 'Valeur attendue (manifeste ou accord)',
    OBSERVED          VARCHAR       COMMENT 'Valeur observée',
    ROWS_EXPECTED     NUMBER        COMMENT 'row_count du manifeste',
    ROWS_LOADED       NUMBER        COMMENT 'Lignes chargées par cette exécution (comptées par LOAD_ID)',
    ALERT             VARCHAR       COMMENT 'Alerte sans refus, par exemple une colonne ajoutée en fin de ligne',
    LOGGED_AT         TIMESTAMP_TZ  NOT NULL DEFAULT CURRENT_TIMESTAMP()
)
COMMENT = 'Journal de chargement de TOP_RAW';
