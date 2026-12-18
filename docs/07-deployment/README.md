# Faz 07 — Sürüm yönetimi, dağıtım ve yayın hazırlığı

**Sürüm:** 0.7.0 | **Tarih:** 17 Aralık 2026 | **Durum:** yerel yayın paketi doğrulandı; GitHub hesabına yükleme ve uzaktan yayın henüz yapılmadı.

## 1. Mimari karar: iki ayrı dağıtım hedefi

| Hedef | Yerel tam uygulama | GitHub Pages vitrini |
|---|---|---|
| Çalışma | Python HTTP sunucusu, yalnızca 127.0.0.1 | Statik HTML/CSS ve sentetik CSV |
| Veri | Yerel SQLite, kullanıcı tarafından sağlanan veri | Yalnızca paketlenmiş sentetik örnek |
| ML | Yerel eğitim, kayıtlı modelle tekrar tahmin | Hazır sentetik deney sonuçları |
| LLM | Yerel Ollama (model ayrıca kurulmalı) | Kapalı; gerçek rapor üretilmez |
| Erişim | Aynı bilgisayar | Yayınlanırsa internet üzerinden görüntüleme |
| Veri yazma | Kontrollü yerel POST | Yok |

GitHub Pages statik bir yayın hizmetidir; Python sunucusu veya Ollama çalıştırmaz. Yerel HTTP sunucusunu internete doğrudan açmak yerine salt okunur bir vitrin oluşturduk. Tam backend'i internete taşımak ayrı bir güvenlik, kimlik doğrulama, TLS, kalıcı depolama, kaynak ve maliyet kararı gerektirir; bu prototipte yapılmadı. Bu karar FR-01–FR-12 işlevlerini yerel projede korur ve statik gösterimi gerçek çalışma sistemiyle karıştırmaz.

## 2. Dağıtım akışı

```mermaid
flowchart TD
 A[Kaynak kodu ve sürüm] --> B[Python 3.13 sanal ortamı]
 B --> C[Paketleri kur ve bağımlılık kontrolü]
 C --> D[44 otomatik test]
 D -->|Başarılı| E[Sentetik vitrin üretimi]
 D -->|Başarısız| X[Yayın durdurulur]
 E --> F[Bağlantı, veri etiketi ve dosya özeti denetimi]
 F --> G[CI çıktısı]
 G --> H[GitHub Pages manuel onayı]
 H --> I[Statik yayın - uzakta henüz çalıştırılmadı]
 B --> J[Yerel uygulama]
 J --> K[Gerçek UCI eğitimi ve yerel Ollama - bekliyor]
```

- CI: push, pull request ve manuel tetiklemede Ubuntu/Windows matrisi; Python 3.13, sürümü belirli beş doğrudan bağımlılık, unittest, statik paketleme. Uzaktaki çalıştırmalar henüz yapılmadı.
- CD: `Publish synthetic showcase` adlı manuel GitHub Actions iş akışı, yalnızca `main` üzerinde çalışır. Testler başarılı olmadan yayın adımına geçmez. Yalnızca `build/site` yüklenir; iş akışının yayın yetkileri deployment işine sınırlandırılır.
- GitHub Pages etkinleştirilmesi veya hesap yetkisi yoksa, statik vitrin bilgisayarda doğrudan açılabilir; uygulama için bir sunucu gerekmeyen 18 HTML ekranı (6 ekran × 3 model görünümü), üç CSV, CSS, `.nojekyll` ve SHA-256 manifesti üretilir. Model seçimi bağlantıları çalışır, filtreler ve kayıt ayrıntıları yerel uygulamaya aittir.

## 3. Windows bilgisayarda ilk kurulum

1. Son ZIP'i sağ tık → Tümünü ayıkla; SteelAI klasörünü aç. Python 3.13 kurulu değilse [python.org](https://www.python.org/downloads/) üzerinden kur ve `py -3.13 --version` ile kontrol et.
2. `CALISTIR_FAZ07.bat`: yeni `.venv`, paket kurulumu, bağımlılık kontrolü, testler ve ortam kontrolünden sonra tarayıcıda yerel uygulamayı başlatır. Mevcut sanal ortam kullanılır; yanlış Python sürümüne sahip eski ortam varsa yedekleyip yeniden oluştur. Ollama yoksa model adını boş bırak. Tarayıcı adresi `http://127.0.0.1:8765/`.
3. Sentetik demo düğmesini seç. Gerçek model eğitimi için önce `CALISTIR_FAZ03.bat` (ve gerekirse `data/raw/Faults.NNA` dosyasını elle yerleştir); gerçek doğrulama için `CALISTIR_FAZ06.bat`. Bu işlemlerden önce gerçek veri / Ollama kanıtı yoktur.
4. Statik vitrin için `VITRIN_OLUSTUR.bat` ya da `py -3.13 -m steelai.publish --output build/site` (yeni boş klasör). Alternatif: ayrı vitrin ZIP'ini ayıkla, `index.html` dosyasını aç; Python veya Ollama gerekmez.

## 4. GitHub'a yükleme

### A. Kaynak kodu (önerilen: özel/private repo)

Grup belgelerinde isimler bulunabilir; herkese açık repo açmadan önce ekipten izin alın. GitHub Desktop veya Git ile klasörün içeriğini sürüm kontrolüne eklemek, `.github/workflows` gibi gizli klasörleri de korur. Ham veri, operasyonel DB, model dosyaları ve gizli anahtarlar commit edilmemelidir. ZIP dosyasını tek başına commit etmek yerine ZIP'in içindeki kaynak dosyaları yükle.

Git kuruluysa SteelAI klasöründe PowerShell aç:

```powershell
git init -b main
git add .
git status --short
git diff --cached --stat
git commit -m "Prepare SteelAI v0.7.0 release"
```

GitHub'da boş repo oluştur (README, .gitignore, license kutularını seçme); URL'yi kopyala. Aşağıdaki `KENDI_KULLANICI_ADIN` ve repo adını kendi gerçek bilgilerinle değiştir:

```powershell
git remote add origin https://github.com/KENDI_KULLANICI_ADIN/SteelAI-Quality-Control.git
git push -u origin main
```

İlk commit için Git kullanıcı adı/e-posta ayarı gerekebilir; GitHub kimlik doğrulamasını kendi hesabından tamamla. GitHub Desktop alternatifi: File → Add local repository (Git repo yoksa oluştur) → Commit to main → Publish repository; özel repo seçeneğini koru. GitHub web yükleme kullanılırsa `.github/workflows` ve `.gitignore` dosyalarının gerçekten depoya gittiğini kontrol et. Actions sekmesinde iki işletim sistemi testinin geçmesini bekle; bu paket yerelde doğrulandı ama GitHub runner sonuçları mevcut değil.

### B. İnternetten erişilebilen statik vitrin (kişisel dokümanları paylaşmadan)

En kolay yol ayrı bir `SteelAI-Vitrin` deposu: sadece vitrin ZIP'inin içindeki 24 dosyayı (özellikle `index.html` kökte, `.nojekyll` dahil) yükle. GitHub'da Settings → Pages → Build and deployment → Source: Deploy from a branch → `main` / `(root)` → Save. Yayın sonrasında GitHub'ın gösterdiği gerçek URL'yi kopyala; tahmini URL'yi teslim kanıtı olarak kullanma. Public repo/site seçmeden önce paylaşım iznini kontrol et. Alternatif olarak, erişim planın izin veriyorsa kaynak repo için Settings → Pages → Source: GitHub Actions; Actions → Publish synthetic showcase → Run workflow (`main`). Bu iki yöntemden yalnızca birini aynı repo üzerinde kullan.

## 5. Yayın güvenliği ve sürüm disiplini

| Kontrol | Neden | Kanıt |
|---|---|---|
| Sentetik kaynak etiketi doğrulama | Operasyonel veri yayınlanmasın | `test_refuses_non_synthetic_database` |
| Gerçek DB'nin dışarıda bırakılması | Kişisel/üretim kaydı sızıntısı riski | Yayın paketi allowlist |
| LLM raporu/ortam değeri yayınlanmaz | Gizli yerel yapılandırma ve doğrulanmamış öneriler | `test_static_export_and_relative_links` |
| Göreli bağlantılar | GitHub proje alt dizini altında çalışabilsin | HTTP duman testi |
| SHA-256 manifesti | Yayın dosyası bütünlüğü | `manifest.json` |
| Dizin üzerine yazmama | Eski kanıtları koruma | `test_refuses_overwrite` |
| Otomatik test kapısı | Regresyon riskini azaltma | CI ve `TEST_SONUCLARI.txt` |
| Yerel ortam kontrolü | Eksik DB, kütüphane veya port hatasını erken görme | `ORTAM_KONTROLU.json` |

SHA-256, verinin gerçekten UCI'den geldiğini veya içeriğin doğruluğunu tek başına kanıtlamaz. Demo etiketi de tek başına kötü niyetli bir kaynağa karşı doğrulama değildir; yalnızca bilinen paketlenmiş sentetik fixture kullanılır. Actions sürümleri büyük sürüm etiketiyle seçilmiştir; üretim güvenlik standardı için denetlenen commit SHA'larına sabitleme ve bağımlılık kilit dosyası gerekir. Proje gerçek üretim altyapısı değildir.

## 6. Sürüm geri dönüşü ve teslim kapısı

`git tag -a v0.7.0 -m "Local release candidate"` ile başarılı commit'i işaretle (ancak test kanıtı ve kapsamı kontrol ettikten sonra). Yeni değişiklikten önce operasyonel SQLite ve model çıktılarının tutarlı yedeğini uygulama kapalıyken al. Sorun halinde eski sürümü ayrı klasöre çıkar, veritabanı şema uyumunu doğrula; canlı DB'yi eski kodla otomatik üzerine yazma. GitHub Pages'te önceki doğrulanmış statik commit'i yeniden yayınla. Git sürümü, veri/model yedeği değildir.

- [x] Yerel otomatik testler (44)
- [x] Statik vitrin oluşturma ve göreli bağlantı denetimi
- [x] Yerel HTTP üzerinden statik alt dizin testi
- [x] Kaynak paketinden gerçek operasyonel DB ve model ikililerinin dışlanması
- [ ] Gerçek UCI eğitimi, gerçek Ollama yanıtı ve %80 hedefinin değerlendirilmesi
- [ ] Windows üzerinde temiz kurulum
- [ ] GitHub'da gerçek commit / Actions çalıştırması / yayın URL'si
- [ ] Öğretim elemanının istediği MEBİS teslim biçimi ve bireysel çalışma onayı

## 7. Sınav notu

**CI ve CD farkı:** CI değişiklikleri otomatik test eder; CD doğrulanan çıktıyı hedef ortama taşır. Bu projede CI kodu hazır, statik yayın manuel onayla tetiklenir. **Neden ayrı vitrin?** Python/Ollama sunucusunu açık internete çıkarmadan sistemi göstermek ve ham veriyi korumak. **Neden sürüm sabitleme?** Farklı bilgisayarlarda kütüphane sürümü kaynaklı değişkenliği azaltmak; tam tekrarlanabilirlik için transitif bağımlılıklar da kilitlenmelidir. **Alternatif:** Kimlik doğrulaması ve TLS olan gerçek backend deployment; bu süre içinde ek güvenlik/işletim maliyeti doğurur. **Kanıt:** yerel test sonuçları ve statik HTTP çıktısı; gerçek GitHub URL'si ve gerçek UCI/LLM deneyleri henüz mevcut değil. Sınavda bunları yapılmış gibi anlatma.

## 8. Resmî başvuru kaynakları
- [GitHub Actions: Building and testing Python](https://docs.github.com/en/actions/tutorials/build-and-test-code/python)
- [GitHub Pages: Configuring a publishing source](https://docs.github.com/en/pages/getting-started-with-github-pages/configuring-a-publishing-source-for-your-github-pages-site)
- [GitHub Pages: Deploying automatically](https://docs.github.com/en/get-started/start-your-journey/deploying-your-website-automatically)
- [Python virtual environments](https://docs.python.org/3/library/venv.html)
