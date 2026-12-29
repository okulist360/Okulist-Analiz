# Tüm hakları Dijital Eğitim'e aittir.
import base64
import html
import io
import json
import re
import zipfile
from datetime import date
from pathlib import Path

import kayit_sozlesme as ks
import kayit_vt as kv
import veritabani as vt

PUNTO = 12
SABLON = Path(__file__).parent / "sablon" / "sozlesme_metni.txt"
AY = ["Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık"]


def tr_tarih(s):
    s = str(s or "")[:10]
    return f"{s[8:10]}.{s[5:7]}.{s[0:4]}" if len(s) == 10 else s


def sira_adi(sira):
    try:
        sira = int(sira)
    except (TypeError, ValueError):
        return str(sira or "")
    return ("Peşinat" if sira == 0 else "Ayrılış bakiyesi" if sira == ks.AYRILIS_BAKIYESI_SIRA
            else "KDV oranı farkı" if sira == ks.KDV_FARKI_SIRA else "Kalan borç" if sira == ks.KALAN_BORC_SIRA else f"{sira}. taksit")


MEB_AMBLEMI = Path(__file__).parent / "sablon" / "meb_amblem.png"
LOGO_EN_BUYUK = 5 * 1024 * 1024


def _logo_klasoru():
    return vt.VERI_KLASORU / "logo"


def meb_amblemi():
    return MEB_AMBLEMI.read_bytes() if MEB_AMBLEMI.exists() else None


def kurum_logosu(sube_id=None, sirket_id=None):
    for ad in ([f"sube_{int(sube_id)}.png"] if sube_id else []) + ([f"sirket_{int(sirket_id)}.png"] if sirket_id else []):
        yol = _logo_klasoru() / ad
        if yol.exists():
            veri = yol.read_bytes()
            try:
                from PIL import Image
                Image.open(io.BytesIO(veri)).verify()
                return veri
            except Exception:
                continue
    return None


def logo_kaydet(con, k, veri, sirket_id, sube_id=None):
    kv.izin_iste(k, "yonetim_yaz")
    if not veri or len(veri) > LOGO_EN_BUYUK:
        raise ks.Hata("Logo dosyası boş ya da 5 MB'tan büyük.")
    from PIL import Image
    try:
        im = Image.open(io.BytesIO(veri)); im.load()
    except Exception:
        raise ks.Hata("Dosya resim olarak okunamadı. PNG ya da JPG biçiminde bir logo yükleyin.")
    im = im.convert("RGBA")
    from PIL import ImageChops
    if im.getchannel("A").getextrema()[0] < 255:
        kutu = im.getchannel("A").getbbox()
    else:
        fark = ImageChops.difference(im.convert("RGB"), Image.new("RGB", im.size, (255, 255, 255))).convert("L")
        kutu = fark.point(lambda v: 255 if v > 12 else 0).getbbox()
    if kutu:
        im = im.crop(kutu)
    im.thumbnail((700, 700), Image.LANCZOS)
    _logo_klasoru().mkdir(parents=True, exist_ok=True)
    ad = f"sube_{int(sube_id)}.png" if sube_id else f"sirket_{int(sirket_id)}.png"
    im.save(_logo_klasoru() / ad, optimize=True)
    kv.gunluk(con, k["ad"], "Logo yüklendi", f"şube #{sube_id}" if sube_id else f"şirket #{sirket_id}")
    con.commit()


def logo_sil(con, k, sirket_id, sube_id=None):
    kv.izin_iste(k, "yonetim_yaz")
    yol = _logo_klasoru() / (f"sube_{int(sube_id)}.png" if sube_id else f"sirket_{int(sirket_id)}.png")
    if yol.exists():
        yol.unlink()
        kv.gunluk(con, k["ad"], "Logo kaldırıldı", f"şube #{sube_id}" if sube_id else f"şirket #{sirket_id}")
        con.commit()


def _resim_boyutu(veri, en_cm, boy_cm):
    from PIL import Image
    w, h = Image.open(io.BytesIO(veri)).size
    oran = min(en_cm / w, boy_cm / h)
    return round(w * oran, 2), round(h * oran, 2)


def _belge_basligi(baslik, sube=None, sirket_id=None, alt=None):
    logo = kurum_logosu(sube["id"] if sube else None, sube["sirket_id"] if sube else sirket_id)
    if not logo:
        return [("h", baslik)] + ([("p", alt, {"c": True, "b": True})] if alt else [])
    return [("antet", logo, [baslik] + ([alt] if alt else []), None)]


def metin_yolu():
    ozel = vt.VERI_KLASORU / "sozlesme_metni.txt"
    return ozel if ozel.exists() else SABLON


def yaziyla(kurus):
    birler = ["", "BİR", "İKİ", "ÜÇ", "DÖRT", "BEŞ", "ALTI", "YEDİ", "SEKİZ", "DOKUZ"]
    onlar = ["", "ON", "YİRMİ", "OTUZ", "KIRK", "ELLİ", "ALTMIŞ", "YETMİŞ", "SEKSEN", "DOKSAN"]

    def uc(n):
        y, o, b = n // 100, n // 10 % 10, n % 10
        return " ".join(x for x in (("" if y == 1 else birler[y]) + (" YÜZ" if y else "") if y else "", onlar[o], birler[b]) if x).strip()

    def sayi(n):
        if n == 0:
            return "SIFIR"
        parca = []
        for bolen, ad in ((1_000_000_000, "MİLYAR"), (1_000_000, "MİLYON"), (1000, "BİN"), (1, "")):
            k, n = divmod(n, bolen)
            if k:
                parca.append(ad if (ad == "BİN" and k == 1) else (uc(k) + (" " + ad if ad else "")))
        return " ".join(parca)

    k = abs(int(kurus))
    return f"{sayi(k // 100)} TL" + (f" {sayi(k % 100)} KURUŞ" if k % 100 else "")


def _isaret(secili):
    return "( X )" if secili else "(   )"


def _kdvsiz(tutar, oran):
    return int(round(tutar * 100 / (100 + oran))) if oran else tutar


UCRET_SUTUNLARI = [5, 27, 12.5, 8, 13.5, 12.5, 8, 13.5]
UCRET_SATIR_CM = 0.8
PAKET_KALEMLER = {"kitap": "%0-10-20"}
PAKET_PUNTO = 9
SERIT_CM = 0.9


def veli_imza(s, unvan="Öğrenci Veli/Vasi", tarih=None):
    t = tr_tarih(tarih or s.get("tarih")) if (tarih or s.get("tarih")) else "… / … / ……"
    return f"Tarih: {t}\n{unvan}\nAdı-Soyadı: {s['veli']['ad'] or ''}\nİmza:"


SAYFA_CM, YAZI_CM = 26.8, 18.0


def _yazi_eni(m, kalin=False):
    em = sum(0.25 if h == " " else 0.66 if h.isupper() else 0.50 if h.isdigit() else 0.44 for h in m) * PUNTO * 0.03528
    return em * (1.07 if kalin else 1)


def _satir_say(m, cm, kalin=False):
    toplam = 0
    for parca in str(m or "").split("\n"):
        satir, en = 1, 0.0
        for k in parca.split(" "):
            w = _yazi_eni(k, kalin)
            if en and en + 0.11 + w > cm:
                satir, en = satir + 1, 0.0
            satir += int(w // cm) if w > cm else 0
            en += (0.11 if en else 0) + (w % cm if w > cm else w)
        toplam += satir
    return toplam


IMZA_GENIS = 66


def _uzun_imza(sol):
    return any(_satir_say(m, YAZI_CM / 2 - 0.25) > 1 for m in str(sol).split("\n") if m.startswith("Adı-Soyadı:"))


def _tablo_boyu(t, siki=False):
    oran, boy = sum(t[2]), 0.0
    en_az = 0 if siki else (t[3] if len(t) > 3 else {}).get("satir_cm") or 0
    for satir in t[1]:
        kol, n = 0, 1
        for h in satir:
            h = h if isinstance(h, dict) else {"m": h}
            span = int(h.get("span") or 1)
            en = sum(t[2][kol:kol + span]) / oran * YAZI_CM - 0.25 - (h.get("girinti") or 0)
            kol += span
            if not any(h.get(x) for x in ("dikey", "devam", "sag", "punto")):
                n = max(n, _satir_say(h.get("m"), en, h.get("b")) + (1 if h.get("alt") or h.get("alt_i") else 0))
        boy += max(en_az, n * (0.445 if siki else 0.487) + (0.055 if siki else 0.13))
    return boy + (0.18 if siki else 0.32)


def _kapagi_sigdir(bl):
    tablolar = [b for b in bl if b[0] == "t"]
    kisi, ucret, odeme = sum(_tablo_boyu(t) for t in tablolar[:2]), _tablo_boyu(tablolar[2]), _tablo_boyu(tablolar[3])
    antet = 3.6
    if antet + kisi + ucret <= SAYFA_CM:
        ikinci = odeme
    else:
        ikinci = ucret + 0.6 + odeme
    imza = next(b for b in bl if b[0] == "imza")
    if ikinci + 1.6 + max(2.1, _satir_say(imza[1], YAZI_CM * (IMZA_GENIS / 100 if _uzun_imza(imza[1]) else 0.5) - 0.2) * 0.51 + 0.3) <= SAYFA_CM:
        return bl
    return [(b[0], b[1], b[2], {**(b[3] if len(b) > 3 else {}), "siki": True}) if b[0] == "t" else b for b in bl]


def _gunlukten(con, onay_id, anahtar):
    r = con.execute("SELECT onceki FROM gunluk WHERE id > ? AND islem = 'Ayar değişti' AND hedef = ? ORDER BY id LIMIT 1", [onay_id, anahtar]).fetchone()
    if not r:
        return kv.ayar(con, anahtar) or "", True
    return (r[0] or "", True) if len(r[0] or "") < 300 else (kv.ayar(con, anahtar) or "", False)


def _riza_listesi(ham):
    import kayit_kvkk
    try:
        liste = json.loads(ham) if ham.strip() else kayit_kvkk.VARSAYILAN_RIZA_AMACLARI
        return [{"kod": str(k), "ad": str(a)} for k, a, ak in liste if ak and k not in kayit_kvkk.SONRADAN_EKLENEN_AMACLAR]
    except (ValueError, TypeError):
        return None


def imza_gunu(con, s):
    if s.get("_imza"):
        return s
    import kayit_kvkk
    s = {**s, "_imza": {"ayar": {a: (kv.ayar(con, a) or "").strip() for a in ks.IMZA_AYARLARI}, "bulunamayan": [],
                        "riza": kayit_kvkk.riza_amaclari(con, yalniz_aktif=True), "kalemler": None}}
    if not s["no"]:
        return s
    im, d = s["_imza"], json.loads(s["imza_dokum"]) if s.get("imza_dokum") else None
    if d:
        im["ayar"] = {a: d["ayar"].get(a) or "" for a in ks.IMZA_AYARLARI}
        im["riza"] = [{"kod": k, "ad": a} for k, a in d["riza"]]
        im["kalemler"] = d.get("kalemler")
        for kisi in ("veli", "ogrenci", "sube"):
            if d.get(kisi):
                s[kisi] = {**s[kisi], **d[kisi]}
        if d.get("plan"):
            s["taksitler"] = [{**t, "iptal": 0} for t in d["plan"]]
        if im["kalemler"]:
            adlar = {k[1]: k[2] for k in im["kalemler"]}
            s["kalemler"] = [{**kl, "ad": adlar.get(kl["kod"], kl["ad"])} for kl in s["kalemler"]]
        return s
    onay = con.execute("SELECT MIN(id) FROM gunluk WHERE islem = 'Sözleşme onaylandı' AND hedef = ?", [f"sözleşme {s['no']}"]).fetchone()[0]
    sonra = lambda islem, hedef: onay is None or con.execute("SELECT 1 FROM gunluk WHERE id > ? AND islem = ? AND hedef = ? LIMIT 1", [onay, islem, hedef]).fetchone()
    bulunamayan = im["bulunamayan"]
    if sonra("Veli bilgisi değişti", f"veli #{s['veli_id']}"):
        bulunamayan.append("veli bilgileri (ad, adres, telefon)")
    if sonra("Öğrenci bilgisi değişti", f"öğrenci #{s['ogrenci_id']}"):
        bulunamayan.append("öğrenci bilgileri")
    if sonra("Şube bilgisi değişti", s["sube"]["ad"]):
        bulunamayan.append("okul adı")
    if onay is None:
        im["riza"] = [a for a in im["riza"] if a["kod"] not in kayit_kvkk.SONRADAN_EKLENEN_AMACLAR]
        bulunamayan.append("açık rıza amaçları, saklama süreleri, başvuru adresleri ve mahkeme yeri")
        return s
    adlari = {"mahkeme": "yetkili mahkeme yeri", "kvkk_eposta": "KVKK başvuru e-postası", "kvkk_adres": "KVKK başvuru adresi", "saklama_yil": "saklama süresi",
              "kamera_gun": "kamera kaydı süresi"}
    for a in ks.IMZA_AYARLARI:
        deger, bulundu = _gunlukten(con, onay, a)
        im["ayar"][a] = deger.strip()
        if not bulundu:
            bulunamayan.append(adlari[a])
    ham, bulundu = _gunlukten(con, onay, "riza_amaclari")
    liste = _riza_listesi(ham) if bulundu else None
    if liste is None or con.execute("SELECT 1 FROM gunluk WHERE id > ? AND islem = 'Rıza amaçları yeni varsayılana geçti' LIMIT 1", [onay]).fetchone():
        bulunamayan.append("açık rıza amaçları")
    im["riza"] = liste if liste is not None else [a for a in im["riza"] if a["kod"] not in kayit_kvkk.SONRADAN_EKLENEN_AMACLAR]
    return s


def imza_gunu_notlari(con, s):
    s = imza_gunu(con, s)
    if not s["no"]:
        return []
    u = []
    if s["_imza"]["bulunamayan"]:
        u.append("Bu sözleşmenin onaylandığı gündeki şu bilgiler kayıtlarda yok, belge bugünkü bilgiyle basılır: " + "; ".join(s["_imza"]["bulunamayan"])
                 + ". İmzalı asıl nüshayı esas alın.")
    bos = [ad for a, ad in (("kvkk_eposta", "KVKK başvuru e-postası"), ("kvkk_adres", "KVKK başvuru adresi"), ("kamera_gun", "kamera kaydı süresi"),
                            ("saklama_yil", "saklama süresi")) if not s["_imza"]["ayar"][a]]
    if bos:
        u.append("Sözleşme onaylandığında girilmemiş bilgi belgede boşluk olarak basılır: " + ", ".join(bos) + ".")
    return u


def sozlesme_basilir(con, k, sid):
    return ks.sozlesme_belgesi_gorur(con, k, sid)


BASAMAZ = "Bu belgeyi yetkili kullanıcı basabilir."


def sozlesme_belgesi(con, k, sid):
    if not sozlesme_basilir(con, k, sid):
        raise ks.Hata(BASAMAZ)
    return sozlesme_bloklari(con, sid)


def sozlesme_bloklari(con, sid):
    s = imza_gunu(con, _hesaplanmis(ks.sozlesme_ozeti(con, sid)))
    o, v, sube = s["ogrenci"], s["veli"], s["sube"]
    T = lambda k: kv.tl(k) if k else ""
    B = lambda m: {"m": m, "b": True}
    bas = lambda m: [{"m": m, "span": 4, "b": True, "c": True, "gri": True}]
    genis = lambda m: {"m": m, "span": 3}
    D = lambda m: {"m": m}
    bl = [("antet", meb_amblemi(), ["T.C.", "MİLLÎ EĞİTİM BAKANLIĞI", "ÖZEL ÖĞRETİM KURUMLARI GENEL MÜDÜRLÜĞÜ",
                               "ÖĞRENCİ KAYIT SÖZLEŞMESİ", "(ÖZEL OKULLAR İÇİN)"], kurum_logosu(sube["id"], sube["sirket_id"])),
          ("ikili", f"Özel Okul Adı : {sube['okul_adi'] or sube['ad']}", f"Sözleşme No : {s['no'] or 'TASLAK'}")]
    kisi_gen = [21, 28, 20, 31]
    bl.append(("t", [bas("ÖĞRENCİNİN BİLGİLERİ"),
                     [B("T.C. Kimlik No / Yabancı Kimlik No"), D(o["tckn"] or ""), B("Adı ve Soyadı"), D(o["ad"])],
                     [B("Sınıfı"), D(s["sinif"]), B("Okula Kayıt Tarihi"), D(tr_tarih(s["tarih"]))],
                     [B("Ev Adresi"), genis(o["adres"] or v["ev_adres"] or "")]], kisi_gen))
    bl.append(("t", [bas("ÖĞRENCİNİN VELİ/VASİ BİLGİLERİ"),
                     [B("T.C. Kimlik No / Yabancı Kimlik No"), D(v["tckn"] or ""), B("Adı ve Soyadı"), D(v["ad"])],
                     [B("Mesleği"), D(v["meslek"] or ""), B("Cep Telefonu"), D(v["cep"] or "")],
                     [B("İş Telefonu"), D(v["is_tel"] or ""), B("e-Posta Adresi"), D(v["eposta"] or "")],
                     [B("Ev Adresi"), genis(v["ev_adres"] or "")], [B("İş Adresi"), genis(v["is_adres"] or "")]], kisi_gen))
    kalem = {k["kod"]: k for k in s["kalemler"]}
    hepsi = [dict(r) for r in con.execute("SELECT id, kod, ad, kdv_oran, istege_bagli FROM kalemler WHERE aktif = 1 ORDER BY sira")]
    if s["_imza"]["kalemler"]:
        eski_k = [dict(zip(("id", "kod", "ad", "kdv_oran", "istege_bagli"), k)) for k in s["_imza"]["kalemler"]]
        hepsi = eski_k + [r for r in hepsi if r["kod"] in kalem and r["kod"] not in {e["kod"] for e in eski_k}]
    ilan_tum = json.loads(s["ilan_dokum"]) if s.get("ilan_dokum") else ks.ilan_dokumu(con, s["sube_id"], s["donem"], s["sinif"])
    hepsi.sort(key=lambda r: (bool(r["istege_bagli"]), kv.MEB_SIRASI.index(r["kod"]) if r["kod"] in kv.MEB_SIRASI else 99))
    sag = lambda m: {"m": m, "sag": True}
    bos2 = {"m": "", "span": 2}
    satirlar = [[{"m": "ÖDEME BİLGİLERİ", "alt": f"({s['donem']} - {s['donem'] + 1} Eğitim ve Öğretim Yılı İçin)", "span": 8, "b": True,
                  "c": True, "gri": True}],
                [bos2, {"m": "Kurumun İlan Ettiği Ücretler", "span": 3, "c": True}, {"m": "Öğrenci İçin Belirlenen Ücretler", "span": 3, "c": True}],
                [bos2] + [{"m": x, "c": True} for x in ("Ücret", "KDV\nOranı", "Ücret + KDV") * 2]]
    istege = sum(1 for r in hepsi if r["istege_bagli"])
    ilk_istege = True
    for r in hepsi:
        k = kalem.get(r["kod"])
        ad, ek = r["ad"], None
        if ad.endswith(")") and " (" in ad:
            ad, ek = ad[:ad.rindex(" (")], ad[ad.rindex(" (") + 1:]
        if r["istege_bagli"]:
            on = [{"m": "* Veli/Vasi İsteğine Bağlı Olanlar", "rowspan": istege, "dikey": True, "gri": True, "c": True}
                  if ilk_istege else {"devam": True, "gri": True}]
            ilk_istege = False
            adh = {"m": ad, "alt_i": ek, "b": True}
        else:
            on, adh = [], {"m": ad, "alt_i": ek, "span": 2, "girinti": SERIT_CM, "b": True}
        if not k and ilan_tum.get(r["kod"]):
            k = {"ilan": ilan_tum[r["kod"]], "belirlenen": 0, "kdv_oran": kv.kdv_orani(con, r["id"], s["tarih"], r["kdv_oran"])}
        if k and (k["ilan"] or k["belirlenen"]):
            oran = float(k["kdv_oran"] or 0)
            yuzde = f"%{oran:g}" if oran else ""
            if r["kod"] in PAKET_KALEMLER:
                haric = lambda t: ""
                yuzde = PAKET_KALEMLER[r["kod"]]
            else:
                haric = lambda t: T(_kdvsiz(t, oran))
            pk = {"punto": PAKET_PUNTO} if r["kod"] in PAKET_KALEMLER else {}
            satirlar.append(on + [adh, sag(haric(k["ilan"])), {"m": yuzde if k["ilan"] else "", "c": True, **pk}, sag(T(k["ilan"])),
                                  sag(haric(k["belirlenen"])), {"m": yuzde if k["belirlenen"] else "", "c": True, **pk}, sag(T(k["belirlenen"]))])
        else:
            satirlar.append(on + [adh] + [""] * 6)
    bel_toplam = sum(k["belirlenen"] for k in s["kalemler"])
    ilan_toplam = s["ilan_toplam"] + sum(t for kod, t in ilan_tum.items() if kod not in kalem and kod in {r["kod"] for r in hepsi})
    gri = {"m": "", "gri": True}
    satirlar.append([{"m": "ÜCRETLER TOPLAMI", "span": 2, "b": True, "gri": True, "girinti": SERIT_CM}, gri, gri,
                     {"m": T(ilan_toplam), "sag": True, "b": True, "gri": True}, gri, gri, {"m": T(bel_toplam), "sag": True, "b": True, "gri": True}])
    bl.append(("t", satirlar, UCRET_SUTUNLARI, {"satir_cm": UCRET_SATIR_CM}))
    bl.append(("p", "Ücretler yıllıktır.", {"kucuk_bosluk": True}))
    taksitler = [t for t in s["taksitler"] if not t["iptal"]]
    pesin = [t for t in taksitler if t["sira"] == 0]
    digerleri = [t for t in taksitler if t["sira"] > 0]
    tek = s["odeme_sekli"] == "pesin" or not digerleri
    ind = {i.get("tur"): float(i.get("oran") or 0) for i in s["indirimler"] if i.get("tur")}
    yuz = lambda x: f"%{x:g}".replace(".", ",")

    def _oranli_ad(i):
        ad, y = str(i.get("ad")), yuz(float(i.get("oran") or 0))
        return ad if re.search(re.escape(y) + r"(?![\d,])", ad) else f"{ad} {y}"
    diger_ind = [_oranli_ad(i) for i in s["indirimler"] if not i.get("tur") and i.get("ad")]
    vadeler = sorted(str(t["vade"])[:10] for t in taksitler)
    tutarlar = [t["tutar"] for t in digerleri]
    if not tutarlar:
        taksit_metni = ""
    elif len(set(tutarlar)) == 1:
        taksit_metni = f"{len(tutarlar)} taksit × {kv.tl(tutarlar[0])} TL"
    elif len(set(tutarlar[:-1])) == 1 and abs(tutarlar[-1] - tutarlar[0]) <= len(tutarlar):
        taksit_metni = f"{len(tutarlar)} taksit × {kv.tl(tutarlar[0])} TL (son taksit {kv.tl(tutarlar[-1])} TL)"
    else:
        taksit_metni = f"{len(tutarlar)} taksit; tutarlar ekteki ödeme planındadır"
    kalem_ind = [f"{kl['ad'].replace(' Ücreti', '')} {kv.tl(kl['indirim'])} TL" for kl in s["kalemler"] if kl["kod"] != "egitim" and (kl["indirim"] or 0) > 0]
    odeme = [[{"m": "ÖDEME ŞEKLİ VE İNDİRİMLER", "span": 2, "b": True, "c": True, "gri": True}],
             [B("Ödeme Şekli"), f"{_isaret(tek)} Peşin     {_isaret(not tek)} Taksit"],
             [B("Taksit Başlangıç ve Bitiş Tarihi"), f"{tr_tarih(vadeler[0])} – {tr_tarih(vadeler[-1])}" if vadeler else ""],
             [B("Peşinat"), (kv.tl(sum(t["tutar"] for t in pesin)) + " TL") if pesin else ""],
             [B("Taksit Sayısı ve Tutarı"), taksit_metni],
             [B("Burs Alıyor Mu?"), f"{_isaret(s['burs_oran'] > 0)} Evet ise burs oranı {yuz(s['burs_oran']) if s['burs_oran'] else '%.....'}"
                                    + (" (uygulanmadı; yerine daha büyük olan indirim uygulandı)" if s["burs_notu"] and not s["burs_uygulanan"] else "") +
                                    f"     {_isaret(not s['burs_oran'])} Hayır"],
             [B("Eğitim Ücretinde İndirim Yapıldı Mı?"), f"{_isaret(bool(s['indirimler']))} Evet ise toplam indirim oranı "
                                                         f"{yuz(s['indirim_orani']) if s['indirimler'] else '%.....'}     {_isaret(not s['indirimler'])} Hayır"
                                                         + (" (burs hariç; bursun tutarı ödeme planı ekindedir)" if _burs_toplam(s) and s["burs_uygulanan"] else "")],
             [B("Eğitim Ücretinde İndirim Yapılmışsa Nedeni"),
              "\n".join(f"{_isaret(t in ind)} {ad} {yuz(ind[t]) if t in ind else '%.....'}" for t, ad in ks.INDIRIM_TURLERI.items())],
             [B("Eğitim Ücretindeki Diğer İndirimler ve Yüzdesi"), "; ".join(diger_ind + _uygulanmayan(s))]]
    if kalem_ind:
        odeme.append([B("Diğer Ücret Kalemlerinde Yapılan İndirim"), "; ".join(kalem_ind)])
    odeme += [
             [B("Ücretsiz Okuma Nedeni"), "     ".join(f"{_isaret(s['ucretsiz_neden'] == t)} {'**' if t == 'diger' else ''}{ad}"
                                                      for t, ad in ks.UCRETSIZ_NEDENLER.items())],
             [B(f"{s['donem']}/{s['donem'] + 1} Yılında İndirimler Sonrası Ödenecek Toplam Tutar"), {"m": kv.tl(s["toplam"]) + " TL", "b": True}]]
    if s["fiyat_notu"]:
        odeme.append([B("Ücrete İlişkin Açıklama"), s["fiyat_notu"]])
    bl.append(("t", odeme, [42, 58]))
    bl.append(("p", "* MEB Özel Öğretim Kurumları Yönetmeliğinin 53’üncü maddesinin beşinci fıkrasında yer alan hüküm gereği. "
                    "** Kanunun 13’üncü maddesinde belirtilen (şehit, gazi ve korunma, bakım veya barınma kararı verilen çocuklar) "
                    "çocuklar dışında ücretsiz okutulan öğrenciler.", {}))
    bl.append(("imza", veli_imza(s), "Kurumun\n(Kaşe, Mühür ve Yetkili İmzası)"))
    bl = _kapagi_sigdir(bl)
    bl.append(("pb",))
    bl += metin_bloklari(con, s)
    bl.append(("pb",))
    bl += riza_beyani_bloklari(con, s)
    if len(taksitler) > 1:
        bl.append(("pb",))
        bl += odeme_plani_bloklari(con, sid, imza=True, s=s)
    return bl


def riza_beyani_bloklari(con, s):
    B = lambda m: {"m": m, "b": True}
    s = imza_gunu(con, s)
    amaclar = s["_imza"]["riza"]
    sorumlu = f"{s['sube']['sirket']} ({s['sube']['ad'] if s['sube']['okul_adi'] is None else s['sube']['okul_adi']})"
    bl = [("h", "AÇIK RIZA BEYANI")] + ([("p", f"Veri sorumlusu: {sorumlu}", {"b": True})] if sorumlu else []) + [
          ("p", f"Öğrenci: {s['ogrenci']['ad']}   ·   Veli/Vasi: {s['veli']['ad']}   ·   Sözleşme: {s['no'] or 'taslak'}", {}),
          ("p", "Aşağıdaki işlemler sözleşmenin kurulması ve ifası için gerekli değildir; her biri için ayrı ayrı onay verip vermemekte "
                "özgürsünüz. Onay vermemeniz kaydı, sözleşmeyi ve öğrencinin eğitimini etkilemez. Verdiğiniz onayı dilediğiniz zaman "
                "okula yazılı olarak bildirerek geri alabilirsiniz. Ayrıntı ekteki aydınlatma metnindedir.", {})]
    if any(a["kod"].startswith("ticari_") for a in amaclar):
        bl.append(("p", "Ticari elektronik ileti onayı her kanal için ayrı ayrı sorulur ve İleti Yönetim Sistemi'ne (İYS) kaydedilir; "
                        "ileti almayı dilediğiniz zaman İYS üzerinden ya da okula bildirerek gerekçe göstermeden reddedebilirsiniz.", {}))
    bas = lambda m, c=True: {"m": m, "b": True, "c": c, "gri": True}
    satirlar = [[bas("İşlem / amaç", False), bas("Onay veriyorum"), bas("Onay vermiyorum")]]
    satirlar += [[a["ad"], {"m": "☐", "c": True}, {"m": "☐", "c": True}] for a in amaclar]
    if not amaclar:
        satirlar.append([{"m": "Kayıt ayarları › Kişisel veriler bölümünde rıza amacı tanımlanmamış.", "span": 3}])
    bl.append(("t", satirlar, [60, 20, 20]))
    bl.append(("imza", veli_imza(s, "Veli/Vasi"), ""))
    return bl


ORNEK_ALAN_ADLARI = (".example", ".test", ".invalid", ".localhost", "example.com", "example.org")


def aydinlatma_eksikleri(con):
    u = []
    ep = (kv.ayar(con, "kvkk_eposta") or "").strip().lower()
    if not ep or "@" not in ep:
        u.append("KVKK başvuru e-postası girilmemiş; aydınlatma metninde boşluk basılır. Kayıt ayarları › Parametreler'den okulun gerçek "
                 "e-posta adresini girin.")
    elif ep.endswith(ORNEK_ALAN_ADLARI):
        u.append(f"KVKK başvuru e-postası ({ep}) örnek bir adres; veliler bu adrese başvuramaz. Kayıt ayarları › Parametreler'den okulun "
                 "gerçek e-posta adresini girin.")
    if not (kv.ayar(con, "kvkk_adres") or "").strip():
        u.append("KVKK başvuru adresi girilmemiş (Kayıt ayarları › Parametreler).")
    if not (kv.ayar(con, "kamera_gun") or "").strip():
        u.append("Güvenlik kamerası kayıtlarının saklama süresi girilmemiş; aydınlatma metninde “……” basılır (Kayıt ayarları › Parametreler).")
    if not (kv.ayar(con, "saklama_yil") or "").strip():
        u.append("Kişisel verilerin saklama süresi girilmemiş; aydınlatma metninde “……” basılır (Kayıt ayarları › Kişisel veriler).")
    return u


def okul_adi_ozelsiz(sube):
    ad = ((sube.get("okul_adi") if hasattr(sube, "get") else sube["okul_adi"]) or sube["ad"] or "").strip()
    return ad[5:].strip() if ks.buyuk(ad[:5]) == "ÖZEL " else ad


def metin_bloklari(con, s):
    s = imza_gunu(con, s)
    a = s["_imza"]["ayar"]
    yer = {"sirket": ks.buyuk(s["sube"]["sirket"]), "mahkeme": a["mahkeme"] or "…………………………",
           "kvkk_eposta": a["kvkk_eposta"] or "……………………………………", "kvkk_adres": a["kvkk_adres"] or "……………………………………",
           "saklama_yil": a["saklama_yil"] or "……", "kamera_gun": a["kamera_gun"] or "……",
           "okul": okul_adi_ozelsiz(s["sube"])}
    bl = []
    _, metin = kv.metin_surumu(con, "sozlesme", s.get("metin_surum"))
    for satir in metin.splitlines():
        ham = satir.rstrip()
        if not ham.strip():
            continue
        for a, d in yer.items():
            ham = ham.replace("{" + a + "}", d)
        if ham.strip() == "===":
            bl.append(("pb",))
        elif ham.startswith("## "):
            bl.append(("h2", ham[3:]))
        elif ham.startswith("# "):
            if ks.buyuk(ham[2:].strip()) == "ÖZEL HUSUSLAR" and bl and bl[-1] != ("pb",):
                bl.append(("pb",))
            bl.append(("h", ham[2:]))
        elif ham.strip() == "[IMZA]":
            bl.append(("imza", veli_imza(s), "Kurumun\n(Kaşe, Mühür ve Yetkili İmzası)"))
        elif ham.startswith("   "):
            bl.append(("p", ham.strip(), {"girinti": 1.2}))
        elif ham.startswith("• "):
            bl.append(("p", ham, {"girinti": 0.6}))
        else:
            bl.append(("p", ham, {}))
    return bl


def _burs_toplam(s):
    return s["burs_kurali"] == ks.BURS_TOPLAM and bool(s["burs_oran"]) and not s["ucretsiz_neden"]


def _uygulanmayan(s):
    return [f"{i['ad']} – burs nedeniyle uygulanmadı" for i in s["burs_dusen"]] if _burs_toplam(s) else []


def _hesaplanmis(s):
    if s["tur_bekliyor"]:
        raise ks.Hata("Bu taslağın tutarı henüz hesaplanmadı; belge basılmaz. " + ks.cesit_hatasi([i["ad"] for i in s["indirimler"] if not i.get("cesit")]))
    return s


def _burs_dokumu(s, satirlar):
    eg = next((kl for kl in s["kalemler"] if kl["kod"] == "egitim"), None)
    if not eg:
        return []
    yuz = lambda o: f"%{float(o):g}".replace(".", ",")
    burs = eg["belirlenen"] - eg["net"] - sum(r["tutar"] for r in satirlar)
    parca = ([f"Burs {yuz(s['burs_uygulanan'])} ({kv.tl(burs)} TL)"] if s["burs_uygulanan"] else []) + [
        (r["ad"] if "%" in r["ad"] else f"{r['ad']} {yuz(r['oran'])}") + f" ({kv.tl(r['tutar'])} TL)" for r in satirlar]
    sira = ("burs, öğrenci için belirlenen eğitim ücreti üzerinden; indirimler yazılı sırayla kalan tutar üzerinden" if s["burs_uygulanan"] and satirlar else
            "burs, öğrenci için belirlenen eğitim ücreti üzerinden" if s["burs_uygulanan"] else "yazılı sırayla, her biri bir öncekinden kalan tutar üzerinden"
            if len(satirlar) > 1 else "")
    bl = [("p", "Eğitim ücretine uygulanan " + ("burs ve indirimler" if s["burs_uygulanan"] and satirlar else "burs" if s["burs_uygulanan"] else "indirimler")
           + (f" ({sira})" if sira else "") + ": " + "; ".join(parca) + ".", {})]
    if not s["burs_uygulanan"]:
        bl.append(("p", f"Burs {yuz(s['burs_oran'])} uygulanmadı; yerine daha büyük olan indirim uygulandı.", {}))
    if s["burs_dusen"]:
        bl.append(("p", "Burs nedeniyle uygulanmayan indirim: " + "; ".join(i["ad"] if "%" in i["ad"] else f"{i['ad']} {yuz(i['oran'])}" for i in s["burs_dusen"]) + ".", {}))
    return bl


def ucret_dokumu_bloklari(con, s):
    B = lambda m: {"m": m, "b": True, "c": True, "gri": True}
    kalemler = [kl for kl in s["kalemler"] if kl["belirlenen"] or kl["net"]]
    satirlar = [[B("Ücret kalemi"), B("Belirlenen (TL)"), B("İndirim (TL)"), B("Ödenecek (TL)")]]
    for kl in kalemler:
        ind = kl["belirlenen"] - kl["net"]
        satirlar.append([kl["ad"], {"m": kv.tl(kl["belirlenen"]), "sag": True}, {"m": kv.tl(ind) if ind else "–", "sag": True},
                         {"m": kv.tl(kl["net"]), "sag": True}])
    tb, tn = sum(kl["belirlenen"] for kl in kalemler), sum(kl["net"] for kl in kalemler)
    satirlar.append([{"m": "TOPLAM", "b": True}, {"m": kv.tl(tb), "sag": True, "b": True},
                     {"m": kv.tl(tb - tn) if tb != tn else "–", "sag": True, "b": True}, {"m": kv.tl(tn), "sag": True, "b": True}])
    bl = [("t", satirlar, [46, 18, 18, 18])]
    ind = con.execute("SELECT si.oran, si.tutar, COALESCE(ik.ad, 'İndirim') AS ad FROM sozlesme_indirim si "
                      "LEFT JOIN indirim_kalemleri ik ON ik.id = si.kalem_id WHERE si.sozlesme_id = ? ORDER BY si.sira", [s["id"]]).fetchall()
    if _burs_toplam(s):
        bl += _burs_dokumu(s, ind)
    elif ind:
        parca = [(r["ad"] if "%" in r["ad"] else f"{r['ad']} %{float(r['oran']):g}".replace(".", ","))
                 + (f" ({kv.tl(r['tutar'])} TL)" if r["tutar"] else "") for r in ind]
        bl.append(("p", "Eğitim ücretine uygulanan indirimler" + (" (yazılı sırayla, her biri bir öncekinden kalan tutar üzerinden)"
                         if len(ind) > 1 else "") + ": " + "; ".join(parca) + ".", {}))
    if not any(kl["kod"] != "egitim" and kl["belirlenen"] != kl["net"] for kl in kalemler):
        bl.append(("p", "Yemek, kitap-kırtasiye ve diğer hizmet ücretlerine indirim uygulanmamıştır.", {}))
    return bl


def odeme_plani_bloklari(con, sid, imza=False, s=None):
    s = s or _hesaplanmis(ks.sozlesme_ozeti(con, sid))
    taksitler = [t for t in s["taksitler"] if not t["iptal"]]
    B = lambda m: {"m": m, "b": True, "c": True, "gri": True}
    satirlar = [[B("Sıra"), B("Vade"), B("Tutar (TL)"), B("Ödeme Aracı"), B("Senet No")]]
    for i, t in enumerate(taksitler, 1):
        satirlar.append([{"m": "Peşinat" if t["sira"] == 0 else sira_adi(t["sira"]) if t["sira"] >= ks.AYRILIS_BAKIYESI_SIRA
                          else str(i if not any(x["sira"] == 0 for x in taksitler) else i - 1), "c": True},
                         {"m": tr_tarih(t["vade"]), "c": True}, {"m": kv.tl(t["tutar"]), "sag": True},
                         kv.ARACLAR.get(t["arac"], t["arac"]), t["senet_no"] or ""])
    satirlar.append([{"m": "TOPLAM", "span": 2, "b": True}, {"m": kv.tl(sum(t["tutar"] for t in taksitler)), "sag": True, "b": True}, "", ""])
    bl = _belge_basligi("ÖDEME PLANI", s["sube"]) + [
          ("p", f"Okul: {s['sube']['okul_adi'] or s['sube']['ad']}     Sözleşme No: {s['no'] or 'TASLAK'}     "
                f"Dönem: {s['donem']}/{s['donem'] + 1}", {}),
          ("p", f"Öğrenci: {s['ogrenci']['ad']}     Sınıfı: {s['sinif']}     Veli/Vasi: {s['veli']['ad']}", {}),
          ("h2", "Ücret Dökümü")] + ucret_dokumu_bloklari(con, s) + [
          ("h2", "Taksitler"),
          ("t", satirlar, [10, 20, 24, 28, 18])]
    if imza:
        bl.append(("imza", veli_imza(s), "Kurumun\n(Kaşe, Mühür ve Yetkili İmzası)"))
    return bl


def makbuz_bloklari(con, hareket_id):
    h = con.execute("SELECT h.*, c.ad AS cari, a.ad AS hesap, s.no AS sozlesme, s.sube_id AS soz_sube, o.ad AS ogrenci, su.okul_adi, su.ad AS sube, su.id AS sube_no, si.ad AS sirket, "
                    "COALESCE(NULLIF(TRIM(u.tam_ad), ''), h.kullanici) AS tahsil_eden "
                    "FROM hareketler h JOIN cariler c ON c.id = h.cari_id LEFT JOIN hesaplar a ON a.id = h.hesap_id "
                    "LEFT JOIN sozlesmeler s ON s.id = h.sozlesme_id LEFT JOIN ogrenciler o ON o.id = s.ogrenci_id "
                    "LEFT JOIN subeler su ON su.id = s.sube_id JOIN sirketler si ON si.id = h.sirket_id "
                    "LEFT JOIN kullanicilar u ON u.ad = h.kullanici WHERE h.id = ?",
                    [hareket_id]).fetchone()
    if not h or h["tur"] != "tahsilat":
        raise ks.Hata("Tahsilat bulunamadı.")
    h = dict(h)
    if h["sozlesme_id"] and h["sube_no"]:
        o_an = ks.tahsilat_subesi(con, ks.sube_gecmisleri(con), h["sozlesme_id"], h["soz_sube"], h["tarih"], h["zaman"])
        if o_an != h["soz_sube"]:
            su = con.execute("SELECT id, ad, okul_adi FROM subeler WHERE id = ?", [o_an]).fetchone()
            if su:
                h.update(sube_no=su["id"], sube=su["ad"], okul_adi=su["okul_adi"])
    taksitler = con.execute("SELECT t.sira, t.vade, e.tutar FROM esleme e JOIN taksitler t ON t.id = e.taksit_id WHERE e.hareket_id = ? "
                            "ORDER BY t.vade", [hareket_id]).fetchall()
    return _makbuz_duzeni(h, taksitler)


def _makbuz_duzeni(h, taksitler):
    B = lambda m: {"m": m, "b": True}
    kapanan = "; ".join(f"{sira_adi(t['sira'])} ({tr_tarih(t['vade'])}): {kv.tl(t['tutar'])} TL" for t in taksitler)
    return _belge_basligi("TAHSİLAT MAKBUZU", {"id": h["sube_no"], "sirket_id": h["sirket_id"]} if h["sube_no"] else None,
                          h["sirket_id"], h["okul_adi"] or h["sirket"]) + [
            ("t", [[B("Makbuz No"), h["belge_no"] or "", B("Tarih"), tr_tarih(h["tarih"])],
                   [B("Veli/Vasi"), {"m": h["cari"], "span": 3}], [B("Öğrenci"), h["ogrenci"] or "", B("Sözleşme No"), h["sozlesme"] or ""],
                   [B("Tutar"), {"m": kv.tl(h["tutar"]) + " TL", "b": True}, B("Ödeme Aracı"), kv.ARACLAR.get(h["arac"], h["arac"] or "")],
                   [B("Yazıyla"), {"m": yaziyla(h["tutar"]), "span": 3}], [B("Kapatılan Taksitler"), {"m": kapanan, "span": 3}],
                   [B("Açıklama"), {"m": h["aciklama"] or "", "span": 3}]], [20, 34, 18, 28]),
            ("imza", "Ödemeyi Yapan\nAdı-Soyadı:\nİmza:", f"Tahsil Eden\n{h['tahsil_eden'] or ''}\nİmza:"),
            ("p", "Bu belge yukarıdaki tutarın tahsil edildiğini gösterir; fatura yerine geçmez. Fatura ayrıca düzenlenir.", {"c": True})]


def makbuz_onizleme_bloklari(con, k, sozlesme_id, tarih, tutar, arac, aciklama, acik):
    s = con.execute("SELECT s.no AS sozlesme, o.ad AS ogrenci, COALESCE(c.ad, v.ad) AS cari, su.okul_adi, su.id AS sube_no, su.sirket_id, si.ad AS sirket "
                    "FROM sozlesmeler s JOIN ogrenciler o ON o.id = s.ogrenci_id JOIN veliler v ON v.id = s.veli_id JOIN subeler su ON su.id = s.sube_id "
                    "JOIN sirketler si ON si.id = su.sirket_id LEFT JOIN cariler c ON c.sirket_id = su.sirket_id AND c.veli_id = s.veli_id WHERE s.id = ?",
                    [sozlesme_id]).fetchone()
    if not s:
        raise ks.Hata("Sözleşme bulunamadı.")
    u = con.execute("SELECT NULLIF(TRIM(tam_ad), '') FROM kullanicilar WHERE ad = ?", [k["ad"]]).fetchone()
    kalan, taksitler = int(tutar), []
    for t in acik.itertuples():
        if kalan <= 0:
            break
        pay = min(kalan, int(t.kalan))
        taksitler.append({"sira": t.sira, "vade": t.vade, "tutar": pay})
        kalan -= pay
    return _makbuz_duzeni({**dict(s), "belge_no": "(kayıtta verilir)", "tarih": tarih.isoformat(), "tutar": int(tutar), "arac": arac,
                           "aciklama": kv.kimlik_maskele(aciklama or ""), "tahsil_eden": (u and u[0]) or k["ad"]},
                          sorted(taksitler, key=lambda t: t["vade"]))


def makbuz_onizleme_html(bloklar):
    return html_yap(bloklar, "Ön izleme").replace("</style>", ".yazdir{display:none}html{zoom:.72}body{margin:.4cm auto}@media print{body{display:none}}</style>", 1)


def acik_indirimler(con):
    return [i for i in ks.indirim_kalemleri(con, yalniz_acik=True) if i["tur"] == "diger"]


def veli_ucret_listesi_bloklari(con, sube_id, donem, indirim_idler=None, tarih=None):
    sube = con.execute("SELECT * FROM subeler WHERE id = ?", [sube_id]).fetchone()
    if not sube:
        raise ks.Hata("Şube bulunamadı.")
    ilan = {}
    for r in con.execute("SELECT sinif, kalem_id, tutar FROM ilan_ucretleri WHERE sube_id = ? AND donem = ? AND tutar > 0", [sube_id, int(donem)]):
        ilan.setdefault(r[0], {})[r[1]] = r[2]
    if not ilan:
        raise ks.Hata(f"Bu şubenin {int(donem)}/{int(donem) + 1} dönemi için ilan edilen ücret girilmemiş (Kayıt ayarları › Ücretler).")
    kullanilan = {k_ for v in ilan.values() for k_ in v}
    kalemler = [k_ for k_ in con.execute("SELECT id, ad, istege_bagli FROM kalemler ORDER BY sira").fetchall() if k_["id"] in kullanilan]
    siniflar = [s_ for s_ in ks.SINIFLAR if s_ in ilan] + sorted(s_ for s_ in ilan if s_ not in ks.SINIFLAR)
    B = lambda m, **e: {"m": m, "b": True, "c": True, "gri": True, **e}
    satirlar = [[B("Sınıf")] + [B(k_["ad"].split(" Ücreti")[0] + (" *" if k_["istege_bagli"] else "")) for k_ in kalemler] + [B("Toplam")]]
    for s_ in siniflar:
        satirlar.append([{"m": s_, "b": True}] + [{"m": kv.tl(ilan[s_][k_["id"]]) if ilan[s_].get(k_["id"]) else "–", "sag": True}
                                                  for k_ in kalemler] + [{"m": kv.tl(sum(ilan[s_].values())), "sag": True, "b": True}])
    n = len(kalemler)
    en = [16] + [round(68 / n, 1)] * n + [16]
    okul = sube["okul_adi"] or sube["ad"]
    bl = _belge_basligi("ÜCRET LİSTESİ", sube, alt=f"{okul} – {int(donem)}/{int(donem) + 1} Eğitim ve Öğretim Yılı") + [
        ("p", "Tutarlar yıllık ve KDV dahil, Türk lirasıdır.", {}),
        ("t", satirlar, en)]
    notlar = []
    if any(k_["istege_bagli"] for k_ in kalemler):
        bl.append(("p", "(*) Veli/vasi isteğine bağlı hizmetlerdir; alınmayan hizmetin ücreti ödenmez.", {}))
    secili = acik_indirimler(con) if indirim_idler is None else         [i for i in ks.indirim_kalemleri(con) if i["id"] in set(indirim_idler)]
    if secili:
        bl.append(("h2", "İndirimler"))
        for i in secili:
            bl.append(("p", f"• {i['ad']}: %{float(i['oran']):g}".replace(".", ",") + (f" – {i['kural']}" if i.get("kural") else ""), {}))
        bl.append(("p", "İndirimler eğitim ücretine uygulanır.", {}))
    notlar.append(f"Düzenleme tarihi: {tr_tarih((tarih or date.today()).isoformat() if not isinstance(tarih, str) else tarih)}")
    for m in notlar:
        bl.append(("p", m, {}))
    return bl

def ayrilis_pusulasi_bloklari(con, sid, tarih, tam_iade=False, hak=None, teslim_edilen=None):
    from datetime import date as _d, timedelta
    s = ks.sozlesme_ozeti(con, sid)
    t = tarih if isinstance(tarih, _d) else _d.fromisoformat(str(tarih)[:10])
    h = ks.ayrilis_hesapla(con, sid, t, tam_iade, teslim_edilen)
    hak_ = ks.ayrilis_denetle(s, h, hak, tam_iade)
    r_ = ks.ayrilis_sonucu(con, sid, t, h, hak_)
    iade, borc = r_["iade"], r_["borc"]
    B = lambda m: {"m": m, "b": True}
    S = lambda v: {"m": kv.tl(v), "sag": True}
    gun = int(kv.ayar_sayi(con, "iade_gun", 30))
    satirlar = [[B("Kalem"), B("Sözleşme tutarı"), B("Kurumun hak ettiği")]] + [[k["ad"], S(k["net"]), S(k["hak"])] for k in h["kalemler"]]
    satirlar.append([B("Toplam"), S(s["toplam"]), {"m": kv.tl(hak_) + (" (kurum kararıyla)" if hak_ != h["hak"] else ""), "b": True, "sag": True}])
    return _belge_basligi("AYRILIŞ VE İADE HESAP PUSULASI", s["sube"], None, s["sube"]["okul_adi"] or s["sube"]["sirket"]) + [
        ("t", [[B("Öğrenci"), s["ogrenci"]["ad"], B("Sözleşme No"), s["no"] or ""],
               [B("Veli/Vasi"), s["veli"]["ad"], B("Ayrılış tarihi"), tr_tarih(t.isoformat())],
               [B("Öğretim yılı"), f"{tr_tarih(h['bas'].isoformat() if hasattr(h['bas'], 'isoformat') else str(h['bas']))} – "
                                    f"{tr_tarih(h['bit'].isoformat() if hasattr(h['bit'], 'isoformat') else str(h['bit']))}",
                B("Öğrenim görülen gün"), f"{h['gun']} / {h['toplam_gun']}" if h["basladi"] else "Öğretim yılı başlamadan"]], [20, 34, 22, 24]),
        ("p", "Özel Öğretim Kurumları Yönetmeliği md. 56: " + ("sınavla öğrenci alan resmî okula kayıt nedeniyle ücretin tamamı iade edilir."
              if tam_iade else f"eğitim ücretinin %{kv.ayar_sayi(con, 'iade_kesinti', 10):g}'u ile öğrenim görülen günlerin bedeli kurumda kalır; "
              "yemek, etüt, servis gibi hizmetlerde yararlanılan günlerin bedeli alınır; kitap-kırtasiye teslim edildiyse bedeli kurumda kalır, "
              "edilmediyse tamamı iade edilir (sözleşme özel hususlar md. 12)."), {}),
        ("t", satirlar, [50, 25, 25]),
        ("t", ([[B("KDV oranı farkı"), S(r_["kdv_farki"])]] if r_["kdv_farki"] else []) + [[B("Ödenen"), S(h["odenen"])], [B("Veliye iade edilecek"), {"m": kv.tl(iade) + " TL", "b": True, "sag": True}],
               [B("Veliden alınacak"), {"m": kv.tl(borc) + " TL", "b": True, "sag": True}]], [60, 40]),
        ("p", (f"İade en geç {tr_tarih((t + timedelta(days=gun)).isoformat())} tarihine kadar veliye ödenir." if iade else ""), {}),
        ("imza", veli_imza(s, "Veli/Vasi", t.isoformat()), "Kurum Yetkilisi\nAdı-Soyadı:\nİmza:")]


def senet_bloklari(con, sid):
    s = ks.sozlesme_ozeti(con, sid)
    senetler = [t for t in s["taksitler"] if t["arac"] == "senet" and not t["iptal"]]
    if not senetler:
        raise ks.Hata("Bu sözleşmenin ödeme planında senetli taksit yok.")
    okul, B = s["sube"]["sirket"], (lambda m: {"m": m, "b": True})
    _, sablon = kv.metin_surumu(con, "senet", s.get("senet_surum"))
    bl = []
    for i, t in enumerate(senetler):
        if i:
            bl.append(("pb",))
        v = date.fromisoformat(t["vade"])
        bl += _belge_basligi("EMRE MUHARRER SENET (BONO)" if "emre muharrer" in sablon.lower() else "BONO (NAMA YAZILIDIR)", s["sube"]) + [
               ("t", [[B("Senet No"), t["senet_no"] or "", B("Düzenleme Tarihi"), tr_tarih(s["tarih"])],
                      [B("Vade"), tr_tarih(t["vade"]), B("Tutar"), {"m": kv.tl(t["tutar"]) + " TL", "b": True}]], [20, 30, 22, 28]),
               ("p", _doldur(sablon, {"gun": v.day, "ay": AY[v.month - 1], "yil": v.year, "sirket": okul, "tutar_yazi": yaziyla(t["tutar"]),
                                      "tutar": kv.tl(t["tutar"]) + " TL", "donem": f"{s['donem']}/{s['donem'] + 1}",
                                      "mahkeme": kv.ayar(con, "mahkeme") or "…………………", "vade": tr_tarih(t["vade"])}), {}),
               ("t", [[B("Borçlu (Veli/Vasi)"), s["veli"]["ad"]], [B("T.C. Kimlik No"), s["veli"]["tckn"] or ""],
                      [B("Adresi"), s["veli"]["ev_adres"] or ""], [B("Öğrenci / Sözleşme No"), f"{s['ogrenci']['ad']} / {s['no'] or ''}"],
                      [B("Borçlunun İmzası"), "\n\n"]], [32, 68])]
    return bl


def _doldur(sablon, yer):
    m = sablon.strip()
    for a, d in yer.items():
        m = m.replace("{" + a + "}", str(d))
    return m


def _hucre_html(h):
    if not isinstance(h, dict):
        h = {"m": h}
    if h.get("devam"):
        return ""
    stil = []
    if h.get("girinti"): stil.append(f"padding-left:{h['girinti']}cm")
    if h.get("punto"): stil.append(f"font-size:{h['punto']}pt;white-space:nowrap;padding-left:0;padding-right:0")
    if h.get("b"): stil.append("font-weight:bold")
    if h.get("sag"): stil.append("text-align:right;white-space:nowrap")
    if h.get("c"): stil.append("text-align:center")
    if h.get("gri"): stil.append("background:#e8edf3")
    span = (f' colspan="{h["span"]}"' if h.get("span") else "") + (f' rowspan="{h["rowspan"]}"' if h.get("rowspan") else "")
    ic = html.escape(str(h.get("m") or "")).replace(chr(10), "<br>")
    if h.get("alt"):
        ic += f'<br><span style="font-weight:normal">{html.escape(h["alt"])}</span>'
    if h.get("alt_i"):
        ic += f'<br><i style="font-weight:normal">{html.escape(h["alt_i"])}</i>'
    if h.get("dikey"):
        ic = f'<div style="writing-mode:vertical-rl;transform:rotate(180deg);margin:auto;white-space:nowrap">{ic}</div>'
    return f'<td{span} style="{";".join(stil)}">{ic}</td>'


def html_yap(bloklar, baslik="Belge"):
    g = []
    for b in bloklar:
        tur = b[0]
        if tur == "h":
            g.append(f"<h2>{html.escape(b[1])}</h2>")
        elif tur == "h2":
            g.append(f"<h3>{html.escape(b[1])}</h3>")
        elif tur == "p":
            o = b[2] if len(b) > 2 else {}
            stil = [f"margin-left:{o['girinti']}cm" if o.get("girinti") else "", "font-weight:bold" if o.get("b") else "",
                    "text-align:center" if o.get("c") else "text-align:justify", "margin-bottom:2pt" if o.get("kucuk_bosluk") else ""]
            g.append(f'<p style="{";".join(x for x in stil if x)}">{html.escape(b[1]).replace("  ", "&nbsp; ")}</p>')
        elif tur == "t":
            kol = "".join(f'<col style="width:{w}%">' for w in b[2])
            ayar_ = b[3] if len(b) > 3 else {}
            siki = ayar_.get("siki")
            sinif = " class=siki" if siki else " class=bolunur" if ayar_.get("bolunur") else ""
            yuk = None if siki else ayar_.get("satir_cm")
            tr = f'<tr style="height:{yuk}cm">' if yuk else "<tr>"
            g.append(f"<table{sinif}><colgroup>{kol}</colgroup>" + "".join(tr + "".join(_hucre_html(h) for h in satir) + "</tr>" for satir in b[1]) + "</table>")
        elif tur == "pb":
            g.append('<div class="pb"></div>')
        elif tur == "imza":
            ek = b[3] if len(b) > 3 else {}
            hucreler = [html.escape(x).replace(chr(10), '<br>') for x in b[1:3]]
            en_ = [f' style="width:{w}%"' for w in (IMZA_GENIS, 100 - IMZA_GENIS)] if _uzun_imza(b[1]) else ["", ""]
            if ek.get("sol_resim"):
                hucreler[0] += (f'<br><img src="data:image/png;base64,{base64.b64encode(ek["sol_resim"]).decode("ascii")}" alt="İmza" '
                                'style="max-width:6cm;max-height:2.2cm">' + (f'<br><small>{html.escape(ek["sol_not"])}</small>' if ek.get("sol_not") else ""))
            g.append('<table class="imza"><tr>' + "".join(f"<td{e}>{x}</td>" for e, x in zip(en_, hucreler)) + "</tr></table>")
        elif tur == "ikili":
            g.append('<table class="ikili"><tr>' + "".join(f"<td>{html.escape(x)}</td>" for x in b[1:3]) + "</tr></table>")
        elif tur == "antet":
            resim = lambda v: f'<img src="data:image/png;base64,{base64.b64encode(v).decode("ascii")}" alt="">' if v else ""
            g.append(f'<table class="antet"><tr><td class="r">{resim(b[1])}</td><td class="o">'
                     + "<br>".join(f'<span style="font-weight:normal">{html.escape(x)}</span>' if x.startswith("(") else html.escape(x)
                                   for x in b[2]) + f'</td><td class="r">{resim(b[3])}</td></tr></table>')
    return (f"<!DOCTYPE html><html lang='tr'><head><meta charset='utf-8'><title>{html.escape(baslik)}</title><style>"
            + _CSS.replace("{PUNTO}", str(PUNTO))
            + "</style></head><body><button class='yazdir' onclick='window.print()'>Yazdır / PDF olarak kaydet</button>"
            + "".join(g) + "</body></html>")


_CSS = (
    "@page{size:A4;margin:1.4cm 1.5cm 1.5cm 1.5cm;"
    "@bottom-center{content:\"Sayfa \" counter(page) \" / \" counter(pages);font-family:'Times New Roman',Times,serif;font-size:8pt;color:#444}}"
    "html,body,*{-webkit-print-color-adjust:exact;print-color-adjust:exact}"
    "body{font-family:'Times New Roman',Times,serif;font-size:{PUNTO}pt;line-height:1.25;color:#000;background:#fff;"
    "max-width:18cm;margin:1cm auto;padding:0 1cm}"
    "h2{text-align:center;font-size:13pt;margin:9pt 0 5pt;letter-spacing:.2pt}"
    "h3{font-size:{PUNTO}pt;margin:8pt 0 3pt;padding-bottom:1pt;border-bottom:1px solid #666}"
    "p{margin:0 0 2.5pt;orphans:3;widows:3}h2,h3{page-break-after:avoid;break-after:avoid}"
    "p:has(+table.imza),p:has(+p+table.imza){break-after:avoid}"
    "table{border-collapse:collapse;width:100%;margin:3pt 0 6pt;table-layout:fixed;page-break-inside:avoid;break-inside:avoid}"
    "table.bolunur{page-break-inside:auto;break-inside:auto}"
    "td{border:1px solid #000;padding:1.5pt 3pt;vertical-align:middle;line-height:1.15;overflow-wrap:break-word}tr{page-break-inside:avoid}"
    "table.siki{margin:2pt 0 3pt}table.siki td{padding:.3pt 3pt;line-height:1.05}"
    "table.imza{margin-top:6pt}table.imza td{border:0;width:50%;height:2.1cm;line-height:1.2}table.imza td:last-child{text-align:right}"
    "table.antet{margin:0 0 4pt}table.antet td{border:0;padding:0;vertical-align:middle}table.antet td.r{width:18%;text-align:center}"
    "table.antet td.o{text-align:center;font-weight:bold;line-height:1.25}table.antet img{max-width:2.6cm;max-height:2.3cm}"
    "table.ikili{margin:3pt 0}table.ikili td{border:0;font-weight:bold;padding:0}table.ikili td:last-child{text-align:right}"
    ".pb{page-break-after:always;break-after:page}.yazdir{position:fixed;top:8px;right:8px;font:14px sans-serif;padding:6px 14px}"
    "@media print{.yazdir{display:none}body{margin:0;padding:0;max-width:none}}@media screen{.pb{border-top:1px dashed #bbb;margin:18pt 0}}")


def _x(s):
    return html.escape(vt.denetim_karakterlerini_at(str(s or "")), quote=False)


def _run(metin, kalin=False, egik=False, punto=None):
    parcalar = str(metin or "").split("\n")
    ic = "".join(("<w:br/>" if i else "") + f'<w:t xml:space="preserve">{_x(p)}</w:t>' for i, p in enumerate(parcalar))
    ozellik = ("<w:b/>" if kalin else "") + ("<w:i/>" if egik else "") + (f'<w:sz w:val="{int(punto * 2)}"/>' if punto else "")
    return f"<w:r>{f'<w:rPr>{ozellik}</w:rPr>' if ozellik else ''}{ic}</w:r>"


def _par(metin, kalin=False, hizala="both", girinti=0.0, sonra=140, once=0, bagli=False, satir=None, punto=None):
    ind = f'<w:ind w:left="{int(girinti * 567)}"/>' if girinti else ""
    aralik = f' w:line="{satir}" w:lineRule="auto"' if satir else ""
    return (f'<w:p><w:pPr>{"<w:keepNext/>" if bagli else ""}<w:spacing w:before="{once}" w:after="{sonra}"{aralik}/>{ind}'
            f'<w:jc w:val="{hizala}"/></w:pPr>{_run(metin, kalin, punto=punto)}</w:p>')


BOLUNMEZ_SATIR = 48


def docx_gec(bloklar):
    return lambda: docx_yap(bloklar)


def docx_yap(bloklar):
    GEN = 10206
    g = []
    resimler = []

    def cizim(veri, en_cm, boy_cm):
        en, boy = _resim_boyutu(veri, en_cm, boy_cm)
        resimler.append(veri); no = len(resimler)
        cx, cy = int(en * 360000), int(boy * 360000)
        return (f'<w:r><w:drawing><wp:inline distT="0" distB="0" distL="0" distR="0"><wp:extent cx="{cx}" cy="{cy}"/>'
                f'<wp:docPr id="{no}" name="Resim {no}"/><a:graphic><a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/picture">'
                f'<pic:pic><pic:nvPicPr><pic:cNvPr id="{no}" name="resim{no}.png"/><pic:cNvPicPr/></pic:nvPicPr>'
                f'<pic:blipFill><a:blip r:embed="rIdR{no}"/><a:stretch><a:fillRect/></a:stretch></pic:blipFill>'
                f'<pic:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="{cx}" cy="{cy}"/></a:xfrm><a:prstGeom prst="rect"><a:avLst/></a:prstGeom></pic:spPr>'
                f'</pic:pic></a:graphicData></a:graphic></wp:inline></w:drawing></w:r>')

    for sira, b in enumerate(bloklar):
        tur = b[0]
        sonraki = bloklar[sira + 1][0] if sira + 1 < len(bloklar) else None
        if tur == "h":
            g.append(_par(b[1], True, "center", sonra=160, once=200, bagli=True))
        elif tur == "h2":
            g.append(_par(b[1], True, "left", sonra=80, once=160, bagli=True))
        elif tur == "p":
            o = b[2] if len(b) > 2 else {}
            g.append(_par(b[1], bool(o.get("b")), "center" if o.get("c") else "both", o.get("girinti") or 0,
                          sonra=40 if o.get("kucuk_bosluk") else 80, bagli=sonraki == "imza"))
        elif tur == "antet":
            yan, orta = int(GEN * 0.18), GEN - 2 * int(GEN * 0.18)
            ortala = '<w:vAlign w:val="center"/>'
            resim_h = lambda v: (f'<w:tc><w:tcPr><w:tcW w:w="{yan}" w:type="dxa"/>{ortala}</w:tcPr><w:p><w:pPr><w:keepNext/>'
                                 f'<w:spacing w:before="0" w:after="0"/><w:jc w:val="center"/></w:pPr>{cizim(v, 2.9, 2.5) if v else ""}</w:p></w:tc>')
            satirlar_ = "".join(_par(x, not x.startswith("("), "center", sonra=20, bagli=True, satir=252) for x in b[2])
            g.append(f'<w:tbl><w:tblPr><w:tblW w:w="{GEN}" w:type="dxa"/><w:tblLayout w:type="fixed"/>'
                     f'<w:tblCellMar><w:left w:w="0" w:type="dxa"/><w:right w:w="0" w:type="dxa"/></w:tblCellMar></w:tblPr><w:tblGrid>'
                     f'<w:gridCol w:w="{yan}"/><w:gridCol w:w="{orta}"/><w:gridCol w:w="{yan}"/></w:tblGrid><w:tr><w:trPr><w:cantSplit/></w:trPr>'
                     f'{resim_h(b[1])}<w:tc><w:tcPr><w:tcW w:w="{orta}" w:type="dxa"/>{ortala}</w:tcPr>{satirlar_}</w:tc>{resim_h(b[3])}</w:tr></w:tbl>')
            g.append(_par("", sonra=0, satir=140, bagli=True))
        elif tur == "ikili":
            hucre = lambda m, hiza: (f'<w:tc><w:tcPr><w:tcW w:w="{GEN // 2}" w:type="dxa"/></w:tcPr>'
                                     f'{_par(m, True, hiza, sonra=60, bagli=True)}</w:tc>')
            g.append(f'<w:tbl><w:tblPr><w:tblW w:w="{GEN}" w:type="dxa"/><w:tblLayout w:type="fixed"/></w:tblPr><w:tblGrid>'
                     f'<w:gridCol w:w="{GEN // 2}"/><w:gridCol w:w="{GEN // 2}"/></w:tblGrid><w:tr>'
                     f'{hucre(b[1], "left")}{hucre(b[2], "right")}</w:tr></w:tbl>')
            g.append(_par("", sonra=0, satir=120))
        elif tur == "pb":
            g.append('<w:p><w:pPr><w:pageBreakBefore/><w:spacing w:before="0" w:after="0" w:line="20" w:lineRule="exact"/></w:pPr></w:p>')
        elif tur == "imza":
            ek = b[3] if len(b) > 3 else {}
            sol_en = GEN * IMZA_GENIS // 100 if _uzun_imza(b[1]) else GEN // 2
            hucre = lambda m, hiza, resim=None, not_=None: (
                f'<w:tc><w:tcPr><w:tcW w:w="{sol_en if hiza == "left" else GEN - sol_en if sol_en != GEN // 2 else GEN // 2}" w:type="dxa"/></w:tcPr>{_par(m, False, hiza, sonra=0)}'
                + (f'<w:p><w:pPr><w:spacing w:before="0" w:after="0"/></w:pPr>{cizim(resim, 6.0, 2.2)}</w:p>' if resim else "")
                + (_par(not_, False, hiza, sonra=0) if not_ else "") + '</w:tc>')
            g.append(_par("", sonra=120, bagli=True))
            g.append(f'<w:tbl><w:tblPr><w:tblW w:w="{GEN}" w:type="dxa"/><w:tblLayout w:type="fixed"/></w:tblPr><w:tblGrid>'
                     f'<w:gridCol w:w="{sol_en}"/><w:gridCol w:w="{GEN - sol_en if sol_en != GEN // 2 else GEN // 2}"/></w:tblGrid><w:tr><w:trPr><w:trHeight w:val="1200"/><w:cantSplit/></w:trPr>'
                     f'{hucre(b[1], "left", ek.get("sol_resim"), ek.get("sol_not"))}{hucre(b[2], "right")}</w:tr></w:tbl>')
            g.append(_par("", sonra=0))
        elif tur == "t":
            gen = [int(GEN * w / sum(b[2])) for w in b[2]]
            satirlar = []
            siki = (b[3] if len(b) > 3 else {}).get("siki")
            yuk = None if siki else (b[3] if len(b) > 3 else {}).get("satir_cm")
            yuk_xml = f'<w:trHeight w:val="{int(yuk * 567)}" w:hRule="atLeast"/>' if yuk else ""
            butun = len(b[1]) <= BOLUNMEZ_SATIR and not (b[3] if len(b) > 3 else {}).get("bolunur")
            for no, satir in enumerate(b[1]):
                bagla = butun and no < len(b[1]) - 1
                hucreler, kol = [], 0
                for h in satir:
                    if not isinstance(h, dict):
                        h = {"m": h}
                    span = int(h.get("span") or 1)
                    w = sum(gen[kol:kol + span]); kol += span
                    hiza = "right" if h.get("sag") else "center" if h.get("c") else "left"
                    birles = '<w:vMerge w:val="restart"/>' if h.get("rowspan") else "<w:vMerge/>" if h.get("devam") else ""
                    yon = '<w:textDirection w:val="btLr"/>' if h.get("dikey") else ""
                    ic = _par(h.get("m"), bool(h.get("b")), hiza, h.get("girinti") or 0, sonra=0, bagli=bagla, satir=224 if siki else 240, punto=h.get("punto"))
                    if h.get("devam"):
                        ic = '<w:p><w:pPr><w:spacing w:before="0" w:after="0"/></w:pPr></w:p>'
                    elif h.get("alt") or h.get("alt_i"):
                        ek = (f'<w:r><w:br/></w:r>{_run(h["alt"])}' if h.get("alt") else "") + \
                             (f'<w:r><w:br/></w:r>{_run(h["alt_i"], egik=True)}' if h.get("alt_i") else "")
                        ic = ic.replace("</w:p>", ek + "</w:p>", 1)
                    hucreler.append(f'<w:tc><w:tcPr><w:tcW w:w="{w}" w:type="dxa"/>{f"<w:gridSpan w:val=\"{span}\"/>" if span > 1 else ""}{birles}'
                                    f'{"<w:shd w:val=\"clear\" w:color=\"auto\" w:fill=\"E8EDF3\"/>" if h.get("gri") else ""}'
                                    f'{"<w:noWrap/><w:tcMar><w:left w:w=\"0\" w:type=\"dxa\"/><w:right w:w=\"0\" w:type=\"dxa\"/></w:tcMar>" if h.get("punto") else ""}'
                                    f'{yon}<w:vAlign w:val="center"/></w:tcPr>'
                                    f'{ic}</w:tc>')
                satirlar.append(f"<w:tr><w:trPr><w:cantSplit/>{yuk_xml}</w:trPr>{''.join(hucreler)}</w:tr>")
            kenar = "".join(f'<w:{k} w:val="single" w:sz="6" w:space="0" w:color="000000"/>' for k in ("top", "left", "bottom", "right", "insideH", "insideV"))
            g.append(f'<w:tbl><w:tblPr><w:tblW w:w="{sum(gen)}" w:type="dxa"/><w:tblBorders>{kenar}</w:tblBorders><w:tblLayout w:type="fixed"/>'
                     f'<w:tblCellMar><w:top w:w="{5 if siki else 25}" w:type="dxa"/><w:left w:w="45" w:type="dxa"/><w:bottom w:w="{5 if siki else 25}" w:type="dxa"/>'
                     f'<w:right w:w="45" w:type="dxa"/></w:tblCellMar></w:tblPr>'
                     f'<w:tblGrid>{"".join(f"<w:gridCol w:w=\"{w}\"/>" for w in gen)}</w:tblGrid>{"".join(satirlar)}</w:tbl>')
            g.append(_par("", sonra=0, satir=80 if siki else 160))
    ns = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'
    ns_belge = (ns + ' xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"'
                ' xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing"'
                ' xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"'
                ' xmlns:pic="http://schemas.openxmlformats.org/drawingml/2006/picture"')
    belge = (f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><w:document {ns_belge}><w:body>{"".join(g)}'
             '<w:sectPr><w:footerReference w:type="default" r:id="rIdF1"/><w:pgSz w:w="11906" w:h="16838"/>'
             '<w:pgMar w:top="794" w:right="850" w:bottom="850" w:left="850" '
             'w:header="567" w:footer="567" w:gutter="0"/></w:sectPr></w:body></w:document>')
    k8 = '<w:r><w:rPr><w:sz w:val="16"/></w:rPr>'
    alan = lambda kod: (f'{k8}<w:fldChar w:fldCharType="begin"/></w:r>{k8}<w:instrText xml:space="preserve"> {kod} </w:instrText></w:r>'
                        f'{k8}<w:fldChar w:fldCharType="separate"/></w:r>{k8}<w:t>1</w:t></w:r>{k8}<w:fldChar w:fldCharType="end"/></w:r>')
    yazi = lambda m: f'<w:r><w:rPr><w:sz w:val="16"/></w:rPr><w:t xml:space="preserve">{m}</w:t></w:r>'
    alt = (f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><w:ftr {ns}><w:p><w:pPr><w:jc w:val="center"/><w:spacing w:after="0"/>'
           f'<w:rPr><w:sz w:val="16"/></w:rPr></w:pPr>{yazi("Sayfa ")}{alan("PAGE")}'
           f'{yazi(" / ")}{alan("NUMPAGES")}</w:p></w:ftr>')
    stil = (f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?><w:styles {ns}><w:docDefaults><w:rPrDefault><w:rPr>'
            '<w:rFonts w:ascii="Times New Roman" w:hAnsi="Times New Roman" w:cs="Times New Roman" w:eastAsia="Times New Roman"/>'
            f'<w:sz w:val="{PUNTO * 2}"/><w:szCs w:val="{PUNTO * 2}"/><w:lang w:val="tr-TR"/></w:rPr></w:rPrDefault><w:pPrDefault><w:pPr>'
            '<w:widowControl/><w:spacing w:after="80" w:line="252" w:lineRule="auto"/></w:pPr></w:pPrDefault></w:docDefaults>'
            '<w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/></w:style></w:styles>')
    tipler = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
              '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
              '<Default Extension="xml" ContentType="application/xml"/><Default Extension="png" ContentType="image/png"/>'
              '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
              '<Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/>'
              '<Override PartName="/word/footer1.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.footer+xml"/>'
              '<Override PartName="/docProps/core.xml" ContentType="application/vnd.openxmlformats-package.core-properties+xml"/></Types>')
    iliski = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
              '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>'
              '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/package/2006/relationships/metadata/core-properties" Target="docProps/core.xml"/></Relationships>')
    ozellik = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?><cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" '
               'xmlns:dc="http://purl.org/dc/elements/1.1/"><dc:creator>Okulist</dc:creator></cp:coreProperties>')
    belge_iliski = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                    '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>'
                    '<Relationship Id="rIdF1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/footer" Target="footer1.xml"/>'
                    + "".join(f'<Relationship Id="rIdR{i}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" '
                              f'Target="media/resim{i}.png"/>' for i in range(1, len(resimler) + 1)) + '</Relationships>')
    tampon = io.BytesIO()
    with zipfile.ZipFile(tampon, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", tipler)
        z.writestr("_rels/.rels", iliski)
        z.writestr("word/document.xml", belge)
        z.writestr("word/styles.xml", stil)
        z.writestr("word/footer1.xml", alt)
        z.writestr("docProps/core.xml", ozellik)
        z.writestr("word/_rels/document.xml.rels", belge_iliski)
        for i, veri in enumerate(resimler, 1):
            z.writestr(f"word/media/resim{i}.png", veri)
    return tampon.getvalue()
