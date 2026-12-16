# Şekil 5 • PostgreSQL kaydından analiz sırası

[Mermaid](05-sira.mmd) · [SVG](05-sira.svg) · [PNG](05-sira.png) · [PDF](05-sira.pdf)

![PostgreSQL kaydından analiz sırası](05-sira.svg)

## Amaç ve katılımcılar

Zaman yukarıdan aşağıya ilerler. Beş katılımcı kullanıcı, React, Flask, Python model servisi ve PostgreSQL'dir. Nginx ile Gunicorn aktarım katmanları [mimari çizimde](02-mimari.md) gösterilir. Burada istek, dönüş ve veritabanı işlemlerine odaklanılır.

## Mesajların çalışma mantığı

| Adım | İletişim |
|---|---|
| 01–03 | Kullanıcı giriş yapar. POST /api/auth/login başarılı olunca 200, oturum çerezi ve CSRF değeri döner. |
| 04–07 | GET /api/network-logs, V2 test satırlarını kimliğe göre artan sırada en fazla 30 kayıtla getirir. API tarayıcıya kimlik ve sekiz özellik döndürür. |
| 08–11 | Kullanıcı yöntem ve kayıt seçer. POST /api/network-logs/{log_id}/analyze geldiğinde Flask izinleri kontrol eder, satırı kimliğiyle okur, V2 test kaydı olduğunu doğrular ve özellikleri ayırır. |
| 12–13 | Flask, model servisini Python içinde çağırır. Skor, tahmin, risk ve açıklama geri gelir. Çalışan servisin eğitim kimliği API tarafından kullanılır. |
| 14–15 | PostgreSQL'e threat_events satırı eklenir. source_log_id seçilen ağ satırına, model_run_id kullanılan eğitime bağlıdır. Şekil ekleme, kimlik alma ve onay işlemlerini tek yazma adımında özetler. |
| 16–17 | Flask başarılı kaydı 201 ile döndürür. React sonucu kullanıcıya gösterir. |
| 18–21 | Kullanıcı Genel Bakış veya Geçmiş Analizler ekranına geçtiğinde GET /api/logs ile sayfalı geçmiş ve özet yenilenir. 200 yanıtı listeyi günceller. |

Örnek olarak /api/network-logs/2/analyze yolunun gövdesi `{"explanation_method":"lime"}` olabilir. 2 burada kaynak kimliğidir. Yeni threat_events.id bundan bağımsız üretilir. Diyagram, başarılı yolu ve varsayılan listeleme akışını gösterir. Oturum yenileme ile eş zamanlı performans ve sağlık istekleri sadeleştirilmiştir.

## Mülakat soruları

**Kayıt listelenmişken neden ikinci SELECT var?** Sunucu, tarayıcının gösterdiği eski veya değiştirilmiş özellikler yerine seçilen satırın güncel değerlerini ve uygunluğunu kontrol eder.

**Neden 201, ardından 200?** İlk yanıt yeni bir analiz oluşturulduğunu, ikincisi mevcut geçmişin başarıyla okunduğunu belirtir.

**İki yönlü akış nerede?** Önce network_logs okunur. Tahmin sonrasında farklı bir tabloya, threat_events içine yazılır. Kaynak satıra tahmin etiketi yazılmaz.

[İstemci çağrıları](../../frontend/src/services/api.js) · [Örnek listeleme](../../backend/app/routes/performance.py) · [Analiz](../../backend/app/routes/predict.py) · [Geçmiş](../../backend/app/routes/logs.py)
