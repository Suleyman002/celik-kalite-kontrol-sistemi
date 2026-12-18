# Veri dosyaları

`steelai.sqlite3` bu fazda oluşturulmuş boş şemadır (7 referans sınıf dışında veri yoktur). GitHub için tekrar oluşturulabilir; `.gitignore` çalışma veritabanını dışlar. UCI ham veri seti resmi sayfasından indirilir: https://archive.ics.uci.edu/dataset/198/steel+plates+faults. ZIP içindeki `Faults.NNA` dosyasını `data/raw/` dizinine çıkarın. Proje kökünde `py -m steelai.import_data data/raw/Faults.NNA` çalıştırın. Gerçek veri bu pakette yer almıyor. Testler geçici dizinlerde sentetik veri kullanır.

Faz 3: `CALISTIR_FAZ03.bat` veya `python -m steelai.fetch_data` ile otomatik indirme denenebilir. `python -m steelai.train data/raw/Faults.NNA` veriyi aktarır ve eğitim sonuçlarını kaydeder. Gerçek veri dosyası bu sürümde bulunmuyor.

## Faz 4 demo
`demo_synthetic.sqlite3` yalnızca sentetik test deneyi içerir. Gerçek UCI verisi veya gerçek üretim sonucu değildir. `steelai.sqlite3` gerçek mod için ayrı tutulur. Demo dosyası UI önizlemesi için paylaşılabilir; gerçek veritabanı GitHub dışında tutulmalıdır.
