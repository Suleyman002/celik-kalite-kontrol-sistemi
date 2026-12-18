import csv, tempfile, unittest
from pathlib import Path
import numpy as np
from steelai.db import FEATURES,CLASSES,connect
from steelai.train import prepare, train

class TrainingTests(unittest.TestCase):
    def sample(self):
        rng=np.random.default_rng(42); rows=[]
        for j,label in enumerate(CLASSES):
            for _ in range(25+j*4):
                vals=rng.normal(j*0.45,1,27); rows.append((len(rows)+1,dict(zip(FEATURES,vals)),label))
        return rows
    def test_duplicate_removed(self):
        rows=self.sample(); rows.append((999,rows[0][1],rows[0][2])); _,a=prepare(rows); self.assertEqual(a['duplicates_removed'],1)
    def test_conflicting_labels(self):
        rows=self.sample(); rows.append((999,rows[0][1],CLASSES[1])); self.assertRaises(ValueError,prepare,rows)
    def test_end_to_end(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t); data=root/'synthetic.csv'; rows=self.sample()
            with data.open('w',newline='') as f:
                w=csv.writer(f); w.writerow(FEATURES+['Fault_Type']); w.writerows([[x[k] for k in FEATURES]+[y] for _,x,y in rows])
            with self.assertRaises(ValueError): train(data,root/'db.sqlite3',root/'reject')
            result=train(data,root/'db.sqlite3',root/'result',quick=True,synthetic=True)
            self.assertEqual(result['data_kind'],'SYNTHETIC_TEST'); self.assertEqual(len(result['models']),3)
            self.assertEqual(sum(r['selected'] for r in result['models']),1)
            self.assertEqual(result['selected_model'],max(result['models'],key=lambda r:r['cv_macro_f1'])['algorithm'])
            with connect(root/'db.sqlite3') as c:
                self.assertEqual(c.execute('SELECT count(*) FROM model_runs').fetchone()[0],3)
                self.assertEqual(c.execute('SELECT count(*) FROM predictions').fetchone()[0],3*int(np.ceil(len(rows)*.2)))
                self.assertEqual(c.execute('PRAGMA integrity_check').fetchone()[0],'ok')
            import pandas as pd,joblib
            split=pd.read_csv(root/'result/split_manifest.csv'); self.assertFalse(split.source_row.duplicated().any())
            for m in result['models']:
                cm=pd.read_csv(root/'result'/f"{m['algorithm']}_confusion.csv",index_col=0); self.assertEqual(int(cm.values.sum()),int((split.split=='test').sum()))
                model=joblib.load(root/'result'/m['model_file']); self.assertEqual(len(model.predict(pd.DataFrame([rows[0][1]])[FEATURES])),1)
if __name__=='__main__': unittest.main()
