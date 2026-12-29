# Tüm hakları Dijital Eğitim'e aittir.
def ekle(_e):
    _e("Programa nasıl giriş yapılır, çıkıştan sonra ne olur?",
       "Kullanıcı adınızı ve şifrenizi yazıp **Giriş**'e basın. Çıkış yapınca ya da bir süre işlem yapmayınca oturum kapanır.\n\n"
       "Programın kurulu olduğu bilgisayarda oturum kapalıyken **Okulist Analiz** şifresiz ve yalnız görüntüleme olarak açılır; "
       "sol menüdeki **Kullanıcı adıyla giriş** düğmesiyle giriş ekranına dönersiniz. Ağdan ve telefondan bağlananlar her zaman şifreyle girer.",
       kelimeler="oturum login cikis kapandi kilitlendi sifresiz analiz donmuyor", sira=0)
    _e("Şifremi unuttum ya da değiştirmek istiyorum",
       "- **Kendi şifrenizi değiştirmek:** Kayıt ayarları › Şifremi değiştir (Kayıt, Destek ve benzeri rollerde menüde doğrudan “Şifremi değiştir”); Yönetici ve Muhasebe ayrıca Ayarlar › Şifre ve yedek'ten.\n- **Unutulan şifre:** Yönetici, Ayarlar › Kullanıcılar ve roller'den şifrenizi sıfırlar.\n"
       "- **Yönetici kendi şifresini unuttuysa:** programın kurulu olduğu bilgisayarda `veri` klasörüne `yonetici_sifre_sifirla.txt` adlı boş bir dosya koyup "
       "programı o bilgisayarda açın; giriş ekranı geçici şifre gösterir.\n- Aynı kullanıcı adıyla art arda 5 yanlış denemede o ad o bilgisayarda 5 dakika bekler; başka görevliler etkilenmez.", "kayit_ayar", kelimeler="parola sifre sifirlama unuttum degistir | sifremi unuttum | sifre degistirme", sira=1)
    _e("Yeni kullanıcı nasıl eklenir, roller ne işe yarar?",
       "Ayarlar › **Kullanıcılar ve roller** (Yönetici); rol seçince yanında o rolün yapabildikleri görünür. Roller:\n- **Ön kayıt / Kayıt:** öğrenci, sözleşme, tahsilat.\n- **Muhasebe:** ayrıca kasa, banka, cari, "
       "onay, aktarımlar, stok.\n- **Yönetici:** ayrıca kullanıcılar, ayarlar, ücretler.\n- **İzleyici:** yalnız görür.\n- **Müdür yardımcısı:** yalnız ders programı, "
       "ikame, puantaj.\n- **Destek hizmetleri:** yalnız ürün teslimi.\n\nKullanıcıyı belirli şubelerle sınırlamak da aynı sekmededir.",
       "ayarlar", "yonetim", "kullanici rol yetki sube sinirla hesap ekle mudur yardimcisi destek | kullanici ekleme | kullanici acma", sira=2)
    _e("Telefondan nasıl kullanılır?",
       "Telefon okulun Wi-Fi ağındayken sunucu adresini tarayıcıya yazın (adres, sunucu penceresinde yazar). **Telefon görünümü** kendiliğinden açılır: "
       "ana sayfada işleriniz büyük düğmelerle gelir, ürün adetleri + / − ile girilir, boş dersler kart olarak görünür. Ders programı hazırlama, puantaj, "
       "yeni kayıt ve raporlar için bilgisayar kullanın.", kelimeler="mobil telefon tablet wifi adres baglanmak | telefondan baglanamiyorum | cep telefonu", sira=4)
    _e("Aynı anda kaç kişi kullanabilir, nasıl bir bilgisayar gerekir?",
       "Program aynı anda **30 kişiyle** sınandı. Kurulu olduğu bilgisayar (sunucu) kullanım boyunca açık durmalı, uyku kipine geçmemeli ve ofis ağına tercihen kabloyla bağlı "
       "olmalıdır; diski SSD ve BitLocker'lı olmalı, aynı anda ağır başka programlar çalıştırılmamalıdır. Bağlanan bilgisayar ve telefonlarda yalnız tarayıcı yeterlidir.",
       kelimeler="kac kisi kullanici ayni anda es zamanli sunucu bilgisayar ozellik oneri hiz yavas | kac kisi kullanabilir | 30 kisi", sira=3.91)
    _e("Başka bilgisayardan nasıl girilir?",
       "1. Programın kurulu olduğu bilgisayarda **Sunucu Başlat (ağdan kullanım)** kısayoluna çift tıklayın; açılan küçük pencerede adres yazar.\n"
       "2. Aynı pencerede **İstemci kurulumunu hazırla**'ya basın; oluşan `Istemci_Kurulum` klasörünü öbür bilgisayara kopyalayıp içindeki kurulum dosyasını çalıştırın. Masaüstüne "
       "kısayol konur, o bilgisayara program ve veri kopyalanmaz.\n3. Kısayoldan kullanıcı adınız ve şifrenizle girin.\n\nYalnız okulun kendi ağında çalışır; internete açılmaz. "
       "Ayrıntı: OKUBENİ › Birden çok bilgisayardan kullanım.",
       kelimeler="ag agdan baska bilgisayar ikinci bilgisayar sunucu istemci baglan adres kurulum | baska bilgisayardan | agdan kullanim | ikinci bilgisayar", sira=3.92)
    _e("Excel ya da CSV dosyasından toplu veri nasıl aktarılır?",
       "Ürün kartları, öğretmenler, dersler, sınıflar, derslikler, ders atamaları ve ilan edilen ücretler tablolarının üstünde **Excel / CSV dosyasından içe aktar** "
       "bölümü vardır:\n1. **Şablonu indir** ile şablonu alın, sütun başlıklarını değiştirmeden doldurun.\n2. Dosyayı seçin, ön izlemeyi görün, **İçe aktar**'a basın.\n\n"
       "Yeni kayıtlar eklenir, aynı adlı kayıt güncellenir; dosyada olmayan kayıt silinmez. Bir satır hatalıysa hiçbir satır yazılmaz. "
       "Geçmiş öğrenci ve sözleşme kayıtları Öğrenci ve sözleşme › **Diğer › İçe aktarma** bölümünden alınır.", kelimeler="toplu yukleme ice aktarma sablon excel csv import liste | toplu yukleme", sira=6)
    _e("Yedek nasıl alınır, nereye alınır?",
       "Program her gün kendiliğinden yedek alır. Yedek klasörünü **bu bilgisayara takılı, BitLocker'lı ikinci bir diske ya da harici diske** yönlendirin: Kayıt ayarları › İşlem günlüğü ve yedek "
       "(ağ klasörü seçilemez; program ağ klasörüne yedek yazmaz). "
       "Aynı diskteki yedek, disk arızasında veriyle birlikte kaybolur. Yılda bir kez yedeği başka bilgisayarda açıp denemeniz önerilir (OKUBENİ › Yedekten dönme tatbikatı).",
       "kayit_ayar", "yonetim", "yedekleme geri yukleme backup kayboldu | yedek alma | yedekleme", sira=7)
    _e("Yedekte giriş şifresi ve sunucu sertifikası var mı?",
       "Hayır. Giriş şifresinin özeti günlük analiz yedeğine ve güncelleme öncesi veri kopyasına yazılmaz; böyle bir kopya geri konursa program "
       "açılışta yeni bir giriş şifresi belirlemenizi ister. Ağdan kullanım sertifikasının gizli anahtarı da yedek klasörüne kopyalanmaz; yedekten dönen "
       "bilgisayarda program yeni sertifika üretir ve diğer bilgisayarlarda sertifika bir kez yeniden kurulur (Istemci_Kurulum).",
       "kayit_ayar", "yonetim", "yedek sifre sertifika anahtar geri yukleme", sira=9)
    _e("Velilere verilecek ücret listesi nasıl alınır?",
       "**Kayıt ayarları › Ücretler**'de şube ve dönemi seçin; ücretler kaydedildikten sonra **Veli ücret listesi** bölümünü açın. Liste "
       "sınıf sınıf, kalem kalem ve toplam olarak yıllık, KDV dahil ilan ücretlerini yazar; isteğe bağlı kalemler (*) ile işaretlidir. "
       "Altında seçtiğiniz indirimler yer alır: varsayılan olarak yalnız herkese açık olanlar (“Diğer” türündeki erken kayıt gibi); kardeş, "
       "personel çocuğu, başarı indirimleri eklenmez ama isterseniz seçebilirsiniz. Ödeme / taksit bilgisi listede yoktur. Word olarak ya da "
       "yazdırılacak sayfa olarak indirilir; kurum logosu yüklüyse başta çıkar.",
       "kayit_ayar", "yonetim", "veli ucret listesi fiyat listesi ilan ucreti yazdir word indirim erken kayit", sira=14)
    _e("Planlamadaki norm kadro açığı ders programıyla nasıl karşılaştırılır?",
       "**Puantaj ve ders saatleri › Kadro ve bordro karşılaştırması**'nda norm kadro tablosunun altında tek satır: Kayıt Ücreti planındaki "
       "açık / fazla haftalık ders saati (ve eksik kişi) ile bugünkü ders programına göre açık / fazla saat. Plan, şubenin bütçe birimine "
       "(Kayıt ayarları › Kurum) yüklenmiş planıdır; plan yoksa satır görünmez. Eski plan dosyalarında saat bilgisi yoktur, planı "
       "planlamadan yeniden indirip yükleyin. Kişi düzeyinde karşılaştırma yapılmaz.",
       "egpt", "egitim_gor", "norm kadro acik fazla saat plan ders programi ogretmen ihtiyaci", sira=16)
    _e("Deneme için girdiğim öğrenci, sözleşme ve carileri nasıl silerim?",
       "Program kayıtları silmez, iptal eder (muhasebe kuralı). Gerçek kullanıma geçmeden önce deneme kayıtlarını toplu temizlemek için Yönetici "
       "(bütün şubeleri gören) **Kayıt ayarları › İşlem günlüğü ve yedek › Deneme verilerini temizle** bölümünü kullanır. Silinenler: öğrenci, "
       "veli, sözleşme, taksit, tahsilat, kasa / banka / cari hareketleri, cari kartları, çek / senet, gider belgeleri, ürün satışları ve stok "
       "hareketleri, açılış fişi, görüşmeler (aday ve ödeme), kayıt yenileme durumları, servis atamaları ve güzergâh maliyetleri, sınıf listeleri ve yoklama, KVKK başvuruları. Kalanlar: şirket, şube, kasa / banka hesapları, ücretler, indirim kalemleri, sözleşme metni, hesap planı, ürün "
       "kartları, kullanıcılar, ayarlar, ders programı ve yemekhane verisi, kredi ve leasing kartları, servis güzergâhları, satın alma talepleri, "
       "zimmetler, işlem günlüğü. “Ödendi” işaretli kredi taksitleri yeniden bekler, gider belgesiyle kapanmış talep yeniden siparişte görünür, "
       "zimmetin silinen belgeye ve personel kartına bağı kalkar. Hiç ay kapatılmışsa ya da Luca / e-fatura aktarımı "
       "yapılmışsa temizleme yapılmaz. Önce o anki veri ayrı bir dosya olarak saklanır; onay için kutuya “DENEME VERİLERİNİ SİL” yazılır.",
       "kayit_ayar", "yonetim", "deneme veri temizle sil ogrenci sozlesme cari kart silinmiyor test kayit sifirla baslangic", sira=20)

    _e("Yeni öğrenci kaydı ve sözleşme nasıl yapılır?",
       "Öğrenci ve sözleşme › **Yeni kayıt** dört adımdır; üstteki adım düğmeleriyle ya da alttaki **Geri / İleri** ile geçilir, girdikleriniz kaybolmaz:\n"
       "1. **Öğrenci:** şube, yıl ve sınıfı seçin; öğrenciyi arayın, yoksa bilgilerini yazın.\n2. **Veli:** veliyi arayın, yoksa bilgilerini yazın.\n"
       "3. **Ücret ve indirim:** ilan edilen ücret kendiliğinden gelir; indirimi listeden seçin.\n"
       "4. **Ödeme planı:** peşinat ve taksit sayısını yazın ya da **Tamamı peşin**i işaretleyin; **Kaydet ve onayla**, sözleşmeyi yazdırıp imzalatın; açık rıza sayfasını da imzalatın.\n\n"
       "* işaretli alanlar zorunludur. Eksik bıraktığınız adımın başlığında ⚠ çıkar, eksikler üstte listelenir; hatanın yanındaki düğme ilgili adımı açar.\n\n"
       "Sınırı aşan indirim ya da farklı ücret Muhasebe / Yönetici onayına gider.", "kayit", "kayit_yaz", "yeni kayit sozlesme ogrenci veli taksit pesinat | yeni kayit | ogrenci kaydetme | kayit yapma", sira=37)
    _e("Tahsilat nasıl girilir, makbuz nasıl yazdırılır?",
       "**Tahsilat** › Tahsilat gir: öğrenciyi seçin, tutarı, tarihi, ödeme aracını ve paranın girdiği hesabı seçip **Tahsilatı kaydet**'e basın. "
       "Makbuz ön izlemesi açılır; yazdırın. Makbuzun nasıl görüneceğine kaydetmeden önce **Makbuzun ön izlemesi** bölümünden bakabilirsiniz "
       "(makbuz numarası kayıtta verilir). Tutar, vadesi en eski taksitten başlayarak dağıtılır.", "tahsilat", "tahsilat_yaz", "tahsilat odeme makbuz taksit nakit havale kart | para tahsil gir | makbuz yazdir | tahsilat girme | odeme aldim | para aldim | taksit odedi", sira=38)
    _e("Nakit tahsilatı iptal edemiyorum: “Kasa eksiye düşer” diyor. Ne yapmalıyım?",
       "Kasa hiçbir gün sonunda eksiye düşemez. İptal etmek istediğiniz nakit tahsilatın parası kasadan **harcanmış ya da bankaya yatırılmışsa** "
       "(gider, virman, iade), tahsilat iptal edilince kasada olmayan para çıkmış görünür; program bu yüzden iptali durdurur ve iletide hangi gün "
       "ne kadar açık oluşacağını yazar.\n\n"
       "Yapılacaklar, duruma göre:\n"
       "- **Para gerçekten kasaya hiç girmediyse** (tahsilat yanlış girildi) ama kasadan çıkış da yanlış girildiyse: önce o yanlış çıkışı "
       "(gider / virman) iptal edin, sonra tahsilatı.\n"
       "- **Çıkış doğruysa** kasada başka bir giriş eksik demektir: eksik girişi (başka bir tahsilat, bankadan kasaya virman, kasa açılışı) "
       "kendi tarihiyle kaydedin; kasa o günlerde artıya geçince tahsilat iptal edilir.\n"
       "Aynı kural POS hesabı için de geçerlidir: POS'ta olmayan tutar bankaya geçirilemez.",
       "tahsilat", "onay", "kasa eksiye duser eksi acik iptal edilemiyor nakit tahsilat iptal olmuyor kasada olmayan para", sira=39)
    _e("Yanlış girilen tahsilat ya da sözleşme nasıl düzeltilir?",
       "Silme yoktur; **iptal** vardır ve Muhasebe / Yönetici yapar. Tahsilat: Tahsilat › Tahsilat listesi'nden satırı seçip iptal edin (neden yazılır). "
       "Sözleşme: sözleşmenin ayrıntısından iptal ya da ayrılış işlemi. Kayıt görevlisiyseniz makbuz numarasıyla muhasebeye bildirin.",
       "tahsilat", "gor", "yanlis hata iptal silme duzeltme geri al | yanlis tutar | yanlis tahsilat | sozlesme iptal | makbuz iptal", sira=44)
    _e("İptal edilen makbuzu nerede görürüm?",
       "**Tahsilat › Tahsilat listesi** sekmesinde **İptal edilen makbuzlar** bölümünde: makbuz numarası, tarihi, tutarı, giren, iptal eden, iptal zamanı ve nedeni. "
       "İptal edilen makbuz toplamlara girmez, numarası yeniden kullanılmaz.",
       "tahsilat", "tutar_gor", "iptal makbuz silinen makbuz eksik numara atlayan | iptal makbuz | iptal edilen makbuz", sira=44.91)
    _e("İndirim türü nedir, nerede seçilir?",
       "Her indirimin “Burslu öğrencide nasıl sayılır?” sorusuna verdiğiniz yanıttır: **erken kayıt**, **sadakat** ya da **diğer**. Erken kayıt ve sadakat indirimi bursla birlikte "
       "uygulanmaz, büyük olan uygulanır; “diğer” her zaman uygulanır. **Kayıt ayarları › İndirimler** sekmesinde seçilir (Yönetici). Seçilmemişse burslu sözleşme taslak olarak bekler; "
       "Yönetici bütün indirimleri tek ekranda seçince tutarlar kendiliğinden hesaplanır. Burssuz öğrencide seçim tutarı değiştirmez.",
       "kayit_ayar", "gor", "indirim turu cesidi erken kayit sadakat diger burslu | indirim turu", sira=44.92)
    _e("Burslu öğrencide indirimler nasıl hesaplanır?",
       "Burs, liste fiyatı üzerinden toplam indirimdir. Öğrencinin erken kayıt ya da sadakat indirimi de varsa ikisi birlikte uygulanmaz, **büyük olan** uygulanır. Örnek: ilan 100.000 TL, "
       "burs %25, erken kayıt %10: burs büyüktür, 25.000 TL düşer; erken kayıt ayrıca uygulanmaz. Türü “diğer” olan indirim (ör. kardeş) ayrıca uygulanır. "
       "Sözleşmenin ödeme planı ekinde bursun oranı, tutarı ve uygulanmayan indirim yazar. Kayıtlı sözleşme kendi hesabıyla kalır. Burs %100'e kadar girilir; burs dahil toplam indirim %50'yi (Parametreler'deki sınır) aşarsa sözleşme Muhasebe ya da Yönetici onayına gider. Örnek: burs %40 ve kardeş %20 birlikte %52 eder, onay ister.",
       "kayit", "gor", "burs indirim birlikte erken kayit sadakat buyuk olan yuzde | burslu ogrenci indirim | burs indirim", sira=44.93)
    _e("İlan edilen ücretler ve indirimler nereden tanımlanır?",
       "Kayıt ayarları › **Ücretler** (şube, dönem ve sınıf bazında; Excel'den de aktarılabilir) ve Kayıt ayarları › **İndirimler** (Yönetici). "
       "Kayıt ekranında indirim listeden seçilir, oran elle yazılmaz. İndirim tanımındaki **Burslu öğrencide nasıl sayılır?** kutusunda erken kayıt / dönem, "
       "sadakat / yenileme ya da diğer seçilir: burslu öğrencide erken kayıt ve sadakat indirimi ayrıca uygulanmaz, büyük olan uygulanır. "
       "Tür sonradan da düzeltilebilir; yeni sözleşmelerde geçerli olur, yürürlükteki sözleşmeler değişmez.", "kayit_ayar", "yonetim", "ucret ilan fiyat indirim burs kardes tanimla | fiyat gir | ucret gir | indirim tanimla | fiyatlari girme", sira=45)
    _e("Öğrenci ayrılırsa ne yapılır?",
       "Sözleşmenin ayrıntısında **Kayıt silme / ayrılış** sekmesi: ayrılış tarihini girin; program hak edilen ücreti ve iade / borç tutarını hesaplar, ayrılış pusulasını üretir. "
       "Öğretim yılı tarihleri Kayıt ayarları'nda girilmiş olmalıdır.\n\n"
       "Hesap (sözleşme özel hususlar md. 12): yüzde on kesinti yalnız eğitim ücretine uygulanır; yemek, etüt, servis gibi hizmetlerde "
       "yararlanılan günlerin bedeli kurumda kalır. **Kitap-kırtasiye** ürünleri veliye teslim edildiyse ekrandaki “ürünler veliye teslim edildi” "
       "kutusunu işaretleyin: bedeli iade edilmez; teslim edilmediyse kutuyu boş bırakın: bedelin tamamı iade edilir.", "kayit", "onay",
       "ayrilis nakil iade kayit silme ayrildi kitap kirtasiye teslim | okuldan ayrildi | ogrenci ayrildi | kayit sildirme", sira=46)
    _e("Öğrenci başka şubeye geçerse (nakil) raporlar nasıl görünür?",
       "Nakil, sözleşmede **Sözleşmeyi değiştir** ile şube değiştirilip Muhasebe ya da Yönetici onaylayınca yapılır; sözleşme numarası "
       "aynı kalır. Nakil **onaylandığı gün** geçerlidir (onay ekranında tarih yazar).\n\n"
       "Şube raporlarında (ana sayfa, Tahsilat › Rapor, İndirim maliyeti, Bütçe – Gerçekleşen) geçmiş eski şubede kalır: nakilden önceki "
       "tahsilatlar tahsilat gününün şubesinde, sözleşme tutarı ve gelir ay ay ayın son günündeki şubede (nakil ayı yeni şubede; fatura "
       "listesi ay bitmeden verildiyse listenin verildiği günün şubesinde) görünür. Kalan ve gecikmiş alacak yeni şubededir. Öğrenci "
       "bugünkü şubesinde sayılır; eski şubede **Nakil giden** sütununda ayrı görünür. Bütün şubelerin toplamı, taksitler ve veli borcu nakilden etkilenmez.", "kayit", "gor",
       "nakil sube degistir baska sube gecti rapor tahsilat eski sube yeni sube", sira=175)
    _e("Ödenen senedi veliye nasıl iade ederim?",
       "Taksiti ödenen senet veliye geri verilir ya da üzerine “ödendi” yazılarak iptal edilir; ayrılış ya da plan değişikliğiyle kapanan "
       "taksitlerin senetleri de veliye teslim edilir (sözleşme özel hususlar md. 13). **Tahsilat** sayfasında, **Senetler** "
       "sekmesinin altındaki **Veliye iade edilecek senetler** listesinden senedi seçin, iade tarihini girip “veliye iade edildi” düğmesine basın. "
       "Ödenmemiş senet iade edilemez; iade kaydı işlem günlüğüne yazılır.", "tahsilat", "kayit_muhasebe_yaz",
       "senet iade veliye teslim odendi senedi geri ver bono", sira=47)
    _e("Senetler, veliye iade, fatura listesi ve geçmiş kayıtları içe aktarma nerede?",
       "Bu işler muhasebe bölümü olmadan da kullanılabilsin diye kayıt ekranlarındadır:\n"
       "- **Tahsilat › Senetler:** senetli taksitler, protesto / erteleme, ödenen senedin veliye iadesi.\n"
       "- **Tahsilat › İade:** ayrılan öğrencinin fazla ödemesinin veliye iadesi.\n"
       "- **Tahsilat › Rapor:** dönemin tahsilat oranı (şube ya da sınıfa göre).\n"
       "- **Öğrenci ve sözleşme › Fatura listesi:** her ay entegratöre verilecek öğrenci fatura listesi. Dosyayı şube sınırı olmayan Muhasebe / Yönetici üretir; "
       "şubeyle sınırlı kullanıcı kendi şubesinin satırlarını görür.\n"
       "- **Öğrenci ve sözleşme › Diğer › İçe aktarma:** Excel'deki geçmiş kayıtları şablonla içeri alma.\n\n"
       "Senet işlemi, fatura listesi ve içe aktarma Muhasebe ya da Yönetici rolüyle yapılır.", "tahsilat", "tahsilat_yaz",
       "senet iade fatura listesi entegrator ice aktarma gecmis kayit tahsilat orani rapor nerede tasindi", sira=48)
    _e("Velinin ne kadar borcu var, nereden görürüm?",
       "Üstteki arama kutusuna veli ya da öğrenci adını yazıp **öğrenci kartını** açın: sözleşme tutarı, ödenen, kalan ve geciken taksitler orada görünür. "
       "Geciken bütün veliler "
       "**Tahsilat › Geciken ve yaklaşan taksitler** listesindedir.", "tahsilat", "gor",
       "veli borc bakiye kalan ekstre hesap durumu | velinin borcu | veli borcu | ogrenci borcu | kalan borc", sira=49.1)
    _e("Taksit tarihini ya da ödeme planını nasıl değiştiririm?",
       "**Öğrenci ve sözleşme › Sözleşmeler**'de sözleşmeyi seçin, ayrıntıda **Sözleşmeyi değiştir**'e basın: sözleşme “Yeni kayıt” sekmesine yüklenir; "
       "vade, taksit sayısı ve aracı orada düzeltip kaydedin. Değişiklik onaydan sonra geçerli olur; ödenmiş taksitler aynen kalır. Senetli taksitte yalnız "
       "vade değişecekse **Tahsilat › Senetler**'den senedin vadesi uzatılır.", "kayit", "gor",
       "taksit vade odeme plani degistir ertele oteleme yeniden taksitlendir | taksit tarihi | odeme plani degistir | taksit ertele | vade degistir", sira=49.2)
    _e("Velinin telefonu, adresi ya da adı değişti; nasıl düzeltirim?",
       "**Öğrenci ve sözleşme › Öğrenci kartı**'nda öğrenciyi açın, **Veli bilgilerini düzelt** bölümünde düzeltip **Veli bilgilerini kaydet**'e basın. "
       "Sözleşmenin velisi başka bir kişi olacaksa sözleşmenin ayrıntısındaki **Sözleşmeyi değiştir** ile veli değiştirilir (onaya gider).", "kayit", "gor",
       "veli bilgi telefon adres ad degisti guncelle | velisi degisti | veli bilgisi | telefon degisti | adres degisti", sira=49.3)
    _e("Sözleşme ve makbuzda okulun logosu nasıl çıkar?",
       "**Kayıt ayarları › Kurum**'da **Kurum logosu** bölümünü açın, PNG ya da JPG dosyayı yükleyin. Sözleşme, ödeme planı, makbuz ve senette görünür. "
       "Okula özel logo yüklenmişse o okulun belgelerinde o kullanılır; yoksa şirketin logosu çıkar.", "kayit_ayar", "yonetim",
       "logo amblem antet resim yukle | logo ekle | logosu | logo", sira=45.1)
    _e("Faturada koli yazıyor; ürünü adet olarak nasıl alırım?",
       "**Stok › Faturadan giriş**'te satırın **1 birimde adet** kutusuna kolideki adedi yazın (ör. 12). Stoğa miktar × 12 adet girer, birim maliyet adede bölünür. "
       "Program bu sayıyı o satıcının aynı ürünü için hatırlar; sonraki faturada kendisi doldurur. Aynı ürün başka birimle (ör. adet) gelirse yeniden sorar.",
       "stok", "stok_yaz", "koli paket duzine adet carpan birim stok fatura | koli | 1 birimde adet", sira=105.1)
    _e("Öğrenci ya da veli nasıl aranır?",
       "Sol menünün üstündeki arama kutusuna (telefonda ana sayfadaki kutuya) öğrenci ya da veli adını, sözleşme ya da makbuz numarasını yazın. "
       "Sonuçta satıra tıklayıp öğrenci kartını açın.", None, "gor", "arama bul ogrenci kart veli | ogrenci bulamiyorum | ogrenci arama", sira=49)

    _e("Öğrenci ücreti artış sınırları (ara sınıf, kademe başı, yan hizmetler) nereden girilir?",
       "**Kayıt ayarları › Parametreler › Genel kurallar › Öğretim yılı ve artış sınırı**. 2026–27 oranları programda hazır gelir: ara sınıflarda eğitim ücreti "
       "%30,74, kademe başı sınıflarda (1., 5., 9. sınıf) %43,92, kitap / kırtasiye / kıyafet gibi yan hizmetlerde %29,28. Farklıysa değiştirip "
       "**Parametreleri kaydet**'e basın; girdiğiniz oran hazır oranın önüne geçer. Ara sınıf oranı devam eden öğrencinin geçen yılki ücretine "
       "uygulanır (aşan sözleşme onaya gider); kademe başı ve yan hizmet oranları **Ücretler** sekmesinde ilan ücretinin geçen yılın aynı sınıfına "
       "göre denetlenmesinde kullanılır (aşarsa uyarı çıkar). Yemek, kahvaltı ve servis sınırsızdır.", "kayit_ayar", "yonetim",
       "artis siniri tavan oran kademe basi ara sinif yan hizmet kitap kirtasiye kiyafet yuzde 30,74 43,92 29,28 parametreler ilan ucreti", sira=66)
    _e("Kayıt ve muhasebe işlemlerinin günlüğü nerede?",
       "**Kayıt ayarları › İşlem günlüğü ve yedek** sekmesindedir (Yönetici): kim, ne zaman, neye, önceki ve yeni değer. Satırlar birbirine zincirlenir; **Günlüğü doğrula** "
       "sonradan değiştirilmiş satırı bulur. Fatura analizindeki işlemlerin günlüğü Ayarlar › İşlem günlüğü'ndedir.",
       "kayit_ayar", "yonetim", "islem gunlugu log kim yapti iz denetim zincir | islem gunlugu | kim yapti", sira=64.92)

    _e("Ders programı nasıl hazırlanır?",
       "**Ders programı** sayfasında sırasıyla:\n1. **Tanımlar:** öğretmenler, dersler, sınıflar, derslikler, zil saatleri.\n2. **Kısıtlamalar:** öğretmenin gelmediği "
       "saatler, zümre saati.\n3. **Ders atamaları:** ders + öğretmen + sınıf + haftalık saat + blok (2+2+1).\n4. **Planlama:** taslak aç › Kontrol Et › Otomatik Planla.\n"
       "5. Bitince Pazartesi başlangıçlı **Yayınla**.", "egprog", "egitim_gor", "ders programi hazirlama planlama cizelge otomatik | ders programi yap | ders programi hazirla", sira=78)
    _e("Nöbet çizelgesi nasıl hazırlanır, nöbet ücreti nasıl ödenir?",
       "Ders programı › **Nöbet çizelgesi** sekmesinde: (1) **Bir günlük nöbet = kaç ders saati** kurum ayarını girin (boşken nöbet ödenmez, Kontrol Et uyarır); "
       "nöbet yerine göre farklıysa yer tablosunda o yerin saatini yazın. (2) **Nöbet yerlerini** (bahçe, kat, yemekhane …) kaydedin. (3) Yeni çizelge açın, "
       "her gün için yerlere öğretmenleri seçin (bir öğretmen aynı gün tek yerde), Pazartesi başlangıçla **Yayınla**. Yayındaki çizelge değişmez; kopyasını "
       "alıp düzenleyin. Nöbet derse engel değildir; **Kontrol Et**, ders + nöbet haftada 45 saati aşan öğretmeni uyarır. Tutulan nöbet saati puantajda ayrı "
       "sütundur ve ek ders ücretiyle, ek dersin üstüne ödenir (**Ödenecek ek ders = ek ders + nöbet**). Tatilde nöbet yoktur; yarım gün tatilde tutulmuş sayılır.",
       "egprog", "egitim_gor", "nobet nobetci cizelge nobet yeri nobet ucreti nobet saati 45 saat", sira=79)
    _e("Nöbetçi öğretmen gelmedi; nöbeti başkası tuttu",
       "Günlük Takip › **Nöbet** sekmesinde günü seçin. Tam gün yok yazılan öğretmenin nöbeti kendiliğinden ödenmez. Yerine tutan olduysa nöbeti seçip "
       "“Yerine başka öğretmen tuttu” ile öğretmeni seçin: nöbet saati ona ödenir. Öğretmen gelmiş ama nöbeti tutmamışsa “Nöbet tutulmadı” seçin. "
       "“Tutuldu (programdaki gibi)” işlemi geri alır. Kesinleştirilmiş ayda değiştirilemez.",
       "eggun", "egitim_gor", "nobet tutulmadi ikame nobetci gelmedi yerine nobet tuttu", sira=80)
    _e("Otomatik planlamada bazı dersler yerleşmedi",
       "Önce **Kontrol Et**'e bakın: öğretmenin açık saati ya da sınıfın haftalık saati yetmiyor olabilir. İletide her dersin nedeni yazar: “verilen sürede "
       "yer açılamadı” diyorsa program sıkışıktır – **süre sınırını artırıp** yeniden “Otomatik Planla”ya basın (her basışta başka bir yerleşim denenir) ya da "
       "“Yalnız yerleşmeyenleri dene”yi işaretleyin. “Derslik dolu” ya da “blok güne sığmıyor” diyorsa süre çare değildir; ders dağılımını düzeltin. Kalan "
       "kartı **Elle düzeltme**'den taşıyın; program yalnız çakışmasız yerleri listeler. Hiç yer yoksa önce başka bir dersi kaldırın. Dersler yerleşince "
       "program kalan sürede öğretmenlerin gün içindeki boş saatlerini azaltır.", "egprog", "egitim_yaz",
       "yerlesmedi yerlesmeyen kart cakisma planlama olmadi sure siniri bos saat sikisik", sira=81)
    _e("Ders programını aSc Timetables'ta hazırlıyoruz; programa alabilir miyiz?",
       "Evet. Ders programı › **Planlama** › “aSc Timetables dosyasından içe aktar (.roz ya da XML)” bölümünde aSc'nin kayıt dosyasını (.roz) ya da "
       "aSc'den dışa aktarılan XML dosyasını seçin (ayrı zil çizelgeleri yalnız .roz'dan gelir; XML eksik aktarılmışsa program uyarır). Dersler, öğretmenler, "
       "sınıflar, derslikler, ders atamaları ve aSc'de yerleşmiş program **taslak** olarak gelir; yayındaki programa dokunulmaz, hiçbir şey silinmez. Dosyada "
       "bütün kampüs varsa bu şubeye ait olmayan sınıfları listeden çıkarın. aSc'deki zil çizelgeleri saatleriyle gelir, sınıflar kendi çizelgesine bağlanır. "
       "Sınıfı olmayan kayıtlar (nöbet, toplantı) öğretmenin **kapalı saati** olarak gelir; öğretmeni olmayan dersler alınmaz, nedeniyle listelenir. Ders atamaları zaten olan sınıf yeniden alınmaz. Aktarmadan sonra öğretmenlerin branş, görev ve anlaşma saatlerini Tanımlar'dan tamamlayın, "
       "sonra taslağı gözden geçirip **Yayınla**.", "egprog", "egitim_yaz", "asc timetables roz ice aktar aktarma hazir program dosya", sira=82)
    _e("İlkokul ile ortaokulun ders ve teneffüs saatleri ayrı; program bunu yapabiliyor mu?",
       "Evet. Ders programı › **Tanımlar** › Zil saatleri'nin altındaki “Ek zil çizelgesi ekleyin” bölümünden çizelgeye bir ad verip açın (örneğin Ortaokul), "
       "saatlerini düzeltin, sonra aynı ekrandaki **Sınıfların zil çizelgesi** tablosundan sınıfları çizelgelerine bağlayın. Program çakışmayı gerçek saate göre "
       "denetler; sınıf programı, günlük takip ve ikame çizelgesi sınıfın kendi saatleriyle çıkar. Öğretmenin kapalı saatleri genel çizelgenin saatleriyle "
       "tanımlanır; başka çizelgede o saatlerle üst üste gelen ders saatleri de kapalı sayılır. Bütün sınıfların saatleri aynıysa ek çizelgeye gerek yoktur.",
       "egprog", "egitim_yaz", "zil cizelgesi kademe teneffus ayri saat ilkokul ortaokul kiz erkek ders saati farkli", sira=83)
    _e("“Zil saatleri üst üste geliyor” uyarısı ne demek, yayını engeller mi?",
       "Bir öğretmenin iki ayrı zil çizelgesindeki sınıflarda dersi varsa, ders saati sırası farklı olsa da gerçek saatler üst üste gelebilir ya da arada "
       "5 dakikadan az süre kalabilir. “Otomatik Planla” dersleri böyle yerleştirmez. Elle taşınan ya da aSc'den gelen böyle bir yerleşim “Kontrol Et”te "
       "**uyarı** olarak listelenir; yayını engellemez. Aynı çizelge içinde bir öğretmenin, sınıfın ya da dersliğin aynı saatte iki dersi olması ise "
       "her zaman engeldir.", "egprog", "egitim_gor", "zil saatleri ust uste cakisma uyari kademe gecis bes dakika yayin", sira=84)
    _e("Ortaokulda kız ve erkek şubeler ayrı; kız şubesine Hanım, erkek şubesine Bey öğretmen kuralını program denetler mi?",
       "Evet, uyarı olarak. Ders programı › **Tanımlar** › Sınıflar'da “Kız ve erkek öğrenciler ayrı şubelerde” kutusunu işaretleyin; tabloya gelen "
       "**Öğrenciler** sütununda şubeye Kız ya da Erkek yazın (karma sınıfta boş kalır). Sonra Öğretmenler tablosundaki **Hanım / Bey** sütununu doldurun. "
       "“Kontrol Et”, kız şubesinde Bey ya da erkek şubesinde Hanım öğretmenin dersi varsa öğretmen öğretmen listeler. Bu bir uyarıdır: planlamayı ve yayını "
       "engellemez; hangi derste istisna olacağına kurum karar verir.", "egprog", "egitim_yaz",
       "kiz erkek sube ayri hanim bey ogretmen cinsiyet kural uyari ortaokul degerler egitimi beden", sira=85)
    _e("Eşzamanlı grup kodu nedir; “aynı öğretmen iki kez yazılmış” hatası neden çıkar?",
       "Grup kodu “bu dersler **aynı saatte** yapılır” demektir: seviye grupları, seçmeli dersler ya da kız ve erkek öğrencinin ayrı öğretmenle aynı saatte "
       "yaptığı ders. Bir öğretmen aynı anda iki sınıfta olamayacağı için kod **her sınıfta ayrı** olmalıdır. Ders atamalarında birden çok sınıfı birlikte "
       "seçip kodu yazarsanız program kodu her sınıfa kendiliğinden ayrı yazar (BE → BE-5A, BE-5B); öbür öğretmenin dersini de aynı sınıfları ve aynı kodu "
       "yazarak ekleyin. Hata eski bir atamadan geliyorsa o atamaları silip bu yolla yeniden ekleyin. Çoğu derste grup kodu boş kalır.",
       "egprog", "egitim_yaz", "eszamanli grup kodu ayni anda ayni ogretmen iki kez yazilmis hata secmeli seviye", sira=86)
    _e("Yıl içinde ders programı nasıl değiştirilir?",
       "Yayındaki program değiştirilmez. Ders programı › **Programlar ve çıktılar**'da yayındaki programın **kopyasını taslak olarak açın**, taslakta düzenleyin, "
       "yeni bir Pazartesi tarihiyle yayınlayın. Eski haftaların puantajı eski programa göre kalır.", "egprog", "egitim_yaz", "degisiklik guncelle program kopya yeni ogretmen", sira=87)
    _e("Öğretmen gelmedi; dersine kim girecek (ikame)?",
       "1. **Günlük takip ve ikame** › Yokluk girişi: öğretmeni ve yokluğun türünü seçin (günlük ya da saatlik). Teşhis ya da açıklama yazılmaz.\n"
       "2. **Günün dersleri ve ikame**: boş kalan dersler listelenir; program en uygun adayı önerir (o saatte boş ve okulda olan, sınıfı tanıyan, aynı branş).\n"
       "3. Öğretmeni seçip kaydedin (telefonda “… girsin” düğmesi). Günlük ikame çizelgesini yazdırabilirsiniz.", "eggun", "egitim_gor",
       "ikame yokluk izin rapor gelmedi bos ders vekil nobet | ogretmen gelmedi | yerine kim girecek", sira=88)
    _e("Puantaj ve ek ders nasıl hesaplanır?",
       "**Puantaj ve ders saatleri**: saatler ders programından, yokluklardan ve ikamelerden kendiliğinden gelir. Haftalık ek ders = o hafta girilen saat − maaş "
       "karşılığı saat. Tatil ve raporlu günlerde temel ücret sürer, o günün ek ders payı ödenmez. Ay sınırındaki haftanın ek dersi, derslerin verildiği günlere göre iki aya bölünür. Takviye kursu ve düzeltme “Takviye ve düzeltme” sekmesinden girilir. "
       "Hangi izin türünde dersin düşüleceği Kurallar sekmesindedir (Yönetici).", "egpt", "egitim_gor", "puantaj ek ders saat hesap takviye bordro imza", sira=89)
    _e("Ayrılan öğretmen ne yapılır?",
       "Silmeyin: Ders programı › Tanımlar › Öğretmenler'de **Çıkış** tarihini yazın (geçmiş puantaj korunur). Derslerini başka öğretmene verin. "
       "Saklama süresi dolunca Yönetici aynı sekmedeki “Kişisel veri” bölümünden adını silebilir; saatler kalır.", "egprog", "egitim_yaz",
       "ogretmen ayrildi cikis sil isten ayrilma", sira=90)

    _e("Adres nasıl girilir? Neden listeden seçiliyor?",
       "Öğrenci ve veli adreslerinde **il, ilçe ve mahalle / köy listeden seçilir**, cadde, sokak, bina ve kapı numarası yazılır; posta kodu "
       "kendiliğinden gelir. Böylece adres sözleşmede, senette, fatura listesinde ve aktarımlarda her yerde aynı ve doğru yazılır. Mahalle listesinde "
       "yazarak arayabilirsiniz. Eski kayıtlarda elle yazılmış adres olduğu gibi durur; listeden seçip kaydedince yeni biçime geçer. "
       "Liste programın içindedir (TÜİK ve PTT kaynaklı); internete bağlanılmaz.", "kayit", "kayit_yaz",
       "adres il ilce mahalle koy posta kodu sokak cadde tebligat", sira=94)
    _e("Tahsilat listesinde neden eksi tutarlı satır var?",
       "İptal edilen tahsilat ve karşılıksız çıkan çek, **kendi gününde** eksi tutarla yazılır; ilk satır yerinde kalır ve **Durum** sütununda "
       "“İptal edildi” yazar. Böylece kapanmış ayın toplamı sonradan değişmez, düşüş olduğu ayda görünür. Karşılıksız kaydı geri alınırsa o günün "
       "tarihiyle artı satır gelir. Fiş ve Luca dosyası bu gösterimden etkilenmez.",
       "tahsilat", "gor", "eksi tutar iptal karsiliksiz cek tahsilat raporu listesi negatif durum", sira=44.1)
    _e("“Bilgisayarın tarihi son işlem gününden önce görünüyor” uyarısı ne demek?",
       "Bilgisayarın saati, programdaki son işlemlerden daha eski bir günü gösteriyor (saat pili bitmiş ya da tarih değişmiş olabilir). Windows'un "
       "**Tarih ve saat** ayarını düzeltin; uyarı kendiliğinden kalkar. Bu sürede modül anahtarının süresi son işlem gününe göre sayılır; "
       "kayıtlarınıza erişim sürer.",
       None, "gor", "saat tarih geri alinmis yanlis bilgisayar saati uyari modul anahtar suresi", sira=95.1)
    _e("Kayıt görevlisi neden geçmiş tarihli tahsilat giremiyor?",
       "Kurum kararıyla (27.11.2026) Kayıt ve Ön kayıt rolleri tahsilatı yalnız **bugünün** tarihiyle girer; tarih kutusu kapalıdır. Geçmiş "
       "tarihli tahsilatı Muhasebe ya da Yönetici girer.", "tahsilat", "tahsilat_yaz", "gecmis tarih tahsilat eski tarih kayit gorevlisi", sira=95)
    _e("Ticari ileti (SMS / e-posta / arama) onayı nasıl alınır?",
       "Öğrenci kartındaki **Açık rızalar** bölümünde her kanal için ayrı kutu vardır. Alınan onaylar 6563 sayılı Kanun gereği **3 iş günü "
       "içinde İleti Yönetim Sistemi'ne (İYS)** kaydedilmelidir; program İYS'ye kendisi göndermez.", "kayit", "kayit_yaz",
       "iys ticari ileti sms eposta arama onay riza kampanya", sira=96)
    _e("Kitap neden teslim edilemiyor?",
       "Kitap, velinin imzaladığı **Kitap Satışı Veli Onay ve Satış Sözleşmesi** kaydedilmeden teslim edilemez. "
       "Teslim ekranında **Veli onay formunu hazırla**'ya basın, formu yazdırıp veliye imzalatın ve imzalı formu Kayıt ya da Muhasebe birimine "
       "teslim edin. Onay kaydedilince kitap teslim edilebilir. Formda onaylanandan fazla adet ya da daha yüksek fiyat için yeni form gerekir.",
       "urunsatis", "satis_teslim", "kitap teslim edilemiyor onay veli imza form sozlesme | kitap teslim edemiyorum", sira=97)
    _e("İmzalı kitap onayını kim, nerede kaydeder?",
       "**Ürün satışı › Kitap onayları** sekmesinde (ya da teslim ekranındaki kutuda) imza bekleyen formu seçip **İmzalı veli onayı alındı**'ya "
       "basın; taranmış formu da ekleyebilirsiniz. Kayıt, Muhasebe ve Yönetici kaydeder; Destek kaydedemez. İmzalı onayı yalnız Muhasebe ya da "
       "Yönetici, nedenini yazarak iptal eder. Her işlem günlüğe yazılır.", "urunsatis", "tahsilat_yaz",
       "kitap onay kaydet imzali form veli tarama iptal", sira=98)
    _e("Ürün (kıyafet vb.) nasıl teslim edilir?",
       "**Ürün satışı** › Teslim: öğrenciyi seçin, verilecek ürünlerin adedini yazın (telefonda + / −), **Teslim et**'e basın. Stok düşer, velinin hesabına borç "
       "yazılır, teslim fişi çıkar. Veliyi ödeme için muhasebeye yönlendirin. Fiyat bu ekranda değiştirilemez.", "urunsatis", "satis_teslim",
       "urun kiyafet satis teslim esofman forma kirtasiye | kiyafet sattim | kiyafet satisi | forma satisi", sira=99)
    _e("Teslim fişi dijital olarak imzalatılabilir mi?",
       "Evet, isteğe bağlıdır. **Teslim et**'ten sonra çıkan “Teslim alana telefondan imzalatın” bölümünü açın; veli kutuya parmağıyla imza atar, "
       "**İmzayı kaydet**'e basın. İmza teslim fişine basılır; muhasebe ödeme alırken fişi veliye bu imzayla verir. İmza bir kez atılır, "
       "değiştirilmez. İmza atılmazsa kâğıt fişe ıslak imza alınabilir.", "urunsatis", "satis_teslim",
       "imza dijital parmak telefon teslim fisi islak", sira=100)
    _e("Yanlış öğrenciye ya da yanlış bedende ürün teslim ettim",
       "Aynı gün ve ödemesi alınmamışsa **Ürün satışı › Teslimler ve iade**'den o teslimi seçip iade alın, sonra doğru öğrenciye / bedene yeniden "
       "teslim edin. Ertesi gün ya da ödemesi alınmış teslimde iadeyi muhasebe yapar: satış numarasıyla muhasebeye bildirin.", "urunsatis", "satis_teslim",
       "yanlis ogrenci hatali teslim yanlis beden degisim iade geri al", sira=101)
    _e("“Stok yetmiyor” diyor, teslim yapamıyorum",
       "Program stokta olmayan ürünü teslim ettirmez. Muhasebeye haber verin: alış faturası **Stok › Faturadan giriş**'ten stoğa alınmalı ya da "
       "**Stok › Sayım ve açılış**'tan eldeki adet girilmelidir.", "urunsatis", "satis_teslim", "stok yetmiyor yeterli degil eksik tukendi", sira=102)
    _e("Teslim edilen ürünün parası nasıl tahsil edilir?",
       "**Ürün satışı** › Ödeme bekleyenler (Muhasebe / Kayıt): alıcıyı ve teslimi seçin, ödeme aracını ve hesabı seçip **Tahsil et ve kapat**'a basın. "
       "Teslimden 1 gün sonra hâlâ ödenmemiş satışlar ana sayfada uyarı olarak görünür.", "urunsatis", "tahsilat_yaz", "urun odeme tahsil bekleyen borc kapat", sira=103)
    _e("Ürün iadesi ya da beden değişimi nasıl yapılır?",
       "**Ürün satışı** › Teslimler ve iade: teslimi seçin, iade adedini yazıp kaydedin; ürün stoğa döner. Beden değişimi için eskisini iade alın, yenisini "
       "Teslim sekmesinden verin. Destek hizmetleri yalnız aynı gün kendi yaptığı, ödenmemiş teslimi iade alabilir; diğer iadeleri Muhasebe kaydeder. "
       "Ödenmiş satışta parayı Muhasebe “Geri öde” ile öder.", "urunsatis", "satis_teslim", "iade degisim beden geri alma para iadesi", sira=104)
    _e("Alış faturasındaki ürünler stoğa nasıl girer?",
       "**Stok** › Faturadan giriş: satıcıyı ve faturayı seçin, her satır için ürünü seçin (kargo gibi satırlar için “stok değil”), **Seçilenleri işle**'ye basın. "
       "Program eşleşmeyi hatırlar; aynı satıcının aynı adlı satırı sonraki faturada tek tıkla alınır. Önce faturanın Fatura yükle'den yüklenmiş ve şubenin "
       "bütçe birimine bağlanmış olması gerekir.\n\n"
       "Muhasebe bölümü açıksa stoğa alınan ürün Bütçe – Gerçekleşen'de alındığı ay değil, satıldıkça maliyetiyle gider sayılır.", "stok", "stok_yaz", "stok giris fatura alis eslestir maliyet | stoga al | stoga gir | kiyafetleri stoga", sira=105)
    _e("Reddedilen ya da iptal edilen faturanın stok girişi nasıl geri alınır?",
       "Satırları stoğa alınmış fatura “reddedildi / iptal” diye işaretlenemez; önce stok girişi geri alınır. **Stok › Faturadan giriş**'te "
       "“Stok girişini geri al” bölümünü açın, faturayı seçip onaylayın: faturayla giren adet stoktan faturadaki maliyetiyle çıkar. Ürünün bir kısmı "
       "satılmışsa önce o teslimi iade alın. Sonra faturayı Faturalar sayfasından reddedildi / iptal diye işaretleyin. Reddedilen / iptal fatura "
       "stoğa alınamaz. Kapatılmış aya tarihli fatura, ay kapandıktan sonra yüklendiyse stoğa cari ve mizandaki işlem günüyle (ilk açık gün) "
       "girer; ay kapanmadan önce yüklenmişse kapalı ayda kalır, stoğa alınmaz.", "stok", "stok_yaz",
       "reddedildi iptal gecersiz geri al kapali ay", sira=106)
    _e("Gelecek öğretim yılının kitapları için veli onay formu hazırlanabilir mi?",
       "Evet. **Ürün satışı › Kitap onayları** sekmesinde “Yeni veli onay formu hazırla” bölümünde **Formun öğretim yılı**nı seçin (bu yıl ya da "
       "gelecek yıl). Öğrencinin gelecek yıl için onaylı sözleşmesi varsa gelecek yıl seçili gelir. Kitap, teslim tarihinin öğretim yılına ait imzalı "
       "formla teslim edilir: gelecek yılın formu 1 Eylül'den itibaren geçerlidir; kitap daha önce verilecekse bu öğretim yılı için form hazırlanır.",
       "urunsatis", "satis_teslim", "kitap onay formu gelecek ogretim yili erken kayit donem", sira=107)
    _e("Ürün kartı, fiyat ve açılış stoğu nasıl girilir?",
       "**Stok** › Ürün kartları: her beden ayrı satır; satış fiyatı KDV dahil (Excel'den de aktarılabilir). Eldeki ürünler için **Stok › Sayım ve açılış**'tan "
       "sayılan adedi ve birim maliyeti girin; ürünün ilk kaydı açılış stoğu sayılır.", "stok", "stok_yaz", "urun karti fiyat acilis stok sayim beden tanimla", sira=108)
    _e("Maliyet yöntemi (ortalama / FIFO) ve KDV oranı nereden değişir?",
       "**Stok** › Ayarlar (Yönetici): maliyet yöntemi, yeni ürünün varsayılan KDV oranı, ödenmeyen teslim için ikaz günü, teslim fişine yazılacak iade koşulu ve "
       "Luca hesap kodları. Yöntemi dönem başında seçip değiştirmemeniz önerilir.", "stok", "yonetim", "maliyet yontem fifo ortalama kdv ayar ikaz", sira=109)

    _e("Veli faturanın şirket adına kesilmesini istiyor",
       "Öğrenci kartında **Şirket adına fatura** bölümüne unvanı, vergi kimlik numarasını ve vergi dairesini girin (Muhasebe / Yönetici). Öğrenci ve ürün "
       "faturaları listesinde alıcı bu şirket olur. Bilgiyi silince fatura yine velinin adına çıkar.", "kayit", "onay",
       "sirket adina fatura vkn unvan vergi dairesi kurumsal", sira=116)
    _e("KVKK başvurusunun süresini nasıl izlerim?",
       "**Kayıt ayarları** › Kişisel veriler › İlgili kişi başvuruları: başvurunun tarihini ve türünü kaydedin. Program 30 günlük yanıt süresini izler, "
       "süresi yaklaşan ve geçen başvuruyu ana sayfada gösterir. Yanıt verince “Yanıtlandı” deyin. Dilekçenin kendisi kâğıtta / e-postada kalır.",
       "kayit_ayar", "yonetim", "kvkk basvuru 30 gun ilgili kisi sure yanit", sira=117)
    _e("Puantajı kesinleştirmek ne işe yarar?",
       "Ay kapanıp ek ders ödemesi hesaplanınca **Puantaj** sekmesindeki “Puantajı kesinleştir” düğmesine basın (Muhasebe / Yönetici). O anki puantaj saklanır; "
       "o aya yokluk, ikame, tatil ve ek saat girilemez, sonradan yapılan kayıtlar ödenmiş ayı değiştirmez. Düzeltme gerekirse Yönetici nedenini yazarak "
       "kesinleştirmeyi kaldırır.", "egpt", "egitim_ucret", "puantaj kesinlestir dondur kilitle ay kapat ek ders odeme", sira=118)

    _e("Yemekhane bölümü ne işe yarar, kim kullanır?",
       "Yemekhane deposunun takibi içindir: gelen malın kabulü, depodaki anlık stok ve değeri. Yeni **Aşçı** rolü yalnız Yemekhane bölümünü görür "
       "(muhasebe, kayıt ve öğrenci sayfalarını görmez); Muhasebe ve Yönetici de aynı sayfaları kullanır, İzleyici yalnız bakar. Her şubenin deposu "
       "ayrıdır; şubeyle sınırlı kullanıcı yalnız kendi şubesinin deposunu görür. Aşçı kullanıcısını Yönetici, **Ayarlar › Kullanıcılar ve roller**'den açar.",
       "ymkabul", "yemekhane_gor", "yemekhane asci mutfak depo rol kullanici kim gorur", sira=120)
    _e("Gelen malı depoya nasıl alırım (mal kabul)?",
       "**Yemekhane › Mal Kabul › Bekleyen irsaliyeler**: yüklenen e-İrsaliye burada onay bekler, stoğa kendiliğinden GİRMEZ. Belgeyi seçin, deponuzu "
       "seçin; her satırda malzemeyi seçip **teslim alınan** miktarı yazın (eksik geldiyse geleni yazın, hiç gelmediyse 0). Onaylayınca mal depoya girer. "
       "Program aynı tedarikçinin aynı satırını bir sonraki sefere hatırlar; ikinci seferde yalnız miktara bakıp onaylamak yeter.",
       "ymkabul", "yemekhane_yaz", "mal kabul irsaliye onay teslim alinan eksik geldi depo giris", sira=121)
    _e("İrsaliyede koli / paket yazıyor, kartım kilo. Ne yapacağım?",
       "Mal kabulde satırın yanındaki **“1 koli kaç adet?”** kutusuna karşılığını yazın (örnek: 1 koli = 12 adet, 1 paket = 2,5 kg). Program "
       "bunu o tedarikçinin o satırı için hatırlar. İrsaliye birimi zaten kilo, litre ya da adetse kutu dolu gelir.",
       "ymkabul", "yemekhane_yaz", "koli paket cuval teneke birim cevir carpan kilo litre adet", sira=122)
    _e("e-İrsaliye dosyasını nereden yüklerim?",
       "İki yoldan: (1) **Veri ve ayarlar › Fatura yükle**'de faturalarla birlikte – program irsaliyeyi tanır, “fatura olmayan dosya” saymaz ve yemekhaneye "
       "onay bekleyen belge olarak bırakır; (2) **Yemekhane › Mal Kabul › e-İrsaliye yükle** (XML, UBL ya da ZIP). Aynı belge ikinci kez kaydedilmez.",
       "ymkabul", "yemekhane_yaz", "e-irsaliye xml ubl zip yukle dosya entegrator mukerrer", sira=123)
    _e("Kâğıt irsaliyenin fotoğrafından satırları program okuyabilir mi?",
       "Evet, öneri olarak. **Mal kabul › Elle giriş**'te irsaliyenin fotoğrafını ekleyin, **📷 Fotoğraftan satırları öner**'e basın. Program "
       "tablodaki ürün adlarını ve miktarları okur; adı malzeme kartınıza benzeyen satırın malzemesini ve (birim kartla aynıysa) miktarını kutulara "
       "yazar. Emin olmadığı miktar ve kartla eşleşmeyen ad **boş kalır**; yanlış değer yazmaktansa boş bırakır. Okunan satırlar tablosu ekranda "
       "görünür. Miktarları irsaliyeyle – el yazısıyla düzeltilmiş miktarlar dahil – karşılaştırın, boşları siz doldurun ve kaydedin; kaydı her "
       "zaman siz onaylarsınız. Fotoğraf yan çekilmişse ya da bir karede iki irsaliye varsa da okunur; fotoğraf internete gönderilmez.",
       "ymkabul", "yemekhane_yaz", "kagit irsaliye fotograf oku okuma oner satir miktar resim kamera tablo", sira=124)
    _e("Elimde yalnız kâğıt irsaliye var (ya da belge yok). Malı nasıl girerim?",
       "**Yemekhane › Mal Kabul › Elle giriş**: tedarikçi adını, belge numarasını ve tarihini yazın; satırlara malzemeyi ve miktarı girin. Fiyat "
       "biliniyorsa yazılır; yazılmazsa program o malzemenin son alış fiyatını kullanır.",
       "ymkabul", "yemekhane_yaz", "kagit irsaliye elle giris belgesiz pazar fis tedarikci", sira=125)
    _e("Mal kabulde fiyat yok; stok değeri nasıl hesaplanıyor? “Geçici” ne demek?",
       "İrsaliyede çoğu zaman fiyat olmaz. Program girişi sırasıyla şu fiyatla değerler: belgedeki fiyat → aynı tedarikçiden son alış → malzemenin son "
       "fiyatı. Bu değer **geçicidir**; faturası gelince kesinleşir. Hiç fiyat bulunamazsa mal miktarıyla girer, değeri 0 kalır ve listede işaretlenir. "
       "Geçici değerli giriş için muhasebe fişi oluşmaz.",
       "ymdepo", "yemekhane_fiyat", "fiyat yok gecici deger kesin fatura son alis maliyet", sira=126)
    _e("Yanlış onayladığım irsaliyeyi nasıl düzeltirim?",
       "Henüz onaylanmamış belge **Bekleyen irsaliyeler**'de **İrsaliyeyi iptal et** ile kaldırılır (silinmez, iptal olarak durur; "
       "Geçmiş sekmesinde görünür). Onaylanmış mal kabul **Geçmiş** sekmesinden “Bu mal kabulü geri al” ile geri alınır.",
       "ymkabul", "yemekhane_yaz", "yanlis irsaliye iptal geri al duzelt sil", sira=127)
    _e("Depoda ne kadar mal var, nereden görürüm?",
       "**Yemekhane › Depo › Anlık stok**: malzeme başına eldeki miktar, değer, ortalama ve son fiyat, son giriş günü. Asgari stoğun altına "
       "düşen malzeme en üstte ve işaretli gelir; ana sayfada da ikaz olarak görünür. Bir malzemeyi seçince hareket dökümü (hangi belgeyle girdi) açılır.",
       "ymdepo", "yemekhane_gor", "anlik stok depo ne kadar kaldi asgari azaldi hareket dokum", sira=128)
    _e("Malzeme kartı nasıl açılır? Excel'den aktarabilir miyim?",
       "**Yemekhane › Malzeme ve Ayarlar › Malzeme kartları**: ad, kategori (Gıda ya da Temizlik / sarf), grup, birim (kg, lt, adet), asgari stok. "
       "Tabloya yazabilir ya da aynı sekmedeki şablonu doldurup Excel / CSV'den aktarabilirsiniz (ekler ve günceller, silmez). Kullanılmayan kart "
       "silinmez, “aktif” işareti kaldırılır. Kart birimi koli / paket olmaz; onlar mal kabulde çevrilir.",
       "ymayar", "yemekhane_yaz", "malzeme karti ac tanimla excel ice aktar kategori birim asgari", sira=129)
    _e("Yemekhane deposu nasıl tanımlanır?",
       "**Yemekhane › Malzeme ve Ayarlar › Depolar** (Muhasebe / Yönetici): **Şubelerden depo aç** her şubeye bir depo açar; isterseniz adını değiştirir "
       "ya da elle depo eklersiniz. Depo bir şubeye bağlıysa o şubeyle sınırlı kullanıcı yalnız onu görür.",
       "ymayar", "yemekhane_muhasebe", "depo tanimla sube mutfak ac ekle", sira=130)
    _e("Programa başlarken depodaki mevcut malı nasıl girerim (açılış sayımı)?",
       "**Yemekhane › Depo › Açılış sayımı**: aşçı depoyu sayar, her malzemenin miktarını yazar ve kaydeder. Muhasebe aynı sekmede birim "
       "fiyatları görür (program son alış faturasındaki fiyatı önerir), gerekirse düzeltir ve onaylar. Onayla mal depoya kesin değerle girer ve tek bir "
       "muhasebe fişi oluşur: stok hesabı borç, yemekhane gider hesabı alacak (daha önce gider yazılmış mal stoğa alınmış olur). Her depo için bir "
       "kez yapılır; onaylanana kadar aşçı sayımı düzeltebilir.",
       "ymdepo", "yemekhane_yaz", "acilis sayim baslangic mevcut mal devir ilk stok onay", sira=131)
    _e("Yemekhane stoğu hangi hesaplara yazılır, maliyet yöntemi nereden seçilir?",
       "**Yemekhane › Malzeme ve Ayarlar › Maliyet ve hesaplar** (Muhasebe / Yönetici): maliyet yöntemi (ağırlıklı ortalama ya da FIFO – ürün satış "
       "stoğunun ayarından ayrıdır), stok hesabı (varsayılan 150), yemekhane gider hesabı (varsayılan 740) ve temizlik / sarf malzemesi için ayrı gider "
       "hesabı (boşsa gıdayla aynı). Alt hesap kullanıyorsanız kodu alt hesabıyla yazın (örnek 150.01).",
       "ymayar", "yemekhane_muhasebe", "hesap kodu 150 740 maliyet yontemi fifo ortalama sarf temizlik luca", sira=132)

    _e("Günlük kullanılan malzemeyi depodan nasıl düşerim (günlük çıkış)?",
       "**Yemekhane › Bugün › Günlük çıkış**: öğünü ve yemeği seçin. Yemek daha önce piştiyse geçen seferki malzemeler ve miktarlar hazır gelir; "
       "bugüne göre düzeltin, gerekirse malzeme ekleyin ve **Kaydet**'e basın. Stok o an düşer. Yemek listede yoksa “Listede yok – yeni yemek adı yaz”ı "
       "seçip adını yazın; bir dahaki sefere listede olur. Kahvaltılık, salata ve temizlik / sarf malzemesi için hazır bloklar vardır "
       "(Kahvaltı, Salata, Sarf malzemesi). Birden çok mutfak görüyorsanız önce depoyu seçersiniz; hazır seçili gelmez.",
       "ymbugun", "yemekhane_yaz", "gunluk cikis yemek malzeme dus kullandim pisirdim bugun", sira=133)
    _e("Miktar nasıl yazılır (nokta, virgül)? “1.5” neden kabul edilmiyor?",
       "**Nokta binlik, virgül ondalıktır:** 1.200 = bin iki yüz; 1,5 = bir buçuk; 1.200,5 = bin iki yüz buçuk. “1.5” yazımı iki anlama gelebileceği için program "
       "tahmin etmez, “Ondalık için virgül kullanın: 1,5” der ve kaydettirmez. Kayıttan sonraki ileti yazılan miktarı deposu ve birimiyle gösterir. Adetle izlenen "
       "malda kesirli miktar (0,5 yumurta) onay ister. Aynı kural stok sayımında, satın alma talebinde ve Excel'den alınan tablolarda geçerlidir.",
       "ymbugun", "yemekhane_yaz", "miktar nokta virgul ondalik binlik kesir yarim kilo gram yazim 1.5 1,5", sira=133.91)
    _e("“Depoda yeterli değil” diyor, çıkışı yazamıyorum. Neden?",
       "Depoda kayıtlı olandan fazlası çıkılamaz (stok eksiye düşmez). Mal geldi ama girilmediyse önce **Mal Kabul**'den girin. Kayıtlı miktar "
       "gerçekle uyuşmuyorsa **Depo › Sayım**'dan saydığınızı yazın; fark muhasebe onayıyla düzelir.",
       "ymbugun", "yemekhane_yaz", "yeterli degil stok yok eksik cikis yazamiyorum eksiye", sira=134)
    _e("Yanlış girdiğim çıkışı nasıl düzeltirim?",
       "**Yemekhane › Bugün › Kayıtlar**: kaydı seçin, “Bu kaydı geri al”a nedenini yazıp basın. Kayıt silinmez; ters kayıtla geri alınır ve mal "
       "aynı değerle depoya döner, sonra doğrusunu girersiniz. Aşçı yalnız aynı gün kendi girdiği kaydı geri alabilir; eski ya da başkasına ait "
       "kayıt için Muhasebe / Yönetici geri alır.",
       "ymbugun", "yemekhane_yaz", "yanlis cikis duzelt geri al ters kayit sil iptal", sira=135)
    _e("Bozulan, dökülen ya da tedarikçiye geri verilen malı nasıl düşerim?",
       "**Yemekhane › Bugün › Fire / iade**: “Fire / bozulma”yı seçip nedenini (bozuldu, döküldü, hazırlık firesi, artan yemek) işaretleyin ya da "
       "“Tedarikçiye iade”yi seçip kime ve neden iade edildiğini yazın; malzemeyi ve miktarı girin. Fire yemekhane giderinin içinde kalır, "
       "raporda ayrı satırda görünür.",
       "ymbugun", "yemekhane_yaz", "fire bozuldu dokuldu zayi iade tedarikci geri verdim artan", sira=136)
    _e("Bir şubenin deposundan diğerine nasıl mal gönderirim?",
       "**Yemekhane › Bugün › Şubeye aktarma**: malın gideceği depoyu, malzemeyi ve miktarı seçin. Mal sizin deponuzdan çıkar, öbür depoya aynı "
       "değerle girer. Yanlış aktarma aynı gün Kayıtlar'dan geri alınır (alan şube malı kullanmadıysa).",
       "ymbugun", "yemekhane_yaz", "aktarma sube depo gonder transfer diger mutfak", sira=137)
    _e("Yanlış onayladığım mal kabulü geri alabilir miyim?",
       "Evet. **Yemekhane › Mal Kabul › Geçmiş**'te belgeyi seçin, altındaki “Bu mal kabulü geri al”a nedenini yazıp basın. Girişler ters kayıtla "
       "depodan çıkar; e-İrsaliye yeniden onay bekler (doğrusuyla onaylarsınız), elle girilen belge iptal olur. O maldan çıkış yapıldıysa önce "
       "çıkışı geri almak gerekir. Aşçı yalnız aynı gün kendi onayladığını geri alır.",
       "ymkabul", "yemekhane_yaz", "mal kabul geri al yanlis onay irsaliye duzelt iptal", sira=138)
    _e("Depo sayımı nasıl yapılır, fark nasıl işlenir?",
       "**Yemekhane › Depo › Sayım**: aşçı saydığı malzemelerin miktarını yazar (saymadığını boş bırakır) ve kaydeder. Fark hemen "
       "stoğa işlenmez; Muhasebe aynı sekmede farkı görür ve onaylar. Fazla çıkan mal deponun ortalama maliyetiyle girer (stok hesabı borç / 397 "
       "alacak), noksan maliyetiyle çıkar (197 borç / stok hesabı alacak). Faturası henüz gelmemiş malın noksanı fişe girmez; yalnız izlenir.",
       "ymdepo", "yemekhane_yaz", "sayim fark fazla noksan envanter say onay 197 397", sira=139)
    _e("Kişi sayısı nereden geliyor, nasıl düzeltirim?",
       "Günlük çıkış ekranındaki kişi sayısı öneridir: o şubede sözleşmesinde yemek (kahvaltıda kahvaltı) kalemi olan öğrenci sayısı + personel "
       "sayısı. Personel sayısı aynı ekranda bir kez girilir. O gün sayı farklıysa (gezi, tatil, misafir) kutuya doğrusunu yazıp kaydedin. "
       "Yemekhane ekranlarına öğrenci adı gelmez; yalnız sayı kullanılır.",
       "ymbugun", "yemekhane_yaz", "kisi sayisi ogrenci personel porsiyon kac kisi mevcut", sira=140)

    _e("Kâğıt irsaliyeyle gelen mal nasıl kaydedilir, fotoğrafı eklenir mi?",
       "**Yemekhane › Mal Kabul › Elle giriş**: tedarikçiyi yazın (daha önce mal aldığınız tedarikçiyse üstteki kutudan seçip “Son alımın satırlarını "
       "getir”e basın; malzemeler satır olarak hazır gelir), miktarları irsaliyeden yazın. “İrsaliyenin fotoğrafı” kutusundan fotoğrafı ekleyin "
       "(cepten açtıysanız “fotoğraf çek” seçeneği çıkar; en çok 3). Fotoğraf belgeyle birlikte saklanır, Geçmiş sekmesinde görülür. Program fotoğraftaki "
       "sayıları okumaz; sayıları siz yazarsınız. Fotoğrafı sonradan da ekleyebilirsiniz: Geçmiş'te belgeyi seçip “Bu belgeye fotoğraf ekle”.",
       "ymkabul", "yemekhane_yaz", "kagit irsaliye fotograf resim cek ekle elle giris teslim fisi", sira=141)
    _e("Kâğıt irsaliyeyle girdiğim malın e-İrsaliyesi sonradan geldi. Stok iki kez mi girer?",
       "Hayır – onaylamazsanız girmez. e-İrsaliyeyi **Bekleyen irsaliyeler**'de seçtiğinizde program “bu teslimat daha önce elle / kâğıt irsaliyeyle "
       "girilmiş olabilir” uyarısını ve o kaydı gösterir; altında iki belgenin fark tablosu vardır. Aynı teslimatsa **“Aynı teslimat – e-İrsaliyeyi bu "
       "kayda bağla”** düğmesine basın: stok değişmez, kayıt e-İrsaliyenin numarasını alır. Program kendiliğinden birleştirmez; karar sizindir. "
       "Uyarıya rağmen alttaki “Onayla”ya basarsanız mal ikinci kez girer (yanlışlıkla olduysa Geçmiş'ten geri alın).",
       "ymkabul", "yemekhane_yaz", "e-irsaliye sonradan geldi cift giris iki kez kagit birlestir bagla yerine", sira=142)
    _e("e-İrsaliyeyi yanlış kayda bağladım. Nasıl geri alırım?",
       "**Mal Kabul › Geçmiş**'te kaydı seçin, “Birleştirmeyi geri al”a nedenini yazıp basın. Kayıt eski hâline döner, e-İrsaliye yeniden onay bekler; "
       "stok değişmez. Aşçı yalnız aynı gün kendi yaptığı birleştirmeyi geri alır; eskisi için Muhasebe / Yönetici geri alır.",
       "ymkabul", "yemekhane_yaz", "birlestirme geri al yanlis bagladim e-irsaliye ayir", sira=143)
    _e("e-İrsaliyede yazan miktar ile teslim aldığım farklıysa ne olur?",
       "Stok, sizin teslim aldığınız (saydığınız) miktarla kalır. Fark kaybolmaz: Geçmiş'te belgeyi seçince “e-İrsaliye ile teslim alınan arasındaki "
       "farklar” tablosunda görünür (miktarı farklı kalem, yalnız e-İrsaliyede olan, yalnız elle girilen). Muhasebe fatura geldiğinde bu farklara bakar.",
       "ymkabul", "yemekhane_gor", "fark miktar e-irsaliye teslim alinan eksik fazla tablo", sira=144)

    _e("Yemekhaneye gelen malın faturası geldi. İrsaliyeyle nasıl eşleştiririm?",
       "Faturayı her zamanki gibi **Veri ve ayarlar › Fatura yükle**'den yükleyin. Sonra **Yemekhane › Fatura karşılaştırma › Fatura eşleştirme**'de faturayı seçin. "
       "Faturada irsaliye numarası yazıyorsa program o irsaliyeleri kendisi seçer; yazmıyorsa aynı tedarikçinin son bir haftalık teslimatlarını önerir "
       "(haftalık / aylık faturada kapsanan bütün irsaliyeleri kutudan seçin). Tabloda hangi fatura satırının hangi malzemeyle eşleştiğini, miktar ve "
       "değer farkını görürsünüz. **“Eşleşmeyi onayla”** deyince irsaliyeyle giren malın geçici değeri faturadaki kesin tutara döner; o maldan yapılmış "
       "tüketim ve öbür şubeye aktarılan kısım da kendiliğinden düzelir. Program kendiliğinden eşleştirmez; onay sizindir.",
       "ymfatura", "yemekhane_muhasebe", "fatura irsaliye eslestir karsilastir kesin deger gecici onayla haftalik aylik fatura", sira=145)
    _e("Yemekhanede “Farklar” listesi neyi gösterir? Fark nasıl kapanır?",
       "**Yemekhane › Fatura karşılaştırma › Farklar**: faturası 7 gündür gelmeyen irsaliye, irsaliyesi olmayan fatura, miktar farkı (faturada yazan ile "
       "teslim alınan), fiyat farkı (fatura irsaliyedeki fiyattan pahalıysa), faturada olup irsaliyede olmayan ve irsaliyede olup faturada olmayan kalem. "
       "Fark kendiliğinden kapanmaz: inceleyip **“İncelendi – sorun yok”** ya da **“Sorunlu”** (kısa notla) diye işaretlersiniz. İncelenmemiş farkların "
       "sayısı ana sayfada görünür. Eksik gelen malda faturanın tamamı stoğa yazılır (birim maliyet yükselir); tedarikçiden iade faturası istenir.",
       "ymfatura", "yemekhane_muhasebe", "farklar miktar fiyat farki faturasiz irsaliye irsaliyesiz fatura sorunlu incelendi", sira=148)
    _e("Malın irsaliyesi yok, yalnız faturası var (irsaliye yerine geçen fatura). Stoğa nasıl girer?",
       "**Fatura karşılaştırma › Fatura eşleştirme**'de faturayı seçin; altta **İrsaliyesi olmayan … satırı mal kabule gönder** bölümünden stok olan "
       "satırları seçip gönderin (nakliye, hizmet gibi satırları seçmeyin – onlar gider kalır). Belge Mal kabul › Bekleyen irsaliyeler'e düşer; aşçı "
       "malzemeyle eşleştirip teslim aldığı miktarı onaylayınca stok **faturadaki tutarla, kesin değerle** girer.",
       "ymfatura", "yemekhane_muhasebe", "irsaliye yerine gecer fatura irsaliyesiz mal kabule gonder kucuk alim", sira=149)
    _e("Yemekhanede yanlış irsaliyeyle eşleşen faturanın eşleşmesi geri alınır mı?",
       "**Fatura karşılaştırma**'da faturayı seçin, “Eşleşmeyi geri al” kutusuna nedenini yazıp basın: değerler yeniden geçici olur, fatura satırı fişte "
       "yeniden gider hesabına döner. Eşleşmiş fatura “reddedildi / iptal” diye işaretlenemez; önce eşleşme geri alınır. Eşleşmenin işlendiği ay "
       "kapalıysa önce ay kilidi açılır. Mal kabule gönderilmiş fatura ise Mal kabul › Geçmiş'ten geri alınır.",
       "ymfatura", "yemekhane_muhasebe", "eslesmeyi geri al yanlis irsaliye fatura reddedildi iptal", sira=150)

    _e("Aynı malzemeyi hangi tedarikçi daha ucuza veriyor? Tedarikçi fiyatlarını nasıl kıyaslarım?",
       "**Yemekhane › Fiyatlar › Tedarikçi kıyaslaması**: son altı ayda alınan her malzeme için en ucuz tedarikçi, en ucuz ve en pahalı son fiyat ve aradaki "
       "fark yüzdesi listelenir. Malzemeyi seçince tedarikçi tedarikçi son fiyat, son alım günü, dönem ortalaması (miktara göre ağırlıklı), en düşük ve en "
       "yüksek fiyat görünür. Fiyatlar malzeme kartının biriminde (kg / lt / adet) ve KDV hariçtir: koliyle gelen mal, mal kabulde yazdığınız çarpanla "
       "çevrildiği için koli fiyatı ile kilo fiyatı karışmaz. Faturası eşleşmiş alımda faturadaki kesin fiyat, eşleşmemişte irsaliyede yazan fiyat kullanılır.",
       "ymfiyat", "yemekhane_fiyat", "tedarikci fiyat kiyasla karsilastir ucuz pahali en ucuz hangi firma malzeme fiyati", sira=151)
    _e("Bir malzemenin fiyatı zaman içinde nasıl değişti?",
       "**Yemekhane › Fiyatlar › Fiyat geçmişi**: malzemeyi seçin; son bir yılın alımları tedarikçi tedarikçi çizgi olarak ve altında tablo hâlinde görünür "
       "(gün, tedarikçi, birim fiyat, miktar, fiyatın kaynağı).",
       "ymfiyat", "yemekhane_fiyat", "fiyat gecmisi degisim cizgi grafik zam artis malzeme", sira=152)
    _e("Yemekhane fiyat ikazı ne zaman çıkar?",
       "Son 30 gündeki alımlarda iki durumda: **fiyat artışı** – tedarikçinin fiyatı kendi bir önceki alımından en az %15 arttıysa; **pahalı tedarikçi** – "
       "aynı malzemeyi getiren en ucuz tedarikçinin son fiyatından en az %10 pahalıysa. İkazlar Fiyatlar › İkazlar'da ve sayısı ana sayfada görünür; bilgi "
       "amaçlıdır, bir işlem gerektirmez ve yeni alım yapılmadıkça 30 gün sonra kendiliğinden düşer. Fiyatı belgede yazmayan teslimat kıyasa girmez.",
       "ymfiyat", "yemekhane_fiyat", "fiyat ikazi fiyat artisi pahali tedarikci yuzde uyari zam", sira=153)

    _e("Aylık yemek menüsünü Excel'den nasıl alırım?",
       "**Yemekhane › Menü ve reçeteler › Excel'den menü al**: kurumunuzun aylık menü dosyasını (.xlsx) olduğu gibi yükleyin. Her günün başlık satırında tarih ve "
       "öğün adları (Kahvaltı, Öğle, Salata, İkindi), altında yemek adları olmalıdır; sütunların yeri önemli değildir. “Tarih – Öğün – Yemek” sütunlu düz liste de olur. "
       "Program önce kaç gün ve kaç satır okuduğunu gösterir; yazımı birbirine çok yakın adları (“Kakaolu Kek / Kakolu Kek”) **aynı yemek mi?** diye sorar – "
       "işaretlerseniz tek yemekte birleşir, işaretlemezseniz ayrı kalır. Dosyadaki her gün ve öğün kayıtlı menünün yerine geçer; dosyada olmayan günlere dokunulmaz.",
       "ymmenu", "yemekhane_yaz", "menu excel ice aktar aylik menu yukle yemek listesi ayni yemek mi yakin yazim", sira=154)
    _e("Yemek menüsünü nasıl yazarım, haftayı nasıl kopyalarım, veliye verilecek çıktıyı nereden alırım?",
       "**Yemekhane › Menü ve reçeteler › Menü**: haftayı seçin. “Günün menüsünü yaz / düzelt”te gün ve öğünü seçip yemekleri işaretleyin (listede olmayan adı yazıp "
       "Enter'a basın). “Haftayı kopyala” görünen haftayı seçtiğiniz haftaya aynı günlere kopyalar. Haftanın ya da ayın menüsü “indir (yazdırılabilir)” düğmesiyle "
       "sayfa olarak alınır; tarayıcıdan yazdırılır. Çıktıda yalnız gün, öğün, yemek ve reçetede işaretlediğiniz alerjenler vardır; tutar ve kişi sayısı yoktur. "
       "Menüde kullandığınız öğünleri (kahvaltı, öğle, salata köşesi, ikindi, akşam) Muhasebe / Yönetici aynı sekmedeki “Öğün / bölüm listesi”nden seçer.",
       "ymmenu", "yemekhane_gor", "menu yaz haftalik menu hafta kopyala menu ciktisi yazdir veli alerjen ogun listesi salata kosesi | yemek listesi | yemek menusu hazirla", sira=155)
    _e("Yemek reçetesini nasıl girerim? Reçete önerisi nedir?",
       "Reçeteyi yazmak zorunda değilsiniz: bir yemek günlük çıkışlarda en az **3 kez** piştikten sonra program, kişi başı kullanımın ortancasını 100 kişilik reçete "
       "olarak önerir (**Menü ve reçeteler › Reçete önerileri**). Öneri siz **onaylayana kadar hiçbir hesaba girmez**; onayladıktan sonra Reçeteler sekmesinden "
       "düzeltebilirsiniz. Elle yazmak için **Reçeteler**: yemeği seçin, kaç kişilik yazdığınızı ve o kadar kişi için depodan çıkan miktarları girin; fire yüzdesi "
       "isteğe bağlıdır. Peynir, süt, zeytin gibi tek malzemeli kalemde “1 kişilik” yazıp kişi başı miktarı girin (30 g peynir = 0,030 kg). Reçeteler Excel'den de "
       "alınabilir (aynı sekmenin altındaki içe aktarma). Meyve, mevsim salata gibi malzemesi güne göre değişen kalemi “Malzemesi güne göre değişir” diye işaretleyin.",
       "ymmenu", "yemekhane_yaz", "recete gir recete onerisi ortanca uc pisirim kisi basi gramaj tek malzeme fire alerjen recete excel", sira=156)
    _e("Reçetesi eksik yemekleri nereden görürüm? Kapsam oranı ne demek?",
       "**Menü ve reçeteler › Reçeteler**: yemek listesi, menüde **en çok geçen ve reçetesi olmayan** yemekle başlar; sırayla girerseniz az sayıda reçeteyle menünün "
       "büyük kısmını karşılarsınız. Üstteki “Kapsam” menü satırlarının yüzde kaçının reçeteli olduğunu gösterir. Reçetesi olmayan yemek menüde durur ve çıkışı "
       "girilir; yalnız beklenen tüketim ve porsiyon maliyeti o yemek için hesaplanmaz.",
       "ymmenu", "yemekhane_gor", "recetesi eksik yemekler kapsam orani recetesiz hangi yemegin recetesi yok", sira=157)
    _e("Bugün ekranında menüdeki yemekler neden başta, miktarlar nereden geliyor?",
       "Günlük çıkışta seçtiğiniz gün ve öğünün menüsündeki yemekler listenin başında 📋 işaretiyle gelir (salata köşesi öğleyle birlikte); çıkışı yazılan yemek "
       "üstteki “Menüde” satırında ✅ ile görünür. Miktarlar yemeğin **son pişiriminden** gelir; yemek hiç pişmemiş ama reçetesi varsa **reçeteden**, o günün kişi "
       "sayısına göre hesaplanır. Her iki durumda da miktarı bugüne göre düzeltip kaydedersiniz. Menüde olmayan yemeği de seçebilir ya da yeni ad yazabilirsiniz.",
       "ymbugun", "yemekhane_yaz", "bugun menu hazir gelir miktar receteden son pisirim gunluk cikis menudeki yemek", sira=158)

    _e("Yemeğin günlük ve kişi başı maliyetini nereden görürüm?",
       "**Yemekhane › Maliyet ve tüketim › Maliyet**: tarih aralığını seçin. Her gün için öğün öğün yemek maliyeti, o öğünün kişi sayısı ve kişi başı maliyet "
       "görünür. Yemek maliyeti yalnız **gıda çıkışlarıdır**; temizlik / sarf malzemesi ve fire ayrıca gösterilir, yemek maliyetine katılmaz. Kişi başı = öğünün "
       "maliyeti ÷ o öğünün kişi sayısı; günün kişi başı maliyeti öğünlerin toplamıdır. Altta reçeteli yemeklerin **porsiyon maliyeti** (reçete × güncel ortalama "
       "maliyet) ve önümüzdeki iki haftanın menüsüne göre **beklenen maliyet** yer alır. Faturası henüz gelmemiş malın maliyeti geçicidir, fatura eşleşince kesinleşir.",
       "ymmaliyet", "yemekhane_fiyat", "yemek maliyeti kisi basi maliyet porsiyon maliyeti ogrenci basi gunluk maliyet ogun maliyeti beklenen maliyet", sira=159)
    _e("Tüketim farkı nedir, ikaz ne zaman çıkar?",
       "Reçetesi olan yemeklerde program, reçete × o günün kişi sayısıyla **beklenen** miktarı hesaplar ve aşçının yazdığı **gerçek** çıkışla karşılaştırır "
       "(**Maliyet ve tüketim › Tüketim farkı**). Karşılaştırma son 7 günün toplamı üzerindendir; bir malzemede fark **%10** ve üstündeyse satır ⚠️ ile işaretlenir "
       "ve ana sayfada görünür. Eşiği Muhasebe / Yönetici aynı sekmedeki “İkaz eşiği”nden değiştirir. Reçetede hiç olmayan bir malzeme kullanıldıysa yüzde "
       "hesaplanmaz ama ikaz çıkar. Reçetesiz yemek karşılaştırmaya girmez. Fark hep aynı yöndeyse reçeteyi ya da kişi sayısını düzeltin; ikaz bilgi amaçlıdır, "
       "hiçbir kaydı değiştirmez.",
       "ymmaliyet", "yemekhane_gor", "tuketim farki beklenen gercek recete fark yuzde ikaz esik fazla kullanim kayip", sira=160)
    _e("Haftalık alınacaklar (ihtiyaç) listesini nasıl alırım?",
       "**Maliyet ve tüketim › İhtiyaç listesi**: günleri seçin (hazır gelen: gelecek hafta). Program o günlerin **menüsü × kişi sayısı × reçete** ile gereken "
       "miktarı bulur, depodaki miktarı düşer, asgari stoku ekler ve **alınacak** miktarı gösterir; Excel olarak indirilir. Menüdeki reçetesiz yemekler hesaba "
       "giremez, üstte adlarıyla listelenir. Kişi sayısı öneridir (yemekli öğrenci + personel). Liste yalnız bilgidir; sipariş göndermez, kayıt oluşturmaz.",
       "ymmaliyet", "yemekhane_gor", "ihtiyac listesi alinacaklar siparis listesi haftalik alim ne alinacak menuye gore malzeme ihtiyaci", sira=161)

    _e("Yemeği dışarıdan (yemek şirketinden) alıyoruz; programı nasıl kullanırız?",
       "**Yemekhane › Malzeme ve ayarlar › Depolar**da mutfağı açın (ya da seçin) ve “Yemek nereden geliyor?” sorusunda **Hazır yemek alınıyor**u işaretleyin. Bu "
       "mutfakta depo, mal kabul ve günlük çıkış yoktur; menüde **Hazır yemek** sayfası açılır. Orada her gün yemek şirketinin bıraktığı irsaliyedeki porsiyon "
       "sayılarını ve okulun kişi sayısını yazarsınız; ay sonunda fatura bu sayılarla karşılaştırılır. Menü sayfası aynen kullanılır. Bir şubeniz yemek pişirip öteki "
       "hazır alıyorsa her mutfak kendi kipinde çalışır. İçinde mal duran mutfak hazır yemeğe çevrilemez; önce depo sıfırlanır.",
       "ymporsiyon", "yemekhane_gor", "hazir yemek yemek sirketi catering disaridan yemek sade kip depo tutmuyoruz porsiyon", sira=162)
    _e("Yemek şirketinin günlük irsaliyesini nasıl girerim?",
       "**Yemekhane › Hazır yemek › Günlük irsaliye**: irsaliye numarasını, irsaliyede yazan **porsiyon sayılarını** (kahvaltı, öğle yemeği, salata, ikindi …) ve "
       "okulun o günkü **kişi sayısını** yazıp kaydedin. Kişi sayısı hazır gelir (yemekli öğrenci + personel); o gün farklıysa düzeltin. İrsaliyede un, yağ gibi ek "
       "malzeme yazıyorsa “Ek kalem”e adını ve miktarını yazın. İsterseniz irsaliyenin fotoğrafını ekleyin; el yazısı irsaliyeyi program okumaz, sayıları siz yazarsınız. "
       "Aşçı yalnız bugünün irsaliyesini girer; geçmiş günü Muhasebe / Yönetici girer. Yanlış girilen irsaliye “Geçmiş” sekmesinden nedeni yazılarak iptal edilir ve "
       "doğrusu yeniden girilir.",
       "ymporsiyon", "yemekhane_yaz", "gunluk irsaliye porsiyon sayisi kisi sayisi ek kalem irsaliye fotografi iptal yemek sirketi irsaliyesi", sira=163)
    _e("Yemek şirketinin faturasını nasıl karşılaştırırım? Tablodaki farklar ne demek?",
       "**Hazır yemek › Ay karşılaştırması**: ayı seçin, “Yemek şirketinin faturası”ndan o ayın faturasını **bu aya bağlayın** (fatura önce Fatura yükle'den yüklenmiş "
       "olmalı). Program fatura satırlarını öğün türüne kendisi eşler; anlayamadığı satırı bir kez sorar ve hatırlar. Tabloda her öğün için okulun kişi sayısı, "
       "irsaliyelerin porsiyon toplamı ve faturadaki porsiyon yan yanadır. **Fatura − irsaliye** artıysa yemek şirketi bıraktığı irsaliyelerden fazla porsiyon "
       "faturalamıştır; farkın tutarı yanında yazar. **İrsaliye − kişi** yalnız hem irsaliyesi hem kişi sayısı girilen günlerden hesaplanır. Birim fiyatın önceki aya "
       "göre değişimi de görünür. Faturada porsiyonu yazmayan “ekstra” satırları program doğrulayamaz; irsaliyelere yazdığınız ek kalemlerle yan yana listeler, siz "
       "incelersiniz. Karşılaştırma bilgi amaçlıdır; faturayı ve muhasebe kaydını değiştirmez.",
       "ymporsiyon", "yemekhane_muhasebe", "porsiyon faturasi karsilastirma yemek sirketi faturasi fatura irsaliye farki birim fiyat degisimi ekstra yemek bedeli aya bagla", sira=164)

    _e("Demirbaş zimmeti nasıl verilir, iade ve devir nasıl yapılır?",
       "**Sabit kıymet** sayfasının en altındaki **Zimmet** bölümünde (Okulist Kayıt ve üstü, girişle): “Kıymete göre” listesinden demirbaşı seçin, "
       "“Zimmet ver”de kişiyi (program kullanıcıları, öğretmenler, personel carileri), yeri (şube / oda) ve teslim tarihini yazıp kaydedin; bir kalemde "
       "birden çok adet varsa adet adet farklı kişilere verebilirsiniz. Süren zimmet için **Zimmet / teslim tutanağı** Word ya da yazdırılabilir sayfa "
       "olarak alınır (imza satırlı). Kişi demirbaşı geri verince “İade al”, başkasına geçince “Başka kişiye devret” – eski zimmet kapanır, "
       "geçmişte kalır. “Personele göre” sekmesinde kişinin bütün zimmetleri tek tutanakta. Zimmet amortismanı ve muhasebe kayıtlarını etkilemez.",
       "sabit", "analiz", "zimmet demirbas teslim tutanagi iade devir kimde nerede personel ogretmen sabit kiymet esya bilgisayar", sira=167)
    _e("Öğrenci yoklaması nasıl alınır, devamsızlık özeti nereden görülür?",
       "**Eğitim › Öğrenci yoklaması** (Okulist Kampüs ve üstü; Müdür yardımcısı ve Yönetici yazar). Önce **Sınıf listesi** sekmesinde onaylı "
       "sözleşmeli öğrencileri yoklama sınıfına (5-A gibi) atayın – sözleşmedeki düzeye uyan tek sınıf varsa “Uygun sınıfa kendiliğinden ata” yeter. "
       "**Yoklama al**'da sınıfı, tarihi ve ders saatini seçin; herkes Var olarak başlar, gelmeyeni Yok / Geç / İzinli işaretleyip kaydedin "
       "(sonradan düzeltilebilir). Siz açtıktan sonra aynı sınıf ve saati başkası kaydettiyse program sizinkini yazmaz, yenilemenizi ister. Geçmiş, hafta sonu, tatil "
       "ya da öğretim yılı dışındaki günde onay sorar. Okul değiştiren ya da ayrılan öğrenci listeden düşer; geçmiş yoklaması kalır. **Devamsızlık özeti** öğrenci başına yok (saat ve gün), geç ve izinli sayısını dönem toplamı ya da tarih "
       "aralığıyla verir; sınıf listesi Excel olarak indirilir. Resmî devamsızlık kaydı e-Okul'dadır; veliye bildirim gönderilmez.",
       "yoklama", "egitim_gor", "yoklama devamsizlik ogrenci yok gec izinli ders saati sinif listesi eokul devam | devamsizlik gir | yoklama al | devamsizlik nereye", sira=168)
    _e("Servis güzergâhları, öğrenci ataması ve servis maliyeti nasıl izlenir?",
       "**Eğitim › Servis listesi** (Okulist Kampüs ve üstü; Müdür yardımcısı ve Yönetici yazar). **Güzergâhlar** sekmesinde güzergâhın adını, kapasitesini, yönünü ve "
       "duraklarını yazın. **Öğrenci ataması**nda öğrencileri işaretleyip güzergâha ve durağa atayın; servis ücreti olup güzergâhı olmayanlar ve güzergâhta olup "
       "sözleşmesinde servis kalemi olmayanlar ayrı listelenir. Okuldan ayrılan öğrenci ayrılış gününde kendiliğinden düşer; yalnız servisi bırakan için “Servisi bitir”i "
       "kullanın. **Doluluk**ta kapasiteyi aşan güzergâh kırmızıdır. **Yolcu listesi** yazdırılır; veli telefonu yalnız yetkili kişi seçerse ve velinin servis firmasıyla paylaşım rızası öğrenci kartındaki **Açık rızalar**'da kayıtlıysa yazılır, öbürlerinde boş kalır. "
       "**Gelir ve maliyet** (tutar görme yetkisi olanlar) sözleşmelerdeki servis gelirini güzergâhın aylık maliyetiyle karşılaştırır; maliyeti Muhasebe ya da Yönetici yazar "
       "ya da taşıyıcı firmanın faturalarından önerilen tutarı onaylar. Bu sayfa gelir, gider ya da cari kaydı üretmez.",
       "servis", "egitim_gor", "servis guzergah durak minibus otobus tasima tasiyici kapasite doluluk yolcu listesi servis maliyeti servis ucreti", sira=168.5)




    _e("Taksiti geciken velilere hatırlatma yazısı nasıl hazırlanır?",
       "**Tahsilat › Geciken ve yaklaşan taksitler**: listenin sonundaki **Ödeme hatırlatma yazısı** bölümünde velileri seçin (ya da listedeki hepsini) ve **Seçilenleri tek dosyada "
       "al**'a basın; Word ya da yazdırılacak sayfa iner, her veli ayrı sayfadadır. Yazıda kurum başlığı, veli ve öğrenci, geciken taksitlerin dökümü, toplam, "
       "ödeme bilgisi ve tarih bulunur. Metni Yönetici **Kayıt ayarları › Sözleşme ve senet metni › Veli borç hatırlatma yazısı**'ndan düzenler; yazı nazik "
       "hatırlatmadır, ihtar, faiz ya da yasal işlem ifadesi kabul edilmez. Program SMS ya da e-posta göndermez.",
       "tahsilat", "gor", "hatirlatma yazisi geciken taksit veli borc mektup odeme hatirlatmasi ihtar | borcunu odemeyen | geciken taksit | odemeyen veliler", sira=171)
    _e("Geciken taksit için veliyle yaptığım görüşmeyi ve ödeme sözünü nereye yazarım?",
       "**Tahsilat › Geciken ve yaklaşan taksitler**: listeden velinin satırını seçin, **Görüşme ekle** bölümünde görüşme yolunu, sonucu (ulaşılamadı, ödeme "
       "sözü, itiraz, diğer) ve isterseniz söz verilen tarih ile tutarı yazın. Söz günü gelince ana sayfadaki iş listesinde “Ödeme sözü bugün” görünür. Söz "
       "gününe kadar (o gün dahil) yapılan tahsilat sözü karşılıyorsa söz **tutuldu**, bir kısmı ödendiyse **kısmen tutuldu**, hiç ödeme yoksa **tutulmayan söz** "
       "olur; tutar yazılmadıysa görüşme günündeki geciken tutar esas alınır. Listenin altındaki **Alacak takip defteri** şube ve döneme göre özeti verir; "
       "öğrenci kartında görüşme geçmişi durur. Kayıt silinmez, düzeltme yeni satırla yapılır. Nota sağlık bilgisi ya da özel nitelikli kişisel bilgi "
       "yazmayın. Program veliye ileti göndermez.",
       "tahsilat", "alacak_takip", "alacak takip defteri gorusme odeme sozu soz verdi tutulmayan soz veli arandi ulasilamadi itiraz geciken taksit gorusmesi", sira=171.1)
    _e("Kayıt yenileme oranını ve kimlerin kararsız olduğunu nasıl izlerim?",
       "**Öğrenci Kaydı › Kayıt yenileme › Yenileme durumu ve oranı**: bu dönemin öğrencileri şube ve sınıf başına yenileyen, kararsız, ayrılacak ve "
       "görüşülmedi olarak sayılır. Gelecek dönem sözleşmesi onaylanan öğrenci kendiliğinden **Yeniledi** olur; taslak sözleşme sayılmaz. Öbür öğrencilerde "
       "satırları seçip durumu ve nedeni (ücret, taşınma, başka okul, memnuniyet, mezuniyet / kademe sonu, diğer) yazın. **Yenileme oranı** = yenileyen / "
       "(mevcut − mezun olacak). 12. sınıflar ve bir üst sınıfı kurumda olmayan kademe sonu sınıfları orana girmez. Yönetici aynı ekranda **hedef yenileme "
       "oranı** yazabilir; “Geçen yıl aynı gün” satırı geçen dönemin sözleşme tarihlerinden gelir, veri yoksa “veri yok” yazar. Nota sağlık bilgisi ya da özel "
       "nitelikli kişisel bilgi yazmayın.",
       "kayit", "gor", "kayit yenileme orani takibi kararsiz ayrilacak gorusulmedi yenileyen ogrenci sayisi hedef oran gecen yil ayni gun neden", sira=171.2)
    _e("Birden çok sözleşmeyi, makbuzu ya da cari ekstresini tek seferde nasıl yazdırırım?",
       "Sözleşmeler listesinin ve Tahsilat listesinin (makbuzlar) sonunda **Toplu yazdırma** bölümü vardır: listeden seçin ya da "
       "**Listedeki hepsini seç**'i işaretleyin, **Seçilenleri tek dosyada al**'a basın. Her belge yeni sayfadan başlar; tek Word dosyası ya da tek yazdırılacak "
       "sayfa (tarayıcıdan PDF olarak kaydedilir) iner; ekstrelerde ayrıca her carinin ayrı sayfada olduğu Excel. Bir seferde en çok 200 belge alınır.",
       "kayit", "gor", "toplu yazdir toplu cikti hepsini yazdir sozlesmeler makbuzlar ekstreler tek dosya pdf", sira=172)
    _e("Okul Yılı görünümünde üstteki aylar ne işe yarar?",
       "**Tahsilat** sayfasının üstünde eğitim yılının ayları (Eylül → Ağustos) durur. Bir aya basınca "
       "sayfanın tarih süzgeci o ayın ilk ve son gününe geçer; açık sekmede tarih süzgeci yoksa ilgili sekme açılır (Tahsilat listesi, Hesap defteri, Cari "
       "ekstresi, Ödeme araçları). Aynı aya yeniden basmak ya da **Bütün ayları göster** süzgeci kaldırır; oklar önceki ve sonraki eğitim yılını gösterir. "
       "Altı çizili ay içinde bulunulan aydır. Görünüm **Ayarlar › Görünüm › Renk düzeni**'nden seçilir.",
       None, "gor", "yil seridi ay seridi aylar kilit kapali ay suzgec okul yili gorunumu eylul agustos", sira=180)
