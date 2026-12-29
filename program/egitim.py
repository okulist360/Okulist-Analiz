# Tüm hakları Dijital Eğitim'e aittir.
import calendar
import html
import json
import math
import re
from datetime import date, timedelta

import pandas as pd
import pandas_ayar

import egitim_planla as ep
import kayit_vt as kv
from kayit_sozlesme import Hata

GUNLER = ["Pazartesi", "Salı", "Çarşamba", "Perşembe", "Cuma", "Cumartesi", "Pazar"]
GUN_KISA = ["Pzt", "Sal", "Çar", "Per", "Cum", "Cmt", "Paz"]
OGRETMEN_TURLERI = {"kadrolu": "Kadrolu", "ucretli": "Ders ücretli"}
YOKLUK_TURLERI = {"raporlu": "Raporlu", "yillik": "Yıllık izin", "mazeret": "Mazeret izni", "gorevli": "Görevli",
                  "ucretsiz": "Ücretsiz izin"}
YOKLUK_KODU = {"raporlu": "R", "yillik": "S", "mazeret": "İ", "gorevli": "V", "ucretsiz": "E"}
GUN_KODLARI = {"N": "Normal", "R": "Raporlu", "S": "Yıllık izin", "İ": "Mazeret izni", "V": "Görevli", "E": "Ücretsiz izin (eksik gün)",
               "Y": "Saatlik izin", "T": "Resmî tatil", "K": "Yarım gün tatil", "H": "Hafta tatili"}
IKAME_ISLEMLERI = {"ikame": "Yerine öğretmen girdi", "bos": "Ders boş geçti", "etut": "Etüde çevrildi"}
BLOK_ONERILERI = {1: ["1"], 2: ["2", "1+1"], 3: ["2+1", "1+1+1", "3"], 4: ["2+2", "2+1+1", "1+1+1+1"], 5: ["2+2+1", "2+1+1+1", "3+2", "1+1+1+1+1"],
                  6: ["2+2+2", "2+2+1+1", "3+3"], 7: ["2+2+2+1", "2+2+1+1+1"], 8: ["2+2+2+2", "2+2+2+1+1"], 10: ["2+2+2+2+2"]}
HAFTALIK_SINIR, YONETICI_SINIR = 40, 12
TABLOLAR = {"ogretmen": "eg_ogretmenler", "ders": "eg_dersler", "sinif": "eg_siniflar", "derslik": "eg_derslikler"}
_ON_BIR = re.compile(r"(?<!\d)\d{11}(?!\d)")


def _tarih(t):
    if isinstance(t, date):
        return t.isoformat()
    s = str(t or "").strip()[:10]
    try:
        return date.fromisoformat(s).isoformat()
    except ValueError:
        raise Hata("Tarih okunamadı.")


def _gun(t):
    return date.fromisoformat(_tarih(t))


def _temiz(s, en=80):
    s = " ".join(str(s or "").split())[:en]
    if _ON_BIR.search(s):
        raise Hata("Bu alana 11 haneli numara (kimlik no) yazılmaz.")
    if any(c in s for c in "[]<>`"):
        raise Hata("Ad alanında [ ] < > ` işaretleri kullanılamaz.")
    return s


def _gecmis_denetle(k, tarih, ne):
    bugun = date.today()
    sinir = date(bugun.year if bugun.month > 1 else bugun.year - 1, bugun.month - 1 if bugun.month > 1 else 12, 1).isoformat()
    if _tarih(tarih) < sinir and not kv.izin(k, "yonetim"):
        raise kv.Yetkisiz(f"{ne} geçen ayın başından eski; geçmiş puantajı değiştirir. Bu kaydı Yönetici girer.")


def _sayi(v, varsayilan=None, ad="Sayı", en_az=0, en_cok=99):
    if v is None or (isinstance(v, float) and math.isnan(v)) or str(v).strip() == "":
        return varsayilan
    try:
        f = float(str(v).strip().replace(",", "."))
    except ValueError:
        raise Hata(f"{ad} sayı olmalı.") from None
    if math.isnan(f) or math.isinf(f):
        raise Hata(f"{ad} sayı olmalı.")
    if f != int(f):
        raise Hata(f"{ad} tam sayı olmalı ({str(v).strip()} yazıldı; ders saati küsuratlı girilmez).")
    n = int(f)
    if not en_az <= n <= en_cok:
        raise Hata(f"{ad} {en_az}–{en_cok} arasında olmalı.")
    return n


def _sube_denetle(con, k, sube_id, yaz=True):
    kv.izin_iste(k, "egitim_yaz" if yaz else "egitim_gor")
    kisit = kv.sube_kisiti(con, k)
    if kisit is not None and int(sube_id) not in kisit:
        raise kv.Yetkisiz("Bu şube sizin yetki alanınızda değil.")
    if not con.execute("SELECT 1 FROM subeler WHERE id = ?", [sube_id]).fetchone():
        raise Hata("Şube bulunamadı.")


def gun_sayisi(con, sube_id):
    return int(kv.ayar_sayi(con, f"eg_gun|{sube_id}", 5))


ZIL_GECIS_DK = 5
GENEL_CIZELGE = "Genel çizelge"


def _varsayilan_zil():
    sonuc, dk = [], 8 * 60 + 30
    for i in range(8):
        sonuc.append((f"{dk // 60:02d}:{dk % 60:02d}", f"{(dk + 40) // 60:02d}:{(dk + 40) % 60:02d}"))
        dk += 40 + (50 if i == 3 else 10)
    return sonuc


def zil_cizelgeleri(con, sube_id):
    r = con.execute("SELECT baslangic, bitis FROM eg_zil WHERE sube_id = ? ORDER BY saat", [sube_id]).fetchall()
    sonuc = [{"id": 0, "ad": kv.ayar(con, f"eg_zil_ad|{sube_id}") or GENEL_CIZELGE,
              "saatler": [(x["baslangic"] or "", x["bitis"] or "") for x in r] if r else _varsayilan_zil()}]
    for c in con.execute("SELECT id, ad FROM eg_zil_cizelge WHERE sube_id = ? ORDER BY id", [sube_id]).fetchall():
        s = [(x["baslangic"], x["bitis"]) for x in con.execute("SELECT baslangic, bitis FROM eg_zil_ek WHERE cizelge_id = ? ORDER BY saat", [c["id"]])]
        sonuc.append({"id": int(c["id"]), "ad": c["ad"], "saatler": s or list(sonuc[0]["saatler"])})
    return sonuc


def zil(con, sube_id, cizelge=0):
    return next((c["saatler"] for c in zil_cizelgeleri(con, sube_id) if c["id"] == int(cizelge or 0)), None) or zil(con, sube_id)


def saat_sayisi(con, sube_id, cizelge=None):
    if cizelge is None:
        return max(len(c["saatler"]) for c in zil_cizelgeleri(con, sube_id))
    return len(zil(con, sube_id, cizelge))


def sinif_zilleri(con, sube_id):
    var = {r[0] for r in con.execute("SELECT id FROM eg_zil_cizelge WHERE sube_id = ?", [sube_id])}
    return {r["id"]: (int(r["zil_id"]) if r["zil_id"] in var else 0) for r in con.execute("SELECT id, zil_id FROM eg_siniflar WHERE sube_id = ?", [sube_id])}


def zil_bul(con, sube_id):
    saatler, sz = {c["id"]: c["saatler"] for c in zil_cizelgeleri(con, sube_id)}, sinif_zilleri(con, sube_id)

    def bul(sinif_id, saat):
        s = saatler.get(sz.get(sinif_id, 0), saatler[0])
        return s[int(saat)] if 0 <= int(saat) < len(s) else ("", "")
    return bul


_SAAT = re.compile(r"^([01]?\d|2[0-3])[:.]([0-5]\d)$")


def _zil_temizle(satirlar):
    temiz = []
    for i, (b, s) in enumerate(satirlar, 1):
        mb, ms = _SAAT.match(str(b or "").strip()), _SAAT.match(str(s or "").strip())
        if not mb or not ms:
            raise Hata(f"{i}. ders saatinin başlangıç ve bitişini 08:30 biçiminde yazın.")
        b_, s_ = f"{int(mb[1]):02d}:{mb[2]}", f"{int(ms[1]):02d}:{ms[2]}"
        if s_ <= b_ or (temiz and b_ < temiz[-1][1]):
            raise Hata(f"{i}. ders saati bir öncekinden sonra başlamalı ve bitişi başlangıcından sonra olmalı.")
        temiz.append((b_, s_))
    if not 1 <= len(temiz) <= 14:
        raise Hata("Günde 1–14 ders saati tanımlanabilir.")
    return temiz


def _cizelge(con, sube_id, cizelge):
    c = con.execute("SELECT * FROM eg_zil_cizelge WHERE id = ? AND sube_id = ?", [cizelge, sube_id]).fetchone()
    if not c:
        raise Hata("Zil çizelgesi bulunamadı.")
    return c


def _cizelge_adi(con, sube_id, ad, haric=None):
    ad = _temiz(ad, 40)
    if not ad:
        raise Hata("Zil çizelgesine bir ad verin (örn. İlkokul).")
    if any(c["ad"].casefold() == ad.casefold() and c["id"] != haric for c in zil_cizelgeleri(con, sube_id)):
        raise Hata(f"“{ad}” adında bir zil çizelgesi zaten var.")
    return ad


def zil_kaydet(con, k, sube_id, satirlar, gun=5, cizelge=0, ad=None):
    _sube_denetle(con, k, sube_id)
    gun = _sayi(gun, 5, "Haftalık gün sayısı", 1, 7)
    cizelge = int(cizelge or 0)
    if cizelge:
        _cizelge(con, sube_id, cizelge)
    temiz = _zil_temizle(satirlar)
    bagli = "s.zil_id = ?" if cizelge else "(s.zil_id IS NULL OR s.zil_id NOT IN (SELECT id FROM eg_zil_cizelge WHERE sube_id = s.sube_id))"
    r = con.execute("SELECT MAX(k.saat + k.uzunluk) FROM eg_kartlar k JOIN eg_programlar p ON p.id = k.program_id JOIN eg_siniflar s ON s.id = k.sinif_id "
                    f"WHERE p.sube_id = ? AND k.gun IS NOT NULL AND {bagli}", [sube_id] + ([cizelge] if cizelge else [])).fetchone()
    rg = con.execute("SELECT MAX(k.gun) FROM eg_kartlar k JOIN eg_programlar p ON p.id = k.program_id WHERE p.sube_id = ? AND k.gun IS NOT NULL", [sube_id]).fetchone()
    if (r[0] and r[0] > len(temiz)) or (rg[0] is not None and rg[0] >= gun):
        raise Hata("Mevcut programlarda bu saatlerin / günlerin dışında kalan ders var; önce o dersleri taşıyın.")
    if cizelge:
        if ad is not None:
            con.execute("UPDATE eg_zil_cizelge SET ad = ? WHERE id = ?", [_cizelge_adi(con, sube_id, ad, haric=cizelge), cizelge])
        con.execute("DELETE FROM eg_zil_ek WHERE cizelge_id = ?", [cizelge])
        con.executemany("INSERT INTO eg_zil_ek (cizelge_id, saat, baslangic, bitis) VALUES (?, ?, ?, ?)", [(cizelge, i, b, s) for i, (b, s) in enumerate(temiz)])
        con.execute("DELETE FROM eg_kapali WHERE sube_id = ? AND tur = 'sinif' AND saat >= ? AND hedef_id IN (SELECT id FROM eg_siniflar WHERE zil_id = ?)",
                    [sube_id, len(temiz), cizelge])
    else:
        if ad is not None:
            con.execute("INSERT INTO ayar (anahtar, deger) VALUES (?, ?) ON CONFLICT(anahtar) DO UPDATE SET deger = excluded.deger",
                        [f"eg_zil_ad|{sube_id}", _cizelge_adi(con, sube_id, ad, haric=0)])
        con.execute("DELETE FROM eg_zil WHERE sube_id = ?", [sube_id])
        con.executemany("INSERT INTO eg_zil (sube_id, saat, baslangic, bitis) VALUES (?, ?, ?, ?)", [(sube_id, i, b, s) for i, (b, s) in enumerate(temiz)])
        con.execute("DELETE FROM eg_kapali WHERE sube_id = ? AND saat >= ? AND (tur = 'ogretmen' OR hedef_id IN (SELECT s.id FROM eg_siniflar s WHERE " + bagli + "))",
                    [sube_id, len(temiz)])
    con.execute("INSERT INTO ayar (anahtar, deger) VALUES (?, ?) ON CONFLICT(anahtar) DO UPDATE SET deger = excluded.deger", [f"eg_gun|{sube_id}", str(gun)])
    con.execute("DELETE FROM eg_kapali WHERE sube_id = ? AND gun >= ?", [sube_id, gun])
    kv.gunluk(con, k["ad"], "Zil saatleri değişti", f"şube #{sube_id}" + (f" · çizelge #{cizelge}" if cizelge else ""), None, f"{gun} gün × {len(temiz)} saat")
    con.commit()


def zil_cizelge_ekle(con, k, sube_id, ad, satirlar=None):
    _sube_denetle(con, k, sube_id)
    cid = _zil_cizelge_ekle(con, sube_id, ad, satirlar)
    kv.gunluk(con, k["ad"], "Zil çizelgesi eklendi", f"şube #{sube_id} · çizelge #{cid}")
    con.commit()
    return cid


def _zil_cizelge_ekle(con, sube_id, ad, satirlar=None):
    ad = _cizelge_adi(con, sube_id, ad)
    temiz = _zil_temizle(satirlar if satirlar else zil(con, sube_id))
    con.execute("INSERT INTO eg_zil_cizelge (sube_id, ad) VALUES (?, ?)", [sube_id, ad])
    cid = con.execute("SELECT last_insert_rowid()").fetchone()[0]
    con.executemany("INSERT INTO eg_zil_ek (cizelge_id, saat, baslangic, bitis) VALUES (?, ?, ?, ?)", [(cid, i, b, s) for i, (b, s) in enumerate(temiz)])
    return cid


def zil_cizelge_sil(con, k, sube_id, cizelge):
    _sube_denetle(con, k, sube_id)
    c = _cizelge(con, sube_id, cizelge)
    n = con.execute("SELECT COUNT(*) FROM eg_siniflar WHERE sube_id = ? AND zil_id = ? AND aktif = 1", [sube_id, cizelge]).fetchone()[0]
    if n:
        raise Hata(f"“{c['ad']}” çizelgesine bağlı {n} sınıf var; önce o sınıfları başka bir çizelgeye alın.")
    con.execute("UPDATE eg_siniflar SET zil_id = NULL WHERE sube_id = ? AND zil_id = ?", [sube_id, cizelge])
    con.execute("DELETE FROM eg_zil_ek WHERE cizelge_id = ?", [cizelge])
    con.execute("DELETE FROM eg_zil_cizelge WHERE id = ?", [cizelge])
    kv.gunluk(con, k["ad"], "Zil çizelgesi silindi", f"şube #{sube_id} · çizelge #{cizelge}")
    con.commit()


def sinif_zil_yaz(con, k, sube_id, baglar):
    _sube_denetle(con, k, sube_id)
    n = _sinif_zil_yaz(con, sube_id, baglar)
    if n:
        kv.gunluk(con, k["ad"], "Sınıfların zil çizelgesi değişti", f"şube #{sube_id}", None, f"{n} sınıf")
    con.commit()
    return kisit_ihlalleri(con, sube_id) if n else []


def _sinif_zil_yaz(con, sube_id, baglar):
    uzunluk = {c["id"]: (len(c["saatler"]), c["ad"]) for c in zil_cizelgeleri(con, sube_id)}
    mevcut, degisen = sinif_zilleri(con, sube_id), 0
    for sid, z in baglar.items():
        sid, z = int(sid), int(z or 0)
        if sid not in mevcut or z not in uzunluk:
            raise Hata("Sınıf ya da zil çizelgesi bulunamadı.")
        if mevcut[sid] == z:
            continue
        ad = con.execute("SELECT ad FROM eg_siniflar WHERE id = ?", [sid]).fetchone()[0]
        son = con.execute("SELECT MAX(saat + uzunluk) FROM eg_kartlar WHERE sinif_id = ? AND gun IS NOT NULL", [sid]).fetchone()[0]
        if son and son > uzunluk[z][0]:
            raise Hata(f"{ad}: programlarında {son}. ders saatine kadar ders var; “{uzunluk[z][1]}” çizelgesinde {uzunluk[z][0]} ders saati bulunuyor. "
                       "Önce o dersleri taşıyın ya da çizelgeye ders saati ekleyin.")
        con.execute("DELETE FROM eg_kapali WHERE sube_id = ? AND tur = 'sinif' AND hedef_id = ? AND saat >= ?", [sube_id, sid, uzunluk[z][0]])
        con.execute("UPDATE eg_siniflar SET zil_id = ? WHERE id = ?", [z or None, sid])
        degisen += 1
    return degisen


def _dk(s):
    m = _SAAT.match(str(s or "").strip())
    return int(m[1]) * 60 + int(m[2]) if m else None


def zil_cakismalari(cizelgeler, gecis=ZIL_GECIS_DK):
    ogr, oda = {}, {}
    for a in cizelgeler:
        for b in cizelgeler:
            if a["id"] == b["id"]:
                continue
            for i, (ab, ae) in enumerate(a["saatler"]):
                for j, (bb, be) in enumerate(b["saatler"]):
                    v = [_dk(x) for x in (ab, ae, bb, be)]
                    if None in v:
                        ust = yakin = i == j
                    else:
                        ust, yakin = v[0] < v[3] and v[2] < v[1], v[0] < v[3] + gecis and v[2] < v[1] + gecis
                    if yakin:
                        ogr.setdefault(a["id"] * 100 + i, []).append(b["id"] * 100 + j)
                    if ust:
                        oda.setdefault(a["id"] * 100 + i, []).append(b["id"] * 100 + j)
    return {k_: tuple(v) for k_, v in ogr.items()}, {k_: tuple(v) for k_, v in oda.items()}


def _ortam(con, sube_id):
    cz = zil_cizelgeleri(con, sube_id)
    ko0, ks0, mo, ms = _kapalilar(con, sube_id)
    szil = sinif_zilleri(con, sube_id)
    cak_ogr, cak_oda = zil_cakismalari(cz) if len(cz) > 1 else ({}, {})
    ko = set(ko0)
    for t, g, i in ko0:
        ko.update((t, g, i2) for i2 in cak_oda.get(i, ()))
    return {"G": gun_sayisi(con, sube_id), "Sz": {c["id"]: len(c["saatler"]) for c in cz}, "ko": ko, "ko_kesin": set(ko0),
            "ks": {(c, g, szil.get(c, 0) * 100 + i) for c, g, i in ks0}, "mo": mo, "ms": ms, "cak_ogr": cak_ogr, "cak_oda": cak_oda,
            "szil": szil, "S": max(len(c["saatler"]) for c in cz), "cizelge_adi": {c["id"]: c["ad"] for c in cz}}


def kisa_ad(ad):
    p = str(ad or "").split()
    return ad if len(p) < 2 else "".join(x[0] + "." for x in p[:-1]) + p[-1]


SINIF_CINSIYET = {"K": "Kız", "E": "Erkek"}
OGRETMEN_CINSIYET = {"K": "Hanım", "E": "Bey"}
_CINSIYET_SOZLUK = {"k": "K", "kiz": "K", "kız": "K", "hanim": "K", "hanım": "K", "kadin": "K", "kadın": "K", "bayan": "K", "f": "K",
                    "e": "E", "erkek": "E", "bey": "E", "m": "E", "": None, "karma": None, "-": None, "–": None}


def cinsiyet_oku(v):
    m = "" if v is None or (not isinstance(v, str) and pd.isna(v)) else str(v).strip().replace("İ", "i").replace("I", "ı").lower()
    if m not in _CINSIYET_SOZLUK:
        raise Hata(f"“{v}” anlaşılmadı: sınıf için Kız / Erkek (boş = karma), öğretmen için Hanım / Bey yazın.")
    return _CINSIYET_SOZLUK[m]


def cinsiyet_uyarilari(con, sube_id, at=None):
    at = atamalar(con, sube_id) if at is None else at
    sc = {int(r[0]): r[1] for r in con.execute("SELECT id, cinsiyet FROM eg_siniflar WHERE sube_id = ? AND cinsiyet IN ('K', 'E')", [sube_id])}
    oc = {int(r[0]): r[1] for r in con.execute("SELECT id, cinsiyet FROM eg_ogretmenler WHERE sube_id = ? AND cinsiyet IN ('K', 'E')", [sube_id])}
    if not sc or not oc or at.empty:
        return []
    sonuc = []
    for (oid, ad), p in at.groupby(["ogretmen_id", "ogretmen"], sort=True):
        if int(oid) not in oc:
            continue
        ters = p[[int(x) in sc and sc[int(x)] != oc[int(oid)] for x in p["sinif_id"]]]
        if not ters.empty:
            dersler = sorted({f"{r.sinif} {r.ders}" for r in ters.itertuples()})
            sonuc.append(f"{ad} ({OGRETMEN_CINSIYET[oc[int(oid)]]}): {'kız' if oc[int(oid)] == 'E' else 'erkek'} şubesinde dersi var – "
                         + ", ".join(dersler[:8]) + (f" ve {len(dersler) - 8} ders daha" if len(dersler) > 8 else "")
                         + ". (Kız şubesine Hanım, erkek şubesine Bey öğretmen kuralı; uyarıdır, planlamayı engellemez.)")
    return sonuc


def liste(con, sube_id, tur, hepsi=False):
    return pd.read_sql_query(f"SELECT * FROM {TABLOLAR[tur]} WHERE sube_id = ?{'' if hepsi else ' AND aktif = 1'} ORDER BY ad", con, params=[sube_id])


def _kullaniliyor(con, tur, kid):
    sutun = {"ogretmen": "ogretmen_id", "ders": "ders_id", "sinif": "sinif_id", "derslik": "derslik_id"}[tur]
    return bool(con.execute(f"SELECT 1 FROM eg_atamalar WHERE {sutun} = ? AND aktif = 1 LIMIT 1", [kid]).fetchone()
                or con.execute(f"SELECT 1 FROM eg_kartlar WHERE {sutun} = ? LIMIT 1", [kid]).fetchone())


def maas_gecmisi(con, sube_id):
    sonuc = {}
    for r in con.execute("SELECT g.ogretmen_id, g.gecerli, g.maas_saat FROM eg_maas_gecmis g JOIN eg_ogretmenler o ON o.id = g.ogretmen_id "
                         "WHERE o.sube_id = ? ORDER BY g.ogretmen_id, g.gecerli", [sube_id]):
        sonuc.setdefault(r[0], []).append((r[1], int(r[2])))
    return sonuc


def hafta_maasi(gecmis, guncel, pazartesi):
    deger = int(guncel or 0)
    for gecerli, saat in gecmis or ():
        if gecerli <= pazartesi:
            deger = saat
    return deger


class KayitSonucu(tuple):
    notlar = ()


def _gun_ay(t):
    return f"{t[8:10]}.{t[5:7]}"


def _maas_degistir(con, k, ogretmen_id, eski, yeni, gecerli):
    if not con.execute("SELECT 1 FROM eg_maas_gecmis WHERE ogretmen_id = ? LIMIT 1", [ogretmen_id]).fetchone():
        con.execute("INSERT INTO eg_maas_gecmis (ogretmen_id, gecerli, maas_saat, kullanici, zaman) VALUES (?, '', ?, ?, ?)",
                    [ogretmen_id, int(eski or 0), k["ad"], kv.simdi()])
    sonraki = con.execute("SELECT gecerli, maas_saat FROM eg_maas_gecmis WHERE ogretmen_id = ? AND gecerli > ? ORDER BY gecerli LIMIT 1",
                          [ogretmen_id, gecerli]).fetchone()
    con.execute("DELETE FROM eg_maas_gecmis WHERE ogretmen_id = ? AND gecerli = ?", [ogretmen_id, gecerli])
    con.execute("INSERT INTO eg_maas_gecmis (ogretmen_id, gecerli, maas_saat, kullanici, zaman) VALUES (?, ?, ?, ?, ?)",
                [ogretmen_id, gecerli, int(yeni or 0), k["ad"], kv.simdi()])
    son = con.execute("SELECT maas_saat FROM eg_maas_gecmis WHERE ogretmen_id = ? ORDER BY gecerli DESC LIMIT 1", [ogretmen_id]).fetchone()[0]
    not_ = None
    if sonraki:
        bitis = (date.fromisoformat(sonraki["gecerli"]) - timedelta(days=1)).isoformat()
        not_ = (f"{_gun_ay(gecerli)} – {_gun_ay(bitis)} arası {int(yeni or 0)} saat oldu; {_gun_ay(sonraki['gecerli'])} tarihinden itibaren "
                f"geçerli {sonraki['maas_saat']} saat değişmedi (onu kaldırmak için o değişikliği ayrıca düzeltin).")
    kv.gunluk(con, k["ad"], "Maaş karşılığı saat değişti", f"öğretmen #{ogretmen_id}", f"{eski} saat",
              f"{yeni} saat ({gecerli} tarihinden itibaren" + (f", {sonraki['gecerli']} tarihine kadar)" if sonraki else ")"))
    return son, not_


def toplu_kaydet(con, k, sube_id, tur, satirlar, maas_gecerli=None):
    _sube_denetle(con, k, sube_id)
    tablo = TABLOLAR[tur]
    mevcut = {r["id"]: r for r in con.execute(f"SELECT * FROM {tablo} WHERE sube_id = ? AND aktif = 1", [sube_id])}
    ucret_yetki = kv.izin(k, "egitim_ucret")
    gorulen, adlar, ekle, guncelle = set(), set(), [], []
    for i, s in enumerate(satirlar, 1):
        ad = _temiz(s.get("ad"))
        if not ad:
            if any(str(v or "").strip() for a, v in s.items() if a not in ("id", "tur", "maas_saat", "ucretli_saat", "ek_ders_ucret")):
                raise Hata(f"{i}. satırda ad boş.")
            continue
        if ad.casefold() in adlar:
            raise Hata(f"“{ad}” iki kez yazılmış.")
        adlar.add(ad.casefold())
        kid = _sayi(s.get("id"), None, "Kayıt no", 1, 10 ** 9)
        if kid is not None and kid not in mevcut:
            raise Hata(f"{i}. satırdaki kayıt bulunamadı; sayfayı yenileyin.")
        if tur == "ogretmen":
            t = s.get("tur") if s.get("tur") in OGRETMEN_TURLERI else "kadrolu"
            maas = _sayi(s.get("maas_saat"), 0 if t == "ucretli" else 20, "Maaş karşılığı saat", 0, 40)
            ucretli = _sayi(s.get("ucretli_saat"), 20, "Ücretli ders saati", 0, 40)
            if kid in mevcut and not (ucret_yetki or kv.izin(k, "yonetim")) and (maas, ucretli, t) != (mevcut[kid]["maas_saat"], mevcut[kid]["ucretli_saat"], mevcut[kid]["tur"]):
                raise kv.Yetkisiz(f"“{ad}”: kayıtlı öğretmenin anlaşma saatlerini ve türünü (ek ders ödemesini belirler) Muhasebe ya da Yönetici değiştirir.")
            ucret = mevcut[kid]["ek_ders_ucret"] if kid in mevcut else 0
            if ucret_yetki and s.get("ek_ders_ucret") is not None and str(s.get("ek_ders_ucret")).strip() != "":
                ucret = kv.kurus(s.get("ek_ders_ucret"))
                if ucret < 0:
                    raise Hata("Ek ders ücreti eksi olamaz.")
            giris = _tarih(s["giris"]) if s.get("giris") not in (None, "") and not pd.isna(s.get("giris")) else None
            cikis = _tarih(s["cikis"]) if s.get("cikis") not in (None, "") and not pd.isna(s.get("cikis")) else None
            if giris and cikis and cikis < giris:
                raise Hata(f"“{ad}”: çıkış tarihi girişten önce olamaz.")
            d = {"ad": ad, "kisa": _temiz(s.get("kisa"), 14) or kisa_ad(ad)[:14], "brans": _temiz(s.get("brans"), 40),
                 "gorev": _temiz(s.get("gorev"), 40), "tur": t, "maas_saat": maas, "ucretli_saat": ucretli, "ek_ders_ucret": ucret,
                 "giris": giris, "cikis": cikis}
        elif tur == "ders":
            d = {"ad": ad, "kisa": _temiz(s.get("kisa"), 8) or ad[:4].upper(), "brans": _temiz(s.get("brans"), 40)}
        elif tur == "sinif":
            d = {"ad": ad, "kademe": _temiz(s.get("kademe"), 30)}
        else:
            d = {"ad": ad}
        if tur in ("ogretmen", "sinif") and "cinsiyet" in s:
            d["cinsiyet"] = cinsiyet_oku(s["cinsiyet"])
        if kid is None:
            ekle.append(d)
        else:
            gorulen.add(kid)
            if any((mevcut[kid][a] if mevcut[kid][a] is not None else None) != v for a, v in d.items()):
                guncelle.append((kid, d))
    silinecek = [i for i in mevcut if i not in gorulen]
    for kid in silinecek:
        if _kullaniliyor(con, tur, kid):
            raise Hata(f"“{mevcut[kid]['ad']}” bir derse atanmış ya da bir programda yer alıyor; silinemez. Önce ders atamalarından çıkarın "
                       "(öğretmen ayrıldıysa çıkış tarihini yazın).")
    for kid in silinecek:
        if tur in ("ogretmen", "sinif"):
            con.execute("DELETE FROM eg_kapali WHERE sube_id = ? AND tur = ? AND hedef_id = ?", [sube_id, tur, kid])
        con.execute(f"UPDATE {tablo} SET aktif = 0 WHERE id = ?", [kid])
    if tur == "ogretmen":
        yeniden = {d["ad"]: r for d in ekle if (r := con.execute(
            "SELECT id, maas_saat FROM eg_ogretmenler WHERE sube_id = ? AND ad = ? COLLATE NOCASE AND aktif = 0", [sube_id, d["ad"]]).fetchone())}
        bugunku, notlar = {}, []
        maas_degisen = [(kid, mevcut[kid]["maas_saat"], d["maas_saat"]) for kid, d in guncelle if mevcut[kid]["maas_saat"] != d["maas_saat"]] \
            + [(yeniden[d["ad"]]["id"], yeniden[d["ad"]]["maas_saat"], d["maas_saat"]) for d in ekle
               if d["ad"] in yeniden and yeniden[d["ad"]]["maas_saat"] != d["maas_saat"]]
        if maas_degisen:
            gecerli = _tarih(maas_gecerli or date.today())
            _kesin_denetle(con, sube_id, gecerli, "9999-12-31")
            _gecmis_denetle(k, gecerli, "Maaş karşılığı saatin geçerlilik tarihi")
            for kid, eski_saat, yeni_saat in maas_degisen:
                son, not_ = _maas_degistir(con, k, kid, eski_saat, yeni_saat, gecerli)
                bugunku[kid] = son
                if not_:
                    ad = next((d["ad"] for i, d in guncelle if i == kid), None) or next((d["ad"] for d in ekle if d["ad"] in yeniden
                                                                                         and yeniden[d["ad"]]["id"] == kid), "")
                    notlar.append(f"{ad}: {not_}" if ad else not_)
    for kid, d in guncelle:
        con.execute(f"UPDATE {tablo} SET {', '.join(a + ' = ?' for a in d)} WHERE id = ?", [*d.values(), kid])
    for d in ekle:
        eski = con.execute(f"SELECT id FROM {tablo} WHERE sube_id = ? AND ad = ? COLLATE NOCASE AND aktif = 0", [sube_id, d["ad"]]).fetchone()
        if eski:
            con.execute(f"UPDATE {tablo} SET aktif = 1, {', '.join(a + ' = ?' for a in d)} WHERE id = ?", [*d.values(), eski[0]])
        else:
            ek = {"sube_id": sube_id, **d, **({"zaman": kv.simdi()} if tur == "ogretmen" else {})}
            con.execute(f"INSERT INTO {tablo} ({', '.join(ek)}) VALUES ({', '.join('?' for _ in ek)})", list(ek.values()))
    if tur == "ogretmen":
        for kid, son in bugunku.items():
            con.execute("UPDATE eg_ogretmenler SET maas_saat = ? WHERE id = ?", [son, kid])
    if ekle or guncelle or silinecek:
        kv.gunluk(con, k["ad"], "Eğitim tanımları değişti", f"şube #{sube_id} · {tur}", None,
                  f"{len(ekle)} eklendi, {len(guncelle)} değişti, {len(silinecek)} silindi")
    con.commit()
    sonuc = KayitSonucu((len(ekle), len(guncelle), len(silinecek)))
    sonuc.notlar = tuple(notlar) if tur == "ogretmen" else ()
    return sonuc


def ogretmen_anonimlestir(con, k, sube_id, ogretmen_id):
    kv.izin_iste(k, "yonetim_yaz"); kv.modul_gerekli(2)
    o = con.execute("SELECT * FROM eg_ogretmenler WHERE id = ? AND sube_id = ?", [ogretmen_id, sube_id]).fetchone()
    if not o:
        raise Hata("Öğretmen bulunamadı.")
    if not o["cikis"] or o["cikis"] >= date.today().isoformat():
        raise Hata("Yalnız çıkış tarihi geçmiş öğretmenin adı silinir. Önce çıkış tarihini yazın.")
    yil = kv.ayar_sayi(con, "ogretmen_saklama_yil", 10)
    c_ = date.fromisoformat(str(o["cikis"])[:10])
    son = date(c_.year + int(yil), c_.month, min(c_.day, 28))
    if yil > 0 and date.today() < son:
        raise Hata(f"Saklama süresi dolmadı: öğretmenin adı en erken {son.strftime('%d.%m.%Y')} tarihinde silinebilir "
                   f"(çıkıştan {yil:g} yıl sonra; Kayıt ayarları › Parametreler).")
    if con.execute("SELECT 1 FROM eg_atamalar WHERE ogretmen_id = ? AND aktif = 1", [ogretmen_id]).fetchone():
        raise Hata("Öğretmenin ders ataması duruyor; önce derslerini başka öğretmene verin.")
    ad = f"Ayrılan öğretmen #{ogretmen_id}"
    con.execute("UPDATE eg_ogretmenler SET ad = ?, kisa = ?, aktif = 0 WHERE id = ?", [ad, f"#{ogretmen_id}", ogretmen_id])
    con.execute("UPDATE eg_ek_saat SET aciklama = NULL WHERE ogretmen_id = ?", [ogretmen_id])
    for r in con.execute("SELECT ay, veri FROM eg_puantaj_kesin WHERE sube_id = ?", [sube_id]).fetchall():
        p, degisti = json.loads(r["veri"]), False
        for satir in p.get("satirlar", []):
            if satir.get("id") == ogretmen_id and satir.get("ad") != ad:
                satir["ad"], degisti = ad, True
        if degisti:
            con.execute("UPDATE eg_puantaj_kesin SET veri = ? WHERE sube_id = ? AND ay = ?", [json.dumps(p, ensure_ascii=False, default=str), sube_id, r["ay"]])
    for r in con.execute("SELECT id, veri FROM eg_puantaj_kesin_eski WHERE sube_id = ?", [sube_id]).fetchall():
        p, degisti = json.loads(r["veri"]), False
        for satir in p.get("satirlar", []):
            if satir.get("id") == ogretmen_id and satir.get("ad") != ad:
                satir["ad"], degisti = ad, True
        if degisti:
            con.execute("UPDATE eg_puantaj_kesin_eski SET veri = ? WHERE id = ?", [json.dumps(p, ensure_ascii=False, default=str), r["id"]])
    kv.gunluk(con, k["ad"], "Öğretmen kaydı anonimleştirildi", f"öğretmen #{ogretmen_id}")
    con.commit()


def calisan_aydinlatma_bloklari(con, sube_id):
    r = con.execute("SELECT si.ad AS sirket, COALESCE(su.okul_adi, su.ad) AS okul FROM subeler su JOIN sirketler si ON si.id = su.sirket_id WHERE su.id = ?", [sube_id]).fetchone()
    iletisim = " ".join(x for x in (kv.ayar(con, "kvkk_eposta"), kv.ayar(con, "kvkk_adres")) if x) or "[başvuru adresi – Kayıt ayarları › Kişisel veriler]"
    return [("h", "ÇALIŞAN AYDINLATMA METNİ"), ("h2", "Ders programı, ikame ve puantaj"),
            ("p", f"{r['sirket']} ({r['okul']}), veri sorumlusu olarak; adınızı soyadınızı, branşınızı, görevinizi, haftalık ders saatlerinizi, ders "
                  "programınızı, derse gelmediğiniz günleri ve yokluğun türünü (raporlu, izinli, görevli; teşhis ya da rapor içeriği kaydedilmez), "
                  "yerinize ya da başkasının yerine girdiğiniz dersleri ve ek ders saatlerinizi; ders programının hazırlanması, boş dersin doldurulması, "
                  "puantajın ve ek ders ücretinin hesaplanması amacıyla işler.", {}),
            ("p", "Bu verilere yalnız okul yönetimi ve muhasebe erişir. Günlük ikame çizelgesinde ve imzaya sunulan puantajda yokluğun nedeni yazılmaz. "
                  "Veriler mali müşavire ve yasal olarak yetkili kurumlara aktarılabilir.", {}),
            ("p", "Saklama süresi: [hukukçu belirleyecek]. Hukuki dayanak: [hukukçu belirleyecek].", {}),
            ("p", f"6698 sayılı Kanun'un 11. maddesindeki haklarınız için başvuru: {iletisim}", {}),
            ("p", "Okudum, bir nüshasını aldım.", {}),
            ("imza", "Tarih: … / … / ……\nAdı-Soyadı:\nİmza:", "")]


AKTARIM = {
    "ogretmen": (["Ad Soyad", "Branş", "Görev", "Tür", "Maaş karşılığı saat", "Ücretli ders saati", "Ek ders saat ücreti (TL)", "Giriş", "Çıkış",
                  "Hanım / Bey"], ["Ad Soyad"],
                 [["Deniz Örnek", "Sınıf Öğretmenliği", "Sınıf Öğretmeni", "Kadrolu", 20, 20, "400,00", "01.09.2026", "", "Hanım"],
                  ["Ege Örnek", "Beden Eğitimi", "Beden Eğitimi Öğretmeni", "Ders ücretli", 0, 20, "450,00", "", "", ""]]),
    "ders": (["Ders", "Kısaltma", "Branş"], ["Ders"], [["Türkçe", "TRK", "Sınıf Öğretmenliği"], ["İngilizce", "İNG", "İngilizce"]]),
    "sinif": (["Sınıf / şube", "Kademe", "Öğrenciler"], ["Sınıf / şube"], [["1-A", "İlkokul", ""], ["5-B", "Ortaokul", "Erkek"]]),
    "derslik": (["Derslik"], ["Derslik"], [["Spor Salonu"], ["Fen Laboratuvarı"]]),
}
ATAMA_SUTUNLARI = ["Sınıf", "Ders", "Öğretmen", "Haftalık saat", "Blok", "Grup", "Derslik"]
ATAMA_ORNEKLERI = [["1-A", "Türkçe", "Deniz Örnek", 10, "2+2+2+2+2", "", ""], ["1-A", "Beden Eğitimi", "Ege Örnek", 2, "2", "", "Spor Salonu"]]


def tanim_ice_aktar(con, k, sube_id, tur, df):
    import dosya_aktar as da
    _sube_denetle(con, k, sube_id)
    ad_sutunu = AKTARIM[tur][0][0]
    satirlar = liste(con, sube_id, tur).to_dict("records")
    for s in satirlar:
        for a, v in list(s.items()):
            if v is not None and not isinstance(v, str) and pd.isna(v):
                s[a] = None
        if tur == "ogretmen":
            s["ek_ders_ucret"] = (s.get("ek_ders_ucret") or 0) / 100
    yer = {s["ad"].casefold(): s for s in satirlar}
    ters_tur = {da.anahtar(v): t for t, v in OGRETMEN_TURLERI.items()} | {"ucretli": "ucretli", "dersucretli": "ucretli", "kadrolu": "kadrolu"}
    eklenen = degisen = 0
    for n, r in enumerate(df.to_dict("records"), 2):
        ad = da.metin(r.get(ad_sutunu))
        if not ad:
            raise Hata(f"{n}. satırda “{ad_sutunu}” boş.")
        yeni = {}
        if tur == "ogretmen":
            for sutun, alan in (("Branş", "brans"), ("Görev", "gorev")):
                if not da.bos(r.get(sutun)):
                    yeni[alan] = da.metin(r[sutun])
            if not da.bos(r.get("Tür")):
                t = ters_tur.get(da.anahtar(r["Tür"]))
                if not t:
                    raise Hata(f"{n}. satırda tür “Kadrolu” ya da “Ders ücretli” olmalı: {r['Tür']}")
                yeni["tur"] = t
            for sutun, alan in (("Maaş karşılığı saat", "maas_saat"), ("Ücretli ders saati", "ucretli_saat")):
                if not da.bos(r.get(sutun)):
                    yeni[alan] = da.sayi(r[sutun], sutun, tam=True)
            if not da.bos(r.get("Ek ders saat ücreti (TL)")) and kv.izin(k, "egitim_ucret"):
                try:
                    yeni["ek_ders_ucret"] = kv.kurus(r["Ek ders saat ücreti (TL)"]) / 100
                except ValueError:
                    raise Hata(f"{n}. satırda ek ders saat ücreti okunamadı: {r['Ek ders saat ücreti (TL)']}")
            for sutun, alan in (("Giriş", "giris"), ("Çıkış", "cikis")):
                if not da.bos(r.get(sutun)):
                    yeni[alan] = da.tarih(r[sutun], sutun)
            if not da.bos(r.get("Hanım / Bey")):
                yeni["cinsiyet"] = cinsiyet_oku(r["Hanım / Bey"])
        elif tur == "ders":
            for sutun, alan in (("Kısaltma", "kisa"), ("Branş", "brans")):
                if not da.bos(r.get(sutun)):
                    yeni[alan] = da.metin(r[sutun])
        elif tur == "sinif":
            if not da.bos(r.get("Kademe")):
                yeni["kademe"] = da.metin(r["Kademe"])
            if not da.bos(r.get("Öğrenciler")):
                yeni["cinsiyet"] = cinsiyet_oku(r["Öğrenciler"])
        mevcut = yer.get(ad.casefold())
        if mevcut:
            if any(mevcut.get(a) != v for a, v in yeni.items()):
                mevcut.update(yeni); degisen += 1
        else:
            s = {"id": None, "ad": ad, **({"tur": "kadrolu"} if tur == "ogretmen" else {}), **yeni}
            if tur == "ogretmen" and "maas_saat" not in s and s["tur"] == "ucretli":
                s["maas_saat"] = 0
            satirlar.append(s); yer[ad.casefold()] = s; eklenen += 1
    toplu_kaydet(con, k, sube_id, tur, satirlar)
    return f"İçe aktarıldı: {eklenen} kayıt eklendi, {degisen} kayıt güncellendi."


def atama_ice_aktar(con, k, sube_id, df):
    import dosya_aktar as da
    _sube_denetle(con, k, sube_id)
    ad_id = {t: {da.anahtar(r["ad"]): int(r["id"]) for r in liste(con, sube_id, t).to_dict("records")} for t in ("sinif", "ders", "ogretmen", "derslik")}
    var = {(r["ders_id"], r["ogretmen_id"], r["sinif_id"]) for r in con.execute("SELECT ders_id, ogretmen_id, sinif_id FROM eg_atamalar WHERE sube_id = ? AND aktif = 1", [sube_id])}
    S = saat_sayisi(con, sube_id)
    hazir, atlanan = [], 0
    for n, r in enumerate(df.to_dict("records"), 2):
        idler = {}
        for sutun, t in (("Sınıf", "sinif"), ("Ders", "ders"), ("Öğretmen", "ogretmen")):
            ad = da.metin(r.get(sutun))
            if not ad:
                raise Hata(f"{n}. satırda “{sutun}” boş.")
            if da.anahtar(ad) not in ad_id[t]:
                raise Hata(f"{n}. satır: “{ad}” Tanımlar'da yok ({sutun}). Önce tanımlayın ya da adı tanımdakiyle aynı yazın.")
            idler[t] = ad_id[t][da.anahtar(ad)]
        saat = da.sayi(r.get("Haftalık saat"), "Haftalık saat", tam=True)
        if not saat or not 1 <= saat <= 40:
            raise Hata(f"{n}. satırda haftalık saat 1–40 arasında olmalı.")
        blok = "+".join(map(str, blok_coz(da.metin(r.get("Blok")) or blok_onerileri(saat)[0], saat)))
        if max(map(int, blok.split("+"))) > S:
            raise Hata(f"{n}. satırda bir blok günlük ders saati sayısından ({S}) uzun.")
        derslik = da.metin(r.get("Derslik"))
        if derslik and da.anahtar(derslik) not in ad_id["derslik"]:
            raise Hata(f"{n}. satır: “{derslik}” dersliği Tanımlar'da yok.")
        anahtar_ = (idler["ders"], idler["ogretmen"], idler["sinif"])
        if anahtar_ in var:
            atlanan += 1
            continue
        var.add(anahtar_)
        hazir.append((idler, saat, blok, da.metin(r.get("Grup")) or None, ad_id["derslik"].get(da.anahtar(derslik)) if derslik else None))
    for idler, saat, blok, grup, derslik_id in hazir:
        atama_ekle(con, k, sube_id, idler["ders"], idler["ogretmen"], [idler["sinif"]], saat, blok, grup, derslik_id)
    return f"İçe aktarıldı: {len(hazir)} atama eklendi" + (f", {atlanan} satır zaten vardı (atlandı)." if atlanan else ".")


ASC_ATLAMA = {"sinifsiz": "sınıfı yok, yerleşmemiş (nöbet, toplantı vb.)", "ogretmensiz": "öğretmeni yok",
              "kismi": "birkaç sınıfın ortak dersi – sınıflarının hepsi seçilmeli", "birlesik": "birleştirilmiş sınıf dersi (sınıf sayısı öğretmenden çok)",
              "uzun": "haftalık saati 40'ı aşıyor", "okunamadi": "kayıt okunamadı"}


def _asc_anahtar(ad):
    return " ".join(str(ad or "").replace("İ", "i").replace("I", "ı").lower().split())


def asc_plan(veri, secili=None):
    dersli = sorted({c for a in veri["atamalar"] for c in a["siniflar"] if a["adet"]})
    secili = set(dersli if secili is None else secili)
    kart = {}
    for k_ in veri["kartlar"]:
        kart.setdefault(k_["atama"], []).append(k_)
    birlesik, atlanan, kapali = {}, [], set()
    for z, a in enumerate(veri["atamalar"]):
        if not a["adet"] and z not in kart:
            continue
        sn = a["siniflar"]
        if sn and not set(sn) & secili:
            continue
        if not sn and not a["okunamadi"] and a["ogretmenler"] and kart.get(z):
            kapali |= {(t, k_["gun"], k_["saat_no"] + i) for k_ in kart[z] for i in range(a["sure"]) for t in a["ogretmenler"]}
            continue
        neden = ("okunamadi" if a["okunamadi"] else "sinifsiz" if not sn else "ogretmensiz" if not a["ogretmenler"]
                 else "kismi" if not set(sn) <= secili else "birlesik" if len(sn) > len(a["ogretmenler"]) else None)
        if neden:
            atlanan.append((neden, veri["dersler"][a["ders"]]["ad"] if a["ders"] is not None else "?",
                            ", ".join(veri["siniflar"][c]["ad"] for c in sn), a["adet"] * a["sure"]))
            continue
        b = birlesik.setdefault((a["ders"], tuple(a["ogretmenler"]), tuple(sn)),
                                {"ders": a["ders"], "ogretmenler": list(a["ogretmenler"]), "siniflar": list(sn), "bloklar": [], "kartlar": []})
        b["bloklar"] += [a["sure"]] * a["adet"]
        b["kartlar"] += [(a["sure"], k_["gun"], k_["saat_no"], tuple(k_["derslikler"])) for k_ in kart.get(z, [])]
    sonuc = []
    for b in birlesik.values():
        b["bloklar"].sort(reverse=True)
        if sum(b["bloklar"]) > 40:
            atlanan.append(("uzun", veri["dersler"][b["ders"]]["ad"], ", ".join(veri["siniflar"][c]["ad"] for c in b["siniflar"]), sum(b["bloklar"])))
        else:
            sonuc.append(b)
    alinan = {t for b in sonuc for t in b["ogretmenler"]}
    return {"secili": sorted(secili), "dersli": dersli, "birlesik": sonuc, "atlanan": atlanan,
            "kapali": {x for x in kapali if x[0] in alinan}}


def asc_ice_aktar(con, k, sube_id, veri, secili=None, program_adi=None):
    _sube_denetle(con, k, sube_id)
    program_adi = _temiz(program_adi, 60)
    if not program_adi:
        raise Hata("Programa bir ad verin (örn. 2026–27 aSc programı).")
    plan = asc_plan(veri, secili)
    if not plan["birlesik"]:
        raise Hata("Seçilen sınıflar için dosyada içeri alınabilecek ders yok.")
    saat_no = sorted({no for no, _, _ in veri["saatler"]} | {s + i for b in plan["birlesik"] for u, _, s, _ in b["kartlar"] for i in range(u)}
                     | {s for _, _, s in plan["kapali"]})
    sira = {no: i for i, no in enumerate(saat_no)}
    gun_gerek = max((g for b in plan["birlesik"] for _, g, _, _ in b["kartlar"]), default=0) + 1
    zil_tanimli = con.execute("SELECT 1 FROM eg_zil WHERE sube_id = ? LIMIT 1", [sube_id]).fetchone()
    sinif_secili = sorted({c for b in plan["birlesik"] for c in b["siniflar"]})
    asc_zil = {c: int(veri["siniflar"][c].get("zil") or 0) for c in sinif_secili}

    def saatleri(z):
        zaman = {no: (b_, s_) for no, b_, s_ in ((veri.get("ziller") or {}).get(z) if z is not None else None) or veri["saatler"]}
        if all(no in zaman for no in saat_no) and all(zaman[a][1] <= zaman[b][0] for a, b in zip(saat_no, saat_no[1:])):
            return [zaman[no] for no in saat_no]
        return None
    kullanim = {}
    for c in sinif_secili:
        kullanim[asc_zil[c]] = kullanim.get(asc_zil[c], 0) + 1
    asc_saat = {z: saatleri(z) or saatleri(None) for z in sorted(kullanim, key=lambda z: (-kullanim[z], z))}
    tanimli = zil_cizelgeleri(con, sube_id)
    hedef, zil_yaz, yeni_cizelge = {}, None, []
    for z, st_ in asc_saat.items():
        es = next((c["id"] for c in tanimli if st_ and c["saatler"][:len(st_)] == st_ and (c["id"] or zil_tanimli)), None)
        if st_ is None or (zil_yaz is not None and st_ == zil_yaz):
            hedef[z] = 0
        elif not zil_tanimli and zil_yaz is None:
            hedef[z], zil_yaz = 0, st_
        elif es is not None:
            hedef[z] = es
        else:
            hedef[z] = None
            yeni_cizelge.append(z)
    G = max(gun_sayisi(con, sube_id), gun_gerek) if zil_yaz else gun_sayisi(con, sube_id)
    S = saat_sayisi(con, sube_id, 0) if 0 in hedef.values() and not zil_yaz else 14
    if gun_gerek > G or len(saat_no) > S or len(saat_no) > 14:
        raise Hata(f"aSc programı haftada {gun_gerek} gün ve günde {len(saat_no)} ders saati kullanıyor; bu şubede {G} gün × {S} ders saati tanımlı. "
                   "Önce Tanımlar › Zil saatleri'nde gün ve ders saati sayısını aSc'dekiyle aynı yapın.")
    kullanilan = {"ders": sorted({b["ders"] for b in plan["birlesik"]}), "ogretmen": sorted({t for b in plan["birlesik"] for t in b["ogretmenler"]}),
                  "sinif": sorted({c for b in plan["birlesik"] for c in b["siniflar"]}), "derslik": set()}
    for b in plan["birlesik"]:
        odalar = {o for _, _, _, o in b["kartlar"]}
        b["derslik"] = next(iter(odalar))[0] if len(b["kartlar"]) == len(b["bloklar"]) and len(odalar) == 1 and len(next(iter(odalar))) == 1 else None
        if b["derslik"] is not None:
            kullanilan["derslik"].add(b["derslik"])
    kullanilan["derslik"] = sorted(kullanilan["derslik"])
    kaynak = {"ders": veri["dersler"], "ogretmen": veri["ogretmenler"], "sinif": veri["siniflar"], "derslik": veri["derslikler"]}
    tur_adi = {"ders": "Ders", "ogretmen": "Öğretmen", "sinif": "Sınıf", "derslik": "Derslik"}
    ad = {}
    for tur, idler in kullanilan.items():
        gorulen = set()
        for i in idler:
            try:
                a = _temiz(kaynak[tur][i]["ad"] or kaynak[tur][i]["kisa"])
            except Hata as e:
                raise Hata(f"aSc dosyasındaki {tur_adi[tur].lower()} adı alınamadı ({i + 1}. kayıt): {e}")
            if not a:
                raise Hata(f"aSc dosyasında adı boş bir {tur_adi[tur].lower()} var ({i + 1}. kayıt); aSc'de adını yazıp yeniden deneyin.")
            if _asc_anahtar(a) in gorulen:
                raise Hata(f"aSc dosyasında “{a}” adı iki ayrı kayıtta geçiyor ({tur_adi[tur]}); aSc'de adları ayırıp yeniden deneyin.")
            gorulen.add(_asc_anahtar(a))
            ad[(tur, i)] = a
    mevcut = {tur: {_asc_anahtar(r["ad"]): r for r in con.execute(f"SELECT * FROM {TABLOLAR[tur]} WHERE sube_id = ? ORDER BY aktif", [sube_id])} for tur in TABLOLAR}
    dolu = [ad[("sinif", c)] for c in kullanilan["sinif"]
            if (m := mevcut["sinif"].get(_asc_anahtar(ad[("sinif", c)]))) and m["aktif"]
            and con.execute("SELECT 1 FROM eg_atamalar WHERE sube_id = ? AND sinif_id = ? AND aktif = 1 LIMIT 1", [sube_id, m["id"]]).fetchone()]
    if dolu:
        raise Hata(f"Bu sınıfların ders atamaları zaten var: {', '.join(dolu[:8])}{' …' if len(dolu) > 8 else ''}. Üzerine yazılmaz; "
                   "bu sınıfları seçimden çıkarın ya da önce “Ders atamaları” sekmesinden atamalarını silin.")
    if zil_yaz:
        con.executemany("INSERT INTO eg_zil (sube_id, saat, baslangic, bitis) VALUES (?, ?, ?, ?)", [(sube_id, i, b_, s_) for i, (b_, s_) in enumerate(zil_yaz)])
        con.execute("INSERT INTO ayar (anahtar, deger) VALUES (?, ?) ON CONFLICT(anahtar) DO UPDATE SET deger = excluded.deger", [f"eg_gun|{sube_id}", str(G)])
    kimlik, eklenen = {}, {tur: 0 for tur in TABLOLAR}
    for (tur, i), a in ad.items():
        m = mevcut[tur].get(_asc_anahtar(a))
        if m:
            if not m["aktif"]:
                con.execute(f"UPDATE {TABLOLAR[tur]} SET aktif = 1 WHERE id = ?", [m["id"]])
                eklenen[tur] += 1
            if tur == "ogretmen" and kaynak[tur][i].get("cinsiyet") and not m["cinsiyet"]:
                con.execute("UPDATE eg_ogretmenler SET cinsiyet = ? WHERE id = ?", [kaynak[tur][i]["cinsiyet"], m["id"]])
            kimlik[(tur, i)] = m["id"]
            continue
        kisa = " ".join(str(kaynak[tur][i]["kisa"] or "").split())
        kisa = "" if _ON_BIR.search(kisa) or any(c in kisa for c in "[]<>`") else kisa
        d = {"sube_id": sube_id, "ad": a}
        if tur == "ogretmen":
            d |= {"kisa": kisa[:14] or kisa_ad(a)[:14], "brans": "", "gorev": "", "zaman": kv.simdi(),
                  "cinsiyet": kaynak[tur][i].get("cinsiyet")}
        elif tur == "ders":
            d |= {"kisa": kisa[:8] or a[:4].upper(), "brans": ""}
        elif tur == "sinif":
            d |= {"kademe": ""}
        con.execute(f"INSERT INTO {TABLOLAR[tur]} ({', '.join(d)}) VALUES ({', '.join('?' for _ in d)})", list(d.values()))
        kimlik[(tur, i)] = con.execute("SELECT last_insert_rowid()").fetchone()[0]
        eklenen[tur] += 1
    adlar_ = {c["ad"].casefold() for c in tanimli}
    for z in yeni_cizelge:
        n_ = 2
        while f"aSc çizelgesi {n_}".casefold() in adlar_:
            n_ += 1
        adlar_.add(f"aSc çizelgesi {n_}".casefold())
        hedef[z] = _zil_cizelge_ekle(con, sube_id, f"aSc çizelgesi {n_}", asc_saat[z])
    _sinif_zil_yaz(con, sube_id, {kimlik[("sinif", c)]: hedef[asc_zil[c]] for c in sinif_secili})
    con.executemany("INSERT OR IGNORE INTO eg_kapali (sube_id, tur, hedef_id, gun, saat) VALUES (?, 'ogretmen', ?, ?, ?)",
                    [(sube_id, kimlik[("ogretmen", t)], g, sira[s]) for t, g, s in sorted(plan["kapali"]) if g < G])
    gruplar = {r[0] for r in con.execute("SELECT DISTINCT grup FROM eg_atamalar WHERE sube_id = ? AND grup IS NOT NULL", [sube_id])}
    sayac, atama_say, yerler = 0, 0, []
    ayni_gun = {}
    for b in plan["birlesik"]:
        for _, g, _, _ in b["kartlar"]:
            for c in b["siniflar"]:
                ayni_gun[(b["ders"], c, g)] = ayni_gun.get((b["ders"], c, g), 0) + 1
    for b in plan["birlesik"]:
        ciftler = [(t, b["siniflar"][i % len(b["siniflar"])]) for i, t in enumerate(b["ogretmenler"])]
        grup = None
        if len(ciftler) > 1:
            while True:
                sayac += 1
                grup = f"ASC{sayac}"
                if grup not in gruplar:
                    break
            gruplar.add(grup)
        cok = int(any(ayni_gun[(b["ders"], c, g)] > 1 for _, g, _, _ in b["kartlar"] for c in b["siniflar"]))
        blok = "+".join(map(str, b["bloklar"]))
        kalan = sorted(b["kartlar"], key=lambda x: (x[1], x[2]))
        yer_ = []
        for uz in b["bloklar"]:
            es = next((x for x in kalan if x[0] == uz), None)
            if es:
                kalan.remove(es)
            yer_.append((es[1], sira[es[2]]) if es else None)
        for t, c in ciftler:
            con.execute("INSERT INTO eg_atamalar (sube_id, ders_id, ogretmen_id, sinif_id, saat, blok, grup, derslik_id, gunde_cok) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                        [sube_id, kimlik[("ders", b["ders"])], kimlik[("ogretmen", t)], kimlik[("sinif", c)], sum(b["bloklar"]), blok, grup,
                         kimlik[("derslik", b["derslik"])] if b["derslik"] is not None else None, cok])
            aid = con.execute("SELECT last_insert_rowid()").fetchone()[0]
            atama_say += 1
            yerler += [(g_s[0], g_s[1], aid, i) for i, g_s in enumerate(yer_) if g_s]
    con.execute("INSERT INTO eg_programlar (sube_id, ad, durum, olusturan, zaman) VALUES (?, ?, 'taslak', ?, ?)", [sube_id, program_adi, k["ad"], kv.simdi()])
    pid = con.execute("SELECT last_insert_rowid()").fetchone()[0]
    _kartlari_esitle(con, pid)
    con.executemany("UPDATE eg_kartlar SET gun = ?, saat = ? WHERE program_id = ? AND atama_id = ? AND blok_sira = ?", [(g, s, pid, aid, i) for g, s, aid, i in yerler])
    r = con.execute("SELECT COUNT(*), SUM(gun IS NULL) FROM eg_kartlar WHERE program_id = ? AND atama_id IN (SELECT id FROM eg_atamalar WHERE sube_id = ?)",
                    [pid, sube_id]).fetchone()
    ihlal, saat_uyari = program_denetle(con, pid), program_uyarilari(con, pid)
    uyari = list(veri.get("uyari", [])) + [f"Taslakta kurala uymayan yerleşim: {m}" for m in ihlal[:8]] \
        + ([f"… ve {len(ihlal) - 8} yerleşim daha."] if len(ihlal) > 8 else []) \
        + ([f"aSc programında {len(saat_uyari)} yerde öğretmenin ayrı zil çizelgelerindeki dersleri (ya da nöbeti) gerçek saatte üst üste geliyor; "
            "yayını engellemez, “Kontrol Et”te listelenir."] if saat_uyari else [])
    kv.gunluk(con, k["ad"], "aSc ders programı içe aktarıldı", f"şube #{sube_id} · program #{pid}", None,
              f"{len(kullanilan['sinif'])} sınıf, {atama_say} atama, {len(yerler)} yerleşim, {len(plan['atlanan'])} ders atlandı")
    return {"pid": pid, "eklenen": eklenen, "atama": atama_say, "kart": int(r[0] or 0), "yerlesmeyen": int(r[1] or 0),
            "atlanan": plan["atlanan"], "uyari": uyari, "sinif": len(kullanilan["sinif"]), "kapali": len(plan["kapali"]),
            "cizelge": len(set(hedef.values()))}


def kapali_oku(con, sube_id, tur, hedef_id):
    return {(r["gun"], r["saat"]) for r in con.execute("SELECT gun, saat FROM eg_kapali WHERE sube_id = ? AND tur = ? AND hedef_id = ?",
                                                       [sube_id, tur, hedef_id])}


def kapali_yaz(con, k, sube_id, tur, hedef_id, kapali, gunluk_max=None):
    _sube_denetle(con, k, sube_id)
    if tur not in ("ogretmen", "sinif"):
        raise Hata("Kısıt türü geçersiz.")
    if not con.execute(f"SELECT 1 FROM {TABLOLAR[tur]} WHERE id = ? AND sube_id = ?", [hedef_id, sube_id]).fetchone():
        raise Hata("Kayıt bulunamadı.")
    G, S = gun_sayisi(con, sube_id), saat_sayisi(con, sube_id, sinif_zilleri(con, sube_id).get(int(hedef_id), 0) if tur == "sinif" else 0)
    kapali = {(int(g), int(s)) for g, s in kapali if 0 <= int(g) < G and 0 <= int(s) < S}
    gm = _sayi(gunluk_max, None, "Günlük en çok saat", 1, S)
    con.execute("DELETE FROM eg_kapali WHERE sube_id = ? AND tur = ? AND hedef_id = ?", [sube_id, tur, hedef_id])
    con.executemany("INSERT INTO eg_kapali (sube_id, tur, hedef_id, gun, saat) VALUES (?, ?, ?, ?, ?)", [(sube_id, tur, hedef_id, g, s) for g, s in kapali])
    con.execute(f"UPDATE {TABLOLAR[tur]} SET gunluk_max = ? WHERE id = ?", [gm, hedef_id])
    kv.gunluk(con, k["ad"], "Program kısıtı değişti", f"{tur} #{hedef_id}", None, f"{len(kapali)} kapalı saat, günlük en çok {gm or '–'}")
    con.commit()
    return kisit_ihlalleri(con, sube_id)


def zumre_listesi(con, sube_id):
    return pd.read_sql_query("SELECT id, brans, gun, saat FROM eg_zumre WHERE sube_id = ? ORDER BY brans, gun, saat", con, params=[sube_id])


def zumre_ekle(con, k, sube_id, brans, gun, saat):
    _sube_denetle(con, k, sube_id)
    brans = _temiz(brans, 40)
    if not brans:
        raise Hata("Branşı seçin.")
    if not (0 <= int(gun) < gun_sayisi(con, sube_id) and 0 <= int(saat) < saat_sayisi(con, sube_id, 0)):
        raise Hata("Gün / saat geçersiz.")
    if con.execute("SELECT 1 FROM eg_zumre WHERE sube_id = ? AND brans = ? AND gun = ? AND saat = ?", [sube_id, brans, gun, saat]).fetchone():
        raise Hata("Bu zümre saati zaten tanımlı.")
    con.execute("INSERT INTO eg_zumre (sube_id, brans, gun, saat) VALUES (?, ?, ?, ?)", [sube_id, brans, int(gun), int(saat)])
    con.commit()
    return kisit_ihlalleri(con, sube_id)


def zumre_sil(con, k, sube_id, zid):
    _sube_denetle(con, k, sube_id)
    con.execute("DELETE FROM eg_zumre WHERE id = ? AND sube_id = ?", [zid, sube_id])
    con.commit()


def _kapalilar(con, sube_id):
    ko = {(r["hedef_id"], r["gun"], r["saat"]) for r in con.execute("SELECT * FROM eg_kapali WHERE sube_id = ? AND tur = 'ogretmen'", [sube_id])}
    ks = {(r["hedef_id"], r["gun"], r["saat"]) for r in con.execute("SELECT * FROM eg_kapali WHERE sube_id = ? AND tur = 'sinif'", [sube_id])}
    for z in con.execute("SELECT * FROM eg_zumre WHERE sube_id = ?", [sube_id]).fetchall():
        for o in con.execute("SELECT id FROM eg_ogretmenler WHERE sube_id = ? AND aktif = 1 AND brans = ? COLLATE NOCASE", [sube_id, z["brans"]]):
            ko.add((o["id"], z["gun"], z["saat"]))
    mo = {r["id"]: r["gunluk_max"] for r in con.execute("SELECT id, gunluk_max FROM eg_ogretmenler WHERE sube_id = ? AND gunluk_max IS NOT NULL", [sube_id])}
    ms = {r["id"]: r["gunluk_max"] for r in con.execute("SELECT id, gunluk_max FROM eg_siniflar WHERE sube_id = ? AND gunluk_max IS NOT NULL", [sube_id])}
    return ko, ks, mo, ms


def blok_coz(blok, saat):
    try:
        p = [int(x) for x in str(blok or "").replace(" ", "").split("+") if x != ""]
    except ValueError:
        raise Hata("Blok düzenini 2+2+1 biçiminde yazın.")
    if not p or any(x < 1 for x in p):
        raise Hata("Blok düzenini 2+2+1 biçiminde yazın.")
    if sum(p) != int(saat):
        raise Hata(f"Blokların toplamı ({sum(p)}) haftalık saate ({saat}) eşit olmalı.")
    return p


def blok_onerileri(saat):
    saat = int(saat)
    return BLOK_ONERILERI.get(saat) or ["+".join(["2"] * (saat // 2) + (["1"] if saat % 2 else []))]


def grup_kodu(grup, sinif_adi):
    return f"{grup}-{''.join(c for c in str(sinif_adi).upper() if c.isalnum())}"


def atama_ekle(con, k, sube_id, ders_id, ogretmen_id, sinif_idler, saat, blok=None, grup=None, derslik_id=None):
    _sube_denetle(con, k, sube_id)
    saat = _sayi(saat, None, "Haftalık saat", 1, 40)
    if saat is None:
        raise Hata("Haftalık saati yazın.")
    blok = "+".join(map(str, blok_coz(blok or blok_onerileri(saat)[0], saat)))
    szil_ = sinif_zilleri(con, sube_id)
    if max(map(int, blok.split("+"))) > min([saat_sayisi(con, sube_id, szil_.get(int(s_), 0)) for s_ in sinif_idler] or [saat_sayisi(con, sube_id)]):
        raise Hata("Bir blok, günlük ders saati sayısından uzun olamaz.")
    for tur, kid in (("ders", ders_id), ("ogretmen", ogretmen_id)) + tuple(("sinif", s) for s in sinif_idler) + ((("derslik", derslik_id),) if derslik_id else ()):
        if not con.execute(f"SELECT 1 FROM {TABLOLAR[tur]} WHERE id = ? AND sube_id = ? AND aktif = 1", [kid, sube_id]).fetchone():
            raise Hata("Seçilen ders, öğretmen, sınıf ya da derslik bulunamadı.")
    if not sinif_idler:
        raise Hata("En az bir sınıf seçin.")
    grup = _temiz(grup, 12).upper() or None
    idler = []
    sinif_adi = {int(r[0]): r[1] for r in con.execute("SELECT id, ad FROM eg_siniflar WHERE sube_id = ?", [sube_id])}
    for sid in sinif_idler:
        kod = grup
        if grup:
            ayri = grup_kodu(grup, sinif_adi[int(sid)])
            var = lambda g: con.execute("SELECT 1 FROM eg_atamalar WHERE sube_id = ? AND sinif_id = ? AND grup = ? AND aktif = 1", [sube_id, sid, g]).fetchone()
            if len(sinif_idler) > 1 or (var(ayri) and not var(grup)):
                kod = ayri
        if con.execute("SELECT 1 FROM eg_atamalar WHERE sube_id = ? AND ders_id = ? AND ogretmen_id = ? AND sinif_id = ? AND aktif = 1",
                       [sube_id, ders_id, ogretmen_id, sid]).fetchone():
            raise Hata("Bu ders bu öğretmenle bu sınıfa zaten atanmış; önce mevcut atamayı silin.")
        con.execute("INSERT INTO eg_atamalar (sube_id, ders_id, ogretmen_id, sinif_id, saat, blok, grup, derslik_id) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                    [sube_id, ders_id, ogretmen_id, sid, saat, blok, kod, derslik_id])
        idler.append(con.execute("SELECT last_insert_rowid()").fetchone()[0])
    kv.gunluk(con, k["ad"], "Ders ataması eklendi", f"şube #{sube_id} · ders #{ders_id} · öğretmen #{ogretmen_id}", None, f"{len(idler)} sınıf, {saat} saat [{blok}]")
    con.commit()
    return idler


def atama_sil(con, k, sube_id, atama_id):
    _sube_denetle(con, k, sube_id)
    if not con.execute("SELECT 1 FROM eg_atamalar WHERE id = ? AND sube_id = ? AND aktif = 1", [atama_id, sube_id]).fetchone():
        raise Hata("Atama bulunamadı.")
    con.execute("UPDATE eg_atamalar SET aktif = 0 WHERE id = ?", [atama_id])
    con.execute("DELETE FROM eg_kartlar WHERE atama_id = ? AND program_id IN (SELECT id FROM eg_programlar WHERE durum = 'taslak')", [atama_id])
    kv.gunluk(con, k["ad"], "Ders ataması silindi", f"atama #{atama_id}")
    con.commit()


def atamalar(con, sube_id):
    return pd.read_sql_query(
        "SELECT a.id, a.ders_id, a.ogretmen_id, a.sinif_id, a.saat, a.blok, a.grup, a.derslik_id, a.gunde_cok, d.ad AS ders, d.kisa AS ders_kisa, "
        "d.brans AS ders_brans, o.ad AS ogretmen, s.ad AS sinif, s.kademe, dl.ad AS derslik FROM eg_atamalar a "
        "JOIN eg_dersler d ON d.id = a.ders_id JOIN eg_ogretmenler o ON o.id = a.ogretmen_id JOIN eg_siniflar s ON s.id = a.sinif_id "
        "LEFT JOIN eg_derslikler dl ON dl.id = a.derslik_id WHERE a.sube_id = ? AND a.aktif = 1 ORDER BY s.ad, d.ad, o.ad", con, params=[sube_id])


def yonetici_mi(gorev):
    g = str(gorev or "").casefold()
    return "müdür" in g or "mudur" in g


def kontrol(con, sube_id):
    G, S = gun_sayisi(con, sube_id), saat_sayisi(con, sube_id)
    at = atamalar(con, sube_id)
    ko, ks_, mo, ms = _kapalilar(con, sube_id)
    sonuc = []
    ogr, sin = liste(con, sube_id, "ogretmen"), liste(con, sube_id, "sinif")
    cz = zil_cizelgeleri(con, sube_id)
    szil, Sz, cz_ad = sinif_zilleri(con, sube_id), {c["id"]: len(c["saatler"]) for c in cz}, {c["id"]: c["ad"] for c in cz}
    if at.empty:
        return [("hata", "Henüz ders ataması yok. “Ders atamaları” sekmesinden dersleri öğretmen ve sınıflara atayın.")]
    bugun = date.today().isoformat()
    nob, nob_eksik = haftalik_nobet(con, sube_id, gecerli_nobet_cizelgesi(con, sube_id, bugun))
    if nob_eksik:
        sonuc.append(("uyari", f"Nöbet çizelgesinde {nob_eksik} nöbetin saati bilinmiyor: “Nöbet çizelgesi” sekmesinden bir günlük nöbetin ders saatini girin "
                               "(girilene dek nöbet ödenmez ve 45 saat denetimine sayılmaz)."))
    for o in ogr.itertuples():
        top = int(at.loc[at["ogretmen_id"] == o.id, "saat"].sum())
        if nob.get(o.id) and top + nob[o.id] > NOBET_SINIR:
            sonuc.append(("uyari", f"{o.ad}: {top} saat ders + {nob[o.id]} saat nöbet = {top + nob[o.id]} – nöbet dahil haftalık {NOBET_SINIR} saat sınırının üstünde."))
        gm = int(o.gunluk_max) if not pd.isna(o.gunluk_max) else S
        gun_acik = [S - sum(1 for (i, g, s) in ko if i == o.id and g == gg) for gg in range(G)]
        acik, sinir_gun = sum(gun_acik), sum(min(a, gm) for a in gun_acik)
        if top == 0:
            sonuc.append(("bilgi", f"{o.ad}: hiç dersi yok."))
            continue
        if top > min(acik, sinir_gun):
            sonuc.append(("hata", f"{o.ad}: {top} saat dersi var ama açık saati / günlük sınırı {int(min(acik, sinir_gun))} saate yetiyor."))
        sozlesme = int(o.maas_saat or 0) + int(o.ucretli_saat or 0)
        if yonetici_mi(o.gorev) and top > YONETICI_SINIR:
            sonuc.append(("uyari", f"{o.ad} ({o.gorev}): {top} saat – yöneticiler haftada en çok {YONETICI_SINIR} saat (6 + 6) okutabilir."))
        elif top > HAFTALIK_SINIR:
            sonuc.append(("uyari", f"{o.ad}: {top} saat – haftalık {HAFTALIK_SINIR} saat sınırının üstünde."))
        elif sozlesme and top > sozlesme:
            sonuc.append(("uyari", f"{o.ad}: {top} saat – anlaşma saatinin ({o.maas_saat}+{o.ucretli_saat}) üstünde."))
        if o.cikis and not pd.isna(o.cikis) and str(o.cikis) < bugun:
            sonuc.append(("uyari", f"{o.ad}: çıkış tarihi geçmiş ama {top} saat dersi duruyor."))
    for s in sin.itertuples():
        satir = at[at["sinif_id"] == s.id]
        top = int(satir[satir["grup"].isna()]["saat"].sum()) + int(satir[satir["grup"].notna()].drop_duplicates("grup")["saat"].sum())
        acik = G * Sz[szil.get(s.id, 0)] - sum(1 for (i, g, x) in ks_ if i == s.id)
        if top == 0:
            sonuc.append(("uyari", f"{s.ad}: hiç dersi yok."))
        elif top > acik:
            sonuc.append(("hata", f"{s.ad}: {top} saat ders atanmış ama haftada {acik} açık saati var."))
    sonuc += [("uyari", m) for m in cinsiyet_uyarilari(con, sube_id, at)]
    for grup, p in at[at["grup"].notna()].groupby("grup"):
        if p["blok"].nunique() > 1:
            sonuc.append(("hata", f"Eşzamanlı grup {grup}: derslerin blok düzeni aynı olmalı ({', '.join(sorted(p['blok'].unique()))})."))
        if p["ogretmen_id"].duplicated().any():
            q = p[p["ogretmen_id"].duplicated(keep=False)]
            sonuc.append(("hata", f"Eşzamanlı grup {grup}: aynı öğretmen iki kez yazılmış (aynı anda iki derse giremez) – {q['ogretmen'].iloc[0]}: "
                                  + ", ".join(f"{r.sinif} {r.ders}" for r in q[q["ogretmen_id"] == q["ogretmen_id"].iloc[0]].itertuples())
                                  + ". Grup kodu “bu dersler aynı saatte yapılır” demektir; her sınıfın kodu ayrı olmalı (örneğin "
                                  + " ve ".join(sorted({grup_kodu(grup, x) for x in q["sinif"]})[:2])
                                  + "). Bu atamaları silip sınıfları birlikte seçerek yeniden ekleyin: kod her sınıfa kendiliğinden ayrı yazılır."))
        if len(p) < 2:
            sonuc.append(("uyari", f"Eşzamanlı grup {grup}: tek ders var ({p['sinif'].iloc[0]} {p['ders'].iloc[0]}); grup kodu en az iki dersi birbirine "
                                   "bağlar. Aynı anda yapılacak öbür dersi de aynı sınıf ve aynı kodla ekleyin ya da bu atamayı kodsuz yeniden ekleyin."))
        if len({szil.get(x, 0) for x in p["sinif_id"]}) > 1:
            sonuc.append(("hata", f"Eşzamanlı grup {grup}: sınıfları ayrı zil çizelgelerinde ("
                                  + ", ".join(f"{a} – {cz_ad[szil.get(x, 0)]}" for a, x in sorted(set(zip(p["sinif"], p["sinif_id"]))))
                                  + "). Aynı anda yapılan dersin sınıfları aynı zil çizelgesinde olmalı."))
    cok_bloklu = set()
    for (sid, did), p in at.groupby(["sinif_id", "ders_id"]):
        if len(p) < 2:
            continue
        siki = p[[len(b.split("+")) <= G and not c for b, c in zip(p["blok"], p["gunde_cok"])]]
        blok = sum(len(b.split("+")) for b in siki[siki["grup"].isna()]["blok"]) \
            + sum(len(b.split("+")) for b in siki[siki["grup"].notna()].drop_duplicates("grup")["blok"])
        if blok > G:
            cok_bloklu.add((sid, did))
            sonuc.append(("hata", f"{p['sinif'].iloc[0]} – {p['ders'].iloc[0]}: {', '.join(sorted(set(p['ogretmen'])))} toplam {blok} blok okutuyor; aynı ders aynı güne "
                                  f"iki kez konmadığı için {G} güne sığmaz ({blok - G} blok yerleşmez). Blokları birleştirin (örneğin 2+2+2 yerine 3+3), "
                                  "dersleri aynı eşzamanlı gruba alın ya da atamalardan birini silin."))
    for (sid, did), p in at[at["grup"].isna()].groupby(["sinif_id", "ders_id"]):
        if len(p) > 1 and (sid, did) not in cok_bloklu:
            sonuc.append(("uyari", f"{p['sinif'].iloc[0]} – {p['ders'].iloc[0]}: iki ayrı öğretmene atanmış. Bölünmüş ders değilse birini silin."))
    for did_, p in at[at["derslik_id"].notna()].groupby("derslik_id"):
        yuk = int(p[p["grup"].isna()]["saat"].sum()) + int(p[p["grup"].notna()].drop_duplicates("grup")["saat"].sum())
        if yuk > G * S:
            sonuc.append(("hata", f"{p['derslik'].iloc[0]} dersliği: {yuk} saat ders atanmış ama derslik haftada {G * S} saat ({G} gün × {S} ders saati) alır; "
                                  f"en az {yuk - G * S} saatlik ders yerleşmez. Derslerin bir kısmını başka dersliğe verin ya da derslik seçimini kaldırın."))
    for a in at.itertuples():
        if len(a.blok.split("+")) > G:
            sonuc.append(("uyari", f"{a.sinif} – {a.ders}: {len(a.blok.split('+'))} blok {G} güne sığmaz; aynı güne iki kez konacak."))
    if not any(d == "hata" for d, _ in sonuc):
        sonuc.insert(0, ("bilgi", f"Veri yerleştirmeye hazır: {len(at)} atama, {int(at['saat'].sum())} ders saati, {len(sin)} sınıf, "
                                  f"{at['ogretmen_id'].nunique()} öğretmen."))
    sonuc += [("uyari", m) for m in kisit_ihlalleri(con, sube_id)]
    return sonuc


def kisit_ihlalleri(con, sube_id, en_cok=12):
    sonuc = []
    for p in con.execute("SELECT id, ad FROM eg_programlar WHERE sube_id = ? AND durum = 'taslak' ORDER BY id", [sube_id]).fetchall():
        ihlal = program_denetle(con, p["id"])
        sonuc += [f"“{p['ad']}” taslağı – {m}. Dersi başka bir saate taşıyın ya da “Otomatik Planla”yı baştan çalıştırın." for m in ihlal[:en_cok]]
        if len(ihlal) > en_cok:
            sonuc.append(f"“{p['ad']}” taslağı – kısıtlara uymayan {len(ihlal) - en_cok} ders daha var.")
        uyari = program_uyarilari(con, p["id"])
        sonuc += [f"“{p['ad']}” taslağı – {m}. Ayrı zil çizelgelerindeki saatler üst üste geliyor; yayını engellemez." for m in uyari[:en_cok]]
        if len(uyari) > en_cok:
            sonuc.append(f"“{p['ad']}” taslağı – zil saatleri üst üste gelen {len(uyari) - en_cok} ders daha var (yayını engellemez).")
    return sonuc


def programlar(con, sube_id):
    return pd.read_sql_query(
        "SELECT p.*, (SELECT COUNT(*) FROM eg_kartlar k WHERE k.program_id = p.id) AS kart, "
        "(SELECT COUNT(*) FROM eg_kartlar k WHERE k.program_id = p.id AND k.gun IS NULL) AS yerlesmeyen FROM eg_programlar p "
        "WHERE p.sube_id = ? ORDER BY CASE p.durum WHEN 'taslak' THEN 0 ELSE 1 END, p.baslangic DESC, p.id DESC", con, params=[sube_id])


def _program(con, pid, taslak=False):
    p = con.execute("SELECT * FROM eg_programlar WHERE id = ?", [pid]).fetchone()
    if not p:
        raise Hata("Program bulunamadı.")
    if taslak and p["durum"] != "taslak":
        raise Hata("Yayındaki program değiştirilmez (geçmiş haftaların puantajı ona bağlıdır). Kopyasını alıp taslakta düzenleyin, sonra yayınlayın.")
    return p


def kartlari_esitle(con, pid, k=None):
    if k is not None:
        _sube_denetle(con, k, _program(con, pid)["sube_id"])
    sonuc = _kartlari_esitle(con, pid)
    con.commit()
    return sonuc


def _kartlari_esitle(con, pid):
    p = _program(con, pid, taslak=True)
    istenen = {}
    for a in con.execute("SELECT * FROM eg_atamalar WHERE sube_id = ? AND aktif = 1", [p["sube_id"]]).fetchall():
        for i, uz in enumerate(blok_coz(a["blok"], a["saat"])):
            istenen[(a["id"], i)] = (a["ders_id"], a["ogretmen_id"], a["sinif_id"], a["derslik_id"], uz, a["grup"])
    eklenen = kaldirilan = 0
    for kart in con.execute("SELECT * FROM eg_kartlar WHERE program_id = ?", [pid]).fetchall():
        anahtar = (kart["atama_id"], kart["blok_sira"])
        hedef = istenen.pop(anahtar, None)
        if hedef is None or hedef != (kart["ders_id"], kart["ogretmen_id"], kart["sinif_id"], kart["derslik_id"], kart["uzunluk"], kart["grup"]):
            con.execute("DELETE FROM eg_kartlar WHERE id = ?", [kart["id"]])
            kaldirilan += 1
            if hedef is not None:
                istenen[anahtar] = hedef
    for (aid, i), (did, oid, sid, dl, uz, grup) in istenen.items():
        con.execute("INSERT INTO eg_kartlar (program_id, atama_id, ders_id, ogretmen_id, sinif_id, derslik_id, uzunluk, blok_sira, grup) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)", [pid, aid, did, oid, sid, dl, uz, i, grup])
        eklenen += 1
    return eklenen, kaldirilan


def program_olustur(con, k, sube_id, ad):
    _sube_denetle(con, k, sube_id)
    ad = _temiz(ad, 60)
    if not ad:
        raise Hata("Programa bir ad verin (örn. 2026–27 1. dönem).")
    con.execute("INSERT INTO eg_programlar (sube_id, ad, durum, olusturan, zaman) VALUES (?, ?, 'taslak', ?, ?)", [sube_id, ad, k["ad"], kv.simdi()])
    pid = con.execute("SELECT last_insert_rowid()").fetchone()[0]
    kartlari_esitle(con, pid, k)
    kv.gunluk(con, k["ad"], "Ders programı taslağı açıldı", f"program #{pid}")
    con.commit()
    return pid


def program_kopyala(con, k, pid, ad):
    p = _program(con, pid)
    _sube_denetle(con, k, p["sube_id"])
    ad = _temiz(ad, 60) or (p["ad"] + " (kopya)")
    con.execute("INSERT INTO eg_programlar (sube_id, ad, durum, olusturan, zaman) VALUES (?, ?, 'taslak', ?, ?)", [p["sube_id"], ad, k["ad"], kv.simdi()])
    yeni = con.execute("SELECT last_insert_rowid()").fetchone()[0]
    con.execute("INSERT INTO eg_kartlar (program_id, atama_id, ders_id, ogretmen_id, sinif_id, derslik_id, uzunluk, blok_sira, grup, gun, saat, kilit) "
                "SELECT ?, atama_id, ders_id, ogretmen_id, sinif_id, derslik_id, uzunluk, blok_sira, grup, gun, saat, kilit FROM eg_kartlar WHERE program_id = ?",
                [yeni, pid])
    kartlari_esitle(con, yeni, k)
    kv.gunluk(con, k["ad"], "Ders programı kopyalandı", f"program #{pid} → #{yeni}")
    con.commit()
    return yeni


def program_sil(con, k, pid):
    p = _program(con, pid, taslak=True)
    _sube_denetle(con, k, p["sube_id"])
    con.execute("DELETE FROM eg_kartlar WHERE program_id = ?", [pid])
    con.execute("DELETE FROM eg_programlar WHERE id = ?", [pid])
    kv.gunluk(con, k["ad"], "Ders programı taslağı silindi", f"program #{pid}")
    con.commit()


def kartlar(con, pid):
    return pd.read_sql_query(
        "SELECT k.*, d.ad AS ders, d.kisa AS ders_kisa, d.brans AS ders_brans, o.ad AS ogretmen, o.kisa AS ogretmen_kisa, s.ad AS sinif, "
        "s.kademe, dl.ad AS derslik FROM eg_kartlar k JOIN eg_dersler d ON d.id = k.ders_id JOIN eg_ogretmenler o ON o.id = k.ogretmen_id "
        "JOIN eg_siniflar s ON s.id = k.sinif_id LEFT JOIN eg_derslikler dl ON dl.id = k.derslik_id WHERE k.program_id = ? ORDER BY s.ad, d.ad, k.blok_sira",
        con, params=[pid])


def _birimler(con, pid):
    p = _program(con, pid)
    G = gun_sayisi(con, p["sube_id"])
    satirlar = con.execute("SELECT * FROM eg_kartlar WHERE program_id = ? ORDER BY id", [pid]).fetchall()
    blok_sayisi = {}
    for r in satirlar:
        blok_sayisi[(r["atama_id"])] = blok_sayisi.get(r["atama_id"], 0) + 1
    for r in con.execute("SELECT id FROM eg_atamalar WHERE sube_id = ? AND gunde_cok = 1", [p["sube_id"]]):
        blok_sayisi[r["id"]] = G + 1
    gruplar, sirali = {}, []
    szil = sinif_zilleri(con, p["sube_id"])
    for r in satirlar:
        anahtar = ("g", r["grup"], r["blok_sira"]) if r["grup"] else ("k", r["id"])
        if anahtar not in gruplar:
            gruplar[anahtar] = []
            sirali.append(anahtar)
        gruplar[anahtar].append(r)
    birimler, esleme = [], {}
    for n, anahtar in enumerate(sirali, 1):
        ks_ = gruplar[anahtar]
        kilitli = [r for r in ks_ if r["kilit"] and r["gun"] is not None]
        birimler.append(ep.Birim(
            n, sorted({r["ogretmen_id"] for r in ks_}), sorted({r["sinif_id"] for r in ks_}), max(r["uzunluk"] for r in ks_),
            sorted({(r["ders_id"], r["sinif_id"]) for r in ks_}), sorted({r["derslik_id"] for r in ks_ if r["derslik_id"]}),
            kilit=(kilitli[0]["gun"], kilitli[0]["saat"]) if kilitli else None, kartlar=[r["id"] for r in ks_],
            gevsek=any(blok_sayisi[r["atama_id"]] > G for r in ks_), zil=szil.get(ks_[0]["sinif_id"], 0)))
        esleme[n] = [r["id"] for r in ks_]
    return birimler, esleme


def _adlar(con, sube_id, pid, birimler):
    ad = {tur: {r[0]: r[1] for r in con.execute(f"SELECT id, ad FROM {tablo} WHERE sube_id = ?", [sube_id])} for tur, tablo in TABLOLAR.items()}
    kart = {r["id"]: r for r in con.execute("SELECT id, ders_id, sinif_id, ogretmen_id FROM eg_kartlar WHERE program_id = ?", [pid])}
    ad["birim"] = {}
    for u in birimler:
        ks_ = [kart[i] for i in u.kartlar if i in kart]
        if ks_:
            ad["birim"][u.id] = " + ".join(f"{ad['sinif'].get(r['sinif_id'], '?')} {ad['ders'].get(r['ders_id'], '?')} ({ad['ogretmen'].get(r['ogretmen_id'], '?')})"
                                           for r in ks_[:3]) + (" …" if len(ks_) > 3 else "")
    return ad


def _yer_adi(g, s):
    return f"{GUNLER[g] if 0 <= g < len(GUNLER) else str(g + 1) + '. gün'} {s + 1}. saat"


def _kilit_nedeni(u, G, S, ko, ks_, ad):
    g, s = u.kilit
    S, z = ep.saat_sayilari(S).get(u.zil, 0), u.zil * 100
    if not (0 <= g < G and 0 <= s and s + u.uzunluk <= S):
        return "yeri ders çizelgesinin dışında kalıyor (gün ya da ders saati sayısı azaltılmış)"
    for i in range(s, s + u.uzunluk):
        for t in u.ogretmenler:
            if (t, g, z + i) in ko:
                return f"{ad['ogretmen'].get(t, 'öğretmen')} için {_yer_adi(g, i)} kapalı (kapalı saat ya da zümre saati)"
        for c in u.siniflar:
            if (c, g, z + i) in ks_:
                return f"{ad['sinif'].get(c, 'sınıf')} sınıfı için {_yer_adi(g, i)} kapalı"
    return "başka bir kilitli dersle çakışıyor ya da günlük en çok ders saatini aşıyor"


def _yerlesmeme_nedenleri(birimler, yer, bilgi, G, S, ko, ks_, ad):
    B = {u.id: u for u in birimler}
    Sz = ep.saat_sayilari(S)
    Sx = max(Sz.values())
    oda_yuk, anahtar_say = {}, {}
    for u in birimler:
        for d_ in u.derslikler:
            oda_yuk[d_] = oda_yuk.get(d_, 0) + u.uzunluk
        if not u.gevsek:
            for a in u.anahtarlar:
                anahtar_say[a] = anahtar_say.get(a, 0) + 1
    sonuc = []
    for u in birimler:
        if u.id in yer:
            continue
        adi = ad["birim"].get(u.id, "ders")
        if u.id in bilgi.get("kilit_sorunu", ()):
            neden = f"kilitli yeri ({_yer_adi(*u.kilit)}) artık uygun değil: {_kilit_nedeni(u, G, S, ko, ks_, ad)}. Ders yerinden alındı ve kilidi kaldırıldı"
        elif not any(all((t, g, u.zil * 100 + i) not in ko for t in u.ogretmenler for i in range(s, s + u.uzunluk))
                     and all((c, g, u.zil * 100 + i) not in ks_ for c in u.siniflar for i in range(s, s + u.uzunluk))
                     for g in range(G) for s in range(Sz.get(u.zil, 0) - u.uzunluk + 1)):
            neden = f"öğretmenin ve sınıfın açık saatlerinde art arda {u.uzunluk} saatlik yer yok (kapalı saatleri gözden geçirin)"
        elif any(oda_yuk.get(d_, 0) > G * Sx for d_ in u.derslikler):
            d_ = next(x for x in u.derslikler if oda_yuk.get(x, 0) > G * Sx)
            neden = f"{ad['derslik'].get(d_, 'derslik')} dersliği dolu: haftada {G * Sx} saat alır, {oda_yuk[d_]} saat ders atanmış"
        elif any(anahtar_say.get(a, 0) > G for a in u.anahtarlar):
            a = next(x for x in u.anahtarlar if anahtar_say.get(x, 0) > G)
            neden = f"aynı ders aynı güne iki kez konmaz; bu dersin {anahtar_say[a]} bloğu {G} güne sığmıyor"
        elif u.id in bilgi.get("imkansiz", ()):
            neden = "kilitli derslerle çakışmadan konabileceği yer yok"
        elif bilgi.get("sure_doldu"):
            neden = ("verilen sürede yer açılamadı (öğretmen, sınıf ya da derslik o saatlerde dolu; program çok sıkışık). Süre sınırını artırıp "
                     "yeniden “Otomatik Planla”ya basın (her basışta başka bir yerleşim denenir) ya da dersi elle yerleştirin")
        else:
            neden = "uygun boş yer bulunamadı (öğretmen, sınıf ya da derslik o saatlerde dolu); kapalı saatleri ve ders dağılımını gözden geçirin ya da elle yerleştirin"
        sonuc.append((adi, neden))
    return sonuc


def _kart_imzasi(con, pid):
    return tuple(tuple(r) for r in con.execute("SELECT id, kilit, gun, saat FROM eg_kartlar WHERE program_id = ? ORDER BY id", [pid]))


def otomatik_planla(con, k, pid, sure=12.0, sifirdan=True, tohum=1):
    return otomatik_planla_yaz(con, k, pid, otomatik_planla_hesapla(con, k, pid, sure, sifirdan, tohum))


def otomatik_planla_hesapla(con, k, pid, sure=12.0, sifirdan=True, tohum=1):
    p = _program(con, pid, taslak=True)
    _sube_denetle(con, k, p["sube_id"])
    kartlari_esitle(con, pid, k)
    hatalar = [m for d, m in kontrol(con, p["sube_id"]) if d == "hata"]
    if hatalar:
        raise Hata("Önce “Kontrol Et”teki hataları giderin: " + hatalar[0])
    birimler, esleme = _birimler(con, pid)
    if not sifirdan:
        mevcut = {r["id"]: (r["gun"], r["saat"]) for r in con.execute("SELECT id, gun, saat FROM eg_kartlar WHERE program_id = ? AND gun IS NOT NULL", [pid])}
        for u in birimler:
            if u.kilit is None and u.kartlar[0] in mevcut:
                u.kilit = mevcut[u.kartlar[0]]
    o = _ortam(con, p["sube_id"])
    G, S, ko, ks_, mo, ms = o["G"], o["Sz"], o["ko"], o["ks"], o["mo"], o["ms"]
    yer, kalan, bilgi = ep.planla(birimler, G, S, ko, ks_, mo, ms, sure=sure, tohum=tohum, cakisma_ogr=o["cak_ogr"], cakisma_oda=o["cak_oda"],
                                  kapali_ogr_kesin=o["ko_kesin"])
    ad = _adlar(con, p["sube_id"], pid, birimler)
    ihlal = ep.denetle([u for u in birimler if u.kilit is None or u.id in yer], yer, G, S, o["ko_kesin"], ks_, mo, ms, adlar=ad) \
        + ep.denetle([u for u in birimler if u.kilit is None and u.id in yer], yer, G, S, ko, ks_, mo, ms, adlar=ad,
                     cakisma_ogr=o["cak_ogr"], cakisma_oda=o["cak_oda"])
    if ihlal:
        raise Hata("Yerleştirme tutarsız sonuç verdi; program değiştirilmedi. (" + ihlal[0] + ")")
    bilgi["nedenler"] = _yerlesmeme_nedenleri(birimler, yer, bilgi, G, S, ko, ks_, ad)
    return {"pid": pid, "sifirdan": sifirdan, "yer": yer, "kalan": kalan, "bilgi": bilgi, "esleme": esleme, "imza": _kart_imzasi(con, pid)}


def otomatik_planla_yaz(con, k, pid, plan):
    p = _program(con, pid, taslak=True)
    _sube_denetle(con, k, p["sube_id"])
    if plan["pid"] != pid or _kart_imzasi(con, pid) != plan["imza"]:
        raise Hata("Hesap sürerken bu taslak programda değişiklik yapıldı; program değiştirilmedi. Yeniden “Otomatik Planla”ya basın.")
    yer, kalan, bilgi, esleme, sifirdan = plan["yer"], plan["kalan"], plan["bilgi"], plan["esleme"], plan["sifirdan"]
    con.execute("UPDATE eg_kartlar SET gun = NULL, saat = NULL WHERE program_id = ?" + ("" if sifirdan else " AND 1 = 0"), [pid])
    for bid, (g, s) in yer.items():
        con.executemany("UPDATE eg_kartlar SET gun = ?, saat = ? WHERE id = ?", [(g, s, kid) for kid in esleme[bid]])
    for bid in bilgi.get("kilit_sorunu", []):
        con.executemany("UPDATE eg_kartlar SET gun = NULL, saat = NULL, kilit = 0 WHERE id = ?", [(kid,) for kid in esleme[bid]])
    kv.gunluk(con, k["ad"], "Ders programı otomatik planlandı", f"program #{pid}", None, f"{len(yer)} birim yerleşti, {len(kalan)} yerleşmedi")
    con.commit()
    return {"yerlesen": len(yer), "yerlesmeyen": len(kalan), "bilgi": bilgi, "nedenler": list(bilgi.get("nedenler", []))}


def _kart_birimi(con, kart_id):
    kart = con.execute("SELECT * FROM eg_kartlar WHERE id = ?", [kart_id]).fetchone()
    if not kart:
        raise Hata("Ders kartı bulunamadı.")
    birimler, esleme = _birimler(con, kart["program_id"])
    bid = next(b for b, ks_ in esleme.items() if kart_id in ks_)
    return kart, birimler, esleme, bid


def _durum_kur(con, pid, birimler, esleme, haric=None, kesin=False):
    p = _program(con, pid)
    o = _ortam(con, p["sube_id"])
    d = ep._Durum(o["G"], o["Sz"], o["ko_kesin"], o["ks"], o["mo"], o["ms"]) if kesin else \
        ep._Durum(o["G"], o["Sz"], o["ko"], o["ks"], o["mo"], o["ms"], o["cak_ogr"], o["cak_oda"])
    yerler = {r["id"]: (r["gun"], r["saat"]) for r in con.execute("SELECT id, gun, saat FROM eg_kartlar WHERE program_id = ? AND gun IS NOT NULL", [pid])}
    for u in birimler:
        if u.id != haric and u.kartlar[0] in yerler:
            d.koy(u, *yerler[u.kartlar[0]])
    return d


def uygun_yerler(con, kart_id, uyarili=False):
    kart, birimler, esleme, bid = _kart_birimi(con, kart_id)
    d = _durum_kur(con, kart["program_id"], birimler, esleme, haric=bid)
    B = {u.id: u for u in birimler}
    u = B[bid]
    temiz = [(g, s) for g in range(d.G) for s in range(d.Sz.get(u.zil, 0)) if d.duragan_uygun(u, g, s) and d.catisanlar(u, g, s, B) == set()]
    if not uyarili:
        return temiz
    if not d.cak_ogr:
        return temiz, []
    dk = _durum_kur(con, kart["program_id"], birimler, esleme, haric=bid, kesin=True)
    return temiz, [(g, s) for g in range(dk.G) for s in range(dk.Sz.get(u.zil, 0))
                   if (g, s) not in set(temiz) and dk.duragan_uygun(u, g, s) and dk.catisanlar(u, g, s, B) == set()]


def kart_tasi(con, k, kart_id, gun, saat):
    kart, birimler, esleme, bid = _kart_birimi(con, kart_id)
    p = _program(con, kart["program_id"], taslak=True)
    _sube_denetle(con, k, p["sube_id"])
    d = _durum_kur(con, kart["program_id"], birimler, esleme, haric=bid, kesin=True)
    B = {u.id: u for u in birimler}
    u, gun, saat = B[bid], int(gun), int(saat)
    if not (0 <= gun < d.G and 0 <= saat < d.Sz.get(u.zil, 0)):
        raise Hata("Gün / saat geçersiz.")
    if not d.duragan_uygun(u, gun, saat):
        raise Hata("Bu yer olmaz: ders gün sonuna sığmıyor ya da öğretmenin / sınıfın kapalı saatine denk geliyor.")
    c = d.catisanlar(u, gun, saat, B)
    if c is None:
        raise Hata("Bu yer olmaz: öğretmenin ya da sınıfın günlük en çok ders saati aşılıyor.")
    if c:
        adlar = kartlar(con, kart["program_id"]).set_index("id")
        ornek = [f"{adlar.loc[B[v].kartlar[0], 'sinif']} {adlar.loc[B[v].kartlar[0], 'ders']} ({adlar.loc[B[v].kartlar[0], 'ogretmen']})" for v in sorted(c)[:3]]
        raise Hata("Bu yerde çakışma var: " + "; ".join(ornek) + ". Önce o dersi taşıyın ya da başka bir yer seçin.")
    con.executemany("UPDATE eg_kartlar SET gun = ?, saat = ? WHERE id = ?", [(gun, saat, kid) for kid in esleme[bid]])
    con.commit()
    dt = _durum_kur(con, kart["program_id"], birimler, esleme, haric=bid)
    if dt.cak_ogr and (not dt.duragan_uygun(u, gun, saat) or dt.catisanlar(u, gun, saat, B)):
        return ("Ders taşındı; ancak öğretmenin (ya da dersliğin) başka zil çizelgesindeki dersiyle ya da kapalı saatiyle gerçek saati üst üste "
                "geliyor. Yayını engellemez; “Kontrol Et”te listelenir.")
    return None


def kart_kaldir(con, k, kart_id):
    kart, birimler, esleme, bid = _kart_birimi(con, kart_id)
    p = _program(con, kart["program_id"], taslak=True)
    _sube_denetle(con, k, p["sube_id"])
    con.executemany("UPDATE eg_kartlar SET gun = NULL, saat = NULL, kilit = 0 WHERE id = ?", [(kid,) for kid in esleme[bid]])
    con.commit()


def kart_kilitle(con, k, kart_id, kilit=True):
    kart, birimler, esleme, bid = _kart_birimi(con, kart_id)
    p = _program(con, kart["program_id"], taslak=True)
    _sube_denetle(con, k, p["sube_id"])
    if kilit and kart["gun"] is None:
        raise Hata("Yerleşmemiş kart kilitlenemez.")
    con.executemany("UPDATE eg_kartlar SET kilit = ? WHERE id = ?", [(1 if kilit else 0, kid) for kid in esleme[bid]])
    con.commit()


def program_uyarilari(con, pid):
    return program_denetle(con, pid, _uyarilar=True)


def program_denetle(con, pid, _uyarilar=False):
    p = _program(con, pid)
    birimler, esleme = _birimler(con, pid)
    yerler = {r["id"]: (r["gun"], r["saat"]) for r in con.execute("SELECT id, gun, saat FROM eg_kartlar WHERE program_id = ? AND gun IS NOT NULL", [pid])}
    yer = {u.id: yerler[u.kartlar[0]] for u in birimler if u.kartlar[0] in yerler}
    for u in birimler:
        u.kilit = None
    o = _ortam(con, p["sube_id"])
    ad = _adlar(con, p["sube_id"], pid, birimler)
    karisik = [f"{ad['birim'].get(u.id, 'ders')}: sınıfları ayrı zil çizelgelerinde; aynı anda yapılan dersin sınıfları aynı zil çizelgesinde olmalı"
               for u in birimler if u.id in yer and len({o["szil"].get(c, 0) for c in u.siniflar}) > 1]
    kesin = karisik + ep.denetle(birimler, yer, o["G"], o["Sz"], o["ko_kesin"], o["ks"], o["mo"], o["ms"], adlar=ad)
    if not _uyarilar:
        return kesin
    if not o["cak_ogr"]:
        return []
    return [m for m in ep.denetle(birimler, yer, o["G"], o["Sz"], o["ko"], o["ks"], o["mo"], o["ms"], adlar=ad,
                                  cakisma_ogr=o["cak_ogr"], cakisma_oda=o["cak_oda"]) if m not in set(kesin)]


def program_yayinla(con, k, pid, baslangic, eksikle=False):
    p = _program(con, pid, taslak=True)
    _sube_denetle(con, k, p["sube_id"])
    baslangic = _tarih(baslangic)
    _kesin_denetle(con, p["sube_id"], baslangic, "9999-12-31")
    _gecmis_denetle(k, baslangic, "Programın başlangıç tarihi")
    if _gun(baslangic).weekday() != 0:
        raise Hata("Program haftanın ilk günü (Pazartesi) başlamalı; puantaj haftalık hesaplanır.")
    if con.execute("SELECT 1 FROM eg_programlar WHERE sube_id = ? AND durum = 'yayinda' AND baslangic = ?", [p["sube_id"], baslangic]).fetchone():
        raise Hata("Bu tarihte başlayan bir program zaten yayında.")
    if not con.execute("SELECT 1 FROM eg_kartlar WHERE program_id = ? AND gun IS NOT NULL", [pid]).fetchone():
        raise Hata("Programda yerleşmiş ders yok.")
    ihlal = program_denetle(con, pid)
    if ihlal:
        raise Hata("Programda çakışma var, yayınlanamaz: " + ihlal[0])
    cift = con.execute(
        "SELECT k.grup, o.ad AS ogretmen, GROUP_CONCAT(s.ad || ' ' || d.ad, ', ') AS dersler FROM eg_kartlar k JOIN eg_ogretmenler o ON o.id = k.ogretmen_id "
        "JOIN eg_siniflar s ON s.id = k.sinif_id JOIN eg_dersler d ON d.id = k.ders_id WHERE k.program_id = ? AND k.gun IS NOT NULL "
        "AND k.grup IS NOT NULL AND k.grup <> '' GROUP BY k.grup, k.blok_sira, k.ogretmen_id HAVING COUNT(*) > 1 ORDER BY k.grup, k.blok_sira LIMIT 1", [pid]).fetchone()
    if cift:
        raise Hata(f"Programda çakışma var, yayınlanamaz: {cift['ogretmen']} aynı saatte iki derse yazılmış (eşzamanlı grup {cift['grup']}: {cift['dersler']}). "
                   "Grup kodu “bu dersler aynı saatte yapılır” demektir; bir öğretmen aynı anda iki derse giremez. “Kontrol Et”teki hatayı giderin: "
                   "bu atamaları silip sınıfları birlikte seçerek yeniden ekleyin.")
    eksik = con.execute("SELECT COUNT(*) FROM eg_kartlar WHERE program_id = ? AND gun IS NULL", [pid]).fetchone()[0]
    if eksik and not eksikle:
        raise Hata(f"{eksik} ders kartı yerleşmedi. Yerleştirin ya da “eksik kartlarla yayınla” kutusunu işaretleyin (o dersler programda görünmez).")
    con.execute("UPDATE eg_programlar SET durum = 'yayinda', baslangic = ? WHERE id = ?", [baslangic, pid])
    kv.gunluk(con, k["ad"], "Ders programı yayınlandı", f"program #{pid}", None, f"{baslangic} tarihinden itibaren")
    con.commit()


def gecerli_program(con, sube_id, tarih):
    r = con.execute("SELECT id FROM eg_programlar WHERE sube_id = ? AND durum = 'yayinda' AND baslangic <= ? ORDER BY baslangic DESC, id DESC LIMIT 1",
                    [sube_id, _tarih(tarih)]).fetchone()
    return r[0] if r else None


def matris(con, pid, eksen="sinif"):
    df = kartlar(con, pid)
    df = df[df["gun"].notna()]
    satir_s, karsi = ("sinif", "ogretmen_kisa") if eksen == "sinif" else ("ogretmen", "sinif")
    tablo = {}
    for r in df.itertuples():
        for i in range(int(r.uzunluk)):
            tablo.setdefault(getattr(r, satir_s), {}).setdefault((int(r.gun), int(r.saat) + i), []).append(
                (r.ders_kisa or r.ders[:4], getattr(r, karsi), int(r.id), bool(r.kilit)))
    return tablo


def matris_html(con, sube_id, pid, eksen="sinif", satirlar=None):
    G, S = gun_sayisi(con, sube_id), saat_sayisi(con, sube_id)
    t = matris(con, pid, eksen)
    adlar = sorted(t) if satirlar is None else [a for a in satirlar if a in t] + [a for a in satirlar if a not in t]
    renk = lambda ad: f"hsl({sum(ord(c) * (i + 3) for i, c in enumerate(ad)) % 360} 55% 88%)"
    e = html.escape
    g = ["<div style='overflow-x:auto'><table style='border-collapse:collapse;font-size:11px;white-space:nowrap'>",
         "<tr><th rowspan='2' style='border:1px solid #999;padding:2px 6px;background:#f3f3f3;color:#111;position:sticky;left:0;z-index:2'>" + ("Sınıf" if eksen == "sinif" else "Öğretmen") + "</th>"
         + "".join(f"<th colspan='{S}' style='border:1px solid #999;padding:2px;background:#f3f3f3;color:#111'>{GUNLER[x]}</th>" for x in range(G)) + "</tr>",
         "<tr>" + "".join(f"<th style='border:1px solid #bbb;padding:1px 4px;background:#fafafa;color:#333;font-weight:normal'>{s + 1}</th>" for _ in range(G) for s in range(S)) + "</tr>"]
    for ad in adlar:
        h = [f"<td style='border:1px solid #999;padding:2px 6px;font-weight:bold;background:#f3f3f3;color:#111;position:sticky;left:0;z-index:1'>{e(str(ad))}</td>"]
        for gun in range(G):
            for s in range(S):
                hucre = t.get(ad, {}).get((gun, s), [])
                sol = "border-left:2px solid #666;" if s == 0 else ""
                if hucre:
                    ic = "<br>".join(f"<b>{e(str(d))}</b>{'🔒' if kl else ''}<br><span style='font-size:9px'>{e(str(x))}</span>" for d, x, _, kl in hucre)
                    h.append(f"<td style='border:1px solid #bbb;{sol}padding:1px 3px;text-align:center;color:#111;background:{renk(hucre[0][0])}'>{ic}</td>")
                else:
                    h.append(f"<td style='border:1px solid #ddd;{sol}padding:1px 3px'>&nbsp;</td>")
        g.append("<tr>" + "".join(h) + "</tr>")
    return "".join(g) + "</table></div>"


def program_bloklari(con, sube_id, pid, eksen, adlar=None):
    G = gun_sayisi(con, sube_id)
    cz = {c["id"]: c["saatler"] for c in zil_cizelgeleri(con, sube_id)}
    szil = sinif_zilleri(con, sube_id)
    sinif_no = {r["ad"]: r["id"] for r in con.execute("SELECT id, ad FROM eg_siniflar WHERE sube_id = ?", [sube_id])}
    zno = lambda sinif_adi: szil.get(sinif_no.get(sinif_adi), 0)
    p = _program(con, pid)
    okul = con.execute("SELECT COALESCE(okul_adi, ad) FROM subeler WHERE id = ?", [sube_id]).fetchone()[0]
    t = matris(con, pid, eksen)
    ogr = {r["ad"]: r for r in con.execute("SELECT * FROM eg_ogretmenler WHERE sube_id = ?", [sube_id])} if eksen == "ogretmen" else {}
    bloklar = []
    B = lambda m: {"m": m, "b": True}
    for n, ad in enumerate([a for a in (adlar or sorted(t)) if a in t]):
        if n:
            bloklar.append(("pb",))
        toplam = len(t[ad])
        alt = f"{ad}" + (f" – {ogr[ad]['brans']}" if eksen == "ogretmen" and ad in ogr and ogr[ad]["brans"] else "")
        bloklar += [("h", okul), ("h2", ("Sınıf Ders Programı: " if eksen == "sinif" else "Öğretmen Ders Programı: ") + alt),
                    ("p", f"{p['ad']} · haftalık {toplam} ders saati" + (f" · {kv_tr(p['baslangic'])} tarihinden itibaren" if p["baslangic"] else ""))]
        satirlar = [[B("Saat")] + [B(GUNLER[g]) for g in range(G)]]
        ziller = {zno(ad)} if eksen == "sinif" else {zno(x) for h in t[ad].values() for _, x, _, _ in h}
        tek = next(iter(ziller)) if len(ziller) == 1 else None
        zl = cz.get(tek, cz[0]) if tek is not None else []
        aralik = lambda z, s: f"{cz[z][s][0]}–{cz[z][s][1]}" if z in cz and s < len(cz[z]) else ""
        for s in range(len(zl) if tek is not None else max(len(cz[z]) for z in ziller)):
            satir = [B(f"{s + 1}. ({zl[s][0]}–{zl[s][1]})" if tek is not None else f"{s + 1}.")]
            for g in range(G):
                satir.append(" / ".join(f"{d} – {x}" + (f" ({aralik(zno(x), s)})" if tek is None else "") for d, x, _, _ in t[ad].get((g, s), [])))
            satirlar.append(satir)
        bloklar.append(("t", satirlar, [16] + [84 / G] * G))
    return bloklar


def kv_tr(t):
    return f"{t[8:10]}.{t[5:7]}.{t[:4]}" if t else ""


def tatiller(con, sube_id, baslangic=None, bitis=None):
    k, d = ["sube_id = ?"], [sube_id]
    if baslangic:
        k.append("tarih >= ?"); d.append(_tarih(baslangic))
    if bitis:
        k.append("tarih <= ?"); d.append(_tarih(bitis))
    return {r["tarih"]: (r["kod"], r["ad"] or "") for r in con.execute(f"SELECT * FROM eg_tatil WHERE {' AND '.join(k)}", d)}


def tatil_yaz(con, k, sube_id, tarih, kod, ad=None):
    _sube_denetle(con, k, sube_id)
    tarih = _tarih(tarih)
    _kesin_denetle(con, sube_id, tarih)
    if not kod:
        con.execute("DELETE FROM eg_tatil WHERE sube_id = ? AND tarih = ?", [sube_id, tarih])
    elif kod not in ("T", "K"):
        raise Hata("Tatil kodu T (tam gün) ya da K (yarım gün) olmalı.")
    else:
        con.execute("INSERT INTO eg_tatil (sube_id, tarih, kod, ad) VALUES (?, ?, ?, ?) ON CONFLICT(sube_id, tarih) DO UPDATE SET kod = excluded.kod, ad = excluded.ad",
                    [sube_id, tarih, kod, _temiz(ad, 40)])
    kv.gunluk(con, k["ad"], "Tatil günü değişti", f"şube #{sube_id} · {tarih}", None, kod or "kaldırıldı")
    con.commit()


def yarim_gun_saati(con, sube_id):
    return int(kv.ayar_sayi(con, f"eg_yarim|{sube_id}", math.ceil(saat_sayisi(con, sube_id) / 2)))


def gun_dersleri(con, sube_id, tarih):
    tarih = _tarih(tarih)
    sutun = ["saat", "sinif_id", "sinif", "ders_id", "ders", "ders_brans", "ogretmen_id", "ogretmen"]
    g = _gun(tarih).weekday()
    tt = tatiller(con, sube_id, tarih, tarih).get(tarih)
    pid = gecerli_program(con, sube_id, tarih)
    if pid is None or g >= gun_sayisi(con, sube_id) or (tt and tt[0] == "T"):
        return pd.DataFrame(columns=sutun)
    df = kartlar(con, pid)
    df = df[df["gun"] == g]
    sinir = yarim_gun_saati(con, sube_id) if tt and tt[0] == "K" else 99
    satirlar = [{"saat": int(r.saat) + i, "sinif_id": int(r.sinif_id), "sinif": r.sinif, "ders_id": int(r.ders_id), "ders": r.ders,
                 "ders_brans": r.ders_brans or "", "ogretmen_id": int(r.ogretmen_id), "ogretmen": r.ogretmen}
                for r in df.itertuples() for i in range(int(r.uzunluk)) if int(r.saat) + i < sinir]
    return pd.DataFrame(satirlar, columns=sutun).sort_values(["saat", "sinif"]).reset_index(drop=True)


def yokluklar(con, sube_id, baslangic=None, bitis=None, iptaller=False):
    k, d = ["y.sube_id = ?"], [sube_id]
    if not iptaller:
        k.append("y.iptal = 0")
    if baslangic:
        k.append("y.bitis >= ?"); d.append(_tarih(baslangic))
    if bitis:
        k.append("y.baslangic <= ?"); d.append(_tarih(bitis))
    return pd.read_sql_query(f"SELECT y.*, o.ad AS ogretmen FROM eg_yokluk y JOIN eg_ogretmenler o ON o.id = y.ogretmen_id WHERE {' AND '.join(k)} "
                             "ORDER BY y.baslangic DESC, o.ad", con, params=d)


def yokluk_ekle(con, k, sube_id, ogretmen_id, baslangic, bitis, tur, saat_bas=None, saat_bit=None):
    _sube_denetle(con, k, sube_id)
    if tur not in YOKLUK_TURLERI:
        raise Hata("Yokluk türünü seçin.")
    if not con.execute("SELECT 1 FROM eg_ogretmenler WHERE id = ? AND sube_id = ?", [ogretmen_id, sube_id]).fetchone():
        raise Hata("Öğretmen bulunamadı.")
    baslangic, bitis = _tarih(baslangic), _tarih(bitis or baslangic)
    _kesin_denetle(con, sube_id, baslangic, bitis)
    if bitis < baslangic:
        raise Hata("Bitiş tarihi başlangıçtan önce olamaz.")
    _gecmis_denetle(k, baslangic, "Yokluğun başlangıcı")
    if (_gun(bitis) - _gun(baslangic)).days > 370:
        raise Hata("Yokluk bir yıldan uzun olamaz.")
    sb = se = None
    if saat_bas not in (None, "") or saat_bit not in (None, ""):
        S = saat_sayisi(con, sube_id)
        sb = _sayi(saat_bas, 1, "İlk ders saati", 1, S) - 1
        se = _sayi(saat_bit, sb + 1, "Son ders saati", 1, S) - 1
        if se < sb:
            raise Hata("Son ders saati ilkinden önce olamaz.")
        if baslangic != bitis:
            raise Hata("Saatlik izin tek gün için girilir.")
    for y in con.execute("SELECT * FROM eg_yokluk WHERE ogretmen_id = ? AND iptal = 0 AND baslangic <= ? AND bitis >= ?", [ogretmen_id, bitis, baslangic]).fetchall():
        if sb is None or y["saat_bas"] is None or not (se < y["saat_bas"] or sb > y["saat_bit"]):
            raise Hata(f"Bu öğretmenin {kv_tr(y['baslangic'])}–{kv_tr(y['bitis'])} tarihli yokluk kaydı var; önce onu iptal edin.")
    gorev = [g_ for g_ in con.execute(
        "SELECT i.tarih, i.saat, i.islem, s.ad AS sinif FROM eg_ikame i LEFT JOIN eg_siniflar s ON s.id = i.sinif_id "
        "WHERE i.sube_id = ? AND i.ikame_id = ? AND i.tarih BETWEEN ? AND ? ORDER BY i.tarih, i.saat", [sube_id, ogretmen_id, baslangic, bitis]).fetchall()
             if sb is None or sb <= g_["saat"] <= se]
    if gorev:
        ogr_ad = con.execute("SELECT ad FROM eg_ogretmenler WHERE id = ?", [ogretmen_id]).fetchone()[0]
        ornek = "; ".join(f"{kv_tr(g_['tarih'])} {GUNLER[_gun(g_['tarih']).weekday()]} {g_['saat'] + 1}. saat {g_['sinif'] or ''}".strip() for g_ in gorev[:4])
        raise Hata(f"{ogr_ad} bu tarihlerde başka öğretmenin dersine girmek üzere görevlendirilmiş ({ornek}{' …' if len(gorev) > 4 else ''}). "
                   "Önce “Günün dersleri ve ikame” sekmesinden bu görevleri kaldırın ya da başka öğretmene verin, sonra yokluğu girin.")
    con.execute("INSERT INTO eg_yokluk (sube_id, ogretmen_id, baslangic, bitis, saat_bas, saat_bit, tur, kullanici, zaman) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                [sube_id, ogretmen_id, baslangic, bitis, sb, se, tur, k["ad"], kv.simdi()])
    yid = con.execute("SELECT last_insert_rowid()").fetchone()[0]
    kv.gunluk(con, k["ad"], "Yokluk girildi", f"yokluk #{yid} · öğretmen #{ogretmen_id}", None, f"{baslangic}–{bitis}")
    con.commit()
    return yid


def yokluk_iptal(con, k, sube_id, yid):
    _sube_denetle(con, k, sube_id)
    y = con.execute("SELECT * FROM eg_yokluk WHERE id = ? AND sube_id = ? AND iptal = 0", [yid, sube_id]).fetchone()
    if not y:
        raise Hata("Yokluk kaydı bulunamadı.")
    _kesin_denetle(con, sube_id, y["baslangic"], y["bitis"])
    con.execute("UPDATE eg_yokluk SET iptal = 1 WHERE id = ?", [yid])
    k_, d = "asil_id = ? AND tarih BETWEEN ? AND ?", [y["ogretmen_id"], y["baslangic"], y["bitis"]]
    if y["saat_bas"] is not None:
        k_ += " AND saat BETWEEN ? AND ?"; d += [y["saat_bas"], y["saat_bit"]]
    con.execute(f"DELETE FROM eg_ikame WHERE sube_id = ? AND {k_}", [sube_id] + d)
    kv.gunluk(con, k["ad"], "Yokluk iptal edildi", f"yokluk #{yid}")
    con.commit()


def _yok_haritasi(con, sube_id, baslangic, bitis):
    harita = {}
    for y in con.execute("SELECT * FROM eg_yokluk WHERE sube_id = ? AND iptal = 0 AND baslangic <= ? AND bitis >= ?", [sube_id, bitis, baslangic]).fetchall():
        g = max(_gun(y["baslangic"]), _gun(baslangic))
        while g <= min(_gun(y["bitis"]), _gun(bitis)):
            harita.setdefault((y["ogretmen_id"], g.isoformat()), []).append((y["saat_bas"], y["saat_bit"], y["tur"]))
            g += timedelta(days=1)
    return harita


def _yok_turu(kayitlar, saat):
    for sb, se, tur in kayitlar or ():
        if sb is None or sb <= saat <= se:
            return tur
    return None


def bos_dersler(con, sube_id, tarih):
    tarih = _tarih(tarih)
    dersler = gun_dersleri(con, sube_id, tarih)
    yok = _yok_haritasi(con, sube_id, tarih, tarih)
    ik = {(r["saat"], r["sinif_id"], r["asil_id"]): r for r in con.execute(
        "SELECT i.*, o.ad AS ikame FROM eg_ikame i LEFT JOIN eg_ogretmenler o ON o.id = i.ikame_id WHERE i.sube_id = ? AND i.tarih = ?", [sube_id, tarih])}
    satirlar = []
    for r in dersler.itertuples():
        tur = _yok_turu(yok.get((r.ogretmen_id, tarih)), r.saat)
        if tur is None:
            continue
        i = ik.get((r.saat, r.sinif_id, r.ogretmen_id))
        satirlar.append({"saat": r.saat, "sinif_id": r.sinif_id, "sinif": r.sinif, "ders_id": r.ders_id, "ders": r.ders, "ders_brans": r.ders_brans,
                         "asil_id": r.ogretmen_id, "asil": r.ogretmen, "tur": tur, "islem": i["islem"] if i else None,
                         "ikame_id": i["ikame_id"] if i else None, "ikame": i["ikame"] if i else None})
    return pd.DataFrame(satirlar, columns=["saat", "sinif_id", "sinif", "ders_id", "ders", "ders_brans", "asil_id", "asil", "tur", "islem", "ikame_id", "ikame"])


def _hafta(tarih):
    g = _gun(tarih)
    pzt = g - timedelta(days=g.weekday())
    return pzt, pzt + timedelta(days=6)


def ikame_adaylari(con, sube_id, tarih, saat, sinif_id, asil_id):
    tarih = _tarih(tarih)
    saat, g = int(saat), _gun(tarih)
    dersler = gun_dersleri(con, sube_id, tarih)
    yok = _yok_haritasi(con, sube_id, tarih, tarih)
    ort = _ortam(con, sube_id)
    ko, szil = ort["ko"], ort["szil"]
    kod = szil.get(int(sinif_id), 0) * 100 + saat
    dolu = {kod, *ort["cak_ogr"].get(kod, ())}
    hedef = dersler[(dersler["saat"] == saat) & (dersler["sinif_id"] == sinif_id) & (dersler["ogretmen_id"] == asil_id)]
    brans = (hedef["ders_brans"].iloc[0] if not hedef.empty else "") or ""
    asil = con.execute("SELECT brans FROM eg_ogretmenler WHERE id = ?", [asil_id]).fetchone()
    asil_brans = (asil["brans"] if asil else "") or ""
    pzt, paz = _hafta(tarih)
    hafta = saat_ozeti(con, sube_id, pzt, paz)
    ay_bas = g.replace(day=1).isoformat()
    ay_ikame = {r[0]: r[1] for r in con.execute("SELECT ikame_id, COUNT(*) FROM eg_ikame WHERE sube_id = ? AND islem = 'ikame' AND tarih BETWEEN ? AND ? GROUP BY 1",
                                                [sube_id, ay_bas, tarih])}
    mesgul_ikame = {r[0] for r in con.execute("SELECT ikame_id, saat, sinif_id FROM eg_ikame WHERE sube_id = ? AND tarih = ? AND islem IN ('ikame', 'etut') "
                                              "AND ikame_id IS NOT NULL", [sube_id, tarih])
                    if szil.get(r[2], 0) * 100 + r[1] in dolu}
    sinifa_giren = {r[0] for r in con.execute("SELECT DISTINCT ogretmen_id FROM eg_atamalar WHERE sinif_id = ? AND aktif = 1", [sinif_id])}
    sonuc = []
    for o in con.execute("SELECT * FROM eg_ogretmenler WHERE sube_id = ? AND aktif = 1 ORDER BY ad", [sube_id]).fetchall():
        oid = o["id"]
        if oid == asil_id or oid in mesgul_ikame or (o["giris"] and tarih < o["giris"]) or (o["cikis"] and tarih > o["cikis"]):
            continue
        kendi = dersler[dersler["ogretmen_id"] == oid]
        if any(szil.get(int(c), 0) * 100 + int(s_) in dolu for s_, c in zip(kendi["saat"], kendi["sinif_id"]))                 or _yok_turu(yok.get((oid, tarih)), saat) or (oid, g.weekday(), kod) in ko:
            continue
        if yok.get((oid, tarih)) and any(sb is None for sb, _, _ in yok[(oid, tarih)]):
            continue
        puan, gerekce = 0, []
        saatler = set(kendi["saat"])
        if saat - 1 in saatler or saat + 1 in saatler:
            puan += 40; gerekce.append("okulda (komşu saatte dersi var)")
        elif saatler:
            puan += 25; gerekce.append("o gün dersi var")
        else:
            gerekce.append("o gün dersi yok")
        if oid in sinifa_giren:
            puan += 20; gerekce.append("sınıfı tanıyor")
        if brans and (o["brans"] or "").casefold() in (brans.casefold(), asil_brans.casefold()):
            puan += 15; gerekce.append("aynı branş")
        n = ay_ikame.get(oid, 0)
        puan -= 3 * n
        if n:
            gerekce.append(f"bu ay {n} ikame")
        yuk = int(hafta.get(oid, {}).get("girilen", 0))
        sinir = min(HAFTALIK_SINIR, (o["maas_saat"] or 0) + (o["ucretli_saat"] or 0) or HAFTALIK_SINIR)
        if yonetici_mi(o["gorev"]):
            sinir = min(sinir, YONETICI_SINIR)
        asar = yuk + 1 > sinir
        if asar:
            puan -= 100; gerekce.append(f"haftalık sınırı aşar ({yuk}/{sinir})")
        sonuc.append({"ogretmen_id": oid, "ad": o["ad"], "brans": o["brans"] or "", "puan": puan, "gerekce": ", ".join(gerekce),
                      "hafta_yuk": yuk, "sinir": sinir, "asar": asar})
    return sorted(sonuc, key=lambda x: (-x["puan"], x["ad"]))


def ikame_ata(con, k, sube_id, tarih, saat, sinif_id, asil_id, islem, ikame_id=None):
    _sube_denetle(con, k, sube_id)
    tarih, saat = _tarih(tarih), int(saat)
    _kesin_denetle(con, sube_id, tarih)
    if islem not in IKAME_ISLEMLERI:
        raise Hata("İşlemi seçin.")
    bos = bos_dersler(con, sube_id, tarih)
    hedef = bos[(bos["saat"] == saat) & (bos["sinif_id"] == sinif_id) & (bos["asil_id"] == asil_id)]
    if hedef.empty:
        raise Hata("Bu ders o gün boş görünmüyor (öğretmenin yokluk kaydı yok ya da program değişmiş).")
    if islem == "ikame" and not ikame_id:
        raise Hata("Derse girecek öğretmeni seçin.")
    if islem == "bos":
        ikame_id = None
    if ikame_id:
        uygun = {a["ogretmen_id"] for a in ikame_adaylari(con, sube_id, tarih, saat, sinif_id, asil_id)}
        mevcut = con.execute("SELECT ikame_id FROM eg_ikame WHERE sube_id = ? AND tarih = ? AND saat = ? AND sinif_id = ? AND asil_id = ?",
                             [sube_id, tarih, saat, sinif_id, asil_id]).fetchone()
        if ikame_id not in uygun and not (mevcut and mevcut[0] == ikame_id):
            raise Hata("Seçilen öğretmen o saatte uygun değil (dersi, başka ikamesi, yokluğu ya da kapalı saati var).")
    con.execute("INSERT INTO eg_ikame (sube_id, tarih, saat, sinif_id, ders_id, asil_id, islem, ikame_id, kullanici, zaman) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?) "
                "ON CONFLICT(sube_id, tarih, saat, sinif_id, asil_id) DO UPDATE SET islem = excluded.islem, ikame_id = excluded.ikame_id, "
                "kullanici = excluded.kullanici, zaman = excluded.zaman",
                [sube_id, tarih, saat, sinif_id, int(hedef["ders_id"].iloc[0]), asil_id, islem, ikame_id, k["ad"], kv.simdi()])
    kv.gunluk(con, k["ad"], "İkame işlendi", f"{tarih} {saat + 1}. saat · sınıf #{sinif_id}", None, IKAME_ISLEMLERI[islem] + (f" (öğretmen #{ikame_id})" if ikame_id else ""))
    con.commit()


def ikame_kaldir(con, k, sube_id, tarih, saat, sinif_id, asil_id):
    _sube_denetle(con, k, sube_id)
    _kesin_denetle(con, sube_id, tarih)
    con.execute("DELETE FROM eg_ikame WHERE sube_id = ? AND tarih = ? AND saat = ? AND sinif_id = ? AND asil_id = ?", [sube_id, _tarih(tarih), int(saat), sinif_id, asil_id])
    kv.gunluk(con, k["ad"], "İkame işlemi geri alındı", f"{_tarih(tarih)} {int(saat) + 1}. saat · sınıf #{sinif_id}")
    con.commit()


def toplu_ikame(con, k, sube_id, asil_id, baslangic, bitis, ikame_id):
    _sube_denetle(con, k, sube_id)
    _kesin_denetle(con, sube_id, baslangic, bitis)
    g, son, atanan, kalan = _gun(baslangic), _gun(bitis), 0, 0
    if (son - g).days > 120:
        raise Hata("Toplu atama en çok 120 günlük aralık için yapılır.")
    while g <= son:
        bos = bos_dersler(con, sube_id, g)
        for r in bos[(bos["asil_id"] == asil_id) & bos["islem"].isna()].itertuples():
            try:
                ikame_ata(con, k, sube_id, g, r.saat, r.sinif_id, asil_id, "ikame", ikame_id)
                atanan += 1
            except Hata:
                kalan += 1
        g += timedelta(days=1)
    return atanan, kalan


def gunluk_cizelge_bloklari(con, sube_id, tarih):
    tarih = _tarih(tarih)
    bos = bos_dersler(con, sube_id, tarih)
    okul = con.execute("SELECT COALESCE(okul_adi, ad) FROM subeler WHERE id = ?", [sube_id]).fetchone()[0]
    zb = zil_bul(con, sube_id)
    B = lambda m: {"m": m, "b": True}
    satirlar = [[B("Saat"), B("Sınıf"), B("Ders"), B("Gelmeyen öğretmen"), B("Derse girecek / sonuç"), B("İmza")]]
    for r in bos.itertuples():
        sonuc = (r.ikame or "") if r.islem == "ikame" else ("Etüt" + (f" – {r.ikame}" if r.ikame else "") if r.islem == "etut"
                                                            else "Boş geçecek" if r.islem == "bos" else "— atanmadı —")
        satirlar.append([f"{r.saat + 1}. ({zb(r.sinif_id, r.saat)[0]})" if zb(r.sinif_id, r.saat)[0] else str(r.saat + 1), r.sinif, r.ders, r.asil, sonuc, ""])
    return [("h", okul), ("h2", f"Günlük İkame Çizelgesi – {kv_tr(tarih)} {GUNLER[_gun(tarih).weekday()]}"),
            ("t", satirlar, [12, 10, 18, 22, 24, 14]) if len(satirlar) > 1 else ("p", "Bugün boş kalan ders yok."),
            ("imza", "", "Müdür Yardımcısı\nAdı-Soyadı:\nİmza:")]


def dusulen_turler(con):
    return {x.strip() for x in str(kv.ayar(con, "eg_dusulen_turler", "raporlu,ucretsiz")).split(",") if x.strip() in YOKLUK_TURLERI}


def ikame_ek_ders(con):
    return kv.ayar(con, "eg_ikame_ek_ders", "1") == "1"


class _GunTablosu(dict):
    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.disinda = {}


def gun_tablosu(con, sube_id, baslangic, bitis):
    baslangic, bitis = _tarih(baslangic), _tarih(bitis)
    G = gun_sayisi(con, sube_id)
    yarim = yarim_gun_saati(con, sube_id)
    tt = tatiller(con, sube_id, baslangic, bitis)
    yok = _yok_haritasi(con, sube_id, baslangic, bitis)
    dusulen = dusulen_turler(con)
    ogr = {r["id"]: r for r in con.execute("SELECT * FROM eg_ogretmenler WHERE sube_id = ?", [sube_id])}
    ikame, ikame_kayit = {}, {}
    if ikame_ek_ders(con):
        for r in con.execute("SELECT ikame_id, asil_id, sinif_id, tarih, saat FROM eg_ikame WHERE sube_id = ? AND islem = 'ikame' AND ikame_id IS NOT NULL "
                             "AND tarih BETWEEN ? AND ?", [sube_id, baslangic, bitis]):
            ikame_kayit.setdefault(r["tarih"], []).append(r)
    ek = {}
    for r in con.execute("SELECT ogretmen_id, tarih, SUM(saat) FROM eg_ek_saat WHERE sube_id = ? AND tarih BETWEEN ? AND ? GROUP BY 1, 2", [sube_id, baslangic, bitis]):
        ek[(r[0], r[1])] = r[2]
    nb = _nobet_haritasi(con, sube_id, baslangic, bitis, yok)
    onbellek, sonuc = {}, _GunTablosu()
    szil = sinif_zilleri(con, sube_id)
    g = _gun(baslangic)
    while g <= _gun(bitis):
        t, hg = g.isoformat(), g.weekday()
        pid = gecerli_program(con, sube_id, t)
        if pid not in onbellek:
            plan = {}
            if pid is not None:
                for r in con.execute("SELECT ogretmen_id, sinif_id, gun, saat, uzunluk FROM eg_kartlar WHERE program_id = ? AND gun IS NOT NULL", [pid]):
                    for i in range(r["uzunluk"]):
                        plan.setdefault((r["ogretmen_id"], r["gun"]), set()).add((r["saat"] + i, szil.get(r["sinif_id"], 0)))
                        plan.setdefault(("sinif", r["ogretmen_id"], r["gun"]), set()).add((r["saat"] + i, r["sinif_id"]))
            onbellek[pid] = {a: (sorted(s_ for s_, _ in v) if a[0] != "sinif" else v) for a, v in plan.items()}
        plan = onbellek[pid]
        tatil = tt.get(t, (None,))[0]
        for r in ikame_kayit.get(t, ()):
            ders_var = (hg < G and tatil != "T" and (tatil != "K" or r["saat"] < yarim)
                        and (r["saat"], r["sinif_id"]) in plan.get(("sinif", r["asil_id"], hg), ()))
            if ders_var and not _yok_turu(yok.get((r["ikame_id"], t)), r["saat"]):
                ikame[(r["ikame_id"], t)] = ikame.get((r["ikame_id"], t), 0) + 1
        for oid, o in ogr.items():
            if (o["giris"] and t < o["giris"]) or (o["cikis"] and t > o["cikis"]):
                if hg < G and plan.get((oid, hg)):
                    sonuc.disinda[(oid, t)] = len(plan[(oid, hg)])
                continue
            saatler = plan.get((oid, hg), [])
            tatil_saat = 0
            if hg >= G:
                kod, saatler = "H", []
            elif tatil == "T":
                kod, tatil_saat, saatler = "T", len(saatler), []
            elif tatil == "K":
                kalan_ = [s for s in saatler if s < yarim]
                kod, tatil_saat, saatler = "K", len(saatler) - len(kalan_), kalan_
            else:
                kod = "N"
            kayip = dus = 0
            turler = set()
            for s in saatler:
                tur = _yok_turu(yok.get((oid, t)), s)
                if tur:
                    kayip += 1; turler.add(tur)
                    dus += 1 if tur in dusulen else 0
            kayitlar = yok.get((oid, t))
            if kayitlar and kod == "N":
                tam = next((tur for sb, _, tur in kayitlar if sb is None), None)
                kod = YOKLUK_KODU[tam] if tam else ("Y" if turler else "N")
            ik, e, n_ = ikame.get((oid, t), 0), ek.get((oid, t), 0), nb.get((oid, t), 0)
            if not (saatler or ik or e or n_ or kod != "N" or tatil_saat):
                continue
            sonuc[(oid, t)] = {"planli": len(saatler), "kayip": kayip, "dusulen": dus, "ikame": ik, "ek": e,
                               "girilen": len(saatler) - dus + ik + e, "kod": kod, "tatil_saat": tatil_saat, "nobet": n_}
        g += timedelta(days=1)
    return sonuc


def saat_ozeti(con, sube_id, baslangic, bitis):
    top = {}
    for (oid, _), v in gun_tablosu(con, sube_id, baslangic, bitis).items():
        t = top.setdefault(oid, {"planli": 0, "kayip": 0, "dusulen": 0, "ikame": 0, "ek": 0, "girilen": 0, "nobet": 0})
        for a in t:
            t[a] += v[a]
    return top


def ek_saat_yaz(con, k, sube_id, ogretmen_id, tarih, saat, tur="takviye", aciklama=None):
    _sube_denetle(con, k, sube_id)
    if tur not in ("takviye", "duzeltme"):
        raise Hata("Tür geçersiz.")
    saat = _sayi(saat, 0, "Saat", -14 if tur == "duzeltme" else 0, 14)
    tarih = _tarih(tarih)
    _kesin_denetle(con, sube_id, tarih)
    _gecmis_denetle(k, tarih, "Ek saat tarihi")
    if not con.execute("SELECT 1 FROM eg_ogretmenler WHERE id = ? AND sube_id = ?", [ogretmen_id, sube_id]).fetchone():
        raise Hata("Öğretmen bulunamadı.")
    eski = con.execute("SELECT COALESCE(SUM(saat), 0) FROM eg_ek_saat WHERE sube_id = ? AND ogretmen_id = ? AND tarih = ? AND tur = ?",
                       [sube_id, ogretmen_id, tarih, tur]).fetchone()[0]
    con.execute("DELETE FROM eg_ek_saat WHERE sube_id = ? AND ogretmen_id = ? AND tarih = ? AND tur = ?", [sube_id, ogretmen_id, tarih, tur])
    if saat:
        con.execute("INSERT INTO eg_ek_saat (sube_id, ogretmen_id, tarih, saat, tur, aciklama, kullanici, zaman) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                    [sube_id, ogretmen_id, tarih, saat, tur, _temiz(aciklama, 60), k["ad"], kv.simdi()])
    kv.gunluk(con, k["ad"], "Ek ders saati girildi", f"öğretmen #{ogretmen_id} · {tarih}", f"{eski} saat", f"{saat} saat ({tur})")
    con.commit()


def _yarim_yukari(x):
    return int(math.floor(x + 0.5 + 1e-9))


def hafta_ek_dersi(tablo, oid, gunler, maas, ay=None, donuk_pay=None):
    h = [tablo.get((oid, t), {}) for t in gunler]
    girilen = sum(v.get("girilen", 0) for v in h)
    disinda = sum(getattr(tablo, "disinda", {}).get((oid, t), 0) for t in gunler)
    mazeretli = sum(v.get("tatil_saat", 0) + v.get("dusulen", 0) for v in h) + disinda
    planli = sum(v.get("planli", 0) + v.get("tatil_saat", 0) for v in h) + disinda
    etkin_maas = maas if not planli else maas * max(0.0, 1 - mazeretli / planli)
    ek = max(0, _yarim_yukari(girilen - etkin_maas))
    if ay is not None and donuk_pay is not None and any(t[:7] == ay for t in gunler):
        return ek - int(donuk_pay)
    if ay is None or not ek:
        return ek
    aylar = sorted({t[:7] for t in gunler})
    if len(aylar) == 1:
        return ek if aylar[0] == ay else 0
    g_ilk = sum(v.get("girilen", 0) for t, v in zip(gunler, h) if t[:7] == aylar[0])
    pay_ilk = _yarim_yukari(ek * g_ilk / girilen) if girilen else 0
    return pay_ilk if ay == aylar[0] else (ek - pay_ilk if ay == aylar[-1] else 0)


_AY_ADLARI = ["Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık"]


def _kesin_denetle(con, sube_id, bas, bit=None):
    bas = _tarih(bas)
    bit = bit if bit == "9999-12-31" else _tarih(bit or bas)
    r = con.execute("SELECT ay FROM eg_puantaj_kesin WHERE sube_id = ? AND ay BETWEEN ? AND ? ORDER BY ay LIMIT 1",
                    [sube_id, bas[:7], bit[:7]]).fetchone()
    if r:
        raise Hata(f"{_AY_ADLARI[int(r['ay'][5:7]) - 1]} {r['ay'][:4]} puantajı kesinleştirildi; o aya ait kayıt değiştirilemez. "
                   "Düzeltme gerekiyorsa Yönetici “Puantaj” sekmesinden kesinleştirmeyi kaldırır.")


def puantaj_kesin(con, sube_id, ay):
    r = con.execute("SELECT zaman, kullanici FROM eg_puantaj_kesin WHERE sube_id = ? AND ay = ?", [sube_id, str(ay)[:7]]).fetchone()
    return dict(r) if r else None


def puantaj_kesinlestir(con, k, sube_id, ay):
    kv.izin_iste(k, "egitim_ucret")
    ay = str(ay)[:7]
    if ay > date.today().isoformat()[:7]:
        raise Hata("Gelecek ayın puantajı kesinleştirilemez.")
    if puantaj_kesin(con, sube_id, ay):
        raise Hata("Bu ayın puantajı zaten kesinleştirildi.")
    p = puantaj(con, sube_id, ay)
    con.execute("INSERT INTO eg_puantaj_kesin (sube_id, ay, veri, zaman, kullanici) VALUES (?, ?, ?, ?, ?)",
                [sube_id, ay, json.dumps(p, ensure_ascii=False, default=str), kv.simdi(), k["ad"]])
    kv.gunluk(con, k["ad"], "Puantaj kesinleştirildi", f"şube #{sube_id} · {ay}", None, f"{len(p['satirlar'])} öğretmen")
    con.commit()


def puantaj_kesin_kaldir(con, k, sube_id, ay, neden):
    kv.izin_iste(k, "yonetim_yaz"); kv.modul_gerekli(2)
    if not str(neden or "").strip():
        raise Hata("Kesinleştirmeyi kaldırma nedenini yazın.")
    con.execute("INSERT INTO eg_puantaj_kesin_eski (sube_id, ay, veri, zaman, kullanici, kaldiran, kaldirma_zaman, neden) "
                "SELECT sube_id, ay, veri, zaman, kullanici, ?, ?, ? FROM eg_puantaj_kesin WHERE sube_id = ? AND ay = ?",
                [k["ad"], kv.simdi(), str(neden).strip()[:200], sube_id, str(ay)[:7]])
    cur = con.execute("DELETE FROM eg_puantaj_kesin WHERE sube_id = ? AND ay = ?", [sube_id, str(ay)[:7]])
    if not cur.rowcount:
        raise Hata("Bu ayın puantajı kesinleştirilmemiş.")
    kv.gunluk(con, k["ad"], "Puantaj kesinleştirmesi kaldırıldı", f"şube #{sube_id} · {str(ay)[:7]}", None, str(neden).strip()[:200])
    con.commit()


def puantaj_onceki_kesinler(con, sube_id, ay):
    sonuc = []
    for r in con.execute("SELECT * FROM eg_puantaj_kesin_eski WHERE sube_id = ? AND ay = ? ORDER BY id DESC", [sube_id, str(ay)[:7]]).fetchall():
        p = json.loads(r["veri"])
        sonuc.append({"zaman": r["zaman"], "kullanici": r["kullanici"], "kaldiran": r["kaldiran"], "kaldirma_zaman": r["kaldirma_zaman"], "neden": r["neden"],
                      "ek": {s.get("id"): (s.get("ad"), s.get("ek_toplam")) for s in p.get("satirlar", [])}})
    return sonuc


def puantaj(con, sube_id, ay):
    if not re.fullmatch(r"\d{4}-\d{2}", str(ay)):
        raise Hata("Ay 2026-11 biçiminde olmalı.")
    r_ = con.execute("SELECT veri, zaman, kullanici FROM eg_puantaj_kesin WHERE sube_id = ? AND ay = ?", [sube_id, ay]).fetchone()
    if r_:
        p_ = json.loads(r_["veri"])
        p_["kesin"] = {"zaman": r_["zaman"], "kullanici": r_["kullanici"]}
        return p_
    y, m = int(ay[:4]), int(ay[5:7])
    ilk, son = date(y, m, 1), date(y, m, calendar.monthrange(y, m)[1])
    pzt, paz = ilk - timedelta(days=ilk.weekday()), son + timedelta(days=6 - son.weekday())
    tablo = gun_tablosu(con, sube_id, pzt, paz)
    haftalar, g = [], pzt
    while g <= paz:
        gunler = [(g + timedelta(days=i)).isoformat() for i in range(7)]
        haftalar.append({"bas": gunler[0], "bit": gunler[6], "gunler": [t for t in gunler if t[:7] == ay], "tam": gunler,
                         "bu_ay": gunler[6][:7] == ay})
        g += timedelta(days=7)
    haftalar = [h for h in haftalar if h["gunler"]]
    donuk_paylar = {}
    for h in haftalar:
        for oteki in sorted({t[:7] for t in h["tam"]} - {ay}):
            kesin = con.execute("SELECT veri FROM eg_puantaj_kesin WHERE sube_id = ? AND ay = ?", [sube_id, oteki]).fetchone()
            if kesin:
                kp = json.loads(kesin["veri"])
                sira = next((i for i, kh in enumerate(kp.get("haftalar", [])) if kh.get("bas") == h["bas"]), None)
                if sira is not None:
                    donuk_paylar[h["bas"]] = {x["id"]: int(x["hafta_ek"][sira]) for x in kp.get("satirlar", []) if sira < len(x.get("hafta_ek", []))}
    ay_gunleri = [(ilk + timedelta(days=i)).isoformat() for i in range((son - ilk).days + 1)]
    satirlar, gunluk = [], {t: 0 for t in ay_gunleri}
    maaslar = maas_gecmisi(con, sube_id)
    for o in con.execute("SELECT * FROM eg_ogretmenler WHERE sube_id = ? ORDER BY CASE tur WHEN 'kadrolu' THEN 0 ELSE 1 END, ad", [sube_id]).fetchall():
        hafta_gunleri = [t for h in haftalar for t in h["tam"]]
        if not o["aktif"] and not any(tablo.get((o["id"], t), {}).get("girilen") or tablo.get((o["id"], t), {}).get("nobet")
                                      or tablo.get((o["id"], t), {}).get("kod") not in (None, "N", "H", "T")
                                      for t in hafta_gunleri):
            continue
        ilk_h = min(h["tam"][0] for h in haftalar if h["bu_ay"]) if any(h["bu_ay"] for h in haftalar) else ilk.isoformat()
        if (o["giris"] and o["giris"] > son.isoformat()) or (o["cikis"] and o["cikis"] < min(ilk_h, ilk.isoformat())):
            continue
        gun = {t: tablo[(o["id"], t)] for t in ay_gunleri if (o["id"], t) in tablo}
        hafta_ek, ek_toplam = [], 0
        for h in haftalar:
            donuk = donuk_paylar.get(h["bas"])
            e = hafta_ek_dersi(tablo, o["id"], h["tam"], hafta_maasi(maaslar.get(o["id"]), o["maas_saat"], h["tam"][0]), ay,
                               None if donuk is None else donuk.get(o["id"], 0))
            hafta_ek.append(e); ek_toplam += e
        for t, v in gun.items():
            gunluk[t] += v["girilen"]
        satirlar.append({"id": o["id"], "ad": o["ad"], "gorev": o["gorev"] or o["brans"] or "", "brans": o["brans"] or "", "tur": o["tur"],
                         "maas_saat": int(o["maas_saat"] or 0), "ucretli_saat": int(o["ucretli_saat"] or 0), "ucret": int(o["ek_ders_ucret"] or 0),
                         "gun": gun, "hafta_ek": hafta_ek, "ek_toplam": ek_toplam, "girilen": sum(v["girilen"] for v in gun.values()),
                         "ikame": sum(v["ikame"] for v in gun.values()), "kayip": sum(v["kayip"] for v in gun.values()),
                         "dusulen": sum(v["dusulen"] for v in gun.values()),
                         "nobet": sum(v.get("nobet", 0) for v in gun.values()),
                         "odenecek": ek_toplam + sum(v.get("nobet", 0) for v in gun.values())})
    return {"ay": ay, "gunler": ay_gunleri, "haftalar": haftalar, "satirlar": satirlar, "gunluk_toplam": gunluk}


KOD_RENK = {"R": "#f8c9c9", "S": "#cfe3f8", "İ": "#e3d5f5", "V": "#d5efe0", "E": "#f5d9b8", "Y": "#f5efb8", "T": "#e6d6d6", "K": "#f0d0a0", "H": "#efe6e1"}


GIZLI_KOD = {"R": "Y", "S": "Y", "İ": "Y", "V": "Y", "E": "Y"}


def puantaj_html(p, tatil_adlari=None, gizli=False, haftalar=None, aciklama=True):
    e = html.escape
    kd_ = (lambda k_: GIZLI_KOD.get(k_, k_)) if gizli else (lambda k_: k_)
    st = "border:1px solid #999;padding:2px 4px;text-align:center;color:#111"
    ust = [f"<th rowspan='2' style='{st};background:#eee;text-align:left'>Personel</th><th rowspan='2' style='{st};background:#eee'>Görev</th>"
           f"<th rowspan='2' style='{st};background:#eee'>Maaş + ders<br>karşılığı</th>"]
    alt = []
    sec = list(range(len(p["haftalar"]))) if haftalar is None else list(haftalar)
    son = not sec or sec[-1] == len(p["haftalar"]) - 1
    for i, h in [(n + 1, p["haftalar"][n]) for n in sec]:
        ust.append(f"<th colspan='{len(h['gunler']) + 1}' style='{st};background:#e4e9f5'>{'Kırık hafta' if len(h['gunler']) < 7 else str(i) + '. hafta'}</th>")
        for t in h["gunler"]:
            g = date.fromisoformat(t)
            alt.append(f"<th style='{st};background:{'#ead9cf' if g.weekday() >= 5 else '#f6f6f6'};font-weight:normal'>{g.day}<br><span style='font-size:9px'>{GUN_KISA[g.weekday()]}</span></th>")
        alt.append(f"<th style='{st};background:#dbe7ff'>Ek</th>")
    nobetli = any(s.get("nobet") for s in p["satirlar"])
    ust.append((f"<th rowspan='2' style='{st};background:#eee'>Girilen<br>saat</th><th rowspan='2' style='{st};background:#eee'>Ek ders<br>toplamı</th>" if son else "")
               + (f"<th rowspan='2' style='{st};background:#eee'>Nöbet<br>saati</th><th rowspan='2' style='{st};background:#eee'>Ödenecek<br>ek ders</th>"
                  if nobetli and son else "")
               + f"<th rowspan='2' style='{st};background:#eee'>İmza</th>")
    g_ = ["<div style='overflow-x:auto'><table style='border-collapse:collapse;font-size:11px;white-space:nowrap'>",
          "<thead><tr>" + "".join(ust) + "</tr><tr>" + "".join(alt) + "</tr></thead><tbody>"]
    for s in p["satirlar"]:
        h_ = [f"<td style='{st};text-align:left;font-weight:bold'>{e(s['ad'])}</td><td style='{st}'>{e(s['gorev'])}</td>"
              f"<td style='{st}'>{s['maas_saat']}+{s['ucretli_saat']}</td>"]
        for h, ek in [(p["haftalar"][n], s["hafta_ek"][n]) for n in sec]:
            for t in h["gunler"]:
                v = s["gun"].get(t)
                if v is None:
                    h_.append(f"<td style='{st};color:#bbb'>·</td>")
                elif v["kod"] in ("H", "T"):
                    h_.append(f"<td style='{st};background:{KOD_RENK[v['kod']]}'>{v['kod'] if v['kod'] == 'T' else ''}</td>")
                else:
                    ic = str(v["girilen"]) + (f"<sup>{kd_(v['kod'])}</sup>" if v["kod"] != "N" else "") \
                        + (f"<span style='font-size:8px;color:#444'> +{v['nobet']}n</span>" if v.get("nobet") else "")
                    h_.append(f"<td style='{st};background:{KOD_RENK.get(kd_(v['kod']), '#fff')}'>{ic}</td>")
            h_.append(f"<td style='{st};background:#eef3ff;font-weight:bold'>{'–' if ek is None else ek}</td>")
        h_.append((f"<td style='{st}'>{s['girilen']}</td><td style='{st};font-weight:bold'>{s['ek_toplam']}</td>" if son else "")
                  + (f"<td style='{st}'>{s.get('nobet', 0)}</td><td style='{st};font-weight:bold'>{s.get('odenecek', s['ek_toplam'])}</td>" if nobetli and son else "")
                  + f"<td style='{st};min-width:60px'>&nbsp;</td>")
        g_.append("<tr>" + "".join(h_) + "</tr>")
    top = [f"<td colspan='3' style='{st};text-align:right;font-weight:bold;background:#eee'>Günlük toplam</td>"]
    for h in [p["haftalar"][n] for n in sec]:
        top += [f"<td style='{st};background:#eee'>{p['gunluk_toplam'][t] or ''}</td>" for t in h["gunler"]] + [f"<td style='{st};background:#eee'></td>"]
    top.append((f"<td style='{st};background:#eee;font-weight:bold'>{sum(s['girilen'] for s in p['satirlar'])}</td>"
                f"<td style='{st};background:#eee;font-weight:bold'>{sum(s['ek_toplam'] for s in p['satirlar'])}</td>" if son else "")
               + (f"<td style='{st};background:#eee;font-weight:bold'>{sum(s.get('nobet', 0) for s in p['satirlar'])}</td>"
                  f"<td style='{st};background:#eee;font-weight:bold'>{sum(s.get('odenecek', s['ek_toplam']) for s in p['satirlar'])}</td>" if nobetli and son else "")
               + f"<td style='{st};background:#eee'></td>")
    g_.append("<tr>" + "".join(top) + "</tr></tbody></table></div>")
    if not aciklama:
        return "".join(g_)
    g_.append("<div style='font-size:11px;margin-top:6px'>" + " &nbsp; ".join(
        f"<span style='background:{KOD_RENK.get(k, '#fff')};color:#111;border:1px solid #999;padding:0 4px'>{k}</span> {e(a)}"
        for k, a in ({"Y": "Yok (izin, rapor, görev; tam gün ya da saatlik)", "T": "Resmî tatil", "K": "Yarım gün tatil", "H": "Hafta tatili"} if gizli else GUN_KODLARI).items()
        if k != "N")
        + " &nbsp; · &nbsp; Kırık haftanın ek dersi girilen saat oranında iki aya bölünür. Tatil ve raporlu günde temel ücret sürer, o günün ek ders payı ödenmez."
        + (" &nbsp; · &nbsp; +n: o gün tutulan nöbet saati; nöbet ek ders ücretiyle, ek dersin üstüne ödenir (Ödenecek ek ders = ek ders + nöbet)." if nobetli else "")
        + "</div>")
    return "".join(g_)


def puantaj_sayfasi(p, okul, baslik="Puantaj", hazirlayan=None, kurallar=None):
    from datetime import datetime
    alt = f"Hazırlayan: {hazirlayan or '–'} · {datetime.now():%d.%m.%Y %H:%M}" + (f" · {kurallar}" if kurallar else "")
    ay = f"{p['ay'][5:7]}/{p['ay'][:4]}"
    n = len(p["haftalar"])
    bolum = [list(range(0, (n + 1) // 2)), list(range((n + 1) // 2, n))] if n > 1 else [list(range(n))]
    gun = lambda t: f"{t[8:10]}.{t[5:7]}"
    parcalar = "".join(
        f"<div class='parca{' yeni' if i and len(p['satirlar']) > 10 else ''}'><h3>{html.escape(okul)} – {html.escape(baslik)} ({ay}) · {i + 1}. bölüm: "
        f"{gun(p['haftalar'][b[0]]['gunler'][0])} – {gun(p['haftalar'][b[-1]]['gunler'][-1])}{' ve ay toplamları' if i == len(bolum) - 1 else ''}</h3>"
        + puantaj_html(p, gizli=True, haftalar=b, aciklama=i == len(bolum) - 1) + "</div>" for i, b in enumerate(bolum))
    return ("<!DOCTYPE html><html lang='tr'><head><meta charset='utf-8'><title>" + html.escape(f"{baslik} {ay}") + "</title><style>"
            "@page{size:A4 landscape;margin:1cm}body{font-family:Arial,sans-serif;color:#000}h2{font-size:13pt;margin:0 0 6pt}"
            ".yazdir{position:fixed;top:8px;right:8px;padding:6px 14px}@media print{.yazdir{display:none}}table{font-size:8pt !important;width:100%}"
            "thead{display:table-header-group}tr{break-inside:avoid}th,td{padding:2px 1px !important}td:first-child{white-space:normal;min-width:3cm;max-width:5cm;"
            "padding-left:3px !important}td:nth-child(2){white-space:normal;max-width:3cm}td:last-child{min-width:2.2cm !important}.parca+.parca{margin-top:10pt}"
            ".parca.yeni{break-before:page}h3{font-size:10pt;margin:0 0 4pt;break-after:avoid}"
            "</style></head><body><button class='yazdir' onclick='window.print()'>Yazdır / PDF olarak kaydet</button>"
            + parcalar
            + f"<p style='font-size:8pt;margin-top:8pt'>{html.escape(alt)}</p></body></html>")


def puantaj_tablosu(p, ucretli=False, gizli=False):
    kod = lambda c: "yok" if gizli and (c in GIZLI_KOD or c == "Y") else c
    satirlar = []
    for s in p["satirlar"]:
        d = {"Personel": s["ad"], "Görev": s["gorev"], "Tür": OGRETMEN_TURLERI.get(s["tur"], s["tur"]), "Maaş karşılığı": s["maas_saat"],
             "Ücretli saat": s["ucretli_saat"]}
        for t in p["gunler"]:
            v = s["gun"].get(t)
            d[f"{int(t[8:10])}"] = "" if v is None else (v["kod"] if v["kod"] in ("H", "T") else (v["girilen"] if v["kod"] == "N" else f"{v['girilen']} {kod(v['kod'])}"))
        for i, ek in enumerate(s["hafta_ek"], 1):
            d[f"{i}. hafta ek"] = "" if ek is None else ek
        od = s.get("odenecek", s["ek_toplam"])
        d.update({"Girilen saat": s["girilen"], "İkame": s["ikame"], "Girilmeyen": s["kayip"], "Düşülen": s["dusulen"], "Ek ders saati": s["ek_toplam"],
                  "Nöbet saati": s.get("nobet", 0), "Ödenecek ek ders (ek ders + nöbet)": od})
        if ucretli:
            d["Saat ücreti (TL)"] = s["ucret"] / 100
            d["Ek ders tutarı (TL)"] = round(od * s["ucret"] / 100, 2)
        satirlar.append(d)
    return pd.DataFrame(satirlar)


def ders_saati_ozeti(con, sube_id, ay, ucretli=False):
    p = puantaj(con, sube_id, ay)
    pid = gecerli_program(con, sube_id, p["gunler"][-1]) or gecerli_program(con, sube_id, date.today())
    nob, _ = haftalik_nobet(con, sube_id, gecerli_nobet_cizelgesi(con, sube_id, p["gunler"][-1]) or gecerli_nobet_cizelgesi(con, sube_id, date.today()))
    haftalik = {}
    if pid:
        for r in con.execute("SELECT ogretmen_id, SUM(uzunluk) FROM eg_kartlar WHERE program_id = ? AND gun IS NOT NULL GROUP BY 1", [pid]):
            haftalik[r[0]] = r[1]
    satirlar = []
    for s in p["satirlar"]:
        h = int(haftalik.get(s["id"], 0))
        sinir = YONETICI_SINIR if yonetici_mi(s["gorev"]) else HAFTALIK_SINIR
        hn = int(nob.get(s["id"], 0))
        od = s.get("odenecek", s["ek_toplam"])
        d = {"Öğretmen": s["ad"], "Branş": s["brans"], "Tür": OGRETMEN_TURLERI.get(s["tur"], s["tur"]), "Anlaşma": f"{s['maas_saat']}+{s['ucretli_saat']}",
             "Programdaki haftalık saat": h, "Haftalık nöbet": hn, "Ay içinde girilen": s["girilen"], "İkame olarak": s["ikame"], "Girilmeyen": s["kayip"],
             "Ek ders saati": s["ek_toplam"], "Nöbet saati (ay)": s.get("nobet", 0), "Ödenecek ek ders": od,
             "Uyarı": (f"haftalık {sinir} saat sınırı aşılıyor" if h > sinir else f"nöbet dahil haftalık {NOBET_SINIR} saat aşılıyor" if h + hn > NOBET_SINIR
                       else "anlaşma saatinin üstünde" if h > s["maas_saat"] + s["ucretli_saat"] else "")}
        if ucretli:
            d["Saat ücreti (TL)"] = s["ucret"] / 100
            d["Ek ders tutarı (TL)"] = round(od * s["ucret"] / 100, 2)
        satirlar.append(d)
    return pd.DataFrame(satirlar)


def izin_ozeti(con, sube_id, baslangic, bitis):
    tablo = gun_tablosu(con, sube_id, baslangic, bitis)
    ogr = {r["id"]: r["ad"] for r in con.execute("SELECT id, ad FROM eg_ogretmenler WHERE sube_id = ?", [sube_id])}
    top = {}
    ters = {v: k for k, v in YOKLUK_KODU.items()}
    for (oid, _), v in tablo.items():
        if v["kod"] in ters:
            d = top.setdefault(oid, {"gun": 0, "saat": 0})
            d["gun"] += 1; d[YOKLUK_TURLERI[ters[v["kod"]]]] = d.get(YOKLUK_TURLERI[ters[v["kod"]]], 0) + 1
        elif v["kod"] == "Y":
            top.setdefault(oid, {"gun": 0, "saat": 0})["saat"] += v["kayip"]
    return pd.DataFrame([{"Öğretmen": ogr.get(oid, "?"), "Tam gün": d["gun"], "Saatlik izin (ders saati)": d["saat"],
                          **{a: d.get(a, 0) for a in YOKLUK_TURLERI.values()}} for oid, d in sorted(top.items(), key=lambda x: ogr.get(x[0], ""))])


NOBET_ISLEMLERI = {"tutulmadi": "Nöbet tutulmadı", "ikame": "Yerine başka öğretmen tuttu"}
NOBET_SINIR = 45


def nobet_saati_ayari(con, sube_id):
    try:
        n = int(float(str(kv.ayar(con, f"eg_nobet_saat|{sube_id}", "")).replace(",", ".")))
    except (TypeError, ValueError):
        return None
    return n if n > 0 else None


def nobet_saati_yaz(con, k, sube_id, saat):
    _sube_denetle(con, k, sube_id)
    saat = _sayi(saat, None, "Bir günlük nöbetin ders saati", 1, 12)
    kv.ayar_yaz(con, f"eg_nobet_saat|{sube_id}", saat, k["ad"])


def nobet_yerleri(con, sube_id, hepsi=False):
    return pd.read_sql_query("SELECT id, ad, saat, sira, aktif FROM eg_nobet_yer WHERE sube_id = ?" + ("" if hepsi else " AND aktif = 1")
                             + " ORDER BY sira, id", con, params=[sube_id])


def nobet_yerleri_kaydet(con, k, sube_id, satirlar):
    _sube_denetle(con, k, sube_id)
    eklenen = guncellenen = 0
    adlar, hazir = set(), []
    for i, s in enumerate(satirlar):
        ad = _temiz(s.get("ad"), 40)
        if not ad:
            continue
        if ad.casefold() in adlar:
            raise Hata(f"“{ad}” nöbet yeri iki kez yazılmış.")
        adlar.add(ad.casefold())
        saat = _sayi(s.get("saat"), None, f"{ad}: nöbet saati", 1, 12)
        aktif = 0 if s.get("aktif") in (False, 0, "0") else 1
        yid = s.get("id")
        yid = None if yid is None or (isinstance(yid, float) and math.isnan(yid)) else int(yid)
        if yid is not None and not con.execute("SELECT 1 FROM eg_nobet_yer WHERE id = ? AND sube_id = ?", [yid, sube_id]).fetchone():
            raise Hata("Nöbet yeri bulunamadı.")
        hazir.append((yid, ad, saat, i, aktif))
    eski = {r["id"]: r["ad"].casefold() for r in con.execute("SELECT id, ad FROM eg_nobet_yer WHERE sube_id = ?", [sube_id])}
    dokunulan = {y[0] for y in hazir if y[0] is not None}
    for yid_, ad_ in eski.items():
        if yid_ not in dokunulan and ad_ in adlar:
            raise Hata("Bu adla bir nöbet yeri zaten var.")
    for yid, ad, saat, i, aktif in hazir:
        if yid is not None:
            con.execute("UPDATE eg_nobet_yer SET ad = ?, saat = ?, sira = ?, aktif = ? WHERE id = ?", [ad, saat, i, aktif, yid])
            guncellenen += 1
        else:
            con.execute("INSERT INTO eg_nobet_yer (sube_id, ad, saat, sira, aktif) VALUES (?, ?, ?, ?, ?)", [sube_id, ad, saat, i, aktif])
            eklenen += 1
    kv.gunluk(con, k["ad"], "Nöbet yerleri kaydedildi", f"şube #{sube_id}", None, f"{eklenen} yeni, {guncellenen} güncellendi")
    con.commit()
    return eklenen, guncellenen


def nobet_cizelgeleri(con, sube_id):
    return pd.read_sql_query(
        "SELECT c.*, (SELECT COUNT(*) FROM eg_nobet n WHERE n.cizelge_id = c.id) AS nobet FROM eg_nobet_cizelge c WHERE c.sube_id = ? "
        "ORDER BY CASE c.durum WHEN 'taslak' THEN 0 ELSE 1 END, c.baslangic DESC, c.id DESC", con, params=[sube_id])


def _nobet_cizelge(con, cid, taslak=False):
    c = con.execute("SELECT * FROM eg_nobet_cizelge WHERE id = ?", [cid]).fetchone()
    if not c:
        raise Hata("Nöbet çizelgesi bulunamadı.")
    if taslak and c["durum"] != "taslak":
        raise Hata("Yayındaki nöbet çizelgesi değiştirilmez (geçmiş haftaların puantajı ona bağlıdır). Kopyasını alıp taslakta düzenleyin, sonra yayınlayın.")
    return c


def nobet_cizelge_olustur(con, k, sube_id, ad, kaynak_id=None):
    _sube_denetle(con, k, sube_id)
    ad = _temiz(ad, 60)
    if not ad:
        raise Hata("Çizelgeye bir ad verin (örn. 2026–27 1. dönem nöbet çizelgesi).")
    if kaynak_id is not None and _nobet_cizelge(con, kaynak_id)["sube_id"] != sube_id:
        raise Hata("Kopyalanacak çizelge bu okulun değil.")
    con.execute("INSERT INTO eg_nobet_cizelge (sube_id, ad, durum, olusturan, zaman) VALUES (?, ?, 'taslak', ?, ?)", [sube_id, ad, k["ad"], kv.simdi()])
    cid = con.execute("SELECT last_insert_rowid()").fetchone()[0]
    if kaynak_id is not None:
        con.execute("INSERT INTO eg_nobet (cizelge_id, gun, yer_id, ogretmen_id) SELECT ?, gun, yer_id, ogretmen_id FROM eg_nobet WHERE cizelge_id = ?",
                    [cid, kaynak_id])
    kv.gunluk(con, k["ad"], "Nöbet çizelgesi taslağı açıldı", f"çizelge #{cid}", None, f"kopya: #{kaynak_id}" if kaynak_id else None)
    con.commit()
    return cid


def nobet_cizelge_sil(con, k, cid):
    c = _nobet_cizelge(con, cid, taslak=True)
    _sube_denetle(con, k, c["sube_id"])
    con.execute("DELETE FROM eg_nobet WHERE cizelge_id = ?", [cid])
    con.execute("DELETE FROM eg_nobet_cizelge WHERE id = ?", [cid])
    kv.gunluk(con, k["ad"], "Nöbet çizelgesi taslağı silindi", f"çizelge #{cid}")
    con.commit()


def nobet_cizelge_oku(con, cid):
    d = {}
    for r in con.execute("SELECT gun, yer_id, ogretmen_id FROM eg_nobet WHERE cizelge_id = ? ORDER BY gun, yer_id, ogretmen_id", [cid]):
        d.setdefault((r["gun"], r["yer_id"]), []).append(r["ogretmen_id"])
    return d


def nobet_cizelge_yaz(con, k, cid, nobetler):
    c = _nobet_cizelge(con, cid, taslak=True)
    sube_id = c["sube_id"]
    _sube_denetle(con, k, sube_id)
    G = gun_sayisi(con, sube_id)
    yerler = {r["id"]: r["ad"] for r in con.execute("SELECT id, ad FROM eg_nobet_yer WHERE sube_id = ?", [sube_id])}
    ogr = {r["id"]: r["ad"] for r in con.execute("SELECT id, ad FROM eg_ogretmenler WHERE sube_id = ?", [sube_id])}
    satirlar, gunde = [], {}
    for (g, y), liste_ in nobetler.items():
        g, y = int(g), int(y)
        if not 0 <= g < G:
            raise Hata("Gün geçersiz.")
        if y not in yerler:
            raise Hata("Nöbet yeri bulunamadı.")
        for o in dict.fromkeys(int(x) for x in liste_ or ()):
            if o not in ogr:
                raise Hata("Öğretmen bulunamadı.")
            if (o, g) in gunde:
                raise Hata(f"{ogr[o]} {GUNLER[g]} günü iki yere yazılmış ({yerler[gunde[(o, g)]]} ve {yerler[y]}); bir öğretmen aynı gün tek yerde nöbet tutar.")
            gunde[(o, g)] = y
            satirlar.append((cid, g, y, o))
    con.execute("DELETE FROM eg_nobet WHERE cizelge_id = ?", [cid])
    con.executemany("INSERT INTO eg_nobet (cizelge_id, gun, yer_id, ogretmen_id) VALUES (?, ?, ?, ?)", satirlar)
    kv.gunluk(con, k["ad"], "Nöbet çizelgesi kaydedildi", f"çizelge #{cid}", None, f"{len(satirlar)} nöbet")
    con.commit()
    return len(satirlar)


def nobet_yayinla(con, k, cid, baslangic):
    c = _nobet_cizelge(con, cid, taslak=True)
    _sube_denetle(con, k, c["sube_id"])
    baslangic = _tarih(baslangic)
    _kesin_denetle(con, c["sube_id"], baslangic, "9999-12-31")
    _gecmis_denetle(k, baslangic, "Nöbet çizelgesinin başlangıç tarihi")
    if _gun(baslangic).weekday() != 0:
        raise Hata("Nöbet çizelgesi haftanın ilk günü (Pazartesi) başlamalı; puantaj haftalık hesaplanır.")
    if con.execute("SELECT 1 FROM eg_nobet_cizelge WHERE sube_id = ? AND durum = 'yayinda' AND baslangic = ?", [c["sube_id"], baslangic]).fetchone():
        raise Hata("Bu tarihte başlayan bir nöbet çizelgesi zaten yayında.")
    if not con.execute("SELECT 1 FROM eg_nobet WHERE cizelge_id = ?", [cid]).fetchone():
        raise Hata("Çizelgede nöbet yok.")
    con.execute("UPDATE eg_nobet_cizelge SET durum = 'yayinda', baslangic = ? WHERE id = ?", [baslangic, cid])
    kv.gunluk(con, k["ad"], "Nöbet çizelgesi yayınlandı", f"çizelge #{cid}", None, f"{baslangic} tarihinden itibaren")
    con.commit()


def gecerli_nobet_cizelgesi(con, sube_id, tarih):
    r = con.execute("SELECT id FROM eg_nobet_cizelge WHERE sube_id = ? AND durum = 'yayinda' AND baslangic <= ? ORDER BY baslangic DESC, id DESC LIMIT 1",
                    [sube_id, _tarih(tarih)]).fetchone()
    return r[0] if r else None


def _nobet_yer_saatleri(con, sube_id):
    ayar = nobet_saati_ayari(con, sube_id)
    return {r["id"]: (int(r["saat"]) if r["saat"] else ayar) for r in con.execute("SELECT id, saat FROM eg_nobet_yer WHERE sube_id = ?", [sube_id])}


def haftalik_nobet(con, sube_id, cid):
    ys = _nobet_yer_saatleri(con, sube_id)
    top, eksik = {}, 0
    if cid is None:
        return top, eksik
    for r in con.execute("SELECT yer_id, ogretmen_id FROM eg_nobet WHERE cizelge_id = ?", [cid]):
        s = ys.get(r["yer_id"])
        if s is None:
            eksik += 1
        else:
            top[r["ogretmen_id"]] = top.get(r["ogretmen_id"], 0) + s
    return top, eksik


def _nobet_listesi(con, sube_id, baslangic, bitis, yok=None):
    baslangic, bitis = _tarih(baslangic), _tarih(bitis)
    G = gun_sayisi(con, sube_id)
    tt = tatiller(con, sube_id, baslangic, bitis)
    yok = _yok_haritasi(con, sube_id, baslangic, bitis) if yok is None else yok
    ys = _nobet_yer_saatleri(con, sube_id)
    ogr = {r["id"]: (r["giris"], r["cikis"]) for r in con.execute("SELECT id, giris, cikis FROM eg_ogretmenler WHERE sube_id = ?", [sube_id])}
    islem = {(r["tarih"], r["yer_id"], r["asil_id"]): r for r in con.execute(
        "SELECT * FROM eg_nobet_islem WHERE sube_id = ? AND tarih BETWEEN ? AND ?", [sube_id, baslangic, bitis])}
    tam_yok = lambda oid, t: any(sb is None for sb, _, _ in yok.get((oid, t), ()))
    calisiyor = lambda oid, t: oid in ogr and not ((ogr[oid][0] and t < ogr[oid][0]) or (ogr[oid][1] and t > ogr[oid][1]))
    onbellek, sonuc = {}, []
    g = _gun(baslangic)
    while g <= _gun(bitis):
        t, hg = g.isoformat(), g.weekday()
        g += timedelta(days=1)
        if hg >= G or tt.get(t, (None,))[0] == "T":
            continue
        cid = gecerli_nobet_cizelgesi(con, sube_id, t)
        if cid is None:
            continue
        if cid not in onbellek:
            onbellek[cid] = nobet_cizelge_oku(con, cid)
        for (gun, yer), liste_ in onbellek[cid].items():
            if gun != hg:
                continue
            for asil in liste_:
                if not calisiyor(asil, t):
                    continue
                i = islem.get((t, yer, asil))
                isl, ik = (i["islem"], i["ikame_id"]) if i else (None, None)
                ay = tam_yok(asil, t)
                if isl == "ikame":
                    odenen = ik if ik and calisiyor(ik, t) and not tam_yok(ik, t) else None
                elif isl == "tutulmadi" or ay:
                    odenen = None
                else:
                    odenen = asil
                sonuc.append({"tarih": t, "yer_id": yer, "asil_id": asil, "saat": ys.get(yer), "islem": isl, "ikame_id": ik, "asil_yok": ay,
                              "odenen_id": odenen})
    return sonuc


def _nobet_haritasi(con, sube_id, baslangic, bitis, yok=None):
    h = {}
    for n in _nobet_listesi(con, sube_id, baslangic, bitis, yok):
        if n["odenen_id"] is not None and n["saat"]:
            a = (n["odenen_id"], n["tarih"])
            h[a] = h.get(a, 0) + n["saat"]
    return h


def nobet_gunu(con, sube_id, tarih):
    tarih = _tarih(tarih)
    yer = {r["id"]: r["ad"] for r in con.execute("SELECT id, ad FROM eg_nobet_yer WHERE sube_id = ?", [sube_id])}
    ogr = {r["id"]: r["ad"] for r in con.execute("SELECT id, ad FROM eg_ogretmenler WHERE sube_id = ?", [sube_id])}
    satirlar = []
    for n in _nobet_listesi(con, sube_id, tarih, tarih):
        if n["islem"] == "ikame":
            durum = f"Yerine {ogr.get(n['ikame_id'], '?')} tuttu" + ("" if n["odenen_id"] else " (o da yok yazılmış – ödenmez)")
        elif n["islem"] == "tutulmadi":
            durum = "Tutulmadı (ödenmez)"
        elif n["asil_yok"]:
            durum = "Öğretmen yok – nöbet boş (ödenmez; yerine tutan varsa “ikame” seçin)"
        else:
            durum = "Tutuldu"
        satirlar.append({"yer_id": n["yer_id"], "yer": yer.get(n["yer_id"], "?"), "asil_id": n["asil_id"], "asil": ogr.get(n["asil_id"], "?"),
                         "saat": n["saat"], "durum": durum, "islem": n["islem"], "ikame_id": n["ikame_id"],
                         "ikame": ogr.get(n["ikame_id"]) if n["ikame_id"] else None, "asil_yok": n["asil_yok"]})
    return pd.DataFrame(satirlar, columns=["yer_id", "yer", "asil_id", "asil", "saat", "durum", "islem", "ikame_id", "ikame", "asil_yok"])


def nobet_islem_yaz(con, k, sube_id, tarih, yer_id, asil_id, islem, ikame_id=None):
    _sube_denetle(con, k, sube_id)
    tarih = _tarih(tarih)
    _kesin_denetle(con, sube_id, tarih)
    _gecmis_denetle(k, tarih, "Nöbet kaydının tarihi")
    gun = nobet_gunu(con, sube_id, tarih)
    if gun[(gun["yer_id"] == int(yer_id)) & (gun["asil_id"] == int(asil_id))].empty:
        raise Hata("Bu öğretmenin o gün o yerde nöbeti görünmüyor (yayındaki nöbet çizelgesine bakın).")
    if islem is None:
        con.execute("DELETE FROM eg_nobet_islem WHERE sube_id = ? AND tarih = ? AND yer_id = ? AND asil_id = ?", [sube_id, tarih, int(yer_id), int(asil_id)])
        kv.gunluk(con, k["ad"], "Nöbet işlemi geri alındı", f"{tarih} · yer #{yer_id} · öğretmen #{asil_id}")
        con.commit()
        return
    if islem not in NOBET_ISLEMLERI:
        raise Hata("İşlemi seçin.")
    if islem == "ikame":
        if not ikame_id:
            raise Hata("Nöbeti tutan öğretmeni seçin.")
        ikame_id = int(ikame_id)
        if ikame_id == int(asil_id):
            raise Hata("Nöbeti tutan öğretmen, nöbetçi öğretmenin kendisi olamaz.")
        if not con.execute("SELECT 1 FROM eg_ogretmenler WHERE id = ? AND sube_id = ?", [ikame_id, sube_id]).fetchone():
            raise Hata("Öğretmen bulunamadı.")
        if not gun[(gun["asil_id"] == ikame_id) & gun["islem"].isna() & ~gun["asil_yok"].astype(bool)].empty:
            raise Hata("Seçilen öğretmenin o gün kendi nöbeti var.")
        if any(sb is None for sb, _, _ in _yok_haritasi(con, sube_id, tarih, tarih).get((ikame_id, tarih), ())):
            raise Hata("Seçilen öğretmen o gün yok yazılmış.")
    else:
        ikame_id = None
    con.execute("INSERT INTO eg_nobet_islem (sube_id, tarih, yer_id, asil_id, islem, ikame_id, kullanici, zaman) VALUES (?, ?, ?, ?, ?, ?, ?, ?) "
                "ON CONFLICT(sube_id, tarih, yer_id, asil_id) DO UPDATE SET islem = excluded.islem, ikame_id = excluded.ikame_id, "
                "kullanici = excluded.kullanici, zaman = excluded.zaman",
                [sube_id, tarih, int(yer_id), int(asil_id), islem, ikame_id, k["ad"], kv.simdi()])
    kv.gunluk(con, k["ad"], "Nöbet işlendi", f"{tarih} · yer #{yer_id} · öğretmen #{asil_id}", None,
              NOBET_ISLEMLERI[islem] + (f" (öğretmen #{ikame_id})" if ikame_id else ""))
    con.commit()


def nobet_onerisi(con, birim, tarih=None):
    import muhtasar
    tarih = _tarih(tarih or date.today())
    sonuc, cift = {}, set()
    for s in con.execute("SELECT id FROM subeler WHERE birim = ? AND aktif = 1", [birim]).fetchall():
        haft, _ = haftalik_nobet(con, s["id"], gecerli_nobet_cizelgesi(con, s["id"], tarih))
        for o in con.execute("SELECT id, ad FROM eg_ogretmenler WHERE sube_id = ? AND aktif = 1", [s["id"]]):
            a = muhtasar.kisalt(o["ad"])
            if a in sonuc:
                cift.add(a)
            sonuc[a] = int(haft.get(o["id"], 0))
    return {a: v for a, v in sonuc.items() if a not in cift and v > 0}


def norm_kadro(con, sube_id):
    at, ogr = atamalar(con, sube_id), liste(con, sube_id, "ogretmen")
    if at.empty:
        return pd.DataFrame()
    brans_o = ogr.set_index("id")["brans"].fillna("").replace("", "(branş yazılmamış)")
    at = at.assign(brans=at["ogretmen_id"].map(brans_o))
    yuk = at.groupby("brans")["saat"].sum()
    ogr = ogr.assign(brans=ogr["brans"].fillna("").replace("", "(branş yazılmamış)"))
    kadro = ogr.groupby("brans").agg(ogretmen=("id", "count"), maas=("maas_saat", "sum"), kapasite=("maas_saat", "sum"))
    kadro["kapasite"] = ogr.assign(k=ogr["maas_saat"] + ogr["ucretli_saat"]).groupby("brans")["k"].sum()
    df = pd.DataFrame({"Atanan haftalık saat": yuk}).join(kadro, how="outer").fillna(0).astype(int)
    df["Gereken (20 saat esasıyla)"] = (df["Atanan haftalık saat"] / 20).round(1)
    df["Ek derse kalan saat"] = (df["Atanan haftalık saat"] - df["maas"]).clip(lower=0)
    df["Boş kapasite"] = (df["kapasite"] - df["Atanan haftalık saat"]).clip(lower=0)
    return df.rename(columns={"ogretmen": "Öğretmen sayısı", "maas": "Maaş karşılığı saat", "kapasite": "Toplam kapasite (maaş + ücretli)"}) \
        .reset_index().rename(columns={"index": "Branş", "brans": "Branş"})


def norm_plan_karsilastir(con, ana_con, sube_id, donem=None, nk=None):
    r = con.execute("SELECT birim FROM subeler WHERE id = ?", [sube_id]).fetchone()
    birim = r[0] if r else None
    if not birim or ana_con is None:
        return None
    import butce_takip as bt
    donem = int(donem or kv.donem_bugun())
    try:
        pl = bt.planlar(ana_con, birim, donem)
        plan = bt.plan_getir(ana_con, pl[0]["id"])[1] if pl else None
    except Exception:
        plan = None
    if not plan:
        return None
    nk = norm_kadro(con, sube_id) if nk is None else nk
    acik = fazla = 0
    if not nk.empty:
        acik = int((nk["Atanan haftalık saat"] - nk["Toplam kapasite (maaş + ücretli)"]).clip(lower=0).sum())
        fazla = int(nk["Boş kapasite"].sum())

    def sayi(x):
        try:
            v = float(x)
            return v if math.isfinite(v) else 0.0
        except (TypeError, ValueError):
            return 0.0
    n = plan.get("norm") if isinstance(plan.get("norm"), dict) else None
    return {"birim": birim, "plan_ad": pl[0]["ad"], "plan_tl": sayi(plan.get("normAcik")),
            "plan": {k: sayi(n.get(k)) for k in ("eksik", "acikSaat", "fazlaSaat")} if n else None, "acik_saat": acik, "fazla_saat": fazla}


def ek_ders_tutari(con, sube_id, ay):
    p = puantaj(con, sube_id, ay)
    od = lambda s: s.get("odenecek", s["ek_toplam"])
    return (sum(od(s) for s in p["satirlar"]), sum(od(s) * s["ucret"] for s in p["satirlar"]),
            sum(1 for s in p["satirlar"] if od(s) and not s["ucret"]))


def personel_karsilastir(con, ana_con, sube_id, ay):
    import muhtasar
    birim = con.execute("SELECT birim FROM subeler WHERE id = ?", [sube_id]).fetchone()
    birim = birim[0] if birim else None
    p = puantaj(con, sube_id, ay)
    y, m = int(ay[:4]), int(ay[5:7])
    program = {}
    p = {**p, "satirlar": [{**s, "ek_toplam": s.get("odenecek", s["ek_toplam"])} for s in p["satirlar"]]}
    for s in p["satirlar"]:
        a_ = muhtasar.kisalt(s["ad"])
        if a_ in program:
            program[a_] = {**program[a_], "ek_toplam": program[a_]["ek_toplam"] + s["ek_toplam"], "_tutar": program[a_]["_tutar"] + s["ek_toplam"] * s["ucret"],
                           "_kisi": program[a_]["_kisi"] + 1}
        else:
            program[a_] = {**s, "_tutar": s["ek_toplam"] * s["ucret"], "_kisi": 1}
    hesap = sum(s["ek_toplam"] * s["ucret"] for s in p["satirlar"]) / 100
    if not birim:
        return None, pd.DataFrame()
    try:
        r = ana_con.execute("SELECT c.ad, SUM(COALESCE(c.ikramiye, 0)) FROM muhtasar_calisan c JOIN muhtasar b ON b.id = c.muhtasar_id "
                            "WHERE b.yil = ? AND b.ay = ? AND c.birim = ? GROUP BY c.ad", [y, m, birim]).fetchall()
    except Exception:
        r = []
    if not r:
        return {"birim": birim, "beyanname": None, "program": hesap}, pd.DataFrame()
    beyan = {a: float(t or 0) for a, t in r}
    satirlar = []
    for ad in sorted(set(beyan) | {a for a, s in program.items() if s["ek_toplam"]}):
        s = program.get(ad)
        ptutar = (s["_tutar"] / 100) if s else 0.0
        if not (beyan.get(ad) or ptutar):
            continue
        satirlar.append({"Personel (kısaltılmış)": ad, "Programdaki ek ders saati": s["ek_toplam"] if s else 0, "Program tutarı (TL)": round(ptutar, 2),
                         "Beyannamedeki ek ödeme (TL)": round(beyan.get(ad, 0.0), 2), "Fark (TL)": round(beyan.get(ad, 0.0) - ptutar, 2),
                         "Durum": "programda yok" if s is None else "beyannamede yok" if ad not in beyan
                         else f"aynı kısaltmada {s['_kisi']} kişi" if s["_kisi"] > 1 else ""})
    return ({"birim": birim, "beyanname": round(sum(beyan.values()), 2), "program": round(hesap, 2)}, pd.DataFrame(satirlar))
