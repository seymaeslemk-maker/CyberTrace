# Şekil 4 • Kullanıcı analizi ve karar noktaları

[Mermaid](04-analiz.mmd) · [SVG](04-analiz.svg) · [PNG](04-analiz.png) · [PDF](04-analiz.pdf)

![Kullanıcı analizi ve karar noktaları](04-analiz.svg)

## Amaç ve bileşenler

Kullanıcı, React formu veya PostgreSQL örneği üzerinden aynı Flask tahmin mantığına ulaşır. Pydantic doğrulama yapar. MLService bellekteki V2 modelini çağırır. SQLAlchemy analiz sonucunu kaydeder.

## Veri akışı

- Başarılı girişte tarayıcı oturum çerezini alır. React, yanıttaki CSRF değerini bellekte tutar ve analiz isteğinin X-CSRF-Token başlığına ekler.
- **Manuel yol** POST /api/predict isteğinde sekiz özellik, açıklama yöntemi ve isteğe bağlı IP adresleri bulunur. source_log_id boştur.
- **PostgreSQL yolu** GET /api/network-logs ile en fazla 30 test örneği görüntülenir. POST /api/network-logs/{log_id}/analyze isteği kimliği URL'de, açıklama yöntemini gövdede taşır. Flask satırı yeniden okur ve sürümü ile test ayrımını kontrol eder. Tarayıcıdan sınıf veya özellik eklenmesine izin vermez.
- Her iki yolda da yalnızca sekiz özellik modele verilir. Skor 0,50 veya üzerindeyse sınıf tehdittir. Risk sınıfı ayrıca hesaplanır.

| Skor | Risk |
|---|---|
| 0 ≤ skor < 0,40 | Düşük |
| 0,40 ≤ skor < 0,65 | Orta |
| 0,65 ≤ skor < 0,85 | Yüksek |
| 0,85 ≤ skor ≤ 1 | Kritik |

SHAP veya LIME sonucu özelliğin etki yönünü ve göreceli büyüklüğünü açıklar. Risk seviyesini açıklama yüzdeleri belirlemez. Skor kesin saldırı olasılığı değildir.

V2 için güncel model_run_id 1'dir. Kayıt başarılı olunca 201 ve analiz döner. React açıklamayı hemen gösterir. Analist Değerlendirmesi, katkılardan tarayıcıda kural tabanlı öneriler üretir. Genel Bakış veya Geçmiş Analizler açıldığında GET /api/logs çağrılır.

## Hata yolları

Yanlış giriş veya oturum eksikliği 401, CSRF hatası 403, istek sınırı 429, geçersiz veri 400, bulunamayan veya uygun olmayan test satırı 404 üretir. Tahmin hatası veya veritabanına yazma hatası 500 döndürebilir. Yazma başarısızsa oturumdaki veritabanı işlemi geri alınır.

## Mülakat soruları

**0,45 skoru normal iken risk nasıl orta olabilir?** İkili sınıf eşiği 0,50'dir. Orta risk 0,40'tan başlar. İki etiket farklı sorulara yanıt verir.

**Bir kullanıcı etiketi değiştirerek sonucu yönlendirebilir mi?** Kayıt seçiminde sadece yöntem kabul edilir. Özellikler sunucuda okunur. Gerçek sınıf giriş matrisine eklenmez.

**Her istekte model yeniden öğrenir mi?** Hayır. İstek, yüklü modele tahmin yaptırır ve yeni olay kaydeder.

[Tahmin rotaları](../../backend/app/routes/predict.py) · [Doğrulama](../../backend/app/schemas.py) · [Risk ve açıklamalar](../../ml_model/src/explain.py) · [Ekran](../../frontend/src/App.jsx)
