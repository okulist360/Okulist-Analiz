"""VUK faydalı ömür listesinden okulların kullandığı kalemler (karar 19.12.2026
mali müşavir teyidi beklenmez). Sabit tablodur; program ağa bağlanmaz.

Kaynak: Gelir İdaresi Başkanlığı, "Amortisman Oranları Tablosu" (gib.gov.tr › Yardım ve Kaynaklar › Yararlı Bilgiler; 333 Sıra No'lu VUK Genel
Tebliği ekindeki liste, 339, 365, 389, 399, 406, 418, 439, 458 ve 576 Sıra No'lu tebliğlerle değişik hâli). Erişim: 19.12.2026. Her kalemde
listenin sıra numarası, süresi ve kalemi getiren tebliğ durur. Liste değişirse yalnız bu tablo güncellenir (testler sıra no / süreyi denetler).
Tüm hakları Dijital Eğitim'e aittir."""
import re

import gruplama as g

KAYNAK = ("GİB Amortisman Oranları Tablosu (333 Sıra No'lu VUK Genel Tebliği ekindeki liste; 339, 365, 389, 399, 406, 418, 439, 458 ve 576 "
          "Sıra No'lu tebliğlerle değişik), erişim 19.12.2026")

# kod -> (ad, liste sıra no, faydalı ömür (yıl), tebliğ, ürün adında aranan ifadeler (sadeleştirilmiş, kelime başından))
KALEMLER = {
    "bina":          ("Binalar – okul / idare binası (beton, kargir, demir, çelik)", "1.1.1", 50, 333, ()),
    "bina_yari":     ("Binalar – yarı kargir, yarı ahşap", "1.1.2", 33, 333, ()),
    "prefabrik":     ("Prefabrik yapılar, muvakkat barakalar", "1.1.5", 10, 333, ("prefabrik", "konteyner ofis", "konteyner sinif")),
    "arazi":         ("Tesis ve arazi düzenlemeleri (bahçe, spor sahası, otopark, çit, ihata duvarı)", "2", 15, 333,
                      ("ihata duvari", "cevre duvari", "otopark", "sentetik cim saha", "spor sahasi", "peyzaj")),
    "mobilya":       ("İşyerinde kullanılan mobilyalar, ekipmanlar ve diğer demirbaşlar", "3.1", 5, 365,
                      ("masa", "sandalye", "koltuk", "kanepe", "dolap", "raf", "kitaplik", "vestiyer", "banko", "kontuar", "tabure", "puf",
                       "ogrenci sirasi", "ogrenci sira", "etajer", "keson", "yazi tahtasi", "pano", "mobilya", "ranza", "dosya dolabi")),
    "televizyon":    ("Televizyonlar", "3.2", 5, 333, ("televizyon",)),
    "cep_telefonu":  ("Cep telefonu ve cep telefonu araç kiti", "3.3", 3, 365, ("cep telefonu", "akilli telefon", "iphone")),
    "soba":          ("Soba", "3.8.14", 5, 365, ("soba",)),
    "klima":         ("Pencere, duvar ve salon tipi klima cihazları", "3.9.5", 15, 333, ("klima", "split")),
    "vrf":           ("Komple borulu ve kapalı tip soğutma ve ısıtma malzemeleri (VRF sistemleri)", "3.9.3", 10, 333, ("vrf",)),
    "havalandirma":  ("Havalandırma sistemleri", "3.9.7", 10, 339, ("havalandirma",)),
    "buzdolabi":     ("Buzdolabı, derin dondurucu ve benzeri soğutma dolapları", "3.10.4", 10, 333,
                      ("buzdolabi", "derin dondurucu", "sogutucu dolap", "sogutma dolabi")),
    "firin":         ("Fırınlar (merkezi mutfak)", "3.10.6", 10, 333, ("firin", "konveksiyonel")),
    "kuzine":        ("Kuzine ve yer ocakları", "3.10.7", 15, 333, ("kuzine", "endustriyel ocak", "yer ocagi", "gazli ocak")),
    "bulasik":       ("Bulaşık yıkama makineleri", "3.10.8", 10, 333, ("bulasik makine", "bulasik yikama")),
    "mutfak":        ("Toplu yemek üretiminde kullanılan iktisadi kıymetler", "59.5", 10, 339,
                      ("mikser", "kiyma makine", "soyma makine", "dograma makine", "benmari", "yemek dagitim", "sebze dograma", "hamur yogurma")),
    "camasir":       ("Çamaşır yıkama ve sıkma makineleri", "3.11.1", 10, 333, ("camasir makine", "camasir yikama")),
    "kurutma":       ("Çamaşır kaynatma ve kurutma makineleri", "3.11.3", 10, 333, ("kurutma makine",)),
    "asansor":       ("Asansörler (yük, insan vb.)", "3.12", 10, 333, ("asansor",)),
    "mikroskop":     ("Laboratuvar cihazları – mikroskoplar", "3.13.8.4", 6, 333, ("mikroskop",)),
    "jenerator":     ("Jeneratörler", "3.14.1", 10, 333, ("jenerator",)),
    "ups":           ("Kesintisiz güç kaynakları (statik ve dinamik UPS)", "3.14.2", 10, 333, ("ups", "kesintisiz guc")),
    "perde":         ("Perde, güneşlik, store ve teferruatı; yatakhane ve yemekhane eşyası", "3.15", 5, 333,
                      ("perde", "stor", "jaluzi", "guneslik")),
    "gunes":         ("Güneş kollektörü", "3.22", 6, 333, ("gunes kollektor",)),
    "depolama_raf":  ("Depolama raf sistemleri", "3.23", 10, 333, ("depolama raf", "celik raf sistemi")),
    "cim_bicme":     ("Çim biçme makinesi", "3.24", 4, 333, ("cim bicme",)),
    "konteyner":     ("Çöp konteynerleri", "3.25", 4, 333, ("cop konteyner",)),
    "guvenlik":      ("Elektronik güvenlik sistemleri", "3.26", 5, 333, ("guvenlik sistemi", "gecis kontrol", "kartli gecis", "yuz tanima")),
    "pos":           ("POS cihazları", "3.27", 5, 333, ("pos cihaz",)),
    "yangin":        ("Yangın söndürme cihazları", "3.28", 5, 333, ("yangin sondur", "yangin tupu", "yangin dolabi")),
    "nem_alma":      ("Nem alma cihazları", "3.30", 5, 333, ("nem alma",)),
    "projeksiyon":   ("Projeksiyon cihazı", "3.34", 5, 333, ("projeksiyon", "projektor")),
    "fotograf":      ("Fotoğraf makineleri ve kamera", "3.35", 5, 333, ("fotograf makine", "fotograf kamera", "video kamera")),
    "el_aleti":      ("Taşınabilen elektrikli makine ve el aletleri (delme, kesme, zımparalama vb.)", "3.45", 10, 339,
                      ("matkap", "taslama", "zimpara makine", "dekupaj", "lehim", "hilti", "kirici delici")),
    "temizlik":      ("Elektrik süpürgeleri ve temizlik makineleri (zemin temizleme / vakumlama)", "3.48", 8, 339,
                      ("zemin temizleme", "temizlik makine", "zemin yikama")),
    "hali_yikama":   ("Elektrik süpürgeleri, halı yıkama, yer yıkama ve temizleme makineleri", "3.55", 7, 339, ("hali yikama", "yer yikama")),
    "modem":         ("Data modem, data terminal ara birim cihazları, network yan bileşenleri, veri iletişim sistemleri", "3.49.1", 5, 576,
                      ("modem",)),
    "santral":       ("Telefon santralleri", "3.49.2", 10, 339, ("santral",)),
    "ses":           ("Video kayıt ve gösterme cihazları, müzik seti, ses kaydedici, amplifikatör, ses mikseri, uydu alıcısı vb.", "3.49.5", 5, 339,
                      ("amfi", "anfi", "amplifikator", "muzik seti", "ses kayit", "ses mikser", "ekolayzir", "uydu anten", "uydu alici", "hoparlor",
                       "ses sistemi", "mikrofon")),
    "video_konf":    ("Projeksiyon cihazları, slayt makinesi, tepegöz, video konferans cihazı vb.", "3.49.6", 5, 339,
                      ("video konferans", "tepegoz", "slayt makine")),
    "cctv":          ("Kapalı devre TV sistemi (CCTV)", "3.49.10", 10, 365,
                      ("cctv", "kapali devre", "guvenlik kamera", "ip kamera", "nvr", "dvr", "kamera sistemi")),
    "bariyer":       ("Yürüyen merdivenler, platformlar, konveyörler, bariyerler ve benzerleri", "3.52", 10, 458, ("bariyer", "turnike")),
    "alarm":         ("Gaz, yangın, güvenlik ve benzeri amaçlarla kullanılan alarm cihazları", "3.54", 8, 339, ("alarm",)),
    "diger":         ("Diğer sınıflarda sayılmayan demirbaşlar", "3.95", 5, 458, ()),
    "bilgisayar":    ("Kişisel bilgisayarlar, el bilgisayarları, sunucu bilgisayarlar", "4.1", 4, 333,
                      ("bilgisayar", "dizustu", "laptop", "notebook", "masaustu", "tablet", "sunucu", "server", "all in one")),
    "donanim":       ("Bilgisayar donanımları (yazıcılar, terminaller, disk sürücüleri ve benzeri)", "4.2", 4, 333,
                      ("yazici", "printer", "monitor", "harici disk", "hard disk", "ssd", "tarayici", "barkod okuyucu", "kart okuyucu")),
    "yazilim":       ("Bilgisayar yazılımları", "4.3", 3, 333, ("yazilim", "antivirus", "office 365", "microsoft 365", "windows")),
    "ag":            ("Router, switch, data kablolaması ve bağlantı elemanları", "4.4", 5, 365,
                      ("router", "switch", "access point", "erisim noktasi", "kablolama", "patch panel", "kabinet")),
    "fotokopi":      ("Elle veri işlenen araçlar (fotokopi, faks, hesap makinesi, para sayma makinesi vb.)", "5", 5, 333,
                      ("fotokopi", "faks", "hesap makine", "para sayma")),
    "otomobil":      ("Otomobiller ve taksiler (jipler ve arazi taşıtları dahil)", "6.1", 5, 333, ("otomobil", "binek arac")),
    "otobus":        ("Otobüs, minibüs, midibüsler", "6.2", 5, 333, ("otobus", "minibus", "midibus", "servis araci")),
    "kamyonet":      ("Hafif kamyonlar (yüksüz 6 tona kadar) ve kamyonetler", "6.3", 4, 333, ("kamyonet",)),
    "motosiklet":    ("Motosikletler (mopedler dahil)", "6.5", 4, 333, ("motosiklet", "moped")),
    "bisiklet":      ("Bisikletler", "6.6", 4, 333, ("bisiklet",)),
    "egitim":        ("Eğitim hizmetlerinde kullanılan iktisadi kıymetler (başka sınıfa girmeyen eğitim araç gereçleri, müzik aletleri)", "52.2", 6,
                      339, ("piyano", "keman", "gitar", "davul", "bateri", "muzik aleti", "deney seti", "egitim seti", "robotik set", "maket")),
    "ilk_tesis":     ("İlk tesis ve taazzuv giderleri", "54", 5, 333, ()),
    "haklar":        ("Gayri maddi iktisadi kıymetler (lisans, kullanım hakkı, telif hakkı, patent, franchising vb.)", "55", 15, 365,
                      ("kullanim hakki", "isletme hakki", "telif", "patent", "franchising", "marka tescil")),
    "ozel_maliyet":  ("Özel maliyetler (kira müddeti belli olmayanlar)", "56", 5, 333, ()),
    "spor":          ("Spor, fitnes ve rekreasyon faaliyetlerinde ve spor salonlarında kullanılan iktisadi kıymetler", "59.4.1", 10, 339,
                      ("spor aleti", "kosu bandi", "fitness", "basketbol pota", "voleybol file", "oyun parki", "kaydirak", "salincak", "tirmanma duvari")),
}
OZEL_MALIYET = "ozel_maliyet"     # 264: kira süresi girilirse o süre, girilmezse listedeki 5 yıl (56: kira müddeti belli olmayanlar)
HAKLAR = "haklar"                 # 260: sözleşme süresi girilirse o süre, süresizse listedeki 15 yıl (55)
YAZILIM = "yazilim"

_DESENLER = [(kod, ifade, re.compile(r"(?<![a-z0-9])" + re.escape(ifade.strip())))
             for kod, k in KALEMLER.items() for ifade in k[4]]


def kalem(kod):
    """(ad, liste no, süre, tebliğ) ya da None."""
    k = KALEMLER.get(kod or "")
    return k[:4] if k else None


def sure(kod):
    k = KALEMLER.get(kod or "")
    return k[2] if k else None


def etiket(kod):
    k = KALEMLER.get(kod or "")
    return f"{k[1]} · {k[0]} ({k[2]} yıl)" if k else "—"


def kalem_oner(mal_adi):
    """Ürün adından kalem önerisi (kod) ya da None. Türkçe tamlamada asıl ad sondadır ("bilgisayar masası" masa, "masaüstü bilgisayar"
    bilgisayar): metinde en sonda başlayan ifade seçilir; aynı yerde başlayanlardan uzun olan. Aynı yerden iki ayrı kaleme eşit uzunlukta
    ifade çıkarsa öneri yapılmaz (kullanıcı seçer)."""
    metin = g.anahtar(mal_adi or "")
    if not metin:
        return None
    adaylar = []
    for kod, ifade, desen in _DESENLER:
        for m in desen.finditer(metin):
            adaylar.append((m.start(), len(ifade.strip()), kod))
    if not adaylar:
        return None
    adaylar.sort(reverse=True)
    en = adaylar[0]
    if any(a[0] == en[0] and a[1] == en[1] and a[2] != en[2] for a in adaylar[1:]):
        return None
    return en[2]
