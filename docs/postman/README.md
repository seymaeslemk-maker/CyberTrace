# CyberTrace • Swagger ve Postman doğrulaması

[Postman koleksiyonu](CyberTrace.postman_collection.json) · [Boş ortam şablonu](CyberTrace.postman_environment.json) · [Newman özeti](newman-summary.json) · [Swagger ekranı](swagger.png) · [Sağlık isteği](health.png)

## Güvenli kullanım

1. PostgreSQL ve modelleri ayrı bir Docker projesinde çalıştırın. Örnek ortam yerel 18765 portunu bekler. Doğrulamada kullanılan geçici sunucu işlem sonunda kaldırılmıştır. Yeni bir test projesinde [kurulum rehberini](../../README.md) uygulayın. Frontend, backend ve PostgreSQL bağlantı noktalarını ana projeden farklı seçin. Örneğin FRONTEND_HOST_PORT=18765, BACKEND_HOST_PORT=18766 ve POSTGRES_HOST_PORT=18767 kullanabilirsiniz. Compose komutlarını `docker compose -p ctpostman` ile başlatın. Test için ayrı .env ve geçici hesap kullanın.
2. Postman Import ile iki JSON dosyasını içe aktarın. Ortamı seçin. baseUrl değerini test adresine ayarlayın. Sonuna /api veya eğik çizgi eklemeyin. username ve password alanlarını yalnızca yerel değer olarak doldurun. Ortamı kimlik bilgileriyle dışa aktarmayın.
3. Collection Runner'da 14 isteği sırayla tek tur çalıştırın. Çerez yönetimini açın. İstekler arasında sunucu adını değiştirmeyin. Her tam çalıştırma üç analiz ekler. Ana veri tabanında çalıştırmayın.
4. Giriş yanıtından CSRF değeri Runner'ın geçici değişkenine alınır. Çerez yöneticisi HttpOnly oturum çerezini gönderir. Analiz ve çıkış istekleri X-CSRF-Token başlığını ekler. Kimlikler önceki yanıtlardan alınır. Çıkışta geçici değişkenler temizlenir. Tek tek Send ile çalıştırıldığında geçici değişkenler sonraki isteğe taşınmayabilir.
5. Newman 6.2.3 doğrulamasında hesap bilgileri yalnızca süreç belleğinde ortama eklendi. 14 istek, 28 kontrol, 0 hata. Özet dosyasında çerez, kullanıcı, parola, ham yanıt veya CSRF bilgisi yoktur. Test V2'nin etkin olmasını bekler.

## Swagger

Tarayıcıda aynı sunucunun /apidocs/ adresini açın. POST /api/auth/login içinde Try it out ile örnek kimlik bilgilerini kendi geçici hesabınızla değiştirin. Execute sonrasında tarayıcı çerezi saklar. Dönen csrf_token değerini Authorize penceresindeki X-CSRF-Token alanına girin. Normal GET işlemleri çerezle çalışır. POST /api/predict, POST /api/network-logs/{log_id}/analyze ve POST /api/auth/logout için hem çerez hem başlık gerekir. Çıkıştan sonra Authorize değerini temizleyin. Oturum içeren ekranları paylaşmayın.

| Metot ve yol | Beklenen başarılı yanıt | Belgelenen hata durumları |
|---|---|---|
| GET /api/health | 200 HealthResponse | 503 |
| POST /api/auth/login | 200 AuthResponse | 400, 401, 429, 503 |
| GET /api/auth/me | 200 AuthResponse | 401 |
| POST /api/auth/logout | 200 LogoutResponse | 401, 403 |
| POST /api/predict | 201 ThreatEventResponse | 400, 401, 403, 429, 500 |
| GET /api/logs | 200 LogsListResponse | 400, 401, 429 |
| GET /api/logs/{event_id} | 200 ThreatEventResponse | 401, 404, 429 |
| GET /api/model/metrics | 200 ModelMetrics | 401, 404, 429, 500, 503 |
| GET /api/network-logs | 200 SampleList | 401, 429, 500 |
| POST /api/network-logs/{log_id}/analyze | 201 ThreatEventResponse | 400, 401, 403, 404, 429, 500 |

Belgelenen durumların tümü kasıtlı olarak üretilmedi. Chrome ile Swagger'da sağlık isteği çalıştırıldı. Tüm yollar Newman üzerinden, Flask rota eşleşmeleri Pytest ile, şemanın Swagger 2.0 yapısı Swagger Parser ile kontrol edildi.
