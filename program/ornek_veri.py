"""Örnek okulun HAYALİ verisi (Okulist Analiz, “Örnek okulla gez”; V.1.2). Tüm hakları Dijital Eğitim'e aittir.

Program içinde üretilir, dosya olarak gelmez: iki kampüslü uydurma bir okul, geçen hesap döneminin başından bugüne (en az 12 tam ay) yayılmış alış faturaları
(her ana gider grubu, birkaç gruplanmamış kalem, demirbaş sınırını aşan alımlar, şubesi belirsiz faturalar), kurum sayıları ve üç aylık
beyanname özeti. Faturalar gerçek yükleme yolundan (veritabani.ice_aktar) geçer. Firma adları uydurmadır; vergi numaralarının sağlama
hanesi bilerek tutmaz. Gerçek bir kurum, kişi ya da firma yoktur. Tarihler bugüne göre hesaplanır; aynı gün her üretim aynı sonucu verir.
"""
import random
from datetime import date, timedelta
from xml.sax.saxutils import escape

UNVAN = "ÖRNEK HAYALİ OKULLARI EĞİTİM A.Ş."
SUBELER = ("Örnek Okul Papatya Kampüsü", "Örnek Okul Yıldız Kampüsü")
IPUCU = ("Papatya Kampüsü", "Yıldız Kampüsü")          # faturaların notunda geçen yer adı (şube tanımının ipucu)
AY_SAYISI = 12
TOHUM = 2026


def sinama_vkn(n):
    """10 haneli, sağlama hanesi BİLEREK yanlış vergi numarası: gerçek bir mükellefe ait olamaz."""
    d = [int(c) for c in f"{n:09d}"]
    t = 0
    for i, r in enumerate(d):
        x = (r + 9 - i) % 10
        t += 9 if x and (x * 2 ** (9 - i)) % 9 == 0 else (x * 2 ** (9 - i)) % 9
    return "".join(map(str, d)) + str(((10 - t % 10) % 10 + 1) % 10)


KURUM_VKN = sinama_vkn(1)

_FATURA = """<?xml version="1.0" encoding="UTF-8"?>
<Invoice xmlns="urn:oasis:names:specification:ubl:schema:xsd:Invoice-2"
 xmlns:cac="urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2"
 xmlns:cbc="urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2">
 <cbc:ProfileID>TEMELFATURA</cbc:ProfileID><cbc:ID>{no}</cbc:ID><cbc:UUID>ornek-{no}</cbc:UUID>
 <cbc:IssueDate>{tarih}</cbc:IssueDate><cbc:InvoiceTypeCode>SATIS</cbc:InvoiceTypeCode><cbc:Note>{not_}</cbc:Note>
 <cbc:DocumentCurrencyCode>TRY</cbc:DocumentCurrencyCode>
 <cac:AccountingSupplierParty><cac:Party><cac:PartyIdentification><cbc:ID schemeID="VKN">{vkn}</cbc:ID></cac:PartyIdentification>
  <cac:PartyName><cbc:Name>{firma}</cbc:Name></cac:PartyName></cac:Party></cac:AccountingSupplierParty>
 <cac:AccountingCustomerParty><cac:Party><cac:PartyIdentification><cbc:ID schemeID="VKN">{kurum}</cbc:ID></cac:PartyIdentification>
  <cac:PartyName><cbc:Name>{unvan}</cbc:Name></cac:PartyName></cac:Party></cac:AccountingCustomerParty>
 <cac:TaxTotal><cbc:TaxAmount>{kdv:.2f}</cbc:TaxAmount><cac:TaxSubtotal><cbc:TaxAmount>{kdv:.2f}</cbc:TaxAmount><cac:TaxCategory>
  <cac:TaxScheme><cbc:TaxTypeCode>0015</cbc:TaxTypeCode></cac:TaxScheme></cac:TaxCategory></cac:TaxSubtotal></cac:TaxTotal>
 <cac:LegalMonetaryTotal><cbc:LineExtensionAmount>{matrah:.2f}</cbc:LineExtensionAmount>
  <cbc:TaxExclusiveAmount>{matrah:.2f}</cbc:TaxExclusiveAmount><cbc:TaxInclusiveAmount>{toplam:.2f}</cbc:TaxInclusiveAmount>
  <cbc:PayableAmount>{toplam:.2f}</cbc:PayableAmount></cac:LegalMonetaryTotal>{satirlar}
</Invoice>"""
_SATIR = ('<cac:InvoiceLine><cbc:ID>{i}</cbc:ID><cbc:InvoicedQuantity unitCode="C62">{m}</cbc:InvoicedQuantity>'
          '<cbc:LineExtensionAmount>{t:.2f}</cbc:LineExtensionAmount><cac:TaxTotal><cbc:TaxAmount>{kdv:.2f}</cbc:TaxAmount>'
          '<cac:TaxSubtotal><cbc:TaxAmount>{kdv:.2f}</cbc:TaxAmount><cbc:Percent>{oran}</cbc:Percent></cac:TaxSubtotal></cac:TaxTotal>'
          '<cac:Item><cbc:Name>{ad}</cbc:Name></cac:Item><cac:Price><cbc:PriceAmount>{f:.2f}</cbc:PriceAmount></cac:Price></cac:InvoiceLine>')

# Firma anahtarı → uydurma unvan
FIRMALAR = {
    "kira": "HAYALİ EMLAK YÖNETİMİ A.Ş.", "elektrik": "HAYALİ ELEKTRİK PERAKENDE A.Ş.", "gaz": "HAYALİ DOĞALGAZ DAĞITIM A.Ş.",
    "su": "UYDURMA SU İDARESİ", "net": "HAYALİ TELEKOM A.Ş.", "gida": "UYDURMA GIDA PAZARLAMA LTD. ŞTİ.",
    "manav": "HAYALİ SEBZE MEYVE LTD. ŞTİ.", "temizlik": "UYDURMA TEMİZLİK ÜRÜNLERİ LTD. ŞTİ.", "servis": "HAYALİ TURİZM TAŞIMACILIK LTD. ŞTİ.",
    "kirtasiye": "UYDURMA KIRTASİYE LTD. ŞTİ.", "yayin": "HAYALİ YAYINCILIK A.Ş.", "tamir": "UYDURMA YAPI TADİLAT LTD. ŞTİ.",
    "reklam": "HAYALİ REKLAM AJANSI LTD. ŞTİ.", "etkinlik": "UYDURMA ORGANİZASYON LTD. ŞTİ.", "yazilim": "HAYALİ YAZILIM A.Ş.",
    "guvenlik": "HAYALİ GÜVENLİK HİZMETLERİ LTD. ŞTİ.",
    "danisman": "UYDURMA MALİ MÜŞAVİRLİK LTD. ŞTİ.", "isg": "HAYALİ İŞ GÜVENLİĞİ LTD. ŞTİ.", "kargo": "UYDURMA KARGO A.Ş.",
    "sigorta": "HAYALİ SİGORTA A.Ş.", "oda": "UYDURMA SANAYİ SİTESİ YÖNETİMİ", "giyim": "HAYALİ TEKSTİL LTD. ŞTİ.",
    "mobilya": "UYDURMA OKUL MOBİLYALARI LTD. ŞTİ.", "teknoloji": "HAYALİ TEKNOLOJİ LTD. ŞTİ.", "muhtelif": "UYDURMA TİCARET LTD. ŞTİ.",
}
VKN = {k: sinama_vkn(100 + i) for i, k in enumerate(FIRMALAR)}

# Her ay: (firma, kampüs 0 / 1 / None = notta kampüs yok, [(kalem, miktar, birim fiyat, KDV %)])
AYLIK = [
    ("kira", 0, [("Okul binası kira bedeli", 1, 310000, 20)]), ("kira", 1, [("Okul binası kira bedeli", 1, 225000, 20)]),
    ("elektrik", 0, [("Elektrik tüketim bedeli", 1, 64000, 20)]), ("elektrik", 1, [("Elektrik tüketim bedeli", 1, 47000, 20)]),
    ("gaz", 0, [("Doğalgaz tüketim bedeli", 1, 38000, 20)]), ("gaz", 1, [("Doğalgaz tüketim bedeli", 1, 29000, 20)]),
    ("su", None, [("Su tüketim bedeli", 1, 13500, 10)]),
    ("net", 0, [("İnternet erişim hizmeti", 1, 7800, 20), ("Telefon görüşme bedeli", 1, 2100, 20)]),
    ("gida", 0, [("Tavuk but", 180, 128, 1), ("Pirinç", 120, 64, 1), ("Süt 1 lt", 260, 38, 1)]),
    ("gida", 1, [("Dana kuşbaşı", 45, 640, 1), ("Makarna", 150, 34, 1), ("Ayran", 600, 11, 10)]),
    ("manav", 0, [("Domates", 160, 42, 1), ("Elma", 140, 36, 1)]),
    ("temizlik", 1, [("Çamaşır suyu", 60, 78, 20), ("Tuvalet kağıdı", 90, 145, 20)]),
    ("guvenlik", 1, [("Özel güvenlik hizmeti", 1, 58000, 20)]),
    ("servis", 0, [("Öğrenci servis taşıma hizmeti", 1, 148000, 10)]),
]
# Belirli aylarda (içinde bulunulan aydan kaç ay önce): (ay, firma, kampüs, kalemler)
TEK_SEFER = [
    (11, "kirtasiye", 0, [("A4 fotokopi kağıdı", 200, 168, 20), ("Tahta kalemi", 300, 24, 20)]), (4, "kirtasiye", 1, [("Toner kartuş", 12, 1850, 20)]),
    (3, "yayin", 0, [("Ders kitabı seti", 210, 940, 0)]), (3, "yayin", 1, [("Soru bankası", 160, 310, 0)]),
    (10, "tamir", 0, [("Boya badana işçilik bedeli", 1, 86000, 20)]), (5, "tamir", 1, [("Asansör bakım bedeli", 1, 9400, 20)]),
    (6, "reklam", 0, [("Dijital reklam hizmeti", 1, 54000, 20)]), (2, "reklam", None, [("Broşür baskı", 2500, 9, 20)]),
    (7, "etkinlik", 1, [("Yıl sonu etkinlik bedeli", 1, 72000, 20)]),
    (9, "yazilim", 0, [("Yazılım lisans yenileme", 1, 46000, 20)]), (1, "yazilim", 1, [("Web sitesi bakım hizmeti", 1, 12500, 20)]),
    (8, "danisman", 0, [("Mali müşavirlik hizmet bedeli", 1, 38000, 20)]), (2, "danisman", 0, [("Mali müşavirlik hizmet bedeli", 1, 41000, 20)]),
    (6, "isg", 1, [("İş güvenliği uzmanlığı hizmeti", 1, 16500, 20)]), (3, "kargo", None, [("Kargo taşıma bedeli", 1, 1450, 20)]),
    (12, "sigorta", 0, [("Okul binası sigorta poliçesi", 1, 58000, 0)]), (5, "oda", 0, [("Site aidat bedeli", 1, 14200, 0)]),
    (3, "giyim", 0, [("Personel iş kıyafeti", 24, 890, 10)]),
    # demirbaş: birim fiyatı sınırı aşanlar “karar bekliyor” listesine düşer
    (4, "teknoloji", 0, [("Akıllı tahta 86 inç", 2, 96000, 20)]), (1, "teknoloji", 1, [("Dizüstü bilgisayar", 3, 41500, 20)]),
    (3, "mobilya", 1, [("Öğrenci sırası", 30, 3350, 10)]),
    # programın tanımayacağı uydurma adlar: “Gruplanmamış” kalemler nasıl düzeltilir gösterilsin
    (1, "muhtelif", 0, [("ZK-14 Parça", 6, 1450, 20)]), (2, "muhtelif", 1, [("QX Set 3 Lü", 4, 2300, 20)]), (5, "muhtelif", None, [("BRZ 77", 10, 640, 20)]),
]
YALNIZ_BU_YIL = ("teknoloji", "mobilya", "muhtelif", "tamir", "yazilim")          # önceki yıla yinelenmeyenler


def _ay_basi(bugun, geri):
    y, a = divmod(bugun.year * 12 + bugun.month - 1 - geri, 12)
    return date(y, a + 1, 1)


def faturalar(bugun=None):
    """[(dosya adı, XML bayt)] – en az 12 tam ay ve içinde bulunulan ay; “geçen dönemin aynı günleri” karşılaştırmaları anlamlı olsun diye
    geçen hesap döneminin başından (1 Eylül) başlar. Bugünden sonraki tarih yok."""
    bugun = bugun or date.today()
    r, liste = random.Random(TOHUM), []
    for geri in range(max(AY_SAYISI, (bugun.month - 9) % 12 + 12), -1, -1):
        bas = _ay_basi(bugun, geri)
        zam = 1.022 ** (AY_SAYISI - geri)
        isler = [(f, k, kalemler) for f, k, kalemler in AYLIK] + [(f, k, kalemler) for a, f, k, kalemler in TEK_SEFER
                                                                  if a == geri or a == geri - 12 and f not in YALNIZ_BU_YIL]
        for firma, kampus, kalemler in isler:
            if firma == "gaz" and 5 <= bas.month <= 9:             # yazın ısınma yok
                kalemler = [(ad, m, f * .15, o) for ad, m, f, o in kalemler]
            if firma in ("gida", "manav", "servis") and bas.month in (7, 8):       # okul kapalı
                continue
            gun = bas + timedelta(days=r.randrange(1, 27))
            if gun > bugun:
                continue
            satir = [(ad, m, round(f * (1 if m > 1 or firma == "kira" else r.uniform(.93, 1.07)) * zam, 2), o) for ad, m, f, o in kalemler]
            liste.append((gun, firma, kampus, satir))
    liste.sort(key=lambda x: (x[0], x[1]))
    return [_xml(n, *x) for n, x in enumerate(liste, 1)]


def _xml(n, gun, firma, kampus, satir):
    no = f"ORN{gun.year}{n:09d}"
    matrah = sum(round(m * f, 2) for _, m, f, _ in satir)
    kdv = sum(round(m * f * o / 100, 2) for _, m, f, o in satir)
    yer = f"Teslim yeri: {IPUCU[kampus]}" if kampus is not None else "Hayali örnek fatura"
    return f"{no}.xml", _FATURA.format(
        no=no, tarih=gun.isoformat(), not_=escape(yer), vkn=VKN[firma], firma=escape(FIRMALAR[firma]), kurum=KURUM_VKN, unvan=escape(UNVAN),
        matrah=matrah, kdv=kdv, toplam=matrah + kdv,
        satirlar="".join(_SATIR.format(i=i, ad=escape(ad), m=m, f=f, t=round(m * f, 2), kdv=round(m * f * o / 100, 2), oran=o)
                         for i, (ad, m, f, o) in enumerate(satir, 1))).encode("utf-8")


# (meslek kodu, işyeri, brüt ücret, kişi) – adlar kısaltılmış saklanır; kimlik numarası yok
KADRO = [("2341.04", "1", 62000, 6), ("2341.04", "2", 61000, 4), ("9112.06", "1", 44000, 2), ("9112.06", "2", 44000, 1), ("4110.07", "1", 52000, 1)]


def beyanname(yil, ay):
    """Hayali beyanname XML'i (muhtasar.oku'nun okuduğu alanlar)."""
    kisi, toplam = [], 0
    for meslek, isyeri, ucret, sayi in KADRO:
        for i in range(sayi):
            no = len(kisi) + 1
            toplam += ucret
            kisi.append(f"<sgkCalisanBilgisi><belgeMahiyet>A</belgeMahiyet><belgeTuru>01</belgeTuru><kanun>05510</kanun>"
                        f"<isyeriSiraNo>{isyeri}</isyeriSiraNo><sigortaliSicil>ORNEK{no}</sigortaliSicil><ad>ÖRNEK{chr(64 + no)}</ad>"
                        f"<soyad>HAYALİ</soyad><gun>30</gun><hakEdilenUcret>{ucret}</hakEdilenUcret><primIkramiye>0</primIkramiye>"
                        f"<meslekKod>{meslek}</meslekKod><hizmetAy>{ay:02d}</hizmetAy><hizmetYil>{yil}</hizmetYil>"
                        "<gvKesinti>0</gvKesinti><damgaVKesinti>0</damgaVKesinti></sgkCalisanBilgisi>")
    return (f'<?xml version="1.0" encoding="ISO-8859-9"?><beyanname kodVer="MUHSGK_22"><genel><idari><donem><tip>aylik</tip><yil>{yil}</yil>'
            f"<ay>{ay}</ay></donem></idari><mukellef><vergiNo>{KURUM_VKN}</vergiNo><soyadi>ÖRNEK HAYALİ OKULLARI</soyadi><adi>A.Ş.</adi></mukellef>"
            f"</genel><ozel><matrahBildirimleri><matrahBildirimi><turKodu>012</turKodu><gayrisafiTutar>{toplam}</gayrisafiTutar>"
            f"<kesintiTutari>0</kesintiTutari></matrahBildirimi></matrahBildirimleri><damgaVergileri><tevkifatDamgaVergisi>0"
            f"</tevkifatDamgaVergisi></damgaVergileri><sgkBildirgeleri><sgkCalisanBilgileri>{''.join(kisi)}</sgkCalisanBilgileri>"
            "</sgkBildirgeleri></ozel></beyanname>").encode("iso-8859-9")


def sozlesmeler(bugun):
    """Sözleşme ve kira takviminin hayali kayıtları: biri yaklaşan artış, biri süresi dolmuş, öbürleri sürüyor."""
    g = lambda gun: bugun + timedelta(days=gun)
    ortak = {"bedel_donem": "aylik", "artis_notu": ""}
    return [
        {**ortak, "ad": "Papatya binası kirası", "tur": "kira", "karsi_taraf": FIRMALAR["kira"], "birim": SUBELER[0], "baslangic": g(-322), "bitis": g(1500),
         "artis_tarihi": g(43), "artis_kurali": "tufe", "artis_orani": 30.0, "bedel": 40000000, "grup": "Kira ve Kiralama", "artis_notu": "Her yıl TÜFE oranında"},
        {**ortak, "ad": "Asansör bakımı", "tur": "bakim", "karsi_taraf": FIRMALAR["tamir"], "birim": SUBELER[1], "baslangic": g(-374), "bitis": g(-9),
         "artis_tarihi": None, "artis_kurali": "oran", "artis_orani": 25.0, "bedel": 940000, "grup": "Tamir Bakım"},
        {**ortak, "ad": "Okul binası sigortası", "tur": "sigorta", "karsi_taraf": FIRMALAR["sigorta"], "birim": SUBELER[0], "baslangic": g(-160), "bitis": g(205),
         "artis_tarihi": None, "artis_kurali": "yok", "artis_orani": None, "bedel": 5800000, "bedel_donem": "yillik", "grup": "Finansman, Banka ve Sigorta"},
    ]


def plan(con, birim, donem_yili, ogrenci):
    """Bütçe – Gerçekleşen'de görülecek hayali plan: geçen dönemin aynı ayları × 1,28; personel son beyannamenin aylığı; gelir giderin %14 üstünde."""
    import butce
    import butce_takip as bt
    import muhtasar as mh
    gecen = bt.aylik_gider(con, birim, donem_yili - 1, f"{donem_yili}-08")
    ad = dict(butce.KODLAR)
    gider = []
    for kod in sorted(gecen):
        ay = [max(0.0, round(float(v or 0) * 1.28, 2)) for v in gecen[kod]]
        if any(ay) and kod in ad:
            gider.append({"kod": kod, "ad": ad[kod], "tutar": round(sum(ay), 2), "aylik": ay})
    son = [x for x in mh.aylik_maliyet(con, birim, butce.donem_aylari(donem_yili)) + mh.aylik_maliyet(con, birim, butce.donem_aylari(donem_yili - 1)) if x["kaynak"] == mh.KESIN]
    maas, kisi = (float(son[0]["tutar"]), int(son[0]["kisi"])) if son else (0.0, 0)
    pers = [round(maas * (0.97 if i < 4 else 1.25), 2) for i in range(12)]
    toplam = sum(g["tutar"] for g in gider) + sum(pers)
    return {"tur": bt.PLAN_TUR, "kimlik": f"ornek-{birim}-{donem_yili}", "ad": "Örnek plan", "butceYili": donem_yili, "olusturma": f"{donem_yili}-06-15",
            "aylar": butce.donem_aylari(donem_yili), "gider": gider, "personel": {"tutar": round(sum(pers), 2), "aylik": pers, "kisi": kisi},
            "gelir": {"ogrenci": ogrenci, "egitimPaketi": round(toplam * 1.05, 2), "takviye": 0, "kitap": round(toplam * .06, 2), "diger": round(toplam * .03, 2)}}


def doldur(con, bugun=None):
    """Boş örnek veritabanını doldurur. Dönen: yüklenen fatura sayısı."""
    import donem as dn
    import muhtasar as mh
    import sozlesme_takvim as sz
    import sube
    import veritabani as vt
    bugun = bugun or date.today()
    sube.tanim_yaz(con, KURUM_VKN, [{"ad": ad, "kelimeler": ipucu} for ad, ipucu in zip(SUBELER, IPUCU)])
    vt.kurum_onayi_yaz(con, KURUM_VKN, True)
    sonuc = vt.ice_aktar(con, [(ad, lambda b=b: b) for ad, b in faturalar(bugun)], kur_indir=False)
    donem_yili = int(dn.anahtar(bugun.isoformat(), dn.bas_ay(con)))
    for birim, (sinif, ogrenci, ogretmen, personel, alan) in zip(SUBELER, ((18, 330, 34, 14, 5200), (12, 210, 22, 9, 3400))):
        vt.kurum_bilgisi_kaydet(con, birim, [{"yil": donem_yili, "sinif": sinif, "ogrenci": ogrenci, "ogretmen": ogretmen, "personel": personel,
                                              "bina": 1, "alan": alan}])
    for geri in (3, 2, 1):
        ay = _ay_basi(bugun, geri)
        mh.ice_aktar(con, mh.oku(beyanname(ay.year, ay.month)), mh.KESIN, {"1": SUBELER[0], "2": SUBELER[1]})
    import json

    import butce_takip as bt
    for birim, ogrenci in zip(SUBELER, (335, 204)):
        bt.plan_kaydet(con, bt.plan_oku(json.dumps(plan(con, birim, donem_yili, ogrenci), ensure_ascii=False)), birim)
    for v in sozlesmeler(bugun):
        sz.kaydet(con, v)
    con.commit()
    return sonuc["yeni"]
