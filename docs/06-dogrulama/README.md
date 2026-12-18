# Faz 06 — Sistem doğrulaması ve deneysel kanıt

**Sürüm:** 0.6.0 | **Tarih:** 17 Aralık 2026 | **Kapsam:** yerel akademik prototip.

## 1. Doğrulama stratejisi
Birim testleri tek bir bileşeni, entegrasyon kontrolleri bileşenlerin birlikte çalışmasını doğrular. İkisi ayrı çalıştırılır; sayıları toplanıp bağımsız test sayısı olarak gösterilmez. Gerçek veri üzerindeki başarım ve gerçek LLM yanıtı ayrıca doğrulanmalıdır.

- 39 otomatik unittest: 39 başarılı, 0 başarısız.
- 37 tam akış kontrolü: 37 başarılı, 0 başarısız (sentetik veri ve taklit LLM).
- UCI dosyası bu ortamda DNS/ağ erişimi nedeniyle alınamadı; Ollama kurulu değil. Gerçek deney ve canlı LLM testi yapılmadı.
- Windows çalıştırma dosyası hazırlanmıştır ancak Windows üzerinde denenmemiştir.

## 2. Tam deney (yalnızca sentetik)
Seed 2026 ile üretilen, 27 sayısal özellik ve yedi etiket içeren 427 satır; sınıf sayıları 40, 47, 54, 61, 68, 75, 82. Eğitim/test bölümü seed 42 ile katmanlı, 341/86 kayıt. 34 hiperparametre kombinasyonu × 5 kat = 170 CV eğitim denemesi (nihai refit ve Dummy hariç). Üç modelin test kümesinde toplam 258 tahmin kaydı oluşturuldu. Model seçimi eğitim CV macro-F1 üzerinden, bağımsız test skorlarından önce yapıldı.

| Model | CV Macro-F1 | Test Accuracy | Test Macro-F1 |
|---|---:|---:|---:|
| Logistic Regression | 0.5287 | 0.5233 | 0.5227 |
| Decision Tree | 0.3308 | 0.3488 | 0.3384 |
| Random Forest | 0.5265 | 0.5349 | 0.5036 |

**Bu değerler gerçek çelik kusuru başarımı değildir.** Sentetik deneyde Logistic Regression CV ölçütüne göre seçildi; Random Forest test doğruluğu biraz yüksek diye sonradan model seçilmedi. %80 Accuracy hedefi sentetik deneyde karşılanmadı; gerçek UCI hedefinin karşılanıp karşılanmadığı bilinmiyor.

## 3. Gereksinim izlenebilirliği
| Gereksinim | Uygulama / test | Kanıt durumu |
|---|---|---|
| FR-01 veri yükleme | parse; V01 | Sentetik doğrulandı; UCI bekliyor |
| FR-02 veri temizliği | prepare; V02–V04; birim testler | Sentetik |
| FR-03 ölçekleme | pipeline içinde StandardScaler (LR) | Sentetik CV; ağaçlar ölçek gerektirmez |
| FR-04 %80/%20 ayrım | V02–V04, V12 | Sentetik |
| FR-05 sınıf dengeleme | class_weight None/balanced, V07 | Sentetik; SMOTE alternatif olarak tutuldu |
| FR-06 üç model | V05–V10 | Sentetik |
| FR-07 değerlendirme | V11–V14; summary.json | Sentetik |
| FR-08 karışıklık matrisi | V13; üç CSV ve grafik | Sentetik |
| FR-09 dinamik istem | V21; backend birim testleri | Taklit servis |
| FR-10 LLM HTTP çağrısı | HTTP sözleşme testi | Gerçek Ollama bekliyor |
| FR-11 hata/şema kontrolü | backend testleri; V22 | Taklit servis |
| FR-12 rapor alanları | V22–V23; report_evidence.json | Taklit servis; gerçek LLM bekliyor |
| Ek: SQLite / arayüz | V08–V11, V16–V20, V24 | Sentetik HTTP entegrasyonu |

## 4. İnceleme sırasında iyileştirilen noktalar
1. Aynı SHA-256 ile gelen dosyayı farklı kaynak etiketiyle kaydetme girişimi artık reddedilir. SHA-256, dosyanın kimliğini izler; özgünlük kanıtı değildir.
2. Yerel HTTP GET istekleri de Host kontrolünden geçer. Bu, DNS rebinding benzeri erişim risklerini azaltır; sistemi internete güvenle açmak için tek başına yeterli değildir.
3. Replay sonrası holdout sayısı ve deney metrikleri aynen korunur. Confusion matrix toplamları ve Accuracy bağımsız olarak yeniden hesaplanır.
4. Sentetik veri için normal rapor üretimi engellenir. Pozitif LLM sözleşme testi yalnızca geçici DB'de açık TEST_FIXTURE_NOT_UCI etiketiyle taklit yanıt kullanır. Bu DB ve model dosyaları paketlenmez. Rapor kanıtı MOCK_ONLY işaretlidir.

## 5. Gerçek doğrulama — Windows
ZIP'i ayıkla, proje klasöründe `CALISTIR_FAZ06.bat` dosyasını aç. Python 3.12/3.13 ve paket kurulum erişimi gerekir. Gerçek UCI için Y gir. İndirme başarısız olursa UCI sayfasından indirilen arşivdeki Faults.NNA dosyasını `data/raw/Faults.NNA` yoluna koy ve yeniden çalıştır.

Ollama kurup uygun yerel modeli indir ve `ollama list` ile tam model adını gör; doğrulamada bu adı yaz. Boş bırakırsan LLM adımı NOT_RUN olarak kaydedilir. API çağrısı başarısız olursa FAIL kaydedilir. Başarılı JSON yalnızca format ve iş akışı kanıtıdır, endüstriyel teşhis doğruluğu değildir.

```powershell
.venv\Scripts\python.exe -m unittest discover -s tests -v
.venv\Scripts\python.exe -m steelai.verify --file data\raw\Faults.NNA --output artifacts\verification_real_01
# Gerçek LLM dahil (model adını kendi kurulumuna göre değiştir):
.venv\Scripts\python.exe -m steelai.verify --file data\raw\Faults.NNA --ollama-model MODEL_ADI --output artifacts\verification_real_02
```

Her doğrulama geçici veritabanında çalışır. Asıl uygulamada gerçek verileri göstermek için ayrıca `CALISTIR_FAZ03.bat`, sonra `CALISTIR_FAZ05.bat` açılmalıdır. Çıktı klasörü yeni olmalıdır. Gerçek veri dosyası kullanıcının sağladığı kaynağa dayanır; 1941 kayıt ve şema doğrulanır fakat dosyanın UCI'den geldiği otomatik olarak ispatlanmaz.

## 6. Teslim kapısı
- [x] Kod ve sentetik entegrasyon doğrulaması
- [ ] Resmî UCI veri dosyası ve kaynağının doğrulanması
- [ ] Gerçek veri deneyinin metrikleri ve hedef değerlendirmesi
- [ ] Gerçek Ollama raporu
- [ ] Windows ortamında çalıştırma
- [ ] GitHub yükleme ve deployment

## 7. Sınav hazırlığı
**Neden CV?** Eğitim/test ayrımı tek başına model seçimini güvenilir kılmaz; CV ile eğitim kümesindeki değişkenliği ölçtük. **Neden Macro-F1?** Her sınıfa eşit ağırlık vererek az örnekli kusurların başarımını gözden kaçırmamaya çalıştık. **Neden ayrı replay?** Kullanıcı işlemleri test sonuçlarını kirletmesin. **Neden taklit API?** Ağ/LLM olmadan istek-yanıt sözleşmesini sınamak; bu gerçek LLM deneyinin yerine geçmez. **Neden kaynak etiketi?** Test verilerinin gerçek deney gibi görünmesini önlemek.

## 8. Kanıtlar ve kaynaklar
- `TEST_SONUCLARI.txt`: 39 unittest çıktısı.
- `ENTEGRASYON_GUNLUGU.txt`: tam entegrasyon çalıştırması.
- `SENTETIK_KANIT/verification.json`: ayrı kontrollerin durumları; `summary.json`, `data_audit.json`, `split_manifest.csv`, CV tabloları, tahminler, confusion matrix ve grafikler.
- [UCI Steel Plates Faults](https://archive.ics.uci.edu/dataset/198/steel+plates+faults)
- [Ollama structured outputs](https://ollama.com/blog/structured-outputs)
