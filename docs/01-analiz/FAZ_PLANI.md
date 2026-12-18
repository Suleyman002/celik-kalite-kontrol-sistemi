# Hızlandırılmış faz planı

Takvim bir çalışma günü içinde MVP geliştirmeyi hedefleyen iş sırasıdır; süre garantisi veya tamamlanmış işlem kaydı değildir. Önce çekirdek sistem, sonra ek özellikler. Hesap erişimi gerektiren yayın adımları kullanıcı tarafından tamamlanmalıdır.

| Faz | İş paketi | Çıkış kriteri |
|---|---|---|
| 1 — Analiz | BRD/FRD eşleştirme, kapsam, risk, mimari ve kararlar | Bu dokümanlar mevcut. |
| 2 — Veri tabanı/veri | SQL şeması, veri alma, CSV doğrulama, kalite özeti | Gerçek veri okunur; kayıt sayısı ve sınıf dağılımı doğrulanır; FK testleri geçer. |
| 3 — ML | %80/%20 ayrım, pipeline, class weights, üç model, CV, test | Gerçek accuracy/precision/recall/F1, karışıklık matrisi, kaydedilmiş model. |
| 4 — UI/backend/LLM | CSV ve örnek tahmin ekranı, rapor servisi, kayıt geçmişi | Arayüzden tahmin ve veritabanı kaydı; yetkili API ile gerçek LLM yanıtı veya açık başarısızlık. |
| 5 — Test/yayın | Birim ve entegrasyon testleri, README, GitHub ve bulut | Test sonuçları kaydedilir; depo ve erişim varsa canlı URL doğrulanır. |
| 6 — Sınav hazırlığı | Deney çıktıları, teknik kararlar, gerçek hatalar ve çözümler | Gerçek uygulamaya dayanan teknik anlatım ve soru-cevap. |

## Kabul testleri (taslak)
| Test | Beklenen sonuç | İlgili FR |
|---|---|---|
| TC-01 | Geçerli CSV okunur; yanlış sütun ve geçersiz etiket reddedilir. | 01–02 |
| TC-02 | Katmanlı ayrım ve yalnız eğitimde öğrenilen dönüşümler; sınıf dengeleme test verisini değiştirmez. | 03–05 |
| TC-03 | Üç model eğitilir ve yeniden üretilebilir karşılaştırma oluşur. | 06 |
| TC-04 | Test metrikleri ve 7×7 confusion matrix gerçek tahminlerle tutarlıdır. | 07–08 |
| TC-05 | Prompt, model sınıfı ve skorunu doğru taşır. | 09 |
| TC-06 | Geçerli API cevabı ayrıştırılır; anahtar yoksa/hata varsa durum açıkça gösterilir. | 10–11 |
| TC-07 | Rapor dört alanla görüntülenir; model skoru korunur. | 12 |
| TC-08 (ek) | SQLite FK ilişkileri korunur; geçersiz kayıt eklenemez. | EXT-01 |
| TC-09 (ek) | Demo ekranında örnek tahmin ve rapor geçmişi görüntülenebilir. | EXT-02 |

Bu testlerin tümü şu anda planlandı, çalıştırılmadı. Orijinal TC belgelerinin ayrıntılı kabul kriterleri ayrıca karşılaştırılmalıdır.

## Kısaltma kararı
Zorunlu: veri, ML modelleri, gerçek LLM entegrasyon yolu, metrikler, teknik açıklama. Basit SQLite ve Streamlit arayüzü korunur. Ayrı FastAPI sunucusu, Docker, CI/CD, geniş hiperparametre taraması, kullanıcı hesabı ve kamera entegrasyonu ertelenir. Canlı yayın yalnızca gerekli hesap ve yetkiler varsa yapılır; yerel demo önceliklidir.
