"""Fatura kalemlerini gider grubuna ve alt grubuna yerleştirir.

Gruplama yalnızca faturanın kendi içeriğine (kalem adı, açıklama, firma unvanı) ve
kullanıcının programda yaptığı düzeltmelere dayanır; başka hiçbir çalışmanın
sonucunu kullanmaz.

Öncelik sırası (her kalem için):
  1. Kalem için elle yapılan atama (Gruplar sayfası)
  2. Firma için elle yapılan atama
  3. Kalem adındaki anahtar kelimeler (KALEM_KURALLARI, ilk eşleşen kazanır)
  4. Adından anlaşılamayan kalemler için: aynı faturadaki diğer kalemlerin
     baskın grubu, sonra firma unvanı
  5. Hiçbiri tutmazsa "Gruplanmamış"

Anahtar kelime yazımı:
  "kalem"  -> kelimenin başında arar (kalem, kalemi, kalemlik ...)
  "=su"    -> yalnızca tam kelime olarak arar (sunum, supangle eşleşmez)
Türkçe karakter ve büyük/küçük harf farkı önemsizdir. Sonu k / p / t / g ile biten kelime
yumuşamayı da yakalar: "kaşık" yazmak "kaşığı"nı da bulur (kelimeyi sözlükteki hâliyle yaz).
ZAYIF_KELIMELER / ZAYIF_IFADELER'deki kelimeler tek başına karar vermez; faturanın ya da
firmanın baskın grubu başka bir grubu gösteriyorsa o geçerlidir.
"""

import re
import unicodedata

# Kural sürümü: kelime kuralları değişince artırılır. Program açılışta kayıtlı veritabanının sürümüne bakar; eskiyse
# bütün satırları yeni kurallarla yeniden gruplar (veritabani._kurallar_degistiyse_grupla). Elle atamalar korunur.
# 1: V.1.0 (27.11.2026 ölçümü)   2: 01.12.2026 ölçümü (yanlış anlamda eşleşen kelimeler)
# 3: SSD / disk birim tutarı VUK demirbaş sınırını aşıyorsa Demirbaş, aşmıyorsa Bilişim Sarf (karar 01.12.2026)
# 4: özel güvenlik hizmeti, çevre temizlik vergisi, havuz kimyasalı (24.12.2026)
# Kurallar değişince grubu olan satır yer değiştirmez; yalnız açık aydaki, kaydedilmemiş, gruplanmamış satır tamamlanır (veritabani.yeniden_grupla).
KURAL_SURUMU = 4

YEME = "Yeme İçme"
EGITIM = "Eğitim ve Öğretim"
DEMIRBAS = "Demirbaş"
TAMIR = "Tamir Bakım"
ENERJI = "Enerji (Elektrik, Doğalgaz, Su)"
ILETISIM = "İletişim"
KIRTASIYE = "Kırtasiye ve Baskı"
TEMIZLIK = "Temizlik ve Hijyen"
GIYIM = "Giyim ve Tekstil"
REKLAM = "Reklam ve Tanıtım"
ORGANIZASYON = "Organizasyon, Gezi ve Etkinlik"
KIRA = "Kira ve Kiralama"
BILISIM = "Bilişim ve Yazılım"
DANISMANLIK = "Danışmanlık ve Müşavirlik"
SAGLIK = "Sağlık ve İş Güvenliği"
ULASIM = "Ulaşım ve Taşıt"
KARGO = "Kargo ve Nakliye"
FINANS = "Finansman, Banka ve Sigorta"
VERGI = "Vergi, Resmi Harç ve Aidat"
DIGER = "Diğer"
GRUPSUZ = "Gruplanmamış"

OZEL_GUVENLIK = "Özel Güvenlik Hizmeti"

GRUPLAR = [
    YEME, EGITIM, DEMIRBAS, TAMIR, ENERJI, ILETISIM, KIRTASIYE, TEMIZLIK, GIYIM,
    REKLAM, ORGANIZASYON, KIRA, BILISIM, DANISMANLIK, SAGLIK, ULASIM, KARGO,
    FINANS, VERGI, DIGER,
]

# Grafiklerde her grubun rengi sabit kalsın
RENKLER = {
    YEME: "#e4572e", EGITIM: "#3bb273", DEMIRBAS: "#2e86ab", TAMIR: "#8d6a9f",
    ENERJI: "#f3a712", ILETISIM: "#ffc914", KIRTASIYE: "#17bebb", TEMIZLIK: "#76b041",
    GIYIM: "#d36582", REKLAM: "#ff8c42", ORGANIZASYON: "#b388eb", KIRA: "#4f6d7a",
    BILISIM: "#31708e", DANISMANLIK: "#5c6b73", SAGLIK: "#c1292e", ULASIM: "#a26769",
    KARGO: "#dd6e42", FINANS: "#9a348e", VERGI: "#7a9e7e", DIGER: "#8e8e8e",
    GRUPSUZ: "#c8c8c8",
}
EK_RENKLER = ["#c0d6df", "#6c464f", "#e0a458", "#419d78", "#2d3047", "#93b7be"]

# Yer / duvar kaplaması ölçüleri. Ölçü tek başına karar vermez (ICERIDE_ZAYIF): aynı kalemde belirleyici bir ad varsa
# o geçerlidir – "MARKET POŞETİ 30*60" poşettir, "60X60 LED PANEL" aydınlatmadır; yalnız ölçü varsa ("… PARLAK BEYAZ 30*60")
# yapı malzemesi sayılır (01.12.2026).
OLCU_IFADELERI = ["30*60", "60*60", "30x60", "60x60", "30x85", "45/45", "15/90", "21x122", "60x120", "33x33"]

# (grup, alt grup, anahtar kelimeler). Sıra önemlidir: üstteki kural önce denenir.
KALEM_KURALLARI = [
    # --- 0) Başka kelimelerle karışan teknik terimler ve çok genel adlar
    (TAMIR, "Yapı & Tadilat Malzemeleri", ["sandvic panel", "sandivic panel", "granit", "mermer",
                                           "levha", "ofis bolme", "bolme profil", "dograma",
                                           "lamine cam", "seramik", "rektifiye", "rekt."]),
    (DEMIRBAS, "Jeneratör & Enerji Ekipmanları", ["pv panel", "solar", "gunes enerji"]),
    (KIRTASIYE, "Toner & Kartuş", ["cyan", "magenta", "yellow", "=black"]),
    (DEMIRBAS, "Akıllı Tahta & Ekran", ["emkotech", "led 65", "led 75", "led 86", "ops pc"]),
    (DEMIRBAS, "Diğer Mobilya & Ekipman", ["mobilya gru", "mobilya gur"]),
    (DEMIRBAS, "Oyun Parkı & Spor Ekipmanları", ["oyun parki"]),
    (REKLAM, "Promosyon Ürünleri", ["bez canta"]),
    (DEMIRBAS, "Bilgisayar, Dizüstü & Tablet", ["=mbp", "macbook"]),
    (DEMIRBAS, "Güvenlik Sistemleri", ["arac takip"]),
    (BILISIM, "Web & Bilişim Hizmetleri", ["uzak masa", "destek hizmet"]),
    (KIRTASIYE, "Ofis Masa Gereçleri", ["masa takvim", "masa saati"]),
    (YEME, "Mutfak Sarf & Ambalaj", ["servis kagidi", "tepsi kagidi", "tepsi alti"]),
    (DEMIRBAS, "Mutfak Gereçleri & Züccaciye", ["=tepsi"]),
    (DEMIRBAS, "Endüstriyel Mutfak Ekipmanları", ["bulasik yikama mak", "bulasik yik", "konveyor"]),
    (DEMIRBAS, "Bilgisayar Çevre Birimleri & Ağ", ["fortigate"]),
    (KIRTASIYE, "Sanat, Hobi & Etkinlik Malzemeleri", ["boyama", "pastel boya", "mandala",
                                                       "resim dosya"]),
    (EGITIM, "Kitap & Yayın", ["soru bank", "degerler egitimi"]),
    (DEMIRBAS, "Klima, Isıtma & Havalandırma", ["=vrv", "dis unite", "ic unite", "daikin"]),
    (EGITIM, "Dijital Eğitim Platformları & Lisanslar", ["dijital okuma", "dijital kutuphane",
                                                         "robotik", "kodlama", "=lms"]),
    (EGITIM, "Eğitim, Atölye & Seminer Hizmetleri", ["atolye hizmet", "atolye bedel"]),
    (BILISIM, "Web & Bilişim Hizmetleri", ["web sistem", "web site", "web tasarim", "=crm"]),
    (DEMIRBAS, "Masa", ["yemek masasi"]),
    (DEMIRBAS, "Mutfak Gereçleri & Züccaciye", ["yemek tabak", "yemek kasik", "yemek catal",
                                                "yemek bicak", "yemek takim"]),
    (YEME, "Hazır Yemek, Catering & Restoran", ["=yemek", "yemek2", "araogun", "ogun bedeli"]),
    (YEME, "Et, Tavuk & Balık", ["=et", "karkas", "=dana", "=kuzu"]),
    (ULASIM, "Öğrenci, Personel & Gezi Taşımacılığı", ["ulasim bedeli", "=ulasim", "ogrenci servis",
                                                       "personel servis", "servis tasima", "gezi servis"]),
    (ORGANIZASYON, "Gezi & Etkinlik Giriş Ücretleri", ["grup giris", "ogrenci giris", "gezi ucret",
                                                        "alan kullanim"]),
    (ORGANIZASYON, "Organizasyon Hizmetleri", ["etkinlik bedeli"]),
    (TAMIR, "Yangın Sistemleri Dolum & Bakım", ["sondurme", "dav.sis", "dolumu"]),
    (TEMIZLIK, "Kağıt Ürünleri (Tuvalet Kağıdı, Havlu, Peçete)", ["disp.hav", "dispenser havlu",
                                                                 "makine havlusu", "=havlu"]),
    (ENERJI, "Elektrik", ["enerji bedeli"]),
    # --- 1) Yanlış anlaşılmaya açık kalıplar en başta
    (YEME, "İçecek & Su", ["bardak su", "pet su", "damacana", "=su 19", "maden suyu"]),
    (YEME, "Hazır Yemek, Catering & Restoran", [
        "personel yemek", "yemek bedeli", "ogle yemegi", "yemek hizmet", "kahvalti bedeli",
        "okul yemek", "salatbar", "ara ogun", "catering", "tabldot", "menu"]),
    (TEMIZLIK, "Kağıt Ürünleri (Tuvalet Kağıdı, Havlu, Peçete)", [
        "tuvalet kag", "tuv.kag", "kagit havlu", "havlu kag", "pecete", "z katlama",
        "ice cekmeli", "cimcif"]),
    (YEME, "Mutfak Sarf & Ambalaj", [
        "kagit bardak", "karton bardak", "bardak karton", "kopuk tabak", "karton tabak", "kagit tabak",
        "plastik tabak", "tabak plastik", "tabak karton", "kullan at tabak", "kase sup", "supcase",
        "plastik catal", "plastik kasik", "pipet", "strec", "aluminyum folyo", "pisirme kag",
        "yagli kag", "kilitli poset", "buzdolabi poset", "servis kagidi", "tepsi kagidi",
        "tepsi alti", "amerikan servis"]),
    (TEMIZLIK, "Temizlik & İlaçlama Hizmeti", [
        "zararli mucadele", "ilaclama", "yem istasyonu", "hasere", "temizlik hizmet"]),
    (VERGI, "Resmi Kurum Harç & Ücretleri", ["cevre temizlik verg"]),
    (TEMIZLIK, "Çöp Poşeti", ["cop poset", "cop torba", "cop kovasi poset"]),
    (KIRA, "Yazıcı & Fotokopi Kiralama", [
        "yazici kiralama", "fotokopi kiralama", "sayfa basi", "cihaz kira", "kopya bedeli",
        "siyah beyaz baski", "renkli baski adet"]),
    (KIRA, "Araç Kiralama", ["arac kiralama", "arac kira", "otomobil kira"]),
    (KIRA, "Bina, Arsa & Salon Kirası", ["salon kira", "isyeri kira", "bina kira", "kira bedeli",
                                         "kira stopaj"]),
    (KIRA, "Güvenlik Sistemi Kiralama", ["alarm kira", "alarm izleme", "guvenlik sistemi kira"]),
    (KIRA, "Diğer Kiralama", ["kiralama"]),
    (BILISIM, "Okul Yönetim Yazılımı (K12NET)", ["k12net", "k12 net", "okul yonetim"]),
    (BILISIM, "E-İmza, E-Fatura, KEP & Mali Mühür", [
        "e-imza", "elektronik imza", "e-fatura", "e fatura", "e-arsiv", "kontor", "=kep",
        "mali muhur", "e-defter"]),
    (BILISIM, "Yazılım, Lisans & Bilişim Hizmetleri", [
        "microsoft 365", "office 365", "windows", "antivirus", "yazilim", "lisans yenileme",
        "google workspace", "hosting", "alan adi", "domain", "sunucu kira", "bulut dep", "bulut hizmet",
        "bulut yedek", "bulut sunucu", "microsoft office", "ms office"]),
    (DANISMANLIK, "Mali Müşavirlik & Muhasebe", ["smmm", "mali musavir", "muhasebe", "denetim ucret",
                                                  "bagimsiz denetim"]),
    (DANISMANLIK, "Genel Danışmanlık", ["danismanlik", "avukat", "hukuk", "noter"]),
    (SAGLIK, "İş Sağlığı & Güvenliği Hizmeti", ["is guvenligi", "isyeri hekimi", "osgb", "isg hizmet"]),
    (SAGLIK, "Revir & İlk Yardım Malzemeleri", [
        "ilac", "ilkyardim", "ilk yardim", "revir", "eczane", "tibbi", "medikal", "ates olcer",
        "tansiyon", "yara band", "flaster", "gazli bez", "sargi bezi"]),
    (FINANS, "POS & Ödeme Hizmeti Komisyonu", ["komisyon", "=pos", "sanal pos", "odeme hizmet",
                                                "vpos", "tahsilat hizmet"]),
    (FINANS, "Banka & Finansal Hizmetler", ["=banka", "banka masraf", "havale", "faiz", "kredi karti", "sigorta poli",
                                            "kasko", "trafik sigorta"]),
    (KARGO, "Kargo & Nakliye", ["nakliye", "kargo", "kurye", "tasima bedeli", "tasimabedeli",
                                 "lojistik", "gonderi"]),
    (ULASIM, "Öğrenci, Personel & Gezi Taşımacılığı", [
        "servis ucreti", "servis bedeli", "ogrenci servis", "personel servis", "otobus kira",
        "tasimacilik", "transfer hizmet", "gezi ulasim"]),
    (ULASIM, "Akaryakıt", ["akaryakit", "motorin", "benzin", "kursunsuz", "euro diesel", "=lpg",
                           "adblue"]),
    (ULASIM, "Otopark & Yol Geçiş", ["otopark", "=hgs", "=ogs", "kopru gecis", "otoyol"]),
    (ULASIM, "Seyahat & Konaklama", ["konaklama", "=otel", "otelde", "otelin", "ucak bilet", "seyahat"]),
    (ULASIM, "Araç Bakım & Onarım", ["arac bakim", "=lastik", "oto lastik", "periyodik bakim", "oto yikama",
                                      "egzoz", "muayene ucret"]),
    (ILETISIM, "SMS Hizmeti", ["=sms", "toplu mesaj"]),
    (ILETISIM, "Mobil Hat", ["mobil hat", "tt mobil", "hat ucret", "dakika paket", "mobil data"]),
    (ILETISIM, "İnternet", ["internet", "=adsl", "fiber", "vdsl", "metro ethernet", "smart business"]),
    (ILETISIM, "Sabit Telefon & İnternet", ["sabit telefon", "pstn", "telefon hizmet"]),
    (ENERJI, "Elektrik", ["enerji tuk", "aktif enerji", "dagitim bedeli", "elektrik tuketim",
                          "reaktif", "trt payi", "enerji fon"]),
    (ENERJI, "Doğalgaz", ["=dogalgaz", "=dogal gaz", "=sm3"]),  # "doğalgazlı ocak" enerji değil
    (ENERJI, "Su", ["atik su bedel", "atik su ucret", "su bedeli", "su tuketim", "su fatura", "kanalizasyon"]),
    (VERGI, "Resmi Kurum Harç & Ücretleri", ["harc", "aidat", "oda kayit", "ruhsat", "belediye"]),
    (VERGI, "Patent & Marka Tescil", ["marka tescil", "patent"]),
    (DIGER, "Yansıtma Bedelleri", ["yansitma"]),
    # --- 2) Organizasyon ve hediye
    (ORGANIZASYON, "Gezi & Etkinlik Giriş Ücretleri", [
        "giris bileti", "muze", "giris ucret", "gezi bedeli", "tiyatro", "sinema bilet", "bilet",
        "gise bedeli"]),
    (ORGANIZASYON, "Çiçek & Hediye", ["=cicek", "aranjman", "buket", "celenk"]),
    (ORGANIZASYON, "Hediye, Ödül & Hediye Kartı", ["hediye karti", "hediye ceki", "gift card",
                                                     "plaket", "madalya", "kupa", "hediye"]),
    (ORGANIZASYON, "Süsleme & Parti Malzemeleri", ["balon", "parti", "susleme", "konfeti", "simli"]),
    (ORGANIZASYON, "Organizasyon Hizmetleri", ["organizasyon", "ses isik", "sahne kurulum",
                                               "mezuniyet", "etkinlik hizmet"]),
    # --- 3) Adı tek başına yeterli olan gıdalar
    (YEME, "Et, Tavuk & Balık", ["kiyma", "kusbasi", "tavuk", "pilic", "=hindi", "sucuk", "sosis",
                                 "=salam", "schnitzel", "kofte", "biftek", "antrikot", "bonfile",
                                 "mezgit", "somon", "levrek", "cupra", "=balik", "baget tavuk"]),
    (YEME, "Süt Ürünleri & Yumurta", ["yogurt", "peynir", "kasar", "tereyag", "tereye", "yumurta",
                                      "=sut", "ayran", "labne", "kaymak", "lor", "kefir"]),
    (YEME, "Sıvı & Katı Yağlar", ["aycicek", "zeytinyag", "zeytin yag", "margarin", "misir yag",
                                  "kizartma yag"]),
    (YEME, "Unlu Mamul & Ekmek", ["ekmek", "simit", "pogaca", "unlu mamul", "pide", "lavas",
                                  "tost ekmeg", "sandvic", "pasta", "kek", "borek", "=acma",
                                  "pizza", "hamburger", "manti"]),
    (YEME, "Kuru Gıda & Bakliyat", ["makarna", "pirinc", "bulgur", "mercimek", "nohut", "fasulye",
                                    "=un", "irmik", "seker", "=tuz", "nisasta", "sehriye", "yulaf"]),
    (YEME, "Baharat, Sos & Hazır Karışım", ["salca", "ketcap", "mayonez", "baharat", "kimyon",
                                            "karabiber", "pul biber", "kekik", "tarcin", "=sos",
                                            "corba", "bulyon", "toz biber", "=kori"]),
    (YEME, "Kahvaltılık & Tatlı", ["recel", "pekmez", "tahin", "=helva", "helvasi", "=bal",
                                   "zeytin", "krem cikolata", "tatli", "sutlac", "puding"]),
    (YEME, "Atıştırmalık & Kuruyemiş", ["biskuvi", "kurabiye", "cikolata", "lokum", "kuruyemis",
                                        "gofret", "cips", "kraker", "findik", "fistik", "ceviz",
                                        "leblebi", "kuru uzum", "kuru kayisi", "=bar", "dondurma",
                                        "madlen"]),
    (YEME, "Çay, Kahve & Sıcak İçecek", ["=cay", "=kahve", "kahvesi", "kahveler", "kahvelik", "nescafe", "sahlep", "kakao",
                                         "bitki cayi", "oralet"]),
    (YEME, "İçecek & Su", ["meyve su", "=su", "gazoz", "=kola", "soda", "limonata", "ice tea",
                           "su 0,5", "su 0.5"]),
    (YEME, "Sebze & Meyve", ["domates", "salatalik", "patates", "sogan", "brokoli", "visne",
                             "sebze", "meyve", "limon", "elma", "portakal", "mandalina", "muz", "karpuz", "kavun",
                             "uzum", "kayisi", "incir", "marul", "maydanoz", "biber", "havuc",
                             "kabak", "patlican", "ispanak", "lahana"]),
    (YEME, "Konserve & Dondurulmuş Gıda", ["konserve", "dond.", "dondurulmus", "tursu"]),
    # --- 4) Tamir ve işçilik, demirbaş kelimelerinden önce gelmeli
    (TAMIR, "Yangın Sistemleri Dolum & Bakım", ["yangin tupu dolum", "tup dolum", "yangin sistem bakim"]),
    (TAMIR, "Klima, Mekanik & Cihaz Bakım-Onarım", ["klima bakim", "kombi bakim", "asansor bakim",
                                                    "kazan bakim", "chiller", "cihaz bakim",
                                                    "havalandirma kanal", "fittings"]),
    (TAMIR, "Bilgisayar & Elektronik Onarım", ["bilgisayar tamir", "ekran degisim", "anakart",
                                               "teknik servis", "format atma"]),
    (TAMIR, "Tadilat, İnşaat & Dekorasyon İşleri", ["tadilat", "insaat", "dekorasyon", "izolasyon",
                                                    "alcipan", "asma tavan", "boya badana",
                                                    "fayans dosem", "parke dosem", "hafriyat",
                                                    "duvar kag", "kaplama"]),
    (TAMIR, "Bahçe & Peyzaj", ["peyzaj", "=bahce", "bahce duzen", "bahce bakim", "cim ", "fidan", "toprak",
                               "gubre", "sulama", "saksi", "ciceklik"]),
    (TAMIR, "Genel Tamir, Bakım & Servis", ["onarim", "tamir", "bakim", "iscilik", "montaj",
                                            "servis hizmet", "ariza", "yedek parca"]),
    # --- 5) Eğitim
    (EGITIM, "Dijital Eğitim Platformları & Lisanslar", ["platform", "portal", "online stem", "stem icerik", "abonelik", "dijital icerik",
                                                         "online egitim", "uyelik", "lisans"]),
    (EGITIM, "Sınav, Ölçme & Değerlendirme", ["deneme sinav", "sinav", "olcme", "degerlendirme",
                                              "deneme"]),
    (EGITIM, "Eğitim, Atölye & Seminer Hizmetleri", ["seminer", "egitim hizmet", "atolye calis",
                                                     "kurs ucret", "workshop", "egitim bedeli", "=egitim",
                                                     "binicilik", "tirmanis", "yuzme etkinlik", "yuzme egitim",
                                                     "yuzme kurs"]),
    (EGITIM, "Laboratuvar & Deney Malzemeleri", ["deney", "laboratuvar malz", "bilim seti",
                                                 "mikroskop lam", "beher", "erlenmayer"]),
    (EGITIM, "Spor Malzemeleri", ["futbol topu", "basketbol topu", "voleybol topu", "=top",
                                  "atlama ip", "minder", "huni", "hulahoop", "spor malz"]),
    (EGITIM, "Kitap & Yayın", ["kitap", "fasikul", "kitapcik", "yayin", "soru bank", "dergi",
                               "hikaye", "roman", "masal", "ansiklopedi", "sozluk",
                               "book", "konu anlatim", "soru cozum", "yaprak test"]),
    (EGITIM, "Eğitim Materyali & Oyuncak", ["egitim materyal", "stem", "oyuncak", "oyun", "puzzle",
                                            "lego", "kelime kart", "fotografli kart", "birim kup",
                                            "geometri", "zeka", "abakus", "egitim seti",
                                            "montessori", "ahsap blok", "kukla"]),
    # --- 6) Demirbaş (alt grupları sabit kıymet listesinde kullanılır)
    (DEMIRBAS, "Taşıtlar (Araç Alımı)", ["toyota", "proace", "octavia premium", "skoda", "berlingo", "minibus alim",
                                         "otomobil", "panelvan", "transit", "sasi no"]),
    (DEMIRBAS, "Akıllı Tahta & Ekran", ["akilli tahta", "etkilesimli", "interaktif", "m-led",
                                        "dokunmatik ekran", "akilli ekran"]),
    (DEMIRBAS, "Projeksiyon", ["projeksiyon", "projektor", "perde motorlu"]),
    (DEMIRBAS, "Bilgisayar, Dizüstü & Tablet", ["bilgisayar", "laptop", "notebook", "macbook", "imac",
                                                "tablet", "ipad", "all in one", "masaustu pc", "mac studio", "mac mini",
                                                "vostro", "thinkpad", "latitude", "chromebook"]),
    (DEMIRBAS, "Bilgisayar Çevre Birimleri & Ağ", ["monitor", "switch", "router", "access point",
                                                   "modem", "ups ", "sunucu", "server", "firewall"]),
    (DEMIRBAS, "Yazıcı & Ofis Makineleri", ["yazici", "fotokopi makine", "laminasyon makine",
                                            "ciltleme makine", "tarayici", "para sayma", "epson", "kyocera", "laserjet",
                                            "zimba makinasi", "kagit imha"]),
    (DEMIRBAS, "Telefon & Telsiz", ["iphone", "cep telefon", "telsiz", "santral", "ip telefon",
                                    "akilli telefon"]),
    (DEMIRBAS, "Ses, Görüntü & Sahne Ekipmanları", ["mikrofon", "hoparlor", "ses sistem", "amfi", "anfi",
                                                    "mikser", "televizyon", "=tv", "kamera",
                                                    "fotograf makine", "sahne"]),
    (DEMIRBAS, "Güvenlik Sistemleri", ["kayit cihaz", "nvr", "dvr", "cctv", "turnike", "kartli gecis",
                                       "alarm panel"]),
    (DEMIRBAS, "Yangın Güvenlik Ekipmanları", ["yangin tupu", "yangin dolab", "duman dedektor"]),
    (DEMIRBAS, "Klima, Isıtma & Havalandırma", ["klima", "=kombi", "kombisi", "radyator", "isitici", "vantilator",
                                                "nem alma", "hava temizleyici", "fan coil", "kalorifer"]),
    (DEMIRBAS, "Jeneratör & Enerji Ekipmanları", ["jenerator", "inverter", "gunes paneli", "aku "]),
    (DEMIRBAS, "Endüstriyel Mutfak Ekipmanları", ["endustriyel", "rational", "kombi firin",
                                                  "bulasik makine", "sogutucu dolap", "benmari",
                                                  "ocak", "davlumbaz", "salamander", "patates soyma",
                                                  "hamur yogurma", "dilimleme makine"]),
    (DEMIRBAS, "Beyaz Eşya & Elektrikli Aletler", ["buzdolabi", "derin dondurucu", "camasir makine",
                                                   "kurutma makine", "mikrodalga", "kahve makine",
                                                   "cay makine", "su sebili", "sebil", "su aritma",
                                                   "supurge", "karcher", "utu", "kettle", "blender",
                                                   "firin"]),
    (DEMIRBAS, "Atölye Makineleri & El Aletleri", ["matkap", "torna", "kompresor", "testere makine",
                                                   "taslama", "kaynak makine", "3d yazici", "lazer kesim",
                                                   "aku vidalama", "akulu vidalama", "sarjli vidalama",
                                                   "vidalama makine", "zimpara makine", "tezgah tipi testere",
                                                   "dekupaj testere", "dekupaj kil testere"]),
    (DEMIRBAS, "Laboratuvar Ekipmanları", ["mikroskop", "=teleskop", "etuv", "hassas terazi"]),
    (DEMIRBAS, "Müzik Aletleri", ["piyano", "gitar", "keman", "bateri", "org ", "ukulele",
                                  "blok flut", "darbuka", "ritim seti"]),
    (DEMIRBAS, "Oyun Parkı & Spor Ekipmanları", ["oyun parki", "kaydirak", "salincak", "basketbol pota",
                                                 "kale file", "masa tenisi", "trambolin", "kosu band"]),
    (DEMIRBAS, "Öğrenci Sırası", ["ogrenci sira", "kisilik sira", "siralari", "ogrenci masa"]),
    (DEMIRBAS, "Sandalye", ["sandalye"]),
    (DEMIRBAS, "Koltuk & Kanepe", ["koltuk", "kanepe", "berjer", "makam koltu", "ofis koltu"]),
    (DEMIRBAS, "Tabure, Puf & Bank", ["tabure", "=puf", "bank ", "minder koltuk"]),
    (DEMIRBAS, "Masa", ["masa", "calisma masasi", "toplanti masasi", "yemek masasi"]),
    (DEMIRBAS, "Dolap & Vestiyer", ["dolap", "vestiyer", "portmanto", "ayakkabilik", "kesonlu", "keson"]),
    (DEMIRBAS, "Raf & Kitaplık", ["kitaplik", "=raf", "=rafi", "raflar", "rafli", "etajer"]),  # "rafi" değil: "RAFİNE TUZ"
    (DEMIRBAS, "Yazı Tahtası & Pano", ["yazi tahtasi", "beyaz tahta", "mantar pano", "pano", "flipchart"]),
    (DEMIRBAS, "Halı, Perde & Mefruşat", ["hali", "perde", "=stor", "kilim", "yer karosu", "zebra"]),
    (DEMIRBAS, "Mutfak Gereçleri & Züccaciye", ["tencere", "kevgir", "=tava", "=kazan", "=kazani", "surahi",
                                                "=tabak", "tabagi", "bardak", "catal", "kasik",
                                                "bicak", "kase", "termos", "tepsi", "cirpma",
                                                "gastronom", "kupa bardak", "fincan"]),
    (DEMIRBAS, "Diğer Mobilya & Ekipman", ["mobilya", "sehpa", "metal ayak", "duvar saati", "terazi",
                                           "=kasa", "sezlong", "paravan", "konsol"]),
    # --- 7) Kırtasiye
    (KIRTASIYE, "Toner & Kartuş", ["toner", "kartus", "drum", "murekkep"]),
    (KIRTASIYE, "Fotokopi & Baskı Kağıdı", ["a4", "a-4", "a3", "a-3", "fotokopi kag", "fot.kag",
                                            "fotokopi kagidi"]),
    (KIRTASIYE, "Baskı, Fotokopi & Matbaa Hizmetleri", ["matbaa", "baski hizmet", "ofset", "dijital baski",
                                                        "fotokopi cekim", "cilt hizmet", "muhtelif baski"]),
    (KIRTASIYE, "Laminasyon & Ciltleme Sarf", ["laminasyon", "asetat", "spiral", "cilt kapak"]),
    (KIRTASIYE, "Pil", ["=pil", "pilleri", "alkalin", "kalem pil", "ince pil", "aa pil", "aa kalem", "aa alkalin", "=aaa",
                        "lr03", "=lr6", "lr44"]),
    (KIRTASIYE, "Bilişim Sarf (USB, Bellek, Filament)", ["usb", "flash bellek", "hafiza kart", "bellek",
                                                         "ssd", "filament", "klavye", "mouse",
                                                         "adaptor", "sarj", "hdmi", "kablo usb",
                                                         "harddisk", "hard disk", "=hdd", "sata", "ddr3", "ddr4",
                                                         "ddr5", "sodimm"]),
    (KIRTASIYE, "Kalem & Yazı Gereçleri", ["kalem", "kursun", "tukenmez", "marker", "markor", "eskiz", "fosforlu",
                                           "boya kalem", "silgi", "kalemtras"]),
    (KIRTASIYE, "Ofis Masa Gereçleri", ["zimba", "delgec", "makas", "cetvel", "atac", "bant kesici",
                                        "kalemlik", "evrak rafi"]),
    (KIRTASIYE, "Sanat, Hobi & Etkinlik Malzemeleri", ["=eva", "fon kartonu", "elisi",
                                                       "guaj", "sulu boya", "parmak boya",
                                                       "oyun hamuru", "slime", "yapistirici",
                                                       "sicak silikon", "pon pon",
                                                       "goz oynar", "tuval", "akrilik boya",
                                                       "iplik", "yumak", "orgu ip", "nakis ip", "amigurumi", "punch ip",
                                                       "punch igne", "punch set", "punch nakis", "punch kasnak",
                                                       "makrome", "rafya", "kurdele", "ponpon", "sonil", "kirnap",
                                                       "=jut", "puskul ip", "boyutlu boya", "kumas boya", "yuz boya",
                                                       "goblen", "kanavice", "sticker", "boncuk",
                                                       "kraft", "karton"]),
    (KIRTASIYE, "Dosyalama, Defter & Ofis Sarf", ["defter", "ajanda", "dosya", "klasor", "kirtasiye",
                                                  "bant", "zarf", "post-it", "yapiskan not",
                                                  "etiket", "kagit", "mukavva", "sunum kumanda", "takvim"]),
    # --- 8) Temizlik
    (TEMIZLIK, "Temizlik Ekipmanları", ["=mop", "paspas", "firca", "=kova", "faras", "cekpas",
                                        "temizlik arabasi", "dispenser", "dispanser", "sunger",
                                        "temizlik bezi", "=bez"]),
    (TEMIZLIK, "Hijyen & Koruyucu Malzemeler", ["eldiven", "maske", "bone", "galos", "onluk naylon",
                                                "dezenfektan", "el antiseptik"]),
    (TEMIZLIK, "Kişisel Bakım & Hijyen", ["sampuan", "dis macunu", "dis firca", "islak mendil",
                                          "kolonya", "krem", "deodorant"]),
    (TEMIZLIK, "Çöp Poşeti", ["cop", "=poset"]),
    (TEMIZLIK, "Temizlik Kimyasalları & Sarf", ["deterjan", "sabun", "camasir suyu", "temizlik",
                                                "yag cozucu", "kirec", "parlatici", "cam sil",
                                                "yuzey temiz", "bulasik", "yumusatici", "koku",
                                                "oda parfum", "temizleyici", "tuz tablet", "hepa", "filtre"]),
    # --- 9) Giyim
    (GIYIM, "Personel İş Kıyafeti", ["is elbise", "is kiyafet", "asci kiyafet", "asci onluk",
                                     "is ayakkabi", "reflektor", "yelek is", "=cizme", "cizmesi",
                                     "cizmeler"]),
    (GIYIM, "Öğrenci & Personel Kıyafeti", ["forma", "onluk", "0 yaka", "v yaka", "polo yaka",
                                            "esofman", "tisort", "t-shirt", "sweat", "gomlek",
                                            "pantolon", "=etek", "kumas", "kravat", "=mont",
                                            "polar", "ayakkabi", "=kep", "=bere", "hirka", "esof", "esarp", "elbise",
                                            "yelek", "sort", "tayt", "corap", "kaban", "ceket", "penye"]),
    # --- 10) Reklam
    (REKLAM, "Dijital Reklam & Sosyal Medya", ["sosyal medya", "google ads", "meta reklam", "instagram",
                                               "facebook", "dijital reklam", "seo", "youtube"]),
    (REKLAM, "Açık Hava Reklamı", ["billboard", "raket", "megalight", "acik hava", "otobus giydirme",
                                   "bina giydirme", "branda baski"]),
    (REKLAM, "Basılı Tanıtım & Tabela", ["tabela", "afis", "brosur", "el ilani", "katalog baski",
                                         "roll up", "rollup", "kirlangic", "banner", "vinil",
                                         "folyo baski", "laminasyonlu baski", "canvas", "totem"]),
    (REKLAM, "Promosyon Ürünleri", ["promosyon", "logolu", "baskili kupa", "baskili kalem",
                                    "anahtarlik", "bez canta"]),
    (REKLAM, "Diğer Reklam & Tanıtım", ["reklam", "tanitim", "ilan"]),
    # --- 11) Tamir malzemeleri
    (TAMIR, "Elektrik Malzemeleri & Tesisatı", ["=kablo", "=kablosu", "kablolar", "kablosun", "kablolu makara", "=kablolu", "=kablosuz", "sensor", "aydinlatma", "ampul", "=led",
                                                "armatur", "priz", "sigorta", "anahtar priz",
                                                "kontaktor", "projektor led", "spot", "elektrik malz"]),
    (TAMIR, "Sıhhi Tesisat & Mekanik", ["vana", "cekvalf", "boru", "pprc", "dirsek", "musluk",
                                        "batarya", "rezervuar", "klozet", "lavabo", "sifon",
                                        "nipel", "rakor", "hidrofor", "pompa", "tesisat", "manson"]),
    (TAMIR, "Mobilya Tamir & Yedek Parça", ["mentese", "kapi kolu", "sandalye ayak", "tekerlek",
                                            "ray ", "kulp"]),
    (TAMIR, "Hırdavat & Nalburiye", ["vida", "dubel", "civata", "=civi", "testere", "bicak agzi",
                                     "silikon", "kilit", "macun", "izole", "elektrod", "papuc",
                                     "zincir", "halat", "merdiven", "el aleti", "tornavida", "pense",
                                     "kosebent", "tabanca"]),
    (TAMIR, "Yapı & Tadilat Malzemeleri", ["tiner", "boya", "mdf", "pvc", "duvar kagidi", "alci",
                                           "cimento", "fayans", "parke", "seramik yapistir",
                                           "beton", "kum ", "tugla", "yalitim", "tasyunu", "osb",
                                           "suntalam", "branda", "=cam", "=kapi", "kapisi", "kapilar", "kapi kanat", "celik kapi", "petek tavan",
                                           "pencere", "=boya kahve", "=boyasi kahve"]),  # renk adı olarak "kahve"
    # 24.12.2026: en sonda – kamera, iş kıyafeti, kiralama gibi malı anlatan kural önce gelir ("GÜVENLİK GÖREVLİSİ MONTU" giyimdir)
    (TEMIZLIK, "Temizlik Kimyasalları & Sarf", ["havuz kimyasal"]),
    (DIGER, OZEL_GUVENLIK, ["guvenlik hizmet", "ozel guvenlik bedel", "guvenlik personeli hizmet", "guvenlik gorevlisi hizmet"]),
]

# Listenin en başına eklenen, dökümlerde görülen belirleyici ifadeler (hepsi güçlü ipucu).
ONCELIKLI_KURALLAR = [
    # 01.12.2026 ölçümü: kelimenin başka anlamda eşleştiği kalıplar. Malzemeyi, yeri, rengi ya da ölçüyü söyleyen kelime
    # ("süt", "bahçe", "kahverengi", "30*60") ardından asıl ad geliyorsa karar vermez: "SÜT SÜZGEÇ" mutfak gereci,
    # "SOSİS TABANCASI" silikon tabancası, "PİL YATAĞI" yedek parça, "ÇEKİRDEK KAHVE" kahve, "RAFİNE TUZ" gıdadır.
    (TAMIR, "Sıhhi Tesisat & Mekanik", ["yer suzge", "cikisli suzgec"]),
    (DEMIRBAS, "Mutfak Gereçleri & Züccaciye", ["suzgec"]),
    (TAMIR, "Hırdavat & Nalburiye", ["sosis tabanca", "sosis silikon", "hava tabanca", "matkap uc", "testere bicak",
                                     "freze uc", "dubel", "yer mentese"]),
    (TAMIR, "Genel Tamir, Bakım & Servis", ["pil yatag", "pil kapag"]),
    (TAMIR, "Elektrik Malzemeleri & Tesisatı", ["pil yuva", "led panel", "slim panel", "backlight"]),
    (KIRTASIYE, "Pil", ["cr2032", "cr2025", "cr2016", "cr 2032", "cr 2025", "cr 2016", "cr123", "cr 123"]),
    (YEME, "Çay, Kahve & Sıcak İçecek", ["cekirdek kahve", "kahve cekirdeg"]),
    (YEME, "Kuru Gıda & Bakliyat", ["rafine tuz", "tuz rafine", "iyotlu tuz", "sofra tuz", "rafine seker"]),
    (TAMIR, "Yangın Sistemleri Dolum & Bakım", ["davlumbaz sondurme", "davlumbaz yss", "davlumbaz tipi otomatik",
                                                "otomatik davlumbaz"]),
    (KIRTASIYE, "Bilişim Sarf (USB, Bellek, Filament)", ["kablolu klavye", "kablolu mouse"]),
    (DEMIRBAS, "Güvenlik Sistemleri", ["guvenlik harddisk", "guvenlik hdd", "7/24 guvenlik"]),  # kayıt cihazı diski
    (TAMIR, "Yapı & Tadilat Malzemeleri", ["plastik yer karo"]),
    (EGITIM, "Eğitim Materyali & Oyuncak", ["su tabanca"]),
    (TEMIZLIK, "Hijyen & Koruyucu Malzemeler", ["cerrahi maske", "telli maske", "maske 50", "=n95", "=ffp2"]),
    (DEMIRBAS, "Endüstriyel Mutfak Ekipmanları", ["rafli tezgah", "rafsiz tezgah", "tablali tezgah", "eviyeli tezgah"]),
    # 27.11.2026 ölçümü: genel kelimenin başka bir malı yakaladığı kalıplar (ör. "ÇAM KARKAS PROFİL"
    # et, "BULAŞIK MAKİNESİ DETERJANI" demirbaş, "KABLOSUZ KLAVYE" elektrik kablosu sayılıyordu).
    (TEMIZLIK, "Temizlik Kimyasalları & Sarf", ["deterj", "parlatici", "oda sprey", "=h1a", "finish tablet", "fairy tablet",
                                                "bingo tablet", "bulasik makine tab"]),
    (TEMIZLIK, "Temizlik Ekipmanları", ["cam bez", "cali supurge", "supurge cali", "=toz torbasi",
                                        "=toz torbalari"]),
    (ORGANIZASYON, "Çiçek & Hediye", ["vazoda"]),
    (YEME, "Çay, Kahve & Sıcak İçecek", ["yellow label"]),
    (KIRTASIYE, "Sanat, Hobi & Etkinlik Malzemeleri", ["akrilik boya"]),
    (TAMIR, "Hırdavat & Nalburiye", ["panik bar"]),
    (TAMIR, "Genel Tamir, Bakım & Servis", ["rulman"]),
    (EGITIM, "Laboratuvar & Deney Malzemeleri", ["mezur", "dereceli silindir", "cam balon"]),
    (GIYIM, "Personel İş Kıyafeti", ["=bot"]),
    (TAMIR, "Yapı & Tadilat Malzemeleri", ["seryap", "derz"]),
    (YEME, "Atıştırmalık & Kuruyemiş", ["hindistan ceviz"]),
    (YEME, "Mutfak Sarf & Ambalaj", ["karton cay", "kagit cay", "plastik cay", "bardak altlik", "dantel kag"]),
    (DEMIRBAS, "Mutfak Gereçleri & Züccaciye", ["cay bardak", "cay takim", "cay seti", "kahve fincan", "kahve takim",
                                                "kahveci", "cay kazan"]),
    (DEMIRBAS, "Mutfak Gereçleri & Züccaciye", ["tatli kasik", "tatli catal", "cay kasik", "pasabahce", "p.bahce",
                                                "ent otel", "ent.otel", "dekorsuz", "tabldot tabak", "seramik kupa",
                                                "dograma bicak"]),
    (DEMIRBAS, "Endüstriyel Mutfak Ekipmanları", ["dograma makine", "sogan makine", "kiyma makine", "kiyma mak.",
                                                  "kombi firin"]),
    (DEMIRBAS, "Bilgisayar, Dizüstü & Tablet", ["matebook"]),
    (DEMIRBAS, "Bilgisayar Çevre Birimleri & Ağ", ["islemci", "ryzen"]),
    (DEMIRBAS, "Telefon & Telsiz", ["=redmi"]),
    (DEMIRBAS, "Ses, Görüntü & Sahne Ekipmanları", ["kulaklik"]),
    (DEMIRBAS, "Güvenlik Sistemleri", ["dahua", "=xvr", "gaz alarm", "alarm paket"]),
    (DEMIRBAS, "Yangın Güvenlik Ekipmanları", ["dedektor"]),
    (DEMIRBAS, "Raf & Kitaplık", ["kitaplik"]),
    (DEMIRBAS, "Diğer Mobilya & Ekipman", ["metalize saat", "dijital saat"]),
    (DEMIRBAS, "Yazıcı & Ofis Makineleri", ["imha makine"]),
    (KIRTASIYE, "Ofis Masa Gereçleri", ["masaustu saat", "masautu saat"]),
    (KIRTASIYE, "Bilişim Sarf (USB, Bellek, Filament)", ["kablosuz klavye", "kablosuz mouse", "klavye mouse",
                                                         "klavye & mouse"]),
    (KIRTASIYE, "Sanat, Hobi & Etkinlik Malzemeleri", ["=eva", "simli karton", "stencil", "dekorasyon kalem",
                                                       "resim kag", "seramik camur", "seramik hamur"]),
    (KIRTASIYE, "Dosyalama, Defter & Ofis Sarf", ["pos kag", "termal rulo"]),
    (TAMIR, "Yapı & Tadilat Malzemeleri", ["karkas profil", "cam karkas", "supurgelik", "floorpan", "maxilam",
                                           "kereste"]),
    (TAMIR, "Sıhhi Tesisat & Mekanik", ["atik su bor", "su borusu", "su pompa", "oksijen bariyer", "pe-xb", "lavabo batarya",
                                        "doner borulu"]),
    (TAMIR, "Elektrik Malzemeleri & Tesisatı", ["hoparlor kablo", "toprakli priz", "klemens"]),
    (TAMIR, "Klima, Mekanik & Cihaz Bakım-Onarım", ["esanjor", "dogalgaz baca", "baca imalat"]),
    (EGITIM, "Kitap & Yayın", ["hikayeler", "yeni baski", "dinledir"]),
    (EGITIM, "Sınav, Ölçme & Değerlendirme", ["surec degerlendirme"]),
    (EGITIM, "Eğitim Materyali & Oyuncak", ["et bebek", "abakus", "montessori", "robot kit", "robot olustur",
                                            "solar kit", "solar ucak", "solar yuruyen", "solar ve motor",
                                            "gunes enerjili robot", "gunes enerjili maket", "maket araba",
                                            "bloklar"]),
    (EGITIM, "Laboratuvar & Deney Malzemeleri", ["pastor pipet"]),
    (EGITIM, "Spor Malzemeleri", ["jimnastik"]),
    (KIRA, "Bina, Arsa & Salon Kirası", ["hali saha ucret", "hali saha kira"]),
    (SAGLIK, "İş Sağlığı & Güvenliği Hizmeti", ["asansor muayene", "asansor periyodik"]),
    (YEME, "Kahvaltılık & Tatlı", ["cam bali", "krem santi", "kuvertur", "kadayif"]),
    (YEME, "Çay, Kahve & Sıcak İçecek", ["karcay"]),
    (ORGANIZASYON, "Süsleme & Parti Malzemeleri", ["sosis balon", "dekorasyon balon"]),
    # önceki ölçümlerden
    (DEMIRBAS, "Jeneratör & Enerji Ekipmanları", ["jenerator", "sarj istasyon"]),
    (ORGANIZASYON, "Hediye, Ödül & Hediye Kartı", ["hediye karti", "hediye ceki"]),
    (EGITIM, "Kitap & Yayın", ["practice book", "students book", "student's book", "workbook", "=book", "hikayesi"]),
    (EGITIM, "Eğitim, Atölye & Seminer Hizmetleri", ["etkinligi"]),
    (DEMIRBAS, "Atölye Makineleri & El Aletleri", ["testere makine", "seramikci tornasi"]),
    (TAMIR, "Bilgisayar & Elektronik Onarım", ["anakart onarim", "fan degisim", "ekran degisim", "kart revizyon"]),
    (TAMIR, "Genel Tamir, Bakım & Servis", ["revizyon", "kacak giderilmesi", "bakim bedeli", "sokum montaj"]),
    (KIRTASIYE, "Kalem & Yazı Gereçleri", ["silgi"]),
    (BILISIM, "Web & Bilişim Hizmetleri", ["sla ve bakim", "bakim anlasma"]),
    (KIRTASIYE, "Dosyalama, Defter & Ofis Sarf", ["zimba teli", "blok not", "bloknot", "kupnot", "yaka kart",
                                                  "yaka ipi", "aski ipi"]),
    (KIRTASIYE, "Baskı, Fotokopi & Matbaa Hizmetleri", ["cam filmi", "folyo kesim", "pano baski", "poster baski", "=poster",
                                                        "fotoblok", "cogaltim", "ciltleme", "dekotali baski"]),
    (REKLAM, "Basılı Tanıtım & Tabela", ["katalog", "flama", "insert"]),
    (DEMIRBAS, "Bilgisayar, Dizüstü & Tablet", ["lenovo", "vivobook", "inspiron", "hp envy", "ideapad",
                                                "dell latitude", "dell vostro", "asus", "thinkbook"]),
    (DEMIRBAS, "Ses, Görüntü & Sahne Ekipmanları", ["osmo pocket", "viewsonic", "toshiba 58", "=dji"]),
    (DEMIRBAS, "Güvenlik Sistemleri", ["alarm sistem"]),
    (DEMIRBAS, "Endüstriyel Mutfak Ekipmanları", ["et kutugu", "gida dilimleme", "soyma makine", "pankek makine",
                                                  "calisma tezgah", "tezgah"]),
    (DEMIRBAS, "Beyaz Eşya & Elektrikli Aletler", ["bul mak"]),
    (TEMIZLIK, "Temizlik Kimyasalları & Sarf", ["bul.mk", "bul.parl", "toz klor"]),
    (DEMIRBAS, "Koltuk & Kanepe", ["konferans k", "konferans koltu"]),
    (DEMIRBAS, "Diğer Mobilya & Ekipman", ["banko", "oda takimi", "=ayna", "aynalar", "aynali", "tabaklar"]),
    (DEMIRBAS, "Oyun Parkı & Spor Ekipmanları", ["tahterevalli"]),
    (DEMIRBAS, "Halı, Perde & Mefruşat", ["polyamid"]),
    (DEMIRBAS, "Klima, Isıtma & Havalandırma", ["vantila"]),
    (TAMIR, "Klima, Mekanik & Cihaz Bakım-Onarım", ["r410", "evaparator", "evaporator", "fan motoru"]),
    (TAMIR, "Elektrik Malzemeleri & Tesisatı", ["transfer pano", "nhxmh", "trifaze", "smart mter", "sayac",
                                                "haberlesme donanim"]),
    (TAMIR, "Sıhhi Tesisat & Mekanik", ["hela tasi", "bicakli pompa"]),
    (TAMIR, "Yapı & Tadilat Malzemeleri", [
        "konfor+sinerji", "isicam", "rektefiye", "flex porselen", "silan", "astar", "ortopedik izg",
        "panel cit", "panel cati", "profil demir", "hazir beton", "c 30/37", "akustik", *OLCU_IFADELERI]),
    (ULASIM, "Öğrenci, Personel & Gezi Taşımacılığı", ["kisilik arac", "transfer bedeli", "arac transfer",
                                                         "gezisi"]),
    (ULASIM, "Araç Bakım & Onarım", ["motor yag", "sentetik yag", "5w30", "0w/20", "4seasons", "ultr grip"]),
    (SAGLIK, "İş Sağlığı & Güvenliği Hizmeti", ["periyodik kontrol", "periyodik muayene", "p.muayene"]),
    (VERGI, "Resmi Kurum Harç & Ücretleri", ["tesvik belgesi"]),
    (ORGANIZASYON, "Gezi & Etkinlik Giriş Ücretleri", ["okul ogrenci", "akvaryum", "acente giris", "kidzos"]),
    (ORGANIZASYON, "Çiçek & Hediye", ["orkide", "antoryum", "phalaenopsis"]),
    (EGITIM, "Sınav, Ölçme & Değerlendirme", ["kazanim den", "kazanim test", "sonu kazanim", "optik cevap", "optik form"]),
    (EGITIM, "Kitap & Yayın", ["problemler", "hafta bitince", "defterkitap", "dinlendiren defter",
                               "konu anlatimli"]),
    (EGITIM, "Eğitim Materyali & Oyuncak", ["ucurtma", "arduino", "robot araba", "=mbot", "3d pen",
                                            "electric kit", "bricky"]),
    (EGITIM, "Spor Malzemeleri", ["bowling"]),
    (YEME, "Hazır Yemek, Catering & Restoran", ["kahvalti", "yenek bedeli"]),
    (YEME, "İçecek & Su", ["nektar", "bardak 200"]),
    (YEME, "Çay, Kahve & Sıcak İçecek", ["caykur"]),
    (YEME, "Et, Tavuk & Balık", ["doner"]),
    (YEME, "Atıştırmalık & Kuruyemiş", ["hurma", "kestane"]),
    (YEME, "Diğer Gıda", ["gida satis", "=gida"]),
    (YEME, "Mutfak Sarf & Ambalaj", ["magaza poset", "my cup", "tepsi altlig"]),
    (TEMIZLIK, "Çöp Poşeti", ["battal", "jumbo siyah", "jumbo boy"]),
    (YEME, "Mutfak Sarf & Ambalaj", ["market poset", "alisveris poset", "poset alisveris", "musteri poset", "kasa poset",
                                     "hisir poset", "atlet poset", "poset atlet", "masa ortu", "masa ort."]),
    (TAMIR, "Yapı & Tadilat Malzemeleri", ["baklavali sac", "kuvars", "filtre kumu", "kontrplak", "kontraplak", "plastik izgara",
                                           "plastik kanal", "golgelik", "momento", "yalitim mebran", "pvc tel"]),
    (TAMIR, "Elektrik Malzemeleri & Tesisatı", ["lineer arm", "armatur", "kabinet"]),
    (TAMIR, "Bahçe & Peyzaj", ["fidancilik", "spatifilyum", "viburnum"]),
    (ULASIM, "Araç Bakım & Onarım", ["/45r1", "/55r1", "/60r1", "/65r1", "balata", "tuvturk", "arac muayene",
                                      "kamyonet pm"]),
    (YEME, "Et, Tavuk & Balık", ["iskender", "kebap", "kebab"]),
    (YEME, "Atıştırmalık & Kuruyemiş", ["cerez", "aycekirdegi", "=cekirdek", "=cekirdegi", "cekirdekler"]),  # "çekirdeksiz üzüm" değil
    (YEME, "Kahvaltılık & Tatlı", ["baklava"]),
    (YEME, "Kuru Gıda & Bakliyat", ["bugday"]),
    (YEME, "Sebze & Meyve", ["salata"]),
    (KIRTASIYE, "Baskı, Fotokopi & Matbaa Hizmetleri", ["makbuz", "siparis fisi", "gider pusula", "album",
                                                        "ozalit"]),
    (KIRTASIYE, "Sanat, Hobi & Etkinlik Malzemeleri", ["=tul", "=kece", "tas tozu", "ruzgar gulu", "elyaf"]),
    (KIRTASIYE, "Bilişim Sarf (USB, Bellek, Filament)", ["=pla"]),
    (EGITIM, "Spor Malzemeleri", ["=koni"]),
    (EGITIM, "Eğitim Materyali & Oyuncak", ["kesif kutusu"]),
    (DEMIRBAS, "Beyaz Eşya & Elektrikli Aletler", ["airfryer", "hoover"]),
    (DEMIRBAS, "Atölye Makineleri & El Aletleri", ["tas motoru", "transpalet"]),
    (DEMIRBAS, "Diğer Mobilya & Ekipman", ["soyunma kabin"]),
    (GIYIM, "Personel İş Kıyafeti", ["terlik"]),
    (ULASIM, "Araç Bakım & Onarım", ["195/", "205/", "215/", "225/", "madeni yag", "castrol"]),
    (EGITIM, "Spor Malzemeleri", ["voleybol", "basketbol", "badminton", "slalom", "football", "training ball",
                                  "shakehand", "trafik koni", "konisi", "=topu"]),
    (EGITIM, "Eğitim Materyali & Oyuncak", ["scrabble"]),
    (KIRTASIYE, "Sanat, Hobi & Etkinlik Malzemeleri", ["tuhafiye", "bijuteri", "rozet", "=ebru", "bileklik",
                                                       "bilekler", "cerceve"]),
    (KIRTASIYE, "Baskı, Fotokopi & Matbaa Hizmetleri", ["=baski", "ebat baski"]),
    (TAMIR, "Yapı & Tadilat Malzemeleri", ["pleksi", "kalas", "lamine mavi cam"]),
    (TAMIR, "Hırdavat & Nalburiye", ["marangoz", "kose koruyucu", "hortum"]),
    (TEMIZLIK, "Temizlik Kimyasalları & Sarf", ["granul klor", "=klor"]),
    (YEME, "Mutfak Sarf & Ambalaj", ["pet sise", "popcorn kutu", "cuval", "saklama kabi"]),
    (ORGANIZASYON, "Süsleme & Parti Malzemeleri", ["helyum gaz", "helyum tup", "helyum balon", "balon helyum"]),
    (FINANS, "Banka & Finansal Hizmetler", ["findeks"]),
    (DEMIRBAS, "Diğer Mobilya & Ekipman", ["baskul", "askilik", "ayakli aski", "rahle", "bayrak diregi",
                                           "bayragi diregi", "bariyer"]),
    (DEMIRBAS, "Beyaz Eşya & Elektrikli Aletler", ["d.makine", "dikis makine"]),
]
KALEM_KURALLARI = ONCELIKLI_KURALLAR + KALEM_KURALLARI

# Tek başına çok anlamlı kelimeler: kitap adında, marka ya da model adında da geçebilirler.
# Bunlarla yapılan eşleşme "zayıf ipucu"dur; aynı kalemde belirleyici bir ifade varsa o,
# yoksa faturanın geri kalanı / firmanın diğer kalemleri / unvanı başka grubu gösteriyorsa o geçerlidir.
ZAYIF_KELIMELER = set("""
et bal limon elma muz biber kabak ceviz findik fistik seker tuz un sut su cay kahve soda pasta kek
tatli corba kofte
seyahat otel bilet hediye cicek balon parti kupa madalya ogrenci gezi egitim etkinlik
kalem defter dosya karton kagit bant etiket zarf boncuk kraft
tepsi bardak kasik catal bicak kase tava kazan
firca bez cop poset koku krem maske bone
forma etek mont kep bere yelek sort ceket kaban elbise
oyun zeka geometri top stem
boya beton vinil
led spot sigorta anahtar ssd usb bellek sata klavye mouse
tv kamera sahne ilan servis banka faiz harc aidat web portal platform lisans
ocak firin utu pil pompa kulp zincir halat pano hali perde stor gitar ulasim
salatbar sarj poster merdiven kumas filtre sinav
bar cam kova cerceve
simli iplik bahce tezgah kasa karpuz kavun kablolu kablosuz hdd harddisk ddr3 ddr4 ddr5 sodimm
""".split())
# Birden çok kelimeli zayıf ifadeler: "SERVİS BEDELİ" öğrenci servisi de olabilir, kazan servisi de.
ZAYIF_IFADELER = {"servis bedeli", "servis ucreti", "hard disk"}
# Yalnız aynı kalemdeki belirleyici bir ifadeye yol veren kelimeler ("Midnight Black" telefon,
# "Akrilik Boya Cyan" boya), faturanın / firmanın baskın grubuna değil: temizlik firmasının
# faturasındaki "KAHVE", yazıcı faturasındaki "YELLOW" kartuş kendi grubunda kalır (27.11.2026).
ICERIDE_ZAYIF = {"kahve", "kahvesi", "kahveler", "kahvelik", "seker", "cay", "pil", *OLCU_IFADELERI}
ZAYIF_KELIMELER -= ICERIDE_ZAYIF

# Kalem adından ve faturanın geri kalanından sonuç çıkmazsa firma unvanına bakılır.
FIRMA_KURALLARI = [
    (ENERJI, "Elektrik", ["enerjisa", "elektrik perakende", "elektrik dagitim", "ck bogazici",
                          "yesilirmak", "aydem", "gediz"]),
    (ENERJI, "Doğalgaz", ["gaz dagitim", "igdas", "dogalgaz"]),
    (ENERJI, "Su", ["=iski", "su ve kanalizasyon"]),
    (ILETISIM, "Sabit Telefon & İnternet", ["turk telekom", "ttnet", "superonline", "turknet"]),
    (ILETISIM, "Mobil Hat", ["tt mobil", "turkcell", "vodafone", "avea"]),
    (FINANS, "POS & Ödeme Hizmeti Komisyonu", ["odeme hizmetleri", "elektronik para", "odeme kurulusu"]),
    (FINANS, "Banka & Finansal Hizmetler", ["bankasi", "sigorta", "katilim"]),
    (DANISMANLIK, "Mali Müşavirlik & Muhasebe", ["mali musavir", "smmm", "denetim"]),
    (DANISMANLIK, "Genel Danışmanlık", ["hukuk burosu", "danismanlik"]),
    (SAGLIK, "İş Sağlığı & Güvenliği Hizmeti", ["saglik guvenlik birimi", "osgb", "ortak saglik"]),
    (SAGLIK, "Revir & İlk Yardım Malzemeleri", ["eczane", "medikal"]),
    (KARGO, "Kargo & Nakliye", ["kargo", "lojistik", "nakliyat", "kurye"]),
    (ULASIM, "Akaryakıt", ["petrol", "akaryakit", "opet", "shell", "omv", "aytemiz"]),
    (ULASIM, "Öğrenci, Personel & Gezi Taşımacılığı", ["tasimacilik", "ogrenci servis", "personel servis"]),
    (DEMIRBAS, "Endüstriyel Mutfak Ekipmanları", ["endustriyel mutfak"]),
    (DEMIRBAS, "Mutfak Gereçleri & Züccaciye", ["zuccaciye"]),
    (DEMIRBAS, "Ses, Görüntü & Sahne Ekipmanları", ["ses isik"]),
    (TAMIR, "Bahçe & Peyzaj", ["peyzaj", "ziraat"]),
    (ORGANIZASYON, "Gezi & Etkinlik Giriş Ücretleri", ["muze", "eglence", "kultur ve sanat", "akvaryum"]),
    (ORGANIZASYON, "Çiçek & Hediye", ["cicekcilik", "botanik"]),
    (ULASIM, "Araç Bakım & Onarım", ["oto lastik", "otomotiv", "motorlu arac"]),
    (KIRTASIYE, "Baskı, Fotokopi & Matbaa Hizmetleri", ["print copy", "ozalit", "fotokopi"]),
    (ORGANIZASYON, "Organizasyon Hizmetleri", ["organizasyon", "orgnisazyon"]),
    (EGITIM, "Spor Malzemeleri", ["spor malz", "spor urun", "spor ekipman"]),
    (YEME, "Hazır Yemek, Catering & Restoran", ["yemekcilik", "catering", "restaurant", "restoran",
                                                "lokanta", "toplu yemek"]),
    (YEME, "Et, Tavuk & Balık", ["kasap", "et urunleri", "pilic"]),
    (YEME, "Unlu Mamul & Ekmek", ["unlu mam", "firin", "pastane", "ekmek"]),
    (YEME, "Süt Ürünleri & Yumurta", ["sut urun", "mandira"]),
    (YEME, "İçecek & Su", ["kaynak su", "su urunleri", "=su "]),
    (YEME, "Diğer Gıda", ["gida", "sarkuteri", "market"]),
    (KIRTASIYE, "Dosyalama, Defter & Ofis Sarf", ["kirtasiye", "kagitcilik", "ofis malz", "buro malz"]),
    (KIRTASIYE, "Baskı, Fotokopi & Matbaa Hizmetleri", ["matbaa", "baski", "ofset"]),
    (EGITIM, "Kitap & Yayın", ["yayin", "kitabevi", "kitap"]),
    (EGITIM, "Dijital Eğitim Platformları & Lisanslar", ["egitim yazilim", "egitim cozum", "egitim teknoloji"]),
    (EGITIM, "Eğitim Materyali & Oyuncak", ["oyuncak", "egitim arac"]),
    (REKLAM, "Diğer Reklam & Tanıtım", ["reklam", "tanitim", "promosyon", "medya"]),
    (BILISIM, "Yazılım, Lisans & Bilişim Hizmetleri", ["bilisim", "yazilim", "software"]),
    (TAMIR, "Yapı & Tadilat Malzemeleri", ["insaat malz", "yapi malz", "yapi market", "koctas",
                                           "bauhaus", "nalbur", "orman urun"]),
    (TAMIR, "Hırdavat & Nalburiye", ["hirdavat"]),
    (TAMIR, "Elektrik Malzemeleri & Tesisatı", ["elektrik malz", "aydinlatma"]),
    (TAMIR, "Klima, Mekanik & Cihaz Bakım-Onarım", ["havalandirma", "teknik servis", "tesisat",
                                                    "mekanik", "iklimlendirme"]),
    (TAMIR, "Tadilat, İnşaat & Dekorasyon İşleri", ["insaat", "dekorasyon", "yapi"]),
    (GIYIM, "Öğrenci & Personel Kıyafeti", ["tekstil", "konfeksiyon", "giyim"]),
    (DEMIRBAS, "Diğer Mobilya & Ekipman", ["mobilya", "dayanikli tuketim"]),
    (DEMIRBAS, "Bilgisayar, Dizüstü & Tablet", ["bilgisayar", "elektronik"]),
    (TEMIZLIK, "Temizlik Kimyasalları & Sarf", ["temizlik", "hijyen", "kimya"]),
    # Genel sektör kelimeleri: tek başına tahmin için, başka sektörle birlikteyse belirsizlik için
    (EGITIM, "Eğitim, Atölye & Seminer Hizmetleri", ["egitim"]),
]

# Sonu yumuşayan kelime: kitap -> kitabı, kağıt -> kağıdı, bardak -> bardağı. "g" de yazılabilir:
# "kaşığ" yazılmışsa "kaşık" da bulunur (27.11.2026: "yemek kasig" kuralı "YEMEK KAŞIK"ı kaçırıyordu).
_YUMUSAMA = {"p": "[pb]", "t": "[td]", "k": "[kg]", "g": "[gk]"}
_TR = str.maketrans({**{a: b for a, b in zip("çğıöşüÇĞİÖŞÜIâîûÂÎÛäëéèáàÄËÉ", "cgiosucgiosuiaiuaiuaeeeaaaee")},
                     # e-Arşiv'de görülen bitişik nokta / iki nokta işaretleri ve Kiril benzer harfler
                     "̇": None, "̈": None, "​": None, "\xa0": " ",
                     "а": "a", "е": "e", "о": "o", "с": "c", "р": "p", "А": "a", "Е": "e", "О": "o"})


def sadelestir(metin):
    return (metin or "").translate(_TR).lower()


# ---- SSD / disk: VUK demirbaş sınırına göre (karar 01.12.2026) -------------------------------------------------
# SSD ve diskler demirbaş sınırının üzerindeyse demirbaşta, değilse Bilişim Sarf giderlerinde kalır. Satırın birim tutarı
# (KDV hariç, TL karşılığı = tl_net_tutar ÷ miktar) faturanın yılındaki VUK md. 313 sınırıyla (demirbas.tarih_siniri) karşılaştırılır.
# Elle yapılan atamaya dokunulmaz. RAM, USB bellek, hafıza kartı bu kuralın dışındadır (Bilişim Sarf'ta kalır).
BILISIM_SARF = "Bilişim Sarf (USB, Bellek, Filament)"
DISK_DEMIRBAS_ALT = "Bilgisayar Çevre Birimleri & Ağ"
_DISK_DESENI = re.compile(r"(?<![a-z0-9])(ssd|nvme|hdd|harddisk|hard disk|harddisc|sabit disk|harici disk|disk surucu)(?![a-z0-9])")
# Diski yalnız özellik olarak anan cihazlar (“… 512GB SSD” yazan dizüstü, disk takılı kayıt cihazı) disk sayılmaz (ölçüm 01.12.2026)
_CIHAZ_DESENI = re.compile(r"(?<![a-z0-9])(bilgisayar|laptop|notebook|dizustu|ultrabook|vivobook|zenbook|ideapad|thinkpad|thinkbook|"
                           r"macbook|imac|matebook|chromebook|all in one|aio|masaustu|tablet|ipad|ryzen|intel|core i[3579]|i[3579]|"
                           r"celeron|pentium|sunucu|server|nas|nvr|dvr|kayit cihazi|kamera|monitor|ekran|projeksiyon)(?![a-z0-9])")


def disk_mi(mal_adi, aciklama=None):
    """Satır bir depolama diski mi (SSD, NVMe, HDD, harddisk, sabit / harici disk)? Diski özellik olarak anan bilgisayar, tablet,
    kayıt cihazı, kamera gibi cihaz satırları disk sayılmaz."""
    metin = sadelestir(f"{mal_adi or ''} {aciklama or ''}")
    return bool(_DISK_DESENI.search(metin)) and not _CIHAZ_DESENI.search(metin)


def disk_sinir_karari(grup_sonucu, mal_adi, aciklama, tl_tutar, miktar, sinir):
    """(grup, alt_grup, kaynak) → disk satırında sınıra göre düzeltilmiş üçlü. Disk değilse, elle atanmışsa ya da sınır / tutar
    bilinmiyorsa aynen döner. Sınırı aşan disk Demirbaş'a (güvenlik sistemi diski kendi alt grubunda kalır), aşmayan Bilişim Sarf'a."""
    if not grup_sonucu or not disk_mi(mal_adi, aciklama):
        return grup_sonucu
    grup, alt, kaynak = grup_sonucu
    if kaynak in (KAYNAK_ELLE, KAYNAK_SATIR) or not sinir or tl_tutar is None:
        return grup_sonucu
    adet = miktar if miktar and miktar > 0 else 1.0
    if abs(float(tl_tutar)) / adet > float(sinir):
        return grup_sonucu if grup == DEMIRBAS else (DEMIRBAS, DISK_DEMIRBAS_ALT, kaynak)
    return (KIRTASIYE, BILISIM_SARF, kaynak)


def anahtar(metin):
    """Karşılaştırma anahtarı: Türkçe karakterler sadeleşir, boşluklar toparlanır."""
    return " ".join(sadelestir(metin).split())


def ad_anahtari(metin):
    """Kurum / şube adını karşılaştırma anahtarı: büyük-küçük harf, Türkçe harf, boşluk, noktalama ve görünmeyen karakter farkı aynı ad sayılır
    (“Batı-Okulu.” = “batıokulu”). İki rakamın arasındaki işaret ayırır: “Kampüs 1-2” (= “1/2”) ile “Kampüs 12” ayrı addır. Bilinen sınır: birbirine benzeyen ayrı harfler (I / l, Kiril / Yunan) ayrı kalır."""
    s = "".join(c for c in unicodedata.normalize("NFKC", str(metin or "")) if unicodedata.category(c) != "Cf")
    s = "".join(c for c in unicodedata.normalize("NFKD", sadelestir(s)) if unicodedata.category(c) != "Mn")
    s = "".join("-" if unicodedata.category(c)[0] == "P" else c for c in s if unicodedata.category(c)[0] not in "ZC")
    return re.sub(r"(?<!\d)-+|-+(?!\d)", "", re.sub(r"-+", "-", s)) or anahtar(metin)


def _desen(kelimeler):
    """Kelime başında arayan desen. Harf / rakamla başlamayan ifade ("/45r1" gibi lastik ölçüsü)
    önündeki karaktere bakılmadan aranır (27.11.2026: kadar "225/45R17"de hiç eşleşmiyordu)."""
    basta, ortada = [], []
    for k in kelimeler:
        tam = k.startswith("=")
        kelime = sadelestir(k.lstrip("="))
        govde = re.escape(kelime)
        if not tam and len(kelime) > 3 and kelime[-1] in _YUMUSAMA:
            govde = re.escape(kelime[:-1]) + _YUMUSAMA[kelime[-1]]
        govde += "(?![a-z0-9])" if tam else ""
        (basta if kelime[:1].isalnum() else ortada).append(govde)
    parcalar = ([r"(?<![a-z0-9])(?:" + "|".join(basta) + ")"] if basta else []) + ortada
    return re.compile("|".join(parcalar)) if parcalar else None


def _onek(kelime):
    """Kelimenin aranacağı yerdeki ilk iki harf; None: her metinde denenmeli."""
    kelime = sadelestir(kelime.lstrip("="))
    return kelime[:2] if len(kelime) >= 2 and kelime[0].isalnum() else None


def _derle(kurallar, zayiflar=frozenset(), ic_zayiflar=frozenset()):
    """Her kural için (grup, alt, güçlü desen, zayıf desen, yalnız kalem içinde zayıf desen)."""
    derlenmis = []
    for grup, alt, kelimeler in kurallar:
        sade = {k: sadelestir(k.lstrip("=")) for k in kelimeler}
        zayif = [k for k in kelimeler if sade[k] in zayiflar]
        ic = [k for k in kelimeler if sade[k] in ic_zayiflar]
        guclu = [k for k in kelimeler if k not in zayif and k not in ic]
        derlenmis.append((grup, alt, _desen(guclu), _desen(zayif), _desen(ic)))
    return derlenmis


def _onek_dizini(kurallar):
    """Hız için: {ilk iki harf: [kural sırası]} ve her metinde denenecek kurallar. Bir kelime ancak
    metindeki bir kelimenin başında eşleşebildiği için, metinde başlangıcı geçmeyen kural hiç denenmez;
    sonuç, bütün kuralları sırayla denemekle aynıdır."""
    dizin, her_zaman = {}, set()
    for i, (_, _, kelimeler) in enumerate(kurallar):
        for k in kelimeler:
            o = _onek(k)
            if o is None:
                her_zaman.add(i)
            else:
                dizin.setdefault(o, set()).add(i)
    return dizin, frozenset(her_zaman)


# Unvanı tek başına belirleyici olan firmalar: kalem adı ne olursa olsun bu gruba girer
# (promosyon firmasının sattığı kalem, defter ya da saat tanıtım malzemesidir).
FIRMA_KESIN_KURALLARI = [
    (REKLAM, "Promosyon Ürünleri", ["promosyon"]),
]
_KALEM = _derle(KALEM_KURALLARI, ZAYIF_KELIMELER | ZAYIF_IFADELER, ICERIDE_ZAYIF)
_KALEM_DIZIN, _KALEM_HER_ZAMAN = _onek_dizini(KALEM_KURALLARI)
_KELIME_BASI = re.compile(r"(?<![a-z0-9])[a-z0-9]")
_FIRMA_KESIN = _derle(FIRMA_KESIN_KURALLARI)
_FIRMA = _derle(FIRMA_KURALLARI)

ZAYIF_ESIGI = 0.9
KAYNAK_ELLE = "elle"
KAYNAK_KURAL = "kalem adı"
KAYNAK_SATIR = "elle (yalnız bu satır)"
KAYNAK_ZAYIF = "kalem adı (genel kelime)"
KAYNAK_FATURA = "aynı fatura"
KAYNAK_GECMIS = "firmanın diğer kalemleri"
KAYNAK_FIRMA = "firma adı"
KAYNAK_YOK = "-"
TAHMINI_KAYNAKLAR = (KAYNAK_ZAYIF, KAYNAK_FATURA, KAYNAK_GECMIS, KAYNAK_FIRMA)


def tum_alt_gruplar():
    """Bilinen bütün alt gruplar: {grup: [alt, ...]}"""
    sonuc = {grup: [] for grup in GRUPLAR}
    for grup, alt, _ in KALEM_KURALLARI + FIRMA_KURALLARI:
        if alt not in sonuc[grup]:
            sonuc[grup].append(alt)
    return sonuc


# Satıcının yazarkasa / satış programının satıra eklediği belge bilgisi ("… fatura tipi:EA-E-Arsiv Satis Faturasi"):
# malı anlatmaz. Silinmezse manav faturasının satırları "e-arşiv" kelimesinden bilişim hizmeti sayılıyordu (01.12.2026).
_BELGE_BILGISI = re.compile(r"fatura tipi\s*:\s*\S*(?:\s+satis)?(?:\s+fatura[a-z]*)?")


# Bilgisayar, yangın, gıda, iş güvenliği ve güvenlik eğitimi özel güvenlik hizmeti değildir; satır gruplanmamış kalır (V.1.2).
# “Eğitim kurumu / kurumları” okulun adıdır, dışlanmaz.
_BASKA_GUVENLIK = re.compile(
    r"(?<![a-z0-9])(?:siber|bilgi(?![a-z])|bilisim|bilgisayar|yazilim|web|it(?![a-z])|ag(?![a-z])|network|bulut|cloud|internet|e-?posta|e-?mail|"
    r"endpoint|uc nokta|antivirus|firewall|veri(?![a-z])|sunucu|server|dijital|sistem odasi|yangin|itfaiye|egitim(?!\S* (?:kurum|ogretim))|"
    r"kursu?(?![a-z])|seminer|gida|is guvenlik|is sagligi)")


def _hazirla(metin):
    """Eşleştirmeden önce metnin sadeleştirilmesi (kalem_eslesmesi ve testlerdeki karşılaştırma aynı işlevi kullanır)."""
    mal = sadelestir(metin).replace("makina", "makine")
    if "&" in mal:  # XML'den kaçışlı gelmiş boşluk: "DOMATES&amp;#160;SALÇASI"
        mal = mal.replace("&amp;", "&").replace("&#160;", " ").replace("&nbsp;", " ")
    if "fatura tipi" in mal:
        mal = _BELGE_BILGISI.sub(" ", mal)
    return mal


def kalem_eslesmesi(metin):
    """(grup, alt, zayıf mı) ya da None. Önce listedeki ilk güçlü eşleşme; hiç güçlü eşleşme
    yoksa ilk ICERIDE_ZAYIF eşleşmesi (bağlama yol vermez, zayıf sayılmaz), o da yoksa ilk zayıf
    eşleşme döner."""
    mal = _hazirla(metin)
    adaylar = set(_KALEM_HER_ZAMAN)
    for m in _KELIME_BASI.finditer(mal):
        adaylar.update(_KALEM_DIZIN.get(mal[m.start():m.start() + 2], ()))
    ilk_ic = ilk_zayif = son_care = None
    for i in sorted(adaylar):
        grup, alt, guclu, zayif, ic = _KALEM[i]
        if alt == OZEL_GUVENLIK:          # yalnız başka hiçbir kural (zayıf olan dahil) tutmazsa: kamera / alarm sistemi Demirbaş kalır
            son_care = (grup, alt, False) if guclu.search(mal) and not _BASKA_GUVENLIK.search(mal) else None
            continue
        if guclu is not None and guclu.search(mal):
            return grup, alt, False
        if ilk_ic is None and ic is not None and ic.search(mal):
            ilk_ic = (grup, alt, False)
        if ilk_zayif is None and zayif is not None and zayif.search(mal):
            ilk_zayif = (grup, alt, True)
    return ilk_ic or ilk_zayif or son_care


def kalem_kurali(metin):
    e = kalem_eslesmesi(metin)
    return (e[0], e[1]) if e else None


def firma_kesin(firma_unvani):
    firma = sadelestir(firma_unvani)
    for grup, alt, desen, *_ in _FIRMA_KESIN:
        if desen.search(firma):
            return grup, alt
    return None


def firma_kurali(firma_unvani):
    """Unvandan grup tahmini. Unvan birden çok gruba uyuyorsa ("Eğitim ve Danışmanlık",
    "İnşaat Gıda" gibi) tahmin yapılmaz: yanlış gruplamaktansa gruplanmamış bırakılır."""
    firma = sadelestir(firma_unvani)
    eslesen = [(grup, alt) for grup, alt, desen, *_ in _FIRMA if desen.search(firma)]
    if not eslesen or len({grup for grup, _ in eslesen}) > 1:
        return None
    return eslesen[0]


class Bilgi:
    """Gruplamada kullanılan bilgiler: kullanıcının elle atamaları ve firmaların bu
    programda adından tanınmış kalemlerindeki baskın grup."""

    def __init__(self, elle_kalem=None, elle_firma=None, firma_gecmisi=None):
        self.elle_kalem = elle_kalem or {}        # mal_adi -> (grup, alt)
        self.elle_firma = elle_firma or {}        # vkn -> (grup, alt)
        self.firma_gecmisi = firma_gecmisi or {}  # vkn -> (grup, alt, baskınlık oranı)
        self.onbellek = {}

    def kural(self, mal_adi, aciklama):
        k = (mal_adi, aciklama)
        if k not in self.onbellek:
            ad = kalem_eslesmesi(mal_adi)
            if (ad is None or ad[2]) and aciklama and aciklama != mal_adi:
                ek = kalem_eslesmesi(aciklama)  # açıklama daha belirleyiciyse onu kullan
                if ek and (ad is None or not ek[2]):
                    ad = ek
            self.onbellek[k] = ad
        return self.onbellek[k]


def fatura_grupla(satirlar, vkn, firma_unvani, bilgi):
    """Bir faturanın satırlarını gruplar.

    satirlar: (mal_adi, aciklama, tutar) üçlüleri.
    Dönen: her satır için (grup, alt_grup, kaynak).
    Adında yalnızca genel bir kelime geçen ("et", "kalem", "çiçek" gibi) ya da adından
    hiç anlaşılamayan satırlar sırasıyla şunlara bakılarak belirlenir:
      - aynı faturadaki tanınan satırların baskın grubu (bir kitap faturasındaki kitap
        adları gibi); tanınan satırlar faturanın en az %30'unu oluşturmalıdır,
      - firmanın adından tanınmış diğer kalemlerindeki baskın grup,
      - firma unvanı.
    """
    sonuc = [None] * len(satirlar)
    zayif = [False] * len(satirlar)
    agirlik, adet = {}, {}
    elle_firma = bilgi.elle_firma.get(vkn)
    kesin = firma_kesin(firma_unvani)
    for i, (mal, ac, tutar) in enumerate(satirlar):
        if mal in bilgi.elle_kalem:
            ga, kaynak = bilgi.elle_kalem[mal], KAYNAK_ELLE
        elif elle_firma:
            ga, kaynak = elle_firma, KAYNAK_ELLE
        elif kesin:
            ga, kaynak = kesin, KAYNAK_FIRMA
        else:
            e = bilgi.kural(mal, ac)
            ga, kaynak = ((e[0], e[1]), KAYNAK_ZAYIF if e[2] else KAYNAK_KURAL) if e else (None, None)
            zayif[i] = bool(e and e[2])
        if ga:
            sonuc[i] = (ga[0], ga[1], kaynak)
            # Baskın grup yalnız kesin tanınan satırlardan bulunur; özel güvenlik satırı yanındaki mont, yazılım, stand satırını kendine çekmez (V.1.2)
            if not zayif[i] and not (ga[1] == OZEL_GUVENLIK and kaynak == KAYNAK_KURAL):
                agirlik[ga] = agirlik.get(ga, 0.0) + abs(tutar or 0)
                adet[ga[0]] = adet.get(ga[0], 0) + 1

    if any(s is None for s in sonuc) or any(zayif):
        # Bağlamdan tahminler, güven sırasıyla
        fatura_tahmini = None
        toplam = sum(agirlik.values())
        hepsi = sum(abs(t or 0) for _, _, t in satirlar)
        if toplam > 0 and toplam >= 0.3 * hepsi:
            grup_agirligi = {}
            for (grup, _), t in agirlik.items():
                grup_agirligi[grup] = grup_agirligi.get(grup, 0.0) + t
            baskin_grup, en_buyuk = max(grup_agirligi.items(), key=lambda x: x[1])
            if en_buyuk / toplam >= 0.6:
                baskin = max((k for k in agirlik if k[0] == baskin_grup), key=agirlik.get)
                fatura_tahmini = (baskin[0], baskin[1], KAYNAK_FATURA)
        gecmis = bilgi.firma_gecmisi.get(vkn)
        gecmis_tahmini = (gecmis[0], gecmis[1], KAYNAK_GECMIS) if gecmis else None
        gecmis_orani = gecmis[2] if gecmis and len(gecmis) > 2 else 1.0
        unvan = firma_kurali(firma_unvani)
        unvan_tahmini = (unvan[0], unvan[1], KAYNAK_FIRMA) if unvan else None
        tahmin = fatura_tahmini or gecmis_tahmini or unvan_tahmini
        # Genel kelimeyi yalnız güçlü bağlam geri çektirir: faturanın baskın grubu ya da
        # firmanın tanınan kalemlerinin en az %90'ının tek grupta olması. Faturanın baskın grubu
        # tanınan satırların sayıca da en az yarısı olmalıdır: kırtasiye faturasındaki tek pahalı
        # telefon, "KALEM" / "ZARF" satırlarını demirbaşa çekmemeli (27.11.2026).
        if fatura_tahmini and adet.get(fatura_tahmini[0], 0) < 0.5 * sum(adet.values()):
            fatura_baglami = None
        else:
            fatura_baglami = fatura_tahmini
        guclu_baglam = fatura_baglami or (gecmis_tahmini if gecmis_orani >= ZAYIF_ESIGI else None)
        for i, s in enumerate(sonuc):
            if s is None:
                sonuc[i] = tahmin or (GRUPSUZ, "", KAYNAK_YOK)
            elif zayif[i] and guclu_baglam and guclu_baglam[0] != s[0]:
                sonuc[i] = guclu_baglam
    return sonuc
