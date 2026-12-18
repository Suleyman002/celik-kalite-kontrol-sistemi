# Faz 04 — Kullanıcı arayüzü ve deney izleme konsolu

**Sürüm:** 0.4.0 · 17 Aralık 2026  
**Durum:** Yerel, çalışan salt okunur web arayüzü; 27 otomatik test başarılı. Gerçek UCI deneyleri ve gerçek LLM bağlantısı henüz doğrulanmadı.

## 1. Amaç ve kullanıcı senaryosu

Kalite kontrol uzmanı, veri setinin yapısını ve model deneylerini inceler; düşük güvenli veya hatalı tahminleri filtreler; tek bir tahminin 27 girdi özelliğini ve varsa ilişkili LLM raporunu görür. Proje yöneticisi ve akademik değerlendirici aynı deney grubundaki modellerin performansını karşılaştırabilir. Kullanıcı, CSV çıktısıyla filtrelenen tahminleri başka bir analiz aracında inceleyebilir. Arayüz veri tabanından okur; ölçüm değerlerini değiştirmez, yeni model eğitmez ve şu anda yeni tahmin veya rapor üretmez.

## 2. Ekranlar ve kabul kriterleri

| Ekran | İşlev | Kabul kriteri |
|---|---|---|
| Genel bakış | Ham kayıt, model çalışması, seçili modelin test accuracy'si, başarılı LLM rapor sayısı | Veri yokken sahte metrik yerine boş durum |
| Veri kalitesi | 7 sınıf, 27 özellik, eksik hücre, aynı özellik vektörleri, SHA-256, kaynak | Gerçek ve sentetik kayıtlar ayrı veri tabanlarında |
| Model laboratuvarı | CV Macro-F1, test Accuracy/Precision/Recall/Macro-F1, 7×7 confusion matrix, sınıf bazlı metrik ve parametreler | Aynı deney dizinine ait modeller karşılaştırılır; farklı deneyler karıştırılmaz |
| Kusur inceleme | Tahmin sınıfı, doğru/yanlış/düşük güven filtresi, ayarlanabilir eşik, 27 özellik detayları | Seçili modele ait kayıtlar; CSV filtreyle aynı kapsamda |
| LLM raporları | Hata türü, güven, olası neden, çözüm, API durumu ve sağlayıcı | Rapor yoksa açık bildirim; uydurma öneri yok |
| Sistem mimarisi | Veri kaynağı → model → SQLite → UI → LLM planı | Yapılmış ve planlanan bileşenler ayrı gösterilir |

## 3. Teknik mimari ve seçimler

```mermaid
flowchart LR
  A[UCI veya operatör girdisi] --> B[Ön işleme ve modelleme]
  B --> C[(Gerçek SQLite)]
  D[Sentetik eğitim deneyi] --> E[(Ayrı demo SQLite)]
  C --> F[Salt okunur repository]
  E --> F
  F --> G[Python HTTP / HTML / CSS]
  G --> H[Tarayıcı]
  G --> I[Filtrelenmiş CSV]
```

İlk plan Streamlit kullanmaktı. Faz 4'te ek bağımlılık olmadan doğrudan sınanabilen Python `http.server`, `sqlite3`, HTML5 ve CSS tercih edildi. Bu karar işlevsel bir yerel prototip ortaya çıkarmayı kolaylaştırdı; ancak `http.server` üretim sunucusu değildir. İnternete doğrudan açılmamalı. Sonraki deployment fazında barındırma altyapısı yeniden değerlendirilecek. Arayüz doğrudan eğitim modellerini veya joblib dosyalarını açmaz: kayıtlı performans ve tahminleri okur. Eğitim ve sunum katmanı böylece ayrılır.

**Neden SQLite?** Önceki fazda oluşturulmuş ilişkisel modelle doğrudan uyumludur, kurulum gerekmez. PostgreSQL çok kullanıcılı bir sistemde daha uygun olabilir; bu yerel akademik prototipte ek altyapı zorunlu değildir.

**Neden sunucu tarafında HTML?** Ekran verisi tek bir güvenilir kaynaktan üretilir, üçüncü taraf CDN veya JavaScript gerekmez; bu ayrıca çevrim dışı kullanımı kolaylaştırır. Daha gelişmiş etkileşimler gerektiğinde Streamlit veya ayrı frontend/API katmanı değerlendirilebilir.

## 4. Doğruluk, izlenebilirlik ve güvenlik

- Gerçek mod varsayılandır. Sentetik demo yalnızca açık seçimle açılır; her ekranda uyarı bulunur ve CSV'de `SYNTHETIC_TEST` etiketi vardır. Demo 315 sentetik kayıtla Faz 3 eğitim kodunun hızlı (3 katlı CV) çalıştırılmasıyla üretildi. Gerçek UCI ölçümü değildir. Demo model dosyaları pakette yoktur, yalnızca okunabilir deney kayıtları saklanır.
- Seçilen veri seti ve model çalışması filtreleri korunur. Model grupları mevcut `model_path` dizinine göre ayrılır; eski mutlak yollar okunur ama model dosyası yüklenmez. Gelecekte kalıcı `experiment_id` alanı daha sağlam bir çözüm olacaktır.
- CV Macro-F1 model seçiminin temelidir; test skorları sonuçların bağımsız ölçümüdür. %80 accuracy hedefi garanti değildir. Karışıklık matrisi ve sınıf metrikleri seçili modelin tahminlerinden hesaplanır. Payda sıfır olduğunda ilgili metrik sıfır olarak gösterilir.
- Güven eşiği yalnızca manuel inceleme kuyruğunu filtreler; model veya tahminleri değiştirmez. En büyük sınıf olasılığı kalibre edilmiş güvenilirlik ölçüsü değildir. Bu fazda yeni tahmin yerine ayrılmış test verisindeki kayıtlı tahminler incelenir.
- `mode=ro` ve `PRAGMA query_only=ON`; parametreli SQL, HTML escape, CSP, no-store, sabit iki DB yolu, izinli HTTP uçları. API anahtarı veya kullanıcı yüklemesi alınmaz. CSV en fazla 10.000 filtrelenmiş kayıt döndürür; ekran ilk 200'ü gösterir. Kullanıcı kimlik doğrulaması ve ağ güvenliği üretim dağıtımı öncesinde eklenmelidir.
- Verinin SHA-256 değeri izlenebilirlik sağlar, fakat tek başına dosyanın UCI'den geldiğini kanıtlamaz. Gerçek deneyde veri kaynağının ayrıca doğrulanması gerekir.

## 5. Çalıştırma (Windows)

1. ZIP'i tümüyle ayıkla; `SteelAI` klasörüne gir.
2. Python 3 kuruluysa `CALISTIR_FAZ04.bat` dosyasına çift tıkla. Bu ekran için pip kurulumu gerekmez.
3. Tarayıcı otomatik açılmazsa `http://127.0.0.1:8765/` adresini aç. Gerçek veri modu başlangıçta boş olabilir; **Sentetik demo** seçeneğiyle işlevleri dene.
4. Gerçek veri için önce `CALISTIR_FAZ03.bat` ile eğitim işlemini yürüt. Başarılı eğitimden sonra web sayfasını yenile. İndirme engellenirse UCI'nin resmi sayfasından ZIP'i indirip `Faults.NNA` dosyasını `data/raw/` klasörüne koy.
5. Sunucuyu durdurmak için terminalde Ctrl+C. Port doluysa proje klasöründe `py -3 -m steelai.ui --port 8766` komutunu çalıştır.

Linux/macOS: proje klasöründe `python3 -m steelai.ui`. Demo yeniden üretilecekse önce mevcut `data/demo_synthetic.sqlite3` dosyasını bilinçli olarak kaldır, Faz 3 bağımlılıklarını kur, ardından `python -m steelai.make_demo` çalıştır.

## 6. Testler ve ekran görüntüleri

`python -m unittest discover -s tests -v` (önceki fazların eğitim testleri için requirements.txt gerekir).

- [27 otomatik test sonucu](TEST_SONUCLARI.txt): 16 eski test + 11 UI testi. Boş durum, veri ayrımı/HTML kaçışlama, sayfa erişimi, deney izolasyonu, CSV, yanlış tahmin filtresi, rapor kaçışlama, geçersiz deney, salt okunur bağlantı, 404, güvenlik başlıkları.
- [Tarayıcı render testi](TARAYICI_TESTI.txt): gerçek HTTP yanıtları ve CSS Chromium'da render edildi, 393 px mobil görünüm yatay taşma kontrolünden geçti. Ortam doğrudan tarayıcı navigasyonunu kısıtladığından link tıklama ve CSV uçları HTTP testlerinde ayrıca doğrulandı. Windows üzerinde doğrudan çift tıklama henüz test edilmedi.
- [Genel bakış](screenshots/02_demo_genel_bakis.png), [veri kalitesi](screenshots/03_veri_kalitesi.png), [model laboratuvarı](screenshots/04_model_laboratuvari.png), [kusur inceleme](screenshots/05_kusur_inceleme.png), [LLM bekleme](screenshots/06_llm_bekleniyor.png), [mimari](screenshots/07_mimari.png), [tahmin detayı](screenshots/08_tahmin_ayrinti.png), [mobil](screenshots/09_mobil_gorunum.png). Tüm deney metrikleri sentetik örnektir.

## 7. Final için teknik çalışma notları

- UI neyi çözüyor? Konsol çıktısını veri seti, model ve tekil tahmin bağlamında incelemeye imkân sağlar. Kullanıcı hata türü ve güvene göre filtreleyip kayıtları dışa aktarabilir.
- Backend ile arayüz nasıl bağlandı? Mevcut SQLite şemasına salt okunur repository üzerinden bağlanır. Parametreli SQL sorguları sonuçları filtreler ve Python HTML'yi sunar. Tarayıcı veriyi değiştirmez.
- Neden demo ayrı? Gerçek eğitim sonucu yokken işlevleri doğrulamak, sentetik metriklerin akademik sonuçlarla karışmasını engellemek için. Demo başarısı gerçek çelik kusuru sınıflandırma başarısı değildir.
- Neden güven eşiği? Yanlış karar riskini azaltmak için ön inceleme kuyruğu oluşturmak; düşük skor kullanıcıya uyarı verir. Bu eşik deneysel ve kalibrasyonsuzdur, üretim güvenliği garantisi vermez.
- Hangi problemle karşılaşıldı? Streamlit bağımlılığının bu ortamda mevcut olmaması nedeniyle yerel, ek bağımlılıksız bir sunum katmanı tercih edildi. Tarayıcı doğrudan localhost navigasyonunu engelledi; HTTP testleri ve render kontrolü ayrı yürütüldü. UCI verisi ve LLM entegrasyonu henüz gerçek sonuç üretmedi.

## 8. Sonraki faz sınırı

Yeni kullanıcı girdisiyle tahmin, LLM API çağrısı ve yanıt doğrulaması, rapor kaydetme, canlı yayın ve gerçek veriyle uçtan uca test henüz tamamlanmadı. Bu faz salt okunur arayüzdür; tamamlanmamış işlevler başarı olarak sunulmamalıdır.
