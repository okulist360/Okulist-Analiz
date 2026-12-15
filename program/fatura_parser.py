"""UBL-TR (e-Fatura / e-Arşiv) XML dosyalarını okur.

Dışarıya açılan tek fonksiyon: dosyadan_oku(ad, veri)
XML ya da ZIP içeriğini alır, bulduğu her fatura için bir sözlük döndürür.
"""

import hashlib
import html
import io
import re
import struct
import zipfile
import zlib
from datetime import date

from lxml import etree

INV_NS = "urn:oasis:names:specification:ubl:schema:xsd:Invoice-2"
NS = {
    "cac": "urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2",
    "cbc": "urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2",
}

# Dış varlıkları çözmeyen ayrıştırıcı. Dosya önce KATI kurallarla okunur; okunamazsa onarıcı kiple denenir (bkz. _kok_oku):
# yalnız tek tek harf / varlık bozukluğu olan dosya kabul edilir, yarıda kesilmiş ya da etiketi bozuk dosya yüklenmez
# (inceleme 28.11.2026: yarım XML'den eksik kalemli fatura yükleniyordu).
def _parser(onar):
    return etree.XMLParser(recover=onar, huge_tree=True, resolve_entities=False, no_network=True)


# Onarıcı kipte hoş görülen hata türleri (libxml2 hata numaraları): yapıyı bozmayan, tek bir harfi / varlığı ilgilendirenler.
#   5 belge bittikten sonra fazladan içerik · 8 / 9 geçersiz harf (denetim karakteri) · 26 tanımsız varlık (&nbsp; gibi)
#   64 XML bildiriminden önce boşluk · 68 yalnız "&" işaretinin kaçışsız yazılması (xmlParseEntityRef)
_HOS_GORULEN = {5, 8, 9, 26, 64}
BOZUK_DOSYA = "Dosya bozuk / eksik (XML yarıda kesilmiş ya da hatalı); fatura yüklenmedi. Dosyayı kaynağından yeniden indirin."

BIRIMLER = {
    "C62": "Adet", "NIU": "Adet", "KGM": "kg", "GRM": "g", "TNE": "ton",
    "LTR": "lt", "MTR": "m", "MTK": "m²", "MTQ": "m³", "PA": "Paket",
    "BX": "Kutu", "SET": "Set", "PR": "Çift", "HUR": "Saat", "DAY": "Gün",
    "MON": "Ay", "ANN": "Yıl", "KWH": "kWh", "EA": "Adet", "PK": "Paket",
    "NPL": "Koli", "CS": "Koli", "CT": "Koli", "BG": "Torba", "RO": "Rulo",
    "D61": "Dakika", "H87": "Adet", "MLT": "ml", "CMT": "cm", "DZN": "Düzine",
}

TL_KODLARI = ("TRY", "TRL", "TL")
# İade faturası türleri: eksi tutarla girer, ilgili alışı netler. Yatırım teşvik belgeli iadeler (YTBIADE, YTBTEVKIFATIADE) dahil
# (gözden geçirme 06.12.2026: bu ikisi artı gider yazılıyordu). Satış, analiz ve muhasebe aynı listeyi kullanır.
IADE_TIPLERI = ("IADE", "TEVKIFATIADE", "YTBIADE", "YTBTEVKIFATIADE")


def iade_mi(tip):
    """Fatura türü iade mi? Listedeki türler ve adı “IADE” ile biten her tür (ileride eklenecek iade türleri de eksi yazılsın)."""
    t = str(tip or "").strip().upper()
    return t in IADE_TIPLERI or t.endswith("IADE")


# Aşırı büyük dosyalar programı kilitlemesin ("zip bombası" dahil): sınırı aşan dosya okunmaz, hata olarak bildirilir
XML_SINIRI = 100 * 1024 * 1024            # tek XML (gömülü şablon ve logolarla birlikte)
ZIP_UYE_SINIRI = 200 * 1024 * 1024        # ZIP içindeki tek dosyanın açılmış boyutu
ZIP_TOPLAM_SINIRI = 4 * 1024 * 1024 * 1024  # bir ZIP'in açılmış toplam boyutu
IMZA = "{http://www.w3.org/2000/09/xmldsig#}Signature"


class FaturaDegil(Exception):
    """Dosya geçerli bir XML ama içinde fatura yok (irsaliye, yanıt zarfı vb.)."""


def _metin(el, yol):
    if el is None:
        return None
    bulunan = el.find(yol, NS)
    if bulunan is None or bulunan.text is None:
        return None
    return bulunan.text.strip() or None


def _temiz(metin):
    """Boşlukları toparlar, &#160; gibi kalıntıları çözer."""
    if metin is None:
        return None
    metin = html.unescape(metin).replace("\xa0", " ")
    return " ".join(metin.split()) or None


def _kod_gibi(ad):
    """'R211304025', 'W-202' gibi: boşluksuz ve rakam içeren kısa adlar."""
    return " " not in ad and len(ad) <= 30 and any(c.isdigit() for c in ad)


def _mal_adi(satir):
    """Bazı satıcılar ad alanına stok kodunu, açıklamaya asıl adı yazar."""
    kalem = satir.find("cac:Item", NS)
    ad = _temiz(_metin(kalem, "cbc:Name"))
    aciklama = _temiz(_metin(kalem, "cbc:Description"))
    if aciklama and aciklama != ad:
        kodlar = set()
        if kalem is not None:
            kodlar = {k.text.strip() for k in kalem.iterfind(".//cbc:ID", NS) if k.text}
        if not ad or ad in kodlar or _kod_gibi(ad):
            return aciklama, ad
    return ad or aciklama or _temiz(_metin(satir, "cbc:Note")) or "(adsız)", aciklama


def _sayi(el, yol):
    m = _metin(el, yol)
    if m is None:
        return None
    try:
        return float(m.replace(",", "."))
    except ValueError:
        return None


def _tutar_coz(metin, ad):
    """Tutar metni → sayı. Ondalık ayracı nokta ya da virgül olabilir; ikisi birlikteyse sondaki ondalıktır ("1.481,47").
    Okunamayan tutar sessizce boş / sıfır sayılmaz: dosya hatası verilir (inceleme 28.11.2026)."""
    m = (metin or "").strip().replace("\xa0", "").replace(" ", "")
    ham = m
    if "," in m and "." in m:
        if m.rfind(",") > m.rfind("."):
            m = m.replace(".", "").replace(",", ".")
        else:
            m = m.replace(",", "")
    elif m.count(",") == 1:
        m = m.replace(",", ".")
    try:
        deger = float(m)
        if deger != deger or deger in (float("inf"), float("-inf")):
            raise ValueError
        return deger
    except ValueError:
        raise ValueError(f"Faturadaki tutar okunamadı ({ad}: “{ham[:30]}”); dosya yüklenmedi.") from None


def _tutar(el, yol, ad):
    """_sayi'nin katı hâli: alan yoksa None, varsa ve sayı değilse dosya hatası."""
    m = _metin(el, yol)
    return None if m is None else _tutar_coz(m, ad)


def _taraf(fatura, etiket):
    """Satıcı ya da alıcının VKN/TCKN ve unvanını döndürür."""
    parti = fatura.find(f"cac:{etiket}/cac:Party", NS)
    if parti is None:
        return None, None
    vkn = None
    for kimlik in parti.findall("cac:PartyIdentification/cbc:ID", NS):
        if (kimlik.get("schemeID") or "").upper() in ("VKN", "TCKN") and kimlik.text:
            vkn = kimlik.text.strip()
            break
    unvan = _temiz(_metin(parti, "cac:PartyName/cbc:Name"))
    if not unvan:
        ad = _metin(parti, "cac:Person/cbc:FirstName")
        soyad = _metin(parti, "cac:Person/cbc:FamilyName")
        unvan = _temiz(" ".join(x for x in (ad, soyad) if x))
    return vkn, unvan


def _kimlik_turu(fatura, etiket):
    """Tarafın kimlik türü: "TCKN" (gerçek kişi) ya da "VKN". 11 haneli numara da TCKN sayılır."""
    for kimlik in fatura.findall(f"cac:{etiket}/cac:Party/cac:PartyIdentification/cbc:ID", NS):
        tur = (kimlik.get("schemeID") or "").upper()
        no = (kimlik.text or "").strip()
        if tur == "TCKN" or (tur == "VKN" and len(no) == 11 and no.isdigit()):
            return "TCKN"
        if tur == "VKN":
            return "VKN"
    return None


def _vergi_toplami(el):
    toplam = 0.0
    bulundu = False
    for t in el.findall("cac:TaxTotal/cbc:TaxAmount", NS):
        if t.text and t.text.strip():
            toplam += _tutar_coz(t.text, "vergi toplamı")
            bulundu = True
    return toplam if bulundu else None


def _kdv_toplami(el):
    """Yalnız KDV (vergi kodu 0015). ÖİV, ÖTV gibi vergiler gidere dahil kalır."""
    toplam, bulundu = 0.0, False
    for alt in el.findall("cac:TaxTotal/cac:TaxSubtotal", NS):
        if _metin(alt, "cac:TaxCategory/cac:TaxScheme/cbc:TaxTypeCode") == "0015":
            toplam += _tutar(alt, "cbc:TaxAmount", "KDV tutarı") or 0.0
            bulundu = True
    return toplam if bulundu else None


STOPAJ_KODLARI = ("0003", "0011")   # gelir / kurumlar vergisi stopajı: vergiler dahil tutara eklenmez, ödenecekten düşülür


def _stopaj_haric_vergi(el):
    """Belge düzeyindeki vergi alt toplamlarının stopaj dışındaki kısmı (tutar denetimi için); alt toplam yoksa None."""
    toplam, bulundu = 0.0, False
    for alt in el.findall("cac:TaxTotal/cac:TaxSubtotal", NS):
        bulundu = True
        if _metin(alt, "cac:TaxCategory/cac:TaxScheme/cbc:TaxTypeCode") not in STOPAJ_KODLARI:
            toplam += _sayi(alt, "cbc:TaxAmount") or 0.0
    return toplam if bulundu else None


OIV_KODLARI = ("4080", "4081")     # Özel İletişim Vergisi (6802 s.K. md. 39: gider yazılamaz – KKEG)


def _oiv_toplami(el):
    return round(sum((_sayi(alt, "cbc:TaxAmount") or 0.0) for alt in el.findall("cac:TaxTotal/cac:TaxSubtotal", NS)
                     if _metin(alt, "cac:TaxCategory/cac:TaxScheme/cbc:TaxTypeCode") in OIV_KODLARI), 2)


def _vade(f):
    """Faturadaki vade (son ödeme) tarihi: PaymentMeans ya da PaymentTerms altındaki PaymentDueDate ('YYYY-AA-GG')."""
    for yol in ("cac:PaymentMeans/cbc:PaymentDueDate", "cac:PaymentTerms/cbc:PaymentDueDate"):
        v = _metin(f, yol)
        if v and len(v) >= 10 and v[4] == "-":
            return v[:10]
    return None


def _tevkifat(f):
    """(tevkif edilen KDV tutarı, oran %, tevkifat kodu). Tevkifat yoksa (0.0, None, None)."""
    toplam, oran, kod = 0.0, None, None
    for alt in f.findall("cac:WithholdingTaxTotal/cac:TaxSubtotal", NS):
        toplam += _sayi(alt, "cbc:TaxAmount") or 0.0
        oran = oran if oran is not None else _sayi(alt, "cbc:Percent")
        kod = kod or _metin(alt, "cac:TaxCategory/cac:TaxScheme/cbc:TaxTypeCode")
    if not toplam:
        # alt toplam yazılmamışsa üst tutar; virgüllü ("12,50") tutar da okunur, sayı değilse Türkçe dosya hatası verilir
        toplam = sum(_tutar_coz(t.text, "tevkifat tutarı") for t in f.findall("cac:WithholdingTaxTotal/cbc:TaxAmount", NS)
                     if t.text and t.text.strip())
    return round(toplam, 2), oran, kod


def _istisna(f):
    """Faturadaki ilk KDV istisna / muafiyet kodu (ör. 351) ya da None."""
    for alt in f.findall("cac:TaxTotal/cac:TaxSubtotal/cac:TaxCategory", NS):
        k = _metin(alt, "cbc:TaxExemptionReasonCode")
        if k:
            return k
    return None


def _adres_metni(el):
    if el is None:
        return ""
    return " ".join(t.strip() for t in el.itertext() if t and t.strip())


def _adres_parcalari(el):
    """Posta adresinin şube adayı için kullanılan bölümleri: {"acik": cadde / sokak / bina / mahalle, "ilce", "il"} ya da None.
    Kapı ve daire numarası, posta kodu, ülke alınmaz (şube ayrımında gürültüdür). Yalnız kurumun kendi tarafındaki adres için
    kullanılır (sube.py); karşı tarafın adresi aday tablosuna yazılmaz."""
    if el is None:
        return None
    al = lambda *adlar: " ".join(t for t in (_temiz(_metin(el, "cbc:" + a)) for a in adlar) if t)
    parca = {"acik": al("StreetName", "BuildingName", "District", "Region"), "ilce": al("CitySubdivisionName"), "il": al("CityName")}
    return parca if any(parca.values()) else None


def _satici_iletisim(f):
    """Satıcının cari kartına gelecek bilgileri (karar 28.11.2026): vergi dairesi, telefon, e-posta ve IBAN.
    IBAN ödeme bilgisinden (PaymentMeans/PayeeFinancialAccount) alınır; boşluklar atılır, TR IBAN'ı biçim denetiminden geçmezse alınmaz."""
    parti = f.find("cac:AccountingSupplierParty/cac:Party", NS)
    vd = _temiz(_metin(parti, "cac:PartyTaxScheme/cac:TaxScheme/cbc:Name"))
    tel = _temiz(_metin(parti, "cac:Contact/cbc:Telephone"))
    eposta = _temiz(_metin(parti, "cac:Contact/cbc:ElectronicMail"))
    iban = None
    for el in f.findall("cac:PaymentMeans/cac:PayeeFinancialAccount/cbc:ID", NS):
        aday = "".join((el.text or "").split()).upper()
        if len(aday) == 26 and aday.startswith("TR") and aday[2:].isdigit():
            iban = aday
            break
    return vd, tel, eposta, iban


def _alici_epostalari(f):
    sonuc = []
    for yol in ("cac:AccountingCustomerParty/cac:Party", "cac:BuyerCustomerParty/cac:Party", "cac:Delivery/cac:DeliveryParty"):
        for el in f.findall(yol + "/cac:Contact/cbc:ElectronicMail", NS):
            for p in re.split(r"[\s,;]+", el.text or ""):
                p = p.strip().lower()
                if "@" in p and p not in sonuc:
                    sonuc.append(p)
    return sonuc


def _kdv_orani(satir):
    """Satırdaki KDV oranı (vergi kodu 0015). Yoksa ilk bulunan oran."""
    ilk = None
    for alt in satir.findall("cac:TaxTotal/cac:TaxSubtotal", NS):
        oran = _sayi(alt, "cbc:Percent")
        if oran is None:
            continue
        kod = _metin(alt, "cac:TaxCategory/cac:TaxScheme/cbc:TaxTypeCode")
        if kod == "0015":
            return oran
        if ilk is None:
            ilk = oran
    return ilk


def _iskonto(el):
    toplam = 0.0
    for ac in el.findall("cac:AllowanceCharge", NS):
        if (_metin(ac, "cbc:ChargeIndicator") or "").lower() == "false":
            toplam += _sayi(ac, "cbc:Amount") or 0.0
    return toplam


def _artirim(el):
    """Fatura altı artırımlar (nakliye, vade farkı gibi; ChargeIndicator = true)."""
    toplam = 0.0
    for ac in el.findall("cac:AllowanceCharge", NS):
        if (_metin(ac, "cbc:ChargeIndicator") or "").lower() == "true":
            toplam += _sayi(ac, "cbc:Amount") or 0.0
    return toplam


TARIH_ALT = date(2000, 1, 1)      # bundan eski ya da bugünden bir yıldan ileri tarihli fatura yazım hatasıdır; yüklenmez


def tarih_gecerli(metin, bugun=None):
    """'YYYY-AA-GG' biçiminde, gerçek bir gün ve 01.01.2000 – bugün + 1 yıl aralığında mı? Geçerliyse date, değilse None."""
    try:
        t = date.fromisoformat(str(metin or "")[:10])
    except ValueError:
        return None
    bugun = bugun or date.today()
    try:
        ust = bugun.replace(year=bugun.year + 1)
    except ValueError:                      # 29 Şubat
        ust = bugun.replace(year=bugun.year + 1, day=28)
    return t if TARIH_ALT <= t <= ust else None


TOLERANS = 0.05


def _tutar_denetimi(satir_toplami, satir_var, satir_iskonto, iskonto, artirim, belge_iskonto, kdv_haric, vergi, vergi_stopajsiz, kdv,
                    kdv_dahil):
    """Faturanın kendi içinde tutarlılığı (inceleme 28.11.2026). Tutmuyorsa kısa Türkçe açıklama, tutuyorsa None.
      1) kalem toplamı − iskontolar + artırımlar ≈ vergiler hariç tutar
      2) vergiler hariç tutar + vergiler ≈ vergiler dahil tutar
    UBL-TR'de iskonto kimi zaman kaleme, kimi zaman fatura altına, kimi zaman ikisine birden yazılır; yanlış uyarı vermemek için
    yaygın yazım biçimlerinden HERHANGİ biri tutuyorsa fatura tutarlı sayılır."""
    def para(x):
        return f"{x:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    sorun = []
    if satir_var and kdv_haric is not None:
        isk, art = iskonto or 0.0, artirim or 0.0
        adaylar = {satir_toplami, satir_toplami - isk, satir_toplami + art, satir_toplami - isk + art,
                   satir_toplami - belge_iskonto + art, satir_toplami - max(0.0, isk - satir_iskonto) + art}
        if not any(abs(a - kdv_haric) <= TOLERANS for a in adaylar):
            sorun.append(f"kalemlerin toplamı ({para(satir_toplami - belge_iskonto + art)}) vergiler hariç tutarı ({para(kdv_haric)}) tutmuyor")
    if kdv_haric is not None and kdv_dahil is not None and vergi is not None:
        adaylar = {kdv_haric + vergi}
        if vergi_stopajsiz is not None:
            adaylar.add(kdv_haric + vergi_stopajsiz)
        if kdv is not None:
            adaylar.add(kdv_haric + kdv)
        if not any(abs(a - kdv_dahil) <= TOLERANS for a in adaylar):
            sorun.append(f"vergiler hariç tutar + vergiler ({para(kdv_haric + (vergi_stopajsiz if vergi_stopajsiz is not None else vergi))}) "
                         f"vergiler dahil tutarı ({para(kdv_dahil)}) tutmuyor")
    return "; ".join(sorun) or None


def _carp(tutar, kur):
    if tutar is None or kur is None:
        return None
    return round(tutar * kur, 2)


def _fatura_coz(f, dosya_adi):
    para = (_metin(f, "cbc:DocumentCurrencyCode") or "TRY").upper()
    if para in TL_KODLARI:
        para, kur = "TRY", 1.0
    else:
        # Dövizli faturada kur genellikle faturanın içinde yazar.
        # Yazmıyorsa TL karşılığı boş kalır; kur modülü TCMB kuruyla doldurur.
        kur = _sayi(f, "cac:PricingExchangeRate/cbc:CalculationRate")
        if kur is not None and kur <= 0:
            kur = None

    satici_vkn, satici = _taraf(f, "AccountingSupplierParty")
    satici = satici or "(unvan yok)"
    # VKN'si olmayan satıcıyı unvanından tanı
    satici_vkn = satici_vkn or ("ad:" + satici)
    alici_vkn, alici = _taraf(f, "AccountingCustomerParty")
    fatura_no = _metin(f, "cbc:ID")
    tarih = _metin(f, "cbc:IssueDate")
    if not tarih:
        raise ValueError("Fatura tarihi bulunamadı")
    if tarih_gecerli(tarih) is None:
        # geçersiz tarih (15.10.2026, 2026-13-45, 0001-01-01, 2099-…) kaydedilirse dönem, kur ve ikaz hesapları sonraki her
        # yüklemede hata verir (inceleme 28.11.2026): dosya yüklenmez
        raise ValueError(f"Faturadaki tarih geçersiz (“{tarih[:20]}”); dosya yüklenmedi. Tarih YYYY-AA-GG biçiminde, "
                         "2000 yılından sonra ve en çok bir yıl ileri olmalı.")
    tarih = tarih[:10]

    # ETTN boşluksuz ve küçük harfle tutulur: aynı fatura iki ayrı portaldan yalnız büyük / küçük harf farkıyla inince ikinci kez
    # eklenmesin (gözden geçirme 06.12.2026). Önceden büyük harfle kaydedilmiş faturayı veritabani.Kaydedici tanır.
    uuid = (_metin(f, "cbc:UUID") or "").strip().lower()
    if not uuid:
        # UUID yoksa satıcı + numara + tarihten kararlı bir anahtar üret
        ham = f"{satici_vkn}|{fatura_no}|{tarih}".encode()
        uuid = "uretildi-" + hashlib.sha1(ham).hexdigest()

    toplamlar = f.find("cac:LegalMonetaryTotal", NS)
    kdv_haric = _tutar(toplamlar, "cbc:TaxExclusiveAmount", "vergiler hariç tutar")

    satirlar = []
    for sira, s in enumerate(f.findall("cac:InvoiceLine", NS), start=1):
        miktar_el = s.find("cbc:InvoicedQuantity", NS)
        birim_kodu = miktar_el.get("unitCode") if miktar_el is not None else None
        birim_fiyat = _sayi(s, "cac:Price/cbc:PriceAmount")
        tutar = _tutar(s, "cbc:LineExtensionAmount", f"{sira}. kalemin tutarı")
        mal_adi, aciklama = _mal_adi(s)
        kalem = s.find("cac:Item", NS)
        satirlar.append({
            "sira": sira,
            "mal_adi": mal_adi,
            "ham_ad": _temiz(_metin(kalem, "cbc:Name")),
            "ham_aciklama": _temiz(_metin(kalem, "cbc:Description")),
            "not": " ".join(n.text for n in s.findall("cbc:Note", NS) if n.text),
            "aciklama": aciklama,
            "satici_kodu": _metin(s, "cac:Item/cac:SellersItemIdentification/cbc:ID"),
            "miktar": _sayi(s, "cbc:InvoicedQuantity"),
            "birim": BIRIMLER.get(birim_kodu, birim_kodu),
            "birim_fiyat": birim_fiyat,
            "iskonto": _iskonto(s),
            "satir_tutari": tutar,
            "kdv_orani": _kdv_orani(s),
            "kdv_tutari": _kdv_toplami(s) if _kdv_toplami(s) is not None else _vergi_toplami(s),   # yalnız KDV (ÖİV hariç)
            "tl_birim_fiyat": _carp(birim_fiyat, kur),
            "tl_satir_tutari": _carp(tutar, kur),
        })

    # Gider tutarı = vergiler dahil tutar - KDV. Böylece ÖİV, ÖTV gibi
    # indirilemeyen vergiler gidere dahil olur, fatura altı iskontolar düşülür.
    # (Önceki Excel gider analizleriyle aynı yöntem.)
    kdv_dahil = _tutar(toplamlar, "cbc:TaxInclusiveAmount", "vergiler dahil tutar")
    kdv = _kdv_toplami(f)
    vergi = _vergi_toplami(f)
    if kdv is None and vergi is None:
        # belge düzeyinde vergi toplamı hiç yazılmamış: KDV kalemlerdeki 0015 tutarlarından toplanır
        kalem_kdv = [s["kdv_tutari"] for s, el in zip(satirlar, f.findall("cac:InvoiceLine", NS)) if _kdv_toplami(el) is not None]
        if kalem_kdv:
            kdv = round(sum(kalem_kdv), 2)
    if kdv_dahil is not None and kdv is None and (vergi or 0.0) > 0 and kdv_haric is not None:
        # Vergi var ama hangisinin KDV olduğu yazılmamış (vergi kodu 0015 yok): vergiler dahil tutar gider yazılırsa KDV de
        # gidere girerdi; vergiler hariç tutar esas alınır (inceleme 28.11.2026)
        gider = kdv_haric
    elif kdv_dahil is not None:
        gider = kdv_dahil - (kdv or 0.0)
    else:
        gider = kdv_haric
    if gider is None:
        raise ValueError("Faturada toplam tutar bulunamadı (vergiler hariç / dahil tutar yok); dosya yüklenmedi.")
    tip = (_metin(f, "cbc:InvoiceTypeCode") or "").upper()
    isaret = -1.0 if iade_mi(tip) else 1.0
    gider = round(gider * isaret, 2)

    kalem_var = bool(satirlar)
    if not satirlar:
        # Kalemsiz fatura (yalnız toplamları var): gideri taşıyan tek bir satır eklenir; yoksa fatura toplamı ile grup / kalem
        # analizlerinin toplamı tutmaz (inceleme 28.11.2026)
        tutar0 = kdv_haric if kdv_haric is not None else gider * isaret
        satirlar.append({
            "sira": 1, "mal_adi": "(kalem yok)", "ham_ad": None, "ham_aciklama": None, "not": "", "aciklama": None,
            "satici_kodu": None, "miktar": None, "birim": None, "birim_fiyat": None, "iskonto": 0.0, "satir_tutari": tutar0,
            "kdv_orani": None, "kdv_tutari": kdv, "tl_birim_fiyat": None, "tl_satir_tutari": _carp(tutar0, kur),
        })

    # Satır tutarları her zaman fatura matrahını vermez: bazı satıcılar satırı
    # KDV dahil ya da iskonto öncesi yazar. Analizler tutsun diye her satıra,
    # faturanın gider tutarından payına düşen "net tutar" hesaplanır.
    # İade faturalarında tutar eksi yazılır, ilgili alışı netler.
    tutarlar = [s["satir_tutari"] or 0 for s in satirlar]
    satir_toplami = sum(tutarlar)
    hedef = gider
    # Artı ve eksi tutarlı kalemler bir aradaysa (ör. iskonto ayrı kalem) toplam sıfıra yaklaşabilir; gider böyle bir toplama
    # oranlanırsa kalemlere anlamsız büyüklükte artı / eksi tutarlar düşer. Oran makul değilse (0,5 – 2 dışı) dağıtım kalemlerin
    # mutlak tutarlarına göre yapılır; oran makulse kalemler kendi işaretleriyle kalır (iskonto kalemi eksi görünür).
    karisik = any(t > 0 for t in tutarlar) and any(t < 0 for t in tutarlar)
    mutlak_toplam = sum(abs(t) for t in tutarlar)
    oran = (hedef * isaret / satir_toplami) if abs(satir_toplami) > 0.005 else None
    mutlak = karisik and (oran is None or not 0.5 <= oran <= 2.0) and mutlak_toplam > 0.005
    for s in satirlar:
        if mutlak:
            net = abs(s["satir_tutari"] or 0) * hedef / mutlak_toplam
        elif abs(satir_toplami) > 0.005:
            net = (s["satir_tutari"] or 0) * hedef / satir_toplami
        else:
            net = hedef / len(satirlar)
        s["net_tutar"] = round(net, 2)
    # Yuvarlama artığı en büyük satıra eklenir; satırların toplamı fatura tutarını
    # kuruşu kuruşuna verir.
    if satirlar:
        artik = round(hedef - sum(s["net_tutar"] for s in satirlar), 2)
        if artik:
            buyuk = max(satirlar, key=lambda s: abs(s["net_tutar"]))
            buyuk["net_tutar"] = round(buyuk["net_tutar"] + artik, 2)
    for s in satirlar:
        s["tl_net_tutar"] = _carp(s["net_tutar"], kur)
    if kur not in (None, 1.0) and satirlar and gider is not None:
        artik = round(_carp(gider, kur) - sum(s["tl_net_tutar"] for s in satirlar), 2)
        if artik:
            buyuk = max(satirlar, key=lambda s: abs(s["tl_net_tutar"]))
            buyuk["tl_net_tutar"] = round(buyuk["tl_net_tutar"] + artik, 2)

    notlar = " ".join(n.text for n in f.findall("cbc:Note", NS) if n.text)
    # İade faturasının dayandığı (iade edilen) fatura: GİB iade faturasında BillingReference zorunludur; yoksa notta geçen
    # fatura numarası (3 harf/rakam + yıl + 9 rakam). Yalnız bilgi amaçlı eşleştirmede kullanılır (istek, 24.11.2026).
    iade_ref = (_metin(f, "cac:BillingReference/cac:InvoiceDocumentReference/cbc:ID") or "").strip().upper() or None
    if not iade_ref and iade_mi(tip):
        m_ = re.search(r"\b([A-Z0-9]{3}20\d{2}\d{9})\b", notlar.upper())
        iade_ref = m_.group(1) if m_ else None
    # Faturanın kapsadığı irsaliyeler (DespatchDocumentReference; aylık faturada onlarca olabilir) – yemekhane irsaliye ↔ fatura eşleşmesi (06.12.2026)
    irsaliye_nolar = ",".join(dict.fromkeys(
        (e.text or "").strip().upper()[:40] for e in f.findall("cac:DespatchDocumentReference/cbc:ID", NS) if (e.text or "").strip()))[:6000] or None
    alici_parti = f.find("cac:AccountingCustomerParty/cac:Party", NS)

    iletisim = _satici_iletisim(f)
    mal_hizmet = _tutar(toplamlar, "cbc:LineExtensionAmount", "mal / hizmet toplamı")
    iskonto_top = _tutar(toplamlar, "cbc:AllowanceTotalAmount", "toplam iskonto")
    artirim_top = _tutar(toplamlar, "cbc:ChargeTotalAmount", "toplam artırım")
    uyumsuz = _tutar_denetimi(
        satir_toplami, kalem_var, sum(s["iskonto"] or 0.0 for s in satirlar), iskonto_top,
        artirim_top if artirim_top is not None else _artirim(f), _iskonto(f), kdv_haric, vergi, _stopaj_haric_vergi(f), kdv, kdv_dahil)
    return {
        "uuid": uuid,
        "fatura_no": fatura_no,
        "tarih": tarih,
        "tip": tip or None,
        "senaryo": _metin(f, "cbc:ProfileID"),
        "para_birimi": para,
        "kur": kur,
        "satici_vkn": satici_vkn,
        "satici_unvan": satici,
        "alici_vkn": alici_vkn,
        "alici_unvan": alici,
        # Satış faturası tanıma ve şube ayrımı için (satış faturalarında kişisel veri saklanmaz)
        "alici_turu": _kimlik_turu(f, "AccountingCustomerParty"),
        "notlar": notlar,
        "satici_adres": _adres_metni(f.find("cac:AccountingSupplierParty/cac:Party/cac:PostalAddress", NS)),
        # Şube ayrımı için (28.11.2026; sube.py): adresin cadde / mahalle / ilçe bölümleri. Yalnız KURUMUN tarafı kullanılır (alışta
        # alıcı + teslimat, satışta satıcı); karşı tarafın adresi saklanmaz.
        "alici_adres_p": _adres_parcalari(alici_parti.find("cac:PostalAddress", NS)) if alici_parti is not None else None,
        "teslim_adres_p": _adres_parcalari(f.find("cac:Delivery/cac:DeliveryAddress", NS))
        or _adres_parcalari(f.find("cac:Delivery/cac:DeliveryParty/cac:PostalAddress", NS)),
        "satici_adres_p": _adres_parcalari(f.find("cac:AccountingSupplierParty/cac:Party/cac:PostalAddress", NS)),
        # Alıcı tarafının e-postaları (alıcı, BuyerCustomerParty, teslimat): yalnız şube aramasında kullanılır, saklanmaz
        "alici_epostalari": _alici_epostalari(f),
        # Satıcının cari kartı için (28.11.2026): yalnız boş kart alanlarına yazılır
        "satici_vergi_dairesi": iletisim[0],
        "satici_telefon": iletisim[1],
        "satici_eposta": iletisim[2],
        "satici_iban": iletisim[3],
        "mal_hizmet_toplam": mal_hizmet,
        "iskonto": iskonto_top,
        "kdv_haric": kdv_haric,
        "kdv": kdv,
        "vergi": vergi,
        # Tutarları kendi içinde tutmayan fatura yine yüklenir; yükleme sonucunda “Tutarları tutmayan faturalar” listesinde gösterilir
        "uyumsuz": uyumsuz,
        # TL; iade faturasında eksi. Dövizli faturada kur yazmıyorsa belge para birimindedir; kurlar.faturalara_uygula
        # TCMB kuruyla birlikte TL'ye çevirir (tevkifat da aynı)
        "oiv": round(_oiv_toplami(f) * isaret * (kur or 1.0), 2),
        "vade": _vade(f),
        "tevkifat": round(_tevkifat(f)[0] * isaret * (kur or 1.0), 2),  # tevkif edilen KDV, TL; iade faturasında eksi
        "tevkifat_oran": _tevkifat(f)[1],
        "tevkifat_kod": _tevkifat(f)[2],
        "istisna_kod": _istisna(f),
        "iade_ref": iade_ref,
        "irsaliye_nolar": irsaliye_nolar,
        "kdv_dahil": kdv_dahil,
        "odenecek": _tutar(toplamlar, "cbc:PayableAmount", "ödenecek tutar"),
        "gider": gider,
        "tl_gider": _carp(gider, kur),
        "tl_kdv_haric": _carp(kdv_haric, kur),
        "imzali": f.find(f".//{IMZA}") is not None,     # yalnız "imza bölümü var mı"; imza DOĞRULANMAZ
        "dosya_adi": dosya_adi,
        "satirlar": satirlar,
    }


def _kok_oku(veri):
    """XML kökü. Önce katı kurallarla okunur; okunamazsa onarıcı kiple denenir ve yalnız yapıyı bozmayan hatalar
    (tek tek geçersiz harf, tanımsız varlık, kaçışsız & işareti) hoş görülür. Yarıda kesilmiş / etiketi bozuk dosyada
    onarıcı kip eksik bir ağaç verir (kalemlerin bir kısmı kaybolur): böyle dosya yüklenmez, “bozuk / eksik” denir."""
    if not veri or not veri.strip():
        raise ValueError("Dosya boş.")
    try:
        return etree.fromstring(veri, parser=_parser(False))
    except etree.XMLSyntaxError:
        pass
    onarici = _parser(True)
    try:
        kok = etree.fromstring(veri, parser=onarici)
    except etree.XMLSyntaxError:
        raise ValueError("XML okunamadı (dosya bozuk ya da tanınmayan bir biçimde).") from None
    if kok is None:
        raise ValueError("XML okunamadı (dosya XML değil ya da bozuk).")
    for hata in onarici.error_log:
        if hata.type in _HOS_GORULEN or (hata.type == 68 and "EntityRef" in (hata.message or "")):
            continue
        raise ValueError(BOZUK_DOSYA)
    return kok


_PARSER = _parser(True)      # eski ad (başka modüller için); yeni kod _kok_oku kullanır


def xml_ayristir(veri, dosya_adi):
    """Bir XML içeriğindeki faturaları döndürür: kök faturaysa yalnız o; zarf ise içindeki faturalar. Bir faturanın İÇİNDE
    (ör. ekinde) geçen başka bir fatura öğesi ayrı fatura sayılmaz (inceleme 28.11.2026: ekteki öğeden hayali fatura çıkıyordu)."""
    kok = _kok_oku(veri)
    etiket = "{%s}Invoice" % INV_NS
    if kok.tag == etiket:
        faturalar = [kok]
    else:
        faturalar = [f for f in kok.iter(etiket) if not any(u.tag == etiket for u in f.iterancestors())]
    if not faturalar:
        raise FaturaDegil()
    return [_fatura_coz(f, dosya_adi) for f in faturalar]


SIFRELI_ZIP = "Şifreli ZIP: dosya parolayla korunuyor, okunamadı. Parolasız ZIP ya da XML dosyalarını yükleyin."
BOZUK_UYE = "ZIP içindeki dosya bozuk; okunamadı."
# ZIP üyesi okunurken beklenen hatalar: şifreli üye (RuntimeError), bozuk sıkıştırma (zlib.error), sağlama toplamı tutmayan /
# yarım üye (BadZipFile, EOFError), desteklenmeyen sıkıştırma yöntemi (NotImplementedError), okuma hatası (OSError)
_UYE_HATALARI = (RuntimeError, zlib.error, zipfile.BadZipFile, OSError, NotImplementedError, EOFError, MemoryError)


def _hata(ad, ileti):
    return {"ad": ad, "faturalar": [], "hata": ileti, "fatura_degil": False}


# Okunan dosya uzantıları (tek kaynak; onay 14.12.2026): bazı entegratörler UBL-TR faturayı ".ubl" uzantısıyla verir,
# içerik aynıdır. Büyük / küçük harf duyarsız (okunur_dosya_mi). Fatura, e-Arşiv, e-İrsaliye ve klasör / ZIP taraması bunları kullanır.
FATURA_UZANTILARI = (".xml", ".ubl")
OKUNAN_UZANTILAR = FATURA_UZANTILARI + (".zip",)
YUKLEME_TURLERI = [u[1:] for u in OKUNAN_UZANTILAR]          # st.file_uploader(type=…)
SECICI_FILTRE = "e-Fatura dosyaları (*.xml; *.ubl; *.zip)|*.xml;*.ubl;*.zip|Tüm dosyalar (*.*)|*.*"


def okunur_dosya_mi(ad):
    """Dosya adı fatura okuyucunun aldığı bir uzantıyla mı bitiyor (.xml / .ubl / .zip; büyük / küçük harf duyarsız)."""
    return str(ad).lower().endswith(OKUNAN_UZANTILAR)


def _yarim_zip_uyeleri(veri):
    """Dizini okunamayan (yarıda kesilmiş) ZIP'in baştan itibaren sağlam kalan üyeleri: (ad, içerik ya da None, hata ya da None).
    Üye başlıkları (PK\\x03\\x04) sırayla okunur; yalnız sıkıştırmasız ve 'deflate' üyeler açılır, sağlama toplamı denetlenir."""
    yer = 0
    while True:
        yer = veri.find(b"PK\x03\x04", yer)
        if yer < 0 or yer + 30 > len(veri):
            return
        _, _, bayrak, yontem, _, _, crc, sikisik, acik, ad_boy, ek_boy = struct.unpack("<IHHHHHIIIHH", veri[yer:yer + 30])
        ad_bayt = veri[yer + 30:yer + 30 + ad_boy]
        ad = ad_bayt.decode("utf-8" if bayrak & 0x800 else "cp437", "replace")
        bas = yer + 30 + ad_boy + ek_boy
        yer = bas
        if not ad or ad.endswith("/"):
            continue
        if not okunur_dosya_mi(ad):
            yer = bas + (sikisik if not bayrak & 8 else 0)
            continue
        if bayrak & 1:
            yield ad, None, SIFRELI_ZIP
            continue
        if acik > ZIP_UYE_SINIRI:
            yield ad, None, "Dosya çok büyük (200 MB sınırı); okunmadı"
            yer = bas + sikisik
            continue
        try:
            if yontem == 8:
                coz = zlib.decompressobj(-15)
                govde = veri[bas:bas + sikisik] if (sikisik and not bayrak & 8) else veri[bas:]
                icerik = coz.decompress(govde, ZIP_UYE_SINIRI + 1)
                if not coz.eof or len(icerik) > ZIP_UYE_SINIRI:
                    raise zipfile.BadZipFile("yarım üye")
                yer = bas + len(govde) - len(coz.unused_data)
            elif yontem == 0 and not bayrak & 8:
                if bas + sikisik > len(veri):
                    raise zipfile.BadZipFile("yarım üye")
                icerik = veri[bas:bas + sikisik]
                yer = bas + sikisik
            else:
                raise NotImplementedError
            if not bayrak & 8 and zlib.crc32(icerik) != crc:
                raise zipfile.BadZipFile("sağlama toplamı tutmuyor")
        except _UYE_HATALARI:
            yield ad, None, BOZUK_UYE
            continue
        yield ad, icerik, None


def dosyadan_oku(ad, veri, _derinlik=0, _durum=None):
    """XML (.xml / .ubl) ya da ZIP içeriğini okur.

    Her kaynak dosya için bir sözlük üretir:
      {"ad": ..., "faturalar": [...], "hata": None | str, "fatura_degil": bool}
    Bozuk, yarım ya da şifreli ZIP ve bozuk üye aktarımı DURDURMAZ: her biri kendi satırında hata olarak bildirilir, okunabilen
    üyeler yüklenir (inceleme 28.11.2026)."""
    if veri[:2] == b"PK":  # ZIP imzası
        _durum = {} if _durum is None else _durum
        if _derinlik > 3:
            # sınama 14.12.2026: 6 kat × 16 iç ZIP 65.536 hata satırı üretiyordu – aynı yüklemede tek ileti
            if not _durum.get("derin"):
                yield _hata(ad, "İç içe ZIP çok derin (en çok 3 kat); bu ve daha derindeki ZIP'ler okunmadı")
            _durum["derin"] = _durum.get("derin", 0) + 1
            return
        try:
            z = zipfile.ZipFile(io.BytesIO(veri))
            uyeler = z.infolist()
        except _UYE_HATALARI + (ValueError,):
            # dizin okunamıyor (dosya yarıda kesilmiş): baştaki sağlam üyeler yine yüklenir
            okunan = 0
            for uye_adi, icerik, hata in _yarim_zip_uyeleri(veri):
                if hata:
                    yield _hata(f"{ad} › {uye_adi}", hata)
                    continue
                okunan += 1
                yield from dosyadan_oku(f"{ad} › {uye_adi}", icerik, _derinlik + 1, _durum)
            yield _hata(ad, "ZIP dosyası bozuk / eksik (yarıda kesilmiş olabilir)"
                        + (f"; okunabilen {okunan} dosya yüklendi, kalanı okunamadı." if okunan else "; hiçbir dosya okunamadı."))
            return
        with z:
            if sum(u.file_size for u in uyeler) > ZIP_TOPLAM_SINIRI:
                yield _hata(ad, "ZIP açıldığında çok büyük (4 GB sınırı); okunmadı")
                return
            for uye in uyeler:
                if uye.is_dir():
                    continue
                if not okunur_dosya_mi(uye.filename):
                    continue
                uye_adi = f"{ad} › {uye.filename}"
                if uye.file_size > ZIP_UYE_SINIRI:
                    yield _hata(uye_adi, "Dosya çok büyük (200 MB sınırı); okunmadı")
                    continue
                try:
                    icerik = z.read(uye)
                except _UYE_HATALARI:
                    yield _hata(uye_adi, SIFRELI_ZIP if uye.flag_bits & 1 else BOZUK_UYE)
                    continue
                yield from dosyadan_oku(uye_adi, icerik, _derinlik + 1, _durum)
        return

    if len(veri) > XML_SINIRI:
        yield _hata(ad, "XML dosyası çok büyük (100 MB sınırı); okunmadı")
        return
    try:
        faturalar = xml_ayristir(veri, ad)
        yield {"ad": ad, "faturalar": faturalar, "hata": None, "fatura_degil": False}
    except FaturaDegil:
        yield {"ad": ad, "faturalar": [], "hata": None, "fatura_degil": True}
    except ValueError as e:  # tek bozuk dosya tüm aktarımı durdurmasın; ileti Türkçe (bu modülün kendi iletileri)
        yield _hata(ad, str(e))
    except Exception as e:  # beklenmeyen içerik
        yield _hata(ad, f"Dosya okunamadı (beklenmeyen içerik: {type(e).__name__}).")
