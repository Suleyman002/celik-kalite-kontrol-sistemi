# Teknik karar günlüğü ve final notu

Bu kararlar önerilen tasarımdır; henüz deneysel sonuç ya da karşılaşılmış hata değildir.

| Karar | Neden | Alternatif / ödünleşim |
|---|---|---|
| Python, Pandas, NumPy | Sayısal tablo işleme ve ML ekosistemi | R veya başka dil; ek entegrasyon yükü |
| SQLite | Kurulum gerektirmeyen ilişkisel yerel kayıt | PostgreSQL eşzamanlı kullanım ve kalıcılık için daha güçlü; sunucu gerektirir |
| scikit-learn | Üç model, pipeline, CV ve metrikler aynı ortamda | PyTorch bu küçük tablosal veri için zorunlu değil |
| Class weighting | Azınlık sınıfının hatasını daha çok önemser, sentetik örnek gerektirmez | SMOTE sentetik örnek üretir; ikili çelik türü özelliklerinde fiziksel anlam kontrolü gerekir |
| Stratified split ve CV | Sınıf oranları korunur; model seçimi testten bağımsız olur | Sadece rastgele ayrım dengesiz temsil oluşturabilir |
| StandardScaler | LR'da farklı ölçeklerin etkisini azaltır | Ağaçlar ölçeklemeye genellikle ihtiyaç duymaz; MinMaxScaler alternatif |
| Macro-F1 ile seçim | Azınlık sınıflarını da eşit önemser | Accuracy çoğunluk sınıfından etkilenebilir |
| Streamlit | Tek Python uygulamasında hızlı demo | React + FastAPI daha esnek ama kurulum ve bakım yükü daha fazla |
| LLM API | Tahminin doğal dille yorumlanması | Ollama yerel gizlilik sağlayabilir ancak donanım/kurulum gerektirir |
| GitHub | Değişiklikleri ve katkıyı izleme | Yerel Git internet olmadan sürümleme yapar |

## Finalde anlatılacak omurga
1. Problem: kusur tipi sınıflandırması ve kalite raporlaması.
2. Veri: 27 özellik, 7 sınıf; hedef sütunlarını girdilerden ayırma.
3. Veri mühendisliği: kalite kontrolü, katmanlı ayrım, veri sızıntısını önleme, ölçekleme ve dengesizlik.
4. Model karşılaştırması: LR, DT, RF; seçim gerekçesi gerçek CV sonuçlarına dayandırılacak.
5. Backend, SQLite ve UI: tahminin ve raporun arayüzde gösterilmesi, kayıt ilişkileri.
6. LLM: modelin tahminini değiştirmeden olası neden ve önerileri raporlama.
7. Gerçek karşılaşılan sorunlar, ölçülen metrikler ve test sonuçları: uygulamadan sonra doldurulacak.

## Gerçek çalışma günlüğü
| Tarih | İşlem | Kanıt / durum |
|---|---|---|
| 17.12.2026 | Önceki BRD ve FRD belgeleri incelendi; gereksinim ve faz planı oluşturuldu. | Faz 1 Markdown dosyaları. |
| — | Veri yükleme / temizleme | Henüz gerçekleştirilmedi. |
| — | Model eğitimi ve metrikler | Henüz gerçekleştirilmedi. |
| — | LLM, test, yayın | Henüz gerçekleştirilmedi. |

Sınavda tamamlanmamış aşamaları tamamlanmış gibi aktarmamak gerekir. Son çalışma notu gerçek kod, log, test ve metriklerden hazırlanacaktır.
