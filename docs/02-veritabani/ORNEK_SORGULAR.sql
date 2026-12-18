-- Gerçek veri yüklenene kadar sorgular boş dönebilir.
SELECT actual_fault, COUNT(*) AS adet FROM steel_records GROUP BY actual_fault ORDER BY adet DESC;
SELECT algorithm, cv_macro_f1, accuracy, f1_macro FROM model_runs ORDER BY cv_macro_f1 DESC;
SELECT * FROM v_quality_history ORDER BY report_id DESC LIMIT 20;
SELECT llm_status, COUNT(*) AS adet FROM quality_reports GROUP BY llm_status;
PRAGMA integrity_check;
PRAGMA foreign_key_check;
