# Okulist Analiz

Okulların e-Fatura / e-Arşiv XML dosyalarını ve Muhtasar ve Prim Hizmet Beyannamesi XML'ini okuyup gider, satış ve personel
analizi yapan; Kayıt Ücreti Planlama ile hazırlanan bütçeyi yıl boyunca gerçekleşenle karşılaştıran program.
Program tamamen kullanıcının bilgisayarında çalışır; veriler internete gönderilmez.

Tüm hakları Dijital Eğitim'e aittir. Kullanım koşulları: [LICENSE](LICENSE) (Okulist Analiz Kullanım Lisansı).
Çoğaltma, dağıtma ve çatallama yazılı izne bağlıdır; ayrıntı LICENSE.
Üçüncü kişi bileşenleri: [program/LISANSLAR.txt](program/LISANSLAR.txt).

## Çalıştırma (Windows 10 / 11)

1. Python 3.12 kurun.
2. `program` klasöründeki `Baslat.bat` dosyasına çift tıklayın: ilk açılışta sanal ortam kurulur
   (`requirements_kilit.txt`), sonra program kendi penceresinde açılır.
3. İlk açılışta lisans koşullarını kabul edip bir giriş şifresi belirlersiniz.

Kullanım kılavuzu: [program/OKUBENİ.txt](program/OKUBENİ.txt).

## Derleme ve testler

```
program\.venv\Scripts\python.exe derle.py
```

Kayıt Ücreti Planlama arayüz testleri için Node.js ve bir kez `cd planlama\tests ; npm install` gerekir.

## Bu kopyada olmayanlar

Okulist Kayıt, Kampüs ve Tam ürünlerinin bölümleri (öğrenci kaydı, ön muhasebe, ders programı, ürün satışı, yemekhane, muhasebe)
bu kopyada yoktur; ayrı lisansla sunulur.
