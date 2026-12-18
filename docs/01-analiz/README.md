# Faz 1 — Proje analizi

**Durum:** Analiz tamamlandı; uygulama ve deneyler bekliyor.  
**Tarih:** 17.12.2026  
**Temel belgeler:** 07.11.2026 tarihli Proje Analiz Raporu, BRD Adım 3, Veri Tabanı Tasarımı taslağı ve Fonksiyonel Gereksinim Raporu (FRD).

## 1. Problem ve amaç
Çelik levhalardaki yüzey kusurlarının sınıfını belirlemek ve operatöre anlaşılır, tutarlı bir karar destek raporu sunmak amaçlanır. Bu sistem, ölçümleri hazır olan kusurların türünü tahmin eden akademik bir prototiptir. Sağlam/kusurlu levha ayrımı, kamera görüntülerinden kusur algılama veya üretim hattını otomatik kontrol etme iddiası yoktur.

## 2. Kullanıcılar ve kapsam
Kalite kontrol operatörü CSV verisini inceler, model tahminini ve LLM raporunu görüntüler. Geliştirici veri hazırlama, eğitim ve testleri yürütür. Öğretim elemanı teknik tercihleri, sonuçları ve bireysel katkıyı değerlendirebilir.

**Asgari çalışan ürün (MVP):** CSV yükleme; şema ve veri kalitesi kontrolü; eğitim/test ayrımı; üç modelin karşılaştırılması; sınıf dengesizliğinin ele alınması; örnek tahmin; SQLite kayıtları; gerçek LLM API bağlantısı; dört başlıklı rapor; basit Streamlit ekranı; yerel testler ve GitHub'a yüklenebilir depo.

**Kapsam dışı:** gerçek zamanlı IoT/kamera, derin öğrenme ile görüntü işleme, kullanıcı üyelik sistemi, karmaşık web altyapısı, ücretli bulut zorunluluğu, fabrika ortamında doğrulanmış teşhis. Orijinal BRD'nin konsol tabanlı yaklaşımına ek olarak yalnızca hafif bir demo arayüzü önerilir; bu genişleme ders gereksinimi olarak varsayılmaz.

## 3. Veri kaynağı ve veri sözleşmesi
Kaynak: [UCI Steel Plates Faults, veri seti 198](https://archive.ics.uci.edu/dataset/198/steel+plates+faults). Kaynağa göre 1.941 örnek, 27 bağımsız özellik ve 7 kusur sınıfı bulunur. Ham dosya henüz yerel olarak doğrulanmamıştır.

Sınıflar: Pastry, Z_Scratch, K_Scatch (kaynak yazımı), Stains, Dirtiness, Bumps, Other_Faults. Kaynağın ikili hedef sütunları varsa her satırda yalnız bir pozitif etiket bulunduğu doğrulanıp tek sınıf etiketine çevrilir. Bu hedef sütunları model girdisi yapılmaz. 27 özellik; geometrik ölçümler, parlaklık, çelik türü ve levha özelliklerini kapsar.

Veri kontrolü: sütun adları, sütun sayısı, sayısal dönüşüm, eksik/sonsuz değerler, etiket geçerliliği, tekrarlar ve sınıf dağılımı raporlanır. Tekrarlanan kayıtlar varsa eğitim ve test arasında aynı örneğin bulunması engellenir. Eksik özellikler için eğitim verisinde öğrenilen ortalama ile tamamlama; geçersiz hedeflerde karantina ve raporlama öngörülür.

## 4. İş kuralları (BRD)
| Kod | Kural | Kabul ölçütü |
|---|---|---|
| BR-01 | 27 sayısal özelliği doğrula | Şema dışı veri açıklayıcı hata verir; eksik değerler kontrol edilir. |
| BR-02 | En az %80 accuracy hedefi | Gerçek test sonucu raporlanır; hedefe ulaşılamazsa gizlenmez. Macro-F1 ve sınıf bazlı metrikler de gösterilir. |
| BR-03 | Yapılandırılmış LLM raporu | Hata türü, olası nedenler, istatistiksel güven skoru, çözüm önerisi bulunur; skor modelden gelir. |
| BR-04 | Sürüm kontrolü | Anlamlı commit mesajları; API anahtarları ve gizli dosyalar depoya girmez. |

## 5. Fonksiyonel gereksinimler (FRD izlenebilirliği)
| Kod | Uygulanacak işlev | Faz |
|---|---|---|
| FR-01 | Yerel CSV okuma | 2 |
| FR-02 | Eksik ve hatalı değer kontrolü/temizleme | 2 |
| FR-03 | StandardScaler; eğitimde fit, testte transform | 3 |
| FR-04 | Katmanlı %80 eğitim / %20 test ayrımı, seed=42 | 3 |
| FR-05 | Class Weighting; isteğe bağlı SMOTE yalnızca eğitim katlarında | 3 |
| FR-06 | Logistic Regression, Decision Tree, Random Forest | 3 |
| FR-07 | Accuracy, macro-precision, macro-recall, macro-F1; sınıf bazlı rapor | 3 |
| FR-08 | Confusion matrix (karışıklık matrisi) | 3 |
| FR-09 | Seçilen model tahmininden yapılandırılmış prompt | 4 |
| FR-10 | Python üzerinden gerçek LLM HTTP/API isteği | 4 |
| FR-11 | API cevabını doğrulama, hata yakalama ve ayrıştırma | 4 |
| FR-12 | Dört alanlı kalite raporu, metin çıktısı ve arayüz | 4 |
| EXT-01 | SQLite ile veri ve tahmin geçmişi | 2/4 |
| EXT-02 | Streamlit demo arayüzü | 4 |
| EXT-03 | GitHub ve mümkünse bulut demo | 5 |

Not: FR-12 rapor sunumudur; sınıf dengeleme FR-05'tir. EXT kodları orijinal FRD'ye eklenen prototip önerileridir.

## 6. Teknik mimari
```mermaid
flowchart TD
    A[UCI CSV] --> B[Şema ve kalite doğrulama]
    B --> C[Katmanlı 80/20 ayrım]
    C --> D[Eğitim verisinde ön işleme ve model karşılaştırma]
    D --> E[CV ile model seçimi]
    E --> F[Dokunulmamış test kümesinde değerlendirme]
    E --> G[Tahmin servisi]
    G --> H[LLM rapor servisi]
    G --> I[(SQLite)]
    H --> I
    J[Streamlit / konsol] --> G
    F --> J
    H --> J
    I --> J
```

Python modülleri backend görevini üstlenecektir. Ayrı REST sunucusu zorunlu değildir. Arayüz yalnızca servis fonksiyonlarını çağırır; model eğitimi ve veri tabanı işlemleri ayrı modüllerde tutulur. LLM kusur sınıfını belirlemez, model sonucunu açıklar. SQLite veri seti, model çalışması, tahmin ve rapor kayıtlarını ilişkilendirir.

## 7. Model seçimi ve başarı ölçütü
- Logistic Regression: doğrusal ve ölçeklenmiş temel model; karşılaştırma referansı.
- Decision Tree: doğrusal olmayan kural yapısını öğrenir; tek ağaçta aşırı öğrenme riski bulunur.
- Random Forest: birden çok ağacı birleştirir; tek ağaca göre varyansı azaltabilir, ancak yorumlanabilirliği ve hesap maliyeti farklıdır.

Model seçiminde eğitim kümesindeki 5 katlı stratified cross-validation macro-F1 önceliklidir; test kümesi seçim ve hiperparametre ayarlamasında kullanılmaz. Son testte accuracy ve macro-F1 birlikte raporlanır. %80 accuracy eski BRD'nin hedefidir, garanti değildir. Dengesiz sınıflarda yalnız accuracy yeterli değildir. Olasılık çıktısı kalibre edilmediyse gerçek doğruluk garantisi olarak yorumlanmaz.

## 8. LLM raporlama
Girdi: tahmin sınıfı, varsa predict_proba ile bulunan skor ve gerekli bağlam. Çıktı: hata türü, olası nedenler, istatistiksel güven skoru, çözüm önerisi. Sınıf ve skor backend tarafından korunur; LLM bunları değiştiremez. LLM yalnızca öneri metnini üretir. JSON doğrulaması, timeout ve başarısızlık durumu gerekir. Anahtar yoksa sistem açıkça 'LLM çağrısı yapılmadı' der; şablon çıktı gerçek LLM yanıtı diye sunulmaz. Nedenler kesin endüstriyel teşhis değildir.

## 9. Riskler ve önlemler
| Risk | Önlem |
|---|---|
| Veri sızıntısı | Ayrım öncesi istatistik öğrenme yok; preprocessing ve dengeleme CV pipeline içinde. |
| Sınıf dengesizliği | Class weighting ve macro-F1; SMOTE varsa yalnızca eğitim fold'unda. |
| Model overfitting | CV, sınırlı ağaç karmaşıklığı, ayrı test. |
| LLM yanlış neden üretimi | Olasılık dili, insan kontrolü, yapılandırılmış çıktı. |
| API erişimi / bütçe | Anahtar çevre değişkeninde; timeout ve şeffaf hata durumu. |
| Kısıtlı geliştirme süresi | MVP önceliği; karmaşık altyapı ertelenir. |
| Ekip katkısının belirsizliği | Kişisel değişikliklerin commit ve çalışma notlarıyla belgelenmesi. |
| SQLite bulut dosya kalıcılığı | Bulut demo için geçici saklama açıkça belirtilir; kalıcı bulut DB bu sürümün dışında. |

## 10. Bireysel katkı ve doğrulama
Azimbek Atamyradov'un orijinal görevi veri mühendisliğidir (FR-01–FR-05). Veri hazırlama ve doğrulama kanıtları önceliklidir. Diğer modüller bireysel prototipte tamamlanırsa katkılar ayrıca ve doğru şekilde kaydedilir. Ekip adına yapılmamış çalışmalar veya ölçülmemiş başarılar beyan edilmez. Bireysel teslimin kabulü öğretim elemanının kararına bağlıdır.
