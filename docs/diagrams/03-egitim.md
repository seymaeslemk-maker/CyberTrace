# Şekil 3 • Modelin eğitim ve hazırlık süreci

[Mermaid](03-egitim.mmd) · [SVG](03-egitim.svg) · [PNG](03-egitim.png) · [PDF](03-egitim.pdf)

![Modelin eğitim ve hazırlık süreci](03-egitim.svg)

## Amaç ve bileşenler

Bu şekil V2 seçiliyken backend başlangıcını, PostgreSQL eğitim kaynağını, Random Forest ve kalıcı çıktıları açıklar. Başlangıç betiği Gunicorn'dan önce çalışır. Kullanıcı tahmini sırasında bu betik çağrılmaz.

## Veri akışı

1. PostgreSQL sağlıklı olduğunda uygulama şemayı hazırlayıp eski ilişkileri denetler.
2. Sentetik üretici örnekleri tohum 42 ile oluşturur. Sekiz özellikte bire bir aynı satırlar ayrımdan önce ayıklanır. Gerçek sınıf oranını koruyan %80 eğitim ve %20 test ayrımı uygulanır. Gerçek ağ trafiği kullanılmamıştır.
3. V2 aktarımı veritabanındaki sürümle karşılaştırılır. Eksik satırlar tek işlemde eklenir. Uyuşmazlıkta aktarım durur. Her açılışta yapılan bu denetim, model eğitiminden farklıdır.
4. V2 dosyası, metadata ve kayıt birlikte yoksa ilk eğitim yapılır. Var olan geçerli model tekrar kullanılır. Eksik veya çelişkili dosya ve kayıtlar üzerine yazılmaz.
5. [Eğitim ve test sorguları](../sql_performance/queries.sql) aynı sekiz özelliği ve is_threat hedefini network_logs tablosundan okur. Her iki sorgu dataset_version = 'v2' filtresini kullanır. split_type sırasıyla train ve test olur.
6. Sayısal değerler, ikili göstergeler ve iki kümenin kesişimi kontrol edilir. Hedef ayrı tutulur. Kimlik, saldırı türü, sürüm ve ayrım alanları özellik matrisine girmez.
7. 200 ağaçlı Random Forest 4.000 satırla eğitilir. 1.000 ayrı test satırıyla hata matrisi ve performans ölçümleri hesaplanır. LIME referansı eğitimden seçilen 200 satırdır.
8. Model paketi ve ilk metadata model_data hacmine yazılır. model_runs tablosuna ölçümler kaydedilir. Dönen eğitim kimliği ve SHA-256 özeti metadataya eklenir. Dosya sistemi ile SQL kaydı tek bir ortak transaction değildir. Bu nedenle açılışta tutarlılık kontrolü önemlidir.
9. V1 bulunmuyorsa karşılaştırma ve geri dönüş için bir kez hazırlanır. V2 çıktıları dosya ve veritabanı arasında doğrulanır. İki model ortak test kümesinde değerlendirilir. Başarılı doğrulamadan sonra etkinlik kaydedilir ve Gunicorn başlar.

## Mülakat soruları

**Model veriyi CSV'den mi okuyor?** V2, PostgreSQL'den iki SELECT sorgusuyla okur. Sentetik verinin önce veritabanına yazılması ve oradan tekrar alınması iki yönlü akışın ilk bölümüdür.

**Test verisi neden ayrı?** Öğrenmede görülmeyen örneklerde ölçüm yapabilmek için. Bire bir aynı satır olmaması bütün gerçek dünya genelleme sorunlarını çözmez.

**Başarı oranı neyi anlatır?** V2 bu sentetik testte 1.000 örneğin 947'sini doğru sınıflandırmıştır. 33 yanlış alarm ve 20 kaçırılan tehdit vardır. Gerçek ağlar için aynı başarı garanti edilemez.

[Başlangıç](../../backend/app/bootstrap.py) · [Model seçimi](../../backend/app/services/runtime.py) · [SQL aktarımı](../../ml_model/src/db_pipeline.py) · [Eğitim](../../ml_model/src/train.py) · [Ölçümler](../v2/README.md)
