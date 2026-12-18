# Güncel teslim kanıtları — 18 Aralık 2026

## Gerçek deney
- `artifacts/run_uci_20261217/`: gerçek deney özetleri, üç model, ayrım manifesti, sınıf metrikleri ve karışıklık matrisleri.
- `data/steelai.sqlite3`: üç modelin 1.167 holdout tahmini ve gerçek yerel Ollama denemeleri.
- Önceki 28 başarılı gerçek veri kontrolünde Ollama NOT_RUN; sonraki gerçek rapor denemeleri `LLM_KANIT.json` içinde.
- `TESLIM_DOGRULAMA.json`: teslim kopyasında kontrol edilen arşiv, veri tabanı ve model özetleri.
- `OTOMATIK_TEST_GUNLUGU.txt`: 18 Aralık'ta teslim kaynak kodu üzerinde yeniden çalıştırılan 44 test.

## GitHub ve yayın (öğrencinin ekran görüntülerinde görülen sonuç)
- Grup deposu: https://github.com/Suleyman002/celik-kalite-kontrol-sistemi
- PR: https://github.com/Suleyman002/celik-kalite-kontrol-sistemi/pull/1
- SQLite bağlantı temizliği ve UTF-8 taşınabilirliği: 7a7da53.
- CI UTF-8 ortam ayarları: 93f7e18; Windows/Linux başarılı; PR ekranında 4 başarılı kontrol.
- PR merge: 74b0f94. Güncel repo README commit: 2ce69ea.
- Statik sentetik vitrin: https://azimbekatamyradov.github.io/steelai-demo/ (18 HTML, toplam 23 dosya). Tam Python/SQLite/Ollama uygulaması yerelde çalışır.

Bu teslim paketindeki teknik rapor ve kanıt dosyaları günceldir; bu yeni dokümantasyon dosyaları yeniden GitHub'a gönderilmiş değildir. MEBİS teslimi ayrıca yapılmalıdır.

## LLM içerik sınırlılığı
İstek 1 zaman aşımı; istek 2 geçerli JSON, fakat İngilizce ve çelik alanıyla ilgisiz öneriler; istek 3 geçerli JSON, Türkçe ağırlıklı ama anlatım ve içerik kusurları mevcut. Üçü de tahmin #962 için yapılmıştır: Other_Faults, güven yaklaşık %29,72, insan incelemesi gerekli. İstem metni değiştirilmesine rağmen prompt_version aynı kalmıştır; input hash model girdisini temsil eder, istem metni hash'i değildir. Alan uzmanı değerlendirmesi yoktur.
