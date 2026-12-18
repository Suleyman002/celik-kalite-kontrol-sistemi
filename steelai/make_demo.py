"""Build an isolated synthetic demo using the real training pipeline, never UCI results."""
import csv,tempfile
from pathlib import Path
import numpy as np
from .db import ROOT,FEATURES,CLASSES
from .train import train
from .ui import DEMO_DB

def main():
    if DEMO_DB.exists(): raise SystemExit('Demo already exists; remove data/demo_synthetic.sqlite3 explicitly to regenerate.')
    rng=np.random.default_rng(42); DEMO_DB.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory() as t:
        root=Path(t); file=root/'SYNTHETIC_TEST.csv'
        with file.open('w',newline='',encoding='utf-8') as f:
            w=csv.writer(f); w.writerow(FEATURES+['Fault_Type'])
            for j,label in enumerate(CLASSES):
                for _ in range(30+j*5):
                    w.writerow([*rng.normal(j*.45,1,27),label])
        # Keep only the isolated DB, not a model pretending to be portable.
        train(file,DEMO_DB,root/'experiment',quick=True,synthetic=True)
        import sqlite3
        with sqlite3.connect(DEMO_DB) as c:
            c.execute("UPDATE model_runs SET model_path='demo_synthetic/'||algorithm||'.joblib'")
    print('Synthetic demo ready:',DEMO_DB)
if __name__=='__main__': main()
