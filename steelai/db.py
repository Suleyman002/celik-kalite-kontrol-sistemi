"""SQLite repository; Python 3.10+, no external dependency."""
from pathlib import Path
import sqlite3
from contextlib import contextmanager
import json
import math

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DB = ROOT / 'data' / 'steelai.sqlite3'
FEATURES = ('X_Minimum X_Maximum Y_Minimum Y_Maximum Pixels_Areas X_Perimeter Y_Perimeter Sum_of_Luminosity Minimum_of_Luminosity Maximum_of_Luminosity Length_of_Conveyer TypeOfSteel_A300 TypeOfSteel_A400 Steel_Plate_Thickness Edges_Index Empty_Index Square_Index Outside_X_Index Edges_X_Index Edges_Y_Index Outside_Global_Index LogOfAreas Log_X_Index Log_Y_Index Orientation_Index Luminosity_Index SigmoidOfAreas').split()
CLASSES = ('Pastry','Z_Scratch','K_Scatch','Stains','Dirtiness','Bumps','Other_Faults')

@contextmanager
def connect(path=DEFAULT_DB):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(path, timeout=10)
    con.row_factory = sqlite3.Row
    con.execute('PRAGMA foreign_keys=ON')
    try:
        with con:
            yield con
    finally:
        con.close()

def initialize(path=DEFAULT_DB):
    with connect(path) as con:
        con.executescript(Path(__file__).with_name('schema.sql').read_text(encoding='utf-8'))
        return con.execute('PRAGMA integrity_check').fetchone()[0]

def validate_features(features):
    if set(features) != set(FEATURES):
        raise ValueError('27 özellik adı bekleniyor; eksik veya fazla sütun var.')
    values = {}
    for key in FEATURES:
        value = features[key]
        if value is None or value == '':
            values[key] = None  # imputation only during training
        else:
            if isinstance(value, bool):
                raise ValueError(f'Sayısal değer bekleniyor: {key}')
            value = float(value)
            if not math.isfinite(value):
                raise ValueError(f'Sonlu olmayan değer: {key}')
            values[key] = value
    return values

def insert_dataset(con, name, source, sha256, records):
    """Atomic import. Repeated identical file hash returns existing dataset id."""
    existing = con.execute('SELECT dataset_id,source FROM datasets WHERE sha256=?',(sha256,)).fetchone()
    if existing:
        if existing[1] != source: raise ValueError("Aynı dosya farklı veri kaynağı etiketiyle kayıtlı; ayrı veri tabanı kullanın.")
        return existing[0]
    checked = []
    for source_row, features, label in records:
        if label not in CLASSES:
            raise ValueError(f'Geçersiz sınıf: satır {source_row}')
        checked.append((source_row, json.dumps(validate_features(features), allow_nan=False), label))
    dataset_id = con.execute('INSERT INTO datasets(name,source,sha256,row_count) VALUES (?,?,?,?)', (name,source,sha256,len(checked))).lastrowid
    con.executemany('INSERT INTO steel_records(dataset_id,source_row,features_json,actual_fault) VALUES (?,?,?,?)',[(dataset_id,*row) for row in checked])
    return dataset_id

def add_run(con, dataset_id, algorithm, parameters, **metrics):
    allowed = ('split_seed','cv_macro_f1','accuracy','precision_macro','recall_macro','f1_macro','model_path')
    if set(metrics)-set(allowed):
        raise ValueError('Bilinmeyen model metrik alanı')
    keys = ['dataset_id','algorithm','parameters_json',*metrics]
    values = [dataset_id,algorithm,json.dumps(parameters,allow_nan=False),*metrics.values()]
    return con.execute(f"INSERT INTO model_runs({','.join(keys)}) VALUES ({','.join('?' for _ in keys)})",values).lastrowid

def add_prediction(con,dataset_id,record_id,model_run_id,predicted_fault,confidence=None):
    return con.execute('INSERT INTO predictions(dataset_id,record_id,model_run_id,predicted_fault,confidence) VALUES (?,?,?,?,?)',(dataset_id,record_id,model_run_id,predicted_fault,confidence)).lastrowid

def add_report(con,prediction_id,status,causes=None,solution=None,provider=None,model=None,error=None):
    return con.execute('INSERT INTO quality_reports(prediction_id,llm_status,possible_causes,solution_suggestion,llm_provider,llm_model,error_message) VALUES (?,?,?,?,?,?,?)',(prediction_id,status,causes,solution,provider,model,error)).lastrowid

def history(con,limit=100):
    if not 1 <= limit <= 10000:
        raise ValueError('Limit 1–10000 olmalı')
    return [dict(r) for r in con.execute('SELECT * FROM v_quality_history ORDER BY report_id DESC LIMIT ?',(limit,))]

if __name__ == '__main__':
    print(f'{DEFAULT_DB}: {initialize()}')
