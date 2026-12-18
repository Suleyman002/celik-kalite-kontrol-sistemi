# Veri dosyaları

Güncel teslim ZIP'inde öğrencinin sağladığı UCI ham dosyaları (`raw/Faults.NNA`, `raw/Faults27x7_var`) ve eğitilmiş gerçek deneyin `steelai.sqlite3` veri tabanı bulunur. Gerçek veri: 1.941 kayıt, 27 giriş özelliği, 7 sınıf. Kaynak ve lisans: https://archive.ics.uci.edu/dataset/198/steel+plates+faults (CC BY 4.0). SHA-256 ve ayrıntılar artifacts/run_uci_20261217/data_audit.json içinde yer alır.

`demo_synthetic.sqlite3` ayrı sentetik demo veri tabanıdır, gerçek UCI sonucu değildir. Gerçek veri, model dosyaları ve çalışma DB'si GitHub kaynağında yer almaz; teslim ZIP'inde yerel yeniden çalıştırma için korunur. Testler geçici dizinlerde sentetik veri kullanır.
