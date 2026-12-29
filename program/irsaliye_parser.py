# Tüm hakları Dijital Eğitim'e aittir.
import re
import unicodedata
from decimal import Decimal, InvalidOperation

import fatura_parser as fp

IRS_NS = "urn:oasis:names:specification:ubl:schema:xsd:DespatchAdvice-2"
NS = fp.NS
BINDE = 1000
MIKTAR_SINIRI = 1_000_000
FIYAT_SINIRI = 10_000_000
FIYAT_BIRIMI = 100000

ADET_KODLARI = ("C62", "NIU", "EA", "H87")
_BIRIM = {
    "KGM": ("kg", Decimal("1")), "GRM": ("kg", Decimal("0.001")), "TNE": ("kg", Decimal("1000")),
    "LTR": ("lt", Decimal("1")), "MLT": ("lt", Decimal("0.001")),
    **{k: ("adet", Decimal("1")) for k in ADET_KODLARI},
    "DZN": ("adet", Decimal("12")),
}
KART_BIRIMLERI = ("kg", "lt", "adet")
_ON_BIR = re.compile(r"(?<!\d)\d{11}(?!\d)")
_TELEFON = re.compile(r"(?<!\d)(?:\+?90|0)?[\s.()-]*5\d{2}[\s.()-]*\d{3}[\s.()-]*\d{2}[\s.()-]*\d{2}(?!\d)")


class IrsaliyeDegil(Exception):
    pass


def birim_bilgisi(kod):
    kod = (kod or "").strip().upper()
    ad = fp.BIRIMLER.get(kod) or (f"birim {kod}" if kod else "birim yok")
    kart, carpan = _BIRIM.get(kod, (None, None))
    return ad, kart, carpan


def binde(deger):
    try:
        d = deger if isinstance(deger, Decimal) else Decimal(str(deger).strip().replace(",", "."))
    except (InvalidOperation, AttributeError):
        raise ValueError(f"Miktar okunamadı: {str(deger)[:30]}") from None
    if not d.is_finite():
        raise ValueError("Miktar okunamadı.")
    return int((d * BINDE).to_integral_value(rounding="ROUND_HALF_UP"))


def sade_ad(ad):
    s = unicodedata.normalize("NFC", str(ad or "")).replace("İ", "i").replace("I", "ı").casefold()
    s = re.sub(r"^\s*\d{1,6}\s*[-–.)]\s+", "", s)
    return " ".join(s.split())[:200]


def benzer_anahtar(ad):
    return sade_ad(ad).replace("ı", "i")


_SAYI = r"(\d+(?:[.,]\d+)?)"
_SON = r"(?=[x×*]\s*\d|[^a-zçğıöşü]|$)"
_AGIRLIK = re.compile(_SAYI + r"\s*(kilo|kg|gr|g|litre|lt|l|ml|cc)" + _SON, re.I)
_ICI = (re.compile(r"[x×*]\s*(\d{1,4})\b", re.I),
        re.compile(r"\b(\d{1,4})\s*['’]?\s*(?:l[iıuü]|lik|lık|luk|lük)\b", re.I),
        re.compile(r"\b(\d{1,4})\s*(?:adet|ad\.?|pk|paket)\b", re.I))
_ONCE_ICI = re.compile(r"\b(\d{1,4})\s*[x×*]\s*" + _SAYI + r"\s*(kilo|kg|gr|g|litre|lt|l|ml|cc)" + _SON, re.I)


def _adi_coz(ad):
    s = str(ad or "").replace("İ", "i").replace("I", "ı")
    ici = None
    m = _ONCE_ICI.search(s)
    if m:
        ici = int(m.group(1))
        sayi, birim = m.group(2), m.group(3)
    else:
        a = _AGIRLIK.search(s)
        sayi, birim = (a.group(1), a.group(2)) if a else (None, None)
        kalan = s if not a else s[:a.start()] + " " + s[a.end():]
        for kalip in _ICI:
            b = kalip.search(kalan)
            if b and int(b.group(1)) > 0:
                ici = int(b.group(1))
                break
    if sayi is None:
        return None, None, ici
    d = Decimal(sayi.replace(",", "."))
    birim = birim.casefold()
    if birim in ("kg", "kilo"):
        return "kg", d, ici
    if birim in ("gr", "g"):
        return "kg", d / 1000, ici
    if birim in ("lt", "l", "litre"):
        return "lt", d, ici
    return "lt", d / 1000, ici


def carpan_onerisi(ad, birim_kodu, kart_birimi):
    _, kart, carpan = birim_bilgisi(birim_kodu)
    if kart == kart_birimi:
        return carpan
    tur, parca, ici = _adi_coz(ad)
    adet_mi = kart == "adet"
    if kart_birimi == "adet":
        if kart is None and ici:
            return Decimal(ici)
        return None
    if kart_birimi in ("kg", "lt"):
        if tur != kart_birimi or parca is None or parca <= 0:
            return None
        if adet_mi:
            return parca
        if kart is None:
            return parca * (ici or 1)
    return None


def _taraf(kok, etiket):
    p = kok.find(f"cac:{etiket}/cac:Party", NS)
    if p is None:
        return None, None
    vkn = None
    for kimlik in p.iterfind("cac:PartyIdentification/cbc:ID", NS):
        if (kimlik.get("schemeID") or "").upper() in ("VKN", "TCKN") and kimlik.text:
            vkn = kimlik.text.strip()
            break
    unvan = fp._temiz(fp._metin(p, "cac:PartyName/cbc:Name"))
    if not unvan:
        ad, soyad = fp._temiz(fp._metin(p, "cac:Person/cbc:FirstName")), fp._temiz(fp._metin(p, "cac:Person/cbc:FamilyName"))
        unvan = " ".join(x for x in (ad, soyad) if x) or None
    return vkn, unvan


def metni_arindir(metin):
    s = _ON_BIR.sub(" ", str(metin or ""))
    s = _TELEFON.sub(" ", s)
    return " ".join(s.split())


def _adres(el):
    if el is None:
        return ""
    return " ".join(fp._temiz(c.text) or "" for c in el if c.text and c.tag.rsplit("}", 1)[-1] in
                    ("StreetName", "BuildingName", "BuildingNumber", "CitySubdivisionName", "CityName", "District", "Region", "Room"))


def _fiyat(satir):
    for el in satir.iterfind(".//cac:Price/cbc:PriceAmount", NS):
        if not el.text:
            continue
        para = (el.get("currencyID") or "TRY").upper()
        if para not in fp.TL_KODLARI:
            return None
        try:
            f = fp._tutar_coz(el.text, "birim fiyat")
        except ValueError:
            return None
        if f > FIYAT_SINIRI:
            raise ValueError("İrsaliyede birim fiyat akıl dışı büyük; dosya yüklenmedi.")
        return int(round(f * FIYAT_BIRIMI)) if f > 0 else None
    return None


def _satici_kodu(kalem):
    for yol in ("cac:SellersItemIdentification/cbc:ID", "cac:ManufacturersItemIdentification/cbc:ID", "cac:BuyersItemIdentification/cbc:ID"):
        k = fp._temiz(fp._metin(kalem, yol))
        if k:
            return k[:60]
    return None


def _irsaliye_coz(kok, dosya_adi):
    no = fp._temiz(fp._metin(kok, "cbc:ID"))
    tarih = (fp._metin(kok, "cbc:IssueDate") or "")[:10]
    if not no:
        raise ValueError("İrsaliye numarası okunamadı; dosya yüklenmedi.")
    if not fp.tarih_gecerli(tarih):
        raise ValueError(f"İrsaliye tarihi geçersiz ({tarih or 'boş'}); dosya yüklenmedi.")
    satici_vkn, satici = _taraf(kok, "DespatchSupplierParty")
    alici_vkn, alici = _taraf(kok, "DeliveryCustomerParty")
    if not satici_vkn:
        raise ValueError("İrsaliyede gönderenin vergi numarası yok; dosya yüklenmedi.")
    fatura_no = None
    for ek in kok.iterfind("cac:AdditionalDocumentReference", NS):
        tur = " ".join(fp._temiz(fp._metin(ek, "cbc:" + a)) or "" for a in ("DocumentType", "DocumentTypeCode", "DocumentDescription"))
        if "fatura" in tur.replace("İ", "i").casefold() or "invoice" in tur.casefold():
            fatura_no = fp._temiz(fp._metin(ek, "cbc:ID"))
            break
    satirlar = []
    for n, s in enumerate(kok.iterfind("cac:DespatchLine", NS), 1):
        kalem = s.find("cac:Item", NS)
        ad, _ = fp._mal_adi(s)
        mik = s.find("cbc:DeliveredQuantity", NS)
        if mik is None or not (mik.text or "").strip():
            raise ValueError(f"İrsaliyenin {n}. satırında miktar yok; dosya yüklenmedi.")
        try:
            miktar = binde(fp._tutar_coz(mik.text, "miktar"))
        except (ValueError, OverflowError):
            raise ValueError(f"İrsaliyenin {n}. satırında miktar okunamadı (“{(mik.text or '')[:20]}”); dosya yüklenmedi.") from None
        if miktar < 0:
            raise ValueError(f"İrsaliyenin {n}. satırında miktar eksi (“{(mik.text or '')[:20]}”); dosya yüklenmedi. İade ise tedarikçiden iade belgesi isteyin.")
        if miktar > MIKTAR_SINIRI * BINDE:
            raise ValueError(f"İrsaliyenin {n}. satırında miktar akıl dışı büyük (“{(mik.text or '')[:20]}”); dosya yüklenmedi.")
        satirlar.append({"sira": n, "ad": (ad or "(adsız)")[:200], "satici_kodu": _satici_kodu(kalem) if kalem is not None else None,
                         "miktar": miktar, "birim_kodu": (mik.get("unitCode") or "").strip().upper(), "fiyat": _fiyat(s)})
    if not satirlar:
        raise ValueError("İrsaliyede satır yok; dosya yüklenmedi.")
    notlar = [fp._temiz(n.text) or "" for n in kok.iterfind("cbc:Note", NS)]
    teslim = kok.find("cac:Shipment/cac:Delivery/cac:DeliveryAddress", NS)
    alici_adres = kok.find("cac:DeliveryCustomerParty/cac:Party/cac:PostalAddress", NS)
    return {
        "uuid": (fp._metin(kok, "cbc:UUID") or "").strip().lower() or None,
        "irsaliye_no": no[:40], "tarih": tarih,
        "profil": fp._temiz(fp._metin(kok, "cbc:ProfileID")), "tip": fp._temiz(fp._metin(kok, "cbc:DespatchAdviceTypeCode")),
        "satici_vkn": satici_vkn, "satici_unvan": satici, "alici_vkn": alici_vkn, "alici_unvan": alici,
        "siparis_no": fp._temiz(fp._metin(kok, "cac:OrderReference/cbc:ID")), "fatura_no": fatura_no,
        "satirlar": satirlar, "dosya": dosya_adi,
        "sube_metni": metni_arindir(" | ".join(x for x in [*notlar, alici or "", _adres(teslim), _adres(alici_adres)] if x))[:2000],
    }


def xml_ayristir(veri, dosya_adi=""):
    kok = fp._kok_oku(veri)
    etiket = "{%s}DespatchAdvice" % IRS_NS
    bulunan = [kok] if kok.tag == etiket else [i for i in kok.iter(etiket) if not any(u.tag == etiket for u in i.iterancestors())]
    if not bulunan:
        raise IrsaliyeDegil()
    return [_irsaliye_coz(i, dosya_adi) for i in bulunan]


def irsaliye_mi(veri):
    return b"DespatchAdvice" in veri


def dosyadan_oku(ad, veri, _derinlik=0, _durum=None):
    import io
    import zipfile
    if veri[:2] == b"PK":
        _durum = {} if _durum is None else _durum
        if _derinlik > 3:
            if not _durum.get("derin"):
                yield {"ad": ad, "irsaliyeler": [], "hata": "İç içe ZIP çok derin (en çok 3 kat); bu ve daha derindeki ZIP'ler okunmadı.",
                       "irsaliye_degil": False}
            _durum["derin"] = _durum.get("derin", 0) + 1
            return
        try:
            z = zipfile.ZipFile(io.BytesIO(veri))
            uyeler = z.infolist()
        except fp._UYE_HATALARI + (ValueError,):
            yield {"ad": ad, "irsaliyeler": [], "hata": "ZIP dosyası bozuk / eksik; okunamadı.", "irsaliye_degil": False}
            return
        with z:
            if sum(u.file_size for u in uyeler) > fp.ZIP_TOPLAM_SINIRI:
                yield {"ad": ad, "irsaliyeler": [], "hata": "ZIP açıldığında çok büyük (4 GB sınırı); okunmadı", "irsaliye_degil": False}
                return
            for uye in uyeler:
                if uye.is_dir() or not fp.okunur_dosya_mi(uye.filename):
                    continue
                uye_adi = f"{ad} › {uye.filename}"
                if uye.file_size > fp.ZIP_UYE_SINIRI:
                    yield {"ad": uye_adi, "irsaliyeler": [], "hata": "Dosya çok büyük (200 MB sınırı); okunmadı", "irsaliye_degil": False}
                    continue
                try:
                    icerik = z.read(uye)
                except fp._UYE_HATALARI:
                    yield {"ad": uye_adi, "irsaliyeler": [], "hata": fp.SIFRELI_ZIP if uye.flag_bits & 1 else fp.BOZUK_UYE, "irsaliye_degil": False}
                    continue
                yield from dosyadan_oku(uye_adi, icerik, _derinlik + 1, _durum)
        return
    if len(veri) > fp.XML_SINIRI:
        yield {"ad": ad, "irsaliyeler": [], "hata": "XML dosyası çok büyük (100 MB sınırı); okunmadı", "irsaliye_degil": False}
        return
    try:
        yield {"ad": ad, "irsaliyeler": xml_ayristir(veri, ad), "hata": None, "irsaliye_degil": False}
    except IrsaliyeDegil:
        yield {"ad": ad, "irsaliyeler": [], "hata": None, "irsaliye_degil": True}
    except ValueError as e:
        yield {"ad": ad, "irsaliyeler": [], "hata": str(e), "irsaliye_degil": False}
    except Exception as e:
        yield {"ad": ad, "irsaliyeler": [], "hata": f"Dosya okunamadı (beklenmeyen içerik: {type(e).__name__}).", "irsaliye_degil": False}
