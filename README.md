# SteelAI | Akıllı Kalite Kontrol Sistemi

**Üniversite:** İstanbul Medipol Üniversitesi  
**Ders:** Veri Madenciliği ve İş Zekâsı  
**Son güncelleme:** 18 Aralık 2026

## İnternet demosu

[SteelAI uygulama demosunu aç](https://azimbekatamyradov.github.io/steelai-demo/)

İnternet demosu sentetik veriler içeren salt okunur bir vitrindir. Gerçek veri analizi, model tahmini ve LLM raporlama işlemleri yerel Python uygulamasında gerçekleştirilir.

## Projenin amacı

Demir-çelik üretimindeki yüzey kusurlarını istatistiksel modeller ve makine öğrenmesiyle sınıflandırmak, sonuçları büyük dil modeli kullanarak kalite kontrol karar desteğine dönüştürmek.

## Sistem mimarisi

- Python, NumPy, Pandas ve Scikit-learn
- SQLite veri tabanı
- Logistic Regression, Decision Tree ve Random Forest
- HTML/CSS web arayüzü ve Python backend
- Ollama ve Qwen 2.5 3B büyük dil modeli
- GitHub Actions ve GitHub Pages

## Gerçek veri seti ve deney yöntemi

- UCI Steel Plates Faults veri seti
- 1.941 kayıt, 27 özellik, 7 kusur sınıfı
- 1.552 eğitim ve 389 test kaydı
- Katmanlı veri bölme ve 5 katlı çapraz doğrulama
- 34 hiperparametre kombinasyonu
- Model seçim kriteri: Macro-F1

## Gerçek model performansları

| Model | Test Accuracy | Test Macro-F1 |
|---|---:|---:|
| Logistic Regression | %72,75 | %74,18 |
| Decision Tree | %73,78 | %74,02 |
| Random Forest | %80,21 | %81,17 |

Random Forest, eğitim çapraz doğrulamasında en yüksek Macro-F1 değerini elde ettiği için seçilmiştir. Ayrılmış test kümesindeki 389 kaydın 312'sini doğru sınıflandırmıştır.

## LLM entegrasyonu

Qwen 2.5 3B modeli Ollama üzerinden yerel olarak çalıştırılmıştır. Üç yerel rapor denemesinden biri zaman aşımına uğramış, ikisi geçerli yanıt vermiştir. Son yanıt Türkçe ağırlıklıdır; alan uzmanı içerik doğrulaması yapılmamıştır.

LLM, istatistiksel modelin tahminini değiştirmez. Olası nedenler ve inceleme önerileri sunar. Düşük güvenli tahminler uzman incelemesi gerektirir.

## Test ve doğrulama

- 44 otomatik test başarılı
- 28 gerçek veri doğrulama kontrolü başarılı
- Windows ve Linux CI kontrolleri başarılı
- SQLite bağlantısının kapanmasıyla ilgili Windows uyumluluk sorunu giderildi
- UTF-8 karakter kodlama sorunları giderildi
- GitHub Pages statik demo yayını tamamlandı

[GitHub Actions test geçmişi](https://github.com/Suleyman002/celik-kalite-kontrol-sistemi/actions)

## Teknik dokümantasyon

1. [Analiz ve gereksinimler](docs/01-analiz/README.md)
2. [Veri tabanı tasarımı](docs/02-veritabani/README.md)
3. [Modelleme ve deney protokolü](docs/03-modelleme/README.md)
4. [Kullanıcı arayüzü](docs/04-arayuz/README.md)
5. [Backend ve LLM](docs/05-backend/README.md)
6. [Sistem doğrulaması](docs/06-dogrulama/README.md)
7. [Dağıtım ve yayın](docs/07-deployment/README.md)
8. [Teknik proje raporu](docs/08-rapor/SteelAI_Teknik_Proje_Raporu.pdf)
9. [Gerçek UCI deney sonuçları](docs/09-gercek-veri/README.md)

Önceki faz belgeleri tarihsel geliştirme kayıtlarıdır. Gerçek veri sonuçları ve en güncel proje durumu için bu README ve Faz 09 deney sonuçları ile [güncel teslim kanıtları](docs/10-teslim-kanitlari/README.md) esas alınmalıdır.

## Yerel çalıştırma

Teslim ZIP’ini bütünüyle ayıklayın. Hazır gerçek model ve veri tabanını kullanmak için bağımlılıkları yükledikten sonra doğrudan `python -m steelai.ui` çalıştırmak yeterlidir. Aşağıdaki indirme ve eğitim adımları yeni deney üretmek istendiğinde kullanılır; mevcut kanıtların yedeğini alın.

Python 3.12 veya 3.13 ile proje klasöründe:

```powershell
py -3.12 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe -m steelai.fetch_data
.venv\Scripts\python.exe -m steelai.train data/raw/Faults.NNA
.venv\Scripts\python.exe -m steelai.ui
```

Uygulama adresi: http://127.0.0.1:8765/

LLM rapor üretimi için Ollama kurulumu ve Qwen 2.5 3B modelinin yerel yapılandırılması gerekir.

## Sınırlılıklar

Sistem akademik bir prototiptir. Gerçek üretim ortamında doğrulanmamıştır. Model güven skorları kesin teşhis olarak yorumlanmamalıdır. Ham veri, eğitimli model dosyaları ve gerçek çalışma veri tabanı GitHub dışında tutulmaktadır; güncel teslim ZIP’ine yerel çalıştırma için dahildir.

## Veri kaynağı

[UCI Machine Learning Repository - Steel Plates Faults](https://archive.ics.uci.edu/dataset/198/steel+plates+faults)
