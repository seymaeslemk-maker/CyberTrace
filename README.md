# CyberTrace

**Açıklanabilir Yapay Zekâ Destekli Siber Tehdit ve Davranış Analiz Platformu**

CyberTrace sekiz ağ ve oturum özelliğinden bir kaydı **normal** veya **tehdit** olarak sınıflandırır. Analist, kararın hangi özelliklerden etkilendiğini SHAP veya LIME ile inceler. PostgreSQL hem eğitim verisini sağlar hem de model sonuçlarını ve analiz geçmişini saklar.

[Kurulum](#kurulum) · [Ekranlar](#ekranlar) · [Model sonuçları](#model-sonuçları) · [API ve Postman](#api-ve-postman) · [Diyagramlar](docs/diagrams/README.md)

![Altı sentetik analizin risk dağılımı, aktif model ve servis durumu](docs/3.2.3/02-genel.png)

> Bu bireysel üniversite projesinde veriler sentetiktir. Uygulama canlı ağ trafiğini dinlemez, saldırı başlatmaz ve otomatik engelleme yapmaz. Model skoru kalibre edilmiş bir saldırı olasılığı değildir.

## Temel özellikler

- **Genel Bakış** toplam, normal, tehdit ve kritik risk sayılarını gösterir. İlk 100 kayıt geçmişin tamamını kapsıyorsa risk dağılımı çizilir. Günlük grafik için ayrıca en az iki farklı günde analiz gerekir.
- **Tehdit Analizi** sekiz özelliğin elle girilmesini veya beş örnekten birinin seçilmesini sağlar.
- **PostgreSQL Analizi** kimlik sırasındaki ilk 30 V2 test örneğini listeler. Arama bu liste içinde yapılır. Sunucu seçilen satırı tekrar okur ve gerçek etiketi tahmine katmaz.
- **Geçmiş Analizler** karar ve risk filtrelerini, sayfalamayı ve analiz numarasıyla ayrıntı görüntülemeyi destekler.
- **Model Performansı** V1 ve V2’yi aynı test kümesinde karşılaştırır. Hata matrisi, veri dağılımı ve eğitim süreleri de gösterilir.

## Kurulum

Yeni bir kopya için Docker Desktop veya Docker Engine ile Docker Compose 2.24 ve üzeri gerekir. Komutlar macOS ve Linux kabukları içindir. Terminali `docker-compose.yml` dosyasının bulunduğu dizinde açın. Yeni bilgisayarda ayrıca Python, Node.js veya PostgreSQL kurmanız gerekmez.

### 1. Yerel ayarları hazırlayın

```bash
docker compose version
test -f .env || cp .env.example .env
chmod 600 .env
```

[Ortam şablonunu](.env.example) kullanarak yalnızca yerel `.env` dosyasını düzenleyin. Mevcut kurulumun ayarlarını ve veri hacimlerini koruyun.

| Alan | Yeni kurulumda yapılacak işlem |
|---|---|
| `SECRET_KEY` | Oturumlar için benzersiz bir rastgele değer oluşturun. |
| `POSTGRES_PASSWORD` | Veritabanı için ayrı bir rastgele değer oluşturun. |
| `ANALYST_USERNAME` | Yalnızca size ait bir analist kullanıcı adı belirleyin. |
| `ANALYST_PASSWORD_HASH` | Aşağıdaki adımda yer tutucuyu Werkzeug özetiyle değiştirin. |
| `ACTIVE_MODEL` | V2 için şablondaki `v2` seçimini koruyun. |

İlk iki alan için özel terminalinizde **iki kez** `openssl rand -hex 32` çalıştırın. Her alana farklı bir çıktı yazın. İlk iki alan boşken Compose yapılandırmayı reddeder. Parola özeti için şablondaki geçici metni bir sonraki adıma kadar koruyun.

### 2. Analist parolasını belirleyin

```bash
docker compose build backend
docker compose run --rm --no-deps --entrypoint python backend -c 'from getpass import getpass; from werkzeug.security import generate_password_hash; print(generate_password_hash(getpass()))'
```

Parolayı gizli giriş isteminde yazın. Komut model eğitimi başlatmadan yalnızca parolanın özetini üretir. Bu özeti `.env` içindeki `ANALYST_PASSWORD_HASH` alanına **tek tırnak içinde** yapıştırın. Böylece Compose, özetteki dolar işaretlerini değişken olarak yorumlamaz. Parolayı komut satırına veya dosyaya düz metin olarak yazmayın. Özet, terminal çıktısı ve oturum bilgilerini de paylaşmayın.

### 3. Başlatın ve doğrulayın

```bash
docker compose config --quiet
docker compose up -d --build --wait --wait-timeout 180
docker compose ps
curl -fsS http://127.0.0.1:5173/api/health
```

[Uygulamaya girin](http://127.0.0.1:5173) ve belirlediğiniz hesapla oturum açın. Sağlık yanıtında `status` ve `database` alanları `ok`, `ml_model_ready` alanı `true` olmalıdır. İlk deneme için **PostgreSQL Analizi** ekranında bir kaynak seçin. SHAP veya LIME ile analiz yaptıktan sonra kaydı geçmişte açın. Her başarılı analiz yeni bir olay kaydeder.

**İlk çalıştırma.** PostgreSQL hazır olduğunda şema oluşturulur. Boş V2 ortamında 5.000 sentetik kayıt hazırlanır, eğitim ve test kümeleri SQL ile okunur ve model eğitilir. Karşılaştırma için eksik V1 modeli de hazırlanır. Sonraki başlatmalarda uyumlu dosyalar yeniden kullanılır. [Başlangıç kodu](backend/app/services/runtime.py) model ve eğitim kaydının eşleşmesini denetler.

**Kalıcılık.** `postgres_data` veritabanını, `model_data` model dosyalarını saklar. Durdurmak için `docker compose stop`, tekrar başlatmak için `docker compose up -d --wait` kullanın. Mevcut V2 kaydı varken dosyalar eksikse aynı eğitime ait güvenilir yedeği geri yükleyin. Hacimleri silmeyin. Kaynağı bilinmeyen joblib dosyalarını çalıştırmayın.

<details>
<summary>Mevcut kurulumda model seçimi ve eski sürümden geçiş</summary>

V1’e dönmek için yerel ayarda `ACTIVE_MODEL=v1`, V2 için `ACTIVE_MODEL=v2` seçin. Bu işlem geçerli model seçimini değiştirir. Yeni kurulumda gerekli değildir.

```bash
docker compose up -d --no-deps --force-recreate --wait backend
docker compose restart frontend
docker compose ps
```

Eski 2.1B kurulumunda V2 eğitim kaydı zaten varsa ve yeni model hacmi boşsa, önce iki hacmi yedekleyin. Yalnızca bu geçişte, eşleşen yerel V1 ve V2 dosyaları mevcutsa şu komut kullanılabilir.

```bash
docker compose build backend
docker compose run --rm --no-deps -v "$PWD/ml_model/artifacts:/old:ro" --entrypoint sh backend -ec 'cd /app/ml_model/artifacts; test ! -e threat_model.joblib; test ! -e v2_candidate; cp /old/threat_model.joblib /old/model_metadata.json .; cp -R /old/v2_candidate .'
docker compose up -d --build --wait --wait-timeout 180
```

</details>

## Sistem mimarisi

Üç konteyner tek makinede çalışır. Nginx arayüz dosyalarını tarayıcıya sunar ve API isteklerini Gunicorn üzerinden Flask’a iletir. Model ve açıklama kodu backend içinde çalışır. Tarayıcı PostgreSQL’e doğrudan bağlanmaz.

![React, Nginx, Flask, makine öğrenmesi ve PostgreSQL arasındaki bağlantılar](docs/diagrams/02-mimari.png)

| Katman | Teknolojiler |
|---|---|
| Arayüz | React 18, Vite, Tailwind CSS, Lucide React |
| API ve sunucu | Python 3.11, Flask, Gunicorn, Nginx, Pydantic |
| Veri | PostgreSQL 16, SQLAlchemy, psycopg2, pandas, NumPy |
| Model ve açıklamalar | scikit-learn, Random Forest, SHAP, LIME, joblib |
| Çalıştırma ve doğrulama | Docker Compose, Pytest, Flasgger, Swagger UI, Postman, Newman |

Sürümler için [backend bağımlılıkları](backend/requirements.txt), [model bağımlılıkları](ml_model/requirements.txt) ve [arayüz kilit dosyası](frontend/package-lock.json) incelenebilir.

## Veri tabanı tasarımı

![PostgreSQL ER diyagramı](docs/diagrams/01-er.png)

| Tablo | Görev |
|---|---|
| `network_logs` | Sekiz özellik, gerçek sınıf, senaryo, veri kümesi sürümü ve eğitim/test ayrımı |
| `model_runs` | Eğitim bilgileri, metrikler, JSONB hata matrisi, süreler ve model dosyasının yolu |
| `threat_events` | Girdiler, tahmin, risk, JSON katkıları ve varsa eğitim ile kaynak kimlikleri |

Üç tabloda toplam 47 sütun ve birincil anahtarlar dahil 16 indeks vardır. `source_log_id` kaynak satıra, `model_run_id` eğitim kaydına bağlanır. Manuel analizde kaynak kimliği, eğitim kaydı bulunmayan V1 analizinde eğitim kimliği boştur. Üst kayıt silindiğinde ilgili bağlantı boşalır, olayın girdi kopyası korunur.

[SQL performans deneyinde](docs/sql_performance/README.md) altı sorgu iki veri hacminde, indeksli ve indekssiz koşullarda 20’şer kez çalıştırıldı. 480 ölçümde, 30.000 olay içinden son on kritik olayı getiren sorgunun medyan süresi 5,214 ms’den 0,1705 ms’ye indi. Bu sonuç sıcak önbellekteki ilgili sorguya aittir. İndeksler her sorguyu hızlandırmadı.

## Uçtan uca iş akışı

1. [Sentetik veri üreticisi](ml_model/src/preprocess.py) sekiz sayısal özelliği oluşturur. Tekrarlar ayıklanır ve sınıf oranı korunarak eğitim/test ayrımı yapılır.
2. [Veri aktarım kodu](ml_model/src/db_pipeline.py) satırları PostgreSQL’e yazar. V2 eğitimi [SQL sorgularıyla](docs/v2/sorgular.sql) ayrı kümeleri okur.
3. [Random Forest](ml_model/src/train.py) yalnızca eğitim verisini kullanır. Test sonuçları `model_runs` tablosuna kaydedilir.
4. Analist formdan veya PostgreSQL’den bir örnek seçer. Sunucu girişleri doğrular, skoru hesaplar ve kararı açıklar.
5. Analiz `threat_events` tablosuna yazılır. Arayüz sonucu gösterir. Geçmiş açıldığında kayıtlar API üzerinden okunur.

[Model eğitim akışı](docs/diagrams/03-egitim.png) · [Kullanıcı analizi](docs/diagrams/04-analiz.png) · [Sıra diyagramı](docs/diagrams/05-sira.png) · [Beş diyagramın PDF sürümü](docs/diagrams/CyberTrace-diyagramlar.pdf)

## Model sonuçları

Random Forest V2, 200 ağaç, en fazla 12 seviye derinlik, dengeli sınıf ağırlıkları ve 42 rastgelelik tohumu ile eğitildi. 5.000 sentetik örneğin 3.250’si normal, 1.750’si tehdittir. Eğitimde 4.000, testte 1.000 kayıt kullanıldı.

| Model | Accuracy | Precision | Recall | F1 | ROC-AUC | Yanlış alarm | Kaçırılan tehdit |
|---|---:|---:|---:|---:|---:|---:|---:|
| V1 | %82,80 | %67,52 | %98,00 | %79,95 | 0,9548 | 165 | 7 |
| V2 | %94,70 | %90,91 | %94,29 | %92,57 | 0,9920 | 33 | 20 |

Aynı V2 test kümesinde V2, 650 normal kaydın 617’sini ve 350 tehdidin 330’unu doğru sınıflandırdı. V1’e göre yanlış alarm sayısı %80 azaldı, 13 ek tehdit kaçırıldı. Model seçimi iki hata türünün maliyetine bağlıdır.

![Ortak test kümesinin dağılımı ve hata matrisleri](docs/v2/ana/karsilastirma.png)

[Deney kaydı](docs/v2/ana/sonuclar.json) ve [yöntem açıklaması](docs/v2/README.md) V2’nin henüz aday olduğu eğitim aşamasını belgeler. Yeni kurulum şablonunda etkin sürüm V2’dir.

### SHAP ve LIME

SHAP, bir örneğin skorunu temel değer ve işaretli özellik katkılarıyla açıklar. LIME, örneğin yakınında basit bir yerel model kurar. Aynı girdinin tahmini sabit kalırken özellik sıralamaları değişebilir. Örneğin 2 numaralı PostgreSQL kaydında iki yöntemle de skor %20,76 ölçüldü.

Çubuklar, her özelliğin toplam mutlak katkı içindeki payını gösterir. Artı ve eksi işaretleri etkinin yönünü belirtir. **Analist Değerlendirmesi** baskın katkılara göre kural tabanlı kontrol önerileri sunar. Harici bir yapay zekâ servisi kullanılmaz.

### Hazır sentetik senaryolar

| Form örneği | Yöntem | V2 skoru |
|---|---|---:|
| Normal trafik | SHAP | %0,00 |
| Genel saldırı | LIME | %99,61 |
| Brute Force | SHAP | %94,39 |
| Port Tarama | SHAP | %99,89 |
| Veri Sızdırma | SHAP | %91,30 |

Bu düğmeler yalnızca formu doldurur. Model saldırı türünü tahmin etmez. Son üç örnek V2 eğitim satırlarından alındığı için bu tablo bağımsız bir performans testi olarak kullanılamaz.

## Ekranlar

![PostgreSQL kaydının SHAP katkıları ve kural tabanlı değerlendirme](docs/3.2.3/05-xai.png)

[Giriş](docs/3.2.3/01-giris.png) · [Genel Bakış](docs/3.2.3/02-genel.png) · [Manuel analiz](docs/3.2.3/03-manuel.png) · [PostgreSQL analizi](docs/3.2.3/04-postgresql.png) · [Geçmiş](docs/3.2.3/06-gecmis.png) · [Model performansı](docs/3.2.3/07-performans.png) · [LIME ayrıntıları](docs/3.2.3/08-detay.png)

[Görüntüler](docs/3.2.3/README.md) izole bir ortamda alındı. Temiz kurulumda aynı kullanıcı geçmişi bulunmaz. Görseldeki 7 numaralı analiz yalnızca geçici kopyada üretildi.

## API ve Postman

[Swagger UI](http://127.0.0.1:5173/apidocs/) sol menüden yeni sekmede açılır. Yerel arayüz ve API için aynı sunucu adını kullanın. Varsayılan bağlantılar yalnızca yerel makineye açıktır. Nginx 5173, doğrudan API 5001, PostgreSQL 5434 portunu kullanır.

- `GET /api/health` sistem sağlığını döndürür. `POST /api/auth/login` oturum açar.
- Oturum açıldığında tarayıcı HttpOnly çerezini saklar. Swagger’da giriş yanıtındaki geçici CSRF değerini **Authorize** alanına girin. Tahmin, kaynak analizi ve çıkış isteklerinde çerezle birlikte `X-CSRF-Token` başlığı gerekir.
- Oturum sonrasında Swagger yetkilendirme alanını temizleyin. Çerezleri, giriş yanıtlarını veya doldurulmuş ortam dosyalarını paylaşmayın.
- Yerel HTTP’de güvenli çerez seçeneği kapalıdır. HTTPS kullanılıyorsa `SESSION_COOKIE_SECURE=true` ayarlayın. İstek sınırları Gunicorn işçi süreçlerinin belleğinde ayrı tutulur.

[Postman koleksiyonu](docs/postman/CyberTrace.postman_collection.json) ve [boş ortam şablonunu](docs/postman/CyberTrace.postman_environment.json) içe aktarın. **Koleksiyon her turda üç analiz kaydeder.** Yalnızca [ayrı test ortamında](docs/postman/README.md) çalıştırın. Şablondaki 18765 portu izole kurulum içindir. Kullanıcı adı ve parolayı yerel değer olarak tanımlayın. Çerez yönetimi açıkken Collection Runner ile 14 isteği sırayla çalıştırın.

## Test sonuçları

| Kontrol | Kayıtlı sonuç |
|---|---|
| Pytest, son kapsamlı izole çalışma | 76 başarılı, 0 başarısız, 3 kütüphane uyarısı |
| Swagger UI | 10 uç nokta |
| [Newman özeti](docs/postman/newman-summary.json) | 14 istek, 28 başarılı kontrol, 0 hata |
| Chrome | SHAP ve LIME ayrıntıları, yedi ekran boyutu, yeni sekmede Swagger |
| Docker | Son uygulama doğrulamasında üç sağlıklı servis |

Son kapsamlı backend testi 16 Aralık 2026’da Aşama 3.2.2’de çalıştırıldı. Son arayüz düzeltmelerinde üretim derlemesi ve tarayıcı kontrolleri yapıldı. Aşağıdaki komut temel API ve Swagger testlerini çalıştırır.

```bash
docker compose exec backend python -m pytest -q tests/test_api.py tests/test_swagger_contract.py
```

Tam test paketi için ayrıca izole PostgreSQL, eski ve yeni şema kopyaları, eşleşen model dosyaları ve örnek girdiler gerekir. Bu testler veri yazar. Çalışan veritabanına yönlendirmeyin. Frontend üretim derlemesi Docker imajına dahildir. Yerel Node.js 20 ortamında ayrıca `cd frontend && npm ci && npm run build` ile denetlenebilir.

## Proje yapısı

```text
backend/          Flask uygulaması, şema geçişi ve testler
frontend/         React bileşenleri ve API istemcisi
ml_model/src/     Sentetik veri, SQL aktarımı, eğitim ve açıklamalar
docker/           Dockerfile dosyaları, Nginx ve PostgreSQL başlangıcı
docs/diagrams/    ER, mimari, eğitim ve analiz diyagramları
docs/v2/          V2 deney sonuçları ve SQL sorguları
docs/sql_performance/  Sorgu planları, ölçümler ve grafikler
docs/postman/     Koleksiyon, boş ortam ve test özeti
docs/3.2.3/       Güncel uygulama görüntüleri
docker-compose.yml     Üç hizmetin ağ, hacim ve sağlık ayarları
```

## Bilimsel sınırlılıklar

Veriler tek bir sentetik üretim sürecinden gelir. Gerçek ağ trafiğinde, farklı kurumlarda veya zaman aralıklarında dış doğrulama yapılmadı. Skorların kalibrasyonu ve farklı eşiklerin maliyeti ayrıca incelenmelidir. Tek makinedeki sıcak önbellek ölçümleri eşzamanlı kullanıcı kapasitesini göstermez. Uygulama eğitim ve deney amaçlıdır.

## Akademik kaynaklar

1. L. Breiman, [Random Forests](https://link.springer.com/article/10.1023/A:1010933404324), *Machine Learning*, 45, 5–32, 2001.
2. S. M. Lundberg ve S.-I. Lee, [A Unified Approach to Interpreting Model Predictions](https://papers.nips.cc/paper/7062-a-unified-approach-to-interpreting-model-predictions), *NeurIPS*, 2017.
3. M. T. Ribeiro, S. Singh ve C. Guestrin, [“Why Should I Trust You?” — Explaining the Predictions of Any Classifier](https://arxiv.org/abs/1602.04938), *KDD*, 2016.

**Geliştirici** — Şeyma Eslem Kabak · Bilgisayar Mühendisliği · Bireysel üniversite projesi
