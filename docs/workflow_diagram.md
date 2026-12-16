# CyberTrace • Uçtan uca veri akışı

15 Aralık 2026 · Aşama 3.1 · [Tüm biçimler ve soru-cevap notları](diagrams/README.md) · [Birleşik PDF](diagrams/CyberTrace-diyagramlar.pdf)

Sistem tek makinede çalışır. Eğitim sırasında PostgreSQL’den alınan satırlardan Random Forest V2 oluşturulur ve performans sonuçları model_runs tablosuna yazılır. Kullanıcı analizi sırasında hazır model kullanılır ve sonuç threat_events tablosuna kaydedilir. İki süreçte de veri akışı çift yönlüdür.

## Doğrulama kapsamı

Canlı PostgreSQL public şemasındaki 47 sütun ve 16 indeks [şema kaydıyla](sql_performance/schema.json) eşleşti. split_type kısıtında metin dönüşümünün SQL gösterimi farklı, izin verilen değerler aynıydı. Üç Docker servisi sağlıklıydı. 5.000 ağ satırı, bir etkin V2 eğitimi ve üç eski analiz gözlendi. Eski kayıtların iki ilişki alanı da boştur. Şekil 05 yeni bir istek için beklenen akışı gösterir. Bu aşamada yeni analiz eklenmedi.

Portlar Compose ile çalışan konteynerlerden, API yolları ise Flask rotalarıyla canlı Swagger belgesinden kontrol edildi. [On uç nokta ve oturum kullanımı](postman/README.md). Proje açıklamasının ilk iki sayfasındaki iki yönlü akış, tablo tasarımı, bileşen, protokol ve tek makine bilgileri aşağıda ayrılmıştır. Üçüncü sayfada istenen mimari dosyalar diagrams klasöründedir.

## 1. PostgreSQL ilişkisel veri modeli

[Açıklama ve mülakat soruları](diagrams/01-er.md) · [Mermaid](diagrams/01-er.mmd) · [PDF](diagrams/01-er.pdf)

![PostgreSQL ilişkisel veri modeli](diagrams/01-er.svg)

## 2. Tek makinede sistem mimarisi

[Açıklama ve mülakat soruları](diagrams/02-mimari.md) · [Mermaid](diagrams/02-mimari.mmd) · [PDF](diagrams/02-mimari.pdf)

![Tek makinede sistem mimarisi](diagrams/02-mimari.svg)

## 3. Modelin eğitim ve hazırlık süreci

[Açıklama ve mülakat soruları](diagrams/03-egitim.md) · [Mermaid](diagrams/03-egitim.mmd) · [PDF](diagrams/03-egitim.pdf)

![Modelin eğitim ve hazırlık süreci](diagrams/03-egitim.svg)

## 4. Kullanıcı analizi ve karar noktaları

[Açıklama ve mülakat soruları](diagrams/04-analiz.md) · [Mermaid](diagrams/04-analiz.mmd) · [PDF](diagrams/04-analiz.pdf)

![Kullanıcı analizi ve karar noktaları](diagrams/04-analiz.svg)

## 5. PostgreSQL kaydından analiz sırası

[Açıklama ve mülakat soruları](diagrams/05-sira.md) · [Mermaid](diagrams/05-sira.mmd) · [PDF](diagrams/05-sira.pdf)

![PostgreSQL kaydından analiz sırası](diagrams/05-sira.svg)
