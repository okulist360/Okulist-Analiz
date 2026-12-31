# Tüm hakları Dijital Eğitim'e aittir.
import re
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation

import pandas as pd
import pandas_ayar

import irsaliye_parser as ip
import kayit_muhasebe as km
import kayit_vt as kv
import veritabani as vt
from kayit_sozlesme import Hata
import maliyet as maliyet_cekirdegi
from stok import YONTEMLER, _A, _fis_yaz, _tarih, _temiz, butun

BINDE = ip.BINDE
FIYAT_BIRIMI = ip.FIYAT_BIRIMI
KATEGORILER = {"gida": "Gıda", "sarf": "Temizlik / sarf"}
BIRIMLER = {"kg": "kg", "lt": "litre", "adet": "adet"}
BIRIM_KODU = {"kg": "KGM", "lt": "LTR", "adet": "C62"}
KAYNAKLAR = {"e_irsaliye": "e-İrsaliye", "elle": "Elle girildi", "kagit": "Kâğıt irsaliye", "fatura": "Fatura", "acilis": "Açılış sayımı"}
DURUMLAR = {"bekliyor": "Onay bekliyor", "onayli": "Stoğa alındı", "iptal": "İptal"}
HAREKET_ADI = {"giris": "Mal kabul", "acilis": "Açılış sayımı"}
FIYAT_KAYNAKLARI = {"belge": "irsaliyedeki fiyat", "tedarikci": "bu tedarikçiden son alış", "malzeme": "malzemenin son fiyatı",
                    "yok": "fiyatı bekliyor", "elle": "elle girildi", "acilis": "açılış fiyatı"}
EN_COK_MIKTAR = 10 ** 9
MALZEME_SUTUNLARI = ["Malzeme", "Kategori", "Grup", "Birim", "Asgari stok"]
MALZEME_ORNEKLERI = [["Dana kıyma", "Gıda", "Et", "kg", 10], ["Ayçiçek yağı", "Gıda", "Yağ", "lt", 20], ["Yumurta", "Gıda", "Kahvaltılık", "adet", 300],
                     ["Bulaşık deterjanı", "Temizlik / sarf", "Temizlik", "kg", 0]]


def _ondalik(v, ad, miktar=False):
    import dosya_aktar as da
    try:
        return da.ondalik(v, miktar=miktar)
    except (ValueError, InvalidOperation):
        if miktar and "." in str(v):
            raise Hata(f"{ad}: “{v}” okunamadı. {da.MIKTAR_ILETISI}") from None
        raise Hata(f"{ad} sayı olmalı (Türkçe yazım: nokta binlik, virgül ondalık – 1.234,5).") from None


def miktar_oku(v, ad="Miktar", sifir=False):
    d = _ondalik(v, ad, miktar=True)
    b = int((d * BINDE).to_integral_value(rounding="ROUND_HALF_UP"))
    if b < 0 or (b == 0 and not sifir):
        raise Hata(f"{ad} sıfırdan büyük olmalı.")
    if b > EN_COK_MIKTAR:
        raise Hata(f"{ad} çok büyük.")
    return b


def miktar_yaz(b, birim=None):
    b = int(b or 0)
    tam, kesir = divmod(abs(b), BINDE)
    s = f"{tam:,}".replace(",", ".") + (("," + f"{kesir:03d}".rstrip("0")) if kesir else "")
    return ("-" if b < 0 else "") + s + (f" {BIRIMLER.get(birim, birim)}" if birim else "")


def fiyat_oku(v, ad="Birim fiyat"):
    d = _ondalik(v, ad)
    if d < 0:
        raise Hata(f"{ad} eksi olamaz.")
    f = int((d * FIYAT_BIRIMI).to_integral_value(rounding="ROUND_HALF_UP"))
    if f > 10 ** 12:
        raise Hata(f"{ad} çok büyük.")
    return f


def fiyat_tl(f):
    return (f or 0) / FIYAT_BIRIMI


def deger_hesapla(miktar, fiyat):
    return (int(miktar) * int(fiyat) + 500_000) // 1_000_000


def birim_fiyat(deger, miktar):
    return (int(deger) * 1_000_000 + int(miktar) // 2) // int(miktar) if miktar else 0


def carpan_oku(v, ad="Çarpan"):
    d = _ondalik(v, ad, miktar=True)
    c = int((d * BINDE).to_integral_value(rounding="ROUND_HALF_UP"))
    if c <= 0:
        raise Hata(f"{ad} sıfırdan büyük olmalı (belgedeki 1 birim, kartın biriminde kaç eder?).")
    if c > 10 ** 8:
        raise Hata(f"{ad} çok büyük.")
    return c


def yontem(con):
    y = kv.ayar(con, "ym_yontem", "ortalama")
    return y if y in YONTEMLER else "ortalama"


@butun
def yontem_degistir(con, k, yeni):
    kv.izin_iste(k, "yonetim_yaz"); kv.modul_gerekli(2)
    if yeni not in YONTEMLER:
        raise Hata("Yöntem geçersiz.")
    eski = yontem(con)
    if eski == yeni:
        return
    for s in con.execute("SELECT depo_id, malzeme_id, deger FROM ym_stok").fetchall():
        kt = con.execute("SELECT id, deger FROM ym_katman WHERE depo_id = ? AND malzeme_id = ? AND kalan > 0 ORDER BY tarih, id", [s["depo_id"], s["malzeme_id"]]).fetchall()
        toplam = sum(x["deger"] for x in kt)
        if not kt or toplam == s["deger"]:
            continue
        kalan = s["deger"]
        for i, x in enumerate(kt):
            pay = kalan if i == len(kt) - 1 else (int(round(s["deger"] * x["deger"] / toplam)) if toplam else s["deger"] // len(kt))
            pay = max(0, min(pay, kalan))
            con.execute("UPDATE ym_katman SET deger = ? WHERE id = ?", [pay, x["id"]])
            kalan -= pay
    con.execute("INSERT INTO ayar (anahtar, deger) VALUES ('ym_yontem', ?) ON CONFLICT(anahtar) DO UPDATE SET deger = excluded.deger", [yeni])
    kv.gunluk(con, k["ad"], "Yemekhane maliyet yöntemi değişti", "ym_yontem", YONTEMLER[eski], YONTEMLER[yeni])
    con.commit()


def hesaplar(con):
    stok_h = _A(con, "luca_ym_stok", "150")
    gider = _A(con, "luca_ym_gider", "740")
    return {"stok": stok_h, "gider": gider, "sarf_gider": _A(con, "luca_ym_sarf_gider", gider),
            "fazla": _A(con, "luca_sayim_fazla", "397"), "noksan": _A(con, "luca_sayim_noksan", "197")}


@butun
def hesap_kaydet(con, k, stok_kodu, gider_kodu, sarf_gider_kodu):
    kv.izin_iste(k, "yemekhane_muhasebe")
    for anahtar, deger in (("luca_ym_stok", stok_kodu), ("luca_ym_gider", gider_kodu), ("luca_ym_sarf_gider", sarf_gider_kodu)):
        deger = _temiz(deger, 30)
        if deger and not all(c.isdigit() or c in ". " for c in deger):
            raise Hata("Hesap kodu yalnız rakam ve nokta içerir (örn. 150.01).")
        eski = kv.ayar(con, anahtar) or ""
        if eski != deger:
            con.execute("INSERT INTO ayar (anahtar, deger) VALUES (?, ?) ON CONFLICT(anahtar) DO UPDATE SET deger = excluded.deger", [anahtar, deger])
            kv.gunluk(con, k["ad"], "Yemekhane hesap kodu değişti", anahtar, eski, deger)
    con.commit()


class _Iceriden:
    def __repr__(self):
        return "ICERIDEN"


ICERIDEN = _Iceriden()


def _okuyan(k, izin="yemekhane_gor"):
    if k is ICERIDEN:
        return None
    if not k:
        raise Hata("Bu bilgi kullanıcı belirtilmeden okunamaz (yetki denetimi).")
    kv.izin_iste(k, izin)
    return k


def depolar(con, sirket_id, k=None, hepsi=False, kip=None):
    k = _okuyan(k)
    kisit = kv.sube_kisiti(con, k) if k else None
    r = con.execute("SELECT d.*, s.ad AS sube FROM ym_depolar d LEFT JOIN subeler s ON s.id = d.sube_id WHERE d.sirket_id = ?"
                    + ("" if hepsi else " AND d.aktif = 1") + " ORDER BY d.ad", [sirket_id]).fetchall()
    return [x for x in r if (kisit is None or x["sube_id"] is None or x["sube_id"] in kisit) and (kip is None or depo_kipi(x) == kip)]


def _depo(con, k, depo_id, sirket_id=None):
    kv.izin_iste(k, "yemekhane_gor")
    d = con.execute("SELECT * FROM ym_depolar WHERE id = ?", [depo_id]).fetchone() if depo_id else None
    if not d or (sirket_id and d["sirket_id"] != sirket_id):
        raise Hata("Depo bulunamadı. Yemekhane › Ayarlar'dan depoyu tanımlayın.")
    kv.sube_izni_iste(con, k, d["sube_id"])
    return d


@butun
def depo_kaydet(con, k, sirket_id, ad, sube_id=None, depo_id=None, aktif=True, kip=None):
    kv.izin_iste(k, "yemekhane_muhasebe")
    if kip is not None and kip not in KIPLER:
        raise Hata("Yemeğin nereden geldiğini seçin.")
    ad = _temiz(ad, 60)
    if not ad:
        raise Hata("Depo adı boş olamaz.")
    if sube_id and not con.execute("SELECT 1 FROM subeler WHERE id = ? AND sirket_id = ?", [sube_id, sirket_id]).fetchone():
        raise Hata("Şube bu şirkete ait değil.")
    if depo_id:
        d = _depo(con, k, depo_id, sirket_id)
        if not aktif and con.execute("SELECT 1 FROM ym_stok WHERE depo_id = ? AND miktar > 0", [depo_id]).fetchone():
            raise Hata("İçinde mal duran depo kapatılamaz.")
        kip = kip or depo_kipi(d)
        if kip == "hazir" and depo_kipi(d) != "hazir" and con.execute("SELECT 1 FROM ym_stok WHERE depo_id = ? AND miktar > 0", [depo_id]).fetchone():
            raise Hata("İçinde mal duran mutfak hazır yemeğe çevrilemez; önce depodaki malı çıkışla, aktarmayla ya da sayımla sıfırlayın.")
        con.execute("UPDATE ym_depolar SET ad = ?, sube_id = ?, aktif = ?, kip = ? WHERE id = ?", [ad, sube_id or None, int(bool(aktif)), kip, depo_id])
        kv.gunluk(con, k["ad"], "Yemekhane deposu değişti", f"depo #{depo_id}", d["ad"], ad)
    else:
        con.execute("INSERT INTO ym_depolar (sirket_id, sube_id, ad, aktif, zaman, kip) VALUES (?, ?, ?, 1, ?, ?)", [sirket_id, sube_id or None, ad, kv.simdi(), kip or "stok"])
        depo_id = con.execute("SELECT last_insert_rowid()").fetchone()[0]
        kv.gunluk(con, k["ad"], "Yemekhane deposu eklendi", f"depo #{depo_id}", None, ad)
    con.commit()
    return depo_id


@butun
def depolari_subelerden_ac(con, k, sirket_id):
    kv.izin_iste(k, "yemekhane_muhasebe")
    var = {d["sube_id"] for d in depolar(con, sirket_id, ICERIDEN, hepsi=True)}
    subeler = con.execute("SELECT id, ad FROM subeler WHERE sirket_id = ? AND aktif = 1 ORDER BY ad", [sirket_id]).fetchall()
    yeni = [(s["id"], f"{s['ad']} mutfağı") for s in subeler if s["id"] not in var] if subeler else ([(None, "Mutfak")] if not var else [])
    for sube_id, ad in yeni:
        con.execute("INSERT OR IGNORE INTO ym_depolar (sirket_id, sube_id, ad, aktif, zaman) VALUES (?, ?, ?, 1, ?)", [sirket_id, sube_id, ad[:60], kv.simdi()])
    if yeni:
        kv.gunluk(con, k["ad"], "Yemekhane depoları açıldı", f"şirket #{sirket_id}", None, f"{len(yeni)} depo")
    con.commit()
    return len(yeni)


def malzemeler(con, sirket_id, hepsi=False, k=None):
    _okuyan(k)
    return pd.read_sql_query("SELECT id, ad, anahtar, kategori, COALESCE(grup, '') AS grup, birim, asgari, aktif FROM ym_malzemeler WHERE sirket_id = ?"
                             + ("" if hepsi else " AND aktif = 1") + " ORDER BY kategori, ad COLLATE NOCASE", con, params=[sirket_id])


def _malzeme(con, malzeme_id, sirket_id=None):
    m = con.execute("SELECT * FROM ym_malzemeler WHERE id = ?", [malzeme_id]).fetchone() if malzeme_id else None
    if not m or (sirket_id and m["sirket_id"] != sirket_id):
        raise Hata("Malzeme kartı bulunamadı.")
    return m


def _kategori(v):
    s = str(v or "").strip()
    if not s:
        return "gida"
    for kod, ad in KATEGORILER.items():
        if s == kod or s.casefold() == ad.casefold():
            return kod
    if s.replace("İ", "i").casefold().startswith(("temiz", "sarf")):
        return "sarf"
    if s.replace("I", "ı").casefold().startswith(("gıda", "gida")):
        return "gida"
    raise Hata(f"Kategori “{s[:30]}” tanınmadı. Seçenekler: {', '.join(KATEGORILER.values())}.")


def _birim(v):
    s = str(v or "").strip().replace("İ", "i").casefold().rstrip(".")
    es = {"kg": "kg", "kilo": "kg", "kilogram": "kg", "lt": "lt", "litre": "lt", "l": "lt", "adet": "adet", "ad": "adet", "tane": "adet"}
    if s not in es:
        raise Hata(f"Birim “{str(v)[:20]}” tanınmadı. Kart birimi kg, lt ya da adet olur; koli / paket gibi birimler mal kabulde çarpanla çevrilir.")
    return es[s]


@butun
def malzeme_kaydet(con, k, sirket_id, satirlar):
    kv.izin_iste(k, "yemekhane_yaz")
    eklenen = degisen = 0
    gorulen = set()
    for n, s in enumerate(satirlar, 1):
        ad = _temiz(s.get("ad"), 80)
        if not ad:
            continue
        anahtar = ip.sade_ad(ad)
        if anahtar in gorulen:
            raise Hata(f"“{ad}” listede iki kez var.")
        gorulen.add(anahtar)
        kategori, birim = _kategori(s.get("kategori")), _birim(s.get("birim") or "kg")
        grup = _temiz(s.get("grup"), 40) or None
        asgari = miktar_oku(s.get("asgari") or 0, f"{ad}: asgari stok", sifir=True)
        aktif = 1 if s.get("aktif", True) in (True, 1, None, "") or (not isinstance(s.get("aktif"), (bool, int)) and pd.isna(s.get("aktif"))) else 0
        mid = s.get("id")
        mid = None if mid is None or (not isinstance(mid, str) and pd.isna(mid)) else int(mid)
        cakisan = con.execute("SELECT id FROM ym_malzemeler WHERE sirket_id = ? AND anahtar = ?", [sirket_id, anahtar]).fetchone()
        if cakisan and cakisan["id"] != mid:
            raise Hata(f"“{ad}” adlı malzeme kartı zaten var.")
        if not mid or anahtar != _malzeme(con, mid, sirket_id)["anahtar"]:
            katli = ip.benzer_anahtar(ad)
            for r in con.execute("SELECT id, ad FROM ym_malzemeler WHERE sirket_id = ?", [sirket_id]).fetchall():
                if r["id"] != mid and ip.benzer_anahtar(r["ad"]) == katli:
                    raise Hata(f"“{ad}” adına çok benzeyen “{r['ad']}” kartı var (yalnız ı / i harfi farklı). Aynı malzemeyse o kartı kullanın; "
                               "farklıysa adı ayırt edilir biçimde yazın.")
        if mid:
            m = _malzeme(con, mid, sirket_id)
            yeni = (ad, anahtar, kategori, grup, birim, asgari, aktif)
            if yeni == (m["ad"], m["anahtar"], m["kategori"], m["grup"], m["birim"], m["asgari"], m["aktif"]):
                continue
            if birim != m["birim"] and con.execute("SELECT 1 FROM ym_hareket WHERE malzeme_id = ? LIMIT 1", [mid]).fetchone():
                raise Hata(f"“{m['ad']}” hareket gördü; birimi değiştirilemez. Farklı birim için yeni kart açın.")
            if aktif != m["aktif"]:
                kv.izin_iste(k, "yemekhane_muhasebe")
                if not aktif and con.execute("SELECT 1 FROM ym_stok WHERE malzeme_id = ? AND miktar > 0", [mid]).fetchone():
                    raise Hata(f"“{m['ad']}” depoda duruyor; kart kapatılamaz.")
            con.execute("UPDATE ym_malzemeler SET ad = ?, anahtar = ?, kategori = ?, grup = ?, birim = ?, asgari = ?, aktif = ? WHERE id = ?", [*yeni, mid])
            kv.gunluk(con, k["ad"], "Malzeme kartı değişti", f"malzeme #{mid}", m["ad"], ad)
            degisen += 1
        else:
            con.execute("INSERT INTO ym_malzemeler (sirket_id, ad, anahtar, kategori, grup, birim, asgari, aktif, zaman) VALUES (?, ?, ?, ?, ?, ?, ?, 1, ?)",
                        [sirket_id, ad, anahtar, kategori, grup, birim, asgari, kv.simdi()])
            eklenen += 1
    if eklenen:
        kv.gunluk(con, k["ad"], "Malzeme kartı eklendi", f"şirket #{sirket_id}", None, f"{eklenen} kart")
    con.commit()
    return eklenen, degisen


def malzeme_ice_aktar(con, k, sirket_id, df):
    import dosya_aktar as da
    kv.izin_iste(k, "yemekhane_yaz")
    mevcut = {r["anahtar"]: {"id": int(r["id"]), "ad": r["ad"], "kategori": r["kategori"], "grup": r["grup"], "birim": r["birim"],
                             "asgari": Decimal(int(r["asgari"])) / BINDE, "aktif": bool(r["aktif"])} for r in malzemeler(con, sirket_id, hepsi=True, k=ICERIDEN).to_dict("records")}
    satirlar, eklenen, degisen = list(mevcut.values()), 0, 0
    for n, r in enumerate(df.to_dict("records"), 2):
        ad = da.metin(r.get("Malzeme"))
        if not ad:
            raise Hata(f"{n}. satırda malzeme adı boş.")
        yeni = {}
        try:
            if not da.bos(r.get("Kategori")):
                yeni["kategori"] = _kategori(da.metin(r["Kategori"]))
            if not da.bos(r.get("Birim")):
                yeni["birim"] = _birim(da.metin(r["Birim"]))
            if not da.bos(r.get("Asgari stok")):
                yeni["asgari"] = _ondalik(r["Asgari stok"], "Asgari stok", miktar=True)
        except Hata as e:
            raise Hata(f"{n}. satır ({ad[:30]}): {e}") from None
        if not da.bos(r.get("Grup")):
            yeni["grup"] = da.metin(r["Grup"])
        anahtar = ip.sade_ad(_temiz(ad, 80))
        if anahtar in mevcut:
            if any(mevcut[anahtar].get(a) != v for a, v in yeni.items()):
                mevcut[anahtar].update(yeni); degisen += 1
        else:
            s = {"id": None, "ad": ad, "kategori": "gida", "grup": None, "birim": "kg", "asgari": 0, "aktif": True, **yeni}
            satirlar.append(s); mevcut[anahtar] = s; eklenen += 1
    malzeme_kaydet(con, k, sirket_id, satirlar)
    return f"İçe aktarıldı: {eklenen} malzeme eklendi, {degisen} malzeme güncellendi."


def _stok(con, depo_id, malzeme_id):
    r = con.execute("SELECT miktar, deger, son_fiyat FROM ym_stok WHERE depo_id = ? AND malzeme_id = ?", [depo_id, malzeme_id]).fetchone()
    return {"miktar": r["miktar"], "deger": r["deger"], "son_fiyat": r["son_fiyat"]} if r else {"miktar": 0, "deger": 0, "son_fiyat": 0}


def _giris(con, k, depo, m, tarih, miktar, deger, tur, gecici=0, belge_id=None, satir_id=None, aciklama=None):
    if miktar <= 0 or deger < 0:
        raise Hata("Giriş miktarı sıfırdan büyük olmalı; değer eksi olamaz.")
    if depo_kipi(depo) == "hazir":
        raise Hata("Bu mutfak hazır yemek alıyor; depo tutulmaz, mal girişi yapılmaz (Malzeme ve ayarlar › Depolar).")
    con.execute("INSERT INTO ym_hareket (sirket_id, depo_id, malzeme_id, tarih, tur, miktar, deger, gecici, belge_id, satir_id, aciklama, kullanici, zaman) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                [depo["sirket_id"], depo["id"], m["id"], tarih, tur, miktar, deger, int(bool(gecici)), belge_id, satir_id, aciklama, k["ad"], kv.simdi()])
    hid = con.execute("SELECT last_insert_rowid()").fetchone()[0]
    con.execute("INSERT INTO ym_katman (depo_id, malzeme_id, tarih, kalan, deger, gecici, satir_id, hareket_id) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                [depo["id"], m["id"], tarih, miktar, deger, int(bool(gecici)), satir_id, hid])
    fiyat = birim_fiyat(deger, miktar)
    con.execute("INSERT INTO ym_stok (depo_id, malzeme_id, miktar, deger, son_fiyat) VALUES (?, ?, ?, ?, ?) ON CONFLICT(depo_id, malzeme_id) DO UPDATE SET "
                "miktar = miktar + excluded.miktar, deger = deger + excluded.deger, son_fiyat = CASE WHEN excluded.son_fiyat > 0 THEN excluded.son_fiyat ELSE son_fiyat END",
                [depo["id"], m["id"], miktar, deger, fiyat])
    return hid


def stok_ozeti(con, sirket_id, depo_id=None, k=None):
    gorulen = [d["id"] for d in depolar(con, sirket_id, k, hepsi=True)]
    if depo_id:
        gorulen = [d for d in gorulen if d == depo_id]
    if not gorulen:
        return pd.DataFrame(columns=["depo_id", "depo", "malzeme_id", "malzeme", "kategori", "grup", "birim", "miktar", "deger", "ort_fiyat", "son_fiyat",
                                     "asgari", "durum", "gecici", "son_giris"])
    yer = ", ".join("?" for _ in gorulen)
    df = pd.read_sql_query(
        "SELECT s.depo_id, d.ad AS depo, m.id AS malzeme_id, m.ad AS malzeme, m.kategori, COALESCE(m.grup, '') AS grup, m.birim, s.miktar, s.deger, s.son_fiyat, "
        "m.asgari, (SELECT COUNT(*) FROM ym_katman kt WHERE kt.depo_id = s.depo_id AND kt.malzeme_id = s.malzeme_id AND kt.kalan > 0 AND kt.gecici = 1) AS gecici, "
        "(SELECT MAX(h.tarih) FROM ym_hareket h WHERE h.depo_id = s.depo_id AND h.malzeme_id = s.malzeme_id AND h.miktar > 0 AND h.ters_id IS NULL) AS son_giris "
        f"FROM ym_stok s JOIN ym_depolar d ON d.id = s.depo_id JOIN ym_malzemeler m ON m.id = s.malzeme_id WHERE s.depo_id IN ({yer}) "
        "ORDER BY m.kategori, m.ad COLLATE NOCASE", con, params=gorulen)
    df["ort_fiyat"] = [birim_fiyat(d, mk) if mk > 0 else 0 for d, mk in zip(df["deger"], df["miktar"])]
    df["durum"] = ["tükendi" if mk <= 0 and a > 0 else "asgarinin altında" if a > 0 and mk < a else "" for mk, a in zip(df["miktar"], df["asgari"])]
    df["gecici"] = df["gecici"] > 0
    return df.sort_values(["durum", "kategori", "malzeme"], ascending=[False, True, True], kind="stable").reset_index(drop=True)


def stok_hareketleri(con, k, depo_id, malzeme_id):
    _depo(con, k, depo_id)
    df = pd.read_sql_query(
        "SELECT h.id, h.tarih, h.tur, h.miktar, h.deger, h.gecici, h.aciklama, h.kullanici, i.no AS belge_no, i.kaynak, i.satici_unvan AS tedarikci "
        "FROM ym_hareket h LEFT JOIN ym_irsaliyeler i ON i.id = h.belge_id WHERE h.depo_id = ? AND h.malzeme_id = ? ORDER BY h.tarih, h.id",
        con, params=[depo_id, malzeme_id])
    df["bakiye"] = df["miktar"].cumsum()
    df["kalan_deger"] = df["deger"].cumsum()
    df["tur"] = df["tur"].map(lambda t: HAREKET_ADI.get(t, t))
    return df


def tutarlilik(con, sirket_id):
    sorun = []
    for r in con.execute(
            "SELECT m.ad, d.ad AS depo, s.miktar, s.deger, "
            "(SELECT COALESCE(SUM(miktar), 0) FROM ym_hareket h WHERE h.depo_id = s.depo_id AND h.malzeme_id = s.malzeme_id) AS hm, "
            "(SELECT COALESCE(SUM(deger), 0) FROM ym_hareket h WHERE h.depo_id = s.depo_id AND h.malzeme_id = s.malzeme_id) AS hd, "
            "(SELECT COALESCE(SUM(kalan), 0) FROM ym_katman kt WHERE kt.depo_id = s.depo_id AND kt.malzeme_id = s.malzeme_id) AS km "
            "FROM ym_stok s JOIN ym_malzemeler m ON m.id = s.malzeme_id JOIN ym_depolar d ON d.id = s.depo_id WHERE d.sirket_id = ?", [sirket_id]):
        if r["miktar"] != r["hm"] or r["deger"] != r["hd"] or r["miktar"] != r["km"] or r["miktar"] < 0 or r["deger"] < 0:
            sorun.append(f"{r['ad']} ({r['depo']})")
    return sorun


def esleme_bul(con, sirket_id, satici_vkn, ad, birim_kodu):
    if not satici_vkn:
        return None, None
    e = con.execute("SELECT e.id, e.malzeme_id FROM ym_esleme e JOIN ym_malzemeler m ON m.id = e.malzeme_id AND m.aktif = 1 "
                    "WHERE e.sirket_id = ? AND e.satici_vkn = ? AND e.satir_adi = ?", [sirket_id, satici_vkn, ip.sade_ad(ad)]).fetchone()
    if not e:
        return None, None
    c = con.execute("SELECT carpan FROM ym_esleme_birim WHERE esleme_id = ? AND birim_kodu = ?", [e["id"], (birim_kodu or "").upper()]).fetchone()
    return e["malzeme_id"], (c["carpan"] if c else None)


def carpan_onerisi(ad, birim_kodu, kart_birimi):
    c = ip.carpan_onerisi(ad, birim_kodu, kart_birimi)
    return int((c * BINDE).to_integral_value(rounding="ROUND_HALF_UP")) if c else None


def _esleme_yaz(con, sirket_id, satici_vkn, ad, birim_kodu, malzeme_id, carpan):
    if not satici_vkn:
        return
    anahtar = ip.sade_ad(ad)
    con.execute("INSERT INTO ym_esleme (sirket_id, satici_vkn, satir_adi, malzeme_id) VALUES (?, ?, ?, ?) "
                "ON CONFLICT(sirket_id, satici_vkn, satir_adi) DO UPDATE SET malzeme_id = excluded.malzeme_id", [sirket_id, satici_vkn, anahtar, malzeme_id])
    eid = con.execute("SELECT id FROM ym_esleme WHERE sirket_id = ? AND satici_vkn = ? AND satir_adi = ?", [sirket_id, satici_vkn, anahtar]).fetchone()[0]
    con.execute("INSERT INTO ym_esleme_birim (esleme_id, birim_kodu, carpan) VALUES (?, ?, ?) ON CONFLICT(esleme_id, birim_kodu) DO UPDATE SET carpan = excluded.carpan",
                [eid, (birim_kodu or "").upper(), carpan])


def sirket_bul(con, alici_vkn):
    s = con.execute("SELECT id, vkn FROM sirketler WHERE aktif = 1 ORDER BY id").fetchall()
    for x in s:
        if alici_vkn and (x["vkn"] or "").strip() == alici_vkn:
            return x["id"]
    if len(s) == 1 and (not (s[0]["vkn"] or "").strip() or not alici_vkn):
        return s[0]["id"]
    return None


_KISI_ISARETI = re.compile(r"\b(?:[şs]of[öo]r|s[üu]r[üu]c[üu]|tesl[iİı]m\s+(?:alan|eden))\b.*", re.I | re.S)


def _belge_metni(metin, uzunluk):
    s = vt.kimlik_no_maskele(vt.denetim_karakterlerini_at(str(metin))) if metin else None
    return (s.strip()[:uzunluk] or None) if s else None


def _satir_adi(ad):
    s = vt.satir_metni_temizle(ad) or ""
    m = _KISI_ISARETI.search(s)
    if m:
        s = s[:m.start()].rstrip(" -–:;,/|(")
    return (s or "(adsız)")[:200]


@butun
def irsaliyeleri_kaydet(con, k, irsaliyeler, sirket_id=None):
    kv.izin_iste(k, "yemekhane_yaz")
    sonuc = {"yeni": 0, "mukerrer": 0, "sirketsiz": 0}
    for i in irsaliyeler:
        sid = sirket_bul(con, i.get("alici_vkn"))
        if not sid or (sirket_id and sid != sirket_id):
            sonuc["sirketsiz"] += 1
            continue
        no = _belge_metni(i["irsaliye_no"], 40) or "(numarasız)"
        var = con.execute("SELECT id, durum FROM ym_irsaliyeler WHERE uuid = ?", [i["uuid"]]).fetchone() if i.get("uuid") else None
        yeniden = bool(var and var["durum"] == "iptal")
        if yeniden:
            con.execute("UPDATE ym_irsaliyeler SET uuid = NULL WHERE id = ?", [var["id"]])
            var = None
        var = var or con.execute(
            "SELECT 1 FROM ym_irsaliyeler WHERE sirket_id = ? AND satici_vkn = ? AND no = ? AND durum <> 'iptal' AND kaynak = 'e_irsaliye'",
            [sid, i["satici_vkn"], no]).fetchone()
        if var:
            sonuc["mukerrer"] += 1
            continue
        tek = depolar(con, sid, ICERIDEN)
        con.execute("INSERT INTO ym_irsaliyeler (sirket_id, depo_id, satici_vkn, satici_unvan, no, tarih, kaynak, uuid, durum, fatura_no, siparis_no, dosya, kullanici, zaman) "
                    "VALUES (?, ?, ?, ?, ?, ?, 'e_irsaliye', ?, 'bekliyor', ?, ?, ?, ?, ?)",
                    [sid, tek[0]["id"] if len(tek) == 1 else None, i["satici_vkn"], _belge_metni(i.get("satici_unvan"), 150) or "", no, i["tarih"],
                     i.get("uuid"), _belge_metni(i.get("fatura_no"), 40), _belge_metni(i.get("siparis_no"), 60), _belge_metni(i.get("dosya"), 200) or "",
                     k["ad"], kv.simdi()])
        bid = con.execute("SELECT last_insert_rowid()").fetchone()[0]
        con.executemany("INSERT INTO ym_irsaliye_satir (irsaliye_id, sira, ad, satici_kodu, miktar, birim_kodu, fiyat) VALUES (?, ?, ?, ?, ?, ?, ?)",
                        [(bid, s["sira"], _satir_adi(s["ad"]), _belge_metni(s.get("satici_kodu"), 60), s["miktar"], s.get("birim_kodu") or "", s.get("fiyat"))
                         for s in i["satirlar"]])
        if yeniden:
            kv.gunluk(con, k["ad"], "İptal edilmiş e-İrsaliye yeniden yüklendi", f"irsaliye #{bid}", None, no)
        sonuc["yeni"] += 1
    if sonuc["yeni"]:
        kv.gunluk(con, k["ad"], "e-İrsaliye yüklendi", "yemekhane", None, f"{sonuc['yeni']} belge")
    con.commit()
    return sonuc


def dosyalardan_kaydet(con, k, dosyalar, sirket_id=None):
    kv.izin_iste(k, "yemekhane_yaz")
    okunan, hatalar = [], []
    for ad, veri in dosyalar:
        ad = vt.yukleme_adi(ad)
        for p in ip.dosyadan_oku(ad, veri):
            if p["hata"]:
                hatalar.append((p["ad"], p["hata"]))
            elif p["irsaliye_degil"]:
                hatalar.append((p["ad"], "Bu dosya e-İrsaliye değil (fatura ise Veri ve ayarlar › Fatura yükle'den yükleyin)."))
            okunan += p["irsaliyeler"]
    sonuc = irsaliyeleri_kaydet(con, k, okunan, sirket_id) if okunan else {"yeni": 0, "mukerrer": 0, "sirketsiz": 0}
    sonuc["hatalar"] = hatalar
    return sonuc


def irsaliyeler(con, sirket_id, k=None, durum="bekliyor", kaynak=None, gun=None):
    gorulen = {d["id"] for d in depolar(con, sirket_id, k, hepsi=True)}
    ks_, d = ["i.sirket_id = ?"], [sirket_id]
    if durum:
        ks_.append("i.durum = ?"); d.append(durum)
    if kaynak:
        ks_.append("i.kaynak = ?"); d.append(kaynak)
    if gun:
        ks_.append("i.tarih >= ?"); d.append((date.today() - timedelta(days=gun)).isoformat())
    df = pd.read_sql_query(
        "SELECT i.id, i.depo_id, de.ad AS depo, i.satici_vkn, i.satici_unvan, i.no, i.tarih, i.kaynak, i.durum, i.fatura_no, i.teslim_tarihi, i.kullanici, "
        "i.onaylayan, (SELECT COUNT(*) FROM ym_irsaliye_satir s WHERE s.irsaliye_id = i.id) AS satir "
        f"FROM ym_irsaliyeler i LEFT JOIN ym_depolar de ON de.id = i.depo_id WHERE {' AND '.join(ks_)} ORDER BY i.tarih DESC, i.id DESC", con, params=d)
    gorunur = pd.Series([pd.isna(x) or int(x) in gorulen for x in df["depo_id"]], index=df.index, dtype=bool)
    return df.loc[gorunur].reset_index(drop=True)


def _belge(con, k, belge_id, sirket_id=None):
    kv.izin_iste(k, "yemekhane_gor")
    b = con.execute("SELECT * FROM ym_irsaliyeler WHERE id = ?", [belge_id]).fetchone() if belge_id else None
    if not b or (sirket_id and b["sirket_id"] != sirket_id):
        raise Hata("Belge bulunamadı.")
    if b["depo_id"]:
        _depo(con, k, b["depo_id"])
    return b


def irsaliye_satirlari(con, k, belge_id):
    b = _belge(con, k, belge_id)
    kart = {r["id"]: r["birim"] for r in con.execute("SELECT id, birim FROM ym_malzemeler WHERE sirket_id = ?", [b["sirket_id"]])}
    sonuc = []
    for s in con.execute("SELECT * FROM ym_irsaliye_satir WHERE irsaliye_id = ? ORDER BY sira", [belge_id]).fetchall():
        s = dict(s)
        s["birim_adi"] = ip.birim_bilgisi(s["birim_kodu"])[0]
        s["carpan_kaynak"] = "kayit" if s["carpan"] else None
        if not s["malzeme_id"]:
            s["malzeme_id"], c = esleme_bul(con, b["sirket_id"], b["satici_vkn"], s["ad"], s["birim_kodu"])
            if c:
                s["carpan"], s["carpan_kaynak"] = c, "hatira"
        if s["malzeme_id"] and not s["carpan"]:
            c = carpan_onerisi(s["ad"], s["birim_kodu"], kart.get(s["malzeme_id"]))
            if c:
                s["carpan"], s["carpan_kaynak"] = c, "oneri"
        sonuc.append(s)
    return sonuc


def _giris_fiyati(con, belge, satir, malzeme_id, carpan):
    if satir["fiyat"] is not None:
        return (satir["fiyat"] * BINDE + carpan // 2) // carpan, "belge"
    if belge["satici_vkn"]:
        r = con.execute("SELECT s.giris_fiyat FROM ym_irsaliye_satir s JOIN ym_irsaliyeler i ON i.id = s.irsaliye_id WHERE i.sirket_id = ? AND i.satici_vkn = ? "
                        "AND i.durum = 'onayli' AND s.malzeme_id = ? AND s.giris_fiyat > 0 AND i.id <> ? ORDER BY i.tarih DESC, i.id DESC LIMIT 1",
                        [belge["sirket_id"], belge["satici_vkn"], malzeme_id, belge["id"]]).fetchone()
        if r:
            return r[0], "tedarikci"
    r = con.execute("SELECT s.son_fiyat FROM ym_stok s JOIN ym_depolar d ON d.id = s.depo_id WHERE d.sirket_id = ? AND s.malzeme_id = ? AND s.son_fiyat > 0 "
                    "ORDER BY (s.depo_id = ?) DESC LIMIT 1", [belge["sirket_id"], malzeme_id, belge["depo_id"] or 0]).fetchone()
    return (r[0], "malzeme") if r else (0, "yok")


@butun
def mal_kabul_onayla(con, k, belge_id, depo_id, satirlar, teslim_tarihi=None):
    kv.izin_iste(k, "yemekhane_yaz")
    b = _belge(con, k, belge_id)
    if b["durum"] != "bekliyor" or b["kaynak"] == "acilis":
        raise Hata("Bu belge onay beklemiyor (daha önce işlenmiş ya da iptal edilmiş olabilir). Sayfayı yenileyin.")
    depo = _depo(con, k, depo_id, b["sirket_id"])
    if not depo["aktif"]:
        raise Hata("Bu depo kapalı.")
    bugun = date.today().isoformat()
    tarih = _tarih(teslim_tarihi or bugun)
    km.ileri_tarih_denetle(tarih, "Teslim tarihi")
    kv.donem_denetle(con, b["sirket_id"], tarih, "Teslim tarihi")
    if tarih < min(b["tarih"], bugun) and not kv.izin(k, "yemekhane_muhasebe"):
        raise Hata("Teslim tarihi belge tarihinden önce olamaz. Daha eski bir tarihe girişi Muhasebe yapar.")
    kayitli = {s["id"]: s for s in con.execute("SELECT * FROM ym_irsaliye_satir WHERE irsaliye_id = ?", [belge_id])}
    verilen = {int(s["satir_id"]): s for s in satirlar}
    if set(verilen) != set(kayitli):
        raise Hata("Belgenin satırları değişmiş; sayfayı yenileyip yeniden deneyin.")
    giren = 0
    for sid, s in sorted(kayitli.items(), key=lambda x: x[1]["sira"]):
        v = verilen[sid]
        notu = _temiz(v.get("aciklama"), 120) or None
        if not v.get("malzeme_id"):
            con.execute("UPDATE ym_irsaliye_satir SET malzeme_id = NULL, carpan = NULL, teslim = NULL, giris_fiyat = NULL, fiyat_kaynak = NULL, aciklama = ? WHERE id = ?",
                        [notu, sid])
            continue
        m = _malzeme(con, int(v["malzeme_id"]), b["sirket_id"])
        if not m["aktif"]:
            raise Hata(f"“{m['ad']}” kartı kapalı.")
        if v.get("carpan") not in (None, ""):
            carpan = carpan_oku(v["carpan"], f"{s['sira']}. satır çarpanı")
        else:
            _, carpan = esleme_bul(con, b["sirket_id"], b["satici_vkn"], s["ad"], s["birim_kodu"])
            _, kart, dogrudan = ip.birim_bilgisi(s["birim_kodu"])
            carpan = carpan or (int(dogrudan * BINDE) if kart == m["birim"] and dogrudan else None)
            if not carpan:
                raise Hata(f"{s['sira']}. satır (“{s['ad'][:40]}”): belgedeki birim ({ip.birim_bilgisi(s['birim_kodu'])[0]}) “{m['ad']}” kartının "
                           f"birimine ({BIRIMLER[m['birim']]}) kendiliğinden çevrilemiyor. 1 {ip.birim_bilgisi(s['birim_kodu'])[0]} kaç {BIRIMLER[m['birim']]} eder, yazın.")
        belgedeki = (int(s["miktar"] or 0) * carpan + BINDE // 2) // BINDE
        teslim = belgedeki if v.get("teslim") in (None, "") else miktar_oku(v["teslim"], f"{s['sira']}. satır teslim alınan miktar", sifir=True)
        fiyat, kaynak = _giris_fiyati(con, b, s, m["id"], carpan)
        con.execute("UPDATE ym_irsaliye_satir SET malzeme_id = ?, carpan = ?, teslim = ?, giris_fiyat = ?, fiyat_kaynak = ?, aciklama = ? WHERE id = ?",
                    [m["id"], carpan, teslim, fiyat, kaynak, notu, sid])
        _esleme_yaz(con, b["sirket_id"], b["satici_vkn"], s["ad"], s["birim_kodu"], m["id"], carpan)
        if teslim > 0:
            bedelsiz = kaynak == "belge" and fiyat == 0 and b["kaynak"] in ("elle", "kagit")
            _giris(con, k, depo, m, tarih, teslim, deger_hesapla(teslim, fiyat), "giris", gecici=0 if bedelsiz else 1, belge_id=belge_id, satir_id=sid,
                   aciklama=f"{KAYNAKLAR.get(b['kaynak'], b['kaynak'])} {b['no'] or ''}".strip()[:120])
            giren += 1
    n = con.execute("UPDATE ym_irsaliyeler SET durum = 'onayli', depo_id = ?, teslim_tarihi = ?, onaylayan = ?, onay_zaman = ? WHERE id = ? AND durum = 'bekliyor'",
                    [depo["id"], tarih, k["ad"], kv.simdi(), belge_id]).rowcount
    if n != 1:
        raise Hata("Belge bu sırada başka bir kullanıcı tarafından işlendi.")
    if b["kaynak"] == "fatura":
        _fatura_belgesi_kesinlestir(con, k, b, tarih)
    kv.gunluk(con, k["ad"], "Mal kabul onaylandı", f"irsaliye #{belge_id}", None, f"{giren} kalem · {depo['ad']}")
    con.commit()
    return giren


@butun
def irsaliye_iptal(con, k, belge_id, neden):
    kv.izin_iste(k, "yemekhane_yaz")
    b = _belge(con, k, belge_id)
    neden = _temiz(neden, 120)
    if not neden:
        raise Hata("İptal nedenini yazın.")
    if con.execute("UPDATE ym_irsaliyeler SET durum = 'iptal', aciklama = ?, onaylayan = ?, onay_zaman = ? WHERE id = ? AND durum = 'bekliyor'",
                   [neden, k["ad"], kv.simdi(), belge_id]).rowcount != 1:
        raise Hata("Yalnız onay bekleyen belge iptal edilir.")
    kv.gunluk(con, k["ad"], "İrsaliye iptal edildi", f"irsaliye #{belge_id}", b["no"], neden)
    con.commit()


@butun
def elle_mal_kabul(con, k, sirket_id, depo_id, tedarikci, belge_no, tarih, satirlar, satici_vkn=None, gorseller=None, foto_onay=False):
    kv.izin_iste(k, "yemekhane_yaz")
    depo = _depo(con, k, depo_id, sirket_id)
    tedarikci, belge_no = _temiz(tedarikci, 150), _temiz(belge_no, 40)
    vkn = "".join(c for c in str(satici_vkn or "") if c.isdigit())
    if vkn and len(vkn) not in (10, 11):
        raise Hata("Vergi numarası 10 (şahıs işletmesinde 11) hanelidir.")
    if not tedarikci:
        raise Hata("Tedarikçinin adını yazın.")
    tarih = _tarih(tarih or date.today())
    if tarih != date.today().isoformat() and not kv.izin(k, "yemekhane_muhasebe"):
        raise Hata("Elle mal kabul yalnız bugünün tarihiyle girilir. Geçmiş güne giriş için muhasebeye başvurun.")
    if belge_no:
        for r in con.execute("SELECT satici_vkn, satici_unvan, no FROM ym_irsaliyeler WHERE sirket_id = ? AND no IS NOT NULL AND durum <> 'iptal' "
                             "AND kaynak IN ('elle', 'kagit', 'e_irsaliye')", [sirket_id]).fetchall():
            if r["no"].strip().upper() != belge_no.upper():
                continue
            if (vkn and r["satici_vkn"] == vkn) or (not (vkn and r["satici_vkn"]) and _unvan_ayni(r["satici_unvan"], tedarikci)):
                raise Hata(f"{belge_no} numaralı irsaliye bu tedarikçi için daha önce girilmiş (Mal kabul › Geçmiş / Bekleyen irsaliyeler). Aynı irsaliye ikinci kez "
                           "stoğa alınmaz; ayrı bir belgeyse numarasını belgedeki gibi tam yazın.")
    dolu = [s for s in satirlar if s.get("malzeme_id")]
    if not dolu:
        raise Hata("En az bir malzeme satırı girin.")
    if len({int(s["malzeme_id"]) for s in dolu}) != len(dolu):
        raise Hata("Aynı malzeme iki satırda var; tek satırda toplayın.")
    if len(gorseller or []) > EN_COK_GORSEL:
        raise Hata(f"Bir belgeye en çok {EN_COK_GORSEL} fotoğraf eklenir.")
    hazir = [gorsel_hazirla(g) for g in gorseller or []]
    con.execute("INSERT INTO ym_irsaliyeler (sirket_id, depo_id, satici_vkn, satici_unvan, no, tarih, kaynak, durum, kullanici, zaman) VALUES (?, ?, ?, ?, ?, ?, ?, 'bekliyor', ?, ?)",
                [sirket_id, depo["id"], vkn or None, tedarikci, belge_no or None, tarih, "kagit" if hazir else "elle", k["ad"], kv.simdi()])
    bid = con.execute("SELECT last_insert_rowid()").fetchone()[0]
    if hazir:
        _gorselleri_yaz(con, bid, hazir)
    if foto_onay:
        con.execute("UPDATE ym_irsaliyeler SET foto_onaylayan = ?, foto_onay_zaman = ? WHERE id = ?", [k["ad"], kv.simdi(), bid])
    onay = []
    for n, s in enumerate(dolu, 1):
        m = _malzeme(con, int(s["malzeme_id"]), sirket_id)
        miktar = miktar_oku(s.get("miktar"), f"{m['ad']}: miktar")
        fiyat = fiyat_oku(s["fiyat"], f"{m['ad']}: birim fiyat") if s.get("fiyat") not in (None, "") else None
        con.execute("INSERT INTO ym_irsaliye_satir (irsaliye_id, sira, ad, miktar, birim_kodu, fiyat) VALUES (?, ?, ?, ?, ?, ?)",
                    [bid, n, m["ad"], miktar, BIRIM_KODU[m["birim"]], fiyat])
        sid = con.execute("SELECT last_insert_rowid()").fetchone()[0]
        onay.append({"satir_id": sid, "malzeme_id": m["id"], "carpan": Decimal(1), "teslim": None})
    mal_kabul_onayla.__wrapped__(con, k, bid, depo["id"], onay, tarih)
    return bid


def acilis_durumu(con, depo_id):
    return con.execute("SELECT * FROM ym_irsaliyeler WHERE depo_id = ? AND kaynak = 'acilis' AND durum <> 'iptal' ORDER BY id DESC LIMIT 1", [depo_id]).fetchone()


@butun
def acilis_kaydet(con, k, depo_id, tarih, satirlar):
    kv.izin_iste(k, "yemekhane_yaz")
    depo = _depo(con, k, depo_id)
    tarih = _tarih(tarih or date.today())
    km.ileri_tarih_denetle(tarih, "Sayım tarihi")
    kv.donem_denetle(con, depo["sirket_id"], tarih, "Sayım tarihi")
    eski = acilis_durumu(con, depo_id)
    if eski and eski["durum"] == "onayli":
        raise Hata("Bu deponun açılış sayımı onaylanmış. Düzeltme sayımla yapılır.")
    if con.execute("SELECT 1 FROM ym_hareket WHERE depo_id = ? AND ters_id IS NULL LIMIT 1", [depo_id]).fetchone():
        raise Hata("Bu depoda hareket var; açılış sayımı yalnız ilk girişten önce yapılır. Farkı sayımla düzeltin.")
    dolu = [(int(s["malzeme_id"]), miktar_oku(s.get("miktar"), "Sayılan miktar")) for s in satirlar if s.get("malzeme_id") and s.get("miktar") not in (None, "", 0)]
    if not dolu:
        raise Hata("En az bir malzemenin sayılan miktarını yazın.")
    if len({m for m, _ in dolu}) != len(dolu):
        raise Hata("Aynı malzeme iki satırda var.")
    if eski:
        con.execute("UPDATE ym_irsaliyeler SET durum = 'iptal', aciklama = 'Sayım yeniden girildi', onaylayan = ?, onay_zaman = ? WHERE id = ? AND durum = 'bekliyor'",
                    [k["ad"], kv.simdi(), eski["id"]])
    con.execute("INSERT INTO ym_irsaliyeler (sirket_id, depo_id, satici_unvan, no, tarih, kaynak, durum, kullanici, zaman) VALUES (?, ?, 'Açılış sayımı', NULL, ?, 'acilis', 'bekliyor', ?, ?)",
                [depo["sirket_id"], depo_id, tarih, k["ad"], kv.simdi()])
    bid = con.execute("SELECT last_insert_rowid()").fetchone()[0]
    for n, (mid, miktar) in enumerate(dolu, 1):
        m = _malzeme(con, mid, depo["sirket_id"])
        con.execute("INSERT INTO ym_irsaliye_satir (irsaliye_id, sira, ad, miktar, birim_kodu, malzeme_id, carpan, teslim) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                    [bid, n, m["ad"], miktar, BIRIM_KODU[m["birim"]], mid, BINDE, miktar])
    kv.gunluk(con, k["ad"], "Yemekhane açılış sayımı girildi", f"depo #{depo_id}", None, f"{len(dolu)} malzeme")
    con.commit()
    return bid


def _birim_kodu_bul(birim_adi):
    ad = str(birim_adi or "").strip().casefold()
    import fatura_parser as fp
    return next((kod for kod, g in fp.BIRIMLER.items() if g.casefold() == ad), "")


def son_fatura_fiyatlari(con, ana_con, sirket_id, gun=400):
    import stok
    kartlar = con.execute("SELECT id, anahtar, birim FROM ym_malzemeler WHERE sirket_id = ? AND aktif = 1", [sirket_id]).fetchall()
    if not kartlar:
        return {}
    esleme = {(r["satici_vkn"], r["satir_adi"]): r["malzeme_id"] for r in con.execute("SELECT * FROM ym_esleme WHERE sirket_id = ?", [sirket_id])}
    carpanlar = {(r["esleme_id"], r["birim_kodu"]): r["carpan"] for r in con.execute(
        "SELECT b.* FROM ym_esleme_birim b JOIN ym_esleme e ON e.id = b.esleme_id WHERE e.sirket_id = ?", [sirket_id])}
    esleme_id = {(r["satici_vkn"], r["satir_adi"]): r["id"] for r in con.execute("SELECT * FROM ym_esleme WHERE sirket_id = ?", [sirket_id])}
    birimler = stok.sirket_birimleri(con, sirket_id)
    ks_, d = ["s.tl_net_tutar > 0", "s.miktar > 0", "f.tarih >= ?", "UPPER(TRIM(COALESCE(f.tip, ''))) NOT LIKE '%IADE'"], [(date.today() - timedelta(days=gun)).isoformat()]
    if birimler:
        ks_.append(f"f.birim IN ({', '.join('?' for _ in birimler)})"); d += birimler
    gecersiz = stok.gecersiz_faturalar(ana_con)
    kart_birimi = {r["id"]: r["birim"] for r in kartlar}
    ada_gore = sorted(((r["anahtar"], r["id"]) for r in kartlar), key=lambda x: -len(x[0]))
    sonuc = {}
    for r in ana_con.execute("SELECT f.uuid, f.tarih, f.satici_vkn, s.mal_adi, s.miktar, s.birim_adi, s.tl_net_tutar FROM satirlar s JOIN faturalar f ON f.uuid = s.fatura_uuid "
                             f"WHERE {' AND '.join(ks_)} ORDER BY f.tarih DESC, s.sira", d):
        if r[0] in gecersiz:
            continue
        sade = ip.sade_ad(r[3])
        kod = _birim_kodu_bul(r[5])
        mid = esleme.get((r[2], sade)) or next((i for a, i in ada_gore if sade == a or sade.startswith(a + " ")), None)
        if not mid or mid in sonuc or mid not in kart_birimi:
            continue
        carpan = carpanlar.get((esleme_id.get((r[2], sade)), kod)) or carpan_onerisi(r[3], kod, kart_birimi[mid])
        if not carpan:
            continue
        kart_miktari = int(round(float(r[4]) * carpan))
        if kart_miktari > 0:
            sonuc[mid] = (birim_fiyat(int(round(float(r[6]) * 100)), kart_miktari), r[1])
    return sonuc


@butun
def acilis_onayla(con, k, belge_id, fiyatlar):
    kv.izin_iste(k, "yemekhane_muhasebe")
    b = _belge(con, k, belge_id)
    if b["kaynak"] != "acilis" or b["durum"] != "bekliyor":
        raise Hata("Bu açılış sayımı onay beklemiyor.")
    depo = _depo(con, k, b["depo_id"])
    if con.execute("SELECT 1 FROM ym_hareket WHERE depo_id = ? AND ters_id IS NULL LIMIT 1", [depo["id"]]).fetchone():
        raise Hata("Bu depoya bu arada mal girişi yapılmış; açılış sayımı onaylanamaz. Sayımı iptal edip farkı sayımla düzeltin.")
    km.ileri_tarih_denetle(b["tarih"], "Sayım tarihi")
    kv.donem_denetle(con, b["sirket_id"], b["tarih"], "Açılış sayımı")
    h = hesaplar(con)
    toplam = {"gida": 0, "sarf": 0}
    for s in con.execute("SELECT * FROM ym_irsaliye_satir WHERE irsaliye_id = ? ORDER BY sira", [belge_id]).fetchall():
        m = _malzeme(con, s["malzeme_id"], b["sirket_id"])
        ham = fiyatlar.get(s["id"], fiyatlar.get(str(s["id"])))
        if ham in (None, "") or (not isinstance(ham, (str, Decimal)) and pd.isna(ham)):
            raise Hata(f"“{m['ad']}” için birim fiyat yazılmamış. Bedelsiz mal için 0 yazın.")
        fiyat = fiyat_oku(ham, f"{m['ad']}: birim fiyat")
        deger = deger_hesapla(s["teslim"], fiyat)
        con.execute("UPDATE ym_irsaliye_satir SET giris_fiyat = ?, fiyat_kaynak = 'acilis' WHERE id = ?", [fiyat, s["id"]])
        _giris(con, k, depo, m, b["tarih"], s["teslim"], deger, "acilis", gecici=0, belge_id=belge_id, satir_id=s["id"], aciklama="Açılış sayımı")
        toplam[m["kategori"] if m["kategori"] in toplam else "gida"] += deger
    hid = None
    if sum(toplam.values()):
        hid = km._ekle(con, k, sirket_id=b["sirket_id"], tarih=b["tarih"], tur="ym_fis", tutar=sum(toplam.values()), aciklama=f"Yemekhane açılış sayımı: {depo['ad']}"[:200])
        _fis_yaz(con, hid, [(h["stok"], "İlk madde ve malzeme", sum(toplam.values()), 0), (h["gider"], "Hizmet üretim maliyeti (yemekhane açılış)", 0, toplam["gida"]),
                            (h["sarf_gider"], "Temizlik / sarf malzemesi (yemekhane açılış)", 0, toplam["sarf"])])
    if con.execute("UPDATE ym_irsaliyeler SET durum = 'onayli', teslim_tarihi = tarih, hareket_id = ?, onaylayan = ?, onay_zaman = ? WHERE id = ? AND durum = 'bekliyor'",
                   [hid, k["ad"], kv.simdi(), belge_id]).rowcount != 1:
        raise Hata("Sayım bu sırada başka bir kullanıcı tarafından işlendi.")
    kv.gunluk(con, k["ad"], "Yemekhane açılış sayımı onaylandı", f"depo #{depo['id']}", None, kv.tl(sum(toplam.values())))
    con.commit()
    return sum(toplam.values())


def ana_sayfa_isleri(con, k):
    sonuc = {"irsaliye": 0, "acilis": 0, "asgari": 0, "sayim": 0, "fark": 0, "fiyat": 0, "tuketim": 0}
    for s in con.execute("SELECT id FROM sirketler WHERE aktif = 1").fetchall():
        bekleyen = irsaliyeler(con, s["id"], k)
        sonuc["irsaliye"] += int((bekleyen["kaynak"] != "acilis").sum())
        sonuc["acilis"] += int((bekleyen["kaynak"] == "acilis").sum())
        sonuc["asgari"] += int((stok_ozeti(con, s["id"], k=k)["durum"] != "").sum())
        gorulen = [d["id"] for d in depolar(con, s["id"], k, hepsi=True)]
        sonuc["sayim"] += sum(con.execute("SELECT COUNT(*) FROM ym_sayimlar WHERE depo_id = ? AND durum = 'bekliyor'", [d]).fetchone()[0] for d in gorulen)
        if kv.izin(k, "yemekhane_muhasebe"):
            sonuc["fark"] += sum(1 for f in farklar(con, k, s["id"]) if not f["durum"])
        if kv.izin(k, "yemekhane_fiyat"):
            sonuc["fiyat"] += len(fiyat_ikazlari(con, k, s["id"]))
        sonuc["tuketim"] += len(tuketim_ikazlari(con, k, s["id"]))
    return sonuc


OGUNLER = {"kahvalti": "Kahvaltı", "ogle": "Öğle yemeği", "ikindi": "İkindi", "aksam": "Akşam yemeği"}
YEMEK_TURLERI = {"yemek": "Yemek", "kahvalti": "Kahvaltı", "salata": "Salata", "sarf": "Sarf"}
SABIT_BLOKLAR = (("Kahvaltı", "kahvalti"), ("Salata", "salata"), ("Sarf malzemesi", "sarf"))
ISLEM_TURLERI = {"cikis": "Günlük çıkış", "fire": "Fire / bozulma", "iade": "Tedarikçiye iade", "aktarma": "Şubeye aktarma"}
FIRE_NEDENLERI = {"bozuldu": "Bozuldu / tarihi geçti", "dokuldu": "Döküldü / kırıldı", "hazirlik": "Hazırlık firesi", "artan": "Artan yemek", "diger": "Diğer"}
HAREKET_ADI.update({"cikis": "Günlük çıkış", "fire": "Fire / bozulma", "iade": "Tedarikçiye iade", "aktarma_cikis": "Aktarma (çıkış)",
                    "aktarma_giris": "Aktarma (giriş)", "sayim_fazla": "Sayım fazlası", "sayim_noksan": "Sayım noksanı", "ters": "Ters kayıt"})


def ogun_onerisi(saat=None):
    from datetime import datetime
    saat = datetime.now().hour if saat is None else saat
    return "kahvalti" if saat < 10 else "ogle" if saat < 14 else "ikindi" if saat < 17 else "aksam"


def _islem_tarihi(con, k, depo, tarih, ne="İşlem"):
    t = _tarih(tarih or date.today())
    km.ileri_tarih_denetle(t, f"{ne} tarihi")
    if t != date.today().isoformat() and not kv.izin(k, "yemekhane_muhasebe"):
        raise Hata(f"{ne} yalnız bugünün tarihiyle girilir. Geçmiş güne kayıt için muhasebeye başvurun.")
    kv.donem_denetle(con, depo["sirket_id"], t, ne)
    return t


def _satirlari_oku(con, sirket_id, satirlar, alan="miktar", sifir=False):
    sonuc, gorulen = [], set()
    for s in satirlar or []:
        if not s.get("malzeme_id"):
            continue
        ham = s.get(alan)
        if ham in (None, "") or (not isinstance(ham, (str, Decimal)) and pd.isna(ham)):
            continue
        m = _malzeme(con, int(s["malzeme_id"]), sirket_id)
        mk = miktar_oku(ham, f"{m['ad']}: miktar", sifir=True)
        if mk == 0 and not sifir:
            continue
        if m["id"] in gorulen:
            raise Hata(f"“{m['ad']}” iki kez yazılmış; tek satırda toplayın.")
        gorulen.add(m["id"])
        sonuc.append((m, mk))
    return sonuc


def _cikis(con, k, depo, m, tarih, miktar, tur, islem_id=None, sayim_id=None, ogun=None, aciklama=None):
    s = _stok(con, depo["id"], m["id"])
    if miktar <= 0:
        raise Hata("Çıkış miktarı sıfırdan büyük olmalı.")
    if s["miktar"] < miktar:
        raise Hata(f"“{m['ad']}” depoda yeterli değil (eldeki {miktar_yaz(s['miktar'], m['birim'])}, istenen {miktar_yaz(miktar, m['birim'])}). "
                   "Önce mal kabulünü yapın ya da sayım girin.")
    gunluk = {r[0]: r[1] for r in con.execute("SELECT tarih, SUM(miktar) FROM ym_hareket WHERE depo_id = ? AND malzeme_id = ? GROUP BY tarih", [depo["id"], m["id"]])}
    en_az, en_az_gun = maliyet_cekirdegi.en_dusuk_gun(gunluk, tarih, miktar)
    if en_az is not None and en_az < 0:
        raise Hata(f"“{m['ad']}” {en_az_gun[8:10]}.{en_az_gun[5:7]}.{en_az_gun[:4]} günü depoda yeterli değil ({miktar_yaz(-en_az, m['birim'])} eksik kalıyor). "
                   "Çıkışın tarihi, malın depoya girdiği günden önce olamaz; tarihi ve miktarı denetleyin.")
    kt = con.execute("SELECT id, kalan, deger, gecici FROM ym_katman WHERE depo_id = ? AND malzeme_id = ? AND kalan > 0 ORDER BY tarih, id", [depo["id"], m["id"]]).fetchall()
    maliyet, paylar = maliyet_cekirdegi.cikis_dagit([(r["id"], r["kalan"], r["deger"]) for r in kt], miktar, s["miktar"], s["deger"], yontem(con) == "fifo")
    gecici_mi = {r["id"]: r["gecici"] for r in kt}
    pay_toplam = sum(p for _, _, p in paylar)
    gecici_miktar = sum(al for kid, al, _ in paylar if gecici_mi[kid])
    bolum = _oranla(maliyet, [p for _, _, p in paylar] if pay_toplam else [al for _, al, _ in paylar])
    kesin = sum(b for (kid, _, _), b in zip(paylar, bolum) if not gecici_mi[kid])
    con.execute("INSERT INTO ym_hareket (sirket_id, depo_id, malzeme_id, tarih, tur, miktar, deger, gecici, ogun, islem_id, sayim_id, aciklama, kullanici, zaman) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                [depo["sirket_id"], depo["id"], m["id"], tarih, tur, -miktar, -maliyet, int(gecici_miktar > 0), ogun, islem_id, sayim_id, aciklama, k["ad"], kv.simdi()])
    hid = con.execute("SELECT last_insert_rowid()").fetchone()[0]
    for (kid, al, pay), b in zip(paylar, bolum):
        con.execute("UPDATE ym_katman SET kalan = kalan - ?, deger = deger - ? WHERE id = ?", [al, pay, kid])
        con.execute("INSERT INTO ym_cikis_katman (hareket_id, katman_id, miktar, deger, gecici, maliyet) VALUES (?, ?, ?, ?, ?, ?)", [hid, kid, al, pay, gecici_mi[kid], b])
    con.execute("UPDATE ym_stok SET miktar = miktar - ?, deger = deger - ? WHERE depo_id = ? AND malzeme_id = ?", [miktar, maliyet, depo["id"], m["id"]])
    return hid, maliyet, kesin


def _ters_yaz(con, k, h, miktar, deger, neden):
    con.execute("INSERT INTO ym_hareket (sirket_id, depo_id, malzeme_id, tarih, tur, miktar, deger, gecici, ogun, belge_id, satir_id, islem_id, sayim_id, ters_id, aciklama, "
                "kullanici, zaman) VALUES (?, ?, ?, ?, 'ters', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                [h["sirket_id"], h["depo_id"], h["malzeme_id"], h["tarih"], miktar, deger, h["gecici"], h["ogun"], h["belge_id"], h["satir_id"], h["islem_id"],
                 h["sayim_id"], h["id"], _temiz(neden, 120), k["ad"], kv.simdi()])
    tid = con.execute("SELECT last_insert_rowid()").fetchone()[0]
    if con.execute("UPDATE ym_hareket SET ters_id = ? WHERE id = ? AND ters_id IS NULL", [tid, h["id"]]).rowcount != 1:
        raise Hata("Bu kayıt zaten geri alınmış.")
    return tid


def _cikis_ters(con, k, h, neden):
    for p in con.execute("SELECT * FROM ym_cikis_katman WHERE hareket_id = ?", [h["id"]]).fetchall():
        con.execute("UPDATE ym_katman SET kalan = kalan + ?, deger = deger + ? WHERE id = ?", [p["miktar"], p["deger"], p["katman_id"]])
    _ters_yaz(con, k, h, -h["miktar"], -h["deger"], neden)
    con.execute("UPDATE ym_stok SET miktar = miktar + ?, deger = deger + ? WHERE depo_id = ? AND malzeme_id = ?", [-h["miktar"], -h["deger"], h["depo_id"], h["malzeme_id"]])


def _giris_ters(con, k, h, neden):
    m = _malzeme(con, h["malzeme_id"])
    kt = con.execute("SELECT id, kalan, deger FROM ym_katman WHERE hareket_id = ?", [h["id"]]).fetchall()
    if sum(r["kalan"] for r in kt) != h["miktar"]:
        raise Hata(f"“{m['ad']}” girişinden çıkış yapılmış; giriş geri alınamaz. Önce o çıkışları geri alın ya da farkı sayımla / fire ile düzeltin.")
    s = _stok(con, h["depo_id"], h["malzeme_id"])
    gunluk = {r[0]: r[1] for r in con.execute("SELECT tarih, SUM(miktar) FROM ym_hareket WHERE depo_id = ? AND malzeme_id = ? GROUP BY tarih", [h["depo_id"], h["malzeme_id"]])}
    en_az, en_az_gun = maliyet_cekirdegi.en_dusuk_gun(gunluk, h["tarih"], h["miktar"])
    if s["miktar"] < h["miktar"] or (en_az is not None and en_az < 0):
        raise Hata(f"“{m['ad']}” girişi geri alınırsa depo eksiye düşüyor; önce bu maldan yapılan çıkışları geri alın.")
    deger = s["deger"] if s["miktar"] == h["miktar"] else min(sum(r["deger"] for r in kt), s["deger"])
    con.execute("UPDATE ym_katman SET kalan = 0, deger = 0 WHERE hareket_id = ?", [h["id"]])
    _ters_yaz(con, k, h, -h["miktar"], -deger, neden)
    con.execute("UPDATE ym_stok SET miktar = miktar - ?, deger = deger - ? WHERE depo_id = ? AND malzeme_id = ?", [h["miktar"], deger, h["depo_id"], h["malzeme_id"]])


def yemekler(con, sirket_id, tur=None):
    return [dict(r) for r in con.execute("SELECT id, ad, tur FROM ym_receteler WHERE sirket_id = ? AND aktif = 1" + (" AND tur = ?" if tur else "")
                                         + " ORDER BY ad COLLATE NOCASE", [sirket_id] + ([tur] if tur else []))]


def _yemek(con, sirket_id, ad, tur="yemek"):
    ad = _temiz(ad, 80)
    if not ad:
        raise Hata("Yemeğin adını yazın ya da listeden seçin.")
    if tur not in YEMEK_TURLERI:
        raise Hata("Yemek türü tanınmadı.")
    anahtar = ip.sade_ad(ad)
    if not anahtar:
        raise Hata("Yemeğin adını yazın ya da listeden seçin.")
    r = con.execute("SELECT * FROM ym_receteler WHERE sirket_id = ? AND anahtar = ?", [sirket_id, anahtar]).fetchone()
    if r:
        if not r["aktif"]:
            con.execute("UPDATE ym_receteler SET aktif = 1 WHERE id = ?", [r["id"]])
        return r["id"]
    con.execute("INSERT INTO ym_receteler (sirket_id, ad, anahtar, tur, aktif, zaman) VALUES (?, ?, ?, ?, 1, ?)", [sirket_id, ad, anahtar, tur, kv.simdi()])
    return con.execute("SELECT last_insert_rowid()").fetchone()[0]


def gecen_sefer(con, k, depo_id, yemek_id):
    depo = _depo(con, k, depo_id)
    for kosul, deger in (("i.depo_id = ?", depo["id"]), ("i.sirket_id = ?", depo["sirket_id"])):
        i = con.execute(f"SELECT i.* FROM ym_islemler i WHERE {kosul} AND i.recete_id = ? AND i.tur = 'cikis' AND i.iptal = 0 ORDER BY i.tarih DESC, i.id DESC LIMIT 1",
                        [deger, yemek_id]).fetchone()
        if i:
            satirlar = [{"malzeme_id": r["malzeme_id"], "miktar": -r["miktar"]} for r in con.execute(
                "SELECT malzeme_id, miktar FROM ym_hareket WHERE islem_id = ? AND tur = 'cikis' ORDER BY id", [i["id"]])]
            kisi = con.execute("SELECT kisi FROM ym_kisi WHERE depo_id = ? AND tarih = ? AND ogun = ?", [i["depo_id"], i["tarih"], i["ogun"] or ""]).fetchone()
            return {"tarih": i["tarih"], "kisi": kisi["kisi"] if kisi else None, "satirlar": satirlar}
    return {"tarih": None, "kisi": None, "satirlar": []}


def _islem_ac(con, k, depo, tarih, tur, ogun=None, recete_id=None, hedef_depo_id=None, neden=None, aciklama=None):
    con.execute("INSERT INTO ym_islemler (sirket_id, depo_id, tarih, tur, ogun, recete_id, hedef_depo_id, neden, aciklama, kullanici, zaman) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                [depo["sirket_id"], depo["id"], tarih, tur, ogun, recete_id, hedef_depo_id, neden, _temiz(aciklama, 120) or None, k["ad"], kv.simdi()])
    return con.execute("SELECT last_insert_rowid()").fetchone()[0]


def _asgari_alti(con, depo_id, malzeme_idler):
    sonuc = []
    for mid in malzeme_idler:
        r = con.execute("SELECT m.ad, m.birim, m.asgari, s.miktar FROM ym_stok s JOIN ym_malzemeler m ON m.id = s.malzeme_id WHERE s.depo_id = ? AND s.malzeme_id = ?",
                        [depo_id, mid]).fetchone()
        if r and r["asgari"] > 0 and r["miktar"] < r["asgari"]:
            sonuc.append(f"{r['ad']} ({miktar_yaz(r['miktar'], r['birim'])})")
    return sonuc


@butun
def cikis_kaydet(con, k, depo_id, tarih, ogun, yemek, satirlar, tur="yemek"):
    kv.izin_iste(k, "yemekhane_yaz")
    depo = _depo(con, k, depo_id)
    tarih = _islem_tarihi(con, k, depo, tarih, "Günlük çıkış")
    if tur == "sarf":
        ogun = None
    elif ogun not in OGUNLER:
        raise Hata("Öğünü seçin.")
    yid = _yemek(con, depo["sirket_id"], yemek, tur)
    okunan = _satirlari_oku(con, depo["sirket_id"], satirlar)
    if not okunan:
        raise Hata("Çıkışı yapılacak malzeme yazılmadı (miktarı sıfırdan büyük en az bir satır gerekir).")
    iid = _islem_ac(con, k, depo, tarih, "cikis", ogun=ogun, recete_id=yid)
    toplam = 0
    for m, mk in okunan:
        toplam += _cikis(con, k, depo, m, tarih, mk, "cikis", islem_id=iid, ogun=ogun)[1]
    kv.gunluk(con, k["ad"], "Yemekhane günlük çıkış", f"depo #{depo['id']}", None, f"{tarih} · {len(okunan)} malzeme")
    con.commit()
    return {"id": iid, "maliyet": toplam, "asgari": _asgari_alti(con, depo["id"], [m["id"] for m, _ in okunan])}


@butun
def diger_cikis(con, k, depo_id, tarih, tur, neden, satirlar, aciklama=None):
    kv.izin_iste(k, "yemekhane_yaz")
    depo = _depo(con, k, depo_id)
    tarih = _islem_tarihi(con, k, depo, tarih, ISLEM_TURLERI.get(tur, "İşlem"))
    if tur == "fire":
        if neden not in FIRE_NEDENLERI:
            raise Hata("Firenin nedenini seçin.")
        if neden == "diger" and not (aciklama or "").strip():
            raise Hata("“Diğer” seçildiğinde nedeni kısaca yazın.")
    elif tur == "iade":
        neden = None
        if not (aciklama or "").strip():
            raise Hata("Malın hangi tedarikçiye, neden iade edildiğini kısaca yazın.")
    else:
        raise Hata("İşlem türü tanınmadı.")
    okunan = _satirlari_oku(con, depo["sirket_id"], satirlar)
    if not okunan:
        raise Hata("Malzeme ve miktar yazılmadı.")
    iid = _islem_ac(con, k, depo, tarih, tur, neden=neden, aciklama=aciklama)
    toplam = 0
    for m, mk in okunan:
        toplam += _cikis(con, k, depo, m, tarih, mk, tur, islem_id=iid, aciklama=FIRE_NEDENLERI.get(neden))[1]
    kv.gunluk(con, k["ad"], "Yemekhane " + ISLEM_TURLERI[tur].lower(), f"depo #{depo['id']}", None, f"{tarih} · {len(okunan)} malzeme")
    con.commit()
    return {"id": iid, "maliyet": toplam, "asgari": _asgari_alti(con, depo["id"], [m["id"] for m, _ in okunan])}


def aktarma_hedefleri(con, k, depo_id):
    depo = _depo(con, k, depo_id)
    return [{"id": d["id"], "ad": d["ad"]} for d in depolar(con, depo["sirket_id"], ICERIDEN, kip="stok") if d["id"] != depo["id"]]


@butun
def aktarma(con, k, depo_id, hedef_depo_id, tarih, satirlar, aciklama=None):
    kv.izin_iste(k, "yemekhane_yaz")
    depo = _depo(con, k, depo_id)
    hedef = con.execute("SELECT * FROM ym_depolar WHERE id = ? AND sirket_id = ? AND aktif = 1", [hedef_depo_id, depo["sirket_id"]]).fetchone()
    if not hedef or hedef["id"] == depo["id"]:
        raise Hata("Malın gideceği depoyu seçin (aynı şirketin başka bir deposu).")
    if depo_kipi(hedef) == "hazir" or depo_kipi(depo) == "hazir":
        raise Hata("Hazır yemek alan mutfakta depo tutulmaz; oraya mal aktarılmaz (Malzeme ve ayarlar › Depolar).")
    tarih = _islem_tarihi(con, k, depo, tarih, "Aktarma")
    okunan = _satirlari_oku(con, depo["sirket_id"], satirlar)
    if not okunan:
        raise Hata("Malzeme ve miktar yazılmadı.")
    iid = _islem_ac(con, k, depo, tarih, "aktarma", hedef_depo_id=hedef["id"], aciklama=aciklama)
    for m, mk in okunan:
        hid, maliyet, _ = _cikis(con, k, depo, m, tarih, mk, "aktarma_cikis", islem_id=iid, aciklama=f"→ {hedef['ad']}")
        paylar = con.execute("SELECT c.miktar, c.deger, kt.gecici, kt.satir_id, kt.tarih FROM ym_cikis_katman c JOIN ym_katman kt ON kt.id = c.katman_id "
                             "WHERE c.hareket_id = ? ORDER BY kt.tarih, kt.id", [hid]).fetchall()
        gecici = int(any(p["gecici"] for p in paylar))
        con.execute("INSERT INTO ym_hareket (sirket_id, depo_id, malzeme_id, tarih, tur, miktar, deger, gecici, islem_id, aciklama, kullanici, zaman) "
                    "VALUES (?, ?, ?, ?, 'aktarma_giris', ?, ?, ?, ?, ?, ?, ?)",
                    [depo["sirket_id"], hedef["id"], m["id"], tarih, mk, maliyet, gecici, iid, f"← {depo['ad']}", k["ad"], kv.simdi()])
        gid = con.execute("SELECT last_insert_rowid()").fetchone()[0]
        kalan_deger, pay_toplam = maliyet, sum(p["deger"] for p in paylar)
        for sira, p in enumerate(paylar, 1):
            d = kalan_deger if sira == len(paylar) else min(kalan_deger, int(round(maliyet * p["deger"] / pay_toplam)) if pay_toplam else 0)
            kalan_deger -= d
            con.execute("INSERT INTO ym_katman (depo_id, malzeme_id, tarih, kalan, deger, gecici, satir_id, hareket_id) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                        [hedef["id"], m["id"], tarih, p["miktar"], d, p["gecici"], p["satir_id"], gid])
        con.execute("INSERT INTO ym_stok (depo_id, malzeme_id, miktar, deger, son_fiyat) VALUES (?, ?, ?, ?, ?) ON CONFLICT(depo_id, malzeme_id) DO UPDATE SET "
                    "miktar = miktar + excluded.miktar, deger = deger + excluded.deger, son_fiyat = CASE WHEN excluded.son_fiyat > 0 THEN excluded.son_fiyat ELSE son_fiyat END",
                    [hedef["id"], m["id"], mk, maliyet, birim_fiyat(maliyet, mk)])
    kv.gunluk(con, k["ad"], "Yemekhane aktarma", f"depo #{depo['id']} → #{hedef['id']}", None, f"{tarih} · {len(okunan)} malzeme")
    con.commit()
    return {"id": iid, "asgari": _asgari_alti(con, depo["id"], [m["id"] for m, _ in okunan])}


def islemler(con, k, depo_id, baslangic=None, bitis=None, tur=None):
    _depo(con, k, depo_id)
    ks_, d = ["i.depo_id = ?"], [depo_id]
    if baslangic:
        ks_.append("i.tarih >= ?"); d.append(_tarih(baslangic))
    if bitis:
        ks_.append("i.tarih <= ?"); d.append(_tarih(bitis))
    if tur:
        ks_.append("i.tur = ?"); d.append(tur)
    df = pd.read_sql_query(
        "SELECT i.id, i.tarih, i.tur, i.ogun, COALESCE(r.ad, '') AS yemek, COALESCE(hd.ad, '') AS hedef, i.neden, COALESCE(i.aciklama, '') AS aciklama, i.iptal, "
        "COALESCE(i.iptal_neden, '') AS iptal_neden, i.kullanici, i.zaman, "
        "(SELECT COUNT(*) FROM ym_hareket h WHERE h.islem_id = i.id AND h.depo_id = i.depo_id AND h.tur <> 'ters' AND h.miktar < 0) AS satir, "
        "(SELECT COALESCE(-SUM(h.deger), 0) FROM ym_hareket h WHERE h.islem_id = i.id AND h.depo_id = i.depo_id AND h.tur <> 'ters' AND h.miktar < 0) AS maliyet, "
        "(SELECT COALESCE(MAX(h.gecici), 0) FROM ym_hareket h WHERE h.islem_id = i.id AND h.depo_id = i.depo_id AND h.tur <> 'ters') AS gecici "
        f"FROM ym_islemler i LEFT JOIN ym_receteler r ON r.id = i.recete_id LEFT JOIN ym_depolar hd ON hd.id = i.hedef_depo_id WHERE {' AND '.join(ks_)} "
        "ORDER BY i.tarih DESC, i.id DESC", con, params=d)
    df["tur_adi"] = df["tur"].map(lambda t: ISLEM_TURLERI.get(t, t))
    df["ogun_adi"] = df["ogun"].map(lambda o: OGUNLER.get(o, ""))
    df["neden_adi"] = df["neden"].map(lambda n: FIRE_NEDENLERI.get(n, ""))
    return df


def islem_satirlari(con, k, islem_id):
    i = con.execute("SELECT * FROM ym_islemler WHERE id = ?", [islem_id]).fetchone()
    if not i:
        raise Hata("Kayıt bulunamadı.")
    _depo(con, k, i["depo_id"])
    return pd.read_sql_query("SELECT m.ad AS malzeme, m.birim, -h.miktar AS miktar, -h.deger AS deger, h.gecici FROM ym_hareket h JOIN ym_malzemeler m ON m.id = h.malzeme_id "
                             "WHERE h.islem_id = ? AND h.depo_id = ? AND h.tur <> 'ters' AND h.miktar < 0 ORDER BY h.id", con, params=[islem_id, i["depo_id"]])


@butun
def islem_geri_al(con, k, islem_id, neden):
    kv.izin_iste(k, "yemekhane_yaz")
    i = con.execute("SELECT * FROM ym_islemler WHERE id = ?", [islem_id]).fetchone()
    if not i:
        raise Hata("Kayıt bulunamadı.")
    depo = _depo(con, k, i["depo_id"])
    if i["iptal"]:
        raise Hata("Bu kayıt zaten geri alınmış.")
    if not (neden or "").strip():
        raise Hata("Geri alma nedenini yazın.")
    if not kv.izin(k, "yemekhane_muhasebe") and not (i["kullanici"] == k["ad"] and (i["zaman"] or "")[:10] == date.today().isoformat()):
        raise Hata("Yalnız bugün kendi girdiğiniz kaydı geri alabilirsiniz. Eski ya da başkasının kaydı için muhasebeye başvurun.")
    kv.donem_denetle(con, depo["sirket_id"], i["tarih"], "Geri alınan kayıt")
    if i["tur"] == "iade" and islem_id in _iade_baglari(con, depo["sirket_id"]):
        raise Hata("Bu iade, tedarikçinin iade faturasına bağlı. Önce Fatura karşılaştırma › İade faturaları'ndan bağı kaldırın.")
    hareketler = con.execute("SELECT * FROM ym_hareket WHERE islem_id = ? AND tur <> 'ters' AND ters_id IS NULL ORDER BY id", [islem_id]).fetchall()
    for h in [x for x in hareketler if x["miktar"] > 0]:
        _giris_ters(con, k, h, neden)
    for h in [x for x in hareketler if x["miktar"] < 0]:
        _cikis_ters(con, k, h, neden)
    if con.execute("UPDATE ym_islemler SET iptal = 1, iptal_neden = ? WHERE id = ? AND iptal = 0", [_temiz(neden, 120), islem_id]).rowcount != 1:
        raise Hata("Bu kayıt bu sırada başka bir kullanıcı tarafından geri alındı.")
    kv.gunluk(con, k["ad"], "Yemekhane kaydı geri alındı", f"işlem #{islem_id}", ISLEM_TURLERI.get(i["tur"], i["tur"]), _temiz(neden, 120))
    con.commit()


@butun
def mal_kabul_geri_al(con, k, belge_id, neden):
    kv.izin_iste(k, "yemekhane_yaz")
    b = _belge(con, k, belge_id)
    if b["durum"] != "onayli":
        raise Hata("Bu belge stoğa alınmış değil.")
    if not (neden or "").strip():
        raise Hata("Geri alma nedenini yazın.")
    if b["asil_kaynak"]:
        raise Hata("Bu kayıt bir e-İrsaliyeyle birleştirilmiş. Önce birleştirmeyi geri alın (Mal kabul › Geçmiş), sonra mal kabulü geri alın.")
    if b["kaynak"] == "acilis":
        kv.izin_iste(k, "yemekhane_muhasebe")
    elif not kv.izin(k, "yemekhane_muhasebe") and not (b["onaylayan"] == k["ad"] and (b["onay_zaman"] or "")[:10] == date.today().isoformat()):
        raise Hata("Yalnız bugün kendi onayladığınız mal kabulü geri alabilirsiniz. Eskisi için muhasebeye başvurun.")
    baglar = con.execute("SELECT g.* FROM ym_fatura_bag g JOIN ym_irsaliye_satir s ON s.id = g.satir_id WHERE s.irsaliye_id = ? AND g.iptal = 0 ORDER BY g.id",
                         [belge_id]).fetchall()
    if baglar:
        if b["kaynak"] != "fatura":
            raise Hata("Bu mal kabul bir faturayla eşleştirilmiş. Önce fatura eşleşmesini geri alın (Yemekhane › Fatura karşılaştırma), sonra mal kabulü geri alın.")
        _bag_geri_al(con, k, b["sirket_id"], baglar, neden)
    for h in con.execute("SELECT * FROM ym_hareket WHERE belge_id = ? AND tur IN ('giris', 'acilis') AND ters_id IS NULL ORDER BY id", [belge_id]).fetchall():
        kv.donem_denetle(con, b["sirket_id"], h["tarih"], "Geri alınan giriş")
        _giris_ters(con, k, h, neden)
    if b["hareket_id"]:
        km.hareket_iptal(con, k, b["hareket_id"], neden, urun_islemi=True)
    yeni = "iptal" if b["kaynak"] in ("elle", "kagit") else "bekliyor"
    if con.execute("UPDATE ym_irsaliyeler SET durum = ?, hareket_id = NULL, onaylayan = NULL, onay_zaman = NULL, aciklama = ? WHERE id = ? AND durum = 'onayli'",
                   [yeni, ("Geri alındı: " + _temiz(neden, 100)), belge_id]).rowcount != 1:
        raise Hata("Belge bu sırada başka bir kullanıcı tarafından işlendi.")
    kv.gunluk(con, k["ad"], "Yemekhane mal kabulü geri alındı", f"belge #{belge_id}", None, _temiz(neden, 120))
    con.commit()
    return yeni


def personel_sayisi(con, depo_id):
    return int(kv.ayar(con, f"ym_personel|{depo_id}") or 0)


@butun
def personel_kaydet(con, k, depo_id, sayi):
    kv.izin_iste(k, "yemekhane_yaz")
    depo = _depo(con, k, depo_id)
    sayi = int(sayi or 0)
    if not 0 <= sayi <= 5000:
        raise Hata("Personel sayısı 0 – 5.000 arasında olmalı.")
    onceki = personel_sayisi(con, depo["id"])
    if onceki != sayi:
        kv.gunluk(con, k["ad"], "Yemek yiyen personel sayısı", depo["ad"], onceki, sayi)
    con.execute("INSERT INTO ayar (anahtar, deger) VALUES (?, ?) ON CONFLICT(anahtar) DO UPDATE SET deger = excluded.deger", [f"ym_personel|{depo['id']}", str(sayi)])
    con.commit()


def kisi_onerisi(con, depo_id, tarih, ogun):
    depo = con.execute("SELECT * FROM ym_depolar WHERE id = ?", [depo_id]).fetchone()
    if not depo:
        return 0
    t = _tarih(tarih)
    gun = date.fromisoformat(t)
    kalem = "kahvalti" if ogun == "kahvalti" else "yemek"
    sube = "s.sube_id = ?" if depo["sube_id"] else "s.sube_id IN (SELECT id FROM subeler WHERE sirket_id = ?)"
    ogrenci = con.execute(
        "SELECT COUNT(DISTINCT s.ogrenci_id) FROM sozlesmeler s JOIN sozlesme_kalem sk ON sk.sozlesme_id = s.id JOIN kalemler kl ON kl.id = sk.kalem_id "
        f"WHERE {sube} AND s.donem = ? AND kl.kod = ? AND (s.durum = 'onayli' OR (s.durum = 'ayrildi' AND COALESCE(s.ayrilis_tarihi, '') > ?))",
        [depo["sube_id"] or depo["sirket_id"], kv.donem_bugun(gun), kalem, t]).fetchone()[0]
    return int(ogrenci) + personel_sayisi(con, depo_id)


def kisi(con, depo_id, tarih, ogun, k=None):
    if k is not ICERIDEN:
        _okuyan(k)
        _depo(con, k, depo_id)
    r = con.execute("SELECT kisi FROM ym_kisi WHERE depo_id = ? AND tarih = ? AND ogun = ?", [depo_id, _tarih(tarih), ogun]).fetchone()
    return {"kisi": r["kisi"], "kaynak": "elle"} if r else {"kisi": kisi_onerisi(con, depo_id, tarih, ogun), "kaynak": "oneri"}


@butun
def kisi_kaydet(con, k, depo_id, tarih, ogun, sayi):
    kv.izin_iste(k, "yemekhane_yaz")
    depo = _depo(con, k, depo_id)
    t = _islem_tarihi(con, k, depo, tarih, "Kişi sayısı")
    if ogun not in OGUNLER:
        raise Hata("Öğünü seçin.")
    sayi = int(sayi or 0)
    if not 0 <= sayi <= 20000:
        raise Hata("Kişi sayısı 0 – 20.000 arasında olmalı.")
    eski = kisi(con, depo["id"], t, ogun, k=ICERIDEN)
    if eski["kaynak"] == "elle" and eski["kisi"] == sayi:
        return
    con.execute("INSERT INTO ym_kisi (depo_id, tarih, ogun, kisi, kaynak, kullanici, zaman) VALUES (?, ?, ?, ?, 'elle', ?, ?) "
                "ON CONFLICT(depo_id, tarih, ogun) DO UPDATE SET kisi = excluded.kisi, kaynak = 'elle', kullanici = excluded.kullanici, zaman = excluded.zaman",
                [depo["id"], t, ogun, sayi, k["ad"], kv.simdi()])
    kv.gunluk(con, k["ad"], "Yemekhane kişi sayısı", f"depo #{depo['id']} · {t} · {OGUNLER.get(ogun, ogun)}",
              f"{eski['kisi']} ({'öneri' if eski['kaynak'] == 'oneri' else 'elle'})", str(sayi))
    con.commit()


def sayim_bekleyen(con, k, depo_id):
    depo = _depo(con, k, depo_id)
    s = con.execute("SELECT * FROM ym_sayimlar WHERE depo_id = ? AND durum = 'bekliyor' ORDER BY id DESC LIMIT 1", [depo["id"]]).fetchone()
    if not s:
        return None
    df = pd.read_sql_query(
        "SELECT ss.malzeme_id, m.ad AS malzeme, m.birim, m.kategori, ss.kayitli, ss.sayilan, ss.fark, COALESCE(st.miktar, 0) AS stok, COALESCE(st.deger, 0) AS stok_deger, "
        "COALESCE(st.son_fiyat, 0) AS son_fiyat FROM ym_sayim_satir ss JOIN ym_malzemeler m ON m.id = ss.malzeme_id "
        "LEFT JOIN ym_stok st ON st.depo_id = ? AND st.malzeme_id = ss.malzeme_id WHERE ss.sayim_id = ? ORDER BY m.ad COLLATE NOCASE", con, params=[depo["id"], s["id"]])
    df["fiyat"] = [birim_fiyat(d, mk) if mk > 0 and d > 0 else sf for d, mk, sf in zip(df["stok_deger"], df["stok"], df["son_fiyat"])]
    df["deger"] = [deger_hesapla(abs(f), fy) * (1 if f > 0 else -1) for f, fy in zip(df["fark"], df["fiyat"])]
    return {"id": s["id"], "tarih": s["tarih"], "kullanici": s["kullanici"], "aciklama": s["aciklama"], "satirlar": df}


@butun
def sayim_kaydet(con, k, depo_id, tarih, satirlar, aciklama=None):
    kv.izin_iste(k, "yemekhane_yaz")
    depo = _depo(con, k, depo_id)
    tarih = _islem_tarihi(con, k, depo, tarih, "Sayım")
    okunan = _satirlari_oku(con, depo["sirket_id"], satirlar, alan="sayilan", sifir=True)
    if not okunan:
        raise Hata("Sayılan miktar yazılmadı.")
    con.execute("UPDATE ym_sayimlar SET durum = 'iptal', aciklama = 'Yerine yeni sayım girildi' WHERE depo_id = ? AND durum = 'bekliyor'", [depo["id"]])
    con.execute("INSERT INTO ym_sayimlar (sirket_id, depo_id, tarih, durum, aciklama, kullanici, zaman) VALUES (?, ?, ?, 'bekliyor', ?, ?, ?)",
                [depo["sirket_id"], depo["id"], tarih, _temiz(aciklama, 120) or None, k["ad"], kv.simdi()])
    sid = con.execute("SELECT last_insert_rowid()").fetchone()[0]
    farkli = 0
    for m, sayilan in okunan:
        kayitli = con.execute("SELECT COALESCE(SUM(miktar), 0) FROM ym_hareket WHERE depo_id = ? AND malzeme_id = ? AND tarih <= ?", [depo["id"], m["id"], tarih]).fetchone()[0]
        con.execute("INSERT INTO ym_sayim_satir (sayim_id, malzeme_id, sayilan, kayitli, fark) VALUES (?, ?, ?, ?, ?)", [sid, m["id"], sayilan, kayitli, sayilan - kayitli])
        farkli += int(sayilan != kayitli)
    kv.gunluk(con, k["ad"], "Yemekhane sayımı girildi", f"depo #{depo['id']}", None, f"{tarih} · {len(okunan)} malzeme, {farkli} fark")
    con.commit()
    return sid, farkli


@butun
def sayim_iptal(con, k, sayim_id, neden=None):
    kv.izin_iste(k, "yemekhane_yaz")
    s = con.execute("SELECT * FROM ym_sayimlar WHERE id = ?", [sayim_id]).fetchone()
    if not s:
        raise Hata("Sayım bulunamadı.")
    _depo(con, k, s["depo_id"])
    if con.execute("UPDATE ym_sayimlar SET durum = 'iptal', aciklama = ? WHERE id = ? AND durum = 'bekliyor'", [_temiz(neden, 120) or "İptal edildi", sayim_id]).rowcount != 1:
        raise Hata("Bu sayım onay beklemiyor.")
    kv.gunluk(con, k["ad"], "Yemekhane sayımı iptal edildi", f"sayım #{sayim_id} · {s['tarih'][8:10]}.{s['tarih'][5:7]}.{s['tarih'][:4]}", "onay bekliyor", _temiz(neden, 120) or "iptal")
    con.commit()


@butun
def sayim_onayla(con, k, sayim_id):
    kv.izin_iste(k, "yemekhane_muhasebe")
    s = con.execute("SELECT * FROM ym_sayimlar WHERE id = ?", [sayim_id]).fetchone()
    if not s or s["durum"] != "bekliyor":
        raise Hata("Bu sayım onay beklemiyor.")
    depo = _depo(con, k, s["depo_id"])
    km.ileri_tarih_denetle(s["tarih"], "Sayım tarihi")
    kv.donem_denetle(con, depo["sirket_id"], s["tarih"], "Sayım")
    fazla = noksan = noksan_kesin = 0
    for r in con.execute("SELECT * FROM ym_sayim_satir WHERE sayim_id = ? ORDER BY malzeme_id", [sayim_id]).fetchall():
        m, deger = _malzeme(con, r["malzeme_id"], depo["sirket_id"]), 0
        if r["fark"] > 0:
            st_ = _stok(con, depo["id"], m["id"])
            fiyat = birim_fiyat(st_["deger"], st_["miktar"]) if st_["miktar"] > 0 and st_["deger"] > 0 else st_["son_fiyat"]
            deger = deger_hesapla(r["fark"], fiyat)
            con.execute("INSERT INTO ym_hareket (sirket_id, depo_id, malzeme_id, tarih, tur, miktar, deger, gecici, sayim_id, aciklama, kullanici, zaman) "
                        "VALUES (?, ?, ?, ?, 'sayim_fazla', ?, ?, 0, ?, 'Sayım fazlası', ?, ?)",
                        [depo["sirket_id"], depo["id"], m["id"], s["tarih"], r["fark"], deger, sayim_id, k["ad"], kv.simdi()])
            hid = con.execute("SELECT last_insert_rowid()").fetchone()[0]
            con.execute("INSERT INTO ym_katman (depo_id, malzeme_id, tarih, kalan, deger, gecici, hareket_id) VALUES (?, ?, ?, ?, ?, 0, ?)",
                        [depo["id"], m["id"], s["tarih"], r["fark"], deger, hid])
            con.execute("INSERT INTO ym_stok (depo_id, malzeme_id, miktar, deger, son_fiyat) VALUES (?, ?, ?, ?, ?) ON CONFLICT(depo_id, malzeme_id) DO UPDATE SET "
                        "miktar = miktar + excluded.miktar, deger = deger + excluded.deger", [depo["id"], m["id"], r["fark"], deger, fiyat])
            fazla += deger
        elif r["fark"] < 0:
            _, maliyet, kesin = _cikis(con, k, depo, m, s["tarih"], -r["fark"], "sayim_noksan", sayim_id=sayim_id, aciklama="Sayım noksanı")
            deger = -maliyet
            noksan += maliyet
            noksan_kesin += kesin
        con.execute("UPDATE ym_sayim_satir SET deger = ? WHERE sayim_id = ? AND malzeme_id = ?", [deger, sayim_id, r["malzeme_id"]])
    hid = None
    if fazla or noksan_kesin:
        h = hesaplar(con)
        hid = km._ekle(con, k, sirket_id=depo["sirket_id"], tarih=s["tarih"], tur="ym_fis", tutar=fazla + noksan_kesin, aciklama=f"Yemekhane sayım farkı: {depo['ad']}"[:200])
        _fis_yaz(con, hid, [(h["stok"], "İlk madde ve malzeme (sayım fazlası)", fazla, 0), (h["fazla"], "Sayım ve tesellüm fazlaları", 0, fazla),
                            (h["noksan"], "Sayım ve tesellüm noksanları", noksan_kesin, 0), (h["stok"], "İlk madde ve malzeme (sayım noksanı)", 0, noksan_kesin)])
    if con.execute("UPDATE ym_sayimlar SET durum = 'onayli', hareket_id = ?, onaylayan = ?, onay_zaman = ? WHERE id = ? AND durum = 'bekliyor'",
                   [hid, k["ad"], kv.simdi(), sayim_id]).rowcount != 1:
        raise Hata("Sayım bu sırada başka bir kullanıcı tarafından işlendi.")
    kv.gunluk(con, k["ad"], "Yemekhane sayımı onaylandı", f"depo #{depo['id']}", None, f"fazla {kv.tl(fazla)} · noksan {kv.tl(noksan)}")
    con.commit()
    return {"fazla": fazla, "noksan": noksan, "fis": fazla + noksan_kesin}


EN_COK_GORSEL = 3
GORSEL_HARF = 80
ADAY_GUN = 5
DURUMLAR["birlesti"] = "Elle girilen kayda bağlandı"
FARK_ADLARI = {"ayni": "aynı", "miktar": "miktar farklı", "yalniz_e": "yalnız e-İrsaliyede", "yalniz_k": "yalnız elle girilen kayıtta",
               "birim": "birim çevrilemedi – elle bakın"}


def gorsel_hazirla(veri):
    import belge_okuma
    try:
        return belge_okuma._sakla(belge_okuma._resim_ac(bytes(veri)), kirp=True, harf=GORSEL_HARF)
    except belge_okuma.OkumaHatasi as e:
        raise Hata(str(e))


def _gorselleri_yaz(con, belge_id, hazir):
    sira = con.execute("SELECT COALESCE(MAX(sira), 0) FROM ym_irsaliye_gorsel WHERE irsaliye_id = ?", [belge_id]).fetchone()[0]
    if sira + len(hazir) > EN_COK_GORSEL:
        raise Hata(f"Bir belgeye en çok {EN_COK_GORSEL} fotoğraf eklenir.")
    for n, g in enumerate(hazir, sira + 1):
        con.execute("INSERT INTO ym_irsaliye_gorsel (irsaliye_id, sira, veri, zaman) VALUES (?, ?, ?, ?)", [belge_id, n, g, kv.simdi()])


@butun
def gorsel_ekle(con, k, belge_id, gorseller):
    kv.izin_iste(k, "yemekhane_yaz")
    b = _belge(con, k, belge_id)
    if b["kaynak"] == "acilis" or b["durum"] == "iptal":
        raise Hata("Bu belgeye fotoğraf eklenmez.")
    hazir = [gorsel_hazirla(g) for g in gorseller or []]
    if not hazir:
        raise Hata("Fotoğraf seçin.")
    _gorselleri_yaz(con, belge_id, hazir)
    if b["kaynak"] == "elle":
        con.execute("UPDATE ym_irsaliyeler SET kaynak = 'kagit' WHERE id = ?", [belge_id])
    elif b["asil_kaynak"] == "elle":
        con.execute("UPDATE ym_irsaliyeler SET asil_kaynak = 'kagit' WHERE id = ?", [belge_id])
    kv.gunluk(con, k["ad"], "İrsaliye fotoğrafı eklendi", f"irsaliye #{belge_id}", None, f"{len(hazir)} fotoğraf")
    con.commit()
    return len(hazir)


def belge_gorselleri(con, k, belge_id):
    kv.izin_iste(k, "yemekhane_gor")
    _belge(con, k, belge_id)
    return [bytes(r[0]) for r in con.execute("SELECT veri FROM ym_irsaliye_gorsel WHERE irsaliye_id = ? ORDER BY sira", [belge_id])]


def belge_ozeti(con, k, belge_id):
    b = dict(_belge(con, k, belge_id))
    b["gorsel"] = con.execute("SELECT COUNT(*) FROM ym_irsaliye_gorsel WHERE irsaliye_id = ?", [belge_id]).fetchone()[0]
    e = con.execute("SELECT id FROM ym_irsaliyeler WHERE yerine_id = ? AND durum = 'birlesti'", [belge_id]).fetchone()
    b["e_irsaliye_id"] = e[0] if e else None
    return b


def gorselleri_imha(con, sinir):
    idler = [r[0] for r in con.execute("SELECT DISTINCT i.id FROM ym_irsaliyeler i JOIN ym_irsaliye_gorsel g ON g.irsaliye_id = i.id WHERE i.tarih < ?", [sinir])]
    if idler:
        con.execute(f"DELETE FROM ym_irsaliye_gorsel WHERE irsaliye_id IN ({','.join('?' * len(idler))})", idler)
    porsiyon = [r[0] for r in con.execute("SELECT DISTINCT b.id FROM ym_porsiyon_belge b JOIN ym_porsiyon_gorsel g ON g.belge_id = b.id WHERE b.tarih < ?", [sinir])]
    if porsiyon:
        con.execute(f"DELETE FROM ym_porsiyon_gorsel WHERE belge_id IN ({','.join('?' * len(porsiyon))})", porsiyon)
    return len(idler) + len(porsiyon)


def _unvan_ayni(a, b):
    import difflib
    a, b = ip.sade_ad(a), ip.sade_ad(b)
    if not a or not b:
        return False
    sa, sb = a.split(), b.split()
    n = 2 if min(len(sa), len(sb)) >= 2 else 1
    if a == b or (sa[:n] == sb[:n] and len(" ".join(sa[:n])) >= 4):
        return True
    return difflib.SequenceMatcher(None, a, b).ratio() >= 0.75


def tedarikciler(con, sirket_id, gun=400, k=None):
    _okuyan(k)
    sinir = (date.today() - timedelta(days=gun)).isoformat()
    sonuc, gorulen = [], set()
    for r in con.execute("SELECT satici_unvan, satici_vkn FROM ym_irsaliyeler WHERE sirket_id = ? AND kaynak <> 'acilis' AND durum = 'onayli' AND tarih >= ? "
                         "AND COALESCE(satici_unvan, '') <> '' ORDER BY tarih DESC, id DESC", [sirket_id, sinir]):
        a = r["satici_vkn"] or ip.sade_ad(r["satici_unvan"])
        if a not in gorulen:
            gorulen.add(a)
            sonuc.append({"unvan": r["satici_unvan"], "vkn": r["satici_vkn"] or ""})
    return sonuc


def son_alim(con, k, sirket_id, tedarikci, vkn=None, belge=3):
    kv.izin_iste(k, "yemekhane_gor")
    vkn = "".join(c for c in str(vkn or "") if c.isdigit())
    gorulen = {d["id"] for d in depolar(con, sirket_id, k, hepsi=True)}
    idler = []
    for r in con.execute("SELECT id, depo_id, satici_unvan, satici_vkn FROM ym_irsaliyeler WHERE sirket_id = ? AND kaynak <> 'acilis' AND durum = 'onayli' "
                         "ORDER BY tarih DESC, id DESC LIMIT 500", [sirket_id]):
        if r["depo_id"] not in gorulen:
            continue
        if (vkn and r["satici_vkn"] == vkn) or (not (vkn and r["satici_vkn"]) and _unvan_ayni(r["satici_unvan"], tedarikci)):
            idler.append(r["id"])
            if len(idler) >= belge:
                break
    sonuc, var = [], set()
    for bid in idler:
        for s in con.execute("SELECT s.malzeme_id, s.teslim FROM ym_irsaliye_satir s JOIN ym_malzemeler m ON m.id = s.malzeme_id AND m.aktif = 1 "
                             "WHERE s.irsaliye_id = ? AND s.teslim > 0 ORDER BY s.sira", [bid]):
            if s["malzeme_id"] not in var:
                var.add(s["malzeme_id"])
                sonuc.append({"malzeme_id": s["malzeme_id"], "miktar": s["teslim"]})
    return sonuc


def _ad_benzer(a, b):
    import difflib
    a, b = ip.sade_ad(a), ip.sade_ad(b)
    if not a or not b:
        return False
    return a in b or b in a or difflib.SequenceMatcher(None, a, b).ratio() >= 0.6


def _karsilastir(con, e, kb):
    ks = [dict(s) for s in con.execute("SELECT s.*, m.ad AS malzeme, m.birim AS kart FROM ym_irsaliye_satir s JOIN ym_malzemeler m ON m.id = s.malzeme_id "
                                       "WHERE s.irsaliye_id = ? AND s.malzeme_id IS NOT NULL ORDER BY s.sira", [kb["id"]])]
    es = [dict(s) for s in con.execute("SELECT * FROM ym_irsaliye_satir WHERE irsaliye_id = ? ORDER BY sira", [e["id"]])]
    bos, sonuc, bekleyen = {s["id"]: s for s in ks}, [], []
    for s in es:
        mid, c = esleme_bul(con, e["sirket_id"], e["satici_vkn"], s["ad"], s["birim_kodu"])
        hedef = next((x for x in bos.values() if x["malzeme_id"] == mid), None) if mid else None
        if hedef:
            del bos[hedef["id"]]
            sonuc.append((s, hedef, c))
        else:
            bekleyen.append(s)
    for s in bekleyen:
        hedef = next((x for x in bos.values() if _ad_benzer(s["ad"], x["malzeme"])), None)
        if hedef:
            del bos[hedef["id"]]
        sonuc.append((s, hedef, None))
    liste = []
    for s, hedef, c in sorted(sonuc, key=lambda x: x[0]["sira"]):
        if not hedef:
            liste.append({"ad": s["ad"], "malzeme_id": None, "e_satir": s["id"], "k_satir": None, "carpan": None, "e_miktar": None, "k_miktar": None,
                          "fark": None, "durum": "yalniz_e", "e_belge": int(s["miktar"] or 0), "birim_kodu": s["birim_kodu"]})
            continue
        if not c:
            _, kart, dogrudan = ip.birim_bilgisi(s["birim_kodu"])
            c = int(dogrudan * BINDE) if kart == hedef["kart"] and dogrudan else carpan_onerisi(s["ad"], s["birim_kodu"], hedef["kart"])
        em = (int(s["miktar"] or 0) * c + BINDE // 2) // BINDE if c else None
        km_ = int(hedef["teslim"] or 0)
        liste.append({"ad": s["ad"], "malzeme_id": hedef["malzeme_id"], "e_satir": s["id"], "k_satir": hedef["id"], "carpan": c, "e_miktar": em, "k_miktar": km_,
                      "fark": None if em is None else km_ - em, "durum": "birim" if em is None else ("ayni" if em == km_ else "miktar"),
                      "e_belge": int(s["miktar"] or 0), "birim_kodu": s["birim_kodu"]})
    for x in bos.values():
        if int(x["teslim"] or 0) > 0:
            liste.append({"ad": x["malzeme"], "malzeme_id": x["malzeme_id"], "e_satir": None, "k_satir": x["id"], "carpan": None, "e_miktar": None,
                          "k_miktar": int(x["teslim"]), "fark": None, "durum": "yalniz_k", "e_belge": None, "birim_kodu": None})
    return liste


def _yerine_uygun(e, kb):
    return (e["kaynak"] == "e_irsaliye" and e["durum"] == "bekliyor" and kb["durum"] == "onayli" and kb["kaynak"] in ("elle", "kagit")
            and not kb["asil_kaynak"] and e["sirket_id"] == kb["sirket_id"])


def yerine_adaylari(con, k, belge_id):
    kv.izin_iste(k, "yemekhane_gor")
    e = _belge(con, k, belge_id)
    if e["kaynak"] != "e_irsaliye" or e["durum"] != "bekliyor":
        return []
    gun = date.fromisoformat(e["tarih"])
    alt, ust = (gun - timedelta(days=ADAY_GUN)).isoformat(), (gun + timedelta(days=ADAY_GUN)).isoformat()
    gorulen = {d["id"] for d in depolar(con, e["sirket_id"], k, hepsi=True)}
    sonuc = []
    for kb in con.execute("SELECT i.*, d.ad AS depo FROM ym_irsaliyeler i LEFT JOIN ym_depolar d ON d.id = i.depo_id WHERE i.sirket_id = ? AND i.durum = 'onayli' "
                          "AND i.kaynak IN ('elle', 'kagit') AND i.asil_kaynak IS NULL AND ((i.tarih BETWEEN ? AND ?) OR (i.teslim_tarihi BETWEEN ? AND ?)) "
                          "ORDER BY i.id DESC", [e["sirket_id"], alt, ust, alt, ust]).fetchall():
        if kb["depo_id"] not in gorulen:
            continue
        if kb["satici_vkn"] and e["satici_vkn"]:
            if kb["satici_vkn"] != e["satici_vkn"]:
                continue
        elif not _unvan_ayni(kb["satici_unvan"], e["satici_unvan"]):
            continue
        fark = _karsilastir(con, e, kb)
        kalem = sum(1 for f in fark if f["e_satir"])
        ortak = sum(1 for f in fark if f["e_satir"] and f["k_satir"])
        ayni_no = bool(kb["no"] and e["no"] and kb["no"].strip().casefold() == e["no"].strip().casefold())
        uzaklik = min(abs((date.fromisoformat(t) - gun).days) for t in (kb["tarih"], kb["teslim_tarihi"]) if t)
        sonuc.append({"id": kb["id"], "tarih": kb["tarih"], "teslim_tarihi": kb["teslim_tarihi"], "satici_unvan": kb["satici_unvan"], "no": kb["no"],
                      "depo": kb["depo"], "ortak": ortak, "kalem": kalem, "ayni_no": ayni_no,
                      "puan": (100 if ayni_no else 0) + (round(60 * ortak / kalem) if kalem else 0) - 5 * uzaklik})
    return sorted(sonuc, key=lambda x: (-x["puan"], -x["id"]))


def yerine_farklari(con, k, e_id, k_id):
    kv.izin_iste(k, "yemekhane_gor")
    e, kb = _belge(con, k, e_id), _belge(con, k, k_id)
    if e["sirket_id"] != kb["sirket_id"]:
        raise Hata("Belgeler aynı şirketin değil.")
    return _karsilastir(con, e, kb)


@butun
def yerine_gecir(con, k, e_id, k_id):
    kv.izin_iste(k, "yemekhane_yaz")
    e, kb = _belge(con, k, e_id), _belge(con, k, k_id)
    if not _yerine_uygun(e, kb):
        raise Hata("Bu iki belge birleştirilemez (e-İrsaliye onay bekliyor, öbür kayıt elle / kâğıtla stoğa alınmış ve başka belgeye bağlanmamış olmalı). Sayfayı yenileyin.")
    if kb["satici_vkn"] and e["satici_vkn"] and kb["satici_vkn"] != e["satici_vkn"]:
        raise Hata("İki belgenin tedarikçisi farklı (vergi numaraları tutmuyor).")
    fark = _karsilastir(con, e, kb)
    if con.execute("UPDATE ym_irsaliyeler SET durum = 'birlesti', yerine_id = ?, depo_id = ?, onaylayan = ?, onay_zaman = ? WHERE id = ? AND durum = 'bekliyor'",
                   [k_id, kb["depo_id"], k["ad"], kv.simdi(), e_id]).rowcount != 1:
        raise Hata("e-İrsaliye bu sırada başka bir kullanıcı tarafından işlendi.")
    if con.execute("UPDATE ym_irsaliyeler SET asil_kaynak = kaynak, asil_no = no, kaynak = 'e_irsaliye', no = ?, satici_vkn = ?, satici_unvan = ?, fatura_no = ?, "
                   "siparis_no = ? WHERE id = ? AND durum = 'onayli' AND asil_kaynak IS NULL",
                   [e["no"], e["satici_vkn"], e["satici_unvan"] or kb["satici_unvan"], e["fatura_no"], e["siparis_no"], k_id]).rowcount != 1:
        raise Hata("Elle girilen kayıt bu sırada değişti.")
    for f in fark:
        if f["e_satir"] and f["k_satir"] and f["carpan"]:
            _esleme_yaz(con, e["sirket_id"], e["satici_vkn"], f["ad"], f["birim_kodu"], f["malzeme_id"], f["carpan"])
    farkli = [f for f in fark if f["durum"] != "ayni"]
    kv.gunluk(con, k["ad"], "e-İrsaliye elle girilen kaydın yerine geçti", f"irsaliye #{k_id}", None, f"e-İrsaliye #{e_id} · {len(farkli)} farklı kalem")
    con.commit()
    return farkli


@butun
def yerine_geri_al(con, k, k_id, neden):
    kv.izin_iste(k, "yemekhane_yaz")
    kb = _belge(con, k, k_id)
    e = con.execute("SELECT * FROM ym_irsaliyeler WHERE yerine_id = ? AND durum = 'birlesti'", [k_id]).fetchone()
    if not kb["asil_kaynak"] or not e:
        raise Hata("Bu kayıt bir e-İrsaliyeyle birleştirilmemiş.")
    neden = _temiz(neden, 120)
    if not neden:
        raise Hata("Geri alma nedenini yazın.")
    if not kv.izin(k, "yemekhane_muhasebe") and not (e["onaylayan"] == k["ad"] and (e["onay_zaman"] or "")[:10] == date.today().isoformat()):
        raise Hata("Yalnız bugün kendi yaptığınız birleştirmeyi geri alabilirsiniz. Eskisi için muhasebeye başvurun.")
    con.execute("UPDATE ym_irsaliyeler SET kaynak = asil_kaynak, no = asil_no, asil_kaynak = NULL, asil_no = NULL, fatura_no = NULL, siparis_no = NULL WHERE id = ?", [k_id])
    con.execute("UPDATE ym_irsaliyeler SET durum = 'bekliyor', yerine_id = NULL, onaylayan = NULL, onay_zaman = NULL WHERE id = ?", [e["id"]])
    kv.gunluk(con, k["ad"], "e-İrsaliye birleştirmesi geri alındı", f"irsaliye #{k_id}", None, neden)
    con.commit()
    return e["id"]


FIYAT_KAYNAKLARI["fatura"] = "fatura (kesin değer)"
KAYNAKLAR["fatura"] = "Fatura (irsaliye yerine)"
FATURASIZ_GUN = 7
FIYAT_FARKI_BINDE = 5
FARK_TURLERI = {"faturasiz": "Faturası gelmeyen irsaliye", "irsaliyesiz": "İrsaliyesi olmayan fatura", "miktar": "Miktar farkı", "fiyat": "Fiyat farkı",
                "fatura_fazla": "Faturada var, irsaliyede yok", "irsaliye_fazla": "İrsaliyede var, faturada yok"}
FARK_DURUMLARI = {"": "İncelenmedi", "tamam": "İncelendi – sorun yok", "sorunlu": "Sorunlu"}


def _yuvarla_bol(pay, payda):
    return int((Decimal(pay) / Decimal(payda)).to_integral_value(rounding="ROUND_HALF_UP"))


def _oranla(toplam, agirliklar):
    t, sonuc, kum, verilen = sum(agirliklar), [], 0, 0
    for a in agirliklar:
        kum += a
        hedef = _yuvarla_bol(toplam * kum, t) if t else 0
        sonuc.append(hedef - verilen)
        verilen = hedef
    if sonuc and verilen != toplam:
        sonuc[-1] += toplam - verilen
    return sonuc


def _dagit(con, satir_id, katman_idler, fark, yalniz_katman=False):
    parcalar = []
    for kid in katman_idler:
        kt = con.execute("SELECT * FROM ym_katman WHERE id = ?", [kid]).fetchone()
        if kt["kalan"] > 0:
            parcalar.append(("kalan", kt, None, kt["kalan"]))
        for c in con.execute("SELECT c.miktar, h.id AS hid, h.tur, h.islem_id, h.malzeme_id FROM ym_cikis_katman c JOIN ym_hareket h ON h.id = c.hareket_id "
                             "WHERE c.katman_id = ? AND h.ters_id IS NULL AND h.tur <> 'ters' ORDER BY h.id", [kid]).fetchall():
            parcalar.append(("cikis", kt, c, c["miktar"]))
    if not parcalar or not fark:
        return
    aktarma = {}
    for (tur, kt, c, _), d in zip(parcalar, _oranla(fark, [p[3] for p in parcalar])):
        if not d:
            continue
        if tur == "kalan":
            con.execute("UPDATE ym_katman SET deger = deger + ? WHERE id = ?", [d, kt["id"]])
            if not yalniz_katman:
                con.execute("UPDATE ym_stok SET deger = deger + ? WHERE depo_id = ? AND malzeme_id = ?", [d, kt["depo_id"], kt["malzeme_id"]])
        else:
            con.execute("UPDATE ym_cikis_katman SET deger = deger + ?, maliyet = maliyet + ? WHERE hareket_id = ? AND katman_id = ?",
                        [d, 0 if yalniz_katman else d, c["hid"], kt["id"]])
            if not yalniz_katman:
                con.execute("UPDATE ym_hareket SET deger = deger - ? WHERE id = ?", [d, c["hid"]])
            if c["tur"] == "aktarma_cikis":
                a = aktarma.setdefault(c["hid"], [0, c["islem_id"], c["malzeme_id"]])
                a[0] += d
    for d, islem_id, malzeme_id in aktarma.values():
        g = con.execute("SELECT id FROM ym_hareket WHERE islem_id = ? AND malzeme_id = ? AND tur = 'aktarma_giris' AND ters_id IS NULL", [islem_id, malzeme_id]).fetchone()
        if not g:
            raise Hata("Aktarmanın alan depodaki girişi bulunamadı; değer düzeltilemedi.")
        if not yalniz_katman:
            con.execute("UPDATE ym_hareket SET deger = deger + ? WHERE id = ?", [d, g["id"]])
        _dagit(con, satir_id, [r[0] for r in con.execute("SELECT id FROM ym_katman WHERE hareket_id = ? AND satir_id = ?", [g["id"], satir_id])], d, yalniz_katman)


def _dagit_ortalama(con, satir_id, giris, fark, capa):
    if not fark:
        return
    depo_id, mid = giris["depo_id"], giris["malzeme_id"]
    eldeki = con.execute("SELECT COALESCE(SUM(miktar), 0) FROM ym_hareket WHERE depo_id = ? AND malzeme_id = ? AND id <= ?", [depo_id, mid, giris["id"]]).fetchone()[0]
    kalan, paylar, geri_alinan = fark, [], {}
    for h in con.execute("SELECT id, tur, miktar, ters_id, islem_id FROM ym_hareket WHERE depo_id = ? AND malzeme_id = ? AND id > ? ORDER BY id",
                         [depo_id, mid, giris["id"]]).fetchall():
        if h["miktar"] < 0 and h["tur"] != "ters" and eldeki > 0:
            pay = kalan if -h["miktar"] >= eldeki else _yuvarla_bol(kalan * -h["miktar"], eldeki)
            kalan -= pay
            if h["ters_id"] is None:
                paylar.append([h, pay])
            else:
                geri_alinan[h["ters_id"]] = pay
        elif h["tur"] == "ters" and h["id"] in geri_alinan:
            kalan += geri_alinan.pop(h["id"])
        eldeki += h["miktar"]
    if kalan:
        if _stok(con, depo_id, mid)["miktar"] > 0:
            con.execute("UPDATE ym_stok SET deger = deger + ? WHERE depo_id = ? AND malzeme_id = ?", [kalan, depo_id, mid])
        elif paylar:
            paylar[-1][1] += kalan
        else:
            raise Hata("Değer farkı dağıtılamadı: bu malın depoda ne stoğu ne de geri alınmamış çıkışı var.")
    for h, pay in paylar:
        if not pay:
            continue
        con.execute("UPDATE ym_hareket SET deger = deger - ? WHERE id = ?", [pay, h["id"]])
        c = con.execute("SELECT c.katman_id FROM ym_cikis_katman c JOIN ym_katman kt ON kt.id = c.katman_id WHERE c.hareket_id = ? AND kt.satir_id = ? "
                        "ORDER BY (c.katman_id = ?) DESC, c.katman_id LIMIT 1", [h["id"], satir_id, capa]).fetchone()
        if c:
            con.execute("UPDATE ym_cikis_katman SET maliyet = maliyet + ? WHERE hareket_id = ? AND katman_id = ?", [pay, h["id"], c[0]])
        else:
            con.execute("INSERT INTO ym_cikis_katman (hareket_id, katman_id, miktar, deger, gecici, maliyet) VALUES (?, ?, 0, 0, 1, ?)", [h["id"], capa, pay])
        if h["tur"] == "aktarma_cikis":
            g = con.execute("SELECT * FROM ym_hareket WHERE islem_id = ? AND malzeme_id = ? AND tur = 'aktarma_giris' AND ters_id IS NULL", [h["islem_id"], mid]).fetchone()
            if not g:
                raise Hata("Aktarmanın alan depodaki girişi bulunamadı; değer düzeltilemedi.")
            con.execute("UPDATE ym_hareket SET deger = deger + ? WHERE id = ?", [pay, g["id"]])
            _dagit_ortalama(con, satir_id, g, pay, capa)


def _farki_dagit(con, satir_id, h, fark):
    kt = [r[0] for r in con.execute("SELECT id FROM ym_katman WHERE hareket_id = ? ORDER BY id", [h["id"]])]
    if yontem(con) == "fifo" or not kt:
        _dagit(con, satir_id, kt, fark)
    else:
        _dagit(con, satir_id, kt, fark, yalniz_katman=True)
        _dagit_ortalama(con, satir_id, h, fark, kt[0])
    return bool(con.execute("SELECT 1 FROM ym_stok WHERE malzeme_id = ? AND deger < 0", [h["malzeme_id"]]).fetchone()
                or con.execute("SELECT 1 FROM ym_hareket WHERE malzeme_id = ? AND miktar < 0 AND deger > 0 AND tur <> 'ters' AND ters_id IS NULL",
                               [h["malzeme_id"]]).fetchone())


def _satir_katmanlari(con, satir_id):
    return [r[0] for r in con.execute("SELECT id FROM ym_katman WHERE satir_id = ?", [satir_id])]


def _gecici_bayraklari(con, satir_id):
    kt = _satir_katmanlari(con, satir_id)
    if not kt:
        return
    yer = ",".join("?" * len(kt))
    for (hid,) in con.execute(f"SELECT DISTINCT hareket_id FROM ym_cikis_katman WHERE katman_id IN ({yer})", kt).fetchall():
        g = con.execute("SELECT 1 FROM ym_cikis_katman c JOIN ym_katman k ON k.id = c.katman_id WHERE c.hareket_id = ? AND k.gecici = 1 LIMIT 1", [hid]).fetchone()
        con.execute("UPDATE ym_hareket SET gecici = ? WHERE id = ?", [int(bool(g)), hid])
    for (hid,) in con.execute(f"SELECT DISTINCT hareket_id FROM ym_katman WHERE id IN ({yer}) AND hareket_id IS NOT NULL", kt).fetchall():
        g = con.execute("SELECT 1 FROM ym_katman WHERE hareket_id = ? AND gecici = 1 LIMIT 1", [hid]).fetchone()
        con.execute("UPDATE ym_hareket SET gecici = ? WHERE id = ? AND tur = 'aktarma_giris'", [int(bool(g)), hid])


def _giris_hareketi(con, satir_id):
    h = con.execute("SELECT * FROM ym_hareket WHERE satir_id = ? AND tur = 'giris' AND ters_id IS NULL", [satir_id]).fetchone()
    if not h:
        raise Hata("Bu irsaliye satırının stoğa girişi yok (geri alınmış olabilir).")
    return h


def _kesinlestir(con, satir_id, yeni_deger, kesin_tarih):
    h = _giris_hareketi(con, satir_id)
    con.execute("UPDATE ym_hareket SET deger = ?, gecici = 0 WHERE id = ?", [yeni_deger, h["id"]])
    eksi = _farki_dagit(con, satir_id, h, yeni_deger - h["deger"])
    con.execute("UPDATE ym_katman SET gecici = 0, kesin_tarih = ? WHERE satir_id = ?", [kesin_tarih, satir_id])
    _gecici_bayraklari(con, satir_id)
    if yeni_deger > 0:
        con.execute("UPDATE ym_stok SET son_fiyat = ? WHERE depo_id = ? AND malzeme_id = ?", [birim_fiyat(yeni_deger, h["miktar"]), h["depo_id"], h["malzeme_id"]])
    if eksi:
        m = _malzeme(con, h["malzeme_id"])
        raise Hata(f"“{m['ad']}”: faturadaki tutar geçici değerden çok düşük; düzeltme stok değerini ya da bir çıkışın maliyetini eksiye düşürüyor. "
                   "Fatura satırını ve eşleşen irsaliyeyi denetleyin.")
    return h["deger"]


def _geciciye_dondur(con, satir_id, eski_deger):
    h = _giris_hareketi(con, satir_id)
    con.execute("UPDATE ym_hareket SET deger = ?, gecici = 1 WHERE id = ?", [eski_deger, h["id"]])
    eksi = _farki_dagit(con, satir_id, h, eski_deger - h["deger"])
    kt = _satir_katmanlari(con, satir_id)
    con.execute("UPDATE ym_katman SET gecici = 1, kesin_tarih = NULL WHERE satir_id = ?", [satir_id])
    if kt:
        con.execute(f"UPDATE ym_cikis_katman SET gecici = 1 WHERE katman_id IN ({','.join('?' * len(kt))})", kt)
    _gecici_bayraklari(con, satir_id)
    if eksi:
        raise Hata("Geri alma stok değerini eksiye düşürüyor; önce bu maldan yapılan çıkışları denetleyin.")


def _fatura(ana_con, uuid):
    try:
        f = ana_con.execute("SELECT f.uuid, f.fatura_no, f.tarih, f.tip, f.satici_vkn, COALESCE(sa.unvan, f.satici_unvan) AS firma, f.birim, f.irsaliyeli, "
                            "f.irsaliye_nolar, f.tl_kdv_haric FROM faturalar f LEFT JOIN saticilar sa ON sa.vkn = f.satici_vkn WHERE f.uuid = ?", [uuid]).fetchone()
    except Exception:
        f = ana_con.execute("SELECT f.uuid, f.fatura_no, f.tarih, f.tip, f.satici_vkn, f.satici_unvan AS firma, f.birim, f.irsaliyeli, NULL AS irsaliye_nolar, "
                            "f.tl_kdv_haric FROM faturalar f WHERE f.uuid = ?", [uuid]).fetchone()
    if not f:
        raise Hata("Fatura bulunamadı (silinmiş olabilir).")
    ad = ("uuid", "fatura_no", "tarih", "tip", "satici_vkn", "firma", "birim", "irsaliyeli", "irsaliye_nolar", "tl_kdv_haric")
    f = dict(zip(ad, f))
    f["tarih"] = str(f["tarih"])[:10]
    f["irsaliye_nolar"] = [x.strip().upper() for x in str(f["irsaliye_nolar"] or "").split(",") if x.strip()]
    return f


def _fatura_satirlari(ana_con, uuid):
    sonuc = []
    for r in ana_con.execute("SELECT sira, mal_adi, miktar, birim_adi, tl_net_tutar FROM satirlar WHERE fatura_uuid = ? ORDER BY sira", [uuid]):
        if r[2] is None or r[4] is None or float(r[2]) <= 0:
            continue
        sonuc.append({"sira": int(r[0]), "ad": str(r[1] or ""), "miktar": int(round(float(r[2]) * BINDE)), "birim_kodu": _birim_kodu_bul(r[3]),
                      "birim_adi": str(r[3] or ""), "tutar": int(round(float(r[4]) * 100))})
    return sonuc


def _fatura_uygun(con, ana_con, sirket_id, f):
    import stok
    from fatura_parser import iade_mi
    birimler = stok.sirket_birimleri(con, sirket_id)
    if birimler and f["birim"] not in birimler:
        raise Hata("Bu fatura başka bir şirketin / kurumun faturası.")
    g = stok.gecersiz_faturalar(ana_con).get(f["uuid"])
    if g:
        raise Hata(f"{f['fatura_no']} numaralı fatura “{g}” olarak işaretli; geçersiz fatura yemekhane stoğuna işlenmez.")
    if iade_mi(f["tip"]):
        raise Hata("İade faturası irsaliyeyle eşleştirilmez. İade edilen malı Bugün › Fire / iade'den düşün, sonra faturayı Fatura karşılaştırma › "
                   "İade faturaları'nda o iadeye bağlayın.")


def yemekhane_tedarikcileri(con, sirket_id):
    return {r[0] for r in con.execute("SELECT DISTINCT satici_vkn FROM ym_irsaliyeler WHERE sirket_id = ? AND durum = 'onayli' AND kaynak <> 'acilis' "
                                      "AND COALESCE(satici_vkn, '') <> ''", [sirket_id])}


def fatura_listesi(con, k, ana_con, sirket_id, gun=120, tum=False):
    kv.izin_iste(k, "yemekhane_muhasebe")
    import stok
    from fatura_parser import iade_mi
    birimler, vknler = stok.sirket_birimleri(con, sirket_id), sorted(yemekhane_tedarikcileri(con, sirket_id))
    ks_, d = ["f.tarih >= ?"], [(date.today() - timedelta(days=gun)).isoformat()]
    if birimler:
        ks_.append(f"f.birim IN ({', '.join('?' for _ in birimler)})"); d += birimler
    if not tum:
        if not vknler:
            return pd.DataFrame(columns=["uuid", "tarih", "fatura_no", "vkn", "firma", "tutar", "irsaliye_nolar", "irsaliyeli", "durum"])
        ks_.append(f"f.satici_vkn IN ({', '.join('?' for _ in vknler)})"); d += vknler
    try:
        df = pd.read_sql_query("SELECT f.uuid, f.tarih, f.fatura_no, f.satici_vkn AS vkn, COALESCE(sa.unvan, f.satici_unvan) AS firma, f.tl_kdv_haric AS tutar, "
                               "f.irsaliye_nolar, f.irsaliyeli, f.tip FROM faturalar f LEFT JOIN saticilar sa ON sa.vkn = f.satici_vkn "
                               f"WHERE {' AND '.join(ks_)} ORDER BY f.tarih DESC, f.fatura_no", ana_con, params=d)
    except Exception:
        return pd.DataFrame(columns=["uuid", "tarih", "fatura_no", "vkn", "firma", "tutar", "irsaliye_nolar", "irsaliyeli", "durum"])
    df = df[~df["tip"].map(iade_mi).astype(bool)].drop(columns=["tip"]).reset_index(drop=True)
    bagli = {r[0] for r in con.execute("SELECT DISTINCT fatura_uuid FROM ym_fatura_bag WHERE sirket_id = ? AND iptal = 0", [sirket_id])}
    kabul = {r[0] for r in con.execute("SELECT DISTINCT s.fatura_uuid FROM ym_irsaliye_satir s JOIN ym_irsaliyeler i ON i.id = s.irsaliye_id "
                                       "WHERE i.sirket_id = ? AND i.durum <> 'iptal' AND s.fatura_uuid IS NOT NULL", [sirket_id])}
    gecersiz = stok.gecersiz_faturalar(ana_con)
    df["tarih"] = df["tarih"].astype(str).str[:10]
    df["durum"] = ["gecersiz" if u in gecersiz else "mal_kabul" if u in kabul else "bagli" if u in bagli else "bekliyor" for u in df["uuid"]]
    return df


def _aday_irsaliyeler(con, k, sirket_id, f):
    gorulen = {d["id"] for d in depolar(con, sirket_id, k, hepsi=True)}
    gun = date.fromisoformat(f["tarih"])
    alt, ust = (gun - timedelta(days=35)).isoformat(), (gun + timedelta(days=3)).isoformat()
    sonuc = []
    for b in con.execute("SELECT i.*, d.ad AS depo FROM ym_irsaliyeler i LEFT JOIN ym_depolar d ON d.id = i.depo_id WHERE i.sirket_id = ? AND i.durum = 'onayli' "
                         "AND i.kaynak IN ('e_irsaliye', 'elle', 'kagit') ORDER BY i.tarih, i.id", [sirket_id]).fetchall():
        if b["depo_id"] not in gorulen:
            continue
        if b["satici_vkn"]:
            if b["satici_vkn"] != f["satici_vkn"]:
                continue
        elif not _unvan_ayni(b["satici_unvan"], f["firma"]):
            continue
        acik = con.execute("SELECT COUNT(*) FROM ym_irsaliye_satir s WHERE s.irsaliye_id = ? AND s.malzeme_id IS NOT NULL AND s.teslim > 0 "
                           "AND NOT EXISTS (SELECT 1 FROM ym_fatura_bag g WHERE g.satir_id = s.id AND g.iptal = 0)", [b["id"]]).fetchone()[0]
        if not acik:
            continue
        no = (b["no"] or "").strip().upper()
        if (no and no in f["irsaliye_nolar"]) or (b["fatura_no"] and f["fatura_no"] and b["fatura_no"].strip().upper() == f["fatura_no"].strip().upper()):
            yol = "no"
        elif alt <= (b["teslim_tarihi"] or b["tarih"]) <= ust:
            yol = "tarih"
        else:
            continue
        sonuc.append({"id": b["id"], "no": b["no"], "tarih": b["tarih"], "teslim_tarihi": b["teslim_tarihi"], "depo": b["depo"], "kaynak": b["kaynak"], "yol": yol,
                      "acik": acik})
    return sonuc


def fatura_onerisi(con, k, ana_con, sirket_id, uuid, irsaliye_idler=None):
    kv.izin_iste(k, "yemekhane_muhasebe")
    f = _fatura(ana_con, uuid)
    _fatura_uygun(con, ana_con, sirket_id, f)
    adaylar = _aday_irsaliyeler(con, k, sirket_id, f)
    if irsaliye_idler is None:
        secili = [a["id"] for a in adaylar if a["yol"] == "no"]
        if not secili:
            esik = (date.fromisoformat(f["tarih"]) - timedelta(days=7)).isoformat()
            secili = [a["id"] for a in adaylar if esik <= (a["teslim_tarihi"] or a["tarih"]) <= f["tarih"]]
    else:
        secili = [a["id"] for a in adaylar if a["id"] in {int(x) for x in irsaliye_idler}]
    bos = {}
    if secili:
        for s in con.execute(f"SELECT s.*, m.ad AS malzeme, m.birim AS kart, i.satici_vkn AS i_vkn FROM ym_irsaliye_satir s JOIN ym_irsaliyeler i ON i.id = s.irsaliye_id "
                             f"JOIN ym_malzemeler m ON m.id = s.malzeme_id WHERE s.irsaliye_id IN ({','.join('?' * len(secili))}) AND s.teslim > 0 "
                             "AND NOT EXISTS (SELECT 1 FROM ym_fatura_bag g WHERE g.satir_id = s.id AND g.iptal = 0) ORDER BY i.tarih, i.id, s.sira", secili):
            bos[s["id"]] = dict(s)
    fsatirlar = _fatura_satirlari(ana_con, uuid)
    belgede = {r[0] for r in con.execute("SELECT s.fatura_sira FROM ym_irsaliye_satir s JOIN ym_irsaliyeler i ON i.id = s.irsaliye_id WHERE s.fatura_uuid = ? "
                                         "AND i.durum IN ('bekliyor', 'onayli')", [uuid])}
    onceki = {}
    for g in con.execute("SELECT g.fatura_sira, g.satir_id, g.deger, s.teslim, s.malzeme_id FROM ym_fatura_bag g JOIN ym_irsaliye_satir s ON s.id = g.satir_id "
                         "WHERE g.fatura_uuid = ? AND g.iptal = 0 AND s.fatura_uuid IS NULL ORDER BY g.id", [uuid]).fetchall():
        onceki.setdefault(g["fatura_sira"], []).append(g)

    def hedef_bul(fs):
        mid_h, carpan = esleme_bul(con, sirket_id, f["satici_vkn"], fs["ad"], fs["birim_kodu"])
        if fs["sira"] in belgede:
            return [], mid_h, carpan
        if fs["sira"] in onceki:
            return [s for s in bos.values() if s["malzeme_id"] == onceki[fs["sira"]][0]["malzeme_id"]], mid_h, carpan
        sade = ip.sade_ad(fs["ad"])
        hedef = [s for s in bos.values() if ip.sade_ad(s["ad"]) == sade]
        if not hedef and mid_h:
            hedef = [s for s in bos.values() if s["malzeme_id"] == mid_h]
        if not hedef:
            ilk = next((s for s in bos.values() if _ad_benzer(fs["ad"], s["ad"]) or _ad_benzer(fs["ad"], s["malzeme"])), None)
            hedef = [s for s in bos.values() if s["malzeme_id"] == ilk["malzeme_id"]] if ilk else []
        return [s for s in hedef if s["malzeme_id"] == hedef[0]["malzeme_id"]], mid_h, carpan

    hedef_malzeme = [(h[0]["malzeme_id"] if h else None) for h, _, _ in map(hedef_bul, fsatirlar)]
    satirlar = []
    for n, fs in enumerate(fsatirlar):
        hedef, mid_h, carpan = hedef_bul(fs)
        onc = onceki.get(fs["sira"], []) if hedef else []
        satir = dict(fs, malzeme_id=hedef[0]["malzeme_id"] if hedef else None, eslesen=[], onceki=[], bekleyen_belge=fs["sira"] in belgede, f_miktar=None, teslim=None,
                     fark=None, f_fiyat=None, i_fiyat=None)
        if hedef:
            kart = hedef[0]["kart"]
            if not carpan or mid_h != hedef[0]["malzeme_id"]:
                ayni = next((s for s in hedef if (s["birim_kodu"] or "").upper() == fs["birim_kodu"] and s["carpan"]), None)
                _, bk, dogrudan = ip.birim_bilgisi(fs["birim_kodu"])
                carpan = (ayni["carpan"] if ayni else None) or (int(dogrudan * BINDE) if bk == kart and dogrudan else None) or carpan_onerisi(fs["ad"], fs["birim_kodu"], kart)
            f_miktar = (fs["miktar"] * carpan + BINDE // 2) // BINDE if carpan else None
            if any(m == hedef[0]["malzeme_id"] for m in hedef_malzeme[n + 1:]):
                alinan, toplanan = [], sum(int(o["teslim"]) for o in onc)
                for s in hedef:
                    if (f_miktar is None and alinan) or (f_miktar is not None and toplanan >= f_miktar):
                        break
                    alinan.append(s)
                    toplanan += int(s["teslim"])
                hedef = alinan
        for s in hedef:
            del bos[s["id"]]
        if hedef:
            teslim = sum(int(s["teslim"]) for s in hedef) + sum(int(o["teslim"]) for o in onc)
            eski = {s["id"]: _giris_hareketi(con, s["id"])["deger"] for s in hedef}
            pay = _oranla(fs["tutar"], [int(o["teslim"]) for o in onc] + [int(s["teslim"]) for s in hedef])
            satir["onceki"] = [{"satir_id": o["satir_id"], "teslim": int(o["teslim"]), "deger": d, "eski_deger": o["deger"]} for o, d in zip(onc, pay)]
            satir["eslesen"] = [{"satir_id": s["id"], "irsaliye_id": s["irsaliye_id"], "teslim": int(s["teslim"]), "deger": d, "eski_deger": eski[s["id"]]}
                                for s, d in zip(hedef, pay[len(onc):])]
            satir["teslim"], satir["carpan"] = teslim, carpan
            if carpan:
                satir["f_miktar"] = (fs["miktar"] * carpan + BINDE // 2) // BINDE
                satir["fark"] = teslim - satir["f_miktar"]
                if satir["f_miktar"] > 0:
                    satir["f_fiyat"] = birim_fiyat(fs["tutar"], satir["f_miktar"])
            fiyatli = [s for s in hedef if s["fiyat"] and s["carpan"]]
            if fiyatli:
                satir["i_fiyat"] = max((s["fiyat"] * BINDE + s["carpan"] // 2) // s["carpan"] for s in fiyatli)
        satirlar.append(satir)
    return {"fatura": f, "adaylar": adaylar, "secili": secili, "satirlar": satirlar,
            "irsaliye_fazla": [{"satir_id": s["id"], "irsaliye_id": s["irsaliye_id"], "ad": s["ad"], "malzeme": s["malzeme"], "teslim": int(s["teslim"]), "kart": s["kart"]}
                               for s in bos.values()]}


def _kesin_gunu(con, sirket_id, gun, ne="Faturanın işleneceği gün"):
    if kv.ay_kapali_mi(con, sirket_id, gun):
        gun = km.ilk_acik_gun(con, sirket_id, gun)
        if not gun:
            raise Hata(f"{ne} için açık bir ay bulunamadı (aylar kapalı).")
    return gun


def _acilmaz_ay():
    return ("Bu ay hiç kapatılmadı ama sonraki Ağustos kapandığı için kapalı sayılır ve ayrıca açılamaz. Düzeltme gerekiyorsa ilk açık ayın tarihiyle düzeltme "
            "fişi yapılır.")


def _fatura_fis_gunu(con, sirket_id, uuid, tarih, ana_con=None):
    import stok
    acilan = None
    if ana_con is None and kv.ay_kapali_mi(con, sirket_id, tarih):
        ana_con = acilan = vt.baglan()
    try:
        gun = stok._fatura_giris_tarihi(con, sirket_id, uuid, tarih, ana_con)
    finally:
        if acilan is not None:
            acilan.close()
    if kv.ay_kapali_mi(con, sirket_id, gun):
        if gun[:7] not in kv.DonemKilidi(con, sirket_id).kendi:
            raise Hata(f"Bu fatura {gun[5:7]}/{gun[:4]} ayının muhasebe fişinde gider olarak duruyor; eşleştirme o ayın mizanını değiştirir. {_acilmaz_ay()}")
        raise Hata(f"Bu fatura {gun[5:7]}/{gun[:4]} ayının muhasebe fişinde gider olarak duruyor ve o ay kapatıldı. Eşleştirme fatura satırını gider hesabından "
                   f"stok hesabına taşır, yani kapalı ayın mizanını değiştirir. Önce yöneticiden {gun[5:7]}/{gun[:4]} ayının kilidini açmasını isteyin, "
                   "eşleştirin, sonra ayı yeniden kapatın.")
    return gun


def _bag_yaz(con, k, sirket_id, f, sira, satir_id, deger, fatura_gun, fatura_miktar, fatura_tutar, fatura_fiyat):
    s = con.execute("SELECT s.*, i.teslim_tarihi, i.tarih AS belge_tarihi FROM ym_irsaliye_satir s JOIN ym_irsaliyeler i ON i.id = s.irsaliye_id WHERE s.id = ?", [satir_id]).fetchone()
    if con.execute("SELECT 1 FROM ym_fatura_bag WHERE satir_id = ? AND iptal = 0", [satir_id]).fetchone():
        raise Hata("Bu irsaliye satırı zaten bir faturaya bağlı.")
    for g in con.execute("SELECT s2.fatura_uuid AS belge FROM ym_fatura_bag g JOIN ym_irsaliye_satir s2 ON s2.id = g.satir_id WHERE g.fatura_uuid = ? AND g.fatura_sira = ? "
                         "AND g.iptal = 0", [f["uuid"], sira]).fetchall():
        if g["belge"] or s["fatura_uuid"]:
            raise Hata(f"{f['fatura_no'] or 'Bu'} faturasının {sira}. satırı daha önce stoğa işlenmiş (bir irsaliyeyle eşleştirilmiş ya da mal kabulden girmiş); aynı "
                       "fatura satırı stoğa ikinci kez girmez. Mal kabulde bekleyen fatura belgesinde bu satırı “stok değil” bırakın ya da belgeyi iptal edin.")
    kesin_tarih = _kesin_gunu(con, sirket_id, max(fatura_gun, s["teslim_tarihi"] or s["belge_tarihi"]))
    eski = _kesinlestir(con, satir_id, deger, kesin_tarih)
    for c in con.execute("SELECT DISTINCT h.tarih FROM ym_cikis_katman c JOIN ym_hareket h ON h.id = c.hareket_id JOIN ym_katman kt ON kt.id = c.katman_id "
                         "WHERE kt.satir_id = ? AND h.ters_id IS NULL AND h.tur <> 'ters' AND h.tarih > ? ORDER BY h.tarih", [satir_id, kesin_tarih]).fetchall():
        if kv.ay_kapali_mi(con, sirket_id, c["tarih"]):
            a = c["tarih"][:7]
            if a not in kv.DonemKilidi(con, sirket_id).kendi:
                raise Hata(f"Bu maldan {a[5:7]}/{a[:4]} ayında çıkış yapılmış; fatura şimdi eşleşirse o tüketim hiçbir ayın fişine giremez (gider yazılmadan "
                           f"kalır). {_acilmaz_ay()}")
            raise Hata(f"Bu maldan {a[5:7]}/{a[:4]} ayında çıkış yapılmış ve o ay kapatılmış; fatura şimdi eşleşirse o tüketim hiçbir ayın fişine giremez "
                       f"(gider yazılmadan kalır). Önce yöneticiden {a[5:7]}/{a[:4]} ayının kilidini açmasını isteyin, eşleştirin, sonra ayları yeniden kapatın.")
    con.execute("INSERT INTO ym_fatura_bag (sirket_id, satir_id, fatura_uuid, fatura_sira, fatura_no, fatura_tarih, fatura_gun, fatura_miktar, fatura_tutar, fatura_fiyat, "
                "deger, eski_deger, eski_fiyat, eski_kaynak, kesin_tarih, kullanici, zaman) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                [sirket_id, satir_id, f["uuid"], sira, f["fatura_no"], f["tarih"], fatura_gun, fatura_miktar, fatura_tutar, fatura_fiyat, deger, eski, s["giris_fiyat"],
                 s["fiyat_kaynak"], kesin_tarih, k["ad"], kv.simdi()])
    con.execute("UPDATE ym_irsaliye_satir SET giris_fiyat = ?, fiyat_kaynak = 'fatura' WHERE id = ?", [birim_fiyat(deger, int(s["teslim"])), satir_id])
    return eski


@butun
def fatura_bagla(con, k, ana_con, sirket_id, uuid, irsaliye_idler=None):
    kv.izin_iste(k, "yemekhane_muhasebe")
    o = fatura_onerisi(con, k, ana_con, sirket_id, uuid, irsaliye_idler)
    f = o["fatura"]
    if con.execute("SELECT 1 FROM ym_fatura_bag WHERE fatura_uuid = ? AND iptal = 0", [uuid]).fetchone() and not any(x["eslesen"] for x in o["satirlar"]):
        raise Hata("Bu fatura zaten eşleştirilmiş.")
    fatura_gun = _fatura_fis_gunu(con, sirket_id, uuid, f["tarih"], ana_con)
    satir = fark = 0
    for fs in o["satirlar"]:
        for e in fs["onceki"] if fs["eslesen"] else []:
            fark += _bag_yeniden_degerle(con, k, sirket_id, e["satir_id"], e["deger"])
        for e in fs["eslesen"]:
            eski = _bag_yaz(con, k, sirket_id, f, fs["sira"], e["satir_id"], e["deger"], fatura_gun, fs["f_miktar"], fs["tutar"], fs["f_fiyat"])
            fark += e["deger"] - eski
            satir += 1
        if fs["eslesen"] and fs.get("carpan"):
            _esleme_yaz(con, sirket_id, f["satici_vkn"], fs["ad"], fs["birim_kodu"], fs["malzeme_id"], fs["carpan"])
    if not satir:
        if any(x["bekleyen_belge"] for x in o["satirlar"]):
            raise Hata("Bu faturanın satırları mal kabule gönderilmiş (Mal kabul › Bekleyen irsaliyeler / Geçmiş). İrsaliyeyle eşleştirmek için önce o belgeyi "
                       "iptal edin ya da geri alın.")
        raise Hata("Bu faturanın eşleşen irsaliye satırı yok. İrsaliyeleri seçin; mal irsaliyesiz geldiyse faturayı mal kabule gönderin.")
    kv.gunluk(con, k["ad"], "Fatura irsaliyeyle eşleştirildi", f"fatura {f['fatura_no']}", None, f"{satir} satır · değer farkı {kv.tl(fark)}")
    con.commit()
    return {"satir": satir, "fark": fark}


def _bag_donem_denetle(con, sirket_id, g):
    kv.donem_denetle(con, sirket_id, g["kesin_tarih"], "Eşleşmenin işlendiği gün")
    kv.donem_denetle(con, sirket_id, g["fatura_gun"], "Faturanın muhasebe fişi")
    for c in con.execute("SELECT h.tarih FROM ym_cikis_katman c JOIN ym_hareket h ON h.id = c.hareket_id JOIN ym_katman kt ON kt.id = c.katman_id "
                         "WHERE kt.satir_id = ? AND h.ters_id IS NULL AND h.tur <> 'ters'", [g["satir_id"]]).fetchall():
        kv.donem_denetle(con, sirket_id, max(c["tarih"], g["kesin_tarih"]), "Bu maldan yapılan çıkış")


def _islenmis_noksan(con, sirket_id):
    t = {}
    for r in con.execute("SELECT h.depo_id, h.tarih, c.maliyet FROM ym_cikis_katman c JOIN ym_hareket h ON h.id = c.hareket_id WHERE h.sirket_id = ? "
                         "AND h.tur = 'sayim_noksan' AND h.ters_id IS NULL AND c.gecici = 0", [sirket_id]):
        t[(r["depo_id"], r["tarih"])] = t.get((r["depo_id"], r["tarih"]), 0) + int(r["maliyet"] or 0)
    return t


def _noksan_farkini_isle(con, k, sirket_id, once, kesin_tarih, neden):
    h, simdi = hesaplar(con), _islenmis_noksan(con, sirket_id)
    for (depo_id, tarih) in sorted(set(once) | set(simdi)):
        fark = simdi.get((depo_id, tarih), 0) - once.get((depo_id, tarih), 0)
        if not fark:
            continue
        gun = max(tarih, str(kesin_tarih or "")[:10])
        kv.donem_denetle(con, sirket_id, gun, "Sayım noksanı düzeltmesi")
        ad = con.execute("SELECT ad FROM ym_depolar WHERE id = ?", [depo_id]).fetchone()[0]
        hid = km._ekle(con, k, sirket_id=sirket_id, tarih=gun, tur="ym_fis", tutar=abs(fark), aciklama=f"Yemekhane sayım noksanı düzeltmesi ({neden}): {ad}"[:200])
        _fis_yaz(con, hid, [(h["stok"], "İlk madde ve malzeme (sayım noksanı düzeltmesi)", max(-fark, 0), 0), (h["noksan"], "Sayım ve tesellüm noksanları", 0, max(-fark, 0)),
                            (h["noksan"], "Sayım ve tesellüm noksanları", max(fark, 0), 0), (h["stok"], "İlk madde ve malzeme (sayım noksanı düzeltmesi)", 0, max(fark, 0))])


def _bag_yeniden_degerle(con, k, sirket_id, satir_id, yeni_deger):
    g = con.execute("SELECT * FROM ym_fatura_bag WHERE satir_id = ? AND iptal = 0", [satir_id]).fetchone()
    if not g or g["deger"] == yeni_deger:
        return 0
    _bag_donem_denetle(con, sirket_id, g)
    once = _islenmis_noksan(con, sirket_id)
    _kesinlestir(con, satir_id, yeni_deger, g["kesin_tarih"])
    _noksan_farkini_isle(con, k, sirket_id, once, g["kesin_tarih"], "faturadaki tutar yeniden bölündü")
    con.execute("UPDATE ym_fatura_bag SET deger = ? WHERE id = ?", [yeni_deger, g["id"]])
    teslim = con.execute("SELECT teslim FROM ym_irsaliye_satir WHERE id = ?", [satir_id]).fetchone()[0]
    con.execute("UPDATE ym_irsaliye_satir SET giris_fiyat = ? WHERE id = ?", [birim_fiyat(yeni_deger, int(teslim)), satir_id])
    return yeni_deger - g["deger"]


def _bag_geri_al(con, k, sirket_id, baglar, neden):
    for g in baglar:
        _bag_donem_denetle(con, sirket_id, g)
        once = _islenmis_noksan(con, sirket_id)
        _geciciye_dondur(con, g["satir_id"], g["eski_deger"])
        _noksan_farkini_isle(con, k, sirket_id, once, g["kesin_tarih"], "fatura eşleşmesi geri alındı")
        con.execute("UPDATE ym_irsaliye_satir SET giris_fiyat = ?, fiyat_kaynak = ? WHERE id = ?", [g["eski_fiyat"], g["eski_kaynak"], g["satir_id"]])
        con.execute("UPDATE ym_fatura_bag SET iptal = 1, iptal_neden = ?, iptal_eden = ?, iptal_zaman = ? WHERE id = ?", [_temiz(neden, 120), k["ad"], kv.simdi(), g["id"]])


@butun
def fatura_bag_geri_al(con, k, sirket_id, uuid, neden):
    kv.izin_iste(k, "yemekhane_muhasebe")
    if not _temiz(neden, 120):
        raise Hata("Geri alma nedenini yazın.")
    baglar = con.execute("SELECT g.* FROM ym_fatura_bag g JOIN ym_irsaliye_satir s ON s.id = g.satir_id WHERE g.sirket_id = ? AND g.fatura_uuid = ? AND g.iptal = 0 "
                         "AND s.fatura_uuid IS NULL ORDER BY g.id", [sirket_id, uuid]).fetchall()
    if not baglar:
        raise Hata("Bu faturanın geri alınacak irsaliye eşleşmesi yok.")
    _bag_geri_al(con, k, sirket_id, baglar, neden)
    kv.gunluk(con, k["ad"], "Fatura eşleşmesi geri alındı", f"fatura {baglar[0]['fatura_no']}", None, _temiz(neden, 120))
    con.commit()
    return len(baglar)


def iade_faturalari(con, k, ana_con, sirket_id, gun=365):
    kv.izin_iste(k, "yemekhane_muhasebe")
    import stok
    from fatura_parser import iade_mi
    sutunlar = ["uuid", "tarih", "fatura_no", "firma", "tutar", "durum", "islemler"]
    birimler, vknler = stok.sirket_birimleri(con, sirket_id), sorted(yemekhane_tedarikcileri(con, sirket_id))
    if not vknler:
        return pd.DataFrame(columns=sutunlar)
    ks_, d = ["f.tarih >= ?", f"f.satici_vkn IN ({', '.join('?' for _ in vknler)})"], [(date.today() - timedelta(days=gun)).isoformat()] + vknler
    if birimler:
        ks_.append(f"f.birim IN ({', '.join('?' for _ in birimler)})"); d += birimler
    try:
        df = pd.read_sql_query("SELECT f.uuid, f.tarih, f.fatura_no, COALESCE(sa.unvan, f.satici_unvan) AS firma, f.tl_kdv_haric AS tutar, f.tip FROM faturalar f "
                               f"LEFT JOIN saticilar sa ON sa.vkn = f.satici_vkn WHERE {' AND '.join(ks_)} ORDER BY f.tarih DESC, f.fatura_no", ana_con, params=d)
    except Exception:
        return pd.DataFrame(columns=sutunlar)
    gecersiz = stok.gecersiz_faturalar(ana_con)
    df = df[df["tip"].map(iade_mi).astype(bool) & ~df["uuid"].isin(list(gecersiz))].drop(columns=["tip"]).reset_index(drop=True)
    bag = {}
    for r in con.execute("SELECT fatura_uuid, islem_id FROM ym_iade_fatura WHERE sirket_id = ? AND iptal = 0 ORDER BY islem_id", [sirket_id]):
        bag.setdefault(r[0], []).append(int(r[1]))
    df["tarih"] = df["tarih"].astype(str).str[:10]
    df["tutar"] = [abs(float(x or 0)) for x in df["tutar"]]
    df["durum"] = ["bagli" if u in bag else "bekliyor" for u in df["uuid"]]
    df["islemler"] = [bag.get(u, []) for u in df["uuid"]]
    return df[sutunlar]


def bekleyen_iadeler(con, k, sirket_id):
    kv.izin_iste(k, "yemekhane_muhasebe")
    bag, sonuc = _iade_baglari(con, sirket_id), []
    gorunen = {d["id"] for d in depolar(con, sirket_id, k)}
    for i in con.execute("SELECT i.id, i.tarih, i.depo_id, d.ad AS depo, i.aciklama FROM ym_islemler i JOIN ym_depolar d ON d.id = i.depo_id "
                         "WHERE i.sirket_id = ? AND i.tur = 'iade' AND i.iptal = 0 ORDER BY i.tarih DESC, i.id DESC", [sirket_id]).fetchall():
        if i["id"] in bag or i["depo_id"] not in gorunen:
            continue
        m, kesin = _iade_maliyeti(con, i["id"])
        sonuc.append({"id": i["id"], "tarih": i["tarih"], "depo_id": i["depo_id"], "depo": i["depo"], "aciklama": i["aciklama"] or "", "maliyet": m, "kesin": kesin})
    return sonuc


def _iade_maliyeti(con, islem_id):
    m, kesin = 0, True
    for r in con.execute("SELECT c.maliyet, kt.gecici FROM ym_cikis_katman c JOIN ym_hareket h ON h.id = c.hareket_id JOIN ym_katman kt ON kt.id = c.katman_id "
                         "WHERE h.islem_id = ? AND h.ters_id IS NULL AND h.tur = 'iade'", [islem_id]):
        m += int(r["maliyet"] or 0)
        kesin = kesin and not r["gecici"]
    return m, kesin


@butun
def iade_faturasi_bagla(con, k, ana_con, sirket_id, uuid, islem_idler):
    kv.izin_iste(k, "yemekhane_muhasebe")
    import stok
    from fatura_parser import iade_mi
    f = _fatura(ana_con, uuid)
    birimler = stok.sirket_birimleri(con, sirket_id)
    if birimler and f["birim"] not in birimler:
        raise Hata("Bu fatura başka bir şirketin / kurumun faturası.")
    if not iade_mi(f["tip"]):
        raise Hata("Bu bir iade faturası değil. Alış faturası irsaliyeyle eşleştirilir (Fatura eşleştirme sekmesi).")
    g = stok.gecersiz_faturalar(ana_con).get(uuid)
    if g:
        raise Hata(f"{f['fatura_no']} numaralı fatura “{g}” olarak işaretli; geçersiz fatura bağlanmaz.")
    if con.execute("SELECT 1 FROM ym_iade_fatura WHERE fatura_uuid = ? AND iptal = 0", [uuid]).fetchone():
        raise Hata("Bu iade faturası zaten bir iadeye bağlı. Değiştirmek için önce bağı kaldırın.")
    idler = sorted({int(x) for x in islem_idler or []})
    if not idler:
        raise Hata("Faturanın bağlanacağı iade kaydını seçin.")
    bag, depo_idler, maliyet = _iade_baglari(con, sirket_id), set(), 0
    for iid in idler:
        i = con.execute("SELECT * FROM ym_islemler WHERE id = ?", [iid]).fetchone()
        if not i or i["sirket_id"] != sirket_id or i["tur"] != "iade" or i["iptal"]:
            raise Hata(f"#{iid} numaralı iade kaydı bulunamadı ya da geri alınmış.")
        _depo(con, k, i["depo_id"], sirket_id)
        if iid in bag:
            raise Hata(f"#{iid} numaralı iade zaten bir faturaya bağlı.")
        m, kesin = _iade_maliyeti(con, iid)
        if not kesin:
            raise Hata(f"#{iid} numaralı iadedeki malın alış değeri henüz kesinleşmedi (alış faturası eşleştirilmedi). Önce alış faturasını irsaliyesiyle "
                       "eşleştirin, sonra iade faturasını bağlayın.")
        depo_idler.add(i["depo_id"])
        maliyet += m
    if len(depo_idler) > 1:
        raise Hata("Bir iade faturası yalnız aynı deponun iadelerine bağlanır.")
    satir = [(int(r[0]), r[1]) for r in ana_con.execute("SELECT sira, tl_net_tutar FROM satirlar WHERE fatura_uuid = ? AND tl_net_tutar IS NOT NULL ORDER BY sira", [uuid])]
    if not satir:
        raise Hata("İade faturasının satırları okunamadı; bağlanamaz.")
    tutar = abs(int(round(sum(float(t) for _, t in satir) * 100)))
    gun = _fatura_fis_gunu(con, sirket_id, uuid, f["tarih"], ana_con)
    for iid in idler:
        m, _ = _iade_maliyeti(con, iid)
        con.execute("INSERT INTO ym_iade_fatura (sirket_id, islem_id, fatura_uuid, fatura_no, fatura_siralar, fatura_gun, tutar, maliyet, kullanici, zaman) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", [sirket_id, iid, uuid, f["fatura_no"], ",".join(str(s) for s, _ in satir), gun, tutar, m, k["ad"], kv.simdi()])
    kv.gunluk(con, k["ad"], "Yemekhane iade faturası bağlandı", f"fatura {f['fatura_no']}", None,
              f"iade #{', #'.join(str(x) for x in idler)} · fatura {tutar / 100:.2f} TL · maliyet {maliyet / 100:.2f} TL")
    con.commit()
    return {"tutar": tutar, "maliyet": maliyet, "fark": maliyet - tutar}


@butun
def iade_bag_kaldir(con, k, sirket_id, uuid, neden):
    kv.izin_iste(k, "yemekhane_muhasebe")
    if not (neden or "").strip():
        raise Hata("Bağı kaldırma nedenini yazın.")
    r = con.execute("SELECT fatura_no, fatura_gun FROM ym_iade_fatura WHERE sirket_id = ? AND fatura_uuid = ? AND iptal = 0", [sirket_id, uuid]).fetchone()
    if not r:
        raise Hata("Bu fatura bir iadeye bağlı değil.")
    kv.donem_denetle(con, sirket_id, r["fatura_gun"], "İade faturası bağı")
    con.execute("UPDATE ym_iade_fatura SET iptal = 1, iptal_neden = ? WHERE sirket_id = ? AND fatura_uuid = ? AND iptal = 0", [_temiz(neden, 120), sirket_id, uuid])
    kv.gunluk(con, k["ad"], "Yemekhane iade faturası bağı kaldırıldı", f"fatura {r['fatura_no']}", None, _temiz(neden, 120))
    con.commit()


@butun
def faturadan_belge(con, k, ana_con, sirket_id, uuid, siralar=None):
    kv.izin_iste(k, "yemekhane_muhasebe")
    f = _fatura(ana_con, uuid)
    _fatura_uygun(con, ana_con, sirket_id, f)
    secili = {int(x) for x in siralar} if siralar else None
    satirlar = [s for s in _fatura_satirlari(ana_con, uuid) if secili is None or s["sira"] in secili]
    dolu = {(r[0]) for r in con.execute("SELECT s.fatura_sira FROM ym_irsaliye_satir s JOIN ym_irsaliyeler i ON i.id = s.irsaliye_id WHERE i.durum <> 'iptal' "
                                        "AND s.fatura_uuid = ?", [uuid])} | {r[0] for r in con.execute(
                                            "SELECT fatura_sira FROM ym_fatura_bag WHERE fatura_uuid = ? AND iptal = 0", [uuid])}
    satirlar = [s for s in satirlar if s["sira"] not in dolu]
    if not satirlar:
        raise Hata("Bu faturanın mal kabule gönderilecek satırı kalmadı (hepsi eşleşmiş ya da daha önce gönderilmiş).")
    tek = depolar(con, sirket_id, ICERIDEN)
    con.execute("INSERT INTO ym_irsaliyeler (sirket_id, depo_id, satici_vkn, satici_unvan, no, tarih, kaynak, durum, fatura_no, kullanici, zaman) "
                "VALUES (?, ?, ?, ?, ?, ?, 'fatura', 'bekliyor', ?, ?, ?)",
                [sirket_id, tek[0]["id"] if len(tek) == 1 else None, f["satici_vkn"], (f["firma"] or "")[:150], f["fatura_no"], f["tarih"], f["fatura_no"], k["ad"], kv.simdi()])
    bid = con.execute("SELECT last_insert_rowid()").fetchone()[0]
    for n, s in enumerate(satirlar, 1):
        con.execute("INSERT INTO ym_irsaliye_satir (irsaliye_id, sira, ad, miktar, birim_kodu, fiyat, fatura_uuid, fatura_sira, fatura_tutar) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    [bid, n, (vt.satir_metni_temizle(s["ad"]) or "(adsız)")[:200], s["miktar"], s["birim_kodu"], birim_fiyat(s["tutar"], s["miktar"]) or None,
                     uuid, s["sira"], s["tutar"]])
    kv.gunluk(con, k["ad"], "Fatura mal kabule gönderildi", f"fatura {f['fatura_no']}", None, f"{len(satirlar)} satır")
    con.commit()
    return bid


def _fatura_belgesi_kesinlestir(con, k, b, tarih):
    f = {"uuid": None, "fatura_no": b["fatura_no"], "tarih": b["tarih"]}
    gunler = {}
    for s in con.execute("SELECT * FROM ym_irsaliye_satir WHERE irsaliye_id = ? AND fatura_uuid IS NOT NULL AND malzeme_id IS NOT NULL AND teslim > 0 ORDER BY sira",
                         [b["id"]]).fetchall():
        f["uuid"] = s["fatura_uuid"]
        if f["uuid"] not in gunler:
            gunler[f["uuid"]] = _fatura_fis_gunu(con, b["sirket_id"], f["uuid"], b["tarih"])
        f_miktar = (int(s["miktar"] or 0) * s["carpan"] + BINDE // 2) // BINDE if s["carpan"] else None
        _bag_yaz(con, k, b["sirket_id"], f, s["fatura_sira"], s["id"], int(s["fatura_tutar"] or 0), gunler[f["uuid"]], f_miktar,
                 int(s["fatura_tutar"] or 0), birim_fiyat(int(s["fatura_tutar"] or 0), f_miktar) if f_miktar else None)


def _cikis_paylari(con, sirket_id, depo_id=None):
    ks_, d = ["h.sirket_id = ?"], [sirket_id]
    if depo_id:
        ks_.append("h.depo_id = ?"); d.append(depo_id)
    sonuc = []
    for r in con.execute("SELECT h.depo_id, h.tur, h.tarih, h.islem_id, m.kategori, c.maliyet, c.gecici AS o_an_gecici, kt.gecici, kt.kesin_tarih FROM ym_cikis_katman c "
                         "JOIN ym_hareket h ON h.id = c.hareket_id JOIN ym_katman kt ON kt.id = c.katman_id JOIN ym_malzemeler m ON m.id = h.malzeme_id "
                         f"WHERE {' AND '.join(ks_)} AND h.ters_id IS NULL AND h.tur IN ('cikis', 'fire', 'iade', 'sayim_noksan')", d):
        ay = None if r["gecici"] else (max(r["tarih"], r["kesin_tarih"] or "") if r["o_an_gecici"] else r["tarih"])[:7]
        sonuc.append({"depo_id": r["depo_id"], "tur": r["tur"], "tarih": r["tarih"], "kategori": r["kategori"], "maliyet": int(r["maliyet"] or 0), "ay": ay,
                      "sonradan": bool(r["o_an_gecici"]), "islem_id": r["islem_id"]})
    return sonuc


def _iade_baglari(con, sirket_id):
    try:
        return {r["islem_id"]: dict(r) for r in con.execute("SELECT islem_id, fatura_uuid, fatura_gun, tutar, maliyet FROM ym_iade_fatura WHERE sirket_id = ? AND iptal = 0",
                                                            [sirket_id])}
    except Exception:
        return {}


def _iade_farki(con, sirket_id, depo_id, ay):
    fark, gorulen = 0, set()
    for r in con.execute("SELECT b.fatura_uuid, b.tutar, b.maliyet FROM ym_iade_fatura b JOIN ym_islemler i ON i.id = b.islem_id "
                         "WHERE b.sirket_id = ? AND i.depo_id = ? AND b.iptal = 0 AND substr(b.fatura_gun, 1, 7) = ?", [sirket_id, depo_id, ay]):
        fark += r["maliyet"]
        if r["fatura_uuid"] not in gorulen:
            gorulen.add(r["fatura_uuid"])
            fark -= r["tutar"]
    return fark


def ay_ozeti(con, k, sirket_id, ay):
    kv.izin_iste(k, "yemekhane_muhasebe")
    ay = str(ay)[:7]
    o = {x: 0 for x in ("alis", "acilis", "fazla", "tuketim", "fire", "sarf", "noksan", "fis", "bekleyen_mal", "bekleyen_tuketim", "iade", "iade_fatura")}
    bag = _iade_baglari(con, sirket_id)
    h_alis = h_cikis = 0
    for r in con.execute("SELECT fatura_gun, deger FROM ym_fatura_bag WHERE sirket_id = ? AND iptal = 0", [sirket_id]):
        h_alis += r["deger"]
        if r["fatura_gun"][:7] == ay:
            o["alis"] += r["deger"]
    for r in con.execute("SELECT tur, tarih, deger, gecici FROM ym_hareket WHERE sirket_id = ? AND ters_id IS NULL AND tur IN ('acilis', 'sayim_fazla', 'giris')", [sirket_id]):
        if r["tur"] == "giris":
            if r["gecici"]:
                o["bekleyen_mal"] += r["deger"]
            continue
        h_alis += r["deger"]
        if r["tarih"][:7] == ay:
            o["acilis" if r["tur"] == "acilis" else "fazla"] += r["deger"]
    for p in _cikis_paylari(con, sirket_id):
        if p["tur"] == "iade":
            if p["islem_id"] in bag:
                h_cikis += p["maliyet"]
                if bag[p["islem_id"]]["fatura_gun"][:7] == ay:
                    o["iade_fatura"] += p["maliyet"]
            elif p["ay"] is None:
                o["bekleyen_tuketim"] += p["maliyet"]
            else:
                o["iade"] += p["maliyet"]
            continue
        if p["ay"] is None:
            o["bekleyen_tuketim"] += p["maliyet"]
            continue
        h_cikis += p["maliyet"]
        if p["tur"] == "sayim_noksan":
            ay_p = p["ay"] if p["sonradan"] else p["tarih"][:7]
            if ay_p == ay:
                o["noksan"] += p["maliyet"]
        elif p["ay"] == ay:
            o["sarf" if p["kategori"] == "sarf" else ("fire" if p["tur"] == "fire" else "tuketim")] += p["maliyet"]
    o["degisim"] = o["alis"] + o["acilis"] + o["fazla"] - o["tuketim"] - o["fire"] - o["sarf"] - o["noksan"] - o["iade_fatura"]
    o["fis"] = con.execute("SELECT COALESCE(SUM(tutar), 0) FROM ym_ay_fis WHERE sirket_id = ? AND ay = ?", [sirket_id, ay]).fetchone()[0]
    o["kapali"] = kv.ay_kapali_mi(con, sirket_id, ay + "-01")
    o["stok"] = con.execute("SELECT COALESCE(SUM(s.deger), 0) FROM ym_stok s JOIN ym_depolar d ON d.id = s.depo_id WHERE d.sirket_id = ?", [sirket_id]).fetchone()[0]
    o["hesap"] = h_alis - h_cikis
    stok_fis = con.execute("SELECT COALESCE(SUM(f.borc - f.alacak), 0) FROM hareket_fis f JOIN hareketler h ON h.id = f.hareket_id WHERE h.sirket_id = ? "
                           "AND h.tur = 'ym_fis' AND h.iptal = 0 AND NOT EXISTS (SELECT 1 FROM hareketler x WHERE x.iptal_id = h.id) AND f.hesap_adi LIKE 'İlk madde ve malzeme%'",
                           [sirket_id]).fetchone()[0]
    alis = con.execute("SELECT COALESCE(SUM(deger), 0) FROM ym_fatura_bag WHERE sirket_id = ? AND iptal = 0", [sirket_id]).fetchone()[0]
    iadeler = {}
    for b in bag.values():
        iadeler[b["fatura_uuid"]] = b["tutar"]
    o["mizan"] = int(stok_fis) + int(alis) - sum(iadeler.values())
    yazilan = {(r["depo_id"], r["ay"]) for r in con.execute("SELECT depo_id, ay FROM ym_ay_fis WHERE sirket_id = ?", [sirket_id])}
    o["fis_bekleyen"] = sum(p["maliyet"] for p in _cikis_paylari(con, sirket_id) if p["ay"] and p["tur"] != "iade" and (p["tur"] != "sayim_noksan" or p["sonradan"])
                            and (p["depo_id"], p["ay"]) not in yazilan)
    try:
        for r in con.execute("SELECT DISTINCT i.depo_id, substr(b.fatura_gun, 1, 7) AS ay FROM ym_iade_fatura b JOIN ym_islemler i ON i.id = b.islem_id "
                             "WHERE b.sirket_id = ? AND b.iptal = 0", [sirket_id]).fetchall():
            if (r["depo_id"], r["ay"]) not in yazilan:
                o["fis_bekleyen"] += _iade_farki(con, sirket_id, r["depo_id"], r["ay"])
    except Exception:
        pass
    return o


def _fark_durumlari(con, sirket_id):
    return {(r["tur"], r["anahtar"]): r for r in con.execute("SELECT * FROM ym_fark_durum WHERE sirket_id = ?", [sirket_id])}


def farklar(con, k, sirket_id, ana_con=None, gun=120, bugun=None):
    kv.izin_iste(k, "yemekhane_gor")
    bugun = date.fromisoformat(_tarih(bugun or date.today()))
    sinir, esik = (bugun - timedelta(days=gun)).isoformat(), (bugun - timedelta(days=FATURASIZ_GUN)).isoformat()
    gorulen = {d["id"] for d in depolar(con, sirket_id, k, hepsi=True)}
    kart = {r["id"]: (r["ad"], r["birim"]) for r in con.execute("SELECT id, ad, birim FROM ym_malzemeler WHERE sirket_id = ?", [sirket_id])}
    liste = []
    for b in con.execute("SELECT i.id, i.no, i.tarih, i.teslim_tarihi, i.satici_unvan, i.depo_id, COUNT(*) AS acik FROM ym_irsaliyeler i JOIN ym_irsaliye_satir s "
                         "ON s.irsaliye_id = i.id WHERE i.sirket_id = ? AND i.durum = 'onayli' AND i.kaynak IN ('e_irsaliye', 'elle', 'kagit') AND s.malzeme_id IS NOT NULL "
                         "AND s.teslim > 0 AND COALESCE(i.teslim_tarihi, i.tarih) BETWEEN ? AND ? AND NOT EXISTS (SELECT 1 FROM ym_fatura_bag g WHERE g.satir_id = s.id "
                         "AND g.iptal = 0) GROUP BY i.id", [sirket_id, sinir, esik]).fetchall():
        if b["depo_id"] in gorulen:
            gunu = b["teslim_tarihi"] or b["tarih"]
            liste.append({"tur": "faturasiz", "anahtar": f"irs:{b['id']}", "tarih": gunu, "tedarikci": b["satici_unvan"] or "", "belge": b["no"] or "numarasız",
                          "kalem": f"{b['acik']} kalem", "ayrinti": f"{(bugun - date.fromisoformat(gunu)).days} gündür faturası eşleşmedi"})
    satirlar = {}
    for g in con.execute("SELECT g.*, s.teslim, s.malzeme_id, s.fiyat, s.carpan, s.ad, i.satici_unvan, i.no, i.depo_id, i.kaynak FROM ym_fatura_bag g "
                         "JOIN ym_irsaliye_satir s ON s.id = g.satir_id JOIN ym_irsaliyeler i ON i.id = s.irsaliye_id WHERE g.sirket_id = ? AND g.iptal = 0 "
                         "AND g.fatura_tarih >= ?", [sirket_id, sinir]).fetchall():
        if g["depo_id"] in gorulen:
            satirlar.setdefault((g["fatura_uuid"], g["fatura_sira"]), []).append(g)
    for (uuid, sira), gs in satirlar.items():
        g0 = gs[0]
        ad, birim = kart.get(g0["malzeme_id"], (g0["ad"], None))
        teslim = sum(int(g["teslim"] or 0) for g in gs)
        ortak = {"tarih": g0["fatura_tarih"], "tedarikci": g0["satici_unvan"] or "", "belge": f"fatura {g0['fatura_no']}", "kalem": ad}
        if g0["fatura_miktar"] is not None and teslim != g0["fatura_miktar"]:
            liste.append(dict(ortak, tur="miktar", anahtar=f"m:{uuid}:{sira}",
                              ayrinti=f"faturada {miktar_yaz(g0['fatura_miktar'], birim)}, teslim alınan {miktar_yaz(teslim, birim)}"))
        fiyatli = [(g["fiyat"] * BINDE + g["carpan"] // 2) // g["carpan"] for g in gs if g["fiyat"] and g["carpan"] and g["kaynak"] != "fatura"]
        if fiyatli and g0["fatura_fiyat"] and g0["fatura_fiyat"] * 1000 > max(fiyatli) * (1000 + FIYAT_FARKI_BINDE):
            liste.append(dict(ortak, tur="fiyat", anahtar=f"f:{uuid}:{sira}",
                              ayrinti=f"irsaliyede {kv.tl(round(max(fiyatli) / 1000))} TL, faturada {kv.tl(round(g0['fatura_fiyat'] / 1000))} TL (birim, KDV hariç)"))
    bagli_belgeler = {r[0] for r in con.execute("SELECT DISTINCT s.irsaliye_id FROM ym_fatura_bag g JOIN ym_irsaliye_satir s ON s.id = g.satir_id "
                                                "WHERE g.sirket_id = ? AND g.iptal = 0 AND g.fatura_tarih >= ?", [sirket_id, sinir])}
    for bid in sorted(bagli_belgeler):
        for s in con.execute("SELECT s.id, s.ad, s.teslim, s.malzeme_id, i.no, i.tarih, i.teslim_tarihi, i.satici_unvan, i.depo_id FROM ym_irsaliye_satir s "
                             "JOIN ym_irsaliyeler i ON i.id = s.irsaliye_id WHERE s.irsaliye_id = ? AND s.malzeme_id IS NOT NULL AND s.teslim > 0 "
                             "AND NOT EXISTS (SELECT 1 FROM ym_fatura_bag g WHERE g.satir_id = s.id AND g.iptal = 0)", [bid]).fetchall():
            if s["depo_id"] in gorulen:
                ad, birim = kart.get(s["malzeme_id"], (s["ad"], None))
                liste.append({"tur": "irsaliye_fazla", "anahtar": f"s:{s['id']}", "tarih": s["teslim_tarihi"] or s["tarih"], "tedarikci": s["satici_unvan"] or "",
                              "belge": f"irsaliye {s['no'] or 'numarasız'}", "kalem": ad, "ayrinti": f"teslim alınan {miktar_yaz(s['teslim'], birim)} faturada yok"})
    if ana_con is not None and kv.izin(k, "yemekhane_muhasebe"):
        fl = fatura_listesi(con, k, ana_con, sirket_id, gun)
        for r in fl[fl["durum"] == "bekliyor"].itertuples():
            liste.append({"tur": "irsaliyesiz", "anahtar": f"fat:{r.uuid}", "tarih": r.tarih, "tedarikci": r.firma or "", "belge": f"fatura {r.fatura_no}",
                          "kalem": "", "ayrinti": "irsaliyeyle eşleşmedi" + (" (irsaliye yerine geçer ibareli)" if r.irsaliyeli == 1 else "")})
        for uuid in sorted({u for u, _ in satirlar}):
            bagli = {s for u, s in satirlar if u == uuid}
            kabulde = {r[0] for r in con.execute("SELECT fatura_sira FROM ym_irsaliye_satir WHERE fatura_uuid = ?", [uuid])}
            g0 = next(gs[0] for (u, _), gs in satirlar.items() if u == uuid)
            for fs in _fatura_satirlari(ana_con, uuid):
                if fs["sira"] not in bagli and fs["sira"] not in kabulde:
                    liste.append({"tur": "fatura_fazla", "anahtar": f"x:{uuid}:{fs['sira']}", "tarih": g0["fatura_tarih"], "tedarikci": g0["satici_unvan"] or "",
                                  "belge": f"fatura {g0['fatura_no']}", "kalem": fs["ad"][:60],
                                  "ayrinti": f"{miktar_yaz(fs['miktar'])} {fs['birim_adi']} · {kv.tl(fs['tutar'])} TL – irsaliyede karşılığı yok (gider olarak kalır)"})
    durum = _fark_durumlari(con, sirket_id)
    for f in liste:
        d = durum.get((f["tur"], f["anahtar"]))
        f["durum"], f["aciklama"] = (d["durum"], d["aciklama"] or "") if d else ("", "")
    return sorted(liste, key=lambda x: (x["tarih"], x["anahtar"]), reverse=True)


@butun
def fark_isaretle(con, k, sirket_id, tur, anahtar, durum, aciklama=None):
    kv.izin_iste(k, "yemekhane_muhasebe")
    if tur not in FARK_TURLERI or durum not in FARK_DURUMLARI:
        raise Hata("Tanımsız fark türü ya da durum.")
    if durum == "sorunlu" and not _temiz(aciklama, 200):
        raise Hata("“Sorunlu” işaretlerken kısa bir açıklama yazın (ne yapılacak / kime soruldu).")
    if not durum:
        con.execute("DELETE FROM ym_fark_durum WHERE sirket_id = ? AND tur = ? AND anahtar = ?", [sirket_id, tur, str(anahtar)])
    else:
        con.execute("INSERT INTO ym_fark_durum (sirket_id, tur, anahtar, durum, aciklama, kullanici, zaman) VALUES (?, ?, ?, ?, ?, ?, ?) "
                    "ON CONFLICT(sirket_id, tur, anahtar) DO UPDATE SET durum = excluded.durum, aciklama = excluded.aciklama, kullanici = excluded.kullanici, "
                    "zaman = excluded.zaman", [sirket_id, tur, str(anahtar)[:120], durum, _temiz(aciklama, 200) or None, k["ad"], kv.simdi()])
    kv.gunluk(con, k["ad"], "Yemekhane farkı işaretlendi", f"{tur} {anahtar}"[:80], None, FARK_DURUMLARI[durum])
    con.commit()


def fatura_baglari(con, k, sirket_id, uuid):
    kv.izin_iste(k, "yemekhane_muhasebe")
    return [dict(r) for r in con.execute(
        "SELECT g.fatura_sira, g.satir_id, i.no, m.ad AS malzeme, m.birim, s.teslim, g.eski_deger, g.deger, g.kesin_tarih FROM ym_fatura_bag g "
        "JOIN ym_irsaliye_satir s ON s.id = g.satir_id JOIN ym_irsaliyeler i ON i.id = s.irsaliye_id JOIN ym_malzemeler m ON m.id = s.malzeme_id "
        "WHERE g.sirket_id = ? AND g.fatura_uuid = ? AND g.iptal = 0 ORDER BY g.fatura_sira, g.id", [sirket_id, uuid])]


FIYAT_KIYAS_GUN = 180
FIYAT_IKAZ_GUN = 30
FIYAT_ARTIS_YUZDE = 15
FIYAT_PAHALI_YUZDE = 10
FIYAT_IKAZ_TURLERI = {"artis": "Fiyat artışı", "pahali": "Pahalı tedarikçi"}


def _yuzde_fark(yeni, eski):
    if not eski:
        return None
    return float((Decimal(yeni - eski) * 100 / Decimal(eski)).quantize(Decimal("0.1"), rounding="ROUND_HALF_UP"))


def fiyat_alimlari(con, k, sirket_id, gun=365, malzeme_id=None, bugun=None):
    kv.izin_iste(k, "yemekhane_fiyat")
    bugun = date.fromisoformat(_tarih(bugun or date.today()))
    gorulen = {d["id"] for d in depolar(con, sirket_id, k, hepsi=True)}
    ks_, d = ["i.sirket_id = ?", "COALESCE(i.teslim_tarihi, i.tarih) >= ?", "COALESCE(i.teslim_tarihi, i.tarih) <= ?"], [
        sirket_id, (bugun - timedelta(days=gun)).isoformat(), bugun.isoformat()]
    if malzeme_id:
        ks_.append("s.malzeme_id = ?"); d.append(int(malzeme_id))
    satirlar = [r for r in con.execute(
        "SELECT s.id, s.malzeme_id, s.teslim, s.giris_fiyat, s.fiyat_kaynak, COALESCE(i.teslim_tarihi, i.tarih) AS gun, i.satici_vkn, i.satici_unvan, i.depo_id, i.no "
        "FROM ym_irsaliye_satir s JOIN ym_irsaliyeler i ON i.id = s.irsaliye_id WHERE " + " AND ".join(ks_) + " AND i.durum = 'onayli' AND i.kaynak <> 'acilis' "
        "AND s.malzeme_id IS NOT NULL AND s.teslim > 0 AND s.giris_fiyat > 0 AND s.fiyat_kaynak IN ('belge', 'fatura') ORDER BY gun, s.id", d).fetchall()
        if r["depo_id"] in gorulen]
    numarali = {}
    for r in satirlar:
        if r["satici_vkn"]:
            numarali[r["satici_vkn"]] = r["satici_unvan"] or numarali.get(r["satici_vkn"]) or r["satici_vkn"]
    adsiz = {}

    def taraf(r):
        if r["satici_vkn"]:
            return r["satici_vkn"], numarali[r["satici_vkn"]]
        sade = ip.sade_ad(r["satici_unvan"] or "")
        if sade not in adsiz:
            uyan = [v for v, u in numarali.items() if sade and (ip.sade_ad(u) + " ").startswith(sade + " ")]
            adsiz[sade] = (uyan[0], numarali[uyan[0]]) if len(uyan) == 1 else ("ad:" + sade, r["satici_unvan"] or "(tedarikçi yazılmamış)")
        return adsiz[sade]

    sonuc = []
    for r in satirlar:
        ted, ad = taraf(r)
        sonuc.append({"satir_id": r["id"], "malzeme_id": r["malzeme_id"], "ted": ted, "tedarikci": ad, "tarih": r["gun"], "miktar": int(r["teslim"]),
                      "fiyat": int(r["giris_fiyat"]), "kesin": r["fiyat_kaynak"] == "fatura", "belge": r["no"] or ""})
    return sonuc


def fiyat_kiyasi(con, k, sirket_id, gun=FIYAT_KIYAS_GUN, bugun=None):
    kart = {r["id"]: (r["ad"], r["birim"]) for r in con.execute("SELECT id, ad, birim FROM ym_malzemeler WHERE sirket_id = ?", [sirket_id])}
    grup = {}
    for a in fiyat_alimlari(con, k, sirket_id, gun, bugun=bugun):
        grup.setdefault(a["malzeme_id"], {}).setdefault(a["ted"], []).append(a)
    sonuc = []
    for mid, tedler in grup.items():
        satirlar = []
        for ted, al in tedler.items():
            son, deger, miktar = al[-1], sum(deger_hesapla(a["miktar"], a["fiyat"]) for a in al), sum(a["miktar"] for a in al)
            satirlar.append({"ted": ted, "tedarikci": son["tedarikci"], "son_fiyat": son["fiyat"], "son_tarih": son["tarih"], "kesin": son["kesin"],
                             "onceki_fiyat": al[-2]["fiyat"] if len(al) > 1 else None, "ortalama": birim_fiyat(deger, miktar),
                             "en_dusuk": min(a["fiyat"] for a in al), "en_yuksek": max(a["fiyat"] for a in al), "alim": len(al), "miktar": miktar})
        satirlar.sort(key=lambda x: (x["son_fiyat"], x["tedarikci"]))
        ad, birim = kart.get(mid, ("?", None))
        sonuc.append({"malzeme_id": mid, "ad": ad, "birim": birim, "tedarikciler": satirlar, "en_ucuz": satirlar[0]["tedarikci"],
                      "fark_yuzde": _yuzde_fark(satirlar[-1]["son_fiyat"], satirlar[0]["son_fiyat"]) if len(satirlar) > 1 else None})
    return sorted(sonuc, key=lambda x: ip.sade_ad(x["ad"]))


def fiyat_gecmisi(con, k, sirket_id, malzeme_id, gun=365):
    al = fiyat_alimlari(con, k, sirket_id, gun, malzeme_id)
    return pd.DataFrame({"tarih": [a["tarih"] for a in al], "tedarikci": [a["tedarikci"] for a in al], "fiyat": [a["fiyat"] / 100_000 for a in al],
                         "miktar": [a["miktar"] / BINDE for a in al], "kesin": [a["kesin"] for a in al], "belge": [a["belge"] for a in al]})


def fiyat_ikazlari(con, k, sirket_id, gun=FIYAT_KIYAS_GUN, bugun=None):
    bugun_ = date.fromisoformat(_tarih(bugun or date.today()))
    esik = (bugun_ - timedelta(days=FIYAT_IKAZ_GUN)).isoformat()
    liste = []
    for m in fiyat_kiyasi(con, k, sirket_id, gun, bugun_):
        ucuz = m["tedarikciler"][0]
        for t in m["tedarikciler"]:
            if t["son_tarih"] < esik:
                continue
            ortak = {"malzeme_id": m["malzeme_id"], "malzeme": m["ad"], "birim": m["birim"], "tedarikci": t["tedarikci"], "tarih": t["son_tarih"], "fiyat": t["son_fiyat"]}
            y = _yuzde_fark(t["son_fiyat"], t["onceki_fiyat"]) if t["onceki_fiyat"] else None
            if y is not None and y >= FIYAT_ARTIS_YUZDE:
                liste.append(dict(ortak, tur="artis", kiyas_fiyat=t["onceki_fiyat"], kiyas="kendi önceki alımı", yuzde=y))
            y = _yuzde_fark(t["son_fiyat"], ucuz["son_fiyat"]) if t["ted"] != ucuz["ted"] else None
            if y is not None and y >= FIYAT_PAHALI_YUZDE:
                liste.append(dict(ortak, tur="pahali", kiyas_fiyat=ucuz["son_fiyat"], kiyas=ucuz["tedarikci"], yuzde=y))
    return sorted(liste, key=lambda x: (-x["yuzde"], x["malzeme"], x["tur"]))


MENU_BOLUMLERI = {"kahvalti": "Kahvaltı", "ogle": "Öğle yemeği", "salata": "Salata köşesi", "ikindi": "İkindi", "aksam": "Akşam yemeği"}
MENU_VARSAYILAN = ("kahvalti", "ogle", "salata", "ikindi")
BOLUM_OGUNU = {"salata": "ogle"}
ALERJENLER = {"gluten": "Gluten", "sut": "Süt", "yumurta": "Yumurta", "kuruyemis": "Kuruyemiş", "yer_fistigi": "Yer fıstığı", "balik": "Balık",
              "soya": "Soya", "susam": "Susam"}
RECETE_ONERI_EN_AZ = 3
RECETE_ONERI_KISILIK = 100
RECETE_KAYNAKLARI = {"elle": "elle yazıldı", "oneri": "çıkışlardan önerildi, onaylandı", "excel": "Excel'den alındı"}
RECETE_SUTUNLARI = ["Yemek", "Kaç kişilik", "Malzeme", "Miktar", "Fire %"]
RECETE_ORNEKLERI = [["Kuru fasulye", 100, "Kuru fasulye", 8, 0], ["Kuru fasulye", 100, "Soğan", 1.5, 10], ["Peynir", 1, "Beyaz peynir", 0.03, 0]]
MENU_BLOK_EN_COK = 25
MENU_YAKINLIK = 0.86


def bolum_ogunu(bolum):
    return BOLUM_OGUNU.get(bolum, bolum)


def menu_bolumleri(con, sirket_id):
    secili = set((kv.ayar(con, f"ym_bolumler|{sirket_id}") or "").split(","))
    return [b for b in MENU_BOLUMLERI if b in secili] or list(MENU_VARSAYILAN)


@butun
def menu_bolumleri_kaydet(con, k, sirket_id, kodlar):
    kv.izin_iste(k, "yemekhane_muhasebe")
    yeni = [b for b in MENU_BOLUMLERI if b in set(kodlar or [])]
    if not yeni:
        raise Hata("En az bir öğün seçin.")
    eski = menu_bolumleri(con, sirket_id)
    con.execute("INSERT INTO ayar (anahtar, deger) VALUES (?, ?) ON CONFLICT(anahtar) DO UPDATE SET deger = excluded.deger", [f"ym_bolumler|{sirket_id}", ",".join(yeni)])
    kv.gunluk(con, k["ad"], "Yemekhane öğün listesi değişti", f"şirket #{sirket_id}", ", ".join(MENU_BOLUMLERI[b] for b in eski), ", ".join(MENU_BOLUMLERI[b] for b in yeni))
    con.commit()


def _yarim_yukari(x):
    from fractions import Fraction
    return int((Fraction(x) * 2 + 1) // 2)


def _recete_bul(con, sirket_id, recete_id):
    r = con.execute("SELECT * FROM ym_receteler WHERE id = ? AND sirket_id = ?", [recete_id, sirket_id]).fetchone() if recete_id else None
    if not r:
        raise Hata("Yemek bulunamadı.")
    return r


def _alerjen_oku(v):
    v = v.split(",") if isinstance(v, str) else (v or [])
    return [a for a in ALERJENLER if a in set(v)]


def recete(con, sirket_id, recete_id, k=None):
    _okuyan(k)
    r = _recete_bul(con, sirket_id, recete_id)
    satirlar = [dict(x) for x in con.execute(
        "SELECT s.malzeme_id, m.ad, m.birim, s.miktar, s.fire FROM ym_recete_satir s JOIN ym_malzemeler m ON m.id = s.malzeme_id WHERE s.recete_id = ? "
        "ORDER BY m.ad COLLATE NOCASE", [r["id"]])]
    return {"id": r["id"], "ad": r["ad"], "tur": r["tur"], "kisilik": int(r["kisilik"] or 0) if satirlar else 0, "alerjen": _alerjen_oku(r["alerjen"]),
            "belirsiz": bool(r["belirsiz"]), "kaynak": r["recete_kaynak"], "onaylayan": r["recete_onaylayan"], "zaman": r["recete_zaman"], "satirlar": satirlar}


def recete_listesi(con, sirket_id, k=None):
    _okuyan(k)
    sonuc = []
    for r in con.execute(
            "SELECT r.id, r.ad, r.tur, r.kisilik, r.belirsiz, r.alerjen, (SELECT COUNT(*) FROM ym_recete_satir s WHERE s.recete_id = r.id) AS satir, "
            "(SELECT COUNT(*) FROM ym_menu m WHERE m.recete_id = r.id) AS menude, "
            "(SELECT COUNT(DISTINCT i.depo_id || '|' || i.tarih || '|' || i.ogun) FROM ym_islemler i WHERE i.recete_id = r.id AND i.tur = 'cikis' AND i.iptal = 0 "
            "AND i.ogun IS NOT NULL) AS pisirim FROM ym_receteler r WHERE r.sirket_id = ? AND r.aktif = 1 ORDER BY r.ad COLLATE NOCASE", [sirket_id]):
        d = dict(r)
        d["alerjen"] = _alerjen_oku(d["alerjen"])
        d["durum"] = "receteli" if d["satir"] and d["kisilik"] else "belirsiz" if d["belirsiz"] else "recetesiz"
        sonuc.append(d)
    return sonuc


def _recete_yaz(con, k, r, kisilik, satirlar, alerjen, kaynak):
    eski = con.execute("SELECT COUNT(*) FROM ym_recete_satir WHERE recete_id = ?", [r["id"]]).fetchone()[0]
    con.execute("DELETE FROM ym_recete_satir WHERE recete_id = ?", [r["id"]])
    for mid, mk, fire in satirlar:
        con.execute("INSERT INTO ym_recete_satir (recete_id, malzeme_id, miktar, fire) VALUES (?, ?, ?, ?)", [r["id"], mid, mk, fire])
    con.execute("UPDATE ym_receteler SET kisilik = ?, alerjen = ?, belirsiz = 0, recete_kaynak = ?, recete_onaylayan = ?, recete_zaman = ? WHERE id = ?",
                [kisilik, ",".join(_alerjen_oku(alerjen)) or None, kaynak, k["ad"], kv.simdi(), r["id"]])
    kv.gunluk(con, k["ad"], "Yemekhane reçetesi kaydedildi", f"yemek #{r['id']}", f"{eski} malzeme / {int(r['kisilik'] or 0)} kişilik" if eski else None,
              f"{len(satirlar)} malzeme / {kisilik} kişilik ({RECETE_KAYNAKLARI.get(kaynak, kaynak)})")


def _kisilik_oku(v):
    try:
        kisilik = int(v)
    except (TypeError, ValueError):
        raise Hata("Reçetenin kaç kişilik yazıldığını girin.") from None
    if not 1 <= kisilik <= 20000:
        raise Hata("Kaç kişilik: 1 – 20.000 arasında olmalı.")
    return kisilik


def _fire_oku(v, ad):
    if v in (None, "") or (not isinstance(v, str) and pd.isna(v)):
        return 0
    try:
        fire = int(Decimal(str(v).replace(",", ".")))
    except (InvalidOperation, ValueError):
        raise Hata(f"{ad}: fire yüzdesi okunamadı.") from None
    if not 0 <= fire <= 90:
        raise Hata(f"{ad}: fire yüzdesi 0 – 90 arasında olmalı.")
    return fire


def _recete_satirlari_oku(con, sirket_id, satirlar):
    fire = {int(s["malzeme_id"]): s.get("fire") for s in satirlar or [] if s.get("malzeme_id")}
    okunan = [(m["id"], mk, _fire_oku(fire.get(m["id"]), m["ad"])) for m, mk in _satirlari_oku(con, sirket_id, satirlar)]
    if not okunan:
        raise Hata("Reçeteye en az bir malzeme ve miktarı yazın.")
    return okunan


@butun
def recete_kaydet(con, k, sirket_id, yemek, kisilik, satirlar, alerjen=None, kaynak="elle"):
    kv.izin_iste(k, "yemekhane_yaz")
    r = _recete_bul(con, sirket_id, yemek if isinstance(yemek, int) else _yemek(con, sirket_id, yemek))
    _recete_yaz(con, k, r, _kisilik_oku(kisilik), _recete_satirlari_oku(con, sirket_id, satirlar), alerjen, kaynak if kaynak in RECETE_KAYNAKLARI else "elle")
    con.commit()
    return r["id"]


@butun
def recete_kaldir(con, k, sirket_id, recete_id, belirsiz=False):
    kv.izin_iste(k, "yemekhane_yaz")
    r = _recete_bul(con, sirket_id, recete_id)
    eski = con.execute("SELECT COUNT(*) FROM ym_recete_satir WHERE recete_id = ?", [r["id"]]).fetchone()[0]
    con.execute("DELETE FROM ym_recete_satir WHERE recete_id = ?", [r["id"]])
    con.execute("UPDATE ym_receteler SET kisilik = 0, belirsiz = ?, recete_kaynak = NULL, recete_onaylayan = ?, recete_zaman = ? WHERE id = ?",
                [int(bool(belirsiz)), k["ad"], kv.simdi(), r["id"]])
    if eski or bool(belirsiz) != bool(r["belirsiz"]):
        kv.gunluk(con, k["ad"], "Yemekhane reçetesi kaldırıldı" if eski else "Yemekhane reçetesiz kalem işareti", f"yemek #{r['id']}",
                  f"{eski} malzeme" if eski else None, "malzemesi güne göre değişir" if belirsiz else "reçetesiz")
    con.commit()


def recete_miktarlari(con, recete_id, kisi):
    r = con.execute("SELECT kisilik FROM ym_receteler WHERE id = ?", [recete_id]).fetchone()
    if not r or not r["kisilik"] or not kisi or kisi <= 0:
        return {}
    from fractions import Fraction
    return {s["malzeme_id"]: _yarim_yukari(Fraction(s["miktar"] * (100 + s["fire"]) * int(kisi), 100 * r["kisilik"]))
            for s in con.execute("SELECT malzeme_id, miktar, fire FROM ym_recete_satir WHERE recete_id = ?", [recete_id])}


def _pisirimler(con, sirket_id, recete_id):
    grup = {}
    for r in con.execute(
            "SELECT i.depo_id, i.tarih, i.ogun, h.malzeme_id, -SUM(h.miktar) AS miktar FROM ym_islemler i JOIN ym_hareket h ON h.islem_id = i.id AND h.tur = 'cikis' "
            "WHERE i.sirket_id = ? AND i.recete_id = ? AND i.tur = 'cikis' AND i.iptal = 0 AND i.ogun IS NOT NULL AND h.ters_id IS NULL "
            "GROUP BY i.depo_id, i.tarih, i.ogun, h.malzeme_id", [sirket_id, recete_id]):
        grup.setdefault((r["depo_id"], r["tarih"], r["ogun"]), {})[r["malzeme_id"]] = int(r["miktar"])
    sonuc = []
    for (depo_id, tarih, ogun), mal in sorted(grup.items(), key=lambda x: (x[0][1], x[0][0], x[0][2])):
        n = kisi(con, depo_id, tarih, ogun, ICERIDEN)["kisi"]
        if n and n > 0:
            sonuc.append((depo_id, tarih, ogun, int(n), mal))
    return sonuc


def recete_onerisi(con, k, sirket_id, recete_id):
    from fractions import Fraction
    kv.izin_iste(k, "yemekhane_gor")
    _recete_bul(con, sirket_id, recete_id)
    p = _pisirimler(con, sirket_id, recete_id)
    if len(p) < RECETE_ONERI_EN_AZ:
        return None
    satirlar = []
    for mid in sorted({m for x in p for m in x[4]}):
        d = sorted(Fraction(x[4].get(mid, 0), x[3]) for x in p)
        n = len(d)
        orta = d[n // 2] if n % 2 else (d[n // 2 - 1] + d[n // 2]) / 2
        mk = _yarim_yukari(orta * RECETE_ONERI_KISILIK)
        if mk > 0:
            m = _malzeme(con, mid)
            satirlar.append({"malzeme_id": mid, "ad": m["ad"], "birim": m["birim"], "miktar": mk, "fire": 0})
    if not satirlar:
        return None
    return {"kisilik": RECETE_ONERI_KISILIK, "pisirim": len(p), "son": max(x[1] for x in p), "satirlar": sorted(satirlar, key=lambda s: ip.sade_ad(s["ad"]))}


def recete_onerileri(con, k, sirket_id):
    liste = []
    for y in recete_listesi(con, sirket_id, ICERIDEN):
        if y["durum"] == "recetesiz" and y["pisirim"] >= RECETE_ONERI_EN_AZ:
            o = recete_onerisi(con, k, sirket_id, y["id"])
            if o:
                liste.append({"id": y["id"], "ad": y["ad"], "oneri": o})
    return sorted(liste, key=lambda x: (-x["oneri"]["pisirim"], ip.sade_ad(x["ad"])))


@butun
def recete_oneri_onayla(con, k, sirket_id, recete_id):
    kv.izin_iste(k, "yemekhane_yaz")
    r = _recete_bul(con, sirket_id, recete_id)
    o = recete_onerisi(con, k, sirket_id, recete_id)
    if not o:
        raise Hata(f"Öneri için en az {RECETE_ONERI_EN_AZ} pişirim gerekir.")
    _recete_yaz(con, k, r, o["kisilik"], [(s["malzeme_id"], s["miktar"], 0) for s in o["satirlar"]], r["alerjen"], "oneri")
    con.commit()
    return len(o["satirlar"])


@butun
def recete_ice_aktar(con, k, sirket_id, df):
    import dosya_aktar as da
    kv.izin_iste(k, "yemekhane_yaz")
    kart = {r["anahtar"]: int(r["id"]) for r in malzemeler(con, sirket_id, k=ICERIDEN).to_dict("records")}
    yemek = {}
    for n, r in enumerate(df.to_dict("records"), 2):
        ad, mal = da.metin(r.get("Yemek")), da.metin(r.get("Malzeme"))
        if not ad and not mal:
            continue
        if not ad or not mal:
            raise Hata(f"{n}. satırda yemek ya da malzeme adı boş.")
        mid = kart.get(ip.sade_ad(_temiz(mal, 80)))
        if not mid:
            raise Hata(f"{n}. satır: “{mal[:40]}” adlı malzeme kartı yok. Önce malzeme kartını açın (ad birebir aynı olmalı).")
        y = yemek.setdefault(ip.sade_ad(_temiz(ad, 80)), {"ad": ad, "kisilik": None, "satirlar": [], "satir": n})
        if not da.bos(r.get("Kaç kişilik")):
            try:
                y["kisilik"] = _kisilik_oku(da.sayi(r["Kaç kişilik"], "Kaç kişilik", tam=True))
            except (Hata, ValueError) as e:
                raise Hata(f"{n}. satır ({ad[:30]}): {e}") from None
        y["satirlar"].append({"malzeme_id": mid, "miktar": None if da.bos(r.get("Miktar")) else (r["Miktar"].strip() if isinstance(r["Miktar"], str) else r["Miktar"]),
                              "fire": None if da.bos(r.get("Fire %")) else r["Fire %"]})
    if not yemek:
        raise Hata("Dosyada reçete satırı yok.")
    for y in yemek.values():
        try:
            if not y["kisilik"]:
                raise Hata("kaç kişilik olduğu yazılmamış.")
            okunan = _recete_satirlari_oku(con, sirket_id, y["satirlar"])
        except Hata as e:
            raise Hata(f"“{y['ad'][:40]}” ({y['satir']}. satır): {e}") from None
        _recete_yaz(con, k, _recete_bul(con, sirket_id, _yemek(con, sirket_id, y["ad"])), y["kisilik"], okunan, None, "excel")
    con.commit()
    return f"İçe aktarıldı: {len(yemek)} yemeğin reçetesi yazıldı."


def _pazartesi(gun):
    g = date.fromisoformat(_tarih(gun))
    return g - timedelta(days=g.weekday())


def menu(con, k, depo_id, bas, bit):
    kv.izin_iste(k, "yemekhane_gor")
    depo = _depo(con, k, depo_id)
    sira = {b: n for n, b in enumerate(MENU_BOLUMLERI)}
    sonuc = []
    for r in con.execute(
            "SELECT m.id, m.tarih, m.bolum, m.recete_id, m.sira, r.ad, r.kisilik, r.belirsiz, r.alerjen, "
            "(SELECT COUNT(*) FROM ym_recete_satir s WHERE s.recete_id = r.id) AS satir FROM ym_menu m JOIN ym_receteler r ON r.id = m.recete_id "
            "WHERE m.depo_id = ? AND m.tarih >= ? AND m.tarih <= ? ORDER BY m.tarih, m.sira, m.id", [depo["id"], _tarih(bas), _tarih(bit)]):
        sonuc.append({"id": r["id"], "tarih": r["tarih"], "bolum": r["bolum"], "recete_id": r["recete_id"], "ad": r["ad"], "sira": r["sira"],
                      "durum": "receteli" if r["satir"] and r["kisilik"] else "belirsiz" if r["belirsiz"] else "recetesiz", "alerjen": _alerjen_oku(r["alerjen"])})
    return sorted(sonuc, key=lambda x: (x["tarih"], sira.get(x["bolum"], 99), x["sira"], x["id"]))


def _menu_yaz(con, k, depo, tarih, bolum, adlar):
    if bolum not in MENU_BOLUMLERI:
        raise Hata("Öğün / bölüm tanınmadı.")
    con.execute("DELETE FROM ym_menu WHERE depo_id = ? AND tarih = ? AND bolum = ?", [depo["id"], tarih, bolum])
    gorulen = []
    for ad in adlar or []:
        if not _temiz(ad, 80):
            continue
        rid = _yemek(con, depo["sirket_id"], ad)
        if rid in gorulen:
            continue
        gorulen.append(rid)
        con.execute("INSERT INTO ym_menu (sirket_id, depo_id, tarih, bolum, recete_id, sira, kullanici, zaman) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                    [depo["sirket_id"], depo["id"], tarih, bolum, rid, len(gorulen), k["ad"], kv.simdi()])
    return len(gorulen)


@butun
def menu_kaydet(con, k, depo_id, tarih, bolum, adlar):
    kv.izin_iste(k, "yemekhane_yaz")
    depo = _depo(con, k, depo_id)
    n = _menu_yaz(con, k, depo, _tarih(tarih), bolum, adlar)
    con.commit()
    return n


@butun
def menu_hafta_kopyala(con, k, depo_id, kaynak_gun, hedef_gun, ustune=False):
    kv.izin_iste(k, "yemekhane_yaz")
    depo = _depo(con, k, depo_id)
    kaynak, hedef = _pazartesi(kaynak_gun), _pazartesi(hedef_gun)
    if kaynak == hedef:
        raise Hata("Kaynak ve hedef hafta aynı.")
    aralik = lambda p: [depo["id"], p.isoformat(), (p + timedelta(days=6)).isoformat()]
    satirlar = con.execute("SELECT tarih, bolum, recete_id, sira FROM ym_menu WHERE depo_id = ? AND tarih >= ? AND tarih <= ? ORDER BY tarih, sira, id", aralik(kaynak)).fetchall()
    if not satirlar:
        raise Hata("Kaynak haftada menü yok.")
    if con.execute("SELECT 1 FROM ym_menu WHERE depo_id = ? AND tarih >= ? AND tarih <= ? LIMIT 1", aralik(hedef)).fetchone():
        if not ustune:
            raise Hata("Hedef haftada menü var. Üzerine yazmak için kutuyu işaretleyin.")
        con.execute("DELETE FROM ym_menu WHERE depo_id = ? AND tarih >= ? AND tarih <= ?", aralik(hedef))
    fark = hedef - kaynak
    for s in satirlar:
        con.execute("INSERT INTO ym_menu (sirket_id, depo_id, tarih, bolum, recete_id, sira, kullanici, zaman) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                    [depo["sirket_id"], depo["id"], (date.fromisoformat(s["tarih"]) + fark).isoformat(), s["bolum"], s["recete_id"], s["sira"], k["ad"], kv.simdi()])
    kv.gunluk(con, k["ad"], "Yemekhane menüsü kopyalandı", f"depo #{depo['id']}", kaynak.isoformat(), f"{hedef.isoformat()} · {len(satirlar)} satır")
    con.commit()
    return len(satirlar)


def gunun_menusu(con, k, depo_id, tarih, ogun):
    t = _tarih(tarih)
    girilen = {r[0] for r in con.execute("SELECT recete_id FROM ym_islemler WHERE depo_id = ? AND tarih = ? AND ogun = ? AND tur = 'cikis' AND iptal = 0", [depo_id, t, ogun])}
    return [{"recete_id": m["recete_id"], "ad": m["ad"], "bolum": m["bolum"], "girildi": m["recete_id"] in girilen}
            for m in menu(con, k, depo_id, t, t) if bolum_ogunu(m["bolum"]) == ogun]


def recete_eksikleri(con, k, sirket_id):
    kv.izin_iste(k, "yemekhane_gor")
    y = [x for x in recete_listesi(con, sirket_id, ICERIDEN) if x["menude"]]
    satir = sum(x["menude"] for x in y)
    receteli = sum(x["menude"] for x in y if x["durum"] == "receteli")
    return {"liste": sorted(({"id": x["id"], "ad": x["ad"], "menude": x["menude"], "pisirim": x["pisirim"]} for x in y if x["durum"] == "recetesiz"),
                            key=lambda x: (-x["menude"], ip.sade_ad(x["ad"]))),
            "satir": satir, "receteli": receteli, "belirsiz": sum(x["menude"] for x in y if x["durum"] == "belirsiz"),
            "oran": float((Decimal(receteli * 100) / Decimal(satir)).quantize(Decimal("0.1"), rounding="ROUND_HALF_UP")) if satir else None}


_MENU_CEVIR = str.maketrans("çğıöşüâîûÇĞİÖŞÜIÂÎÛ", "cgiosuaiucgiosuiaiu")
_MENU_GUNLER = {"pazartesi", "sali", "carsamba", "persembe", "cuma", "cumartesi", "pazar"}
_MENU_YASAK = str.maketrans("[]<>`", "     ")
_ON_BIR_HANE = __import__("re").compile(r"\d{11}")


def _menu_duz(v):
    return " ".join(str(v).translate(_MENU_CEVIR).lower().split())


def _hucre_tarihi(v):
    import re
    from datetime import datetime
    if isinstance(v, datetime):
        return v.date().isoformat()
    if isinstance(v, date):
        return v.isoformat()
    if isinstance(v, str):
        m = re.match(r"^\s*(\d{1,2})\s*[./-]\s*(\d{1,2})\s*[./-]\s*(\d{2,4})", v)
        if m:
            g, a, y = int(m[1]), int(m[2]), int(m[3])
            try:
                return date(y + (2000 if y < 100 else 0), a, g).isoformat()
            except ValueError:
                return None
    return None


def _menu_bolumu(v):
    if not isinstance(v, str):
        return None
    d = _menu_duz(v)
    if not d or len(d) > 30:
        return None
    for parca, bolum in (("kahvalt", "kahvalti"), ("salat", "salata"), ("ikindi", "ikindi"), ("ara ogun", "ikindi"), ("aksam", "aksam"), ("ogle", "ogle")):
        if parca in d:
            return bolum
    return None


def _menu_yemek_adi(v):
    from datetime import datetime
    if v is None or isinstance(v, (bool, int, float, date, datetime)):
        return None
    ad = " ".join(str(v).translate(_MENU_YASAK).split())
    if not ad or len(ad) > 80 or _hucre_tarihi(ad) or _menu_duz(ad) in _MENU_GUNLER or _ON_BIR_HANE.search(ad):
        return None
    return ad if any(c.isalpha() for c in ad) else None


def _menu_blok_oku(tablo, birlesik=None):
    basliklar = []
    for r, satir in enumerate(tablo):
        t = next((x for x in map(_hucre_tarihi, satir) if x), None)
        if not t:
            continue
        for rr in (r, r + 1, r - 1):
            if 0 <= rr < len(tablo):
                sutun = {}
                for c, v in enumerate(tablo[rr]):
                    b = _menu_bolumu(v)
                    if b:
                        for cc in range(c, (birlesik or {}).get((rr, c), c) + 1):
                            sutun[cc] = b
                if sutun:
                    basliklar.append((max(r, rr), t, sutun))
                    break
    sonuc = []
    for n, (r, t, sutun) in enumerate(basliklar):
        son = min(basliklar[n + 1][0] if n + 1 < len(basliklar) else len(tablo), r + 1 + MENU_BLOK_EN_COK)
        for rr in range(r + 1, son):
            if any(_hucre_tarihi(v) for v in tablo[rr]):
                break
            for c, b in sutun.items():
                ad = _menu_yemek_adi(tablo[rr][c]) if c < len(tablo[rr]) else None
                if ad:
                    sonuc.append((t, b, ad))
    return sonuc


def _menu_liste_oku(tablo):
    for r, satir in enumerate(tablo[:15]):
        ad = {_menu_duz(v): c for c, v in enumerate(satir) if isinstance(v, str)}
        ct = ad.get("tarih")
        co = next((c for a, c in ad.items() if a.startswith("ogun")), None)
        cy = next((c for a, c in ad.items() if a.startswith("yemek")), None)
        if None in (ct, co, cy):
            continue
        sonuc = []
        for s in tablo[r + 1:]:
            if max(ct, co, cy) < len(s):
                t, b, y = _hucre_tarihi(s[ct]), _menu_bolumu(s[co]), _menu_yemek_adi(s[cy])
                if t and b and y:
                    sonuc.append((t, b, y))
        return sonuc
    return []


def menu_excel_oku(veri):
    import io
    import openpyxl
    import dosya_aktar as da
    try:
        da.excel_denetle(veri, 5000)
        kitap = openpyxl.load_workbook(io.BytesIO(veri), data_only=True)
    except Hata:
        raise
    except Exception:
        raise Hata("Dosya açılamadı. Menüyü Excel'de .xlsx olarak kaydedip yeniden deneyin.") from None
    satirlar, bicim = [], None
    for sayfa in kitap.worksheets:
        tablo = [list(s) for s in sayfa.iter_rows(values_only=True)]
        liste = _menu_liste_oku(tablo)
        if liste:
            satirlar += liste
            bicim = bicim or "liste"
            continue
        blok = _menu_blok_oku(tablo, {(a.min_row - 1, a.min_col - 1): a.max_col - 1 for a in sayfa.merged_cells.ranges})
        if blok:
            satirlar += blok
            bicim = "blok"
    gorulen, tekil = set(), []
    for t, b, ad in satirlar:
        a = (t, b, ip.sade_ad(ad))
        if a not in gorulen:
            gorulen.add(a)
            tekil.append((t, b, ad))
    return {"satirlar": tekil, "gun": len({t for t, _, _ in tekil}), "bicim": bicim}


def _yakin_yazim(a, b):
    import difflib
    if a == b:
        return False
    ya, yb = "".join(c for c in a if c.isalnum()), "".join(c for c in b if c.isalnum())
    if not ya or not yb:
        return False
    return ya == yb or (min(len(ya), len(yb)) >= 5 and difflib.SequenceMatcher(None, ya, yb).ratio() >= MENU_YAKINLIK)


def menu_onizleme(con, k, depo_id, okunan):
    kv.izin_iste(k, "yemekhane_gor")
    depo = _depo(con, k, depo_id)
    sayi, gorunen = {}, {}
    for _, _, ad in okunan["satirlar"]:
        a = ip.sade_ad(ad)
        sayi[a] = sayi.get(a, 0) + 1
        gorunen.setdefault(a, ad)
    kayitli = {r["anahtar"]: r["ad"] for r in con.execute("SELECT anahtar, ad FROM ym_receteler WHERE sirket_id = ?", [depo["sirket_id"]])}
    yeni = [a for a in sayi if a not in kayitli]
    ciftler, gorulen = [], set()
    for a in yeni:
        for b in list(kayitli) + [x for x in sayi if x not in kayitli]:
            if (b, a) in gorulen or not _yakin_yazim(a, b):
                continue
            gorulen.add((a, b))
            b_kayitli = b in kayitli
            if not b_kayitli and (sayi[a], a) > (sayi[b], b):
                a_, b_ = b, a
            else:
                a_, b_ = a, b
            ciftler.append({"ad": gorunen[a_], "sayi": sayi[a_], "hedef": kayitli.get(b_) or gorunen[b_], "hedef_sayi": sayi.get(b_, 0), "kayitli": b_ in kayitli})
    gunler = sorted({t for t, _, _ in okunan["satirlar"]})
    dolu = con.execute(f"SELECT COUNT(DISTINCT tarih) FROM ym_menu WHERE depo_id = ? AND tarih IN ({','.join('?' * len(gunler))})", [depo["id"], *gunler]).fetchone()[0] if gunler else 0
    return {"gun": len(gunler), "satir": len(okunan["satirlar"]), "ad": len(sayi), "yeni": len(yeni), "dolu_gun": dolu, "ilk": gunler[0] if gunler else None,
            "son": gunler[-1] if gunler else None, "ciftler": sorted(ciftler, key=lambda c: ip.sade_ad(c["ad"]))}


@butun
def menu_ice_aktar(con, k, depo_id, okunan, birlestir=None):
    kv.izin_iste(k, "yemekhane_yaz")
    depo = _depo(con, k, depo_id)
    if not okunan or not okunan.get("satirlar"):
        raise Hata("Dosyada menü satırı bulunamadı. Her günün başlık satırında tarih ve öğün adları (Kahvaltı, Öğle, Salata, İkindi) olmalı.")
    cevir = {ip.sade_ad(a): h for a, h in (birlestir or {}).items()}
    once = con.execute("SELECT COUNT(*) FROM ym_receteler WHERE sirket_id = ?", [depo["sirket_id"]]).fetchone()[0]
    hucre = {}
    for t, b, ad in okunan["satirlar"]:
        hucre.setdefault((_tarih(t), b), []).append(cevir.get(ip.sade_ad(ad), ad))
    satir = sum(_menu_yaz(con, k, depo, t, b, adlar) for (t, b), adlar in hucre.items())
    gun = len({t for t, _ in hucre})
    kv.gunluk(con, k["ad"], "Yemekhane menüsü içe aktarıldı", f"depo #{depo['id']}", None, f"{gun} gün · {satir} satır")
    yeni = con.execute("SELECT COUNT(*) FROM ym_receteler WHERE sirket_id = ?", [depo["sirket_id"]]).fetchone()[0] - once
    con.commit()
    return {"gun": gun, "satir": satir, "yeni": yeni}


_GUN_ADLARI = ("Pazartesi", "Salı", "Çarşamba", "Perşembe", "Cuma", "Cumartesi", "Pazar")


def menu_html(con, k, depo_id, bas, bit, baslik="Yemek Menüsü"):
    import html
    satirlar = menu(con, k, depo_id, bas, bit)
    depo = _depo(con, k, depo_id)
    kurum = con.execute("SELECT ad FROM sirketler WHERE id = ?", [depo["sirket_id"]]).fetchone()
    bolumler = [b for b in MENU_BOLUMLERI if any(s["bolum"] == b for s in satirlar)]
    gun = {}
    for s in satirlar:
        ek = f" <small>({', '.join(ALERJENLER[a] for a in s['alerjen'])})</small>" if s["alerjen"] else ""
        gun.setdefault(s["tarih"], {}).setdefault(s["bolum"], []).append(html.escape(s["ad"]) + ek)
    tr = lambda t: f"{t[8:10]}.{t[5:7]}.{t[:4]}"
    govde = "".join(
        f"<tr><th>{tr(t)}<br><span>{_GUN_ADLARI[date.fromisoformat(t).weekday()]}</span></th>" + "".join(f"<td>{'<br>'.join(h.get(b, []))}</td>" for b in bolumler) + "</tr>"
        for t, h in sorted(gun.items()))
    alerjen_notu = "<p class='not'>Parantez içindeki sözcükler yemeğin içerdiği alerjenlerdir.</p>" if any(s["alerjen"] for s in satirlar) else ""
    return ("<!DOCTYPE html><html lang='tr'><head><meta charset='utf-8'><title>" + html.escape(baslik) + "</title><style>"
            "@page{size:A4 landscape;margin:12mm}body{font-family:Arial,Helvetica,sans-serif;font-size:12pt;color:#111}h1{font-size:18pt;margin:0 0 2mm}"
            "h2{font-size:12pt;font-weight:normal;margin:0 0 5mm}table{border-collapse:collapse;width:100%}th,td{border:1px solid #777;padding:2mm;vertical-align:top;"
            "text-align:left}thead th{background:#eee}tbody th{white-space:nowrap;width:28mm}tbody th span{font-weight:normal}tr{break-inside:avoid}"
            "small{font-size:9pt;color:#444}.not{font-size:10pt;margin-top:4mm}</style></head><body>"
            f"<h1>{html.escape(kurum['ad'] if kurum else '')} – {html.escape(baslik)}</h1><h2>{html.escape(depo['ad'])} · {tr(_tarih(bas))} – {tr(_tarih(bit))}</h2>"
            + ("<table><thead><tr><th>Gün</th>" + "".join(f"<th>{MENU_BOLUMLERI[b]}</th>" for b in bolumler) + f"</tr></thead><tbody>{govde}</tbody></table>"
               if satirlar else "<p>Bu aralıkta menü yok.</p>") + alerjen_notu + "</body></html>")


TUKETIM_ESIK = 10
TUKETIM_GUN = 7


def tuketim_esigi(con):
    try:
        e = int(kv.ayar(con, "ym_tuketim_esik") or TUKETIM_ESIK)
    except ValueError:
        e = TUKETIM_ESIK
    return e if 1 <= e <= 100 else TUKETIM_ESIK


@butun
def tuketim_esigi_kaydet(con, k, yuzde):
    kv.izin_iste(k, "yemekhane_muhasebe")
    try:
        yeni = int(yuzde)
    except (TypeError, ValueError):
        raise Hata("Eşik tam sayı olmalı.") from None
    if not 1 <= yeni <= 100:
        raise Hata("Eşik %1 – %100 arasında olmalı.")
    eski = tuketim_esigi(con)
    con.execute("INSERT INTO ayar (anahtar, deger) VALUES (?, ?) ON CONFLICT(anahtar) DO UPDATE SET deger = excluded.deger", ["ym_tuketim_esik", str(yeni)])
    kv.gunluk(con, k["ad"], "Yemekhane tüketim farkı eşiği değişti", "ym_tuketim_esik", f"%{eski}", f"%{yeni}")
    con.commit()


def maliyet_ozeti(con, k, depo_id, bas, bit):
    from fractions import Fraction
    kv.izin_iste(k, "yemekhane_fiyat")
    depo = _depo(con, k, depo_id)
    gun, fire, sarf, gecici = {}, 0, 0, False
    for r in con.execute(
            "SELECT h.tarih, COALESCE(h.ogun, '') AS ogun, m.kategori, h.tur, -SUM(h.deger) AS deger, MAX(h.gecici) AS gecici FROM ym_hareket h "
            "JOIN ym_malzemeler m ON m.id = h.malzeme_id WHERE h.depo_id = ? AND h.tarih >= ? AND h.tarih <= ? AND h.tur IN ('cikis', 'fire') AND h.ters_id IS NULL "
            "GROUP BY h.tarih, COALESCE(h.ogun, ''), m.kategori, h.tur", [depo["id"], _tarih(bas), _tarih(bit)]):
        if r["kategori"] == "sarf":
            sarf += r["deger"]
        elif r["tur"] == "fire":
            fire += r["deger"]
        else:
            gun.setdefault(r["tarih"], {})[r["ogun"]] = gun.get(r["tarih"], {}).get(r["ogun"], 0) + r["deger"]
            gecici = gecici or bool(r["gecici"])
    personel = personel_sayisi(con, depo["id"])
    gunler, toplam, kb_toplam, p_pay = [], 0, 0, Fraction(0)
    og_m, og_n = {}, {}
    for t in sorted(gun):
        ogunler, kb_gun = {}, 0
        for o in [x for x in OGUNLER if x in gun[t]] + ([""] if "" in gun[t] else []):
            m = gun[t][o]
            n = kisi(con, depo["id"], t, o, ICERIDEN)["kisi"] if o else 0
            kb = _yarim_yukari(Fraction(m, n)) if n and n > 0 else None
            ogunler[o] = {"maliyet": m, "kisi": int(n or 0), "kisi_basi": kb}
            kb_gun += kb or 0
            if n and n > 0:
                p_pay += Fraction(m * min(personel, n), n)
                og_m[o], og_n[o] = og_m.get(o, 0) + m, og_n.get(o, 0) + n
        g_toplam = sum(x["maliyet"] for x in ogunler.values())
        gunler.append({"tarih": t, "ogunler": ogunler, "maliyet": g_toplam, "kisi_basi": kb_gun})
        toplam += g_toplam
        kb_toplam += kb_gun
    p = _yarim_yukari(p_pay)
    kisi_ogun = sum(og_n.values())
    return {"gunler": gunler, "toplam": toplam, "kisi_basi": kb_toplam, "gun": len(gunler), "fire": fire, "sarf": sarf, "personel_payi": p,
            "ogrenci_payi": toplam - p, "gecici": gecici, "kisi_ogun": kisi_ogun,
            "ogun_basi": _yarim_yukari(Fraction(sum(og_m.values()), kisi_ogun)) if kisi_ogun else None,
            "kisi_basi_gunluk": _yarim_yukari(sum((Fraction(og_m[o], og_n[o]) for o in og_n), Fraction(0))) if kisi_ogun else None}


def _guncel_fiyatlar(con, depo_id):
    return {r["malzeme_id"]: (birim_fiyat(r["deger"], r["miktar"]) if r["miktar"] > 0 else r["son_fiyat"]) or r["son_fiyat"] or 0
            for r in con.execute("SELECT malzeme_id, miktar, deger, son_fiyat FROM ym_stok WHERE depo_id = ?", [depo_id])}


def _recete_kisi_basi(con, recete_id, fiyatlar):
    from fractions import Fraction
    r = con.execute("SELECT kisilik FROM ym_receteler WHERE id = ?", [recete_id]).fetchone()
    satirlar = con.execute("SELECT s.malzeme_id, s.miktar, s.fire, m.ad FROM ym_recete_satir s JOIN ym_malzemeler m ON m.id = s.malzeme_id WHERE s.recete_id = ?",
                           [recete_id]).fetchall() if r and r["kisilik"] else []
    if not satirlar:
        return None, []
    tutar, fiyatsiz = Fraction(0), []
    for s in satirlar:
        f = fiyatlar.get(s["malzeme_id"], 0)
        if not f:
            fiyatsiz.append(s["ad"])
        tutar += Fraction(s["miktar"] * (100 + s["fire"]) * f, 100 * BINDE * 1000 * r["kisilik"])
    return tutar, fiyatsiz


def porsiyon_maliyetleri(con, k, depo_id):
    kv.izin_iste(k, "yemekhane_fiyat")
    depo = _depo(con, k, depo_id)
    fiyat = _guncel_fiyatlar(con, depo["id"])
    sonuc = []
    for y in recete_listesi(con, depo["sirket_id"], ICERIDEN):
        if y["durum"] == "receteli":
            t, fiyatsiz = _recete_kisi_basi(con, y["id"], fiyat)
            sonuc.append({"id": y["id"], "ad": y["ad"], "kisi_basi": _yarim_yukari(t), "fiyatsiz": fiyatsiz})
    return sonuc


def menu_maliyeti(con, k, depo_id, bas, bit):
    from fractions import Fraction
    kv.izin_iste(k, "yemekhane_fiyat")
    depo = _depo(con, k, depo_id)
    fiyat, onbellek, gun = _guncel_fiyatlar(con, depo["id"]), {}, {}
    for m in menu(con, k, depo_id, bas, bit):
        g = gun.setdefault(m["tarih"], {"tarih": m["tarih"], "maliyet": Fraction(0), "kisi_basi": Fraction(0), "receteli": 0, "recetesiz": 0})
        if m["durum"] != "receteli":
            g["recetesiz"] += 1
            continue
        if m["recete_id"] not in onbellek:
            onbellek[m["recete_id"]] = _recete_kisi_basi(con, m["recete_id"], fiyat)[0]
        n = kisi(con, depo["id"], m["tarih"], bolum_ogunu(m["bolum"]), ICERIDEN)["kisi"]
        g["receteli"] += 1
        g["kisi_basi"] += onbellek[m["recete_id"]]
        g["maliyet"] += onbellek[m["recete_id"]] * int(n or 0)
    return [dict(g, maliyet=_yarim_yukari(g["maliyet"]), kisi_basi=_yarim_yukari(g["kisi_basi"])) for _, g in sorted(gun.items())]


def tuketim_farki(con, k, depo_id, bas, bit):
    from fractions import Fraction
    kv.izin_iste(k, "yemekhane_gor")
    depo = _depo(con, k, depo_id)
    esik = tuketim_esigi(con)
    grup = {}
    for r in con.execute(
            "SELECT i.tarih, i.ogun, i.recete_id, h.malzeme_id, -SUM(h.miktar) AS miktar FROM ym_islemler i JOIN ym_hareket h ON h.islem_id = i.id AND h.tur = 'cikis' "
            "WHERE i.depo_id = ? AND i.tarih >= ? AND i.tarih <= ? AND i.tur = 'cikis' AND i.iptal = 0 AND i.ogun IS NOT NULL AND i.recete_id IS NOT NULL "
            "AND h.ters_id IS NULL GROUP BY i.tarih, i.ogun, i.recete_id, h.malzeme_id", [depo["id"], _tarih(bas), _tarih(bit)]):
        grup.setdefault((r["tarih"], r["ogun"], r["recete_id"]), {})[r["malzeme_id"]] = int(r["miktar"])
    beklenen, gercek, pisirim, recetesiz, kisisiz = {}, {}, 0, 0, 0
    for (tarih, ogun, rid), mal in grup.items():
        n = kisi(con, depo["id"], tarih, ogun, ICERIDEN)["kisi"]
        if not con.execute("SELECT 1 FROM ym_receteler r WHERE r.id = ? AND r.kisilik > 0 AND EXISTS (SELECT 1 FROM ym_recete_satir s WHERE s.recete_id = r.id)", [rid]).fetchone():
            recetesiz += 1
            continue
        if not n or n <= 0:
            kisisiz += 1
            continue
        pisirim += 1
        for mid, mk in recete_miktarlari(con, rid, n).items():
            beklenen[mid] = beklenen.get(mid, 0) + mk
        for mid, mk in mal.items():
            gercek[mid] = gercek.get(mid, 0) + mk
    fiyat = _guncel_fiyatlar(con, depo["id"]) if kv.izin(k, "yemekhane_fiyat") else None
    satirlar = []
    for mid in set(beklenen) | set(gercek):
        m = _malzeme(con, mid)
        b, g = beklenen.get(mid, 0), gercek.get(mid, 0)
        y = _yuzde_fark(g, b)
        satirlar.append({"malzeme_id": mid, "malzeme": m["ad"], "birim": m["birim"], "beklenen": b, "gercek": g, "fark": g - b, "yuzde": y,
                         "ikaz": (y is None and g > 0) or (y is not None and abs(y) >= esik),
                         "tutar": None if fiyat is None else _yarim_yukari(Fraction((g - b) * fiyat.get(mid, 0), BINDE * 1000))})
    satirlar.sort(key=lambda s: (not s["ikaz"], -(abs(s["yuzde"]) if s["yuzde"] is not None else 10 ** 6), ip.sade_ad(s["malzeme"])))
    return {"esik": esik, "pisirim": pisirim, "recetesiz": recetesiz, "kisisiz": kisisiz, "satirlar": satirlar}


def tuketim_ikazlari(con, k, sirket_id, bugun=None):
    bugun = date.fromisoformat(_tarih(bugun or date.today()))
    bas = bugun - timedelta(days=TUKETIM_GUN - 1)
    return [dict(s, depo_id=d["id"], depo=d["ad"]) for d in depolar(con, sirket_id, k) for s in tuketim_farki(con, k, d["id"], bas, bugun)["satirlar"] if s["ikaz"]]


def ihtiyac_listesi(con, k, depo_id, bas, bit):
    from fractions import Fraction
    kv.izin_iste(k, "yemekhane_gor")
    depo = _depo(con, k, depo_id)
    satir_m = menu(con, k, depo_id, bas, bit)
    ihtiyac, recetesiz, receteli = {}, [], 0
    for m in satir_m:
        if m["durum"] != "receteli":
            if m["durum"] == "recetesiz" and m["ad"] not in recetesiz:
                recetesiz.append(m["ad"])
            continue
        receteli += 1
        n = kisi(con, depo["id"], m["tarih"], bolum_ogunu(m["bolum"]), ICERIDEN)["kisi"]
        for mid, mk in recete_miktarlari(con, m["recete_id"], n).items():
            ihtiyac[mid] = ihtiyac.get(mid, 0) + mk
    fiyat = _guncel_fiyatlar(con, depo["id"]) if kv.izin(k, "yemekhane_fiyat") else None
    eldeki = {r["malzeme_id"]: r["miktar"] for r in con.execute("SELECT malzeme_id, miktar FROM ym_stok WHERE depo_id = ?", [depo["id"]])}
    satirlar = []
    for m in con.execute("SELECT id, ad, COALESCE(grup, '') AS grup, birim, asgari FROM ym_malzemeler WHERE sirket_id = ? AND aktif = 1", [depo["sirket_id"]]):
        i, e = ihtiyac.get(m["id"], 0), eldeki.get(m["id"], 0)
        al = max(0, i + m["asgari"] - e)
        if i or al:
            satirlar.append({"malzeme_id": m["id"], "malzeme": m["ad"], "grup": m["grup"], "birim": m["birim"], "ihtiyac": i, "eldeki": e, "asgari": m["asgari"],
                             "alinacak": al, "tutar": None if fiyat is None else _yarim_yukari(Fraction(al * fiyat.get(m["id"], 0), BINDE * 1000))})
    satirlar.sort(key=lambda s: (s["alinacak"] == 0, ip.sade_ad(s["grup"]), ip.sade_ad(s["malzeme"])))
    return {"satirlar": satirlar, "gun": len({m["tarih"] for m in satir_m}), "menu_satir": len(satir_m), "receteli": receteli, "recetesiz": recetesiz}


KIPLER = {"stok": "Yemek mutfakta pişiriliyor (depo tutulur)", "hazir": "Hazır yemek alınıyor (depo tutulmaz)"}
PORSIYON_TURLERI = {**MENU_BOLUMLERI, "ek": "Ek menü"}
FATURA_TURLERI = {**PORSIYON_TURLERI, "ekstra": "Ekstra (porsiyonu yazmayan ek kalem)", "diger": "Yemekle ilgisi yok"}
EN_COK_PORSIYON = 20000
EN_COK_EK_KALEM = 20
_PORSIYON_CEVIR = str.maketrans("çğıöşüâîû", "cgiosuaiu")


def depo_kipi(depo):
    try:
        return "hazir" if depo["kip"] == "hazir" else "stok"
    except (IndexError, KeyError):
        return "stok"


def kip_durumu(con, k):
    s = {"stok": 0, "hazir": 0}
    for r in con.execute("SELECT id FROM sirketler WHERE aktif = 1").fetchall():
        for d in depolar(con, r["id"], k):
            s[depo_kipi(d)] += 1
    return s


def _hazir_depo(con, k, depo_id):
    d = _depo(con, k, depo_id)
    if depo_kipi(d) != "hazir":
        raise Hata("Bu mutfakta yemek pişiriliyor; porsiyon irsaliyesi yalnız hazır yemek alan mutfakta girilir (Malzeme ve ayarlar › Depolar).")
    return d


def _ay(ay):
    try:
        bas = date(int(str(ay)[:4]), int(str(ay)[5:7]), 1)
        if len(str(ay)) != 7 or str(ay)[4] != "-":
            raise ValueError
    except (ValueError, TypeError):
        raise Hata("Ayı seçin.")
    son = (date(bas.year + (bas.month == 12), bas.month % 12 + 1, 1) - timedelta(days=1))
    return bas.isoformat(), son.isoformat()


def _porsiyon_oku(v, ad, en_cok=EN_COK_PORSIYON):
    try:
        n = int(float(str(v if v not in (None, "") else 0).replace(",", ".")))
    except (ValueError, TypeError):
        raise Hata(f"{ad} sayı olmalı.")
    if not 0 <= n <= en_cok:
        raise Hata(f"{ad} 0 – {en_cok:,} arasında olmalı.".replace(",", "."))
    return n


@butun
def porsiyon_kaydet(con, k, depo_id, tarih, belge_no, porsiyonlar, ekler=None, kisiler=None, firma=None, gorseller=None):
    kv.izin_iste(k, "yemekhane_yaz")
    depo = _hazir_depo(con, k, depo_id)
    t = _tarih(tarih or date.today())
    km.ileri_tarih_denetle(t, "İrsaliye tarihi")
    if t != date.today().isoformat() and not kv.izin(k, "yemekhane_muhasebe"):
        raise Hata("Günlük irsaliye yalnız bugünün tarihiyle girilir. Geçmiş gün için muhasebeye başvurun.")
    belge_no, firma = _temiz(belge_no, 30), _temiz(firma, 80) or None
    por = {}
    for tur, v in (porsiyonlar or {}).items():
        if tur not in PORSIYON_TURLERI:
            raise Hata("Öğün türü tanınmadı.")
        n = _porsiyon_oku(v, f"{PORSIYON_TURLERI[tur]} porsiyonu")
        if n:
            por[tur] = n
    ek = []
    for s in ekler or []:
        ad = _temiz(s.get("ad"), 80)
        if not ad and s.get("miktar") in (None, "", 0):
            continue
        if not ad:
            raise Hata("Ek kalemin adını yazın.")
        ek.append((ad, miktar_oku(s.get("miktar"), f"{ad} miktarı")))
    if len(ek) > EN_COK_EK_KALEM:
        raise Hata(f"Bir irsaliyeye en çok {EN_COK_EK_KALEM} ek kalem yazılır.")
    if not por and not ek:
        raise Hata("En az bir öğünün porsiyon sayısını yazın.")
    ayni = con.execute("SELECT 1 FROM ym_porsiyon_belge WHERE depo_id = ? AND tarih = ? AND belge_no = ? AND durum = 'gecerli'", [depo["id"], t, belge_no]).fetchone()
    if ayni:
        raise Hata(f"{belge_no} numaralı irsaliye bu güne zaten girilmiş." if belge_no else
                   "Bu güne numarasız bir irsaliye zaten girilmiş; aynı güne ikinci belge için irsaliye numarasını yazın.")
    kisi_yaz = {}
    for ogun, v in (kisiler or {}).items():
        if ogun not in OGUNLER:
            raise Hata("Öğün tanınmadı.")
        kisi_yaz[ogun] = _porsiyon_oku(v, f"{OGUNLER[ogun]} kişi sayısı")
    hazir = [gorsel_hazirla(g) for g in gorseller or []]
    if len(hazir) > EN_COK_GORSEL:
        raise Hata(f"Bir belgeye en çok {EN_COK_GORSEL} fotoğraf eklenir.")
    con.execute("INSERT INTO ym_porsiyon_belge (sirket_id, depo_id, tarih, belge_no, firma, durum, kullanici, zaman) VALUES (?, ?, ?, ?, ?, 'gecerli', ?, ?)",
                [depo["sirket_id"], depo["id"], t, belge_no, firma, k["ad"], kv.simdi()])
    bid = con.execute("SELECT last_insert_rowid()").fetchone()[0]
    con.executemany("INSERT INTO ym_porsiyon_satir (belge_id, tur, porsiyon) VALUES (?, ?, ?)", [(bid, tur, n) for tur, n in por.items()])
    con.executemany("INSERT INTO ym_porsiyon_ek (belge_id, sira, ad, miktar) VALUES (?, ?, ?, ?)", [(bid, n, ad, m) for n, (ad, m) in enumerate(ek, 1)])
    con.executemany("INSERT INTO ym_porsiyon_gorsel (belge_id, sira, veri, zaman) VALUES (?, ?, ?, ?)", [(bid, n, g, kv.simdi()) for n, g in enumerate(hazir, 1)])
    for ogun, n in kisi_yaz.items():
        con.execute("INSERT INTO ym_kisi (depo_id, tarih, ogun, kisi, kaynak, kullanici, zaman) VALUES (?, ?, ?, ?, 'elle', ?, ?) "
                    "ON CONFLICT(depo_id, tarih, ogun) DO UPDATE SET kisi = excluded.kisi, kaynak = 'elle', kullanici = excluded.kullanici, zaman = excluded.zaman",
                    [depo["id"], t, ogun, n, k["ad"], kv.simdi()])
    kv.gunluk(con, k["ad"], "Porsiyon irsaliyesi girildi", f"porsiyon irsaliyesi #{bid}", None,
              f"{t} · " + ", ".join(f"{PORSIYON_TURLERI[x]} {n}" for x, n in por.items()) + (f" · {len(ek)} ek kalem" if ek else ""))
    con.commit()
    return bid


def _porsiyon_belgesi(con, k, belge_id):
    b = con.execute("SELECT * FROM ym_porsiyon_belge WHERE id = ?", [belge_id]).fetchone() if belge_id else None
    if not b:
        raise Hata("İrsaliye bulunamadı.")
    _depo(con, k, b["depo_id"])
    return b


@butun
def porsiyon_iptal(con, k, belge_id, neden):
    kv.izin_iste(k, "yemekhane_yaz")
    b = _porsiyon_belgesi(con, k, belge_id)
    neden = _temiz(neden, 120)
    if not neden:
        raise Hata("İptal nedenini yazın.")
    if b["durum"] != "gecerli":
        raise Hata("Bu irsaliye zaten iptal edilmiş.")
    if not kv.izin(k, "yemekhane_muhasebe") and (b["kullanici"] != k["ad"] or str(b["zaman"])[:10] != date.today().isoformat()):
        raise Hata("Yalnız bugün kendi girdiğiniz irsaliyeyi iptal edebilirsiniz; ötekiler için muhasebeye başvurun.")
    con.execute("UPDATE ym_porsiyon_belge SET durum = 'iptal', iptal_neden = ?, iptal_eden = ?, iptal_zaman = ? WHERE id = ?", [neden, k["ad"], kv.simdi(), belge_id])
    kv.gunluk(con, k["ad"], "Porsiyon irsaliyesi iptal edildi", f"porsiyon irsaliyesi #{belge_id}", None, neden)
    con.commit()


def porsiyon_belgeleri(con, k, depo_id, bas, bit, iptal=False):
    kv.izin_iste(k, "yemekhane_gor")
    depo = _depo(con, k, depo_id)
    r = con.execute("SELECT * FROM ym_porsiyon_belge WHERE depo_id = ? AND tarih BETWEEN ? AND ?" + ("" if iptal else " AND durum = 'gecerli'")
                    + " ORDER BY tarih DESC, id DESC", [depo["id"], _tarih(bas), _tarih(bit)]).fetchall()
    sonuc = []
    for b in r:
        d = {x: b[x] for x in ("id", "tarih", "belge_no", "firma", "durum", "iptal_neden", "kullanici")}
        d["porsiyon"] = {s[0]: s[1] for s in con.execute("SELECT tur, porsiyon FROM ym_porsiyon_satir WHERE belge_id = ?", [b["id"]])}
        d["ekler"] = [{"ad": s[0], "miktar": s[1]} for s in con.execute("SELECT ad, miktar FROM ym_porsiyon_ek WHERE belge_id = ? ORDER BY sira", [b["id"]])]
        d["gorsel"] = con.execute("SELECT COUNT(*) FROM ym_porsiyon_gorsel WHERE belge_id = ?", [b["id"]]).fetchone()[0]
        sonuc.append(d)
    return sonuc


def porsiyon_gorselleri(con, k, belge_id):
    kv.izin_iste(k, "yemekhane_gor")
    _porsiyon_belgesi(con, k, belge_id)
    return [bytes(r[0]) for r in con.execute("SELECT veri FROM ym_porsiyon_gorsel WHERE belge_id = ? ORDER BY sira", [belge_id])]


def porsiyon_tur_onerisi(ad):
    import re
    s = str(ad or "").replace("İ", "i").replace("I", "ı").casefold().translate(_PORSIYON_CEVIR)
    s = " ".join(re.sub(r"[^a-z0-9]+", " ", s).split())
    if not s:
        return ""
    if "ekstra" in s or "ilave" in s:
        return "ekstra"
    if "kahvalti" in s:
        return "kahvalti"
    if "ikindi" in s or "araogun" in s.replace(" ", "") or "kusluk" in s:
        return "ikindi"
    if "salat" in s:
        return "salata"
    if "aksam" in s:
        return "aksam"
    if re.search(r"\bek\b", s):
        return "ek"
    if "ogle" in s or "yemek" in s:
        return "ogle"
    return ""


def _porsiyon_tur(con, sirket_id, vkn, ad):
    e = con.execute("SELECT tur FROM ym_porsiyon_esleme WHERE sirket_id = ? AND satici_vkn = ? AND anahtar = ?", [sirket_id, vkn or "", ip.sade_ad(ad)]).fetchone()
    if e:
        return e[0], "esleme"
    t = porsiyon_tur_onerisi(ad)
    return t, ("oneri" if t else "")


@butun
def porsiyon_esleme_kaydet(con, k, sirket_id, satici_vkn, ad, tur):
    kv.izin_iste(k, "yemekhane_muhasebe")
    if tur not in FATURA_TURLERI:
        raise Hata("Öğün türünü seçin.")
    anahtar = ip.sade_ad(ad)
    if not anahtar or not satici_vkn:
        raise Hata("Satır adı ya da firma vergi numarası boş; eşleme yazılamadı.")
    con.execute("INSERT INTO ym_porsiyon_esleme (sirket_id, satici_vkn, anahtar, tur) VALUES (?, ?, ?, ?) "
                "ON CONFLICT(sirket_id, satici_vkn, anahtar) DO UPDATE SET tur = excluded.tur", [sirket_id, satici_vkn, anahtar, tur])
    kv.gunluk(con, k["ad"], "Porsiyon faturası satırı eşlendi", "yemekhane", None, f"{anahtar[:60]} → {FATURA_TURLERI[tur]}")
    con.commit()


def porsiyon_fatura_adaylari(con, k, ana_con, sirket_id, ay):
    kv.izin_iste(k, "yemekhane_muhasebe")
    import stok
    from fatura_parser import iade_mi
    bas, son = _ay(ay)
    son = date.fromisoformat(son) + timedelta(days=1)
    son = (date(son.year + (son.month == 12), son.month % 12 + 1, 1) - timedelta(days=1)).isoformat()
    birimler = stok.sirket_birimleri(con, sirket_id)
    ks_, d = ["substr(f.tarih, 1, 10) BETWEEN ? AND ?"], [bas, son]
    if birimler:
        ks_.append(f"f.birim IN ({', '.join('?' for _ in birimler)})"); d += birimler
    try:
        r = ana_con.execute("SELECT f.uuid, f.fatura_no, f.tarih, f.tip, f.satici_vkn, COALESCE(sa.unvan, f.satici_unvan), f.tl_kdv_haric, s.mal_adi "
                            "FROM faturalar f JOIN satirlar s ON s.fatura_uuid = f.uuid LEFT JOIN saticilar sa ON sa.vkn = f.satici_vkn "
                            f"WHERE {' AND '.join(ks_)} ORDER BY f.tarih, f.fatura_no, s.sira", d).fetchall()
    except Exception:
        return []
    gecersiz = stok.gecersiz_faturalar(ana_con)
    eslenen = {x[0] for x in con.execute("SELECT DISTINCT satici_vkn FROM ym_porsiyon_esleme WHERE sirket_id = ? AND tur <> 'diger'", [sirket_id])}
    bagli = {x[0]: (x[1], x[2]) for x in con.execute("SELECT fatura_uuid, depo_id, ay FROM ym_porsiyon_fatura WHERE sirket_id = ?", [sirket_id])}
    sonuc = {}
    for u, no, tarih, tip, vkn, firma, tutar, mal in r:
        if iade_mi(tip) or u in gecersiz:
            continue
        if u in sonuc or vkn in eslenen or porsiyon_tur_onerisi(mal) in PORSIYON_TURLERI or u in bagli:
            sonuc.setdefault(u, {"uuid": u, "fatura_no": no, "tarih": str(tarih)[:10], "firma": firma or "", "tutar": int(round(float(tutar or 0) * 100)),
                                 "depo_id": bagli.get(u, (None, None))[0], "ay": bagli.get(u, (None, None))[1]})
    return list(sonuc.values())


@butun
def porsiyon_fatura_sec(con, k, ana_con, depo_id, ay, uuid):
    kv.izin_iste(k, "yemekhane_muhasebe")
    depo = _hazir_depo(con, k, depo_id)
    _ay(ay)
    f = _fatura(ana_con, uuid)
    _fatura_uygun(con, ana_con, depo["sirket_id"], f)
    v = con.execute("SELECT ay FROM ym_porsiyon_fatura WHERE fatura_uuid = ?", [uuid]).fetchone()
    if v:
        raise Hata(f"{f['fatura_no']} numaralı fatura zaten {v[0][5:7]}.{v[0][:4]} ayına bağlı. Önce o bağı kaldırın.")
    con.execute("INSERT INTO ym_porsiyon_fatura (fatura_uuid, sirket_id, depo_id, ay, kullanici, zaman) VALUES (?, ?, ?, ?, ?, ?)",
                [uuid, depo["sirket_id"], depo["id"], ay, k["ad"], kv.simdi()])
    kv.gunluk(con, k["ad"], "Porsiyon faturası aya bağlandı", f"fatura {f['fatura_no']}", None, f"{depo['ad']} · {ay}")
    con.commit()


@butun
def porsiyon_fatura_birak(con, k, uuid):
    kv.izin_iste(k, "yemekhane_muhasebe")
    v = con.execute("SELECT depo_id, ay FROM ym_porsiyon_fatura WHERE fatura_uuid = ?", [uuid]).fetchone()
    if not v:
        raise Hata("Bu fatura bir aya bağlı değil.")
    _depo(con, k, v[0])
    con.execute("DELETE FROM ym_porsiyon_fatura WHERE fatura_uuid = ?", [uuid])
    kv.gunluk(con, k["ad"], "Porsiyon faturasının ay bağı kaldırıldı", "yemekhane", f"{v[1]}", None)
    con.commit()


def _porsiyon_fatura_toplami(con, ana_con, depo, ay):
    s = {"turler": {}, "ekstra": [], "sorulacak": [], "faturalar": [], "diger": 0, "eksik": 0}
    for (u,) in con.execute("SELECT fatura_uuid FROM ym_porsiyon_fatura WHERE depo_id = ? AND ay = ? ORDER BY zaman, fatura_uuid", [depo["id"], ay]).fetchall():
        try:
            f = _fatura(ana_con, u)
        except Hata:
            s["eksik"] += 1
            continue
        s["faturalar"].append({"uuid": u, "fatura_no": f["fatura_no"], "tarih": f["tarih"], "firma": f["firma"] or "", "tutar": int(round(float(f["tl_kdv_haric"] or 0) * 100))})
        for x in _fatura_satirlari(ana_con, u):
            tur, kaynak = _porsiyon_tur(con, depo["sirket_id"], f["satici_vkn"], x["ad"])
            satir = {"uuid": u, "fatura_no": f["fatura_no"], "vkn": f["satici_vkn"], "sira": x["sira"], "ad": x["ad"], "miktar": x["miktar"], "tutar": x["tutar"]}
            if not tur:
                s["sorulacak"].append(satir)
            elif tur == "diger":
                s["diger"] += 1
            elif tur == "ekstra":
                s["ekstra"].append(satir)
            else:
                t = s["turler"].setdefault(tur, {"porsiyon": 0, "tutar": 0})
                t["porsiyon"] += int(_yarim_yukari(Decimal(x["miktar"]) / BINDE))
                t["tutar"] += x["tutar"]
    return s


def porsiyon_karsilastir(con, k, ana_con, depo_id, ay):
    kv.izin_iste(k, "yemekhane_gor")
    depo = _hazir_depo(con, k, depo_id)
    bas, son = _ay(ay)
    fiyatli = kv.izin(k, "yemekhane_fiyat")
    irs, ekler = {}, []
    for b in porsiyon_belgeleri(con, k, depo["id"], bas, son):
        for tur, n in b["porsiyon"].items():
            irs[(b["tarih"], tur)] = irs.get((b["tarih"], tur), 0) + n
        ekler += [{"tarih": b["tarih"], "belge_no": b["belge_no"], "ad": e["ad"], "miktar": e["miktar"]} for e in b["ekler"]]
    kisi_ = {(r[0], r[1]): r[2] for r in con.execute("SELECT tarih, ogun, kisi FROM ym_kisi WHERE depo_id = ? AND tarih BETWEEN ? AND ?", [depo["id"], bas, son])}
    fat = _porsiyon_fatura_toplami(con, ana_con, depo, ay) if ana_con is not None else {"turler": {}, "ekstra": [], "sorulacak": [], "faturalar": [], "diger": 0, "eksik": 0}
    onceki_ay = con.execute("SELECT MAX(ay) FROM ym_porsiyon_fatura WHERE depo_id = ? AND ay < ?", [depo["id"], ay]).fetchone()[0]
    onceki = _porsiyon_fatura_toplami(con, ana_con, depo, onceki_ay)["turler"] if onceki_ay and ana_con is not None else {}
    bolumler = menu_bolumleri(con, depo["sirket_id"])
    turler = [t for t in PORSIYON_TURLERI if t in bolumler or t in fat["turler"] or any(x[1] == t for x in irs)]
    fiyat = lambda v: int(_yarim_yukari(Decimal(v["tutar"]) / v["porsiyon"])) if v and v["porsiyon"] else None
    satirlar = []
    for t in turler:
        ogun = bolum_ogunu(t) if t in MENU_BOLUMLERI else None
        gun_i = {g: n for (g, x), n in irs.items() if x == t}
        ortak = [g for g in gun_i if ogun and (g, ogun) in kisi_]
        f = fat["turler"].get(t)
        bf, eski = fiyat(f), fiyat(onceki.get(t))
        fark_f = (f["porsiyon"] - sum(gun_i.values())) if f and gun_i else None
        satirlar.append({"tur": t, "ad": PORSIYON_TURLERI[t], "kisi": sum(n for (g, o), n in kisi_.items() if o == ogun) if ogun else None,
                         "irsaliye": sum(gun_i.values()), "ortak_gun": len(ortak),
                         "fark_kisi": sum(gun_i[g] - kisi_[(g, ogun)] for g in ortak) if ortak else None,
                         "fatura": f["porsiyon"] if f else None, "fark_fatura": fark_f,
                         "birim_fiyat": bf if fiyatli else None, "tutar": f["tutar"] if f and fiyatli else None,
                         "fark_tutar": fark_f * bf if fiyatli and fark_f is not None and bf else None,
                         "onceki_fiyat": eski if fiyatli else None, "fiyat_degisim": _yuzde_fark(bf, eski) if fiyatli and bf and eski else None})
    gunler = []
    for g in sorted({x[0] for x in irs} | {x[0] for x in kisi_}):
        satir = {"tarih": g}
        for t in turler:
            ogun = bolum_ogunu(t) if t in MENU_BOLUMLERI else None
            satir[t] = (kisi_.get((g, ogun)) if ogun else None, irs.get((g, t)))
        gunler.append(satir)
    toplam = sum(v["tutar"] for v in fat["turler"].values()) + sum(e["tutar"] for e in fat["ekstra"])
    ekstra_toplam = sum(e["tutar"] for e in fat["ekstra"])
    if not fiyatli:
        for e in fat["ekstra"] + fat["sorulacak"]:
            e["tutar"] = None
        for e in fat["faturalar"]:
            e["tutar"] = None
    return {"ay": ay, "satirlar": satirlar, "gunler": gunler, "turler": turler, "ekstra": fat["ekstra"], "ekler": ekler, "sorulacak": fat["sorulacak"],
            "faturalar": fat["faturalar"], "toplam": toplam if fiyatli else None, "ekstra_toplam": ekstra_toplam if fiyatli else None,
            "ekstra_pay": (round(ekstra_toplam * 1000 / toplam) / 10 if toplam else 0.0) if fiyatli else None, "onceki_ay": onceki_ay,
            "irsaliye_gun": len({x[0] for x in irs}), "diger": fat["diger"], "eksik": fat["eksik"], "fiyatli": fiyatli}
