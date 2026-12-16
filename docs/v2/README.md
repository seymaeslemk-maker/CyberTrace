# CyberTrace | PostgreSQL üzerinden Random Forest eğitimi

15 Aralık 2026 · Aşama 2.1B · **Sentetik veri üzerinde deney**

Ana PostgreSQL'deki 1 numaralı eğitim kaydı pasiftir. Kullanıcı tahminlerinde V1 çalışmaya devam eder.
[Ölçümler ve örnekler](ana/sonuclar.json) · [İzole doğrulama](izole/sonuclar.json) · [SQL](sorgular.sql)

## Deney düzeni

Veriler gerçek ağ kayıtları değildir. Mevcut V2 üreticisi normal trafik, yoğun meşru aktarım, mesai dışı çalışma ve üç tehdit senaryosu üretir. Sekiz özelliği aynı olan satırlar ayrımdan önce ayıklanır. Üretim ve sınıf oranını koruyan %80 / %20 ayrım için sabit tohum 42 kullanılmıştır. Ayrım ikili etikete göre yapılır. Her alt türün oranı bire bir sabit değildir.

| Etiket | Eğitim | Test | Toplam |
|---|---:|---:|---:|
| Normal | 2600 | 650 | 3250 |
| Brute force | 488 | 107 | 595 |
| Veri sızdırma | 461 | 118 | 579 |
| Recon/flood | 451 | 125 | 576 |
| Toplam | 4000 | 1000 | 5000 |

V2 aktarımı bir transaction içinde mevcut V2 satırlarını üretilen satırlarla karşılaştırır. Yazma kilidi aynı anda iki aktarımın çakışmasını engeller. Eksik satırlar tamamlanır. Mevcut veriler uyuşmazsa işlem durur. İkinci aktarımda 0 satır eklenmiştir.

SQL sorgusu aynı veritabanı görünümünden eğitim ve test için iki kez çalıştırılır. PostgreSQL'den okunan sayılarda eksik, sonsuz, negatif, geçersiz ikili değer ve sekiz özellikte tekrar bulunmamıştır. Eğitim ve test arasında aynı özelliklere sahip satır sayısı 0'dır. Ön işleme sayısal türleri düzenler ve sabit kuralları uygular. Sınıf etiketi ayrı tutulur. Kimlik, sürüm, ayrım ve saldırı türü model girdilerinde yer almaz.

Random Forest 200 ağaç kullanır. En fazla derinlik 12, bölme için en az 4, yaprak için en az 2 örnek, sınıf ağırlıkları dengeli ve tohum 42'dir. Önceden belirlenmiş ayarlar korundu. Test verisi eğitim, ayar seçimi veya açıklama referansı için kullanılmadı. LIME referansı eğitimden alınan 200 örnektir.

## Ortak test sonuçları

![Sınıf dağılımı ve iki modelin hata matrisleri](ana/karsilastirma.png)

| Model | Accuracy | Precision | Recall | F1 | ROC-AUC |
|---|---:|---:|---:|---:|---:|
| V1 | 0,8280 | 0,6752 | 0,9800 | 0,7995 | 0,9548 |
| V2 | 0,9470 | 0,9091 | 0,9429 | 0,9257 | 0,9920 |

Her iki modele aynı 1000 V2 test satırı verildi. Mevcut V1 CSV dosyası yalnızca eğitim sonrasında karşılaştırma için okundu. V2 test kümesiyle V1 arşivindeki 5000 satır arasında sekiz özellik bakımından bire bir eşleşme yoktur. Bu kontrol benzer örnekleri veya ortak sentetik üretim varsayımlarını dışlamaz.

V2 için 617 normal kayıt doğru tanındı (TN), 33 normal kayıt yanlış alarma yol açtı (FP), 20 tehdit kaçırıldı (FN) ve 330 tehdit yakalandı (TP). Doğruluk 947/1000, kesinlik 330/363 ve duyarlılık 330/350'dir. F1 kesinlik ile duyarlılığın harmonik ortalamasıdır. ROC-AUC farklı karar eşiklerinde sınıfları sıralama gücünü özetler.

V1 aynı kümede 485 TN, 165 FP, 7 FN ve 343 TP üretti. V2 yanlış alarm sayısını %80 azalttı, ancak 13 ek tehdit kaçırdı. Yanlış alarm ve kaçırma maliyetleri bilinmeden her kullanım için üstünlük iddia edilemez.

### V1 kendi testinde neden %100 sonuç verdi?

V1'in kendi test sonuçları ayrı tutuldu. Arşivdeki 5000 V1 satırı üzerinde sonradan yapılan betimsel kontrolde, en az 5 başarısız giriş, en az 9 hedef port veya en az 2000 aktarım değeri koşullarından herhangi biri 1750 tehdidin tamamında ve 3250 normal kaydın hiçbirinde görüldü. Böyle bir ayrım ağaçların işini kolaylaştırır. Bu gözlem modelin tam olarak bu kuralı öğrendiğini kanıtlamaz.

V2 normal kayıtlarında aynı eşikleri sırasıyla 47, 17 ve 289 satır karşılar. Ayrıca 922 normal kayıt mesai dışındadır. Bu sayılar örtüşebilir. Yoğun trafik ve mesai dışı çalışma tek başına kesin tehdit göstergesi değildir.

## Açıklanabilirlik

![Üç örnek için işaretli SHAP etkileri](ana/shap.png)

Test skorunun minimumu, maksimumu ve 0,5'e en yakın örneği incelendi. Bunlar açıklama örnekleridir, tüm veri kümesini temsil etmez. Pozitif sınıf için temel değer 0,499245'tir. Tam hassasiyette temel değer ile sekiz SHAP katkısının toplamı modelin sınıf 1 skorunu verir. Üç örnekte en büyük mutlak fark 8,44 × 10⁻¹⁵ düzeyindedir.

| Örnek | Gerçek etiket | Skor | Yorum |
|---|---|---:|---|
| Normal | Normal | 0,000000 | Başarısız giriş özelliği ve istek sıklığı skoru düşürdü. |
| Şüpheli | Tehdit | 1,000000 | İstek sıklığı ve hedef port sayısı skoru artırdı. |
| Sınır | Normal | 0,501756 | 0,5 eşiğini az farkla geçen yanlış alarm. |

Sınır örneğinde sıra dışı port erişimi +0,141548 ve mesai dışı aktivite +0,085545 SHAP katkısı verdi. Başarısız giriş özelliği −0,167882 katkı verdi. LIME da bu üç özellik için aynı yönleri verdi. LIME yerel bir yaklaşım olduğundan farklı ağırlıklar ve sıralamalar verebilir. En güçlü pozitif LIME ağırlığı bu örnekte veri aktarımındadır. LIME için SHAP toplamsallığı beklenmez.

Göreceli etki yüzdesi her mutlak katkının mutlak katkılar toplamına oranıdır. İşaret yönü gösterir. Skorlar kalibre edilmemiştir. Skor 1 olsa bile gerçek dünyadaki saldırı olasılığının %100 olduğu söylenemez.

## Süreler, doğrulama ve sınırlar

| Ortam | İki SQL sorgusu ve sonuçların alınması | Random Forest fit |
|---|---:|---:|
| İzole PostgreSQL | 7,377 ms | 171,431 ms |
| Ana PostgreSQL | 7,256 ms | 168,181 ms |

Süreler tek çalıştırmaya aittir. SQL ölçümü DataFrame dönüşümünü, eğitim ölçümü tahmin ve dosya kaydını içermez. İndeks karşılaştırması veya yük testi yapılmadı. İki ortamda aynı test metrikleri elde edildi.

İzole ortamda 52 backend, 3 şema ve 4 V2 testi geçti. Ana sistemde dosya yeniden yüklenerek metrikler tekrar hesaplandı ve veritabanındaki pasif kayıtla eşleştirildi. Yayın kopyasında dosya özeti paylaşılmaz. Kayıt kimliği sonuç JSON'unda yer alır. Aday model Git dışında tutulur. Veritabanındaki dosya yolu eğitim konteynerindeki bağlama yoludur.

Bu deney tek bir sentetik ayrım kullanır. Gerçek ağ, zaman veya kullanıcı bazında bağımsız doğrulama yapılmadı. Gerçek kullanım için farklı kaynaklarda dış doğrulama ve kalibrasyon gerekir. İleride eşik veya parametre seçimi gerekirse eğitim verisi içinde ayrı doğrulama kullanılmalıdır.
