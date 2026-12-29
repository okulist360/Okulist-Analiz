# Okulist

Okulların e-Fatura / e-Arşiv XML dosyalarını ve Muhtasar ve Prim Hizmet Beyannamesi XML'ini okuyup gider, satış ve personel
analizi yapan; Kayıt Ücreti Planlama ile hazırlanan bütçeyi yıl boyunca gerçekleşenle karşılaştıran; öğrenci kaydı, sözleşme,
tahsilat, ders programı, ürün satışı ve yemekhane bölümleri olan program.
Program tamamen kullanıcının bilgisayarında çalışır; veriler internete gönderilmez.

Tüm hakları Dijital Eğitim'e aittir. Kullanım koşulları: [LICENSE](LICENSE) (Okulist Analiz, Okulist Kayıt ve Okulist Kampüs).
Çoğaltma, dağıtma ve çatallama yazılı izne bağlıdır; Okulist Kayıt ve Okulist Kampüs bölümleri yalnız geçerli ürün anahtarıyla kullanılır. Ayrıntı LICENSE.
Üçüncü kişi bileşenleri: [program/LISANSLAR.txt](program/LISANSLAR.txt).

## Kolay kurulum (önerilen)

Python kurmanız gerekmez: sağdaki **Releases** bölümünden `Okulist_Kurulum_V….zip` dosyasını indirin. İndirdiğiniz zip dosyasını açmadan önce dosyaya sağ tıklayıp Özellikler'den “Engellemeyi kaldır” kutusunu işaretleyin, Tamam'a basın; sonra klasöre çıkarın. (Kutu görünmüyorsa bu adımı atlayın.) Çıkan `Okulist\Başlat.bat` dosyasına çift tıklayın. Windows ilk açılışta uyarı verirse “Ek bilgi › Yine de çalıştır” deyin.

Aynı paket şu üç düzeyi taşır; hangi bölümlerin açılacağını kuruma verilen modül anahtarı belirler:

- **Okulist Analiz** (anahtar gerekmez): harcama analizi ve bütçe takibi (e-fatura / e-Arşiv okuma, gider grupları, bütçe – gerçekleşen) ve Kayıt Ücreti Planlama.
- **Okulist Kayıt** (modül anahtarıyla): Okulist Analiz + öğrenci kaydı, sözleşme, ödeme planı ve tahsilat.
- **Okulist Kampüs** (modül anahtarıyla): Kayıt paketi + ders programı ve öğretmen takibi, ürün stok ve satış, yemekhane.

Kurulu programı güncellemek için `Okulist_Guncelleme_V….zip` dosyasını indirip Ayarlar › Program güncelleme'den kurun; verileriniz ve ayarlarınız korunur.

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

Muhasebe bölümleri bu kopyada yoktur; Okulist Tam paketiyle ayrıca verilir.

- **Okulist Tam:** Kampüs paketi + muhasebe (kasa ve banka, cari hesaplar, çek / senet, gider belgeleri, mizan ve defterler, ay kapanışı).
