# Gerçek veri deneyi — 17 Aralık 2026

Önceki sentetik deneylerden ayrı, kullanıcı tarafından UCI sayfasından indirilip sağlanan `steel+plates+faults.zip` arşivindeki `Faults.NNA` ve `Faults27x7_var` dosyaları kullanıldı. Kaynak: [UCI Steel Plates Faults (2010)](https://archive.ics.uci.edu/dataset/198/steel+plates+faults), veri lisansı [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Ham dosyalar değiştirilmedi. Eğitim öncesi doğrulama ve bölme ayrı deney çıktılarıdır. SHA-256 (Faults.NNA): `08994f5b0185a8e6cc22afe9910fd36834990fb1ca30852ed79012a832fbff55`. Kaynağın kullanıcı tarafından sağlandığı kaydedilmiştir; hash özgünlük garantisi değildir.

## Veri kalitesi ve deney yöntemi
- 1.941 kayıt, 27 sayısal girdi, 7 kusur sınıfı; 0 eksik değer, 0 tekrarlanan özellik kaydı.
- Eğitim 1.552, test 389; stratified ayrım, seed 42.
- 34 parametre kombinasyonu, 5 katlı CV, 170 CV eğitimi. Eğitim içi model seçimi Macro-F1 üzerinden yapıldı. Test kümesi model seçiminde kullanılmadı.
- Class weight None/balanced karşılaştırıldı; üç modelin de seçilen parametreleri class_weight=None oldu. SMOTE uygulanmadı. Sınıf ağırlığı denenmiş olsa da nihai modeller ağırlıksızdır.

| Model | CV Macro-F1 | Test Accuracy | Test Macro-F1 | Macro-Precision | Macro-Recall |
|---|---:|---:|---:|---:|---:|
| Logistic Regression | %72,20 | %72,75 | %74,18 | %76,13 | %73,05 |
| Decision Tree | %73,09 | %73,78 | %74,02 | %75,75 | %73,01 |
| Random Forest | %79,89 | %80,21 | %81,17 | %83,44 | %79,35 |

Dummy most-frequent test Accuracy %34,70. Random Forest seçildi: 160 ağaç, max_depth=12, max_features=0.7, min_samples_leaf=1, class_weight=None. 312/389 doğru, 77 yanlış; %80 hedefi yalnızca bu bağımsız testte karşılandı. Dış veri ve üretim doğrulaması yoktur. 118 test tahmini %60 güven eşiğinin altında; güven kalibre edilmiş kesinlik değildir. Pastry recall %53,13 (17/32), Z_Scratch recall %89,47 (34/38), K_Scatch recall %89,74 (70/78). Pastry örneklerinin 13'ü Other_Faults olarak karışmıştır. Bu sınıf bazlı sonuç, iyileştirme alanıdır.

## Doğrulama
28 gerçek veri kontrolü PASS: SQLite ve foreign key, bölme, metriklerin yeniden hesaplanması, model tekrar tahmini, altı HTTP ekranı, CSV dışa aktarımı. Üç modelin 1.167 holdout tahmini veri tabanında bulunmaktadır. Bu ilk doğrulama koşusunda gerçek Ollama çalıştırması NOT_RUN idi; sonraki gerçek yerel denemeler ayrı DB kayıtlarında 1 hata ve 2 başarılı yanıt olarak yer alır. Önceki 44 otomatik test ve 37 sentetik entegrasyon kontrolü farklı tarihsel kanıtlardır; toplam bağımsız test sayısı olarak toplanmaz.

## Final sınavı için güncel anlatım
“UCI veri dosyası üzerinde veri kalitesini kontrol ettik; 1.941 kaydı katmanlı olarak 1.552 eğitim ve 389 test kaydına ayırdık. Sınıf dengesizliği nedeniyle sınıf ağırlığını aday parametre olarak karşılaştırdık; son modeller ağırlıksız seçildi. Veri sızıntısını önlemek için ön işleme eğitim pipeline'ında kaldı. 5 katlı çapraz doğrulamada 34 kombinasyonu değerlendirdik. Random Forest %79,89 CV Macro-F1 ile seçildi. 389 test kaydında 312 doğru tahmin, %80,21 accuracy ve %81,17 Macro-F1 elde etti. Pastry sınıfında hata oranının yüksek olması geliştirilmesi gereken bir noktadır. LLM modelin tahminini değiştirmeden rapor oluşturmak için tasarlandı; yerel Ollama ile iki geçerli yanıt kaydedildi, ancak içerik kalitesi uzman doğrulaması gerektiriyor.”

18 Aralık 2026 güncellemesi: Windows yerel testleri ve Linux/Windows CI başarılı, PR #1 main dalına birleştirildi. Ayrı sentetik demo yayımlandı. Gerçek LLM deneme kayıtları için docs/10-teslim-kanitlari/README.md ve LLM_KANIT.json dosyalarını inceleyin. Güncel teknik rapor docs/08-rapor içindedir.
