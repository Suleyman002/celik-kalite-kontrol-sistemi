import unittest
import tempfile
from pathlib import Path
import sqlite3
import csv
from steelai.db import *
from steelai.import_data import parse

class DatabaseTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.path=Path(self.tmp.name)/'test.sqlite3'
        initialize(self.path); self.features={k:1.0 for k in FEATURES}
    def tearDown(self): self.tmp.cleanup()
    def seed(self,con,sha='a'*64):
        d=insert_dataset(con,'SYNTHETIC TEST','test',sha,[(1,self.features,'Pastry')]); r=con.execute('SELECT record_id FROM steel_records WHERE dataset_id=?',(d,)).fetchone()[0]; m=add_run(con,d,'RandomForest',{},accuracy=.5); return d,r,m
    def test_integrity_and_empty(self):
        self.assertEqual(initialize(self.path),'ok')
        with connect(self.path) as c:
            self.assertEqual(c.execute('SELECT count(*) FROM fault_classes').fetchone()[0],7)
            self.assertEqual(c.execute('SELECT count(*) FROM steel_records').fetchone()[0],0)
    def test_complete_flow(self):
        with connect(self.path) as c:
            d,r,m=self.seed(c); p=add_prediction(c,d,r,m,'Pastry',.7); add_report(c,p,'success','TEST causes','TEST suggestion','test-provider','test-model'); self.assertEqual(history(c)[0]['confidence'],.7)
    def test_duplicate_import(self):
        with connect(self.path) as c:
            d,_,_=self.seed(c); self.assertEqual(insert_dataset(c,'duplicate','test','a'*64,[(1,self.features,'Pastry')]),d)
            self.assertEqual(c.execute('SELECT count(*) FROM steel_records').fetchone()[0],1)
    def test_wrong_dataset(self):
        with connect(self.path) as c:
            d,r,m=self.seed(c); d2,r2,m2=self.seed(c,'b'*64)
            with self.assertRaises(sqlite3.IntegrityError): add_prediction(c,d,r,m2,'Pastry',.7)
    def test_confidence_range(self):
        with connect(self.path) as c:
            d,r,m=self.seed(c)
            with self.assertRaises(sqlite3.IntegrityError): add_prediction(c,d,r,m,'Pastry',1.01)
    def test_invalid_class(self):
        with connect(self.path) as c:
            d,r,m=self.seed(c)
            with self.assertRaises(sqlite3.IntegrityError): add_prediction(c,d,r,m,'invalid',.5)
    def test_missing_features(self):
        with self.assertRaises(ValueError): validate_features({'foo':1})
    def test_infinity(self):
        with self.assertRaises(ValueError): validate_features(dict(self.features,X_Minimum=float('inf')))
    def test_report_success_requires_content(self):
        with connect(self.path) as c:
            d,r,m=self.seed(c); p=add_prediction(c,d,r,m,'Pastry')
            with self.assertRaises(sqlite3.IntegrityError): add_report(c,p,'success')
            add_report(c,p,'not_configured'); self.assertIsNone(history(c)[0]['confidence'])
    def test_transaction_rollback(self):
        with self.assertRaises(RuntimeError):
            with connect(self.path) as c:
                self.seed(c); raise RuntimeError('rollback')
        with connect(self.path) as c: self.assertEqual(c.execute('SELECT count(*) FROM datasets').fetchone()[0],0)
    def test_csv_onehot(self):
        f=Path(self.tmp.name)/'synthetic.csv'
        with f.open('w',newline='') as out:
            w=csv.writer(out); w.writerow(FEATURES+list(CLASSES)); w.writerow([1]*27+[1,0,0,0,0,0,0])
        digest,records=parse(f); self.assertEqual(len(digest),64); self.assertEqual(records[0][2],'Pastry')
    def test_nna_wrong_target(self):
        f=Path(self.tmp.name)/'synthetic.NNA'; f.write_text(' '.join(['1']*34))
        with self.assertRaises(ValueError): parse(f)
    def test_nna_valid(self):
        f=Path(self.tmp.name)/'synthetic.NNA'; f.write_text(' '.join(['1']*27+['0','1','0','0','0','0','0']))
        self.assertEqual(parse(f)[1][0][2],'Z_Scratch')

if __name__=='__main__': unittest.main()
