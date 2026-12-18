"""Import official raw NNA or CSV, validate schema and one-hot target. No network required."""
import argparse
import csv
import hashlib
import io
from pathlib import Path
from collections import Counter
from .db import CLASSES, FEATURES, DEFAULT_DB, connect, initialize, insert_dataset, validate_features
SOURCE = 'https://archive.ics.uci.edu/dataset/198/steel+plates+faults'

def parse(path):
    raw = Path(path).read_bytes()
    content = raw.decode('utf-8-sig')
    if Path(path).suffix.lower() == '.nna':
        rows = []
        for i,line in enumerate(content.splitlines(),1):
            if not line.strip(): continue
            values=line.split()
            if len(values)!=34: raise ValueError(f'Satır {i}: 34 sütun bekleniyor')
            rows.append((i,dict(zip(FEATURES+list(CLASSES),values))))
    else:
        reader = csv.DictReader(io.StringIO(content))
        fields = reader.fieldnames or []
        if len(set(fields))!=len(fields) or set(fields) not in (set(FEATURES)|set(CLASSES),set(FEATURES)|{'Fault_Type'}):
            raise ValueError('CSV: 27 özellik + 7 ikili etiket veya Fault_Type bekleniyor')
        rows = list(enumerate(reader,2))
    result=[]
    for i,row in rows:
        if None in row or any(v is None for v in row.values()): raise ValueError(f'Satır {i}: sütun sayısı hatalı')
        if 'Fault_Type' in row:
            label=row['Fault_Type']
        else:
            flags=[float(row[c]) for c in CLASSES]
            if any(x not in (0,1) for x in flags) or sum(flags)!=1: raise ValueError(f'Satır {i}: tam bir pozitif hedef gerekli')
            label=CLASSES[flags.index(1)]
        if label not in CLASSES: raise ValueError(f'Satır {i}: geçersiz etiket')
        result.append((i,validate_features({k:row[k] for k in FEATURES}),label))
    if not result: raise ValueError('Veri dosyası boş')
    return hashlib.sha256(raw).hexdigest(),result

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('file',type=Path); p.add_argument('--db',type=Path,default=DEFAULT_DB)
    args=p.parse_args(); digest,records=parse(args.file)
    initialize(args.db)
    with connect(args.db) as con:
        dataset_id=insert_dataset(con,args.file.name,SOURCE,digest,records)
    print(f'Dataset ID={dataset_id} | {len(records)} kayıt | SHA-256={digest}')
    print('Sınıflar:',dict(Counter(r[2] for r in records)))
    print('Eksik özellik hücresi:',sum(v is None for _,x,_ in records for v in x.values()))

if __name__=='__main__': main()
