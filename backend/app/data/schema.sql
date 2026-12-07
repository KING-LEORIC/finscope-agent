-- FinSight v7.3 SQLite reference DDL. Raw fields remain TEXT.
PRAGMA foreign_keys = ON;
CREATE TABLE datasets (
    dataset_id INTEGER PRIMARY KEY,
    filename TEXT NOT NULL,
    sha256 TEXT NOT NULL UNIQUE CHECK(length(sha256)=64 AND sha256 NOT GLOB '*[^0-9a-f]*'),
    bsns_year INTEGER NOT NULL,
    row_count INTEGER NOT NULL CHECK(row_count > 0),
    imported_at TEXT NOT NULL
);
CREATE TABLE companies (
    corp_code TEXT PRIMARY KEY NOT NULL CHECK(length(corp_code)=8 AND corp_code NOT GLOB '*[^0-9]*'),
    corp_name TEXT NOT NULL,
    stock_code TEXT NOT NULL UNIQUE CHECK(length(stock_code)=6 AND stock_code NOT GLOB '*[^0-9A-Z]*')
);
CREATE TABLE raw_financials (
    dataset_id INTEGER NOT NULL REFERENCES datasets(dataset_id),
    source_row_id INTEGER NOT NULL CHECK(source_row_id > 0),
    rcept_no TEXT NOT NULL,
    reprt_code TEXT NOT NULL,
    bsns_year TEXT NOT NULL,
    corp_code TEXT NOT NULL REFERENCES companies(corp_code),
    sj_div TEXT NOT NULL,
    sj_nm TEXT NOT NULL,
    account_id TEXT NOT NULL,
    account_nm TEXT NOT NULL,
    account_detail TEXT NOT NULL,
    thstrm_nm TEXT NOT NULL,
    thstrm_amount TEXT NOT NULL,
    frmtrm_nm TEXT NOT NULL,
    frmtrm_amount TEXT NOT NULL,
    bfefrmtrm_nm TEXT NOT NULL,
    bfefrmtrm_amount TEXT NOT NULL,
    ord TEXT NOT NULL,
    currency TEXT NOT NULL,
    corp_name TEXT NOT NULL,
    stock_code TEXT NOT NULL,
    used_fs_div TEXT NOT NULL,
    thstrm_add_amount TEXT NOT NULL,
    PRIMARY KEY(dataset_id, source_row_id)
);
CREATE TABLE sync_history (
    sync_id INTEGER PRIMARY KEY,
    source TEXT NOT NULL CHECK(source IN ('CSV','API')),
    as_of_date TEXT,
    started_at TEXT NOT NULL,
    finished_at TEXT NOT NULL,
    status TEXT NOT NULL CHECK(status IN ('SUCCESS','FAILED')),
    record_count INTEGER CHECK(record_count >= 0),
    error_message TEXT,
    CHECK(status != 'SUCCESS' OR (as_of_date IS NOT NULL AND record_count > 0 AND error_message IS NULL))
);
CREATE TABLE krx_listings (
    stock_code TEXT PRIMARY KEY NOT NULL CHECK(length(stock_code)=6 AND stock_code NOT GLOB '*[^0-9A-Z]*'),
    corp_code TEXT REFERENCES companies(corp_code),
    isin TEXT NOT NULL UNIQUE CHECK(length(isin)=12),
    stock_name TEXT NOT NULL,
    stock_abbr TEXT NOT NULL,
    stock_name_en TEXT NOT NULL,
    listed_at TEXT NOT NULL,
    market TEXT NOT NULL CHECK(market IN ('KOSPI','KOSDAQ')),
    security_type TEXT NOT NULL,
    section_name TEXT NOT NULL,
    stock_type TEXT NOT NULL,
    par_value TEXT NOT NULL,
    listed_shares TEXT NOT NULL,
    as_of_date TEXT NOT NULL,
    sync_id INTEGER NOT NULL REFERENCES sync_history(sync_id)
);
CREATE INDEX idx_raw_corp ON raw_financials(corp_code,dataset_id);
CREATE INDEX idx_krx_corp ON krx_listings(corp_code);
CREATE INDEX idx_sync_success ON sync_history(source,status,finished_at);
CREATE VIEW v_listed_companies AS
SELECT c.* FROM companies c
WHERE EXISTS (
    SELECT 1 FROM krx_listings k
    WHERE k.corp_code=c.corp_code AND k.stock_code=c.stock_code
);
PRAGMA user_version = 1;
