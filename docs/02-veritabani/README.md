# Faz 2 — Veri tabanı tasarımı ve doğrulama

**Sürüm:** 0.2.0 · 17.12.2026 · **Durum:** SQLite şeması kuruldu, Python erişim katmanı ve veri alma doğrulayıcısı yazıldı; 13 otomatik test geçti. Gerçek UCI kayıtları henüz aktarılmadı.

## 1. Amaç ve mevcut proje ile uyum
Kasım ayındaki BRD veri tabanı taslağında tanımlanan `datasets`, `steel_records`, `model_runs`, `predictions` ve `quality_reports` tabloları korunmuştur. Sınıf adlarının tutarlılığı için `fault_classes` referans tablosu eklenmiştir. Orijinal FRD konsol/metin tabanlı çıktı öngörür; veri tabanı ve basit web ekranı, bu gereksinimleri değiştirmeyen prototip genişletmeleridir. FR-01–02 veri alma, FR-03–05 ön işleme, FR-06–08 modelleme, FR-09–12 raporlama olarak korunur. Veri tabanı, model ve LLM'nin yerine geçmez: her ikisinin çıktılarını izlenebilir biçimde saklar.

## 2. Teknoloji kararı ve alternatifler
SQLite, Python'un standart `sqlite3` modülüyle çalışır; sunucu kurmadan tek dosyada ilişkisel veriyi saklar. İşlemler transaction içinde yürütülür; PK, FK, UNIQUE ve CHECK kısıtlarıyla kayıt bütünlüğü korunur. Bu akademik prototipte az sayıda eşzamanlı kullanıcı varsayılır. PostgreSQL yoğun eşzamanlı yazma, merkezi kullanıcı yetkilendirmesi ve kalıcı bulut depolaması gerektiğinde daha uygun olabilir. CSV tek başına veri seti paylaşımı için basittir fakat tahmin–model–rapor ilişkilerini ve referans bütünlüğünü doğrudan yönetmez. SQLite'ın bulut diskinde kalıcı olacağı garanti edilmez; canlı demo geçici disk kullanıyorsa veri kaybolabilir.

## 3. Kavramsal ER diyagramı
![SteelAI veri tabanı ER diyagramı](ER_DIYAGRAMI.png)

```mermaid
erDiagram
 DATASETS ||--o{ STEEL_RECORDS : contains
 DATASETS ||--o{ MODEL_RUNS : trains
 FAULT_CLASSES ||--o{ STEEL_RECORDS : labels
 FAULT_CLASSES ||--o{ PREDICTIONS : classifies
 STEEL_RECORDS ||--o{ PREDICTIONS : input
 MODEL_RUNS ||--o{ PREDICTIONS : produces
 PREDICTIONS ||--o{ QUALITY_REPORTS : explains
```
Her tahminin model ve veri kaydı aynı veri setine ait olmalıdır. Bu iş kuralı bileşik yabancı anahtarlarla denetlenir. Bir tahmin için LLM tekrar denenebilir; her rapor ayrı satır olarak tutulur. Raporun hata türü ve güven skoru `predictions` üzerinden okunur, LLM bunları yeniden yazmaz.

## 4. Veri sözlüğü
Aşağıda `PK` birincil anahtar, `FK` yabancı anahtar, `UQ` benzersiz değer anlamındadır. Ayrıntılı ve yürütülebilir şema `steelai/schema.sql` dosyasındadır.

| Tablo | Alan | Tip / kural | İşlev |
|---|---|---|---|
| fault_classes | code | TEXT PK | Kaynaktaki yedi sınıfın sabit kodu |
| fault_classes | label_tr | TEXT NOT NULL | Türkçe gösterim etiketi (yaklaşık) |
| datasets | dataset_id | INTEGER PK | Veri seti kimliği |
| datasets | name, source | TEXT NOT NULL | Dosya adı ve kaynak |
| datasets | sha256 | TEXT UQ, 64 hex | Aynı dosyanın yeniden eklenmesini önleme |
| datasets | row_count, feature_count | INTEGER, pozitif / 27 | Satır ve özellik sayısı |
| datasets | imported_at | TEXT UTC | İçe aktarma zamanı |
| steel_records | record_id | INTEGER PK | Tekil kusur kaydı |
| steel_records | dataset_id | INTEGER FK | Kaynak veri seti |
| steel_records | source_row | INTEGER, pozitif | Ham dosya satır referansı |
| steel_records | features_json | TEXT, JSON object | 27 özellik; eksik hücre null |
| steel_records | actual_fault | TEXT FK | Gerçek hedef sınıfı |
| model_runs | model_run_id | INTEGER PK | Deney/eğitim kimliği |
| model_runs | dataset_id | INTEGER FK | Deneyin veri kaynağı |
| model_runs | algorithm | TEXT, üç izinli değer | LR, DT veya RF |
| model_runs | parameters_json | TEXT JSON | Hiperparametre ve deney ayarları |
| model_runs | split_seed | INTEGER | Tekrarlanabilir eğitim/test ayrımı |
| model_runs | cv_macro_f1 | REAL, 0–1 veya NULL | Eğitim içi doğrulama ölçütü |
| model_runs | accuracy, precision_macro, recall_macro, f1_macro | REAL, 0–1 veya NULL | Test performansı; gerçek değerler sonraki fazda |
| model_runs | model_path | TEXT veya NULL | Model dosyasının yolu |
| model_runs | trained_at | TEXT UTC | Eğitim kayıt zamanı |
| predictions | prediction_id | INTEGER PK | Tahmin kimliği |
| predictions | dataset_id, record_id, model_run_id | INTEGER, bileşik FK | Aynı veri setinden kayıt ve deney |
| predictions | predicted_fault | TEXT FK | Modelin tahmini |
| predictions | confidence | REAL, 0–1 veya NULL | Model olasılığı, kesin teşhis değil |
| predictions | predicted_at | TEXT UTC | Tahmin zamanı |
| quality_reports | report_id | INTEGER PK | Rapor kimliği |
| quality_reports | prediction_id | INTEGER FK | Rapora dayanak tahmin |
| quality_reports | possible_causes, solution_suggestion | TEXT veya NULL | LLM'nin olası neden ve önerileri |
| quality_reports | llm_status | TEXT, success/error/not_configured | Gerçek çağrı durumu |
| quality_reports | llm_provider, llm_model | TEXT veya NULL | İzlenebilir sağlayıcı ve model |
| quality_reports | error_message | TEXT veya NULL | Gizli bilgi içermeyen hata açıklaması |
| quality_reports | created_at | TEXT UTC | Rapor kayıt zamanı |

## 5. Veri alma ve kalite kontrolü
Kaynak: UCI Machine Learning Repository, Steel Plates Faults, https://archive.ics.uci.edu/dataset/198/steel+plates+faults. Kaynak 1.941 örnek ve 27 özellik bildirir. Ham NNA biçimindeki ilk 27 alan özellik, sonraki 7 alan hedef sınıflarıdır. CSV biçiminde aynı 34 sütun veya 27 özellik + `Fault_Type` alanı kabul edilir. Her hedef vektöründe yalnızca bir 1 bulunmalıdır; bilinmeyen sınıf, sonsuz değer ve hatalı sütun yapısı reddedilir. Eksik özellikler NULL olarak saklanır; ortalama ataması ve ölçekleme sonraki fazda yalnızca eğitim verisinde öğrenilir. Kopya dosya SHA-256 ile tanınır; farklı dosyalar içinde tekrar eden gözlemler ayrıca veri hazırlama aşamasında kontrol edilmelidir. Tüm kayıtlar tek transaction ile eklenir. İçerik doğrulaması Python katmanında yapılır; SQL tek başına 27 JSON alanının her birini kontrol etmez. Doğrudan SQL yazan istemciler bu kontrolü atlamamalıdır.

### Özellik grupları
- Konum ve geometri: X_Minimum, X_Maximum, Y_Minimum, Y_Maximum, Pixels_Areas, X_Perimeter, Y_Perimeter.
- Parlaklık: Sum_of_Luminosity, Minimum_of_Luminosity, Maximum_of_Luminosity, Luminosity_Index.
- Levha/üretim: Length_of_Conveyer, TypeOfSteel_A300, TypeOfSteel_A400, Steel_Plate_Thickness.
- Şekil ve türetilmiş ölçümler: Edges_Index, Empty_Index, Square_Index, Outside_X_Index, Edges_X_Index, Edges_Y_Index, Outside_Global_Index, LogOfAreas, Log_X_Index, Log_Y_Index, Orientation_Index, SigmoidOfAreas.

Veri sözleşmesinde hedef sütunları girdi özelliklerinden kesin olarak ayrılır. `K_Scatch` yazımı kaynakla uyum için korunur. Gerçek veri henüz indirilip doğrulanamadığı için sınıf frekansı ve eksik değer sayısı bu belgeye sonuç olarak eklenmemiştir.

## 6. Fiziksel tasarım ve bütünlük
Beş indeks, veri seti/sınıf, model çalışması, tahmin geçmişi ve rapor ilişkileri üzerinden sorgulamayı destekler. JSON alanı, 27 özellik sütununu sabit bir sözleşme üzerinden taşıyan kontrollü bir tasarım tercihidir; SQL içinde özellik bazlı analiz yoğunlaşırsa tipli kolonlara geçiş düşünülebilir. `v_quality_history` görünümü model, gerçek etiket, tahmin, güven, rapor ve durum bilgilerini birleştirir. Foreign key denetimi her bağlantıda açılır. Parametreli SQL, kullanıcı verisinin SQL komutu olarak yorumlanmasını önler. Model/API anahtarı veri tabanına yazılmaz. Model dosyaları ayrı dosya sisteminde tutulur. Şema sürümü `PRAGMA user_version=1` ile işaretlenir; yeni şema değişiklikleri ayrıca migration gerektirir.

## 7. Test ve doğrulama kanıtı
13 otomatik test geçmiştir: şema bütünlüğü, uçtan uca sentetik kayıt zinciri, tekrar aktarım, farklı veri setinden model ile tahmin engeli, güven aralığı, sınıf doğrulaması, özellik eksikliği, sonsuz değer, rapor başarı içeriği, transaction geri alma, CSV one-hot, hatalı ve geçerli NNA. Ayrıntılı çıktı `TEST_SONUCLARI.txt` dosyasındadır. `PRAGMA integrity_check` sonucu `ok`; `PRAGMA foreign_key_check` boş sonuç döndürmüştür. Bunlar gerçek model başarısını veya gerçek LLM API yanıtını kanıtlamaz. Testlerde kullanılan veriler sentetiktir ve teslim edilen boş veri tabanına eklenmemiştir.

## 8. Çalıştırma (Windows PowerShell)
Proje kökünde terminal açılır. Python 3.10+ (JSON fonksiyonlarını destekleyen SQLite) gerekir.

```powershell
py -m steelai.db
py -m unittest discover -s tests -v
```
UCI veri seti indirildikten sonra `Faults.NNA` dosyası `data/raw` içine konur:
```powershell
py -m steelai.import_data data/raw/Faults.NNA
```
CSV kullanılırsa dosya yolu `.csv` ile değiştirilir. Veri seti kimliği, satır sayısı, SHA-256, sınıf dağılımı ve eksik hücre sayısı terminalde görünür. Yeniden aynı dosyayı aktarmak kayıtları çoğaltmaz.

## 9. Sonraki faza devir
Model eğitimi bu veriyi okuyacak, eğitim/test ayrımını ve dönüşümleri gerçekleştirecek, üç model için deney ayarlarını ve ölçümleri kaydedecektir. Seçilen modelin tahmini LLM'ye iletilir; LLM'nin başarısız çağrıları `error`, anahtar yoksa `not_configured` olarak işaretlenir. LLM tahmin güvenini değiştiremez. Canlı sunumdan önce gerçek veri ve model sonuçları doğrulanmalıdır.

## 10. Final sınavı için teknik açıklama (bu faz)
Veri tabanı tasarımı sırasında model deneyleri, veri kayıtları, tahminler ve LLM raporlarını birbirine bağlayan ilişkisel bir yapı kuruldu. SQLite tercihinin nedeni ayrı sunucuya ihtiyaç duymayan, Python ile doğrudan çalışan ve bütünlük kurallarını destekleyen bir çözüm olmasıdır. Aynı veri setinin farklı model deneylerinde kullanılabilmesi, hangi tahminin hangi deneyden üretildiğinin geriye dönük bulunması ve başarısız LLM çağrılarının başarı olarak kaydedilmemesi için ayrı tablolar tanımlandı. Şema ve kod sentetik girdilerle 13 otomatik testten geçti; gerçek veri aktarımı ve model eğitimi henüz doğrulanmadı. Bu açıklama tamamlanan faza aittir; sonraki aşamalar için gerçekleşmemiş sonuç eklenmemelidir.
