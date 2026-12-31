"""Program içi yardım: “Soru sor” kutusunun bilgi kaynağı ve araması.

Yapay zekâ ve internet KULLANILMAZ: soru bu dosyadaki hazır yanıtlarla, kelime eşleşmesiyle karşılaştırılır; hiçbir veri dışarı çıkmaz.
Her yanıt: soru (başlık), yanıt (kısa adımlar), sayfa (menü anahtarı – “o sayfaya git” düğmesi için), izin (yanıtı görebilecek yetki;
None = herkes, "analiz_kipi" = gider analizi / bütçe sayfaları), kelimeler (aramada ek eşleşme için).
Yanıt bulunamayan sorular (modül açıkken) kayıt veri tabanına yazılır; Yönetici görür ve içeriği buna göre geliştirir.
"""
import re
import unicodedata
from pathlib import Path

_TR = str.maketrans("ıİşŞğĞüÜöÖçÇâÂîÎûÛ", "iisSgGuUoOcCaAiIuU")
ETKISIZ = set("nasil ne nerede neden nicin mi mu ve veya ile icin bir bu su o da de ki ya en cok daha gibi kadar var yok olur olmaz yapilir yaparim "
              "yapabilirim edilir ederim hangi kim neyi nereden istiyorum lazim gerek gerekiyor olarak ben biz benim nedir".split())
_ON_BIR = re.compile(r"(?<!\d)\d{11}(?!\d)")

Y = []          # (soru, yanit, sayfa, izin, kelimeler)


# veri: yanıtın anlattığı özellik bir veri dosyasına bağlıysa (dosya yoksa – ör. Okulist Analiz kopyası – yanıt gösterilmez)
VERI_DOSYALARI = {"meslek_kodlari": Path(__file__).resolve().parent / "sablon" / "meslek_kodlari.json"}


# Okulist Analiz (düzey 0) karşılıkları (15.12.2026): düzey 0 kullanıcısı ücretli bölüm, sunucu ya da ağ sözü görmez. Düzey ≥ 1'de
# metinler aynen. (eski, yeni) çiftleri yanıtın tek bir dize satırındaki parçadır.
DUZEY0 = (
    ("(örn. “▸ KAYIT · 2”)", "(örn. “▸ BÜTÇE VE ANALİZ · 6”)"),
    ("sürerse hangi sayfada olduğunu yöneticinize bildirin.", "sürerse hangi sayfada olduğunu not edip programı size veren kişiye bildirin."),
    ("(kayıt modülü açıksa onaylı sözleşme, değilse son girilen kayıt sayısı)", "(son girilen kayıt sayısı)"),
    ("Ay kapanışında program hatırlatır; yönetici istediğinde", "Yönetici istediğinde"),
    ("rapor açılmaz. Kayıt modülü açıkken sayfayı yalnız Yönetici kullanır.", "rapor açılmaz."),
    (" (sunucu bilgisayarda giriş yapmadan da olur; başka bilgisayardan giriş gerekir)", ""),
)
# Düzey 1–2 (Okulist Kayıt / Kampüs) karşılıkları: muhasebe bölümü (mizan, ay kapanışı, gider belgeleri) menüde yoktur
DUZEY12 = (
    ("Ay kapanışında program hatırlatır; yönetici istediğinde", "Yönetici istediğinde"),
    ("Hiç ay kapatılmışsa ya da Luca / e-fatura aktarımı ", "Kapatılmış ay varsa, fatura listesi verilmişse ya da aktarım "),
    (" Kapatılmış aya tarihli fatura, ay kapandıktan sonra yüklendiyse stoğa cari ve mizandaki işlem günüyle (ilk açık gün) "
     "girer; ay kapanmadan önce yüklenmişse kapalı ayda kalır, stoğa alınmaz.", ""),
)
# Düzey 0'da hiç gösterilmeyen sorular (kullanıcı adıyla giriş, roller, telefon / sunucu, ücretli tabloların içe aktarımı)
# Yalnız düzey 0'da gösterilenler (üst düzeylerde kullanıcı hesabı ve kayıt yedeği vardır; yanıtları ayrıdır)
DUZEY0_SORULARI = ("Okulist Analiz'in giriş şifresini unuttum", "Okulist Analiz'de yedek")
DUZEY1_SORULARI = ("Programa nasıl giriş yapılır", "Şifremi unuttum", "Telefondan nasıl kullanılır", "Excel ya da CSV dosyasından toplu veri",
                  "Aynı anda kaç kişi kullanabilir", "Başka bilgisayardan nasıl girilir")


def _e(soru, yanit, sayfa=None, izin=None, kelimeler="", veri=None, sira=None):
    Y.append({"soru": soru, "yanit": yanit.strip(), "sayfa": sayfa, "izin": izin, "kelimeler": kelimeler, "veri": veri,
              "sira": len(Y) if sira is None else sira})
_e("Menüde aradığım sayfayı bulamıyorum; sık kullandığım sayfayı nasıl öne alırım?",
   "Menü bölümleri açılır-kapanır: bulunduğunuz sayfanın bölümü açık gelir, diğerleri kapalıdır; kapalı bölümün başlığında kaç sayfa içerdiği yazar "
   "(örn. “▸ KAYIT · 2”). Başlığa basınca bölüm açılır. Sık kullandığınız sayfadayken menünün altındaki **☆ Bu sayfayı sık kullanılanlara ekle** "
   "düğmesine basın; sayfa menünün en üstündeki **Sık kullanılanlar** bölümüne sabitlenir (en çok 6 sayfa, yalnız sizin hesabınızda). "
   "Çıkarmak için aynı yerde **★ Sık kullanılanlardan çıkar**. Bir sayfayı adıyla bulmak için bu Yardım sayfasında sorabilirsiniz.",
   kelimeler="menu sayfa bulamiyorum kayboldu sik kullanilan favori sabitle bolum kapali acilir", sira=3)
_e("Klavye kısayolları",
   "- **/** (bölü): üstteki **arama kutusuna** geçer.\n"
   "- **Alt + N**: sayfanın **yeni kayıt** işini açar (➕ ile başlayan ilk düğme ya da “Yeni …” sekmesi).\n"
   "- **Ctrl + Enter**: açık formu **kaydeder** (imleç bir formdaysa onun düğmesi; formsuz sayfada yalnız tek kaydetme düğmesi varsa).\n\n"
   "Bir yazı kutusunun içindeyken **/** ve **Alt + N** yazıya karışmasın diye çalışmaz. Ctrl + Enter, sayfada birden çok kaydetme düğmesi "
   "varsa yanlış düğmeye basmamak için hiçbir şey yapmaz; o durumda düğmeye tıklayın. Telefonda kısayol yoktur. Yeni kaydı olmayan sayfalarda (raporlar, "
   "ana sayfa, analiz sayfaları gibi) **Alt + N** bir şey yapmaz.",
   kelimeler="klavye kisayol kisa yol tus tusu alt n ctrl enter bolu arama hizli kaydet", sira=5)
_e("Program açılmıyor, ne yapmalıyım?",
   "1. Program zaten açık olabilir: tarayıcıdaki Okulist sekmesine bakın; yoksa birkaç saniye bekleyip kısayola yeniden basın.\n"
   "2. Bilgisayarı yeniden başlatıp bir kez daha deneyin.\n"
   "3. Program klasörü çok uzun bir yoldaysa (iç içe klasörler) kısa bir yere taşıyın, örneğin `D:\\Okulist`.\n"
   "4. Yine açılmıyorsa `Sistem\\veri\\program.log` dosyasını programı size veren kişiye iletin; hatanın nedeni orada yazar.\n"
   "5. Program bu bilgisayarda hiç açılmadıysa Windows indirilen ZIP'i ileti göstermeden durdurmuş olabilir: ZIP dosyasına sağ tıklayın, **Özellikler**'de "
   "“Engellemeyi kaldır” kutusunu işaretleyip Tamam'a basın, sonra ZIP'i yeniden bir klasöre çıkarın.\n\n"
   "Verileriniz `Sistem\\veri` klasöründedir; programı silip yeniden kurmadan önce bu klasörü kopyalayın.",
   kelimeler="acilmiyor calismiyor baslamiyor donuyor hata kisayol log | program acilmiyor | program calismiyor | program baslamiyor", sira=9.1)
_e("Sayfayı nasıl yazdırırım?",
   "Belgelerin (rapor, ekstre, fatura görüntüsü gibi) kendi **Word**, **Excel** ya da yazdırılabilir sayfa düğmesi vardır; önce onu kullanın. "
   "Ekrandaki sayfayı olduğu gibi basmak için tarayıcıda **Ctrl + P**'ye basın; menü ve düğmeler çıktıya girmez. Uzun tabloların yalnız ekranda "
   "görünen satırları basılır; tamamı için sayfadaki **Excel olarak indir** düğmesini kullanın. Yazıcı listede yoksa hedef olarak “PDF olarak kaydet”i "
   "seçip dosyayı sonra yazdırabilirsiniz.",
   kelimeler="yazdir yazici cikti pdf ctrl p kagit | yazicidan cikti | cikti alamiyorum | sayfayi yazdir", sira=9.2)
_e("Üstteki arama kutusuna tutar yazabilir miyim?",
   "Evet. **12.500** ya da **12500** yazarsanız kuruşu ne olursa olsun o tutardaki kayıtlar, **12.500,50** yazarsanız yalnız tam o tutar bulunur. "
   "Fatura numarası, firma adı ve sayfa adı da aynı kutudan aranır. Bulunan bölümler ayrı sekmelerde gelir.",
   kelimeler="arama kutusu tutar ara rakam para bul fatura no | tutar ara | tutarla arama", sira=9.3)
_e("Okulist Analiz'in giriş şifresini unuttum",
   "Programın kurulu olduğu bilgisayarda `Sistem\\veri` klasörüne `sifre_sifirla.txt` adlı boş bir dosya koyup programı yeniden açın. Program şifreyi "
   "kaldırır, dosyayı siler ve yeni bir şifre belirlemenizi ister; yüklediğiniz faturalar ve girdiğiniz bilgiler olduğu gibi kalır. Şifreyi biliyor ama "
   "değiştirmek istiyorsanız: **Ayarlar › Şifre ve yedek › Giriş şifresi**. Art arda 5 yanlış denemede giriş 5 dakika bekler.",
   "ayarlar", "analiz_kipi", "sifre parola unuttum sifirlama degistir giremiyorum kilit | sifremi unuttum | sifre degistirme", sira=9.4)
_e("Okulist Analiz'de yedek nasıl alınır, nasıl geri yüklenir?",
   "Girdiğiniz bilgiler (kurum bilgileri, grup ve şube düzeltmeleri, ikaz notları, kurallar) her değişiklikte kendiliğinden yedeklenir. Dosyayı kendiniz "
   "almak için **Ayarlar › Şifre ve yedek › Yedekleme** bölümünde **Yedeği indir**'e basın ve USB bellek gibi başka bir yerde saklayın. Geri dönmek için "
   "aynı yerdeki **Yedekten geri yükle**'yi açın. Faturalar bu yedeğe girmez, XML dosyalarından yeniden okunur; XML dosyalarını da ayrıca saklayın.",
   "ayarlar", "analiz_kipi", "yedek yedekleme geri yukleme kopya usb kayboldu | yedek", sira=9.5)
_e("Tablonun üstündeki indirme (CSV) düğmesi neden yok, tabloyu nasıl indiririm?",
   "Tabloların sağ üstünde arama ve tam ekran düğmeleri vardır; CSV indirme düğmesi güvenlik nedeniyle kaldırıldı (bir hücredeki “=…” ile "
   "başlayan yazı Excel'de formül olarak açılabiliyordu). Tabloyu indirmek için sayfadaki **Excel olarak indir** düğmesini kullanın; o dosyada "
   "böyle yazılar düz metin olarak yazılır.", kelimeler="csv indir download tablo excel dugme kayboldu | excel indir | excele aktar | excel olarak indir", sira=8)
_e("Program İngilizce uyarı veriyor ya da tabloda “None” yazıyor",
   "Tablolarda boş hücre boş görünmelidir. İngilizce bir yazı ya da “None” görürseniz sayfayı yenileyin (F5); sürerse hangi sayfada olduğunu yöneticinize bildirin.",
   kelimeler="ingilizce none please fill hata yazi", sira=10)

# ---------------------------------------------------------------- gider analizi / bütçe
_e("Fatura nasıl yüklenir?",
   "Veri ve ayarlar › **Fatura yükle**: e-Fatura XML, UBL (.ubl – bazı entegratörlerin verdiği aynı içerik) ya da ZIP dosyalarının bulunduğu klasörü seçin. Program faturaları okur, gruplar ve analizleri hazırlar. "
   "Aynı fatura ikinci kez yüklenirse yinelenmez.", "yukle", "analiz_kipi", "xml ubl zip efatura yukleme klasor | fatura yukleme | xml yukleme | faturalari yukle", sira=11)
_e("Kira ve diğer sözleşmelerin bitiş / artış tarihini nasıl takip ederim?",
   "Bütçe ve analiz › **Sözleşme ve kira takvimi**: sözleşmenin adını, türünü, başlangıç – bitişini, yenileme / artış tarihini, artış kuralını ve bugünkü "
   "bedelini (KDV hariç) girin. Bitişe ya da artışa 60 gün kala (süre sayfanın altından değişir) Ana sayfa'da uyarı çıkar; tarihi geçen kayıt “süresi doldu” "
   "ya da “artış tarihi geçti” olur. Artış oranını siz yazarsınız; program beklenen yeni bedeli ve hesap dönemine düşen ek gideri hesaplar – yalnız bilgidir, "
   "bütçe planını değiştirmez. Sözleşme yenilenince **Yenilendi** ile yeni dönemi ve bedeli girin; eskisi Geçmiş'te kalır. Faturasız (stopajlı) kirada bedeli brüt yazın.",
   "sozlesmetakvimi", "analiz_kipi", "kira kontrat sozlesme bitis artis yenileme zam tufe bakim sigorta takvim hatirlat | kira artisi | kira sozlesmesi | sozlesme takvimi", sira=12.5)
_e("Programı kendi verimi yüklemeden deneyebilir miyim (örnek okul)?",
   "Evet. **Örnek okulla gez** düğmesi hayali bir okulun faturalarıyla analiz ve bütçe sayfalarını açar. Düğme, henüz fatura yüklenmemişken Ana sayfa'da, "
   "her zaman da bu Yardım sayfasının üstündedir. Örnek veri ayrı bir yerde durur: kendi verinize, yedeğinize karışmaz. Her sayfanın üstünde “Örnek veri” "
   "şeridi görünür; şeritteki **Örnekten çık** düğmesi kendi verinize döndürür ve örneği siler. Örnekteyken fatura yükleme, Ayarlar ve Şube raporu kapalıdır; "
   "indirilen dosyaların adında ÖRNEK yazar. Tarayıcı sayfası yenilenirse (F5) örnekten çıkılmış olur.",
   None, "analiz_kipi", "ornek okul deneme demo hayali veri gez tanima | ornek okulla gez | ornek okul | ornek veri | ornekten cik", sira=11.5)
_e("Bir faturanın grubu ya da şubesi yanlış; nasıl düzeltilir?",
   "Bütçe ve analiz › **Kalemler** ya da **Faturalar** sayfasında satırı bulun, grubunu / şubesini değiştirin. Kalıcı kural için Veri ve ayarlar › **Gruplar**'da firma ya da kalem "
   "kuralı tanımlayın; sonraki faturalar kendiliğinden doğru gruba düşer.", "gruplar", "analiz_kipi", "grup sube yanlis kural gruplama degistir", sira=12)
_e("Başa baş öğrenci sayısı ve öğrenci olasılıkları nerede?",
   "Bütçe ve analiz › **Bütçe – Gerçekleşen › Özet ve kayıt takibi**'nde, kayıt takibinin altında: planlamadaki Düşük / Beklenen / Yüksek öğrenci "
   "sayısı ve kârı, yanında bugünkü kesin kayıt (kayıt modülü açıksa onaylı sözleşme, değilse son girilen kayıt sayısı) ve o kayıtla kâr. "
   "Altındaki satır başa başa kaç öğrenci kaldığını ya da başa başın kaç öğrenci üstünde olduğunuzu yazar. Bugünkü kâr, Beklenen kârına "
   "kayıt farkı × öğrenci başı katkı eklenerek bulunur (katkı planın Beklenen ile Düşük olasılığı arasındaki farktan). Plan dosyası "
   "olasılık taşımıyorsa (eski planlama sürümü) bölüm görünmez; planı planlamadan yeniden indirip yükleyin.",
   "takip", "analiz_kipi", "basabas ogrenci olasilik senaryo dusuk beklenen yuksek kar kesin kayit", sira=17)
_e("Şube raporu nasıl gönderilir? Şubeler paneli gelen raporları nasıl açar?",
   "**Şubede:** **Veri ve ayarlar › Şube raporu › Rapor gönder**'de bu bilgisayarın **kurulum numarası** yazar; numarayı Şubeler panelini "
   "kullanan yöneticiye bir kez bildirin. Sonra **Raporu üret** ve **Rapor dosyasını indir**. Dosya (.mrkz, birkaç KB) bu numarayla şifrelidir; "
   "e-posta ya da kurumunuzun kullandığı yolla gönderin. Ay kapanışında program hatırlatır; yönetici istediğinde istediğiniz an yeniden "
   "üretebilirsiniz. Dosyaya yalnız toplamlar ve sayılar girer: gider gruplarının aylık toplamları, kurum sayıları, bütçe özeti, öğrenci "
   "sayısı ve tahsilat durumu (bakiyesi biten öğrenci sayısı ve ödeme dilimleri), nakit durumu ve tahmini, göreve göre personel sayısı ve "
   "ortalama ücret. Fatura içeriği, firma adı, öğrenci / veli / personel adı ve taksit ayrıntısı girmez.\n\n"
   "**Şubeler panelinde:** aynı sayfanın **Şubeler paneli** sekmesinde **Şubeler ve kurulum numaraları** listesine her şubenin adını ve "
   "kurulum numarasını yazın. Gelen dosyaları **Gelen rapor dosyaları**'na sürükleyip **Raporları aç**'a basın: her dosya kendi şubesinin "
   "numarasıyla açılır, şubeler tek tabloda yan yana görünür; ayrıntı ve Excel aşağıdadır. Şubenin programı başka bir bilgisayara taşınırsa "
   "kurulum numarası da değişir: şubeden yeni numarayı alıp listedeki kaydı güncelleyin. Önceki sürümde kodla tanımlanan şubelerin kodlu "
   "dosyaları açılmaya devam eder. Numara yanlışsa ya da dosya bozulmuşsa rapor açılmaz. Kayıt modülü açıkken sayfayı yalnız Yönetici kullanır.",
   "merkez", None, "sube rapor gonder yonetici panel kurulum numarasi sifre kurum ozet disari aktar yedek dosya", sira=18)
_e("Şubeler nasıl ayrılır? Bir faturanın şubesi neden “Şubesi belirsiz”?",
   "Bir vergi numarasıyla birden çok şube işletiyorsanız şubelerinizi **Veri ve ayarlar › Kurum bilgileri › Şubeler**’de bir kez tanımlayın (sunucu bilgisayarda giriş yapmadan da olur; başka bilgisayardan giriş gerekir): yalnız "
   "**şube adları** yeter. İsterseniz şubenin adresini (il / ilçe / mahalle, listeden) ve faturalarda geçen birkaç kelimeyi (kampüs adı, "
   "sokak adı; virgülle) ekleyin. **Kaydet**’e, sonra **Şubelere ayır**’a basın. Program her faturanın kurumunuza ait metninde (not, kalem "
   "açıklaması, teslimat ve alıcı adresi; satış faturasında sizin adresiniz – öğrencinin / velinin bilgisi asla) bu bilgileri arar: tek bir "
   "şube bulunursa o şubeye yazar; bulunamazsa ya da iki şube birden geçiyorsa fatura **Şubesi belirsiz** olur ve size sorulur. Kurumun her "
   "faturada geçen resmî unvanı ipucu sayılmaz; ilçe zayıf bir ipucudur. Belirsiz faturaları **Faturalar** sayfasındaki **Şubesi belirsiz "
   "faturalar** listesinden seçip toplu olarak şubeye yazın; “Bu firmanın faturaları hep bu şubeye” kutusunu işaretlerseniz o firmanın şube "
   "bulunamayan faturaları bundan sonra kendiliğinden o şubeye gider (fatura açıkça başka şubeyi gösterirse fatura kazanır). Satış faturası "
   "numaranızın ilk üç hanesi (seri) şubeye göre ayrıysa seriyi aynı bölümde şubesine bağlayın. Elle şubesini verdiğiniz faturalara "
   "dokunulmaz. Şube tanımlamadığınız kurum tek ad altında kalır. Önceki sürümde şubelere ayrılmış kurumun faturaları siz şubeleri "
   "tanımlayıp **Şubelere ayır**’a basana kadar bugünkü şubelerinde kalır; önce fatura klasörünüzü **Fatura yükle › Klasörden oku** ile "
   "bir kez yeniden okutursanız satış faturaları da en iyi biçimde ayrılır.",
   "kurum", None, "sube ayir ayrim kampus adres mahalle ilce belirsiz firma kurali seri tanimla kurum vergi numarasi subelere ayir", sira=19)
_e("Geçmiş yılın faturalarını şubelere nasıl ayırırım? (şube listesi yükleme)",
   "Eski faturalarda şube yazmıyorsa muhasebe programınızdan her şube için **fatura numarası ve firma adı** listesini (Excel ya da CSV) alın. "
   "**Veri ve ayarlar › Kurum bilgileri › Şubeler**’de **Geçmiş faturaların şube listesi** bölümünü açın, şubeyi seçin ve o şubenin dosyasını yükleyin "
   "(şablonu da oradan indirebilirsiniz; “Fatura No” zorunlu, “Firma” ve “Firma Vergi No” isteğe bağlı; “Belge No”, “Cari Adı” gibi başlıklar "
   "da tanınır). Program faturayı numarasıyla bulur, firma adıyla doğrular ve önce ne olacağını gösterir: kaç fatura o şubeye yazılacak, "
   "kaçında fatura metni başka şubeyi gösteriyor (liste geçerlidir), hangi satırlar neden yazılmayacak (yüklü değil, firma adı tutmuyor, "
   "aynı numara iki firmada, başka şubenin listesinde de var). Düğmeye basınca yazılır. Elle şube verdiğiniz faturalara dokunulmaz; listeden "
   "gelen şubeyi **Şubelere ayır** da değiştirmez. Her şube için aynı işlemi yapın. Bir firmanın listelerdeki bütün faturaları aynı şubedeyse "
   "program “bu firmanın faturaları hep bu şubeye” kuralını önerir; onaylarsanız o firmanın şubesi bulunamayan faturaları o şubeye gider. "
   "Yanlış şubeyi seçerek yüklediyseniz aynı bölümde **Bu şubenin listesini geri al** ile o listeyi geri alın (faturalar yeniden ayrılır), "
   "sonra doğru şubenin listesini yükleyin. Yalnız alış faturaları içindir.",
   "kurum", None, "geri al yanlis sube sube listesi gecmis yil fatura numarasi liste yukle import excel csv cari firma adi subeye ayir eski faturalar", sira=21)
_e("Reddedilen, iptal edilen ya da yanlış gelen bir fatura analizden nasıl çıkarılır?",
   "Bütçe ve analiz › **Faturalar**: faturanın satırına tıklayın; açılan ayrıntıda **Fatura durumu**'nu “Reddedildi” ya da “İptal” yapıp **Durumu kaydet**'e basın. "
   "Fatura bütün analizlerden çıkar; faturalar yeniden yüklense de işaret korunur. Geri almak için durumu “Geçerli” yapın.\n\n"
   "Çok sayıda fatura için aynı sayfadaki **Reddedilen / iptal faturalar** bölümüne e-fatura sisteminizden indirdiğiniz durum listesini (Excel / CSV) "
   "bırakın; program yerine yenisi kesilmiş olabilecek fatura çiftlerini de önerir. Faturanın yalnız bir satırı dışarıda kalacaksa: Bütçe ve analiz › **Bütçe tablosu** › "
   "Beklenen gider tablosunda hesap kodunu ve satırı seçip **İstisnai olarak analiz dışı bırak**.",
   "faturalar", "analiz_kipi", "reddedildi iptal haric analiz disi cikar kaldir mukerrer cift yanlis hatali gecersiz durum listesi", sira=22)
_e("İade faturası hangi alış faturasına ait? Alış faturası iptal edilir mi?",
   "İade faturası **eksi tutarla** girer ve o firmanın giderini azaltır; alış faturası **iptal sayılmaz** (iki belge ayrı ayrı geçerlidir, "
   "iptal sayılsaydı tutar iki kez düşerdi). Okulun tedarikçiye kestiği iade faturası da satış değil, alış iadesi olarak işlenir.\n\n"
   "Hangi alışa ait olduğu **yalnız bilgi** olarak gösterilir: Bütçe ve analiz › **Faturalar** sayfasındaki “İade faturaları ve ilgili olabilecek alış "
   "faturaları” bölümünde ve fatura ayrıntısında. Dayanak, faturadaki referans numarası ya da aynı firmanın benzer kalemli önceki faturasıdır.",
   "faturalar", "analiz_kipi", "iade alis iptal eslestirme referans geri gonderme tedarikci", sira=23)
_e("Bütçe ile gerçekleşen nerede karşılaştırılır?",
   "Bütçe ve analiz › **Bütçe – Gerçekleşen**: aylık bütçe, gerçekleşen gider ve fark. Bütçe kalemleri Bütçe ve analiz › **Bütçe tablosu**'ndadır. Bütçeyi aşan kalem için "
   "ana sayfada ve gider belgesi kaydında uyarı çıkar.", "takip", "analiz_kipi", "butce gerceklesen asim sapma plan", sira=24)
# ---- ders planı, norm kadro ve maliyet soruları
_e("İaşe giderinde yalnız malzeme mi var, yemekhane personeli de giriyor mu?",
   "**İaşe ve yemek giderleri (740.03)** yalnız yiyecek ve yemek malzemesi / hizmet alımıdır. Aşçı ve aşçı yardımcısı gibi yemekhane "
   "çalışanlarının ücreti iaşeye girmez; personel gideridir (Kayıt Ücreti planlamasında **Personel** sayfasında, programda "
   "beyanname verisinde). Böylece yemeğin malzeme maliyeti ile mutfak personeli maliyeti ayrı görülür.",
   "kayitucreti", "analiz_kipi", "iase yemek gideri malzeme personel asci yardimci yemekhane personel gideri 740.03 ayrim", sira=25)
_e("Norm kadrodaki ders planı bizim okulun programından farklı – girmeli miyim, nasıl ilerlemeliyim?",
   "Evet, ders planını **kendi okulunuzun programına göre** girin (gerekirse eğitim biriminizin yönlendirmesiyle). Varsayılan saatler "
   "merkezî (MEB) programdan gelir; yeşil hücreler değiştirilebilir. Merkezî programın dışında kalan ya da haftalık toplamı tutmayan "
   "derslerde program uyarı verir; uyarı kaydı engellemez, yalnız kontrol etmeniz içindir. Norm kadro ve öğretmen ihtiyacı girdiğiniz "
   "plana göre hesaplanır.",
   "kayitucreti", "analiz_kipi", "ders programi ders plani norm kadro farkli okul kendi program merkezi zumre girmeli miyim uyari", sira=26)
_e("Norm kadro açığı nasıl silinir / ücrete eklenmemesi için ne yapmalıyım?",
   "Kayıt Ücreti planlamasında **Varsayımlar** sayfasının altındaki **Tüm parametreler (nadiren değişenler dahil)** bölümünü açın; "
   "**Norm kadro açığının maliyetini ücrete ekle** seçeneğini **Hayır** yapın. Açık yine Norm kadro sayfasında görünür (bilgi olarak), "
   "ama maliyeti ücret hesabına girmez. Açığı gerçekten kapatmak için eksik saatleri karşılayacak personeli Personel sayfasına ekleyin.",
   "kayitucreti", "analiz_kipi", "norm kadro acigi sil kapat ucrete ekleme maliyet tum parametreler ileri seviye ayar", sira=27)
_e("Varsayımlar'daki ileri seviye ayarlar (tikler) nerede, neyi değiştirir?",
   "Kayıt Ücreti planlamasında **Varsayımlar** sayfasının altındaki **Tüm parametreler (nadiren değişenler dahil)** bölümündedir. Burada "
   "yılda bir değişmeyen ayarlar durur: hedef kâr marjları, fiyat yuvarlama, **norm kadro açığının maliyetini ücrete ekleme**, yıllık ders "
   "haftası, bordro katsayıları gibi. Her yıl güncellenmesi gerekenler (enflasyon, asgari ücret) sayfanın üstündeki **Bu yıl "
   "güncellenecekler** kartındadır. Bir ayarı değiştirince sonuç sayfaları hemen yeniden hesaplanır.",
   "kayitucreti", "analiz_kipi", "varsayimlar ileri seviye ayar tik tum parametreler nadiren degisen gelismis norm kadro marj yuvarlama", sira=28)
_e("Okulist'in yeni sürümünden nasıl haberim olur? Program internete bağlanıyor mu?",
   "Okulist Analiz, Kayıt ve Kampüs açılınca günde en çok bir kez, arka planda GitHub'daki son yayımlanmış sürüme **bakar** (yalnız okur; kurumunuzla, "
   "verinizle ya da bilgisayarınızla ilgili **hiçbir bilgi gönderilmez**; bağlantı yoksa sessizce geçer). Yeni sürüm varsa ana sayfada "
   "“Okulist V.x.y yayımlandı” kutusu çıkar: **Güncellemeyi indir** ile paketi indirin, **Ayarlar › Program güncelleme**'den kurun; "
   "verileriniz korunur. **Kapat** o sürümün kutusunu kaldırır. Denetimi istemiyorsanız Ayarlar › Program güncelleme'de **Yeni sürümü "
   "açılışta denetle** tikini kaldırın. Okulist Tam'da bu denetim yoktur; güncelleme size ayrıca ulaştırılır.",
   "ayarlar", "analiz_kipi", "yeni surum guncelleme haber github indir internet baglanti denetle acilista okulist analiz", sira=29)
_e("Bu dönemin beklenen gideri nasıl hesaplanıyor? Enflasyon nereden geliyor?",
   "Bütçe ve analiz › **Bütçe tablosu** › Bu dönemin beklenen gideri'nde her hesap kodu için: **netleşen aylar** (faturası gelmiş aylar) + "
   "**geçen yılın kalan ayları × aylık enflasyon artışı**. Örnek: geçen yılın Aralık gideri 1.000 TL, oran %30 ise bu Aralık için 1.300 TL "
   "beklenir. Oran, Ayarlar'daki kur bölümünden alınan son **(ÜFE + TÜFE) / 2** değeridir (on iki aylık ortalamalara göre); yeni giriş alanı "
   "yoktur. ÜFE / TÜFE hiç alınmadıysa program kalemin kendi değişimini kullanır ve ekranda bunu yazar. Tek seferlik olabilecek yeni kalem "
   "yıla çarpılmaz. Öğrenci sayısının etkisi ve gelecek yılın (bütçe yılı) tahmini burada yoktur; onlar Kayıt Ücreti planlamasında hesaplanır. "
   "Bütçe – Gerçekleşen'in dönem sonu tahmini de aynı hesaptan gelir. Planın faturadan gelmeyen tahmini kalemleri (tahsil edilemeyen alacak, "
   "yıl içi ayrılış) orada ayrı bölümdedir: farka girmez, dönem sonunda plan tutarıyla sayılır.",
   "butce", "analiz_kipi", "beklenen gider tahmin enflasyon ufe tufe donem sonu kalan aylar artis hesap", sira=30)
_e("Bu dönem yeni çıkan bir gider neden yıla çarpılmadı? “Tek seferlik olabilir” ne demek?",
   "Bütçe ve analiz › **Bütçe tablosu** › Bu dönemin beklenen gideri'nde, geçen dönemde hiç gideri olmayan kalem şöyle hesaplanır:\n"
   "- Gerçekleşen aylardan **yalnız birinde** görüldüyse (ör. bir kerelik alım) **yıla çarpılmaz**: beklenen = gerçekleşen. Örnek: kesim ayı "
   "Ekim, kalem yalnız Eylül'de 120.000 TL → beklenen 120.000 TL (eskiden 120.000 × 12 ÷ 2 = 720.000 TL).\n"
   "- **İki ya da daha çok ayda** görüldüyse gerçekleşen yıla oranlanır (× 12 ÷ gerçekleşen ay sayısı). Örnek: Eylül ve Ekim'de toplam "
   "10.000 TL → 60.000 TL.\n"
   "- Henüz **tek gerçekleşen ay** varsa (kesim Eylül) yıla oranlanır ama yine işaretlenir.\n\n"
   "İşaretli kalemler tabloda “Büyümenin dayanağı” sütununda ve tablonun altında **“tek seferlik olabilir”** diye yazar; Kayıt Ücreti "
   "planlamasına da bu notla gider. Kalem aslında her ay sürecekse planlamada ayrıntılı girişte tutarını elle yazabilirsiniz.",
   "butce", "analiz_kipi", "tek seferlik yeni kalem yillik carpma oranlama beklenen gider bir kerelik alim abartili tahmin", sira=31)
_e("Personel maliyeti ve beyanname (muhtasar) nereden yüklenir?",
   "Bütçe ve analiz › **Personel**: Muhtasar ve Prim Hizmet Beyannamesi dosyasını yükleyin. Personel adları kısaltılarak saklanır; kimlik numarası saklanmaz.",
   "personel", "analiz_kipi", "muhtasar beyanname bordro maas sgk personel", sira=32)
_e("Şubelerim tek SGK işyeriyle beyan ediliyor; personel neden tek şubede görünüyor, nasıl dağıtırım?",
   "Program personeli önce beyannamedeki işyeri sıra numarasına göre şubeye yazar; bütün şubeler aynı işyeriyle beyan ediliyorsa herkes o şubeye "
   "düşer. Bütçe ve analiz › **Personel** › Ayarlar › **Kişi → şube** tablosunda her kişinin şubesini seçin: birkaç kişiyi “Seç” sütunundan "
   "işaretleyip **Seçilenlere uygula** diyebilir ya da Şube sütununa Excel'den yapıştırıp **Tablodaki şubeleri kaydet** diyebilirsiniz. Seçim "
   "sonraki ayların beyannamelerinde aynı kişiye kendiliğinden uygulanır; eski aylar da güncellenir. Atanmamış kişiler işyerinin şubesinde kalır. "
   "Personel analizi, Bütçe – Gerçekleşen, şube raporu ve Kayıt Ücreti aktarımı bu seçimi kullanır; işveren payı ve teşvik hesabı değişmez. "
   "Kişi kısaltılmış adı ve meslek koduyla tanınır, kimlik numarası saklanmaz.",
   "personel", "analiz_kipi", "personel sube dagit tek isyeri sgk isyeri sira no kisi sube atama tek subede gorunuyor beyanname kaydi yok", sira=33)
_e("Beyannamedeki meslek kodundan personelin görevi / branşı nasıl kendiliğinden dolar?",
   "Bütçe ve analiz › **Personel** › Ayarlar › **Meslek kodu → grup ve görev / branş**: beyannamedeki her meslek kodunun resmî adı görünür; görev / branş "
   "önerisi bu addan gelir (ör. 2341.04 Sınıf Öğretmeni). Adı görevi açıkça söylemeyen kodlarda kutu boş kalır: listeden bir kez seçip "
   "**Grupları ve görevleri kaydet** deyin, sonraki aylarda hatırlanır. Üstteki bilgi satırı görevi seçilmemiş kaç kod ve kaç kişi kaldığını söyler. "
   "Kayıt Ücreti planlamasında beyannameden eklenen (mavi) kişinin **Görev / branş** ve **Personel sınıfı** alanları buna göre dolar; "
   "planlamada elle seçtiğiniz görev değiştirilmez. Meslek kodu listesi programın içindedir, internete bağlanılmaz.",
   "personel", "analiz_kipi", "meslek kodu gorev brans is kodu muhtasar beyanname personel ogretmen norm kadro otomatik", veri="meslek_kodlari", sira=34)
_e("Kayıt Ücreti Planlama'da emekli çalışan nasıl işaretlenir?",
   "Planlamada **Personel** sayfasında satırın sonundaki **Emekli mi?** sütununda “Emekli” seçin. Oranlar Varsayımlar › Personel ve bordro'dadır "
   "(emekli işçi payı %7,5, işveren payı %24,75; değiştirilebilir).", None, "analiz_kipi", "emekli sgdp sgk oran planlama bordro", sira=35)
_e("Önceki sürüme nasıl dönülür?",
   "**Ayarlar › Program güncelleme** sayfasındaki **Önceki sürüme dön** bölümünü kullanın; program kapatılıp açılınca önceki sürümle başlar. Bölüm yalnız güncelleme "
   "veri yapısını değiştirmediyse açıktır; değiştirdiyse nedeni orada yazar ve verilerinizin güncellemeden önceki kopyası `veri\\surum_yedekleri` klasöründe durur. "
   "Geri dönerken verileriniz silinmez.",
   "ayarlar", None, "eski surume donmek geri don guncellemeyi geri al onceki surum | eski surume don | onceki surume don", sira=54.91)
_e("İşlem günlüğü nerede?",
   "Fatura analizi ve bütçedeki elle işlemler (grup, şube, red, bütçe hesap kodu, beyanname silme ve yerine yükleme) **Ayarlar › İşlem günlüğü** sekmesindedir: kim, ne zaman, önceki ve sonraki "
   "değer. Ekranda son 1.000 satır görünür; tamamı **Excel olarak indir** ile alınır. Günlük silinemez.",
   "ayarlar", "analiz_kipi", "gunluk kayit log kim yapti ne zaman degisti iz denetim | islem gunlugu | kim degistirdi", sira=55.91)
_e("Yüklediğim faturaların hepsini nasıl silerim?",
   "**Veri ve ayarlar › Fatura yükle** sayfasının altındaki **Tüm faturaları sil** bölümünden. Kutuyu işaretleyip **Bütün faturaları sil**'e basın; alış ve satış faturalarının "
   "hepsi silinir, XML dosyalarınıza, kurum bilgilerine, grup atamalarına ve ayarlara dokunulmaz. İşlem günlüğe yazılır. Kapatılmış ay varken silinmez. "
   "Tek bir fatura silinmez: **Faturalar** sayfasında satıra tıklayıp “Reddedilen / iptal” olarak işaretleyin; analizlerden çıkar.",
   "yukle", "analiz_kipi", "fatura sil silme temizle hepsi butun tum faturalar kaldir | faturalari sil | butun faturalari sil | fatura silme", sira=56.91)
_e("Program nasıl güncellenir, verilerim korunur mu?",
   "Güncelleme dosyasını indirin: Okulist Analiz, Kayıt ve Kampüs aynı dosyayla güncellenir (**Okulist_Guncelleme_V<sürüm>.zip**; indirme adresi okulist360.github.io/Okulist-Analiz), Okulist Tam'ın dosyası size ayrıca iletilir. Dosyayı klasöre çıkarmadan **Ayarlar › Program güncelleme**'den seçip **Paketi denetle ve kuruluma "
   "hazırla**'ya basın, sonra programı kapatıp yeniden açın. Açılırken önce bütün verilerin kopyası alınır, sonra yeni sürüm "
   "kurulur; bir sorun olursa program eski sürümle açılır. Veriler (veri klasörü) güncelleme paketinde yoktur, değişmez. "
   "Veri tabanı yapısı değiştiyse program veriyi adım adım, kaybetmeden yükseltir. Sorun olursa aynı yerden **Önceki sürüme dön**. Kayıt ve Kampüs bölümleri aynı pakettedir, "
   "modül anahtarıyla açılır; Muhasebe bölümleri için Okulist Tam paketi aynı yolla kurulur. Okulist Tam kuruluyken Muhasebe'yi içermeyen paket ancak modül anahtarınız Okulist Kayıt ya da Kampüs anahtarıysa kurulur: Muhasebe ekranları kalkar, girilmiş bilgiler silinmez.",
   "ayarlar", None, "urun ekleme ust urun guncelleme guncelle yeni surum yukseltme paket zip veri korunur onceki surum geri don kurulum | guncelleme yapma | guncelleme yukle", sira=55)
_e("Programı başka bir bilgisayara nasıl kurarım? Kurulum ZIP'i nasıl açılır?",
   "İndirdiğiniz kurulum ZIP'ini açmadan önce dosyaya sağ tıklayın, **Özellikler**'i açın, en alttaki “Engellemeyi kaldır” kutusunu işaretleyip Tamam'a basın. "
   "Bu kutu her bilgisayarda çıkmaz; görünmüyorsa bu adımı atlayın. Sonra ZIP'i kısa yollu bir klasöre çıkarın ve **Okulist** klasöründeki **Başlat**'a çift tıklayın. "
   "Bu adım yapılmadan açılan ZIP'te Windows programı ileti göstermeden durdurabilir. Program o bilgisayarda hiç açılmadıysa çıkan klasörü silip aynı adımlarla yeniden çıkarın; "
   "daha önce açıldıysa klasörü silmeyin, verileriniz içindedir.",
   None, None, "kurulum kurma zip engellemeyi kaldir baslat baska bilgisayar windows uyari engelledi akilli uygulama denetimi | program kurulumu | zip nasil acilir", sira=55.5)
_e("Okulist Analiz'den üst pakete nasıl geçerim? Yönetici hesabı nerede?",
   "Ana sayfadaki **Üst pakete geç** bağlantısı Ayarlar › Şifre ve yedek › **Okulist modülleri** bölümünü açar. Kurulum numaranızı bildirip aldığınız modül anahtarını "
   "yapıştırın. Anahtar kaydedilince **Son adım: yönetici hesabı** penceresi açılır: kullanıcı adı (hazır “yonetici”), adınız soyadınız ve "
   "Okulist Analiz'e girerken kullandığınız **giriş şifresi** (bir kez). Şifre doğruysa yönetici şifreniz de bu olur. Giriş şifreniz yönetici "
   "şifresi kuralını karşılamıyorsa pencere yeni şifre ister. **Modülleri aç**'a basınca bundan sonra bu kullanıcı adı ve şifreyle girersiniz. "
   "“Şimdilik Analiz ile devam” derseniz pencere modüller açılana kadar her açılışta yeniden gelir; Ayarlar'daki **Yönetici hesabını "
   "oluştur** düğmesi de aynı pencereyi açar.", "ayarlar", None,
   "ust paket gec yukselt modul anahtari yonetici hesabi kullanici adi sifre modulleri ac kayit kampus tam", sira=57)
_e("Modül anahtarını nasıl isterim? Deneme anahtarı ne demek?",
   "**Ayarlar › Şifre ve yedek › Okulist modülleri**'nde **Anahtar iste**'ye basın, istediğiniz paketi seçin. Hazır metinde yalnız kurum adı, kurulum "
   "numarası, program sürümü, paket ve tarih vardır. Metni kopyalayıp iletin ya da **E-posta taslağı aç** ile e-posta programınızda "
   "taslak açın; program bu bilgiyi kendisi göndermez. Gelen anahtarın tamamını (OKL1. ile başlar) aynı sayfadaki **Modül anahtarı** "
   "kutusuna yapıştırıp **Anahtarı kaydet**'e basın. Deneme anahtarı belirli bir güne kadar geçerlidir; sayfada “Deneme sürümü – … "
   "gününe kadar” yazar, süre bitince satın alınan anahtar aynı yolla istenir.", "ayarlar", None,
   "anahtar iste istek kurulum numarasi e-posta eposta mail deneme surumu deneme anahtari modul anahtari yapistir | anahtar suresi doldu | suresi doldu", sira=58)
_e("Kayıt Ücreti çalışması nerede, nasıl açılır?",
   "Sol menüde **Bütçe ve analiz › Kayıt Ücreti** sayfasından indirin. **Boş çalışma** hiç veri yüklemeden indirilir; öğrenci, personel ve "
   "giderler çalışmada elle girilir. Satış (öğrenci) faturaları yüklüyse kurum ve bütçe yılını seçip **fatura verisiyle hazırlanmış "
   "çalışmayı** indirebilirsiniz. İnen dosyayı çift tıklayınca tarayıcıda açılır. **Program verisi (JSON)**: Gider, mizan, aylık dağılım, satış (öğrenci ve ücret) ve personel; açık çalışmayı silmeden güncellemek için çalışmadaki veri yükle düğmesiyle kullanılır (**Program verisini yükle**). "
   "Eski adlı (Fatura_Verisi_…) dosyalar da yüklenir. Çalışma tarayıcıda kurum başına ayrı saklanır: bir kurumun dosyası "
   "o kurumun çalışmasını açar, başka kurumun çalışmasına karışmaz. Kayıtlı çalışmadaki asgari ücret / enflasyon tahminleri programın "
   "güncel tahminlerinden farklıysa Başlangıç'ta uyarı ve **Güncel tahminleri uygula** düğmesi çıkar; 2027 asgari ücreti için "
   "ayrı düğme vardır: **2027 asgari ücretini uygula**.", "kayitucreti", None,
   "kayit ucreti planlama calisma nerede bulamiyorum indir bos sablon fiyat belirleme", sira=59)
_e("Kayıt Ücreti Planlama'da Varsayımlar sayfasındaki değerler nereden geliyor?",
   "Yeni çalışmada Varsayımlar programın **varsayılan tahminleriyle** açılır (enflasyon, sonraki yıl enflasyonu, asgari ücret, (ÜFE + TÜFE) / 2, "
   "kâr marjları, KDV, SGK ve vergi oranları). **Okul adını, bütçe yılını, kayıt dönemlerini, ek ders ücretini, diğer gider ve gelirleri** siz "
   "girersiniz. Yeşil hücreler girdidir, gri / beyaz hücreler hesaplanır. Bazı değerler öneri olarak gelir, kendiliğinden uygulanmaz: "
   "**(ÜFE + TÜFE) / 2** Okulist Analiz programının BTSO'dan aldığı son orandır (**Bu ortalamayı uygula** düğmesi); **enflasyon önerisi** fatura "
   "verisinden, giderlerinizin son 12 aydaki artışından hesaplanır. **MEB katsayıları** mevzuattan gelir, değiştirilemez. Kayıtlı çalışmada "
   "sizin girdiğiniz değerler kalır; programın güncel tahminleri farklıysa Başlangıç'ta uyarı ve **Güncel tahminleri uygula** düğmesi çıkar. "
   "2027 asgari ücreti açıklanan tutardır (net 36.521,10 TL, brüt 42.966,00 TL); sonraki yılın asgari ücreti ve gelir vergisi dilimleri tahmindir (2027 dilimleri yeniden değerleme oranı beklentisine, 2028 dilimleri enflasyon tahminine göre; önceden kaydedilmiş çalışmada siz seçene kadar sınırlar ve kural eski hâliyle kalır), resmî değerler açıklanınca güncelleyin. Her yıl değişenler sayfanın üstündeki **Bu yıl "
   "güncellenecekler** kartındadır; nadiren değişenler **Tüm parametreler** bölümündedir.", "kayitucreti", "analiz_kipi",
   "kayit ucreti planlama varsayimlar parametre deger nereden geliyor kaynak varsayilan tahmin enflasyon asgari ucret ufe tufe", sira=60)
_e("Kayıt Ücreti Planlama'da işletme gideri tahmini nasıl hesaplanır?",
   "**Bu yıl tahmini** = netleşen aylar + geçen yılın kalan ayları × aylık enflasyon × (1 + öğrenciye göre değişen pay × öğrenci artışı). "
   "**Bütçe yılı tahmini** = bu yılın her ayı × aylık enflasyon × (1 + değişen pay × bütçe yılı öğrenci artışı). Öğrenci artışı, bütçe yılının toplam öğrencisini bu yılın toplamıyla (mezun olacaklar dahil) karşılaştırır; mezun olacak sayısı **Öğrenci** sayfasındadır. Aylık enflasyon Varsayımlar'daki "
   "yıllık oranlardan çıkar (kayan 12 ay); kalemin aylık dağılımı faturalardan gelir. Kalemin kendi büyüme oranı kullanılmaz; gerçek değişimi "
   "beklenenden 25 puandan çok sapan kalem **Sonuç (ayrıntı)** › Kontroller'de “tek seferlik alım ya da miktar değişimi olabilir” diye işaretlenir. Kaleme özel oran "
   "ve bütçe kararı her zaman önce gelir. Kayıtlı eski çalışmalar açılınca kendiliğinden bu yönteme geçer.", "kayitucreti", "analiz_kipi",
   "kayit ucreti isletme gideri tahmin enflasyon ogrenci endeks degisen pay aylik kayan buyume sapma tek seferlik", sira=61)
_e("Kayıt Ücreti Planlama'da personelin mevcut net maaşına hangi maaş yazılır?",
   "Bütçe yılının Ocak zammından **önceki Aralık maaşı** yazılır; zammı program ekler. Zamlı maaş yazılırsa zam iki kez hesaplanır. Bu yüzden Ocak "
   "zamlı personelde asgari ücretin zamlı tutarı yazılmışsa ya da net maaş Ocak veya sonrasının beyannamesinden geldiyse Personel satırında ve "
   "**Sonuç (ayrıntı)** › Kontroller'de uyarı çıkar; tutar kendiliğinden değişmez. Yazılan gerçekten Aralık maaşıysa satırdaki **Doğru** düğmesi uyarıyı kapatır. **Yıl devri** de personeli Aralık maaşıyla taşır. Adı boş satır maliyete girmez, norm kadroda "
   "mevcut sayılmaz: kişi belli değilse “Öğretmen 1” gibi bir ad yazın.", "kayitucreti", "analiz_kipi",
   "kayit ucreti personel mevcut net maas aralik ocak zam iki kez zamli beyanname yil devri adi bos satir", sira=61.3)
_e("Kayıt Ücreti Planlama'da kadro açığının birim maliyeti nereden gelir?",
   "Görevde personel girilmişse onların yıllık işveren maliyeti ortalamasından; yoksa aynı gruptaki personelin ortalamasından; o da yoksa Norm "
   "Kadro'daki elle birim maliyetten gelir ve yazdığınız değer olduğu gibi kullanılır (ortalama varken elle değerin etkisi yoktur; hangisinin "
   "kullanıldığı **Birim maliyet kaynağı** sütununda yazar). Elle değer boşsa program hesaplar: gruptaki kadrolu personelin ortalaması. Boş birim ve "
   "grup ortalaması asgari ücretlinin yıllık işveren maliyetinin altında kalırsa bu tutar kullanılır. **Önceden kaydedilmiş çalışmada** bu hesap siz "
   "**Hesaplanan birimleri uygula** diyene kadar geçerli değildir: birimler olduğu gibi kalır, boş birim 0 sayılır; Başlangıç ve Norm Kadro'da "
   "değişecek görevler ve etkisi yazar. Birim boş ya da çok küçükse **Sonuç (ayrıntı)** › Kontroller'de uyarı çıkar.", "kayitucreti", "analiz_kipi",
   "kayit ucreti norm kadro acik birim maliyet elle varsayilan asgari ucret taban ogretmen", sira=61.6)
_e("Kayıt Ücreti Planlama'da Varsayımlar neleri etkiler?",
   "**Enflasyon tahminleri** işletme giderlerini ve kirayı büyütür: yıllık oranlar aylık bileşik artışa çevrilir, her ayın artışı geçen "
   "yılın aynı ayına göre aradaki 12 ayın düştüğü yılların oranlarıyla bulunur (yaz okulu fiyatında da kullanılır). **Asgari ücret** Ocak artışını belirler; personel sınıfının **ek puanı** bunun üstüne eklenerek yeni "
   "net maaşlar, bordro ve personel gideri hesaplanır; asgari ücretin altındaki maaş **Sonuç (ayrıntı)** › Kontroller'de hata verir. **Ek ders ve takviye saat "
   "ücretleri** ek ders ve takviye maliyetini belirler. **(ÜFE + TÜFE) / 2 ve MEB katsayıları** artış sınırını (MEB tavanı) belirler: Fiyat "
   "Politikası'nda eğitim ve etüt ücreti bunu aşamaz. **Hedef kâr marjları** maliyetin üstüne eklenerek gerekli ücreti verir; **fiyat "
   "yuvarlama** ücretleri yuvarlar. **Kayıt dönemleri ve erken kayıt indirimi**, kardeş / personel indirimleri ve KDV net geliri belirler. "
   "Bir sınıfta kardeş, burs ve personel çocuğu indirimlerinin toplamı %100'ü aşarsa gelir 0'ın altına inmez; önceden kaydedilmiş çalışmada bu, "
   "Başlangıç'taki **Uygula** düğmesine basınca geçerli olur. "
   "**Diğer giderler** maliyete, **diğer gelirler** gelire eklenir (mahsup payı kadarı eğitim maliyetinden düşülür). **Nakit akışı** "
   "değerleri yalnız Nakit Akışı ekranını etkiler. Sonuçta hepsi Özet, Pano ve Veli Ücret Listesi'ne yansır.", "kayitucreti", "analiz_kipi",
   "kayit ucreti planlama varsayimlar neyi etkiler nereleri etkiler etkisi sonuc maliyet ucret tavan maas gider gelir", sira=62)
_e("ÜFE / TÜFE oranları (MEB artış sınırı) nereden güncellenir?",
   "Ayarlar'daki döviz kurları bölümünde ya da **Bütçe ve analiz › Kayıt Ücreti** sayfasında **ÜFE / TÜFE'yi BTSO'dan güncelle** düğmesine "
   "basın. Program Bursa Ticaret ve Sanayi Odası'nın ÜFE / TÜFE sayfasından son açıklanan ayın **on iki aylık ortalamalara göre** ÜFE ve TÜFE "
   "oranlarını ve ortalamasını alır (ör. Ekim 2026: %27,83 ve %31,23 → %29,53). İnternete yalnız düğmeye basınca gidilir, dışarı bilgi "
   "gönderilmez. Değer Kayıt Ücreti dosyasına aktarılır; Varsayımlar'da **Bu ortalamayı uygula** düğmesiyle MEB artış sınırı dayanağı olur. "
   "Aralık verisi Ocak'ta açıklanınca yeniden güncelleyin.", "ayarlar", None,
   "ufe tufe enflasyon meb artis siniri tavan btso kayit ucreti oniki aylik ortalama", sira=63)
_e("Bir ikazın dayandığı faturaları nasıl görürüm?",
   "**İkazlar** sayfasında tablodan ikazı seçin. Açıklamanın altında **İlgili faturalar** listelenir: “İkaza konu fatura” ikazın doğrudan "
   "işaret ettiği faturadır; fiyat sapmasında ortancanın hesaplandığı öbür alımlar “Karşılaştırılan alım”, tek firmaya bağımlılık, Aralık "
   "harcaması, ani artış, kapasite ve aynı unvan ikazlarında hesaba giren faturalar “Hesaba giren fatura” olarak görünür. Fiyat sapmasında "
   "ayrıca aynı kalemin bütün alımları birim fiyatı ve ortancanın kaçı katı olduğuyla listelenir. Satırı seçince faturanın kalemleri, şubesi "
   "ve durumu açılır (“Faturayı göster” ile görüntüsü); satıra sağ tıklayınca fatura ayrı pencerede açılır.", "ikazlar", None,
   "ikaz fatura ilgili faturalar fiyat sapmasi ortanca karsilastirma bahsedilen fatura detay kalem", sira=64)
_e("İkazı “İncelendi, sorunlu” yapınca ikazdaki faturalar ne olur?",
   "İkazı seçip durumu **İncelendi, sorunlu** yapın; ilgili faturalar onay kutulu bir listede çıkar. Hatalı olanları (ör. mükerrer faturalardan "
   "fazla olanı) **Hatalı (çıkar)** sütununda işaretleyip **Kaydet**'e basın. Bu faturalar “Hatalı (ikaz incelemesi)” durumunu alır: reddedilen "
   "fatura gibi bütün analizlerden, bütçe – gerçekleşen karşılaştırmasından ve bütçe planına giden gider hesabından çıkar. İşareti kaldırırsanız "
   "ya da ikazı “İncelendi, makul” yaparsanız geri gelir. Fatura analizden çıktığı için ikaz listeden kalkabilir; o zaman faturayı Fatura "
   "ayrıntısında açıp durumunu “Geçerli” yapın. Daha önce yüklenip dondurulmuş bütçe planları değişmez.", "ikazlar", None,
   "ikaz sorunlu incelendi hatali isaretle butce mukerrer geri al", sira=65)
_e("Demirbaş sınırını aşan alım sabit kıymet mi, gider mi olacak – kararı nereden veririm?",
   "**Sabit Kıymetler** sayfasının başındaki **Onay bekleyenler** listesinden. VUK sınırını aşan Demirbaş, Tamir Bakım ve Bilişim alımları "
   "buraya düşer; ana sayfada da “N alım demirbaş sınırını aşıyor – karar bekliyor” yazar. Satırları seçip karar verin: **Sabit kıymet** "
   "(Demirbaş'ta 25x, Tamir Bakım'da 253, Bilişim'de 260), **Gider** (Demirbaş'ta 740.14, diğerlerinde kendi gider "
   "hesabı) ya da **Özel maliyet** (kiralık binadaki tadilat, 264; kira süresini Süre kutusuna yazın, boşsa 5 yıl). **Bu kalemi hep böyle** "
   "işaretlenirse aynı adlı sonraki alımlar da bu kararla gelir; **Bu firmanın bu kalemi hep gider** yalnız o firmanın o kalemi içindir "
   "(her ay gelen lisans yenileme gibi) ve **Hep gider yazılan firma kalemleri** listesinden silinir. Karar verilene dek programın önerisi geçerlidir; fatura yüklemesi durmaz. "
   "Karar bütçe – gerçekleşen, fiş dökümü / Luca ve sabit kıymet / amortisman listesine aynı yansır; **Verilen kararlar**'dan geri alınabilir. "
   "Süreler VUK faydalı ömür listesinden gelir (aşağıdaki soruya bakın).\n\n"
   "Sınırın yılı, hesap döneminin başladığı yıldır (Mart 2027 alımında 2026 sınırı); Ayarlar › Kurallar'dan takvim yılı da seçilebilir. Program "
   "güncellenmeden önce yüklenmiş faturalarda, seçim yapmadıysanız takvim yılı uygulanır. Mali müşavirinizle teyit edin.",
   "sabit", "analiz_kipi", "sabit kiymet demirbas onay karar gider ozel maliyet 264 260 haklar tadilat kira suresi amortisman hep boyle hep gider lisans yenileme her ay", sira=68)
_e("Sabit kıymetin amortisman süresi nereden geliyor? Listede olmayan bir şey aldıysam?",
   "Süreler **VUK faydalı ömür listesinden** gelir (Gelir İdaresi'nin amortisman oranları tablosu: 333 Sıra No'lu VUK Genel Tebliği ve onu "
   "değiştiren tebliğler; program okulların kullandığı kalemleri listenin sıra numarası ve süresiyle içinde taşır, internete bağlanmaz). "
   "**Onay bekleyenler**'de program ürün adından kalemi önerir (örneğin klima 3.9.5 – 15 yıl, bilgisayar 4.1 – 4 yıl, mobilya 3.1 – 5 yıl); "
   "emin değilse kutu boş gelir, **VUK listesi kalemi**'nden siz seçersiniz. Listede ayrıca sayılmayan demirbaş **Diğer demirbaşlar** (5 yıl) olur. "
   "**Özel maliyet**te (264) kira süresi yazılırsa o süre, yazılmazsa listedeki 5 yıl; **haklar**da (260) sözleşme süresi, süresizse 15 yıl. "
   "**Süre** kutusuna yazdığınız süre her zaman önce gelir ve sonradan ezilmez.\n\n"
   "**Binek araçta** ilk dönemde yalnız kalan aylar kadar amortisman ayrılır, artan kısım ikinci döneme eklenir: 600.000 TL araç, 5 yıl, ilk dönem "
   "3 ay ise 30.000; 210.000; sonra her yıl 120.000 TL. Mali müşavirinizle teyit edin.",
   "sabit", "analiz_kipi", "amortisman suresi faydali omur vuk listesi kalem sira no 333 teblig klima bilgisayar mobilya ozel maliyet haklar kira", sira=69)
_e("Son açtığım öğrenciye ya da cariye hızlıca nasıl dönerim?",
   "Sol menüde arama kutusunun altındaki **Son açılanlar** bölümünü açın: son açtığınız 10 öğrenci kartı, sözleşme ve cari ekstresi listelenir; birine "
   "tıklayınca açılır. Liste size özeldir ve yalnız yetkili olduğunuz kayıtları gösterir.",
   None, None, "son acilanlar son baktigim gecmis kisayol en son", sira=173)
_e("Tutar kutusuna işlem yazabilir miyim (1500+250 gibi)?",
   "Evet. Tutar kutularına ve gider fişi tablosunun Borç / Alacak hücrelerine **toplama, çıkarma, çarpma ve bölme** yazabilirsiniz: 1500+250, 1200*3, "
   "1000-150, 900/3, 1.500,50+250; parantez de olur. Kutudan çıkınca sonucu yazılır. Yanlış yazılan işlemde kutunun altında ileti çıkar ve değer "
   "değişmez.", None, None, "hesap makinesi islem toplama carpma bolme tutar kutusu formul", sira=174)


def norm(metin):
    """Türkçe harf ve büyük / küçük harf katlaması (ks.arama ile aynı kural: ı-i, ş-s, ğ-g, ç-c, ö-o, ü-u; birleşik yazılmamış harfler de)."""
    return re.sub(r"[^a-z0-9 ]", " ", unicodedata.normalize("NFC", str(metin or "")).translate(_TR).lower())


def kelimeler(metin):
    return [k for k in norm(metin).split() if len(k) >= 2 and k not in ETKISIZ]


# Eş anlamlı kelime kümeleri (kök başlangıcıyla): sorudaki kelime bir kümedeyse yanıttaki aynı kümeden kelimeyle eşleşir (“yanlış faturayı nasıl
# çıkarırım” → “iptal / analiz dışı / hariç”; küçük pürüzler 28.11.2026). Kısa ve başka kelimenin başı olabilecek kökler tam yazılır (_TAM_KELIME).
ESANLAMLAR = [("cikar", "haric", "iptal", "redded", "kaldir", "disarida", "disari"), ("yanlis", "hatali")]
_TAM_KELIME = {"disi": 0, "disinda": 0}       # kelime → küme sırası (önek değil, birebir)


def _esanlam(k):
    """Kelimenin eş anlam kümesi (sıra no) ya da None."""
    if k in _TAM_KELIME:
        return _TAM_KELIME[k]
    return next((i for i, g in enumerate(ESANLAMLAR) if any(k.startswith(r) for r in g)), None)


def _esles(a, b):
    """İki kelime aynı köke mi bakıyor? (ek farkı: “tahsilatı” ↔ “tahsilat”, “faturayı” ↔ “fatura”)"""
    n = min(len(a), len(b))
    return n >= 4 and a[:max(4, n - 2)] == b[:max(4, n - 2)] or a == b


_e("Ekranı koyu (gece) görünümüne nasıl alırım?",
   "**Ayarlar › Görünüm › Renk düzeni**'nden **Koyu**'yu seçin; sayfa bir kez yenilenir ve bütün ekranlar koyu zeminle açılır. Seçim yalnız "
   "sizin hesabınız için saklanır (girişsiz Okulist Analiz'de bu kurulum için); başka bir kullanıcının görünümü değişmez. Ayarlar'a giremeyen "
   "rollerde aynı seçim **Şifremi değiştir** sayfasındadır. Açık'a dönmek için aynı yerden **Açık**'ı seçin. "
   "Üçüncü seçenek **Okul Yılı** açık zeminlidir: bölümler solda dar bir çubukta (telefonda altta), bölümün sayfaları üstte sekme olarak durur; "
   "sık kullanılanlar üstteki **Kısayollar**'da, çıkış ve tutar seçimi adınızın yazdığı düğmededir. Word, PDF ve Excel çıktıları, "
   "sözleşme, makbuz, Luca dosyası, yazdırma görünümü ve indirilen Kayıt Ücreti Planlama dosyası her zaman açık zeminlidir.",
   kelimeler="koyu tema karanlik gece gorunum renk duzeni siyah zemin acik tema goz yorgunlugu dark mode okul yili gorunumu ust menu dar menu", sira=176)
_e("Kayıt Ücreti Planlama'da personel tablosu nasıl temizlenir?",
   "Planlamada **Personel** sayfasında **Personel tablosunu temizle** düğmesine basın ve seçin: bütün liste, satır numarasının yanındaki kutucukla "
   "seçtiğiniz satırlar ya da yalnız elle yazdıklarınız (maliyet dağıtımı ve kademe yüzdeleri, kişiye özel ek ders ücreti, diğer aylık ek ödeme, zam ayı ve sayısı, elle net maaşlar, kira). "
   "Önce kaç satırın ya da alanın gideceği sorulur; ardından **Geri al** ile önceki hâline dönebilirsiniz. Bütün liste temizlenince "
   "beyannameden gelen kişiler, Okulist Analiz verisi yeniden yüklenerek geri getirilir. Norm kadro, öğrenci, ücret ve varsayımlar değişmez.",
   None, "analiz_kipi", "personel tablo temizle sil bosalt geri al planlama elle net maas", sira=177)
_e("Kayıt Ücreti Planlama'da tadilat ve lisans gibi yatırımlar (260 / 264) nasıl hesaplanır?",
   "Planlamada **İşletme Giderleri** sayfasının altındaki **260 Haklar ve 264 Özel maliyetler** tablosuna yazın. Gidere, ücrete ve vergiye "
   "yalnız **amortismanı**, nakit akışına planlanan alımın **tamamı + KDV'si** girer; 253–255 alımlarının ise tamamı gider tablosundadır. "
   "Faturalarınızdaki alım öneri olarak görünür, **Hesaba kat** düğmesine basınca eklenir. Her alım kendi yılından başlar: kira 6 yılsa bu yılki "
   "3.000.000 TL ÷ 6, bütçe yılında planlanan 600.000 TL kalan 5 yıla bölünür → 620.000 TL. Kira süresi belli değilse 5 yıl. Vergi kuralı "
   "esas alınmıştır (VUK 327); muhasebe kaydını mali müşavirinizle teyit edin.",
   None, "analiz_kipi", "tadilat yatirim lisans yazilim hak ozel maliyet 260 264 amortisman kira suresi hesaba kat planlama", sira=177.1)
_e("Kayıt Ücreti Planlama'da burs nasıl hesaplanır?",
   "Burs oranı **liste fiyatı üzerinden toplam indirimdir**: burslu öğrenciye erken kayıt ve kayıt yenileme (sadakat) indirimi ayrıca uygulanmaz, hangisi büyükse o uygulanır. Liste 400.000 TL, erken kayıt %35, burs %40 ise ücret 240.000 TL'dir. Kardeş ve peşin indirimi kalan tutara uygulanır; personel çocuğu indirimi önceki gibidir. Daha önce kaydedilmiş çalışma kendiliğinden değişmez: **Başlangıç** sayfası etkisini yazar, **Uygula** ya da **Bu çalışmadaki kalsın** seçilir.",
   None, "analiz_kipi", "burs burslu ogrenci indirim liste fiyati toplam indirim erken kayit sadakat planlama", sira=181)
_e("Kayıt Ücreti Planlama'da hazırlık ödeneği nasıl girilir?",
   "**Varsayımlar** sayfasına bu yıl kişi başı ödediğiniz **net** tutarı yazın (emekli olmayan çalışanın eline geçen). Program brütü bulur, bütçe yılının artışını ve işveren SGK payını ekler. Gelir vergisi istisnası resmî olarak açıklanan **brüt** tutarla sınırlıdır: o tutarı ayrı kutuya yazarsanız aşan kısım çalışanın dilimine göre vergilenir; kutu boşsa ödeneğin bütünü istisna sayılır. Kadrolu eğitim personeline kendiliğinden yazılır; **Personel** sayfasındaki **Hazırlık ödeneği** sütunundan kişi bazında açılır ya da kapatılır. Eylül'de tek sefer ya da Eylül–Aralık dört taksit seçilir. Kutu boşsa gidere girmez. Resmî tutarı mali müşavirinizden teyit edin.",
   None, "analiz_kipi", "hazirlik odenegi egitim ogretim yili ogretmen eylul odenek brut net planlama", sira=182)
_e("Kayıt Ücreti Planlama neden kâr / zarar göstermiyor?",
   "Zorunlu bir bilgi (öğrenci, personel, ücret, asgari ücret, enflasyon, KDV ve SGK işveren oranı) boşsa, bir kutuda sınır dışı, eksi ya da kesirli değer varsa ya da yazılan okunamıyorsa hesap tamamlanamaz: Özet, Pano, Yönetim Özeti, Senaryolar ve Nakit Akışı kâr ve nakit yerine nedeni ve gidilecek sayfayı gösterir, plan dosyası da üretilmez. Kırmızı kutuyu düzeltince sonuç gelir. Faturadan ya da mizandan gelen iade fazlası (eksi) geçerlidir; elle eksi gider yazılmaz.",
   None, "analiz_kipi", "kar zarar gorunmuyor eksik veri hesap tamamlanamiyor kirmizi kutu sinir disi planlama ozet", sira=183.91)
_e("Kayıt Ücreti Planlama'da bina kirası net mi brüt mü yazılır?",
   "İkisi de olur. Tutar yazıldığı gibi (brüt) gidere girer. Net yazdıysanız satırın yanındaki **Bu tutar** kutusundan **Net (ele geçen) – stopaj eklensin** seçin: 80.000 TL net, %20 stopajla 100.000 TL giderdir (oranı mali müşavirinizden teyit edin). Nakit akışında net tutar o ay, stopaj izleyen ay ödenir. Mal sahibi şirketse brüt seçilir. Faturadan ve mizandan gelen kira değiştirilmez.",
   None, "analiz_kipi", "bina kirasi net brut stopaj mal sahibi kira gideri planlama", sira=183)
_e("Kayıt Ücreti Planlama'da ödenmeyen taksit, POS komisyonu ve ayrılan öğrenci nasıl hesaba katılır?",
   "**Varsayımlar** sayfasındaki **Tahsilat kaybı, POS komisyonu ve yıl içi ayrılış** kartına oranları yazın. Tahsil edilemeyen pay ve POS komisyonu ayrı gider satırı olur; ayrılışta ortalama ayrılış ayından sonraki ücret alınmaz, öğrenciyle değişen giderler de azalır. Hepsi nakit akışına yansır. Fiyat maliyetten belirleniyorsa ücrete de girer. Kutular boşsa sonuç değişmez. Dava ya da icra yoluna gidilmemiş alacak kanunen kabul edilmeyen gider sayılır: gider görünür, kurumlar vergisi tahminini düşürmez.",
   None, "analiz_kipi", "tahsil edilemeyen alacak odenmeyen taksit pos komisyonu kredi karti yil ici ayrilis iade ogrenci kaybi planlama", sira=184)
_e("Kayıt Ücreti Planlama'da yıl ortasında başlayan ya da kısmi süreli çalışan personel nasıl yazılır?",
   "**Personel** tablosunun sonundaki **Başladığı ay** ve **Çalışma oranı** sütunlarını doldurun. Net maaşı **tam çalışmanın karşılığı** olarak yazın: %50 çalışan için maaşın yarısı hesaplanır. Başladığı aydan önce maliyet yazılmaz. Norm kadroda kişi, çalıştığı ay ve oran kadar sayılır. İki sütun boşsa kişi bütün yıl ve tam zamanlıdır.",
   None, "analiz_kipi", "kismi sureli yil ortasinda baslayan personel calisma orani baslangic ayi planlama | yarım zamanlı personel | yarım gün çalışan", sira=185)
_e("Kayıt Ücreti Planlama'da erken kayıtta alınan para nakit akışında nerede görünür?",
   "**Nakit Akışı** sayfasının başındaki **Eylül öncesi tahsilat** tablosunda ay ay görünür. **Varsayımlar** sayfasından 1 Eylül nakit mevcuduna eklenmesini seçebilirsiniz. Nakit mevcudu kutusuna bu parayı içeren bir tutar yazdıysanız eklemeyin; aynı para iki kez sayılır, program bunu uyarır.",
   None, "analiz_kipi", "nakit akisi eylul oncesi tahsilat erken kayit pesinat 1 eylul nakit mevcudu planlama", sira=186)
_e("Kayıt Ücreti Planlama'da personel satırları nasıl sıralanır?",
   "**Personel** tablosunda başlığın altındaki **⇅** düğmesine basın: personel sınıfı, görev, grup, ad ya da net maaşa göre dizilir; ikinci tıklama ters çevirir. Tek satırı satır numarasının yanındaki **↑ ↓** ile taşıyın. Süzgeç açıkken yalnız görünen satırlar yer değiştirir. Sıra kaydedilir, hesap sonucu değişmez.",
   None, "analiz_kipi", "personel sirala siralama satir tasi yukari asagi alfabetik maasa gore planlama", sira=187)

# Ücretli bölümlerin yanıtları ayrı dosyada (V.1.1.5): Okulist Analiz kurulumunda / açık kopyada yoktur; burada yalnız
# Analiz'de de görünen yanıtlar durur (düzey 0'da gösterilenlerin tamamı). Dosya varsa yanıtlar eklenir ve ortak sıraya dizilir.
try:
    import bolumler as _bolumler
    _ucretli = _bolumler.yukle("yardim_ucretli")
except (ImportError, KeyError):          # dosya / kayıt yoksa (Okulist Analiz) yalnız buradaki yanıtlar
    _ucretli = None
if _ucretli is not None:
    _ucretli.ekle(_e)
Y.sort(key=lambda y: y["sira"])

for _y in Y:
    _y["_g"] = [a for a in (kelimeler(x) for x in _y["kelimeler"].split("|")[1:]) if a]      # günlük dille soruluş
    _y["_s"], _y["_k"], _y["_c"] = kelimeler(_y["soru"]), kelimeler(_y["kelimeler"]), set(kelimeler(_y["yanit"]))


def gorunur(y, izin_var, modul_acik, duzey=None):
    """Bu yanıt bu kullanıcıya gösterilir mi? izin_var(ad) → bool; duzey: modül anahtarının düzeyi (0 = Okulist Analiz; None = bakılmaz)."""
    if y.get("veri") and not VERI_DOSYALARI[y["veri"]].exists():
        return False
    if duzey == 0 and str(y["soru"]).startswith(DUZEY1_SORULARI):
        return False
    if duzey != 0 and str(y["soru"]).startswith(DUZEY0_SORULARI):
        return False
    if y["izin"] is None:
        return True
    if y["izin"] == "analiz_kipi":
        return (not modul_acik) or izin_var("analiz")
    return modul_acik and izin_var(y["izin"])


def duzeye_gore(y, duzey):
    """Yanıtın bu düzeyde gösterilecek hâli: düzey 0'da DUZEY0, düzey 1–2'de DUZEY12 çiftleri uygulanmış kopya; Tam'da yanıtın kendisi."""
    if duzey not in (0, 1, 2):
        return y
    s, t = y["soru"], y["yanit"]
    for o, n in DUZEY0 if duzey == 0 else DUZEY12:
        s, t = s.replace(o, n), t.replace(o, n)
    return dict(y, soru=s, yanit=t) if (s, t) != (y["soru"], y["yanit"]) else y


def ara(soru, izin_var=lambda ad: True, modul_acik=True, en_cok=4, duzey=None):
    """Soruya en uygun yanıtlar [(puan, yanıt)], en iyiden başlayarak. Eşleşme yoksa boş liste."""
    q = kelimeler(soru)
    if not q:
        return []
    sonuc = []
    kumeler = {k: _esanlam(k) for k in q}
    for y in Y:
        if not gorunur(y, izin_var, modul_acik, duzey):
            continue
        puan = 0
        for k in q:
            g = kumeler[k]
            uyar = (lambda s, k=k: _esles(k, s)) if g is None else (lambda s, k=k, g=g: _esles(k, s) or _esanlam(s) == g)
            if any(uyar(s) for s in y["_s"]):
                puan += 3
            elif any(uyar(s) for s in y["_k"]):
                puan += 2
            elif any(uyar(s) for s in y["_c"]):
                puan += 1
        # günlük dille soruluş: kalıbın bütün kelimeleri soruda geçiyorsa yanıt öne çıkar (V.1.2)
        gunluk = max((len(a) for a in y["_g"] if all(any(_esles(k, s) or len(s) >= 3 and k.startswith(s) for k in q) for s in a)), default=0)
        if puan >= 3 or (puan >= 2 and len(q) == 1) or gunluk:
            sonuc.append((puan / (1 + 0.05 * len(y["_s"])) + 3 * gunluk, duzeye_gore(y, duzey)))
    sonuc.sort(key=lambda x: -x[0])
    return sonuc[:en_cok]


def sik_sorulanlar(izin_var=lambda ad: True, modul_acik=True, duzey=None):
    return [duzeye_gore(y, duzey) for y in Y if gorunur(y, izin_var, modul_acik, duzey)]


def soru_temizle(soru):
    """Kayda geçecek soru metni: kısaltılır, 11 haneli numaralar (kimlik no) gizlenir."""
    return _ON_BIR.sub("***", " ".join(str(soru or "").split()))[:200]
