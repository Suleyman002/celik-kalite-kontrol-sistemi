# SteelAI | Akıllı Kalite Kontrol Sistemi

**Ders:** Veri Madenciliği ve İş Zekâsı — İstanbul Medipol Üniversitesi  
**Proje:** Demir-Çelik Üretiminde Büyük Dil Modelleri ve İstatistiksel Modellerle Akıllı Kalite Kontrol Sistemi  
**Sürüm:** 0.7.1 — gerçek veri deney paketi  
**Tarih:** 17 Aralık 2026  
**Çalışma türü:** Mevcut grup projesini temel alan bireysel prototip geliştirme taslağı. Ekip katkıları ayrıca doğrulanmalıdır.

## Amaç
UCI Steel Plates Faults veri setindeki sayısal kusur özelliklerinden yedi hata sınıfını tahmin etmek; üç sınıflandırma modelini karşılaştırmak; tahmini ve model güven skorunu LLM ile anlaşılır bir kalite kontrol raporuna dönüştürmek.

## Dokümantasyon
- [Proje analizi ve gereksinimler](docs/01-analiz/README.md)
- [Faz planı ve kabul kriterleri](docs/01-analiz/FAZ_PLANI.md)
- [Teknik kararlar ve sınav çalışma notu](docs/01-analiz/TEKNIK_KARARLAR.md)

- [Veri tabanı tasarımı, veri sözlüğü ve çalıştırma](docs/02-veritabani/README.md)
- [Otomatik test çıktısı](docs/02-veritabani/TEST_SONUCLARI.txt)

- [Modelleme ve deney protokolü](docs/03-modelleme/README.md)
- [Faz 3 otomatik test çıktısı (sentetik veri)](docs/03-modelleme/TEST_SONUCLARI.txt)

- [Faz 4 — kullanıcı arayüzü, ekranlar ve testler](docs/04-arayuz/README.md)

- [Faz 5 — backend, Ollama, güvenlik ve sınav notları](docs/05-backend/README.md)
- [Faz 5 — 37 otomatik test](docs/05-backend/TEST_SONUCLARI.txt)

- [Faz 6 — sistem doğrulaması, kanıtlar ve Windows çalıştırma](docs/06-dogrulama/README.md)
- [Faz 6 — test günlüğü](docs/06-dogrulama/TEST_SONUCLARI.txt)

- [Faz 7 — GitHub, yerel dağıtım ve statik vitrin](docs/07-deployment/README.md)
- [Faz 7 — otomatik testler](docs/07-deployment/TEST_SONUCLARI.txt)

## Gerçek veri deneyinin güncel kanıtları
- [Gerçek deney sonuçları ve sınav güncellemesi](docs/09-gercek-veri/README.md)
- [Model sonuçları](artifacts/run_uci_20261217/summary.json)
- [Gerçek veri doğrulaması](artifacts/run_uci_20261217/real_verification.json)
- Eski Faz 1–8 belgeleri tarihsel sentetik deneyleri içerir; gerçek sonuçlar için Faz 09 ekini esas alın.

## Hızlı başlatma (Windows)

**Yeni:** `CALISTIR_GERCEK.bat` hazır eğitimli modelleri ve gerçek veritabanını açar. Yeniden eğitim gerekmez.

```powershell
CALISTIR_FAZ07.bat
# Sistem doğrulaması: CALISTIR_FAZ06.bat
# Statik vitrin: VITRIN_OLUSTUR.bat
# Gerçek veri eğitimi için ayrıca: CALISTIR_FAZ03.bat
```

Gerçek veri indirme/aktarma için [data/README.md](data/README.md).

## Durum
- [x] Faz 1 — analiz ve planlama dokümanları
- [x] Faz 2a — SQLite şeması, erişim katmanı ve veri alma doğrulayıcısı (13 test geçti)
- [x] Faz 2b — gerçek UCI verisinin içe aktarılması ve analizi
- [x] Faz 3a — modelleme kodu ve sentetik entegrasyon testi
- [x] Faz 3b — gerçek UCI deneyi ve ölçülmüş sonuçlar
- [x] Faz 4a — yerel salt okunur UI ve SQLite bağlantısı (27 test geçti)
- [x] Faz 5a — kayıtlı veride yeniden tahmin, LLM API kodu ve rapor saklama (taklit servisle test)
- [ ] Faz 5b — gerçek Ollama modeliyle uçtan uca doğrulama
- [x] Faz 6a — 39 otomatik test ve 37 tam akış kontrolü (sentetik + taklit LLM)
- [ ] Faz 6b — gerçek veri ve Ollama doğrulaması
- [x] Faz 7a — yerel dağıtım ve statik vitrin hazırlığı (44 otomatik test)
- [ ] Faz 7b — GitHub hesabına yükleme, uzaktaki CI ve canlı statik yayın
- [x] Faz 8 — sonuç dokümantasyonu ve bireysel sınav hazırlığı

Bu sürüm analiz, veri tabanı, modelleme kodu ve yerel çalışan web arayüzü içerir. Sentetik demo ayrı bir veri tabanında tutulur ve açıkça etiketlenir. Kullanıcı tarafından sağlanan UCI arşivi ile 1.941 kayıt aktarılmış, üç model eğitilmiş ve ayrılmış test kümesinde Random Forest %80,21 Accuracy ve %81,17 Macro-F1 elde etmiştir. 28 ek gerçek veri kontrolü başarılıdır. Sentetik testler yalnızca teknik doğrulama içindir. LLM bağlantı kodu ve kontrollü yerel işlemler eklendi; gerçek Ollama çalıştırması ve herkese açık canlı yayın henüz yapılmadı. Yeni etiketsiz giriş bu sürümde yoktur. API anahtarları hiçbir zaman depoya eklenmemelidir. Faz 7 statik vitrin, gerçek uygulama değildir; yalnızca sentetik sonuçları gösterir. GitHub Pages için manuel yayın iş akışı hazırdır; yayın henüz yapılmadı.

Veri kaynağı: [UCI Steel Plates Faults](https://archive.ics.uci.edu/dataset/198/steel+plates+faults).
