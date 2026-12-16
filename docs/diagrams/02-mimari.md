# Şekil 2 • Tek makinede sistem mimarisi

[Mermaid](02-mimari.mmd) · [SVG](02-mimari.svg) · [PNG](02-mimari.png) · [PDF](02-mimari.pdf)

![Tek makinede sistem mimarisi](02-mimari.svg)

## Amaç

CyberTrace tek makinede Docker Compose ile çalışır. İstemci, üç konteyner ve iki kalıcı hacim farklı sorumluluklar üstlenir. Diyagramdaki oklar çağrı veya erişim yönünü gösterir. HTTP yanıtları aynı bağlantı yoluyla geri döner.

## Bileşenler ve veri akışı

1. Kullanıcı tarayıcıdan React ekranını açar. Nginx derlenmiş HTML, JavaScript ve CSS dosyalarını sunar. React kodu kullanıcının tarayıcısında çalışır.
2. **frontend** konteynerindeki Nginx, /api/, /apidocs, /apispec_1.json ve /flasgger_static/ isteklerini backend:5000 adresine yönlendirir. Swagger UI tarayıcıda çalışır. Postman aynı API'yi çağırabilen dış istemcidir. Uygulamanın Postman'a bağımlılığı yoktur.
3. **backend** konteynerinde Gunicorn HTTP isteğini WSGI üzerinden Flask'a verir. Flask oturumu denetler. Analiz ve çıkış isteklerinde CSRF başlığı gerekir. İlgili rotalarda istek sınırı uygulanır. Sağlık kontrolü ve giriş herkese açıktır.
4. MLService, Flask ile aynı Python işlemi içinde Random Forest V2 ve açıklama kodunu çağırır. Bu çağrı için HTTP portu açılmaz. Başlangıçta ve tahminde kullanılan dosyalar model_data hacmindedir.
5. **db** konteynerindeki PostgreSQL 16, SQLAlchemy ve psycopg2 üzerinden sorgulanır. Eğitim, model performansı ve analiz geçmişi burada tutulur. PostgreSQL doğrudan tarayıcıya açılmaz. Servisler cybertrace-net köprü ağında adlarıyla haberleşir.

| Servis | Ana makineden erişim | Konteyner içi adres ve görev |
|---|---|---|
| frontend | 127.0.0.1:5173 | frontend:80, HTTP ve ters vekil |
| backend | 127.0.0.1:5001 | backend:5000, HTTP ve JSON |
| db | 127.0.0.1:5434 | db:5432, PostgreSQL protokolü / TCP |

Yerel bağlantılar loopback üzerindedir. Çalışan yerel yapılandırmada HTTPS sonlandırması gösterilmemiştir. model_data, /app/ml_model/artifacts dizinine ve postgres_data, /var/lib/postgresql/data dizinine bağlanır. Konteyner yeniden oluşturulsa bile hacimler korunduğu sürece dosyalar kalır.

## Mülakat soruları

**Nginx ve Gunicorn neden birlikte kullanılıyor?** Nginx statik dosyaları sunar ve HTTP isteklerini yönlendirir. Gunicorn Python uygulamasını çalıştıran WSGI sunucusudur.

**Backend neden 5434'e bağlanmıyor?** Bu ana makine portudur. Docker ağı içindeki hedef db:5432'dir.

**ML ayrı mikroservis mi?** Hayır. Python içindeki servis sınıfıdır. Ayrı konteyner veya ağ isteği yoktur.

**Modeli ve veritabanını neden birlikte yedeklemek gerekir?** Eğitim kaydı yalnızca modelin yolunu ve sonuçlarını içerir. Tahmin için o kayda karşılık gelen dosya da gerekir.

[Compose](../../docker-compose.yml) · [Nginx](../../docker/nginx/nginx.conf) · [Gunicorn](../../docker/backend.Dockerfile) · [Model servisi](../../backend/app/services/ml_service.py)
