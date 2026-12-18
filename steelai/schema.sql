PRAGMA foreign_keys = ON;
BEGIN;
CREATE TABLE IF NOT EXISTS fault_classes (
    code TEXT PRIMARY KEY,
    label_tr TEXT NOT NULL
);
INSERT OR IGNORE INTO fault_classes VALUES
 ('Pastry','Kabuksu kusur'),('Z_Scratch','Z çizik'),('K_Scatch','K çizik'),
 ('Stains','Lekeler'),('Dirtiness','Kirlenme'),('Bumps','Kabarcık/çıkıntı'),('Other_Faults','Diğer kusurlar');
CREATE TABLE IF NOT EXISTS datasets (
    dataset_id INTEGER PRIMARY KEY,
    name TEXT NOT NULL, source TEXT NOT NULL,
    sha256 TEXT NOT NULL UNIQUE CHECK(length(sha256)=64 AND sha256 NOT GLOB '*[^0-9a-f]*'),
    row_count INTEGER NOT NULL CHECK(row_count > 0),
    feature_count INTEGER NOT NULL DEFAULT 27 CHECK(feature_count=27),
    imported_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS steel_records (
    record_id INTEGER PRIMARY KEY,
    dataset_id INTEGER NOT NULL REFERENCES datasets(dataset_id) ON DELETE RESTRICT,
    source_row INTEGER NOT NULL CHECK(source_row > 0),
    features_json TEXT NOT NULL CHECK(CASE WHEN json_valid(features_json) THEN json_type(features_json)='object' ELSE 0 END),
    actual_fault TEXT NOT NULL REFERENCES fault_classes(code),
    UNIQUE(dataset_id,source_row), UNIQUE(record_id,dataset_id)
);
CREATE TABLE IF NOT EXISTS model_runs (
    model_run_id INTEGER PRIMARY KEY,
    dataset_id INTEGER NOT NULL REFERENCES datasets(dataset_id),
    algorithm TEXT NOT NULL CHECK(algorithm IN ('LogisticRegression','DecisionTree','RandomForest')),
    parameters_json TEXT NOT NULL DEFAULT '{}' CHECK(json_valid(parameters_json)),
    split_seed INTEGER NOT NULL DEFAULT 42,
    cv_macro_f1 REAL CHECK(cv_macro_f1 BETWEEN 0 AND 1),
    accuracy REAL CHECK(accuracy BETWEEN 0 AND 1),
    precision_macro REAL CHECK(precision_macro BETWEEN 0 AND 1),
    recall_macro REAL CHECK(recall_macro BETWEEN 0 AND 1),
    f1_macro REAL CHECK(f1_macro BETWEEN 0 AND 1),
    model_path TEXT, trained_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(model_run_id,dataset_id)
);
CREATE TABLE IF NOT EXISTS predictions (
    prediction_id INTEGER PRIMARY KEY,
    dataset_id INTEGER NOT NULL,
    record_id INTEGER NOT NULL,
    model_run_id INTEGER NOT NULL,
    predicted_fault TEXT NOT NULL REFERENCES fault_classes(code),
    confidence REAL CHECK(confidence BETWEEN 0 AND 1),
    predicted_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY(record_id,dataset_id) REFERENCES steel_records(record_id,dataset_id),
    FOREIGN KEY(model_run_id,dataset_id) REFERENCES model_runs(model_run_id,dataset_id)
);
CREATE TABLE IF NOT EXISTS quality_reports (
    report_id INTEGER PRIMARY KEY,
    prediction_id INTEGER NOT NULL REFERENCES predictions(prediction_id),
    possible_causes TEXT, solution_suggestion TEXT,
    llm_status TEXT NOT NULL CHECK(llm_status IN ('success','error','not_configured')),
    llm_provider TEXT, llm_model TEXT, error_message TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CHECK(llm_status <> 'success' OR (possible_causes IS NOT NULL AND length(trim(possible_causes))>0 AND solution_suggestion IS NOT NULL AND length(trim(solution_suggestion))>0 AND llm_provider IS NOT NULL AND llm_model IS NOT NULL AND error_message IS NULL))
);
CREATE INDEX IF NOT EXISTS idx_records_dataset_fault ON steel_records(dataset_id,actual_fault);
CREATE INDEX IF NOT EXISTS idx_runs_dataset ON model_runs(dataset_id);
CREATE INDEX IF NOT EXISTS idx_predictions_record ON predictions(record_id);
CREATE INDEX IF NOT EXISTS idx_predictions_run ON predictions(model_run_id);
CREATE INDEX IF NOT EXISTS idx_reports_prediction ON quality_reports(prediction_id);
CREATE VIEW IF NOT EXISTS v_quality_history AS
SELECT q.report_id, p.prediction_id, p.record_id, p.model_run_id, p.dataset_id,
       m.algorithm, s.actual_fault, p.predicted_fault, p.confidence,
       q.possible_causes, q.solution_suggestion, q.llm_status, q.llm_provider, q.llm_model, q.created_at
FROM quality_reports q JOIN predictions p USING(prediction_id)
JOIN steel_records s ON s.record_id=p.record_id JOIN model_runs m ON m.model_run_id=p.model_run_id;
PRAGMA user_version=1;
COMMIT;
