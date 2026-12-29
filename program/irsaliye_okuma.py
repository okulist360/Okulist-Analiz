# Tüm hakları Dijital Eğitim'e aittir.
import re
from decimal import Decimal, InvalidOperation

BIRIM_SOZ = {"KG": "kg", "KGM": "kg", "KILO": "kg", "GR": "gr", "GRAM": "gr", "LT": "lt", "LITRE": "lt", "ADET": "adet", "ADEL": "adet",
             "AD": "adet"}
_ONDALIK = re.compile(r"^\d{1,3}(?:\.\d{3})*,\d{2}$|^\d+[.,]\d{2}$")
_HARF = re.compile(r"[A-Za-zÇĞİÖŞÜçğıöşüÍÎ]")
_IRSALIYE_NO = re.compile(r"\b([A-Z0-9]{3}20\d{2}\d{9})\b")
BENZERLIK = 0.82


def _sayi(t):
    t = t.strip()
    if not _ONDALIK.match(t):
        return None
    if "," in t:
        t = t.replace(".", "").replace(",", ".")
    try:
        return Decimal(t)
    except InvalidOperation:
        return None


def _tr_buyuk(s):
    return s.replace("i", "İ").replace("ı", "I").upper().replace("Í", "İ").replace("Î", "İ")


def _ad_parcasi(tokens):
    ad = []
    for i, t in enumerate(tokens):
        sonraki = _tr_buyuk(tokens[i + 1]) if i + 1 < len(tokens) else ""
        if len(_HARF.findall(t)) >= 2 and not _sayi(t):
            ad.append(t)
        elif re.fullmatch(r"\d+(-\d+)?", t) and sonraki in ("GR", "KG", "ML", "LT", "G", "CL") and ad:
            ad.append(t)
        else:
            break
    return ad


def satir_coz(metin):
    tokens = metin.split()
    while tokens and len(tokens[0]) <= 2 and not tokens[0].isdigit():
        tokens.pop(0)
    if not tokens:
        return None
    if re.fullmatch(r"\d{1,2}", tokens[0]) and len(tokens) >= 4:
        ad = _ad_parcasi(tokens[1:])
        k, m = _sayi(tokens[-2]), _sayi(tokens[-1])
        if ad and len("".join(ad)) >= 3:
            sonuc = {"ad": " ".join(ad), "miktar": None, "birim": None, "ham": metin}
            if k is not None and m is not None:
                adet = tokens[-3] if len(tokens) >= 3 + len(ad) else None
                if k == m and k > 0:
                    sonuc.update(miktar=m, birim="kg")
                elif k == m == 0 and adet and re.fullmatch(r"\d{1,4}", adet) and int(adet) > 0:
                    sonuc.update(miktar=Decimal(adet), birim="adet")
                return sonuc
            if m is not None:
                return sonuc
    for i in range(1, len(tokens) - 1):
        b = BIRIM_SOZ.get(_tr_buyuk(tokens[i]).strip(".:"))
        if b and re.fullmatch(r"\d+(?:[.,]\d+)?", tokens[i - 1]) and any(_sayi(x) for x in tokens[i + 1:i + 3]):
            bas = 1 if re.fullmatch(r"\d{1,2}", tokens[0]) and i - 1 > 1 else 0
            ad = [t for t in tokens[bas:i - 1] if len(_HARF.findall(t)) >= 2 or re.fullmatch(r"\d+([.,]\d+)?", t)]
            if len("".join(ad)) < 3:
                return None
            try:
                q = Decimal(tokens[i - 1].replace(",", "."))
            except InvalidOperation:
                return None
            sayilar = [x for x in (_sayi(t) for t in tokens[i + 1:]) if x is not None]
            saglam = bool(sayilar) and q > 0 and any(abs(q * sayilar[0] - d) <= Decimal("0.05") for d in sayilar[1:])
            return {"ad": " ".join(ad), "miktar": q if saglam else None, "birim": b if saglam else None, "ham": metin}
    return None


def metinden_coz(satirlar):
    import belge_okuma as bo
    urun, no, tarih = [], None, None
    for s in satirlar:
        r = satir_coz(s)
        if r:
            urun.append(r)
        if not no:
            m = _IRSALIYE_NO.search(s.replace(" ", ""))
            no = m.group(1) if m else None
        if not tarih and re.search(r"irsal|sevk", s, re.I):
            try:
                tarih = bo._tarih_coz(s)
            except Exception:
                tarih = None
    return urun, no, (tarih.isoformat() if hasattr(tarih, "isoformat") else tarih)


def _parcalar(img):
    W, H = img.size
    tek = [img]
    iki = [img.crop((0, 0, W, H // 2)), img.crop((0, H // 2, W, H))] if H > W else [img.crop((0, 0, W // 2, H)), img.crop((W // 2, 0, W, H))]
    return tek, iki


def _oku_parca(img, okuyucu):
    en = ([], None, None)
    for aci in (0, 90, 270):
        r = metinden_coz(okuyucu(img.rotate(aci, expand=True)))
        if len(r[0]) > len(en[0]):
            en = r
    return en


def oku(veri, okuyucu=None):
    import belge_okuma as bo
    if okuyucu is None:
        import onnx_okuyucu as oo
        if not oo.kullanilabilir():
            return {"satirlar": [], "irsaliye_no": None, "tarih": None}
        okuyucu = oo.metin_satirlari
    img = bo._resim_ac(veri)
    tek, iki = _parcalar(img)
    secim = None
    for grup in (tek, iki):
        rs = [_oku_parca(p, okuyucu) for p in grup]
        top = sum(len(r[0]) for r in rs)
        if secim is None or top > secim[0]:
            secim = (top, rs)
    satirlar, no, tarih = [], None, None
    for u, n, t in secim[1]:
        satirlar += u
        no, tarih = no or n, tarih or t
    return {"satirlar": satirlar, "irsaliye_no": no, "tarih": tarih}


def karta_bagla(satirlar, kartlar, hatirlanan=None):
    import difflib
    import irsaliye_parser as ip
    sade = [(i, ip.sade_ad(a), b) for i, a, b in kartlar]
    birim = {i: b for i, _, b in kartlar}
    for s in satirlar:
        mid = (hatirlanan or {}).get(ip.sade_ad(s["ad"]))
        if mid is None:
            a = ip.sade_ad(s["ad"])
            puan = sorted(((difflib.SequenceMatcher(None, a, x).ratio(), i) for i, x, _ in sade if x), reverse=True)
            if puan and puan[0][0] >= BENZERLIK and (len(puan) == 1 or puan[0][0] - puan[1][0] >= 0.08):
                mid = puan[0][1]
        s["malzeme_id"] = mid
        q, b, kb = s.get("miktar"), s.get("birim"), birim.get(mid)
        if q is None or mid is None:
            s["kart_miktar"] = None
        elif b == kb:
            s["kart_miktar"] = q
        elif b == "gr" and kb == "kg":
            s["kart_miktar"] = q / 1000
        else:
            s["kart_miktar"] = None
    return satirlar
