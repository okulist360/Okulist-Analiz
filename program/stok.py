# Tüm hakları Dijital Eğitim'e aittir.
import re
from datetime import date, timedelta

import pandas as pd
import pandas_ayar

import kayit_muhasebe as km
import kayit_sozlesme as ks
import kayit_vt as kv
import maliyet as maliyet_cekirdegi
from kayit_sozlesme import Hata

YONTEMLER = {"ortalama": "Hareketli ağırlıklı ortalama", "fifo": "İlk giren ilk çıkar (FIFO)"}
KATEGORILER = ["Kıyafet", "Kırtasiye", "Kitap", "Diğer"]
HAREKET_ADI = {"acilis": "Açılış stoğu", "alis": "Alış faturası", "alis_iade": "Alış iadesi", "satis": "Teslim (satış)",
               "satis_iade": "Satış iadesi", "sayim": "Sayım farkı", "iptal": "Satış iptali",
               "alis_kapali": "Alış faturası (girişi geri alındı)", "alis_iade_kapali": "Alış iadesi (çıkışı geri alındı)",
               "alis_geri": "Fatura stok girişinin geri alınması"}
DURUMLAR = {"acik": "Ödeme bekliyor", "odendi": "Ödendi", "iade": "İade edildi", "iptal": "İptal"}
TAHSIL_ARACLARI = ("nakit", "havale", "kart", "kart_taksit")
_ON_BIR = re.compile(r"(?<!\d)\d{11}(?!\d)")


def butun(fonk):
    import functools

    @functools.wraps(fonk)
    def sarmal(con, *a, **k):
        try:
            return fonk(con, *a, **k)
        except BaseException:
            if con.in_transaction:
                con.rollback()
            raise
    return sarmal


def _tarih(t):
    if isinstance(t, date):
        return t.isoformat()
    try:
        return date.fromisoformat(str(t or "").strip()[:10]).isoformat()
    except ValueError:
        raise Hata("Tarih okunamadı.")


def _temiz(s, en=80):
    s = " ".join(str(s or "").split())[:en]
    if _ON_BIR.search(s):
        raise Hata("Bu alana 11 haneli numara (kimlik no) yazılmaz.")
    if any(c in s for c in "[]<>`"):
        raise Hata("Ad alanında [ ] < > ` işaretleri kullanılamaz.")
    return s


def _tam(v, ad, en_az=0, en_cok=10 ** 6):
    try:
        f = float(str(v).replace(",", "."))
    except (TypeError, ValueError):
        raise Hata(f"{ad} sayı olmalı.")
    if f != int(f):
        raise Hata(f"{ad} tam sayı olmalı (adet).")
    if not en_az <= int(f) <= en_cok:
        raise Hata(f"{ad} {en_az}–{en_cok} arasında olmalı.")
    return int(f)


def yontem(con):
    y = kv.ayar(con, "stok_yontem", "ortalama")
    return y if y in YONTEMLER else "ortalama"


def varsayilan_kdv(con):
    return kv.ayar_sayi(con, "stok_kdv", 10)


def ikaz_gunu(con):
    return int(kv.ayar_sayi(con, "stok_ikaz_gun", 1))


@butun
def yontem_degistir(con, k, yeni):
    kv.izin_iste(k, "yonetim_yaz"); kv.modul_gerekli(2)
    if yeni not in YONTEMLER:
        raise Hata("Yöntem geçersiz.")
    eski = yontem(con)
    if eski == yeni:
        return
    bugun = date.today().isoformat()
    for u in con.execute("SELECT id, stok, stok_deger FROM st_urunler").fetchall():
        en_eski = con.execute("SELECT MIN(tarih) FROM st_katman WHERE urun_id = ? AND kalan > 0", [u["id"]]).fetchone()[0]
        con.execute("DELETE FROM st_katman WHERE urun_id = ?", [u["id"]])
        if u["stok"] > 0:
            con.execute("INSERT INTO st_katman (urun_id, tarih, kalan, deger) VALUES (?, ?, ?, ?)", [u["id"], en_eski or bugun, u["stok"], u["stok_deger"]])
    con.execute("INSERT INTO ayar (anahtar, deger) VALUES ('stok_yontem', ?) ON CONFLICT(anahtar) DO UPDATE SET deger = excluded.deger", [yeni])
    kv.gunluk(con, k["ad"], "Stok maliyet yöntemi değişti", "stok_yontem", YONTEMLER[eski], YONTEMLER[yeni])
    con.commit()


_HARF_BEDEN = ["XXS", "XS", "S", "M", "L", "XL", "XXL", "XXXL", "3XL", "4XL"]


def beden_sirasi(beden):
    import re as _re
    b = str(beden or "").strip()
    m = _re.search(r"\d+(?:[.,]\d+)?", b)
    if m:
        return (0, float(m.group().replace(",", ".")), b)
    u = b.upper()
    if u in _HARF_BEDEN:
        return (1, _HARF_BEDEN.index(u), b)
    return (2, 0, b.casefold())


def urunler(con, sirket_id, hepsi=False):
    df = pd.read_sql_query(f"SELECT * FROM st_urunler WHERE sirket_id = ?{'' if hepsi else ' AND aktif = 1'} ORDER BY kategori, ad, beden", con, params=[sirket_id])
    if not df.empty:
        df = df.assign(_s=[(k or "", a or "", beden_sirasi(b)) for k, a, b in zip(df["kategori"], df["ad"], df["beden"])])
        df = df.sort_values("_s", key=lambda s: s.map(lambda x: x)).drop(columns="_s").reset_index(drop=True)
    df["etiket"] = [a + (f" – {b}" if b else "") for a, b in zip(df["ad"], df["beden"])]
    return df


def urun_ozeti(con, sirket_id):
    df = urunler(con, sirket_id)
    if df.empty:
        return df
    df["ort_maliyet"] = [(d / s) if s > 0 else m for d, s, m in zip(df["stok_deger"], df["stok"], df["son_maliyet"])]
    df["net_fiyat"] = [f / (1 + o / 100) for f, o in zip(df["fiyat"], df["kdv_oran"])]
    df["marj"] = [((n - m) / n * 100) if n > 0 and m > 0 else float("nan") for n, m in zip(df["net_fiyat"], df["ort_maliyet"])]
    df["durum"] = ["tükendi" if s <= 0 else "azaldı" if s <= e else "" for s, e in zip(df["stok"], df["en_az"])]
    return df


def _kat_anahtar(v):
    return "".join(str(v or "").replace("İ", "i").replace("I", "i").replace("ı", "i").lower().split())


def kitap_kategorisi_mi(kategori):
    a = _kat_anahtar(kategori)
    return "kitap" in a or "kitab" in a


def kategori_duzelt(kategori, urun_adi="", kayitli=None):
    k_ = _temiz(kategori, 30)
    if not k_:
        return "Diğer"
    a = _kat_anahtar(k_)
    for t in KATEGORILER:
        if a == _kat_anahtar(t):
            return t
    if kitap_kategorisi_mi(k_):
        return "Kitap"
    if kayitli is not None and k_ == kayitli:
        return k_
    raise Hata(f"“{urun_adi}”: “{k_}” kategorisi tanımlı değil. Kategori şunlardan biri olmalı: {', '.join(KATEGORILER)}.")


@butun
def urun_kaydet(con, k, sirket_id, satirlar):
    kv.izin_iste(k, "stok_yaz")
    mevcut = {r["id"]: r for r in con.execute("SELECT * FROM st_urunler WHERE sirket_id = ? AND aktif = 1", [sirket_id])}
    gorulen, anahtarlar, ekle, guncelle = set(), set(), [], []
    vk = varsayilan_kdv(con)
    for i, s in enumerate(satirlar, 1):
        ad = _temiz(s.get("ad"))
        if not ad:
            continue
        beden = _temiz(s.get("beden"), 20)
        if (ad.casefold(), beden.casefold()) in anahtarlar:
            raise Hata(f"“{ad}{' – ' + beden if beden else ''}” iki kez yazılmış.")
        anahtarlar.add((ad.casefold(), beden.casefold()))
        oran = s.get("kdv_oran")
        oran = vk if oran is None or str(oran).strip() == "" or (isinstance(oran, float) and pd.isna(oran)) else float(str(oran).replace(",", "."))
        if oran not in (0, 1, 8, 10, 18, 20):
            raise Hata(f"“{ad}”: KDV oranı 0, 1, 10 ya da 20 olmalı.")
        fiyat = kv.kurus(s.get("fiyat")) if s.get("fiyat") not in (None, "") and not (isinstance(s.get("fiyat"), float) and pd.isna(s.get("fiyat"))) else 0
        if fiyat < 0:
            raise Hata(f"“{ad}”: satış fiyatı eksi olamaz.")
        en_az = _tam(s.get("en_az") if s.get("en_az") not in (None, "") and not (isinstance(s.get("en_az"), float) and pd.isna(s.get("en_az"))) else 0, "En az stok")
        kid = s.get("id")
        kid = None if kid is None or (isinstance(kid, float) and pd.isna(kid)) or str(kid).strip() == "" else int(float(kid))
        d = {"ad": ad, "kategori": kategori_duzelt(s.get("kategori"), ad, mevcut[kid]["kategori"] if kid in mevcut else None), "beden": beden,
             "kdv_oran": oran, "fiyat": fiyat, "en_az": en_az}
        if kid is None:
            ekle.append(d)
        elif kid not in mevcut:
            raise Hata(f"{i}. satırdaki ürün bulunamadı; sayfayı yenileyin.")
        else:
            gorulen.add(kid)
            if any(mevcut[kid][a] != v for a, v in d.items()):
                guncelle.append((kid, d))
    kapat = [i for i in mevcut if i not in gorulen]
    for kid in kapat:
        if mevcut[kid]["stok"] != 0:
            raise Hata(f"“{mevcut[kid]['ad']}” stokta duruyor ({mevcut[kid]['stok']} adet); önce sayımla sıfırlayın ya da satın, sonra kaldırın.")
    for kid in kapat:
        if con.execute("SELECT 1 FROM st_hareket WHERE urun_id = ? LIMIT 1", [kid]).fetchone():
            con.execute("UPDATE st_urunler SET aktif = 0 WHERE id = ?", [kid])
        else:
            con.execute("DELETE FROM st_esleme WHERE urun_id = ?", [kid])
            con.execute("DELETE FROM st_fiyat_gecmisi WHERE urun_id = ?", [kid])
            con.execute("DELETE FROM st_urunler WHERE id = ?", [kid])
    for kid, d in guncelle:
        if mevcut[kid]["fiyat"] != d["fiyat"]:
            con.execute("INSERT INTO st_fiyat_gecmisi (urun_id, zaman, eski, yeni, kullanici) VALUES (?, ?, ?, ?, ?)", [kid, kv.simdi(), mevcut[kid]["fiyat"], d["fiyat"], k["ad"]])
            kv.gunluk(con, k["ad"], "Ürün satış fiyatı değişti", f"ürün #{kid}", kv.tl(mevcut[kid]["fiyat"]), kv.tl(d["fiyat"]))
        con.execute(f"UPDATE st_urunler SET {', '.join(a + ' = ?' for a in d)} WHERE id = ?", [*d.values(), kid])
    for d in ekle:
        eski = con.execute("SELECT id FROM st_urunler WHERE sirket_id = ? AND ad = ? COLLATE NOCASE AND beden = ? COLLATE NOCASE", [sirket_id, d["ad"], d["beden"]]).fetchone()
        if eski:
            con.execute(f"UPDATE st_urunler SET aktif = 1, {', '.join(a + ' = ?' for a in d)} WHERE id = ?", [*d.values(), eski[0]])
        else:
            con.execute("INSERT INTO st_urunler (sirket_id, ad, kategori, beden, kdv_oran, fiyat, en_az, zaman) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                        [sirket_id, d["ad"], d["kategori"], d["beden"], d["kdv_oran"], d["fiyat"], d["en_az"], kv.simdi()])
    if ekle or guncelle or kapat:
        kv.gunluk(con, k["ad"], "Ürün kartları değişti", f"şirket #{sirket_id}", None, f"{len(ekle)} eklendi, {len(guncelle)} değişti, {len(kapat)} kapatıldı")
    con.commit()
    return len(ekle), len(guncelle), len(kapat)


URUN_SUTUNLARI = ["Ürün", "Kategori", "Beden", "Satış fiyatı (TL, KDV dahil)", "KDV %", "En az stok"]
URUN_ORNEKLERI = [["Eşofman Takımı", "Kıyafet", "8 yaş", "1.450,00", 10, 5], ["Polo Tişört", "Kıyafet", "10 yaş", "420,00", 10, 5],
                  ["Defter Seti", "Kırtasiye", "", "180,00", 20, 10]]


def urun_ice_aktar(con, k, sirket_id, df):
    import dosya_aktar as da
    kv.izin_iste(k, "stok_yaz")
    satirlar = [{"id": int(r["id"]), "ad": r["ad"], "kategori": r["kategori"], "beden": r["beden"], "kdv_oran": r["kdv_oran"], "fiyat": r["fiyat"] / 100,
                 "en_az": r["en_az"]} for r in urunler(con, sirket_id).to_dict("records")]
    yer = {(s["ad"].casefold(), (s["beden"] or "").casefold()): s for s in satirlar}
    eklenen = degisen = 0
    for n, r in enumerate(df.to_dict("records"), 2):
        ad, beden = da.metin(r.get("Ürün")), da.metin(r.get("Beden"))
        if not ad:
            raise Hata(f"{n}. satırda ürün adı boş.")
        yeni = {}
        if not da.bos(r.get("Kategori")):
            yeni["kategori"] = da.metin(r["Kategori"])
        if not da.bos(r.get("Satış fiyatı (TL, KDV dahil)")):
            try:
                yeni["fiyat"] = float(round(da.ondalik(r["Satış fiyatı (TL, KDV dahil)"], miktar=True), 2))
            except ValueError:
                raise Hata(f"{n}. satırda satış fiyatı okunamadı: {r['Satış fiyatı (TL, KDV dahil)']}. Kuruş virgülle, binlik noktayla yazılır (örnek: 1.500,50).")
        if not da.bos(r.get("KDV %")):
            yeni["kdv_oran"] = da.sayi(r["KDV %"], "KDV %")
        if not da.bos(r.get("En az stok")):
            yeni["en_az"] = da.sayi(r["En az stok"], "En az stok", tam=True)
        mevcut = yer.get((ad.casefold(), beden.casefold()))
        if mevcut:
            if any(mevcut.get(a) != v for a, v in yeni.items()):
                mevcut.update(yeni); degisen += 1
        else:
            s = {"id": None, "ad": ad, "beden": beden, "kategori": None, "kdv_oran": None, "fiyat": None, "en_az": 0, **yeni}
            satirlar.append(s); yer[(ad.casefold(), beden.casefold())] = s; eklenen += 1
    urun_kaydet(con, k, sirket_id, satirlar)
    return f"İçe aktarıldı: {eklenen} ürün eklendi, {degisen} ürün güncellendi."


def _urun(con, urun_id, sirket_id=None):
    u = con.execute("SELECT * FROM st_urunler WHERE id = ?", [urun_id]).fetchone()
    if not u or (sirket_id and u["sirket_id"] != sirket_id):
        raise Hata("Ürün bulunamadı.")
    return u


def _giris(con, k, u, tarih, miktar, deger, tur, kaynak=None, satir=None, aciklama=None, katmanlar=None):
    if miktar <= 0 or deger < 0:
        raise Hata("Giriş miktarı sıfırdan büyük olmalı; maliyet eksi olamaz.")
    con.execute("INSERT INTO st_hareket (sirket_id, urun_id, tarih, tur, miktar, maliyet, kaynak, satir, aciklama, kullanici, zaman) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                [u["sirket_id"], u["id"], tarih, tur, miktar, deger, kaynak, satir, aciklama, k["ad"], kv.simdi()])
    for kid, kt_tarih, m, d in katmanlar or [(None, tarih, miktar, deger)]:
        if kid and con.execute("UPDATE st_katman SET kalan = kalan + ?, deger = deger + ? WHERE id = ? AND urun_id = ?", [m, d, kid, u["id"]]).rowcount:
            continue
        con.execute("INSERT INTO st_katman (id, urun_id, tarih, kalan, deger) VALUES (?, ?, ?, ?, ?)", [kid, u["id"], kt_tarih, m, d])
    con.execute("UPDATE st_urunler SET stok = stok + ?, stok_deger = stok_deger + ?, son_maliyet = ? WHERE id = ?",
                [miktar, deger, int(round(deger / miktar)), u["id"]])


def _iade_katmanlari(con, satis_id, r, adet):
    paylar = con.execute("SELECT * FROM st_satis_katman WHERE satis_id = ? AND sira = ? ORDER BY tarih DESC, katman_id DESC", [satis_id, r["sira"]]).fetchall()
    if yontem(con) != "fifo" or not paylar or sum(p["iade_miktar"] for p in paylar) != r["iade_miktar"] \
            or sum(p["iade_maliyet"] for p in paylar) != r["iade_maliyet"] or sum(p["miktar"] for p in paylar) != r["miktar"]:
        return None
    sonuc = []
    for p in paylar:
        m, d = p["miktar"] - p["iade_miktar"], p["maliyet"] - p["iade_maliyet"]
        al = min(adet, m)
        if al <= 0:
            continue
        sonuc.append((p["katman_id"], p["tarih"], al, d if al == m else int(round(d * al / m))))
        adet -= al
    return sonuc if adet == 0 else None


def _iade_katmanlari_yaz(con, satis_id, sira, katmanlar):
    con.executemany("UPDATE st_satis_katman SET iade_miktar = iade_miktar + ?, iade_maliyet = iade_maliyet + ? WHERE satis_id = ? AND sira = ? AND katman_id = ?",
                    [(m, d, satis_id, sira, kid) for kid, _, m, d in katmanlar or []])


def _cikis(con, k, u, tarih, miktar, tur, kaynak=None, aciklama=None, satir=None, paylar_yaz=None):
    u = _urun(con, u["id"])
    if miktar <= 0:
        raise Hata("Çıkış miktarı sıfırdan büyük olmalı.")
    if u["stok"] < miktar:
        raise Hata(f"“{u['ad']}{' – ' + u['beden'] if u['beden'] else ''}” stokta yeterli değil (eldeki {u['stok']}, istenen {miktar}). "
                   "Alış faturasını stoğa alın ya da sayım girin.")
    gunluk = {r[0]: r[1] for r in con.execute("SELECT tarih, SUM(miktar) FROM st_hareket WHERE urun_id = ? GROUP BY tarih", [u["id"]])}
    en_az, en_az_gun = maliyet_cekirdegi.en_dusuk_gun(gunluk, tarih, miktar)
    if en_az is not None and en_az < 0:
        raise Hata(f"“{u['ad']}{' – ' + u['beden'] if u['beden'] else ''}” {en_az_gun[8:10]}.{en_az_gun[5:7]}.{en_az_gun[:4]} günü stokta yeterli değil "
                   f"({-en_az} adet eksik kalıyor). Çıkışın tarihi, ürünün stoğa girdiği günden önce olamaz; tarihi ve adedi denetleyin.")
    fifo = yontem(con) == "fifo"
    katman_tarihi = dict(tuple(r) for r in con.execute("SELECT id, tarih FROM st_katman WHERE urun_id = ?", [u["id"]]))
    katmanlar = [(kt["id"], kt["kalan"], kt["deger"]) for kt in con.execute("SELECT id, kalan, deger FROM st_katman WHERE urun_id = ? AND kalan > 0 ORDER BY tarih, id", [u["id"]])]
    maliyet, paylar = maliyet_cekirdegi.cikis_dagit(katmanlar, miktar, u["stok"], u["stok_deger"], fifo)
    if paylar_yaz is not None and fifo and sum(p for _, _, p in paylar) == maliyet:
        paylar_yaz += [(kid, katman_tarihi[kid], al, pay) for kid, al, pay in paylar]
    for kid, al, pay in paylar:
        con.execute("UPDATE st_katman SET kalan = kalan - ?, deger = deger - ? WHERE id = ?", [al, pay, kid])
    con.execute("INSERT INTO st_hareket (sirket_id, urun_id, tarih, tur, miktar, maliyet, kaynak, satir, aciklama, kullanici, zaman) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                [u["sirket_id"], u["id"], tarih, tur, -miktar, -maliyet, kaynak, satir, aciklama, k["ad"], kv.simdi()])
    con.execute("UPDATE st_urunler SET stok = stok - ?, stok_deger = stok_deger - ? WHERE id = ?", [miktar, maliyet, u["id"]])
    con.execute("DELETE FROM st_katman WHERE urun_id = ? AND kalan <= 0", [u["id"]])
    return maliyet


def _fis_yaz(con, hid, satirlar):
    satirlar = [s for s in satirlar if s[2] or s[3]]
    if sum(s[2] for s in satirlar) != sum(s[3] for s in satirlar):
        raise Hata("Fiş dengesiz (borç ≠ alacak); işlem kaydedilmedi.")
    con.executemany("INSERT INTO hareket_fis (hareket_id, sira, hesap_kodu, hesap_adi, borc, alacak) VALUES (?, ?, ?, ?, ?, ?)",
                    [(hid, i, kod, ad, b, a) for i, (kod, ad, b, a) in enumerate(satirlar, 1)])


def _A(con, ad, yedek):
    return kv.ayar(con, ad) or yedek


def _deger_duzelt(con, urun_id, hareket_id, fark):
    u = _urun(con, urun_id)
    if u["stok"] <= 0:
        return 0
    fark = min(fark, u["stok_deger"])
    if not fark:
        return 0
    con.execute("UPDATE st_urunler SET stok_deger = stok_deger - ? WHERE id = ?", [fark, urun_id])
    con.execute("UPDATE st_hareket SET maliyet = maliyet - ? WHERE id = ?", [fark, hareket_id])
    katmanlar = con.execute("SELECT id, deger FROM st_katman WHERE urun_id = ? AND kalan > 0 ORDER BY tarih, id", [urun_id]).fetchall()
    if fark < 0 and katmanlar:
        con.execute("UPDATE st_katman SET deger = deger - ? WHERE id = ?", [fark, katmanlar[-1]["id"]])
    kalan = max(fark, 0)
    for kt in katmanlar:
        if kalan <= 0:
            break
        pay = min(kalan, kt["deger"])
        con.execute("UPDATE st_katman SET deger = deger - ? WHERE id = ?", [pay, kt["id"]])
        kalan -= pay
    return fark


def stok_hareketleri(con, urun_id):
    df = pd.read_sql_query("SELECT tarih, tur, miktar, maliyet, kaynak, aciklama, kullanici FROM st_hareket WHERE urun_id = ? ORDER BY id", con, params=[urun_id])
    df["bakiye"] = df["miktar"].cumsum()
    df["deger"] = df["maliyet"].cumsum()
    df["tur"] = df["tur"].map(lambda t: HAREKET_ADI.get(t, t))
    return df


@butun
def sayim(con, k, sirket_id, urun_id, tarih, sayilan, birim_maliyet=None):
    kv.izin_iste(k, "stok_yaz")
    u = _urun(con, urun_id, sirket_id)
    tarih = _tarih(tarih)
    sayilan = _tam(sayilan, "Sayılan adet")
    kv.donem_denetle(con, sirket_id, tarih, "Sayımın tarihi")
    km.ileri_tarih_denetle(tarih, "Sayımın tarihi")
    kayitli = int(con.execute("SELECT COALESCE(SUM(miktar), 0) FROM st_hareket WHERE urun_id = ? AND tarih <= ?", [urun_id, tarih]).fetchone()[0])
    fark = sayilan - kayitli
    if fark == 0:
        return 0
    ilk = not con.execute("SELECT 1 FROM st_hareket WHERE urun_id = ? LIMIT 1", [urun_id]).fetchone()
    if fark < 0 and -fark > u["stok"]:
        raise Hata(f"“{u['ad']}{' – ' + u['beden'] if u['beden'] else ''}”: {tarih[8:10]}.{tarih[5:7]}.{tarih[:4]} günü sonunda kayıtlarda {kayitli} adet görünüyor, "
                   f"sayılan {sayilan}; {-fark} adet noksan yazılması gerekir ama bugün elde {u['stok']} adet var (sayım gününden sonra teslim yapılmış). "
                   "Sayımı bugünün tarihiyle girin ya da önce sonraki teslimleri denetleyin.")
    if fark > 0:
        acik = birim_maliyet not in (None, "")
        bm = kv.kurus(birim_maliyet) if acik else (int(round(u["stok_deger"] / u["stok"])) if u["stok"] > 0 else u["son_maliyet"])
        if bm < 0:
            raise Hata("Birim maliyet eksi olamaz.")
        if bm == 0 and not acik:
            raise Hata("Bu ürünün maliyeti bilinmiyor; birim maliyeti (KDV hariç) yazın. Ürün bedelsiz geldiyse maliyete 0 yazın.")
        deger = bm * fark
        _giris(con, k, u, tarih, fark, deger, "acilis" if ilk else "sayim", aciklama="Açılış stoğu" if ilk else "Sayım fazlası")
        if not ilk and deger:
            hid = km._ekle(con, k, sirket_id=sirket_id, tarih=tarih, tur="stok_sayim", tutar=deger, aciklama=f"Sayım fazlası: {u['ad']} {u['beden']}".strip()[:200])
            _fis_yaz(con, hid, [(_A(con, "luca_stok", "153"), "Ticari mallar", deger, 0), (_A(con, "luca_sayim_fazla", "397"), "Sayım ve tesellüm fazlaları", 0, deger)])
    else:
        deger = _cikis(con, k, u, tarih, -fark, "sayim", aciklama="Sayım noksanı")
        if deger:
            hid = km._ekle(con, k, sirket_id=sirket_id, tarih=tarih, tur="stok_sayim", tutar=deger, aciklama=f"Sayım noksanı: {u['ad']} {u['beden']}".strip()[:200])
            _fis_yaz(con, hid, [(_A(con, "luca_sayim_noksan", "197"), "Sayım ve tesellüm noksanları", deger, 0), (_A(con, "luca_stok", "153"), "Ticari mallar", 0, deger)])
    kv.gunluk(con, k["ad"], "Açılış stoğu girildi" if ilk else "Stok sayımı işlendi", f"ürün #{urun_id}", kayitli, sayilan)
    con.commit()
    return fark


def satir_anahtari(ad):
    return " ".join(str(ad or "").casefold().split())[:200]


PAKET_BIRIMLERI = {"Paket", "Kutu", "Set", "Koli", "Torba", "Düzine"}


def sirket_birimleri(con, sirket_id):
    return [r[0] for r in con.execute("SELECT DISTINCT birim FROM subeler WHERE sirket_id = ? AND birim IS NOT NULL AND birim <> ''", [sirket_id])]


def _carpan_bul(hatira, birim):
    if hatira is not None and hatira["carpan"] and (hatira["birim"] or "") == (birim or ""):
        return int(hatira["carpan"])
    return None if birim in PAKET_BIRIMLERI else 1


def fatura_satirlari(con, ana_con, sirket_id, vkn=None, uuid=None, yalniz_bekleyen=True, gun=400):
    birimler = sirket_birimleri(con, sirket_id)
    k, d = ["s.tl_net_tutar IS NOT NULL", "s.miktar IS NOT NULL", "f.tarih >= ?"], [(date.today() - timedelta(days=gun)).isoformat()]
    if birimler:
        k.append(f"f.birim IN ({', '.join('?' for _ in birimler)})"); d += birimler
    if vkn:
        k.append("f.satici_vkn = ?"); d.append(vkn)
    if uuid:
        k.append("f.uuid = ?"); d.append(uuid)
    df = pd.read_sql_query(
        "SELECT f.uuid, s.sira, f.tarih, f.fatura_no, f.satici_vkn AS vkn, COALESCE(sa.unvan, f.satici_unvan) AS firma, f.tip, s.mal_adi, s.miktar, s.birim_adi, "
        "s.tl_net_tutar AS tutar FROM satirlar s JOIN faturalar f ON f.uuid = s.fatura_uuid LEFT JOIN saticilar sa ON sa.vkn = f.satici_vkn "
        f"WHERE {' AND '.join(k)} ORDER BY f.tarih DESC, f.fatura_no, s.sira", ana_con, params=d)
    hatira = {(r["satici_vkn"], r["satir_adi"]): r for r in con.execute("SELECT * FROM st_esleme WHERE sirket_id = ?", [sirket_id])}
    esleme = {a: r["urun_id"] for a, r in hatira.items()}
    islenen = {(r["kaynak"], r["satir"]) for r in con.execute("SELECT kaynak, satir FROM st_hareket WHERE sirket_id = ? AND tur IN ('alis', 'alis_iade')", [sirket_id])}
    atlanan = {(r["uuid"], r["satir"]) for r in con.execute("SELECT * FROM st_fatura_atla")}
    gecersiz = gecersiz_faturalar(ana_con)
    df["urun_id"] = [esleme.get((v, satir_anahtari(a))) for v, a in zip(df["vkn"], df["mal_adi"])]
    df["birim_adi"] = [b or "" for b in df["birim_adi"]]
    df["carpan"] = pd.array([_carpan_bul(hatira.get((v, satir_anahtari(a))), b) for v, a, b in zip(df["vkn"], df["mal_adi"], df["birim_adi"])], dtype="Int64")
    df["durum"] = ["stokta" if (u, s) in islenen else "geçersiz fatura" if u in gecersiz else "stok değil" if (u, s) in atlanan else "bekliyor"
                   for u, s in zip(df["uuid"], df["sira"])]
    return df[df["durum"] == "bekliyor"].reset_index(drop=True) if yalniz_bekleyen else df


def gecersiz_faturalar(ana_con):
    try:
        return {r[0]: r[1] for r in ana_con.execute("SELECT uuid, durum FROM fatura_durum")}
    except Exception:
        return {}


def bekleyen_otomatik(con, ana_con, sirket_id):
    df = fatura_satirlari(con, ana_con, sirket_id)
    return df[df["urun_id"].notna() & df["carpan"].notna()].reset_index(drop=True)


@butun
def faturadan_al(con, k, ana_con, sirket_id, secimler, kaydedilmis_onay=False):
    kv.izin_iste(k, "stok_yaz")
    alinan = atlanan = 0
    for uuid, sira, urun_id, *ek in secimler:
        sira = int(sira)
        if con.execute("SELECT 1 FROM st_hareket WHERE kaynak = ? AND satir = ? AND tur IN ('alis', 'alis_iade')", [uuid, sira]).fetchone():
            raise Hata("Bu fatura satırı zaten stoğa alınmış; ikinci kez alınamaz.")
        r = ana_con.execute("SELECT s.mal_adi, s.miktar, s.tl_net_tutar, f.tarih, f.satici_vkn, f.tip, f.fatura_no, s.birim_adi FROM satirlar s JOIN faturalar f "
                            "ON f.uuid = s.fatura_uuid WHERE f.uuid = ? AND s.sira = ?", [uuid, sira]).fetchone()
        if not r:
            raise Hata("Fatura satırı bulunamadı (fatura silinmiş olabilir).")
        if urun_id is not None and not str(r[4] or "").strip():
            raise Hata(f"{r[6]} numaralı faturada satıcının vergi numarası yok; stoğa alınamaz.")
        if urun_id is not None:
            gecersiz = gecersiz_faturalar(ana_con).get(uuid)
            if gecersiz:
                raise Hata(f"{r[6]} numaralı fatura “{gecersiz}” olarak işaretli; geçersiz fatura stoğa alınamaz. İşaret yanlışsa önce "
                           "Faturalar sayfasından faturanın durumunu “Geçerli” yapın.")
            giris_tarihi = _fatura_giris_tarihi(con, sirket_id, uuid, str(r[3])[:10], ana_con)
            kv.donem_denetle(con, sirket_id, giris_tarihi, f"{r[6]} numaralı faturanın tarihi")
            ay = kv.vt.butce_ayi_kapali(ana_con, [uuid]).get(uuid)
            if ay:
                raise Hata(kv.vt.kapali_ay_iletisi(ay, "stok girişi", "bütçe rakamı", hic=ay not in kv.DonemKilidi(con, sirket_id).kendi))
        if urun_id is not None and not kaydedilmis_onay:
            try:
                islenmis = ana_con.execute("SELECT kaydedildi FROM fatura_kayit WHERE uuid = ?", [uuid]).fetchone()
            except Exception:
                islenmis = None
            if islenmis and islenmis[0]:
                raise Hata(f"{r[6]} numaralı fatura “deftere kaydedildi” olarak işaretli: muhasebe programında gider olarak duruyor olabilir. Stoğa alırsanız "
                           "muhasebe programında gider → 153 Ticari Mallar düzeltme fişi gerekir. Eminseniz “deftere işlenmiş faturayı da al” kutusunu işaretleyin.")
        if urun_id is None:
            con.execute("INSERT OR IGNORE INTO st_fatura_atla (uuid, satir) VALUES (?, ?)", [uuid, sira])
            atlanan += 1
            continue
        u = _urun(con, int(urun_id), sirket_id)
        anahtar, birim = [sirket_id, r[4], satir_anahtari(r[0])], r[7] or ""
        carpan = ek[0] if ek and ek[0] not in (None, "") else _carpan_bul(
            con.execute("SELECT * FROM st_esleme WHERE sirket_id = ? AND satici_vkn = ? AND satir_adi = ?", anahtar).fetchone(), birim)
        if carpan is None:
            raise Hata(f"“{r[0]}” satırının birimi {birim}; 1 {birim.lower()} içinde kaç adet olduğunu yazın.")
        carpan = _tam(carpan, f"“{r[0]}” satırında 1 birimdeki adet", 1, 10000)
        miktar = _tam(round(float(r[1] or 0) * carpan, 6), f"“{r[0]}” satırının miktarı", 1)
        deger = int(round(abs(float(r[2] or 0)) * 100))
        tarih = giris_tarihi
        from fatura_parser import IADE_TIPLERI
        if r[5] in IADE_TIPLERI or float(r[2] or 0) < 0:
            m_ = _cikis(con, k, u, tarih, miktar, "alis_iade", kaynak=uuid, aciklama=f"Alış iadesi {r[6]}", satir=sira)
            d_ = _deger_duzelt(con, u["id"], con.execute("SELECT MAX(id) FROM st_hareket WHERE kaynak = ? AND satir = ? AND tur = 'alis_iade'", [uuid, sira]).fetchone()[0],
                               deger - m_)
            _iade_farki_fisi(con, k, sirket_id, u, tarih, r[6], deger - m_ - d_)
        else:
            _giris(con, k, u, tarih, miktar, deger, "alis", kaynak=uuid, satir=sira, aciklama=f"Fatura {r[6]}")
        con.execute("INSERT INTO st_esleme (sirket_id, satici_vkn, satir_adi, urun_id, carpan, birim) VALUES (?, ?, ?, ?, ?, ?) "
                    "ON CONFLICT(sirket_id, satici_vkn, satir_adi) DO UPDATE SET urun_id = excluded.urun_id, carpan = excluded.carpan, birim = excluded.birim",
                    anahtar + [u["id"], carpan, birim])
        con.execute("DELETE FROM st_fatura_atla WHERE uuid = ? AND satir = ?", [uuid, sira])
        alinan += 1
    if alinan or atlanan:
        kv.gunluk(con, k["ad"], "Faturadan stok girişi", f"şirket #{sirket_id}", None, f"{alinan} satır stoğa alındı, {atlanan} satır stok dışı işaretlendi")
    con.commit()
    return alinan, atlanan


IADE_FARKI = "Alış iadesi fiyat farkı"


def _iade_farki_fisi(con, k, sirket_id, u, tarih, fatura_no, artik):
    if not artik:
        return
    hid = km._ekle(con, k, sirket_id=sirket_id, tarih=tarih, tur="stok_sayim", tutar=abs(artik), belge_no=fatura_no,
                   aciklama=f"{IADE_FARKI}: {u['ad']} {u['beden']}".strip()[:200])
    s153, s621 = (_A(con, "luca_stok", "153"), "Ticari mallar"), (_A(con, "luca_smm", "621"), "Satılan ticari mallar maliyeti")
    borc, alacak = (s153, s621) if artik > 0 else (s621, s153)
    _fis_yaz(con, hid, [(*borc, abs(artik), 0), (*alacak, 0, abs(artik))])


def _fatura_giris_tarihi(con, sirket_id, uuid, fatura_tarihi, ana_con=None):
    h = con.execute("SELECT tarih FROM hareketler WHERE fatura_uuid = ? AND sirket_id = ? AND tur = 'alis_fatura' AND fatura_tarihi IS NOT NULL AND fis_yerinde IS NULL "
                    "AND iptal = 0 AND iptal_id IS NULL", [uuid, sirket_id]).fetchone()
    if h:
        return h[0]
    if not kv.ay_kapali_mi(con, sirket_id, fatura_tarihi) or ana_con is None:
        return fatura_tarihi
    acilis = km.acilis_fisi_tarihi(con, sirket_id)
    if acilis and fatura_tarihi < acilis:
        return fatura_tarihi
    kilit = kv.DonemKilidi(con, sirket_id)
    try:
        y = ana_con.execute("SELECT yuklenme_zamani FROM faturalar WHERE uuid = ?", [uuid]).fetchone()
    except Exception:
        y = None
    if not km.gec_yuklendi(y[0] if y else None, kilit.zaman(fatura_tarihi[:7]), uuid,
                           km._ay_listesi(km._kapanis_listeleri(con), kilit, sirket_id, fatura_tarihi[:7])):
        return fatura_tarihi
    return km.ilk_acik_gun(con, sirket_id, fatura_tarihi, kilit, acilis or "") or fatura_tarihi


def stoga_alinan_faturalar(con, sirket_id):
    return [dict(r) for r in con.execute(
        "SELECT kaynak AS uuid, MIN(tarih) AS tarih, MIN(aciklama) AS aciklama, COUNT(*) AS satir FROM st_hareket "
        "WHERE sirket_id = ? AND tur IN ('alis', 'alis_iade') AND kaynak IS NOT NULL GROUP BY kaynak ORDER BY MIN(tarih) DESC, MIN(id) DESC", [sirket_id])]


@butun
def fatura_girisini_geri_al(con, k, sirket_id, uuid):
    kv.izin_iste(k, "stok_yaz")
    bugun = date.today().isoformat()
    kv.donem_denetle(con, sirket_id, bugun, "Stok girişinin geri alınması")
    satirlar = con.execute("SELECT * FROM st_hareket WHERE sirket_id = ? AND kaynak = ? AND tur IN ('alis', 'alis_iade') ORDER BY id", [sirket_id, uuid]).fetchall()
    if not satirlar:
        raise Hata("Bu faturanın stoğa alınmış satırı yok.")
    kapali = sorted({h["tarih"][:7] for h in satirlar if kv.ay_kapali_mi(con, sirket_id, h["tarih"])})
    if kapali:
        ay = kapali[0]
        raise kv.DonemKapali(f"Bu faturanın stok girişi kapalı aya ({ay[5:7]}/{ay[:4]}) düşüyor; geri alınırsa kapanmış ayın fişi değişirdi. Düzeltme "
                             "gerekiyorsa açık ayda iade faturasıyla ya da düzeltme fişiyle yapılır" + ("; zorunluysa Yönetici önce ayın kilidini açar." if ay in kv.DonemKilidi(con, sirket_id).kendi else "."))
    for h in satirlar:
        u = _urun(con, h["urun_id"], sirket_id)
        etiket = u["ad"] + (f" – {u['beden']}" if u["beden"] else "")
        if h["tur"] == "alis":
            if u["stok"] < h["miktar"]:
                raise Hata(f"“{etiket}”: bu faturayla {h['miktar']} adet girmişti, elde {u['stok']} adet var. Aradaki ürün satılmış ya da stoktan düşülmüş; "
                           "stok girişi geri alınamaz. Önce teslimi iade alın / iptal edin ya da eldeki adedi sayımla düzeltin.")
            satilan = -con.execute("SELECT COALESCE(SUM(miktar), 0) FROM st_hareket WHERE urun_id = ? AND id > ? AND tur IN ('satis', 'satis_iade', 'iptal')",
                                   [h["urun_id"], h["id"]]).fetchone()[0]
            once = con.execute("SELECT COALESCE(SUM(miktar), 0) FROM st_hareket WHERE urun_id = ? AND id < ?", [h["urun_id"], h["id"]]).fetchone()[0]
            if satilan > 0 and (yontem(con) != "fifo" or satilan > once):
                raise Hata(f"“{etiket}”: bu faturayla giren maldan satış yapılmış (fatura girişinden sonra {satilan} adet satıldı); stok girişi geri "
                           "alınamaz. Fatura gerçekten geçersizse önce o satışları iade alın / iptal edin; fatura geçerliyse girişi geri almayın, "
                           "tedarikçiyle farkı iade faturasıyla kapatın.")
            m_ = _cikis(con, k, u, bugun, h["miktar"], "alis_geri", kaynak=uuid, aciklama=(h["aciklama"] or "Fatura") + " – giriş geri alındı", satir=h["satir"])
            hid = con.execute("SELECT MAX(id) FROM st_hareket WHERE kaynak = ? AND satir = ? AND tur = 'alis_geri'", [uuid, h["satir"]]).fetchone()[0]
            _deger_duzelt(con, u["id"], hid, h["maliyet"] - m_)
        else:
            _giris(con, k, u, bugun, -h["miktar"], -h["maliyet"], "alis_geri", kaynak=uuid, satir=h["satir"],
                   aciklama=(h["aciklama"] or "Alış iadesi") + " – çıkış geri alındı")
            no_, bas = (h["aciklama"] or "").removeprefix("Alış iadesi "), f"{IADE_FARKI}: {u['ad']} {u['beden']}".strip()[:200]
            net = con.execute("SELECT COALESCE(SUM(f.borc - f.alacak), 0) FROM hareket_fis f JOIN hareketler x ON x.id = f.hareket_id WHERE x.sirket_id = ? "
                              "AND x.tur = 'stok_sayim' AND x.iptal = 0 AND x.belge_no = ? AND substr(x.aciklama, 1, ?) = ? AND f.sira = "
                              "(SELECT MIN(sira) FROM hareket_fis y WHERE y.hareket_id = f.hareket_id AND y.hesap_kodu <> ?)",
                              [sirket_id, no_, len(bas), bas, _A(con, "luca_smm", "621")]).fetchone()[0]
            _iade_farki_fisi(con, k, sirket_id, u, bugun, no_, -net)
        con.execute("UPDATE st_hareket SET tur = ? WHERE id = ?", [h["tur"] + "_kapali", h["id"]])
    kv.gunluk(con, k["ad"], "Fatura stok girişi geri alındı", f"şirket #{sirket_id}", None, f"{len(satirlar)} satır")
    con.commit()
    return len(satirlar)


def _alici_carisi(con, sirket_id, ogrenci_id):
    if ogrenci_id:
        o = con.execute("SELECT veli_id FROM ogrenciler WHERE id = ?", [ogrenci_id]).fetchone()
        if not o or not o["veli_id"]:
            raise Hata("Öğrencinin velisi tanımlı değil; satış veli hesabına yazılamaz.")
        return ks.veli_carisi(con, sirket_id, o["veli_id"]), o["veli_id"]
    r = con.execute("SELECT id FROM cariler WHERE sirket_id = ? AND tur = 'musteri'", [sirket_id]).fetchone()
    if r:
        return r[0], None
    con.execute("INSERT INTO cariler (sirket_id, tur, ad, luca_kod) VALUES (?, 'musteri', 'Öğrenci dışı satışlar', ?)", [sirket_id, kv.cari_kodu(con, sirket_id, kv.ayar(con, "luca_veli"))])
    return con.execute("SELECT last_insert_rowid()").fetchone()[0], None


def _cari_kodu(con, cari_id, tarih=None):
    c = con.execute("SELECT ad, luca_kod FROM cariler WHERE id = ?", [cari_id]).fetchone()
    if tarih:
        try:
            kod = kv.cari_donem_ac(con, cari_id, kv.hareket_donemi(con, None, tarih))
            if kod:
                return kod, c["ad"]
        except Exception:
            pass
    return (c["luca_kod"] or kv.ayar(con, "luca_veli") or "120"), c["ad"]


def ogrenci_listesi(con, sirket_id=None, sube_idler=None):
    k, d = ["1 = 1"], []
    if sube_idler is not None:
        k.append(f"s.sube_id IN ({', '.join('?' for _ in sube_idler) or 'NULL'})"); d += list(sube_idler)
    if sirket_id:
        k.append("(su.sirket_id = ? OR su.sirket_id IS NULL)"); d.append(sirket_id)
    if sube_idler is not None:
        k.append("s.id IS NOT NULL")
    return con.execute(
        "SELECT o.id, o.ad, (SELECT s2.sinif FROM sozlesmeler s2 WHERE s2.ogrenci_id = o.id AND s2.durum = 'onayli' ORDER BY s2.donem DESC, s2.id DESC LIMIT 1) AS sinif "
        "FROM ogrenciler o LEFT JOIN sozlesmeler s ON s.ogrenci_id = o.id AND s.durum = 'onayli' LEFT JOIN subeler su ON su.id = s.sube_id "
        f"WHERE {' AND '.join(k)} AND o.veli_id IS NOT NULL AND (s.id IS NOT NULL OR NOT EXISTS (SELECT 1 FROM sozlesmeler x WHERE x.ogrenci_id = o.id)) "
        "GROUP BY o.id ORDER BY o.ad", d).fetchall()


def ogrenci_subesi(con, ogrenci_id):
    r = con.execute("SELECT sube_id FROM sozlesmeler WHERE ogrenci_id = ? AND durum = 'onayli' ORDER BY donem DESC, id DESC LIMIT 1", [ogrenci_id]).fetchone()
    return r[0] if r else None


def _sube_izni(con, k, sube_id):
    kisit = kv.sube_kisiti(con, k)
    if kisit is not None and sube_id not in kisit:
        raise kv.Yetkisiz("Bu kayıt sizin şubenizin dışında.")


@butun
def satis_olustur(con, k, sirket_id, kalemler, ogrenci_id=None, sube_id=None, tarih=None):
    kv.izin_iste(k, "satis_teslim")
    if not ogrenci_id:
        kv.izin_iste(k, "tahsilat_yaz"); kv.modul_gerekli(2)
        kisit = kv.sube_kisiti(con, k)
        if kisit is not None:
            sirketin = [r[0] for r in con.execute("SELECT id FROM subeler WHERE sirket_id = ? ORDER BY id", [sirket_id]) if r[0] in kisit]
            if sube_id is None and len(sirketin) == 1:
                sube_id = sirketin[0]
            if sube_id is None:
                raise Hata("Öğrenci dışı satış için şubeyi seçin (birden çok şubede yetkilisiniz)." if sirketin
                           else "Bu şirkette yetkili olduğunuz şube yok; öğrenci dışı satış yapamazsınız.")
            if int(sube_id) not in sirketin:
                raise kv.Yetkisiz("Bu şube sizin yetki alanınızda değil.")
            sube_id = int(sube_id)
    tarih = _tarih(tarih or date.today())
    if tarih != date.today().isoformat() and not kv.izin(k, "onay"):
        raise kv.Yetkisiz("Geçmiş tarihli teslimi yalnız Muhasebe ya da Yönetici girer.")
    kv.donem_denetle(con, sirket_id, tarih, "Teslimin tarihi")
    km.ileri_tarih_denetle(tarih, "Teslimin tarihi")
    if ogrenci_id:
        if int(ogrenci_id) not in {r["id"] for r in ogrenci_listesi(con, sirket_id, kv.sube_kisiti(con, k))}:
            raise Hata("Bu öğrenciye teslim yapılamaz (kayıtlı öğrenci değil ya da şubenizin dışında).")
        sube_id = ogrenci_subesi(con, ogrenci_id) or sube_id
    birlesik = {}
    for urun_id, adet in kalemler:
        adet = _tam(adet, "Adet", 0, 9999)
        if adet:
            birlesik[int(urun_id)] = birlesik.get(int(urun_id), 0) + adet
    if not birlesik:
        raise Hata("En az bir ürün ve adet seçin.")
    if ogrenci_id:
        import urun_onay
        urun_onay.denetle(con, sirket_id, ogrenci_id, list(birlesik.items()), tarih)
    cari_id, veli_id = _alici_carisi(con, sirket_id, ogrenci_id)
    satirlar, toplam, kdv_top, maliyet_top, oran_bazinda, katman_paylari = [], 0, 0, 0, {}, []
    no = f"S{tarih[:4]}-{kv.sayac(con, 'urun_satis|' + str(sirket_id) + '|' + tarih[:4]):06d}"
    for sira, (urun_id, adet) in enumerate(birlesik.items(), 1):
        u = _urun(con, urun_id, sirket_id)
        if not u["aktif"]:
            raise Hata(f"“{u['ad']}” satışa kapalı.")
        if u["fiyat"] <= 0:
            raise Hata(f"“{u['ad']}{' – ' + u['beden'] if u['beden'] else ''}” için satış fiyatı tanımlanmamış; muhasebeden fiyatın girilmesini isteyin.")
        tutar = u["fiyat"] * adet
        kdv = int(round(tutar * u["kdv_oran"] / (100 + u["kdv_oran"]))) if u["kdv_oran"] else 0
        paylar = []
        maliyet = _cikis(con, k, u, tarih, adet, "satis", kaynak=no, paylar_yaz=paylar)
        katman_paylari += [(sira, *p) for p in paylar]
        satirlar.append((sira, urun_id, adet, u["fiyat"], u["kdv_oran"], tutar, kdv, maliyet))
        toplam, kdv_top, maliyet_top = toplam + tutar, kdv_top + kdv, maliyet_top + maliyet
        oran_bazinda[u["kdv_oran"]] = oran_bazinda.get(u["kdv_oran"], 0) + tutar - kdv
    hid = km._ekle(con, k, sirket_id=sirket_id, tarih=tarih, tur="urun_satis", tutar=toplam, cari_id=cari_id, cari_tutar=toplam,
                   aciklama=f"Ürün teslimi {no}", belge_no=no)
    ck, ca = _cari_kodu(con, cari_id, tarih)
    _fis_yaz(con, hid, [(ck, ca, toplam, 0)]
             + [(_A(con, "luca_urun_gelir", "600"), f"Yurt içi satışlar – ürün (KDV %{o:g})", 0, m) for o, m in sorted(oran_bazinda.items())]
             + [(_A(con, "luca_kdv", "391"), "Hesaplanan KDV", 0, kdv_top), (_A(con, "luca_smm", "621"), "Satılan ticari mallar maliyeti", maliyet_top, 0),
                (_A(con, "luca_stok", "153"), "Ticari mallar", 0, maliyet_top)])
    con.execute("INSERT INTO st_satislar (sirket_id, sube_id, no, tarih, ogrenci_id, veli_id, cari_id, toplam, kdv, maliyet, hareket_id, teslim_eden, zaman) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", [sirket_id, sube_id, no, tarih, ogrenci_id, veli_id, cari_id, toplam, kdv_top, maliyet_top, hid, k["ad"], kv.simdi()])
    sid = con.execute("SELECT last_insert_rowid()").fetchone()[0]
    con.executemany("INSERT INTO st_satis_kalem (satis_id, sira, urun_id, miktar, fiyat, kdv_oran, tutar, kdv, maliyet) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    [(sid, *s) for s in satirlar])
    con.executemany("INSERT INTO st_satis_katman (satis_id, sira, katman_id, tarih, miktar, maliyet) VALUES (?, ?, ?, ?, ?, ?)", [(sid, *p) for p in katman_paylari])
    kv.gunluk(con, k["ad"], "Ürün teslim edildi", f"satış {no}", None, f"{sum(birlesik.values())} adet · {kv.tl(toplam)} TL")
    con.commit()
    return sid


def satis(con, sid):
    s = con.execute("SELECT s.*, o.ad AS ogrenci, c.ad AS cari FROM st_satislar s LEFT JOIN ogrenciler o ON o.id = s.ogrenci_id JOIN cariler c ON c.id = s.cari_id "
                    "WHERE s.id = ?", [sid]).fetchone()
    if not s:
        raise Hata("Satış bulunamadı.")
    return s


def satis_kalemleri(con, sid):
    return pd.read_sql_query("SELECT k.*, u.ad, u.beden FROM st_satis_kalem k JOIN st_urunler u ON u.id = k.urun_id WHERE k.satis_id = ? ORDER BY k.sira", con, params=[sid])


def kalan(s):
    return s["toplam"] - s["iade"] - s["odenen"]


def satislar(con, sirket_id, baslangic=None, bitis=None, durum=None, teslim_eden=None, sube_idler=None):
    k, d = ["s.sirket_id = ?"], [sirket_id]
    if sube_idler is not None:
        k.append(f"s.sube_id IN ({', '.join('?' for _ in sube_idler) or 'NULL'})"); d += list(sube_idler)
    if baslangic:
        k.append("s.tarih >= ?"); d.append(_tarih(baslangic))
    if bitis:
        k.append("s.tarih <= ?"); d.append(_tarih(bitis))
    if durum:
        k.append("s.durum = ?"); d.append(durum)
    if teslim_eden:
        k.append("s.teslim_eden = ?"); d.append(teslim_eden)
    df = pd.read_sql_query(
        "SELECT s.id, s.no, s.tarih, s.durum, s.toplam, s.iade, s.odenen, s.maliyet, s.kdv, s.teslim_eden, s.fatura_no, s.cari_id, s.sube_id, o.ad AS ogrenci, c.ad AS alici, "
        "(SELECT GROUP_CONCAT(k.miktar || ' × ' || u.ad || CASE WHEN u.beden <> '' THEN ' ' || u.beden ELSE '' END, ', ') FROM st_satis_kalem k "
        "JOIN st_urunler u ON u.id = k.urun_id WHERE k.satis_id = s.id) AS urunler FROM st_satislar s LEFT JOIN ogrenciler o ON o.id = s.ogrenci_id "
        f"JOIN cariler c ON c.id = s.cari_id WHERE {' AND '.join(k)} ORDER BY s.tarih DESC, s.id DESC", con, params=d)
    df["kalan"] = df["toplam"] - df["iade"] - df["odenen"]
    return df


def acik_satislar(con, sirket_id, sube_idler=None):
    df = satislar(con, sirket_id, durum="acik", sube_idler=sube_idler)
    bugun = date.today()
    df["gun"] = [(bugun - date.fromisoformat(t)).days for t in df["tarih"]]
    return df


def gecikenler(con, sirket_id, sube_idler=None):
    df = acik_satislar(con, sirket_id, sube_idler)
    return df[df["gun"] >= ikaz_gunu(con)].reset_index(drop=True)


def iade_bekleyenler(con, sirket_id, sube_idler=None):
    df = satislar(con, sirket_id, sube_idler=sube_idler)
    return df[df["kalan"] < 0].reset_index(drop=True)


@butun
def satis_tahsil(con, k, satis_idler, tarih, arac, hesap_id, tutar=None):
    kv.izin_iste(k, "tahsilat_yaz"); kv.modul_gerekli(2)
    if arac not in TAHSIL_ARACLARI:
        raise Hata("Ödeme aracını seçin (nakit, havale / EFT ya da kredi kartı).")
    sl = [satis(con, i) for i in satis_idler]
    if not sl:
        raise Hata("Tahsil edilecek satışı seçin.")
    if len({s["cari_id"] for s in sl}) > 1 or len({s["sirket_id"] for s in sl}) > 1:
        raise Hata("Birlikte tahsil edilecek satışlar aynı alıcıya ait olmalı.")
    if any(s["durum"] != "acik" or kalan(s) <= 0 for s in sl):
        raise Hata("Seçilen satışlardan biri zaten ödenmiş ya da iptal edilmiş; listeyi yenileyin.")
    acik = sum(kalan(s) for s in sl)
    tutar = acik if tutar in (None, "") else int(tutar)
    if tutar <= 0 or tutar > acik:
        raise Hata(f"Tahsilat tutarı 0 ile kalan borç ({kv.tl(acik)} TL) arasında olmalı.")
    sirket_id, tarih = sl[0]["sirket_id"], _tarih(tarih)
    if tarih < min(s["tarih"] for s in sl):
        raise Hata("Tahsilat tarihi teslim tarihinden önce olamaz.")
    if not hesap_id:
        raise Hata("Paranın girdiği hesabı (kasa, banka ya da POS) seçin.")
    h = km._hesap(con, hesap_id, sirket_id)
    if h["tur"] not in {"nakit": ("kasa",), "havale": ("banka",)}.get(arac, ("pos", "banka")):
        raise Hata("Ödeme aracı ile hesap uyuşmuyor: nakit kasaya, havale / EFT bankaya, kredi kartı POS hesabına girer.")
    for s in sl:
        _sube_izni(con, k, s["sube_id"])
    makbuz = f"M{tarih[:4]}-{kv.sayac(con, 'makbuz|' + str(sirket_id) + '|' + tarih[:4]):06d}"
    hid = km._ekle(con, k, sirket_id=sirket_id, tarih=tarih, tur="urun_tahsilat", tutar=tutar, cari_id=sl[0]["cari_id"], cari_tutar=-tutar,
                   hesap_id=h["id"], hesap_tutar=tutar, arac=arac, aciklama="Ürün satışı tahsilatı: " + ", ".join(s["no"] for s in sl), belge_no=makbuz)
    kalan_tutar = tutar
    for s in sorted(sl, key=lambda x: (x["tarih"], x["id"])):
        pay = min(kalan_tutar, kalan(s))
        if pay <= 0:
            continue
        con.execute("INSERT INTO st_odeme (satis_id, hareket_id, tutar) VALUES (?, ?, ?)", [s["id"], hid, pay])
        con.execute("UPDATE st_satislar SET odenen = odenen + ?, durum = CASE WHEN toplam - iade - odenen - ? <= 0 THEN 'odendi' ELSE 'acik' END WHERE id = ?",
                    [pay, pay, s["id"]])
        kalan_tutar -= pay
    kv.gunluk(con, k["ad"], "Ürün satışı tahsil edildi", f"makbuz {makbuz} · " + ", ".join(s["no"] for s in sl), None, f"{kv.tl(tutar)} {kv.ARACLAR[arac]}")
    con.commit()
    return hid, makbuz


@butun
def satis_iade(con, k, satis_id, kalemler, tarih=None):
    kv.izin_iste(k, "satis_teslim")
    s = satis(con, satis_id)
    if s["durum"] == "iptal":
        raise Hata("İptal edilmiş satışta iade yapılmaz.")
    if not kv.izin(k, "onay"):
        if s["teslim_eden"] != k["ad"] or s["tarih"] != date.today().isoformat() or s["odenen"]:
            raise kv.Yetkisiz("Bu iadeyi Muhasebe ya da Yönetici kaydeder. Destek hizmetleri yalnız aynı gün kendi yaptığı ve henüz ödenmemiş teslimi iade alabilir.")
        tarih = None
    _sube_izni(con, k, s["sube_id"])
    tarih = _tarih(tarih or date.today())
    if tarih < s["tarih"]:
        raise Hata("İade tarihi teslim tarihinden önce olamaz.")
    kv.donem_denetle(con, s["sirket_id"], tarih, "İadenin tarihi")
    km.ileri_tarih_denetle(tarih, "İadenin tarihi")
    kl = {r["sira"]: r for r in con.execute("SELECT * FROM st_satis_kalem WHERE satis_id = ?", [satis_id])}
    tutar_top = kdv_top = maliyet_top = adet_top = 0
    oran_bazinda = {}
    for sira, adet in kalemler:
        adet = _tam(adet, "İade adedi", 0, 9999)
        if not adet:
            continue
        r = kl.get(int(sira))
        if not r:
            raise Hata("İade edilecek satır bulunamadı.")
        if adet > r["miktar"] - r["iade_miktar"]:
            raise Hata(f"Bu satırdan en çok {r['miktar'] - r['iade_miktar']} adet iade edilebilir.")
        son_parca = adet == r["miktar"] - r["iade_miktar"]
        tutar = r["fiyat"] * adet
        kdv = (r["kdv"] - r["iade_kdv"]) if son_parca else int(round(tutar * r["kdv_oran"] / (100 + r["kdv_oran"]))) if r["kdv_oran"] else 0
        maliyet = (r["maliyet"] - r["iade_maliyet"]) if son_parca else int(round(r["maliyet"] * adet / r["miktar"]))
        katmanlar = _iade_katmanlari(con, satis_id, r, adet)
        if katmanlar:
            maliyet = sum(x[3] for x in katmanlar)
            _iade_katmanlari_yaz(con, satis_id, int(sira), katmanlar)
        u = _urun(con, r["urun_id"])
        _giris(con, k, u, tarih, adet, maliyet, "satis_iade", kaynak=s["no"], aciklama=f"İade {s['no']}", katmanlar=katmanlar)
        con.execute("UPDATE st_urunler SET son_maliyet = ? WHERE id = ?", [u["son_maliyet"], u["id"]])
        con.execute("UPDATE st_satis_kalem SET iade_miktar = iade_miktar + ?, iade_kdv = iade_kdv + ?, iade_maliyet = iade_maliyet + ? WHERE satis_id = ? AND sira = ?",
                    [adet, kdv, maliyet, satis_id, int(sira)])
        tutar_top, kdv_top, maliyet_top, adet_top = tutar_top + tutar, kdv_top + kdv, maliyet_top + maliyet, adet_top + adet
        oran_bazinda[r["kdv_oran"]] = oran_bazinda.get(r["kdv_oran"], 0) + tutar - kdv
    if not adet_top:
        raise Hata("İade edilecek adedi yazın.")
    hid = km._ekle(con, k, sirket_id=s["sirket_id"], tarih=tarih, tur="urun_iade", tutar=tutar_top, cari_id=s["cari_id"], cari_tutar=-tutar_top,
                   aciklama=f"Ürün iadesi {s['no']}", belge_no=s["no"])
    ck, ca = _cari_kodu(con, s["cari_id"], tarih)
    _fis_yaz(con, hid, [(_A(con, "luca_satis_iade", "610"), f"Satıştan iadeler – ürün (KDV %{o:g})", m, 0) for o, m in sorted(oran_bazinda.items())]
             + [(_A(con, "luca_kdv", "391"), "Hesaplanan KDV (iade)", kdv_top, 0), (ck, ca, 0, tutar_top),
                (_A(con, "luca_stok", "153"), "Ticari mallar", maliyet_top, 0), (_A(con, "luca_smm", "621"), "Satılan ticari mallar maliyeti", 0, maliyet_top)])
    yeni_iade = s["iade"] + tutar_top
    tamami = not con.execute("SELECT 1 FROM st_satis_kalem WHERE satis_id = ? AND iade_miktar < miktar", [satis_id]).fetchone()
    durum = "iade" if tamami and s["odenen"] == 0 else "odendi" if s["toplam"] - yeni_iade - s["odenen"] <= 0 else "acik"
    con.execute("UPDATE st_satislar SET iade = ?, durum = ? WHERE id = ?", [yeni_iade, durum, satis_id])
    kv.gunluk(con, k["ad"], "Ürün iade alındı", f"satış {s['no']}", None, f"{adet_top} adet · {kv.tl(tutar_top)} TL")
    con.commit()
    return tutar_top


@butun
def para_iade(con, k, satis_id, tarih, hesap_id):
    kv.izin_iste(k, "onay"); kv.modul_gerekli(2)
    s = satis(con, satis_id)
    fazla = -kalan(s)
    if fazla <= 0:
        raise Hata("Bu satışta geri ödenecek tutar yok.")
    _sube_izni(con, k, s["sube_id"])
    tarih = _tarih(tarih)
    if tarih < s["tarih"]:
        raise Hata("Geri ödeme tarihi teslim tarihinden önce olamaz.")
    h = km._hesap(con, hesap_id, s["sirket_id"]) if hesap_id else None
    if not h:
        raise Hata("Paranın çıkacağı hesabı seçin.")
    hid = km._ekle(con, k, sirket_id=s["sirket_id"], tarih=tarih, tur="urun_para_iade", tutar=fazla, cari_id=s["cari_id"], cari_tutar=fazla,
                   hesap_id=h["id"], hesap_tutar=-fazla, arac="nakit" if h["tur"] == "kasa" else "havale", aciklama=f"Ürün iadesi ödemesi {s['no']}", belge_no=s["no"])
    con.execute("INSERT INTO st_odeme (satis_id, hareket_id, tutar) VALUES (?, ?, ?)", [satis_id, hid, -fazla])
    tamami = not con.execute("SELECT 1 FROM st_satis_kalem WHERE satis_id = ? AND iade_miktar < miktar", [satis_id]).fetchone()
    con.execute("UPDATE st_satislar SET odenen = odenen - ?, durum = ? WHERE id = ?", [fazla, "iade" if tamami else "odendi", satis_id])
    kv.gunluk(con, k["ad"], "Ürün iadesi ödendi", f"satış {s['no']}", None, kv.tl(fazla))
    con.commit()
    return hid


@butun
def satis_iptal(con, k, satis_id, neden):
    kv.izin_iste(k, "onay"); kv.modul_gerekli(2)
    s = satis(con, satis_id)
    _sube_izni(con, k, s["sube_id"])
    if s["durum"] == "iptal":
        raise Hata("Bu satış zaten iptal edilmiş.")
    if s["odenen"] or s["iade"]:
        raise Hata("Tahsilatı ya da iadesi olan satış iptal edilmez; iade işlemini kullanın.")
    if not (neden or "").strip():
        raise Hata("İptal nedenini yazın.")
    for r in con.execute("SELECT * FROM st_satis_kalem WHERE satis_id = ?", [satis_id]).fetchall():
        u = _urun(con, r["urun_id"])
        katmanlar = _iade_katmanlari(con, satis_id, r, r["miktar"])
        _giris(con, k, u, s["tarih"], r["miktar"], r["maliyet"], "iptal", kaynak=s["no"], aciklama=f"Satış iptali {s['no']}", katmanlar=katmanlar)
        if katmanlar:
            _iade_katmanlari_yaz(con, satis_id, r["sira"], katmanlar)
            con.execute("UPDATE st_urunler SET son_maliyet = ? WHERE id = ?", [u["son_maliyet"], u["id"]])
            continue
        son = con.execute("SELECT MAX(id) FROM st_katman WHERE urun_id = ?", [u["id"]]).fetchone()[0]
        en_eski = con.execute("SELECT MIN(tarih) FROM st_katman WHERE urun_id = ? AND id <> ?", [u["id"], son]).fetchone()[0]
        if en_eski and en_eski <= s["tarih"]:
            con.execute("UPDATE st_katman SET tarih = ? WHERE id = ?", [(date.fromisoformat(en_eski[:10]) - timedelta(days=1)).isoformat(), son])
        con.execute("UPDATE st_urunler SET son_maliyet = ? WHERE id = ?", [u["son_maliyet"], u["id"]])
    con.execute("UPDATE st_satislar SET durum = 'iptal' WHERE id = ?", [satis_id])
    km.hareket_iptal(con, k, s["hareket_id"], neden, urun_islemi=True)
    con.commit()


@butun
def tahsilat_iptal(con, k, hareket_id, neden):
    kv.izin_iste(k, "onay"); kv.modul_gerekli(2)
    h = con.execute("SELECT * FROM hareketler WHERE id = ? AND tur IN ('urun_tahsilat', 'urun_para_iade')", [hareket_id]).fetchone()
    if not h:
        raise Hata("Ürün tahsilatı bulunamadı.")
    if h["iptal"] or con.execute("SELECT 1 FROM hareketler WHERE iptal_id = ?", [hareket_id]).fetchone():
        raise Hata("Bu tahsilat zaten iptal edilmiş.")
    for o in con.execute("SELECT * FROM st_odeme WHERE hareket_id = ?", [hareket_id]).fetchall():
        s = satis(con, o["satis_id"])
        _sube_izni(con, k, s["sube_id"])
        if s["durum"] == "iptal":
            raise Hata("İptal edilmiş satışın tahsilatı geri alınamaz.")
        yeni = s["odenen"] - o["tutar"]
        tamami = not con.execute("SELECT 1 FROM st_satis_kalem WHERE satis_id = ? AND iade_miktar < miktar", [s["id"]]).fetchone()
        durum = "acik" if s["toplam"] - s["iade"] - yeni > 0 else ("iade" if tamami and yeni == 0 else "odendi")
        con.execute("UPDATE st_satislar SET odenen = ?, durum = ? WHERE id = ?", [yeni, durum, s["id"]])
    con.execute("DELETE FROM st_odeme WHERE hareket_id = ?", [hareket_id])
    km.hareket_iptal(con, k, hareket_id, neden, urun_islemi=True)
    con.commit()


def satis_odemeleri(con, satis_id):
    return con.execute("SELECT o.hareket_id, o.tutar, h.tarih, h.belge_no, h.arac FROM st_odeme o JOIN hareketler h ON h.id = o.hareket_id WHERE o.satis_id = ? "
                       "ORDER BY h.id", [satis_id]).fetchall()


def fatura_no_yaz(con, k, satis_id, fatura_no):
    kv.izin_iste(k, "muhasebe_yaz")
    s = satis(con, satis_id)
    no = _temiz(fatura_no, 30) or None
    con.execute("UPDATE st_satislar SET fatura_no = ? WHERE id = ?", [no, satis_id])
    kv.gunluk(con, k["ad"], "Ürün satışına fatura no işlendi", f"satış {s['no']}", s["fatura_no"], no)
    con.commit()


IMZA_EN_FAZLA = 300_000


def imza_kaydet(con, k, sid, png, teslim_alan=None):
    kv.izin_iste(k, "satis_teslim")
    s = satis(con, sid)
    _sube_izni(con, k, s["sube_id"])
    if s["durum"] == "iptal":
        raise Hata("İptal edilmiş teslim imzalanamaz.")
    if k.get("rol") == "destek" and (s["teslim_eden"] != k["ad"] or s["tarih"] != date.today().isoformat()):
        raise Hata("Yalnız kendi yaptığınız bugünkü teslimi imzalatabilirsiniz.")
    if not isinstance(png, (bytes, bytearray)) or not bytes(png).startswith(b"\x89PNG\r\n\x1a\n"):
        raise Hata("İmza okunamadı. Kutuyu temizleyip yeniden imzalatın.")
    if len(png) > IMZA_EN_FAZLA:
        raise Hata("İmza görüntüsü çok büyük. Kutuyu temizleyip yeniden imzalatın.")
    if con.execute("SELECT 1 FROM st_teslim_imza WHERE satis_id = ?", [sid]).fetchone():
        raise Hata("Bu teslim zaten imzalandı; imza değiştirilemez.")
    ad = " ".join(str(teslim_alan or "").split())[:80] or None
    con.execute("INSERT INTO st_teslim_imza (satis_id, imza, teslim_alan, zaman, kullanici) VALUES (?, ?, ?, ?, ?)",
                [sid, bytes(png), ad, kv.simdi(), k["ad"]])
    kv.gunluk(con, k["ad"], "Teslim fişi dijital imzalandı", f"satış {s['no']}")
    con.commit()


def teslim_imzasi(con, sid):
    r = con.execute("SELECT imza, teslim_alan, zaman FROM st_teslim_imza WHERE satis_id = ?", [sid]).fetchone()
    return dict(r) if r else None


def teslim_fisi_bloklari(con, sid):
    import kayit_belge as kb
    s = satis(con, sid)
    im = teslim_imzasi(con, sid)
    B = lambda m: {"m": m, "b": True}
    kl = satis_kalemleri(con, sid)
    satirlar = [[B("Ürün"), B("Adet"), B("Birim fiyat"), B("Tutar")]] + [
        [f"{r.ad}{' – ' + r.beden if r.beden else ''}", str(r.miktar), kv.tl(r.fiyat), kv.tl(r.tutar)] for r in kl.itertuples()]
    satirlar.append([{"m": "TOPLAM (KDV dahil)", "b": True, "span": 3}, {"m": kv.tl(s["toplam"]) + " TL", "b": True}])
    sr = con.execute("SELECT ad, vkn FROM sirketler WHERE id = ?", [s["sirket_id"]]).fetchone()
    veli = con.execute("SELECT ad FROM veliler WHERE id = ?", [s["veli_id"]]).fetchone() if s["veli_id"] else None
    son_gun = (date.fromisoformat(s["tarih"]) + timedelta(days=max(ikaz_gunu(con), 0))).isoformat()
    iade = " ".join(str(kv.ayar(con, "stok_iade_kosulu") or "").split())
    return kb._belge_basligi("ÜRÜN TESLİM FİŞİ", None, s["sirket_id"], sr["ad"] + (f" · VKN {sr['vkn']}" if sr["vkn"] else "")) + [
        ("t", [[B("Satış No"), s["no"], B("Tarih"), kb.tr_tarih(s["tarih"])],
               [B("Öğrenci"), s["ogrenci"] or "–", B("Veli / Vasi"), veli["ad"] if veli else "Öğrenci dışı satış"],
               [B("Teslim eden"), {"m": kv.kisi_adi(con, s["teslim_eden"]), "span": 3}]], [18, 32, 18, 32]),
        ("t", satirlar, [52, 12, 18, 18]),
        ("p", (f"Yukarıdaki ürünleri sayarak, eksiksiz ve hasarsız teslim aldım. Toplam {kv.tl(s['toplam'])} TL (KDV dahil) bedeli en geç "
               f"{kb.tr_tarih(son_gun)} tarihine kadar okul muhasebesine ödeyeceğim.") if veli else
              "PEŞİN SATIŞ – ürünler eksiksiz ve hasarsız teslim alınmıştır; bedeli teslimde muhasebeye ödenir.", {}),
        ("imza", f"Teslim Alan\nAdı-Soyadı: {(im or {}).get('teslim_alan') or ''}\nİmza:", f"Teslim Eden\n{kv.kisi_adi(con, s['teslim_eden'])}\nİmza:",
         {"sol_resim": im["imza"], "sol_not": f"Dijital imza – telefondan alındı ({kb.tr_tarih(im['zaman'][:10])} {im['zaman'][11:16]})"} if im else {}),
        ("p", (f"İade ve değişim: {iade} " if iade else "") + "Faturanız ayrıca düzenlenir. Bu fiş iki nüshadır; imzalı nüsha kurumda kalır.", {}),
        ("p", "Bu fiş ürünlerin teslimini gösterir; fatura ve ödeme belgesi değildir.", {"c": True})]


def satis_raporu(con, sirket_id, baslangic, bitis):
    df = pd.read_sql_query(
        "SELECT u.kategori, u.ad, u.beden, SUM(k.miktar - k.iade_miktar) AS adet, "
        "SUM((k.tutar - k.kdv) * (k.miktar - k.iade_miktar) * 1.0 / k.miktar) AS net, SUM(k.maliyet * (k.miktar - k.iade_miktar) * 1.0 / k.miktar) AS maliyet "
        "FROM st_satis_kalem k JOIN st_satislar s ON s.id = k.satis_id JOIN st_urunler u ON u.id = k.urun_id "
        "WHERE s.sirket_id = ? AND s.durum <> 'iptal' AND s.tarih BETWEEN ? AND ? GROUP BY u.id HAVING adet > 0 ORDER BY u.kategori, u.ad, u.beden",
        con, params=[sirket_id, _tarih(baslangic), _tarih(bitis)])
    df["kar"] = df["net"] - df["maliyet"]
    df["marj"] = [(k_ / n * 100) if n else float("nan") for k_, n in zip(df["kar"], df["net"])]
    return df


def aylik_ozet(con, sirket_id, donem_basi, donem_sonu):
    df = pd.read_sql_query(
        "SELECT substr(s.tarih, 1, 7) AS ay, SUM((k.tutar - k.kdv) * (k.miktar - k.iade_miktar) * 1.0 / k.miktar) AS net, "
        "SUM(k.maliyet * (k.miktar - k.iade_miktar) * 1.0 / k.miktar) AS maliyet, SUM(k.miktar - k.iade_miktar) AS adet "
        "FROM st_satis_kalem k JOIN st_satislar s ON s.id = k.satis_id WHERE s.sirket_id = ? AND s.durum <> 'iptal' AND s.tarih BETWEEN ? AND ? GROUP BY 1 ORDER BY 1",
        con, params=[sirket_id, _tarih(donem_basi), _tarih(donem_sonu)])
    df["kar"] = df["net"] - df["maliyet"]
    return df


def kesilecek_faturalar(con, sirket_id, baslangic=None, bitis=None, hepsi=False):
    k, d = ["s.sirket_id = ?", "s.durum NOT IN ('iptal', 'iade')"], [sirket_id]
    if not hepsi:
        k.append("(s.fatura_no IS NULL OR s.fatura_no = '')")
    if baslangic:
        k.append("s.tarih >= ?"); d.append(_tarih(baslangic))
    if bitis:
        k.append("s.tarih <= ?"); d.append(_tarih(bitis))
    return pd.read_sql_query(
        "SELECT s.id, s.no, s.tarih, COALESCE(v.fatura_unvan, v.ad, 'Nihai tüketici') AS alici, "
        "COALESCE(v.fatura_vkn, v.tckn, '11111111111') AS kimlik_no, v.fatura_vd AS vergi_dairesi, "
        "CASE WHEN v.fatura_vkn IS NOT NULL THEN COALESCE(v.fatura_adres, v.ev_adres) ELSE v.ev_adres END AS adres, o.ad AS ogrenci, "
        "u.ad || CASE WHEN u.beden <> '' THEN ' ' || u.beden ELSE '' END AS urun, k.miktar - k.iade_miktar AS adet, k.fiyat, k.kdv_oran, "
        "k.fiyat * (k.miktar - k.iade_miktar) AS tutar, s.fatura_no FROM st_satislar s JOIN st_satis_kalem k ON k.satis_id = s.id JOIN st_urunler u ON u.id = k.urun_id "
        f"LEFT JOIN veliler v ON v.id = s.veli_id LEFT JOIN ogrenciler o ON o.id = s.ogrenci_id WHERE {' AND '.join(k)} AND k.miktar > k.iade_miktar "
        "ORDER BY s.tarih, s.no, k.sira", con, params=d)


def tutarlilik(con, sirket_id):
    sorun = []
    for u in con.execute("SELECT * FROM st_urunler WHERE sirket_id = ?", [sirket_id]).fetchall():
        m, d = con.execute("SELECT COALESCE(SUM(miktar), 0), COALESCE(SUM(maliyet), 0) FROM st_hareket WHERE urun_id = ?", [u["id"]]).fetchone()
        if m != u["stok"] or d != u["stok_deger"]:
            sorun.append(f"{u['ad']} {u['beden']}: kart {u['stok']} adet / {u['stok_deger']} krş, hareketler {m} adet / {d} krş")
        km_, kd = con.execute("SELECT COALESCE(SUM(kalan), 0), COALESCE(SUM(deger), 0) FROM st_katman WHERE urun_id = ?", [u["id"]]).fetchone()
        if km_ != u["stok"] or (yontem(con) == "fifo" and kd != u["stok_deger"]):
            sorun.append(f"{u['ad']} {u['beden']}: katmanlar {km_} adet / {kd} krş, kart {u['stok']} adet / {u['stok_deger']} krş")
    return sorun
