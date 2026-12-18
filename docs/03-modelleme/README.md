# Faz 03 | Veri mühendisliği, modelleme ve deney yönetimi

**Durum:** Kod tamamlandı; otomatik entegrasyon testleri sentetik veriyle çalıştırıldı. Gerçek UCI dosyası bu ortamda ağ erişimi nedeniyle indirilemedi. Gerçek veri deneyi henüz yapılmadı; aşağıda hiçbir gerçek başarı oranı iddia edilmez.

## 1. Problem ve deney kapsamı
UCI Steel Plates Faults (veri seti 198), 27 sayısal ölçüm ve 7 yüzey kusuru sınıfıyla 1.941 örnek içerir. Hedef sınıflar: Pastry, Z_Scratch, K_Scatch (kaynağın özgün yazımı), Stains, Dirtiness, Bumps, Other_Faults. Sağlam/hasarsız levha sınıfı yoktur; sistem yalnızca kusur türünü sınıflandırır. Gerçek üretim hattı güvenliği için yeterli değildir.

Kaynak: https://archive.ics.uci.edu/dataset/198/steel+plates+faults — UCI Steel Plates Faults, DOI 10.24432/C5J88N. Veri dosyasının lisans bilgisi kaynak sayfasından kontrol edilmelidir.

## 2. Veri mühendisliği ve veri sızıntısı önleme
- Ham NNA (34 sütun) veya CSV (27 özellik + 7 one-hot hedef, ya da Fault_Type) desteklenir. Tam bir pozitif hedef, geçerli sınıf, sonlu sayılar, doğru sütun adları kontrol edilir. Eksik hücreler eğitim içinde medyanla doldurulur; hatalı biçim reddedilir ve kullanıcıya bildirilir. Ham dosya SHA-256 ile izlenir.
- Tam aynı özellikli ve aynı etiketli tekrarlar ayrımdan önce elenir. Çelişkili etiketli özdeş özellikler varsa işlem durdurulur; sessizce etiket uydurulmaz. Bu kontrol birebir tekrarlar içindir, yakın kopyaları veya üretim partisi bağımlılığını garanti etmez.
- %80 eğitim / %20 test, stratified split, random_state=42. Bölme manifesti kaynak satır numaralarını saklar. Sınıf sütunları girdiye dahil edilmez. Test kümesi eğitim ve seçim sırasında kullanılmaz.
- GridSearchCV içinde 5 katlı StratifiedKFold. Medyan ve (LR için) StandardScaler yalnızca ilgili eğitim katında öğrenilir. Ağaçlar ölçekleme olmadan eşiklerle çalışır; bu karar gereksiz dönüşümü önler. Son aşamada seçilen parametreler tüm eğitim kümesinde tekrar fit edilir.
- FR-05 için `class_weight=None` ve `balanced` karşılaştırılır. SMOTE zorunlu değildir; iki çelik türü göstergesinin 0/1 yapısını standart SMOTE ile kesirli sentetik değerlere çevirmemek için sınıf ağırlığı seçildi. SMOTENC ayrı bir ileriki deney olarak değerlendirilebilir. Test verisi hiçbir şekilde yeniden örneklenmez.

## 3. Modeller ve hiperparametre araması
| Model | Arama alanı | Neden |
|---|---|---|
| Logistic Regression | C 0.1, 1, 10; sınıf ağırlığı | Açıklanabilir, düzenlileştirilmiş doğrusal referans |
| Decision Tree | max_depth 5, 10, None; min_samples_leaf 1, 4; sınıf ağırlığı | Doğrusal olmayan eşikler ve kural temelli yaklaşım |
| Random Forest | 160 ağaç; max_depth 12/None; min_samples_leaf 1/3; max_features sqrt/0.7; sınıf ağırlığı | Birden çok ağaçla varyansı azaltma ve etkileşimleri yakalama |
| DummyClassifier | En sık sınıf | Gerçek modellerin basit referansla karşılaştırılması |

6 + 12 + 16 = 34 parametre kombinasyonu, 5 katlı CV ile 170 kat eğitimi ve 3 yeniden eğitim. Seçim: en yüksek eğitim CV Macro-F1. Test accuracy yalnızca raporlanır. Böylece test üzerinde model seçme yanlılığından kaçınılır. %80 accuracy, BRD'deki hedef olup garanti değildir. Eşit CV skorunda tanımlı model sırası kullanılır.

## 4. Metrikler ve karar desteği
Accuracy tüm doğru tahminlerin oranıdır. Macro precision, recall, F1 her sınıfa eşit ağırlık verir; küçük sınıfların hatalarının çoğunluk sınıfı altında gizlenmesini azaltır. Confusion matrix gerçek sınıfı satırlarda, tahmini sütunlarda verir. Log loss olasılık tahminlerinin kalitesini ölçer. CV ortalama ve standart sapması katlar arası değişkenliği gösterir. En yüksek tahmin olasılığı güven göstergesidir; kalibre edilmiş doğruluk değildir. 0.60 altındaki tahminler inceleme için işaretlenir (tasarım eşiği, deneyle optimize edilmedi). Bu olasılık, LLM tarafından hesaplanmayacak veya değiştirilmeyecek.

## 5. Veri tabanı entegrasyonu
`datasets` dosya özeti ve SHA-256; `steel_records` ham geçerli kayıtlar; `model_runs` hiperparametre, CV ve test metrikleri; `predictions` test satırı bazlı tahmin, model kimliği ve skor. SQLite ilişkileri aynı veri setine ait kayıt ve modelin bağlanmasını sağlar. LLM raporu bir sonraki aşamada `quality_reports` tablosuna yazılacak. Kod ve rapor dosyaları veri tabanından bağımsız olarak çıktı dizininde saklanır. Joblib dosyaları yalnızca kendi güvenilir üretimimizden yüklenmelidir.

## 6. Üretilen deney çıktıları (gerçek veri çalıştırılınca)
`artifacts/run_<id>/`: summary.json, comparison.csv, data_audit.json, split_manifest.csv, model karşılaştırma ve sınıf dağılımı PNG, üç modelin CV sonuçları, sınıf bazlı metrikleri, confusion matrix CSV/PNG, test tahminleri, üç joblib model dosyası. Çıktı dizinleri tekrar çalıştırmada üzerine yazılmaz. Kütüphane sürümleri ve seed özette kaydedilir.

## 7. Windows çalıştırma
Python 3.11 veya 3.12 önerilir. Proje ZIP'ini çıkarın. `CALISTIR_FAZ03.bat` dosyasına çift tıklayın (internet gerekli). Betik sanal ortamı oluşturur, bağımlılıkları kurar, UCI dosyasını indirip doğrular, modeli eğitir. İndirme başarısızsa UCI sayfasından ZIP'i indirin ve `Faults.NNA` dosyasını `data/raw/` içine yerleştirin; betiği yeniden açın. Alternatif PowerShell:

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m steelai.fetch_data
.\.venv\Scripts\python.exe -m steelai.train data/raw/Faults.NNA
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

## 8. Gereksinim izlenebilirliği
| Gereksinim | Uygulama | Doğrulama |
|---|---|---|
| FR-01–02 | import_data, prepare, imputer | CSV/NNA, şema, duplicate/çelişkili etiket testleri |
| FR-03–04 | Pipeline, stratified split | Ayrım manifesti, test dışında fit |
| FR-05 | class_weight karşılaştırması | CV parametre tabloları |
| FR-06 | 3 model | Entegrasyon testi |
| FR-07–08 | metrics ve confusion_matrix | CSV/PNG çıktıları ve matris toplamı testi |
| FR-09–12 | Sonraki LLM fazı | Henüz gerçekleştirilmedi |

## 9. Sınavda açıklanabilecek teknik seçimler
- Modeli neden doğrudan Random Forest olarak belirlemedik? Çünkü doğrusal model ve tek ağaç referanslarıyla, aynı veri ayrımında deneysel seçim yapmak istedik.
- Neden yalnızca Accuracy değil? Sınıf dengesizliğinde çoğunluğu doğru tahmin eden sistemin azınlıklarda başarısızlığı gizlenebilir.
- StandardScaler neden LR'de? Özellik ölçekleri çok farklı; optimizasyon ve düzenlileştirme daha tutarlı olur. Ağaçlarda monoton ölçek farkları bölme sırasını değiştirmez.
- Test verisini neden ayırdık? Modelin görülmemiş verideki başarısını tahmin etmek, hiperparametre seçiminin test performansını şişirmesini önlemek.
- Neden veri tabanı? Deneylerin ve tahminlerin hangi veri sürümüne ve modele ait olduğunu takip etmek; daha sonra LLM raporunu bağlamak.
- Gerçek karşılaşılan engel: geliştirme ortamının UCI dosya indirmesine izin vermemesi. Çözüm: kaynak doğrulayan indirici, yerel dosya seçeneği, bağımsız sentetik entegrasyon testi. Gerçek veriyle deney yapılmadan performans sonucu ileri sürülmemeli.

## 10. Sınırlar ve sonraki faz
Üretim partileri ve zaman sırası bilgisi olmadan fabrika ölçeğinde genelleme garanti edilemez. Holdout küçük olduğu için skor belirsizliği vardır. Güven skoru kalibrasyonu ve dış veri doğrulaması ileri çalışma. Sonraki faz: kullanıcı ekranı, model seçimi/analiz geçmişi, LLM entegrasyonu ve güvenli rapor şablonu. Ekip katkısı ve dersin AI kullanım koşulları ayrıca doğrulanmalıdır.
