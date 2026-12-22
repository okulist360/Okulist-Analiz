# Okulist Analiz

Okulların e-Fatura / e-Arşiv XML dosyalarını ve Muhtasar ve Prim Hizmet Beyannamesi XML'ini okuyup gider, satış ve personel
analizi yapan; Kayıt Ücreti Planlama ile hazırlanan bütçeyi yıl boyunca gerçekleşenle karşılaştıran program.
Program tamamen kullanıcının bilgisayarında çalışır; veriler internete gönderilmez.

Tüm hakları Dijital Eğitim'e aittir. Kullanım koşulları: [LICENSE](LICENSE) (Okulist Analiz Kullanım Lisansı).
Çoğaltma, dağıtma ve çatallama yazılı izne bağlıdır; ayrıntı LICENSE.
Üçüncü kişi bileşenleri: [program/LISANSLAR.txt](program/LISANSLAR.txt).

## Kolay kurulum (önerilen)

Python kurmanız gerekmez: sağdaki **Releases** bölümünden `Okulist_Analiz_Paket.zip` dosyasını indirin, bir klasöre açın ve `Okulist\Başlat.bat` dosyasına çift tıklayın. Windows ilk açılışta uyarı verirse “Ek bilgi › Yine de çalıştır” deyin.

Aşağıdaki adımlar kaynak koddan çalıştırmak içindir.

## Çalıştırma (Windows 10 / 11)

1. Python 3.12 kurun.
2. `program` klasöründeki `Baslat.bat` dosyasına çift tıklayın: ilk açılışta sanal ortam kurulur
   (`requirements_kilit.txt`), sonra program kendi penceresinde açılır.
3. İlk açılışta lisans koşullarını kabul edip bir giriş şifresi belirlersiniz.

Kullanım kılavuzu: [program/OKUBENİ.txt](program/OKUBENİ.txt).

Anlatım videoları: https://okulist360.github.io/Okulist-Analiz/

## Derleme ve testler

```
program\.venv\Scripts\python.exe derle.py
```

Kayıt Ücreti Planlama arayüz testleri için Node.js ve bir kez `cd planlama\tests ; npm install` gerekir.

## Bu kopyada olmayanlar

Bu kopya yalnız **Okulist Analiz**'dir. Aşağıdaki ürünlerin bölümleri bu kopyada yoktur; ayrı lisansla sunulur.

- **Okulist Kayıt:** Okulist Analiz + öğrenci kaydı, sözleşme, ödeme planı ve tahsilat.
- **Okulist Kampüs:** Kayıt paketi + ders programı ve öğretmen takibi, ürün stok ve satış, yemekhane.
- **Okulist Tam:** Kampüs paketi + muhasebe (kasa ve banka, cari hesaplar, çek / senet, gider belgeleri, mizan ve defterler, ay kapanışı).
