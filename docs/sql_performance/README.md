# CyberTrace • PostgreSQL sorgu performansı

15 Aralık 2026 · PostgreSQL 16.16 · Yerel Docker test sunucusu

**Temel bulgu.** 5.000 satırda eğitim verisini kimlik sırasıyla döndürmek 16 indeks varken medyan 0,6835 ms, indeks yokken 1,1785 ms sürdü. Sınıf dağılımı her iki durumda da tabloyu taradı. Veri yapısı ve erişim yolu işlem süresini etkiler. Aynı satırları ve aynı özellikleri sağlayan indekslerin model doğruluğunu artırdığı sonucu çıkarılamaz.

[Altı SQL sorgusu](queries.sql) · [Şema ve indeksler](schema.json) · [480 ham ölçüm](runs.csv) · [Özet](summary.csv) · [EXPLAIN planları](plans.json) · [Deney kodu](benchmark.py) · [Grafik kodu](charts.py)

## Yöntem

Ana veritabanından alınan yedek ayrı bir PostgreSQL konteynerine geri yüklendi. Her ölçekte aynı tablolar ve aynı sorgular kullanıldı. Sadece deney şemasında CREATE TABLE AS ile veri kopyalandı. Böylece yönetilen PK ve FK kısıtlarını silmeden, 0 indeks ile orijinal 16 B-tree indeksinin yeniden oluşturulduğu koşul karşılaştırıldı. Birincil anahtarların benzersiz indeksleri dahildir. Bu kopyalarda FK denetimi ve diğer tablo kısıtları bulunmadığından çalışma bir okuma deneyidir.

- **Temel** örnekte network_logs 5.000, threat_events 3, model_runs 1 satırdır. Eski üç olayın kaynak ve eğitim kimlikleri boştur.
- **Büyük** örnekte 50.000 ağ satırı ve 30.000 olay vardır. Ağ satırları 10, olaylar 10.000 kez çoğaltıldı. Yeni kimlikler, dolu ilişkiler ve %1 kritik risk kullanıldı. Tek eğitim kaydı değişmedi. Bu yapay yük, bağımsız gerçek trafik örneklerini temsil etmez. Q4 ve Q5 için seçicilik ve ilişki doluluğu da değiştiğinden ölçekler arasındaki farkı yalnızca satır sayısına bağlamak doğru olmaz.
- İstatistikler ANALYZE ile yenilendi. Tarama yöntemi zorlanmadı. Sıralama etkisini azaltmak için her ölçekte indekssiz, indeksli, indeksli, indekssiz sırası uygulandı. Her blokta sorgu başına 2 ısınma ve 10 ölçüm alındı. 6 sorgu × 2 ölçek × 2 koşul × 20 tekrar = 480 kayıt. Deney işlemi ROLLBACK ile kapatıldı.
- Gerçek komut EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) biçimindedir. Her çalışmanın planı plans.json içinde anahtar ve sıra numarasıyla bulunabilir. Tampon değerleri kök düğüme aittir. Alt düğümler ayrıca toplanmaz. Tüm ölçümlerde paylaşılan blok okuması 0'dı. Veriler bellekteydi. Test sunucusu geçici bellek tabanlı depolama kullandı. Sonuçlar soğuk disk veya çok kullanıcılı yük ölçümleri değildir.
- Planning Time, PostgreSQL'in sorgu planını hazırlama süresidir. Execution Time planın çalıştırılması için geçen süredir. Ağ aktarımı, Python DataFrame dönüşümü ve model eğitimi kapsam dışıdır. EXPLAIN ölçüm maliyeti vardır. Özellikle tek satırda birkaç mikrosaniyelik farklara anlam yüklenmemelidir. Medyan sıralı ölçümlerin ortasındaki değeri, ortalama toplam sürenin tekrar sayısına bölümünü gösterir.

## Sonuçlar

Tablolardaki süreler milisaniyedir. Her hücrede **medyan / aritmetik ortalama** verilir. İndeksli başlığı planlayıcının indeks kullanabileceğini belirtir. Gerçek yol son sütundadır.

### Temel hacim

| Sorgu | Satır | 0 indeks yürütme | 16 indeks yürütme | 0 indeks planlama | 16 indeks planlama | İndeksli koşulda taramalar |
|---|---:|---:|---:|---:|---:|---|
| Q1 Eğitim | 4000 | 1,1785 / 1,172 | 0,6835 / 0,6931 | 0,009 / 0,0092 | 0,015 / 0,0152 | Index Scan network_logs_pkey |
| Q2 Test | 1000 | 0,5535 / 0,553 | 0,3145 / 0,32155 | 0,008 / 0,00895 | 0,016 / 0,016 | Bitmap Heap Scan network_logs / Bitmap Index Scan ix_network_logs_split_type |
| Q3 Sınıflar | 2 | 0,642 / 0,63985 | 0,6385 / 0,6428 | 0,009 / 0,0093 | 0,013 / 0,0144 | Seq Scan network_logs |
| Q4 Kritik geçmiş | 1 | 0,0105 / 0,01045 | 0,012 / 0,01425 | 0,0095 / 0,011 | 0,023 / 0,0225 | Seq Scan threat_events |
| Q5 JOIN | 3 | 0,3845 / 0,39075 | 0,037 / 0,0403 | 0,0235 / 0,02515 | 0,048 / 0,04985 | Index Scan network_logs_pkey / Seq Scan model_runs / Seq Scan threat_events |
| Q6 Model | 1 | 0,003 / 0,00355 | 0,003 / 0,00355 | 0,007 / 0,0067 | 0,012 / 0,0115 | Seq Scan model_runs |

### Büyük hacim

| Sorgu | Satır | 0 indeks yürütme | 16 indeks yürütme | 0 indeks planlama | 16 indeks planlama | İndeksli koşulda taramalar |
|---|---:|---:|---:|---:|---:|---|
| Q1 Eğitim | 40000 | 13,519 / 13,60925 | 6,3755 / 6,4666 | 0,009 / 0,0106 | 0,017 / 0,01735 | Index Scan network_logs_pkey |
| Q2 Test | 10000 | 5,118 / 5,089 | 2,7985 / 2,8659 | 0,011 / 0,0124 | 0,016 / 0,0161 | Bitmap Heap Scan network_logs / Bitmap Index Scan ix_network_logs_split_type |
| Q3 Sınıflar | 2 | 6,0505 / 6,06925 | 5,919 / 5,96355 | 0,012 / 0,0117 | 0,013 / 0,01395 | Seq Scan network_logs |
| Q4 Kritik geçmiş | 10 | 5,214 / 5,2596 | 0,1705 / 0,174 | 0,014 / 0,01555 | 0,026 / 0,02615 | Index Scan ix_threat_events_risk_level |
| Q5 JOIN | 30000 | 23,0935 / 23,5157 | 22,327 / 22,5298 | 0,034 / 0,0364 | 0,0955 / 0,09815 | Seq Scan model_runs / Seq Scan network_logs / Seq Scan threat_events |
| Q6 Model | 1 | 0,004 / 0,0051 | 0,005 / 0,00475 | 0,0115 / 0,01355 | 0,02 / 0,0203 | Seq Scan model_runs |

![İndeks karşılaştırması](indeks.png)

![Tekrarların dağılımı](sure.png)

![Hacim karşılaştırması](hacim.png)

## Alan sözlüğü

| Tablo | Alan | PostgreSQL türü | Boş olabilir |
|---|---|---|---|
| model_runs | id | integer | Hayır |
| model_runs | model_name | character varying(64) | Hayır |
| model_runs | dataset_version | character varying(32) | Hayır |
| model_runs | dataset_source | character varying(64) | Hayır |
| model_runs | train_size | integer | Hayır |
| model_runs | test_size | integer | Hayır |
| model_runs | accuracy | double precision | Hayır |
| model_runs | precision_score | double precision | Hayır |
| model_runs | recall_score | double precision | Hayır |
| model_runs | f1_score | double precision | Hayır |
| model_runs | roc_auc | double precision | Hayır |
| model_runs | confusion_matrix | jsonb | Hayır |
| model_runs | sql_fetch_ms | double precision | Hayır |
| model_runs | training_duration_ms | double precision | Hayır |
| model_runs | artifact_path | character varying(255) | Hayır |
| model_runs | is_active | boolean | Hayır |
| model_runs | trained_at | timestamp with time zone | Hayır |
| network_logs | id | integer | Hayır |
| network_logs | failed_login_attempts | integer | Hayır |
| network_logs | packet_size_bytes | double precision | Hayır |
| network_logs | connection_duration_sec | double precision | Hayır |
| network_logs | unusual_port_access | smallint | Hayır |
| network_logs | data_transfer_kbps | double precision | Hayır |
| network_logs | request_frequency_per_min | double precision | Hayır |
| network_logs | unique_dst_ports | integer | Hayır |
| network_logs | off_hours_activity | smallint | Hayır |
| network_logs | is_threat | smallint | Hayır |
| network_logs | attack_type | character varying(32) | Hayır |
| network_logs | dataset_version | character varying(16) | Hayır |
| network_logs | split_type | character varying(10) | Hayır |
| network_logs | created_at | timestamp with time zone | Hayır |
| threat_events | id | integer | Hayır |
| threat_events | source_ip | character varying(64) | Hayır |
| threat_events | destination_ip | character varying(64) | Hayır |
| threat_events | prediction_label | character varying(32) | Hayır |
| threat_events | is_threat | boolean | Hayır |
| threat_events | threat_probability | double precision | Hayır |
| threat_events | threat_probability_percent | double precision | Hayır |
| threat_events | risk_level | character varying(16) | Hayır |
| threat_events | model_type | character varying(32) | Evet |
| threat_events | explanation_method | character varying(16) | Hayır |
| threat_events | base_value | double precision | Evet |
| threat_events | input_features | json | Hayır |
| threat_events | feature_contributions | json | Hayır |
| threat_events | created_at | timestamp with time zone | Hayır |
| threat_events | model_run_id | integer | Evet |
| threat_events | source_log_id | integer | Evet |

## Veritabanı tasarımı ve normalizasyon

- **network_logs** bir satırda bir örneği, sekiz özelliği ve eğitim etiketlerini tutar. 14 sütun zorunludur. Altı büyüklük negatif olamaz. unusual_port_access, off_hours_activity ve is_threat yalnızca 0 veya 1 alır. split_type train veya test olmalıdır. Toplam 10 CHECK vardır.
- **model_runs** bir eğitimin algoritmasını, sürümünü, ölçümlerini ve zaman bilgisini 17 zorunlu sütunda saklar. İki CHECK, train_size ve test_size değerlerini pozitif tutar. confusion_matrix tek parça raporlandığı için JSONB'dir. Metrikler için 0–1 aralığı ve tek etkin model kuralı ayrı birer veritabanı kısıtı değildir.
- **threat_events** bir analiz sonucunu 16 sütunda tutar. 12 alan zorunludur. model_type, base_value, model_run_id ve source_log_id boş kalabilir. CHECK yoktur. İki FK, model_runs.id ve network_logs.id alanlarına bağlanır. ON DELETE SET NULL sayesinde üst kayıt silinirse olay korunur. Manuel giriş için kaynağın, eski V1 analizi için eğitim kimliğinin boş kalması anlamlıdır.
- Üç tablonun da PK'si tek tamsayı id alanıdır. Tek sütunlu anahtarda kısmi anahtar bağımlılığı yoktur. Model ölçümlerini her olaya kopyalamamak tekrarları azaltır. Veri kümesi sürümü modelle ilişkili bir açıklama alanıdır, eğitimde kullanılan her satırı tek tek bağlayan bir ilişki yoktur. Tam 3NF iddiasında bulunulmamalıdır. Örneğin oran ve yüzde, tahmin etiketi ve ikili karar birlikte saklanır. Kaynak girdisinin JSON kopyası geçmişte kullanılan değerleri korur. Katkı listesi JSON olarak saklandığından özellik bazında toplulaştırma, ayrı bir alt tabloya göre ek ayrıştırma gerektirir.
- Eğitim sorgusu sekiz sayısal sütun ve hedefi okur. Açıklama JSON'ları başka tabloda olduğu için eğitim sırasında çözümlenmeleri gerekmez. Q4 ise tüm olay satırını getirir. JSON ile ilişkisel alternatifler arasında ayrı bir hız deneyi yapılmadı.

## On altı indeksin işlevi

Tümü B-tree'dir. Aşağıdaki işlevler olası erişimleri anlatır. Ölçülen planlarda yalnızca bazıları seçildi.

| İndeks | Hangi işlemde işe yarayabilir? |
|---|---|
| network_logs_pkey | Örneği id ile bulur. Q1 için id sıralı okuma, Q5 için kaynak eşleştirmesi sağlar. |
| ix_network_logs_split_type | train/test ayrımı. Q2'de %20'lik test satırlarını buldu. |
| ix_network_logs_is_threat | Tek bir etiketi filtreler. Q3 bütün sınıfları saydığından kullanılmadı. |
| ix_network_logs_split_threat | Belirli bir küme ve etiketi birlikte filtreler. İlk sütun split_type olduğu için tekil indeksle kısmen örtüşür. |
| model_runs_pkey | Eğitim kimliğiyle Q6 ve olaydan modele JOIN. Tek satırdayken planlayıcı tarama seçti. |
| ix_model_runs_is_active | Etkin model seçimi. İki değerli sütunda düşük seçicilik olabilir. |
| ix_model_runs_trained_at | Zaman aralığı ve en son eğitimleri sıralama. |
| ix_model_runs_active_trained | Belirli aktiflik durumunda en güncel eğitim. is_active indeksiyle başlangıç sütunu ortaktır. |
| threat_events_pkey | Tekil olay detayı ve kimlik sırası. |
| ix_threat_events_source_ip | Kaynak IP'ye göre inceleme. Mevcut liste API'si bu filtreyi sunmuyor. |
| ix_threat_events_prediction_label | Tahmin filtresinde normal veya tehdit seçimi. |
| ix_threat_events_is_threat | İkili tehdidi filtreleme. Bütün satırları sayan koşullu özet bundan her zaman yararlanmaz. |
| ix_threat_events_risk_level | Q4 risk filtresi. Büyük deneyde kritik kayıtları buldu. |
| ix_threat_events_created_at | Son olayları zaman sırasıyla alma. Aynı zamanlı satırlar için id sırası ayrıca gerekebilir. |
| ix_threat_events_model_run_id | Bir eğitimin ürettiği olayları ve üst kayıt silinirse bağlı satırları bulma. |
| ix_threat_events_source_log_id | Bir ağ örneğinden doğan olayları ve üst kayıt silinirse bağlı satırları bulma. |

**Adaylar.** Tam kopya indeks yoktur. split_type ve is_active tekil indeksleri bileşiklerin ilk sütunlarıyla örtüşür. Q2 tekil split_type kullandığı için otomatik olarak gereksiz kabul edilmemelidir. prediction_label ile is_threat aynı kararı kodlasa da sorgular farklı sütunları kullanır. Kaynak IP ve eğitim zamanı indekslerinin uygulama yükü ayrıca incelenebilir. Tek satırlık model_runs tablosundan kalıcı silme kararı çıkarılamaz. İndekslerin depolama ve yazma maliyeti bu deneyde ölçülmedi. Ana sistemde hiçbiri silinmedi.

## Planları nasıl okumalı?

- **Sequential Scan / Seq Scan** tablo satırlarını sırayla inceler. Q3 için bütün V2 satırları gereklidir. Küçük Q4 ve Q6 tablolarında da bu yol seçildi.
- **Index Scan** indeksin verdiği sırayla veya seçtiği adreslerle satırlara gider. Q1 satırların %80'ini döndürmesine rağmen id sıralaması sayesinde birincil anahtar üzerinden okundu. Ayrı bir sıralama gereksinimi ortadan kalktı.
- **Bitmap Index Scan** önce eşleşen adresleri bir bitmap içinde işaretler. Ardından Bitmap Heap Scan ilgili tablo sayfalarını topluca okur. Q2'nin test alt kümesinde görüldü.
- **Q5** temel veride üç eski olayın ilişkileri boş olduğundan indeksli planın düşük süresi genellenemez. 30.000 bağlı olayda iki koşulda da sıralı tarama görüldü. Çok sayıda satır birleştirildiğinde toplu okumak daha uygun olabilir.
- **Q4** büyük kopyada risk indeksiyle 5,2140 ms'den 0,1705 ms'ye indi. Üç satırlı tabloda iki koşul da aynı sayfayı taradı. **Q6** tek satırda kaldığı için bir ölçeklenebilirlik kanıtı oluşturmaz.

## Yeniden üretim

Benchmark kodu yalnızca özel Docker ağında ct21a-postgres adlı geçici sunucuda bench isimli geri yüklenmiş kopyayı hedefler. Oturum parolası PGPASSWORD ile çalışma anında sağlanır. Diğer sunuculara veya ana veritabanına yönlendirmeyin. queries.sql ve benchmark.py aynı yazılabilir klasörde olmalıdır. Uygulamanın Python ortamında python benchmark.py, ardından python charts.py çalıştırılır. Girdi kopyasında 5.000 ağ satırı, 3 eski analiz ve 1 eğitim kaydı varsayılmıştır. Büyük örnekler sadece transaction içinde oluşturulur. Ham ölçümlerde block 0 ve 3 indekssiz, 1 ve 2 indekslidir.
