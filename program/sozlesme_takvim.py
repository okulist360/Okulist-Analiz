"""Sözleşme ve kira takvimi – hesap ve kayıt (Okulist Analiz; V.1.2). Tüm hakları Dijital Eğitim'e aittir.

Kurumun yinelenen sözleşmeleri (kira, bakım, servis, yemek, lisans, sigorta …): başlangıç / bitiş, artış tarihi ve kuralı, bugünkü bedel.
- Hatırlatma: bitişe ya da artışa `uyari_gun` gün (varsayılan 60) kala; tarihi geçen kayıt “süresi doldu” / “artış tarihi geçti”.
- Beklenen yeni bedel = bedel × (1 + oran). Oran elle girilir (TÜFE dahil); program hiçbir yerden oran almaz.
- “Yenilendi”: yeni dönem YENİ satırdır, eskisi geçmişte kalır (zincir). Silme yoktur; kapatılır (nedeniyle).
- Bütçeye yalnız bilgi verir; planı ve bütçe tablosunu değiştirmez.
Tutarlar kuruş (tamsayı), KDV hariç. Kimlik numarası alanı yoktur; serbest metinlerdeki TC kimlik numarası gizlenir.
Kredi ve finansal kiralama burada izlenmez.
"""
from datetime import date, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal

import pandas as pd

import donem as dn
import gruplama as g
import veritabani as vt

TURLER = {"kira": "Kira", "bakim": "Bakım", "servis": "Servis", "yemek": "Yemek", "lisans": "Lisans / yazılım", "sigorta": "Sigorta", "diger": "Diğer"}
TUR_GRUBU = {"kira": g.KIRA, "bakim": g.TAMIR, "servis": g.ULASIM, "yemek": g.YEME, "lisans": g.BILISIM, "sigorta": g.FINANS, "diger": g.DIGER}
KURALLAR = {"oran": "Sabit oran", "tufe": "TÜFE (12 aylık ortalama)", "yok": "Artış yok / belli değil"}
DONEMLER = {"aylik": "Aylık", "yillik": "Yıllık"}
KAPANIS = ("Sona erdi, yenilenmeyecek", "Yanlış kayıt")
GERI_ALINDI = "Yanlış yenileme"          # “Yenilemeyi geri al” ile kapanan dönem (listeden seçilmez, yeniden açılmaz)
UYARI_AYARI, UYARI_GUN = "sozlesme_uyari_gun", 60
ACIK, YENILENDI, KAPANDI = "acik", "yenilendi", "kapandi"
DOLDU, GECTI, YAKLASIYOR, SURUYOR = "doldu", "artis_gecti", "yaklasiyor", "suruyor"          # açık kaydın durumu; önem sırasıyla
_SIRA = {DOLDU: 0, GECTI: 1, YAKLASIYOR: 2, SURUYOR: 3}
ALANLAR = ("ad", "tur", "karsi_taraf", "birim", "baslangic", "bitis", "artis_tarihi", "artis_kurali", "artis_orani", "artis_notu", "bedel",
           "bedel_donem", "grup")


class Hata(ValueError):
    """Kullanıcıya gösterilecek ileti."""


def uyari_gun(con):
    try:
        return max(1, min(365, int(vt.ayar_oku(con, UYARI_AYARI))))
    except (TypeError, ValueError):
        return UYARI_GUN


def uyari_gun_yaz(con, gun):
    onceki = uyari_gun(con)
    if int(gun) != onceki:
        vt.ayar_yaz(con, UYARI_AYARI, str(int(gun)))
        vt.gunluk(con, "Sözleşme takvimi: hatırlatma günü", None, onceki, int(gun), commit=False)
        con.commit()


# ---------------------------------------------------------------- hesap
def beklenen_bedel(s):
    """Artıştan sonraki bedel (kuruş); kural ya da oran yoksa None."""
    if s["artis_kurali"] == "yok" or s["artis_orani"] is None or pd.isna(s["artis_orani"]):
        return None
    return int((Decimal(int(s["bedel"])) * (100 + Decimal(str(s["artis_orani"]))) / 100).quantize(Decimal(1), ROUND_HALF_UP))


def artis_gunu(s):
    """Yeni bedelin geçerli olacağı ilk gün: artış tarihi; yoksa bitişin ertesi günü; o da yoksa None."""
    if s["artis_tarihi"]:
        return date.fromisoformat(s["artis_tarihi"])
    return date.fromisoformat(s["bitis"]) + timedelta(days=1) if s["bitis"] else None


def donem_etkisi(s, donem, bas_ay):
    """Artışın bir hesap dönemine etkisi. Artış ayı tam ay sayılır; başlangıçtan önceki aylar sayılmaz; sözleşmenin yenilenip süreceği varsayılır.
    Yıllık bedel aylara eşit yayılır. Dönen: {ay_eski, ay_yeni, etki, toplam} (kuruş) ya da beklenen bedel / artış günü yoksa None."""
    yeni, gun = beklenen_bedel(s), artis_gunu(s)
    if yeni is None or gun is None:
        return None
    aylar = [a for a in dn.aylar(donem, bas_ay) if a >= s["baslangic"][:7]]
    ay_yeni = sum(a >= gun.isoformat()[:7] for a in aylar)
    ay_eski = len(aylar) - ay_yeni
    bol = 12 if s["bedel_donem"] == "yillik" else 1
    kurus = lambda x: int((Decimal(x) / bol).quantize(Decimal(1), ROUND_HALF_UP))
    return {"ay_eski": ay_eski, "ay_yeni": ay_yeni, "etki": kurus(ay_yeni * (yeni - s["bedel"])),
            "toplam": kurus(ay_eski * s["bedel"] + ay_yeni * yeni)}


def durum(s, bugun, gun_siniri=UYARI_GUN):
    """(durum kodu, ekrandaki metin). Geçmiş kayıtta kod kaydın kendi durumudur."""
    if s["durum"] == YENILENDI:
        return YENILENDI, "Yenilendi"
    if s["durum"] == KAPANDI:
        return KAPANDI, s["kapanis_nedeni"] or "Kapatıldı"
    kalan = lambda t: (date.fromisoformat(t) - bugun).days if t else None
    bitis, artis = kalan(s["bitis"]), kalan(s["artis_tarihi"])
    if bitis is not None and bitis < 0:
        return DOLDU, f"Süresi doldu ({-bitis} gün önce)"
    if artis is not None and artis < 0:
        return GECTI, f"Artış tarihi geçti ({-artis} gün önce)"
    yakin = sorted((k, ad) for k, ad in ((bitis, "Bitiş"), (artis, "Artış")) if k is not None and k <= gun_siniri)
    if yakin:
        k, ad = yakin[0]
        return YAKLASIYOR, f"{ad} bugün" if k == 0 else f"{'Bitişe' if ad == 'Bitiş' else 'Artışa'} {k} gün"
    return SURUYOR, "Sürüyor"


# ---------------------------------------------------------------- kayıt
def _temiz(metin, en_cok=200):
    return (vt.kimlik_no_maskele(" ".join(str(metin or "").split())) or "")[:en_cok]


def _denetle(v):
    k = {a: v.get(a) for a in ALANLAR}
    for a in ("ad", "karsi_taraf", "artis_notu"):
        k[a] = _temiz(k[a])
    if not k["ad"]:
        raise Hata("Sözleşmenin adını yazın (ör. Okul binası kirası).")
    if k["tur"] not in TURLER or k["artis_kurali"] not in KURALLAR or k["bedel_donem"] not in DONEMLER:
        raise Hata("Tür, artış kuralı ya da bedel dönemi seçilmedi.")
    for a in ("baslangic", "bitis", "artis_tarihi"):
        k[a] = k[a].isoformat() if isinstance(k[a], date) else (k[a] or None)
    if not k["baslangic"]:
        raise Hata("Başlangıç tarihini girin.")
    if k["bitis"] and k["bitis"] < k["baslangic"]:
        raise Hata("Bitiş tarihi başlangıçtan önce olamaz.")
    if k["artis_tarihi"] and k["artis_tarihi"] <= k["baslangic"]:
        raise Hata("Yenileme / artış tarihi başlangıçtan sonra olmalıdır.")
    if not k["bedel"] or int(k["bedel"]) <= 0:
        raise Hata("Bugünkü bedeli girin (KDV hariç).")
    k["bedel"] = int(k["bedel"])
    if k["artis_kurali"] == "yok":
        k["artis_orani"] = None
    elif k["artis_orani"] is not None:
        k["artis_orani"] = float(k["artis_orani"])
        if not 0 <= k["artis_orani"] <= 500:
            raise Hata("Artış oranı 0 ile 500 arasında olmalıdır.")
    k["birim"], k["grup"] = k["birim"] or None, k["grup"] or None
    return k


def tarih_uyarisi(bitis, artis):
    """Artış tarihi bitişin ertesi gününden de sonraysa uyarı metni (engellemez); yoksa None."""
    b, a = (x.isoformat() if isinstance(x, date) else x or None for x in (bitis, artis))
    if b and a and date.fromisoformat(a) > date.fromisoformat(b) + timedelta(days=1):
        return "Yenileme / artış tarihi, bitiş tarihinden sonraki bir güne düşüyor. Tarihleri denetleyin."
    return None


def _ozet(s):
    bedel = f"{int(s['bedel']) / 100:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"{s['baslangic']} – {s['bitis'] or '…'} · {bedel} TL {DONEMLER[s['bedel_donem']].lower()} · artış {s['artis_tarihi'] or '-'}"


def _yaz(con, k, zincir=None, onceki=None):
    simdi = datetime.now().isoformat(timespec="seconds")
    no = con.execute(f"INSERT INTO kurum_sozlesmeleri ({', '.join(ALANLAR)}, zincir, onceki_id, durum, olusturma, degisme) "
                     f"VALUES ({', '.join('?' for _ in ALANLAR)}, ?, ?, ?, ?, ?)", [*(k[a] for a in ALANLAR), zincir, onceki, ACIK, simdi, simdi]).lastrowid
    if zincir is None:
        con.execute("UPDATE kurum_sozlesmeleri SET zincir = id WHERE id = ?", [no])
    return no


def getir(con, no):
    im = con.execute("SELECT * FROM kurum_sozlesmeleri WHERE id = ?", [no])
    r = im.fetchone()
    if r is None:
        raise Hata("Sözleşme bulunamadı; sayfayı yenileyin.")
    return dict(zip([c[0] for c in im.description], r))


def _acik(con, no):
    s = getir(con, no)
    if s["durum"] != ACIK:
        raise Hata("Bu sözleşme geçmişte; değiştirilemez. Sayfayı yenileyin.")
    return s


def _islem(con, is_):
    """Tek işlem: hata olursa hiçbir şey yazılmaz."""
    con.commit()
    con.execute("BEGIN IMMEDIATE")
    try:
        sonuc = is_()
        con.commit()
    except BaseException:
        con.rollback()
        raise
    try:
        vt.yedekle(con)          # elle girilen bilgi: günün yedek dosyasına da yazılır
    except Exception:            # yedek yazılamasa da kayıt geçerlidir
        pass
    return sonuc


def kaydet(con, veri, no=None):
    """Yeni sözleşme ya da açık sözleşmenin düzeltilmesi. Dönen: kayıt numarası."""
    k = _denetle(veri)

    def is_():
        if no is None:
            yeni = _yaz(con, k)
            vt.gunluk(con, "Sözleşme takvimi: kayıt", k["ad"], None, _ozet(k), commit=False)
            return yeni
        eski = _acik(con, no)
        con.execute(f"UPDATE kurum_sozlesmeleri SET {', '.join(a + ' = ?' for a in ALANLAR)}, degisme = ? WHERE id = ?",
                    [*(k[a] for a in ALANLAR), datetime.now().isoformat(timespec="seconds"), no])
        vt.gunluk(con, "Sözleşme takvimi: düzeltme", k["ad"], _ozet(eski), _ozet(k), commit=False)
        return no
    return _islem(con, is_)


def yenile(con, no, veri):
    """“Yenilendi”: yeni dönem ve yeni bedel yeni satır olur; eskisi yeni başlangıçtan önceki güne kadar geçerli sayılıp geçmişte kalır."""
    def is_():
        eski = _acik(con, no)
        k = _denetle({**{a: eski[a] for a in ALANLAR}, **veri})
        if k["baslangic"] <= eski["baslangic"]:
            raise Hata("Yeni dönemin başlangıcı, önceki dönemin başlangıcından sonra olmalıdır.")
        son = (date.fromisoformat(k["baslangic"]) - timedelta(days=1)).isoformat()
        con.execute("UPDATE kurum_sozlesmeleri SET durum = ?, gecerli_son = ?, degisme = ? WHERE id = ?",
                    [YENILENDI, son, datetime.now().isoformat(timespec="seconds"), no])
        yeni = _yaz(con, k, eski["zincir"], no)
        vt.gunluk(con, "Sözleşme takvimi: yenilendi", k["ad"], _ozet(eski), _ozet(k), commit=False)
        return yeni
    return _islem(con, is_)


def kapat(con, no, neden):
    if neden not in KAPANIS:
        raise Hata("Kapatma nedenini seçin.")

    def is_():
        s = _acik(con, no)
        con.execute("UPDATE kurum_sozlesmeleri SET durum = ?, kapanis_nedeni = ?, degisme = ? WHERE id = ?",
                    [KAPANDI, neden, datetime.now().isoformat(timespec="seconds"), no])
        vt.gunluk(con, "Sözleşme takvimi: kapatıldı", s["ad"], None, neden, commit=False)
    _islem(con, is_)


def yenilemeyi_geri_al(con, no):
    """Yanlış girilen “Yenilendi”: önceki dönem yeniden açık olur; yanlış dönem silinmez, geçmişte “Yanlış yenileme” nedeniyle kapalı kalır."""
    def is_():
        s = _acik(con, no)
        eski = getir(con, s["onceki_id"]) if s["onceki_id"] else None
        if not eski or eski["durum"] != YENILENDI:
            raise Hata("Bu sözleşmenin geri alınacak yenilemesi yok.")
        simdi = datetime.now().isoformat(timespec="seconds")
        con.execute("UPDATE kurum_sozlesmeleri SET durum = ?, kapanis_nedeni = ?, degisme = ? WHERE id = ?", [KAPANDI, GERI_ALINDI, simdi, no])
        con.execute("UPDATE kurum_sozlesmeleri SET durum = ?, gecerli_son = NULL, degisme = ? WHERE id = ?", [ACIK, simdi, eski["id"]])
        vt.gunluk(con, "Sözleşme takvimi: yenileme geri alındı", s["ad"], _ozet(s), _ozet(eski), commit=False)
        return eski["id"]
    return _islem(con, is_)


def yeniden_ac(con, no):
    def is_():
        s = getir(con, no)
        if s["durum"] != KAPANDI:
            raise Hata("Yalnız kapatılmış sözleşme yeniden açılır.")
        if s["kapanis_nedeni"] == GERI_ALINDI:
            raise Hata("Geri alınan yenileme yeniden açılmaz; açık sözleşmede “Yenilendi” ile doğru dönemi girin.")
        con.execute("UPDATE kurum_sozlesmeleri SET durum = ?, kapanis_nedeni = NULL, degisme = ? WHERE id = ?",
                    [ACIK, datetime.now().isoformat(timespec="seconds"), no])
        vt.gunluk(con, "Sözleşme takvimi: yeniden açıldı", s["ad"], commit=False)
    _islem(con, is_)


# ---------------------------------------------------------------- listeler
def liste(con, birimler=(), bugun=None, gecmis=False):
    """Açık sözleşmeler (önce süresi dolan / yaklaşan) ya da geçmiştekiler. Kurum geneli kayıt (şubesiz) her süzgeçte görünür."""
    bugun, sinir = bugun or date.today(), uyari_gun(con)
    kosul, p = ("durum <> ?" if gecmis else "durum = ?"), [ACIK]
    if birimler:
        kosul += f" AND (birim IS NULL OR birim IN ({', '.join('?' for _ in birimler)}))"
        p += list(birimler)
    im = con.execute(f"SELECT * FROM kurum_sozlesmeleri WHERE {kosul} ORDER BY id", p)
    adlar = [c[0] for c in im.description]
    sonuc = []
    for r in im.fetchall():
        s = dict(zip(adlar, r))
        s["durum_kodu"], s["durum_metni"] = durum(s, bugun, sinir)
        s["yeni_bedel"] = beklenen_bedel(s)
        sonuc.append(s)
    if gecmis:
        return sorted(sonuc, key=lambda s: (s["zincir"] or 0, s["baslangic"]), reverse=True)
    return sorted(sonuc, key=lambda s: (_SIRA[s["durum_kodu"]], min(t for t in (s["bitis"], s["artis_tarihi"], "9999") if t), s["ad"]))


def uyarilar(con, birimler=(), bugun=None):
    """Ana sayfa: süresi dolan, artış tarihi geçen ve yaklaşan açık sözleşmeler."""
    return [s for s in liste(con, birimler, bugun) if s["durum_kodu"] != SURUYOR]


def gerceklesen(con, grup, birim=None, bugun=None):
    """Son 12 TAM ayda aynı gider grubunun faturalardan gerçekleşeni (KDV hariç, TL): (tutar, ilk ay, son ay). Firma eşleşmesi aranmaz."""
    bugun = bugun or date.today()
    bit = bugun.replace(day=1)
    bas = bit.replace(year=bit.year - 1)
    t = con.execute("SELECT SUM(tl_net_tutar) FROM satirlar WHERE analiz = 1 AND grup = ? AND tarih >= ? AND tarih < ?" + (" AND birim = ?" if birim else ""),
                    [grup, bas.isoformat(), bit.isoformat(), *([birim] if birim else [])]).fetchone()[0]
    return float(t or 0), bas.isoformat()[:7], (bit - timedelta(days=1)).isoformat()[:7]


def butce_onerisi(con, birim, donem, bas_ay):
    """Bir şubenin (ve kurum geneli) açık sözleşmelerinin o hesap dönemindeki artış etkisi: [(sözleşme, etki)]. Yalnız bilgi."""
    return [(s, e) for s in liste(con, (birim,) if birim else ()) if (e := donem_etkisi(s, donem, bas_ay)) and e["ay_yeni"]]
