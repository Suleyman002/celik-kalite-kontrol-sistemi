"""Retrieve original dataset from UCI; verify format before saving."""
import io, urllib.request, zipfile, tempfile
from pathlib import Path
from .db import ROOT
from .import_data import parse
URLS=['https://archive.ics.uci.edu/static/public/198/steel+plates+faults.zip','https://archive.ics.uci.edu/ml/machine-learning-databases/00198/Faults.NNA']
def main():
    dest=ROOT/'data/raw/Faults.NNA'; dest.parent.mkdir(parents=True,exist_ok=True)
    if dest.exists():
        if len(parse(dest)[1])!=1941: raise ValueError('Mevcut veri 1941 satır değil.')
        print(dest); return
    for url in URLS:
        try:
            with urllib.request.urlopen(url,timeout=25) as response: raw=response.read(2_000_000)
            if zipfile.is_zipfile(io.BytesIO(raw)):
                with zipfile.ZipFile(io.BytesIO(raw)) as z:
                    member=next(x for x in z.namelist() if Path(x).name=='Faults.NNA'); raw=z.read(member)
            with tempfile.TemporaryDirectory() as t:
                f=Path(t)/'Faults.NNA'; f.write_bytes(raw); sha,rows=parse(f)
                if len(rows)!=1941: raise ValueError('1941 kayıt bekleniyor')
            dest.write_bytes(raw); print(f'{dest}\nSHA256: {sha}'); return
        except Exception as e: print(f'UCI indirme hatası: {e}')
    raise SystemExit('UCI sayfasından ZIP indirin; Faults.NNA dosyasını data/raw/ içine koyun.')
if __name__=='__main__': main()
