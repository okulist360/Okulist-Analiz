# Tüm hakları Dijital Eğitim'e aittir.
import re
import unicodedata
from datetime import date

import kayit_belge as kb
import kayit_muhasebe as km
import kayit_vt as kv

METIN_AYAR, ODEME_AYAR = "hatirlatma_metni", "hatirlatma_odeme"
METIN_SINIRI, ODEME_SINIRI = 4000, 400
VARSAYILAN_METIN = (
    "Sayın {veli},\n\n"
    "Öğrencimiz {ogrenci} için düzenlenen ödeme planında, vadesi geçmiş ve kayıtlarımızda henüz ödenmemiş görünen taksitlerin dökümü "
    "aşağıda bilginize sunulmuştur.\n\n"
    "Ödemenizi yaptıysanız bu yazıyı dikkate almamanızı rica ederiz. Kayıtlarımızla aranızda bir farklılık olduğunu düşünüyorsanız ya da "
    "ödeme planı hakkında görüşmek isterseniz okulumuzun muhasebe birimiyle görüşebilirsiniz.\n\n"
    "İlginiz ve desteğiniz için teşekkür ederiz.")
VARSAYILAN_ODEME = "Ödemelerinizi okulumuzun muhasebe birimine ya da kurumumuzun banka hesabına yapabilirsiniz."
YER_TUTUCULAR = ("{veli}", "{ogrenci}", "{toplam}", "{okul}", "{tarih}")
_EK = (r"(?:l[ae]r|l[iu][kg]?|s[iu]z|c[iu]|s[ae]l|name|y?k[ae]n|[iu]?m|[iu]?n|[iu]z|[yns]?[aeiu]|[dt][aei]n?|[dt][iu]r|y?l[ae]|k[iu]|c[ae]|m[iu]s|s[ae]|"
       r"l[ae][nst]\w*|y[iu]z|y[iu]m|d[iu][kr]\w*)")
_kok = lambda *k: rf"\b(?:{'|'.join(k)})(?!at){_EK}{{0,7}}\b"
_HARIC = r"(?!ed[ei]|edip|et|icin\b|cizelge|numara|form|liste|sistem|ekran|program|defter|kart)"
_NOKTA = r"\.(?=\d)|(?<=\d)\.(?!\d)"
_AYRAC = rf"(?:[^\w.!?]|{_NOKTA})+"
_ARA = rf"(?:{_AYRAC}{_HARIC}\w+){{0,2}}{_AYRAC}"
_ARA5 = rf"(?:{_AYRAC}{_HARIC}\w+){{0,5}}{_AYRAC}"
_ARA3 = rf"(?:{_AYRAC}\w+){{0,3}}{_AYRAC}"
_ARA5_HEP = rf"(?:{_AYRAC}\w+){{0,5}}{_AYRAC}"
_ARA8 = rf"(?:{_AYRAC}{_HARIC}\w+){{0,8}}{_AYRAC}"
_CUMLE = rf"(?:[^.!?]|{_NOKTA})*?"
_TAKIBE = (r"(?:basl(?!ik|ig)|gec(?!ik)|al(?!t|ay|bum|fabe|erji)|kon(?!us|ser|fer|tr|tenj|ak|um|ya\b)|koy|ver(?!gi|im|iler(?!ek))|gi[dt]|dus(?!un(?!ce\b))|sevk|intikal|ugra|devr(?!ede(?:\b|ki|dir))(?:ed[ie]|et|ol|al))\w*")
_HAK = r"\bhak(?:k(?!inda)\w*|lar\w*|\b)"
_YASA = r"\b(?!(?:kanuni|yasal) (?:temsilci|vasi)(?!\w*miz))(?:yasa(?![km])|kanun|hukuk)\w*"
_YASA_ILE = (rf"(?:{_HAK}|\bislem|\byetki|\bhareket|\bgereken|\btakibat|\bsurec|\byol(?!cu)|\byaptirim|\btahsil|\bhesa[bp]\w* (?:sor|ver)|\btedbir|\bsorumlu"
             rf"|\bbasvur|\bgereg(?:i|ini|inin){_ARA}yap|\bceza|\bsonuc|\bonlem)")
_HAKKIMIZ = rf"(?:(?!\bhak(?:ki|lari)niz){_HAK}|\b(?:yasal|hukuki|kanuni|dava|talep|her turlu){_ARA}hak(?:k(?!inda)|lar|\b)\w*)"
_TEMSILCI = r"\b(?!yasal (?:temsilci|vasi)(?!ler\b|\w*miz|\w* ara)\w)"
_DERSE_ALINMA = r"\bders(?:ler)?(?:in)?e alinma\w*"
_ENGELLI = r"\b(?:izin ver(?:il)?m(?:e(?!si|k|li)|iy|ez)|engel(?!li)|yasak|mumkun (?:degil|olma)|durdur|son(?:a er| ver))"
YASAK_IFADELER = {
    "ihtar": _kok("ihtar", "ihbar") + r"|\bihtarat", "faiz": _kok("faiz"), "gecikme zammı": r"\bgecikme zam", "gecikme cezası": r"\bgecikme ceza", "gecikme tazminatı": r"\bgecikme tazminat", "yasal": _TEMSILCI + _kok("yasal") + r"|\byasal(?:islem|taki|yol)|\byasa yol",
    "hukuki": _kok("hukuk") + r"|\badli (?:makam|merci|yol|islem|takip|surec|kovusturma|sorusturma)", "cezai şart / müeyyide": r"\bcezai", "takibat": r"\btakibat",
    "kanuni yol": rf"\bkanuni(?:{_ARA5})taki[bp]|\bkanuni(?:{_ARA})(?:yol|islem|surec)",
    "yasa / kanun gereği işlem": rf"{_YASA}{_CUMLE}{_YASA_ILE}|{_YASA_ILE}{_CUMLE}{_YASA}", "haklarımız saklıdır": rf"{_HAKKIMIZ}{_CUMLE}\bsakli|\bsakli\w*{_CUMLE}{_HAKKIMIZ}|\bmahfuz|\bfazlaya iliskin(?:{_AYRAC}\w+){{0,4}}{_AYRAC}hak(?:k|lar|\b)",
    "suç duyurusu": r"\bsuc ?duyuru", "tebligat": r"\btebligat", "varlık şirketi": r"\bvarlik (?:yonetim\w* )?sirket",
    "kayıt silme": rf"\bkayd[iu](?!r)\w*{_ARA3}sil(?!g|ah|si|ik)\w*"
                   rf"|\bkayit(?!li)(?! (?:form|belge))\w*(?:{_AYRAC}\w+)?{_AYRAC}sil(?!g|ah|si|ik)\w*",
    "derse almama": r"\bders(?:ler)?(?:in)?e al(?:in)?(?:a?m(?:iy|az|ay(?![ia]\b)|ad|am)|masin(?:lar)?\b)"
                    rf"|{_DERSE_ALINMA}{_CUMLE}{_ENGELLI}|{_ENGELLI}{_CUMLE}{_DERSE_ALINMA}", "protesto": r"\bprotesto", "kanun yolu": r"\bkanun yol", "icra": _kok("icra") + r"|\bicrataki", "avukat": _kok("avukat"),
    "dava": _kok("dava"), "mahkeme": _kok("mahkeme"), "haciz": _kok("haciz") + r"|\bhacz", "gecikme bedeli / farkı": r"\bgecikme (?:bedel|fark)", "ödeme emri": r"\bodeme em(?:ri|irl)",
    "takip başlatma": rf"\btakibe{_ARA5_HEP}{_TAKIBE}|\btakib(?:ata|imiz\w*){_ARA}{_TAKIBE}"
                      rf"|\btaki[bp]\w*{_ARA8}basl(?!ik|ig)\w*|\b(?:hakkinizda|hakkinda|aleyhin\w*){_ARA5_HEP}taki[bp]\w*|\btaki[bp]\w* (?:dosya|masraf|yol(?!cu|da[sn]))\w*|\btaki[bp]\w*{_ARA}(?:islem|talep|taleb|aci(?!s)|aca|acm|ugra|bulun)\w*|(?<!basari )(?<!devam )(?<!devamsizlik )(?<!gelisim )(?<!etkinlik )(?<!ogrenci )(?<!servis )(?<!kurs )\b(?:taki(?:p|pler|bi|bine|be){_ARA}yap(?!abil|in\b|iniz)|taki[bp]\w*{_ARA}(?:gec(?!ik|en|mis)|ver[ie](?!le?r[ie])|al[iu]n|kon[ud]))\w*|\bilamsiz",
    "vekil": r"\bvekil(?:imiz|ler)", "arabulucu": r"\barabulucu", "noter": _kok("noter"), "temerrüt": r"\btemerru",
    "adliye / savcılık / yargı": _kok("adliye", "savci") + r"|(?<!\bon )" + _kok("yargi", "yargic", "yargitay"), "vade farkı": r"\bvade ?fark",
    "vekalet ücreti": r"\bvekalet ucret", "hakem heyeti": r"\bhakem heyet", "kara liste": r"\bkara liste",
}


def denetlenen(metin_, odeme_):
    return (metin_ or "") + " . " + (odeme_ or "")


def yabanci_harf(m):
    return any(c.isalpha() and "LATIN" not in unicodedata.name(c, "") for c in unicodedata.normalize("NFKD", m or ""))


YABANCI_HARF = "Yazıda Latin dışı harf var; lütfen Türkçe klavyeyle yeniden yazın."


def cok_uzun(metin_, odeme_):
    for ad, m, sinir in (("Yazı metni", metin_, METIN_SINIRI), ("Ödeme bilgisi satırı", odeme_, ODEME_SINIRI)):
        if len(m or "") > sinir:
            return f"{ad} çok uzun: en çok {sinir:,} karakter yazılabilir.".replace(",", ".")
    return None


def engel(metin_, odeme_):
    if ileti := cok_uzun(metin_, odeme_):
        return ileti
    cumle = [YABANCI_HARF] if yabanci_harf(denetlenen(metin_, odeme_)) else []
    if sozler := yasak_sozler(metin_):
        cumle.append(f"Hatırlatma yazısında şu sözler kullanılamaz: {sozler}. Bu sözlerin geçmediği nazik bir cümle yazın.")
    if sozler := yasak_sozler(odeme_):
        cumle.append(f"Ödeme satırında kullanılamayan söz geçiyor: {sozler}. Şube adında bu söz varsa şube adını yazmayın; banka adı, şube kodu ve IBAN yeterlidir.")
    return " ".join(cumle) or None


def metin(con):
    return (kv.ayar(con, METIN_AYAR) or "").strip() or VARSAYILAN_METIN


def odeme_satiri(con):
    v = kv.ayar(con, ODEME_AYAR)
    return VARSAYILAN_ODEME if v is None else v.strip()


def kaydet(con, k, metin_, odeme_):
    kv.izin_iste(k, "yonetim")
    metin_ = (metin_ or "").replace("\r\n", "\n").strip()
    if ileti := engel(metin_, odeme_):
        raise ValueError(ileti)
    kv.ayar_yaz(con, METIN_AYAR, None if metin_ == VARSAYILAN_METIN else metin_, (k or {}).get("ad"))
    kv.ayar_yaz(con, ODEME_AYAR, (odeme_ or "").strip(), (k or {}).get("ad"))


_GORUNMEZ = "[\u00a0\u202f\u2007\u00ad\u034f\u061c\u180e\u200b-\u200f\u202a-\u202e\u2060-\u2069\ufe00-\ufe0f\ufeff]"
_BENZER = str.maketrans("авеёкмнопрстухгіїјѕһԁԛԝүӏ" "αβεζηικμνορτυχωγϲσς", "abeekmhonpctyxriijshdqwyl" "abezhikmvoptuxwyccc")


def _sade(m):
    s = unicodedata.normalize("NFKD", re.sub(_GORUNMEZ, "", m or ""))
    s = "".join(c for c in s if not unicodedata.combining(c)).lower().replace("ı", "i").translate(_BENZER)
    s = re.sub(r"(?<=\w)[-‐–'’_](?=\w)", "", s)
    return " ".join(s.split())


def _bulunanlar(m):
    ayri = re.sub(rf"(?<=\w)(?:[-‐–'’_]|{_GORUNMEZ})+(?=\w)", " ", m or "")
    bitisik = re.sub(r"(?<=[^\W\d_])[.\-_*/](?=[^\W\d_])", "", m or "")
    sonuc = _ara(m)
    for diger in (ayri, bitisik):
        if diger != (m or ""):
            sonuc += [x for x in _ara(diger) if x[0] not in {a for a, _ in sonuc}]
    return sonuc


def _ara(m):
    ham = [w for w in re.split(r"\s+", re.sub(_GORUNMEZ, "", m or "")) if _sade(w)]
    sade = [_sade(w) for w in ham]
    s, bitis = " ".join(sade), []
    for w in sade:
        bitis.append((bitis[-1] + 1 if bitis else 0) + len(w))
    aralikli = re.sub(r"\b(?:\w[ .]){3,}\w\b", lambda x: re.sub("[ .]", "", x[0]), s)
    sonuc = []
    for ad, desen in YASAK_IFADELER.items():
        if x := re.search(desen, s):
            ilk, son = (next(i for i, b in enumerate(bitis) if b >= n) for n in (x.start() + 1, x.end()))
            sonuc.append((ad, " ".join(ham[ilk:son + 1]).strip(".,;:!?()“”\"'")))
        elif aralikli != s and re.search(desen, aralikli):
            sonuc.append((ad, ad))
    return sonuc


def yasak_ifadeler(m):
    return [ad for ad, _ in _bulunanlar(m)]


def yasak_sozler(m):
    return ", ".join(dict.fromkeys(f"“{soz}”" for _, soz in _bulunanlar(m)))


def uygunsuz(con):
    if ileti := cok_uzun(metin(con), odeme_satiri(con)):
        return f"{ileti} Yazı basılmadı; Kayıt ayarları › Sözleşme ve senet metni › “Veli borç hatırlatma yazısı”nı kısaltın."
    if yabanci_harf(denetlenen(metin(con), odeme_satiri(con))):
        return f"{YABANCI_HARF} Yazı basılmadı; Kayıt ayarları › Sözleşme ve senet metni › “Veli borç hatırlatma yazısı”nı düzeltin."
    sozler = yasak_sozler(denetlenen(metin(con), odeme_satiri(con)))
    return ("Hatırlatma yazısında kullanılamayan sözler var: " + sozler + ". Yazı basılmadı; Kayıt ayarları › Sözleşme ve senet metni › “Veli borç "
            "hatırlatma yazısı”nda metni gözden geçirin."
            + (" Söz ödeme satırındaki şube adındaysa şube adını yazmayın; banka adı, şube kodu ve IBAN yeterlidir." if yasak_sozler(odeme_satiri(con)) else "")) if sozler else None


def gecikmis_veliler(con, sirket_id, sube_idler=None, bugun=None):
    acik = km.taksit_durumu(con, sirket_id=sirket_id, yalniz_acik=True, sube_idler=sube_idler, bugun=bugun)
    g = acik[acik["gecikme"] > 0]
    veli = {}
    for vid, ad, ogr, kalan in zip(g["veli_id"].tolist(), g["veli"].tolist(), g["ogrenci"].tolist(), g["kalan"].tolist()):
        x = veli.setdefault(int(vid), [ad, {}, 0])
        x[1][ogr] = None
        x[2] += int(kalan)
    return sorted(((vid, f"{ad} · {', '.join(ogr)} · {kv.tl(t)} TL") for vid, (ad, ogr, t) in veli.items()), key=lambda t: t[1])


def _doldur(m, yer):
    for a, v in yer.items():
        m = m.replace("{" + a + "}", v)
    return m


def bloklar(con, sirket_id, veli_id, sube_idler=None, bugun=None):
    if engel := uygunsuz(con):
        raise ValueError(engel)
    bugun = bugun or date.today()
    acik = km.taksit_durumu(con, sirket_id=sirket_id, veli_id=veli_id, yalniz_acik=True, sube_idler=sube_idler, bugun=bugun.isoformat())
    g = acik[acik["gecikme"] > 0].sort_values(["vade", "ogrenci"])
    if g.empty:
        raise ValueError("Bu velinin geciken taksiti yok.")
    s = con.execute("SELECT su.id, su.sirket_id, COALESCE(NULLIF(su.okul_adi, ''), su.ad) AS okul, si.ad AS sirket FROM sozlesmeler so "
                    "JOIN subeler su ON su.id = so.sube_id JOIN sirketler si ON si.id = su.sirket_id WHERE so.id = ?",
                    [int(g["sozlesme_id"].iloc[0])]).fetchone()
    okul = s["okul"] or s["sirket"]
    toplam = int(g["kalan"].sum())
    ogrenciler = ", ".join(dict.fromkeys(g["ogrenci"]))
    yer = {"veli": g["veli"].iloc[0], "ogrenci": ogrenciler, "toplam": kv.tl(toplam) + " TL", "okul": okul, "tarih": kb.tr_tarih(bugun.isoformat())}
    B = lambda m: {"m": m, "b": True, "c": True, "gri": True}
    satir = [[B("Öğrenci"), B("Sözleşme No"), B("Taksit"), B("Vade"), B("Gecikme (gün)"), B("Ödenmemiş (TL)")]]
    for r in g.itertuples():
        satir.append([r.ogrenci, {"m": r.no or "", "c": True}, {"m": kb.sira_adi(int(r.sira)), "c": True}, {"m": kb.tr_tarih(r.vade), "c": True},
                      {"m": str(int(r.gecikme)), "c": True}, {"m": kv.tl(int(r.kalan)), "sag": True}])
    satir.append([{"m": "TOPLAM", "span": 5, "b": True}, {"m": kv.tl(toplam), "sag": True, "b": True}])
    bl = kb._belge_basligi("ÖDEME HATIRLATMASI", {"id": s["id"], "sirket_id": s["sirket_id"]}, s["sirket_id"], okul)
    bl.append(("p", f"Tarih: {yer['tarih']}", {}))
    for p in _doldur(metin(con), yer).split("\n\n"):
        if p.strip():
            bl.append(("p", p.strip(), {}))
    bl.append(("t", satir, [24, 16, 12, 14, 14, 20]))
    od = _doldur(odeme_satiri(con), yer)
    if od:
        bl.append(("p", od, {}))
    bl.append(("imza", "", f"Saygılarımızla,\n{okul}"))
    return bl


def toplu_bloklar(con, sirket_id, veli_idler, sube_idler=None, bugun=None, ilerleme=None):
    bl = []
    for i, vid in enumerate(veli_idler):
        if bl:
            bl.append(("pb",))
        bl += bloklar(con, sirket_id, vid, sube_idler, bugun)
        if ilerleme:
            ilerleme(i + 1, len(veli_idler))
    return bl
