# Faz 05 | Backend ve büyük dil modeli entegrasyonu

**Sürüm:** 0.5.0 · **17 Aralık 2026** · Akademik yerel prototip

## 1. Amaç ve kapsam
Faz 4'teki okuma arayüzüne kontrollü işlem yeteneği eklendi. Kaydedilmiş bir çelik kaydının 27 sayısal özelliği, yerel olarak eğitilmiş sınıflandırıcı ile yeniden tahmin edilir. Tahmin edilen sınıf ve model skoru ayrı bir kayıt olarak saklanır. Kullanıcı bu tahmin veya mevcut bağımsız test tahmini için Ollama üzerinden Türkçe bir rapor isteyebilir. Bu sürüm **yeni, etiketsiz ölçüm girişi veya gerçek zamanlı üretim hattı bağlantısı içermez**; mevcut kayıtların yeniden işlenmesini sağlar. Model yeniden eğitilmez. Gerçek UCI deneyi ve gerçek LLM yanıtı henüz doğrulanmadı.

## 2. Mimari ve veri akışı

```mermaid
flowchart TD
    A[Tarayıcı: tahmin ayrıntısı] --> B[POST /action: token ve yerel origin]
    B --> C{İşlem}
    C -->|Yeniden tahmin| D[Model yolu ve SHA-256 kontrolü]
    D --> E[27 özellik, model pipeline, predict_proba]
    E --> F[(SQLite: replay tahmini)]
    C -->|Rapor| G[SQLite: kayıtlı tahmin]
    F --> G
    G --> H[Minimal JSON ve sürümlü prompt]
    H --> I[Ollama /api/chat]
    I --> J{JSON alanları geçerli mi?}
    J -->|Evet| K[success: neden ve öneri]
    J -->|Hayır| L[error: açıklama yok]
    H -->|Model ayarı yok| M[not_configured]
    K --> N[(quality_reports + report_audit)]
    L --> N
    M --> N
    N --> O[303: rapor sayfası]
```

**Sorumlulukların ayrılması:** `ui.py` HTTP, HTML ve kullanıcı etkileşimini; `backend.py` model çıkarımı, LLM istemi ve doğrulamayı; `db.py` ilişkisel kayıtların bütünlüğünü; `train.py` model eğitimi ve deney metriklerini yönetir. Harici bir FastAPI sunucusu zorunlu olmadığı için yerel Python HTTP katmanı korundu. Bu sunucu herkese açık üretim ortamı için tasarlanmamıştır.

## 3. Model güvenliği ve deney bütünlüğü
- `train.py`, yerel eğitimle üretilen her `.joblib` modelinin SHA-256 özetini `model_runs.parameters_json` alanında saklar. Proje içindeki yollar göreli tutulur.
- Yeniden tahminde model ve kayıt aynı veri setine ait olmalıdır. Model dosyası izinli `artifacts/` dizininin dışında olamaz. Dosya özeti eşleşmezse işlem durur.
- SHA-256, kazara değişiklikleri fark etmeye yarar; saldırgan hem veritabanını hem dosyayı değiştirebiliyorsa güven garantisi vermez. `joblib` çalıştırılabilir serileştirmedir; yabancı model dosyaları yüklenmemelidir.
- Model yalnızca 27 özelliği alır; gerçek etiket tahmin girdisi değildir. Eğitimdeki pipeline aynen kullanılır. Sınıfın kendi `predict_proba` değeri alınır ve 0–1 aralığı doğrulanır.
- `prediction_kind=holdout` bağımsız test tahminleri, `replay` yeniden tahminler içindir. Karışıklık matrisi ve sınıf bazlı metrikler sadece holdout kayıtlarından üretilir. CSV'de tür ayrıca görünür. Replay kayıtları eğitim veya test başarısını artırmaz.
- Eski model özetleri yoksa Faz 3 yeniden çalıştırılmalıdır.

## 4. LLM entegrasyonu ve prompt
Ollama'nın yerel `/api/chat` uç noktası kullanılır. `stream=false`, yapılandırılmış `format` JSON şeması, `temperature=0.2` ve `num_predict=600` ayarlanır. Model adı kullanıcı tarafından seçilir. Ollama, veriyi bir yerel modele göndermek üzere yapılandırılmalıdır; bulut modeli kullanılmamalıdır. İstek yalnızca `127.0.0.1:11434` adresine yönelir; proxy ve HTTP yönlendirmeleri kapalıdır. Ağ işlemi için 45 saniye socket zaman aşımı ve yanıt için 64 KiB boyut sınırı vardır.

Model girdisi (temsili, deney sonucu değildir):

```json
{"predicted_fault":"Z_Scratch","model_confidence":0.55,"algorithm":"RandomForest","manual_review":true}
```

Gerçek sınıf, ham ölçüm verileri, kişisel bilgiler ve API anahtarı isteme eklenmez. LLM yalnızca `possible_causes` ve `solution_suggestion` üretir. Hata türü ve güven skoru doğrudan sınıflandırma modelinin kaydından okunur. Dolayısıyla LLM güveni veya sınıfı yeniden belirleyemez. Çıktı biçimi geçerli JSON olmalı, tam iki alan içermeli, alanlar boş olmamalı ve her biri en fazla 1.500 karakter olmalıdır. Şema doğrulaması olgusal doğruluk garantisi değildir; olası nedenler hipotez, öneriler inceleme desteğidir. Skor 0.60 altındaysa öncelikli insan incelemesi işaretlenir; bu eşik deneysel kalibrasyon sonucu değil prototip kararıdır. Tüm sonuçlar insan doğrulamasına tabidir.

## 5. Veri tabanı geliştirmeleri
Eski veri korunarak başlangıçta eklemeli geçiş yapılır. İşlem tekrar çalıştırılabilir.

| Nesne | Amaç |
|---|---|
| predictions.prediction_kind | Holdout / replay ayrımı; eski kayıtlar holdout olarak kalır |
| idx_predictions_kind | Model ve tahmin türü sorgularını destekler |
| report_audit.report_id | quality_reports tablosuna 1:1 ilişki |
| report_audit.prompt_version | Kullanılan istem sürümü |
| report_audit.input_sha256 | İstem girdisinin tekrar izlenebilir özeti |
| report_audit.review_required | Düşük güven veya eksik skor için inceleme işareti |

`quality_reports` ile `report_audit` aynı SQLite transaction içinde kaydedilir. LLM çağrısı sırasında yazma transaction'ı açık tutulmaz. `success`, `error`, `not_configured` birbirinden ayrılır. Hata halinde neden/çözüm metni üretilmez; hata sınıfı saklanır. Kullanıcı yeniden rapor isteyebilir; her deneme ayrı kayıt olarak izlenir. Otomatik tekrar deneme yoktur. Eski raporlarda audit alanları boş kalabilir.

## 6. Yerel arayüz ve güvenlik
Kusur inceleme → tahmin numarasına tıklama → İşlem merkezi. İki buton: **Model ile yeniden tahmin et**, **LLM raporu oluştur**. LLM raporunda durum, hata türü, güven, neden, öneri, sağlayıcı/model, hata bilgisi, prompt sürümü ve audit özeti gösterilir. Sentetik demo modunda işlem yapılamaz. POST istekleri sunucuya özgü rastgele token, Host/Origin kontrolü, 4 KiB form sınırı, sınırlı işlem türleri ve bir seferde tek işlem kilidi kullanır. SQL parametreleri ve HTML kaçışları korunur. Sunucu loopback üzerinde çalışır; token kullanıcı kimlik doğrulamasının yerine geçmez. İnternete açmak için ayrı üretim altyapısı gerekir.

## 7. Windows çalıştırma
1. ZIP'i yeni bir klasöre çıkarın. Python ve paketlerin kurulumu için `CALISTIR_FAZ03.bat` çalıştırın. UCI indirmesi başarısızsa `data/README.md` içindeki manuel indirme yolunu izleyin. Gerçek UCI dosyası pakette yoktur.
2. Yerel Ollama'yı resmi sitesinden kurun: https://ollama.com/download. Bilgisayarınızın kaynaklarına uygun yerel bir model indirin. Örneğin `ollama pull qwen2.5:3b` (model seçimi öneridir, bu ortamda çalıştırılmamıştır). `ollama list` ile kesin model adını kontrol edin. Ollama uygulamasının çalıştığından emin olun.
3. `CALISTIR_FAZ05.bat` dosyasına çift tıklayın; model adını yazın. Model adı boş bırakılırsa arayüz çalışır ancak rapor isteği `not_configured` kaydı üretir.
4. Gerçek veri modu → Kusur inceleme → tahmin ID → LLM raporu oluştur. Ekranda `success` görünüyorsa rapor metnini inceleyin. `error` ise Ollama, model adı ve yerel bağlantıyı kontrol edin. Başarılı gerçek çıktıyı ekran görüntüsüyle kaydedin.
5. Testler: `python -m unittest discover -s tests -v` (paketler kurulu ortamda).

## 8. Kabul kriterleri ve test kanıtı
| Gereksinim | Doğrulama | Durum |
|---|---|---|
| FR-09 dinamik prompt | Tahmin ve güven ile sınırlı JSON; gerçek etiket gönderilmez | Test geçti |
| FR-10 API | Yerel HTTP adresi, stream ve JSON format sözleşmesi | Taklit HTTP yanıtıyla test geçti; gerçek servis bekliyor |
| FR-11 yanıt kontrolü | Eksik/fazla/boş/uzun alan, zaman aşımı | Test geçti |
| FR-12 rapor | Başarı/hata/ayarsız durumları DB ve HTML ekranı | Test geçti; gerçek LLM metni bekliyor |
| Deney bütünlüğü | Replay kayıtları holdout metriklerine eklenmez | Test geçti |
| Güvenlik | CSRF, Origin, değişmiş model dosyası | Test geçti |

37 testin tamamı geçti; 10 yeni Faz 5 testi eklendi. Testlerde geçici sentetik kayıtlar ve kontrollü taklit API kullanıldı. Gerçek Ollama modeli, gerçek UCI verisi ve Windows çalıştırması bu ortamda doğrulanmadı. [Test günlüğü](TEST_SONUCLARI.txt) ham çalıştırma çıktısıdır.

## 9. Final sınavına yönelik teknik çalışma notu
- **Neden iki model türü?** İstatistiksel sınıflandırıcı kusuru sayısal özelliklerden tahmin eder. LLM sınıflandırıcının sonucunu insana anlaşılır hale getirir; sayısal modelin yerine geçmez.
- **Neden JSON?** Serbest metinden alan çıkarmak kırılgandır. Sınırlı JSON şeması uygulamanın zorunlu alanları doğrulamasına olanak tanır.
- **Neden yerel Ollama?** API anahtarı gerektirmeden yerel modelle HTTP entegrasyonu denenebilir; ağ ve donanım bağımlılığı vardır. Bulut API alternatifinde erişim anahtarı, kota ve veri aktarımı yönetilmelidir.
- **Ne sorunla karşılaşıldı?** Gerçek veri bu geliştirme ortamına alınamadı. Bu nedenle sentetik test ile uygulama mantığı doğrulandı; gerçek deney sonucu iddia edilmedi. Model dosyası taşınabilirliği ve tekrar tahminin metrikleri bozması riski için göreli yol, hash ve kayıt türü ayrımı eklendi.
- **LLM çalışmazsa?** Sınıflandırma sonucu saklanır; rapor hatası ayrı kaydedilir. Sistem sahte rapor üretmez. Gerçek servis testi yapılmadan başarılı entegrasyon sonucu iddia edilmemelidir.

Kaynak: [Ollama structured outputs](https://github.com/ollama/ollama/blob/main/docs/capabilities/structured-outputs.mdx), [Ollama API](https://github.com/ollama/ollama/blob/main/docs/api.md). Mevcut FRD: FR-09–FR-12, önceki faz belgeleri.
