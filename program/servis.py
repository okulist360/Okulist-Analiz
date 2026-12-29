# Tüm hakları Dijital Eğitim'e aittir.
import calendar
import json
import re
from datetime import date, timedelta

import pandas as pd

import kayit_aktarim as ka
import kayit_muhasebe as km
import kayit_rapor as kr
import kayit_sozlesme as ks
import kayit_vt as kv

YONLER = {"sabah": "Sabah", "aksam": "Akşam"}
GUZERGAH_YONLERI = {"ikisi": "Sabah ve akşam", "sabah": "Yalnız sabah", "aksam": "Yalnız akşam"}
GIDER_KODU = "740.10"
KALEM = "servis"
EN_COK_KAPASITE = 200


class Hata(ValueError):
    pass


def _ad(k):
    return (k or {}).get("ad") or ""


def _gun(t):
    if isinstance(t, date):
        return t.isoformat()[:10]
    try:
        return date.fromisoformat(str(t or "")[:10]).isoformat()
    except ValueError:
        raise Hata("Tarih geçersiz.") from None


def _tr(gun):
    return f"{gun[8:10]}.{gun[5:7]}.{gun[:4]}"


def _once(gun):
    return (date.fromisoformat(gun) - timedelta(days=1)).isoformat()


def plaka_mi(metin):
    return bool(re.search(r"(?<!\d)(0[1-9]|[1-7]\d|8[01])[\s.-]*[A-ZÇĞİÖŞÜ]{1,3}[\s.-]*\d{2,5}(?!\d)", ks.buyuk(metin or "")))


def donem_araligi(donem):
    return f"{int(donem)}-09-01", f"{int(donem) + 1}-08-31"


def donem_aylari(donem):
    return [f"{int(donem) + (8 + i) // 12}-{(8 + i) % 12 + 1:02d}" for i in range(12)]


def _ay_sonu(ay):
    return f"{ay}-{calendar.monthrange(int(ay[:4]), int(ay[5:7]))[1]:02d}"


def gosterim_gunu(donem, bugun=None):
    bas, bit = donem_araligi(donem)
    return min(max(_gun(bugun or date.today()), bas), bit)


def okul_adlari(con):
    r = con.execute("SELECT id, COALESCE(okul_adi, ad) AS okul, ad FROM subeler").fetchall()
    adlar = [x["okul"] for x in r]
    return {x["id"]: f"{x['okul']} ({x['ad']})" if adlar.count(x["okul"]) > 1 and x["ad"] != x["okul"] else x["okul"] for x in r}


def gorulen_subeler(con, k):
    kisit, okul = kv.sube_kisiti(con, k), okul_adlari(con)
    return [{"id": r["id"], "okul": okul[r["id"]]} for r in con.execute("SELECT id FROM subeler WHERE aktif = 1 ORDER BY ad, id")
            if kisit is None or r["id"] in kisit]


def _subeler_iste(con, k, subeler):
    liste = [int(s) for s in ([subeler] if isinstance(subeler, int) else subeler)]
    for s in liste:
        kv.sube_izni_iste(con, k, s)
    return liste


def _guzergah(con, k, gid):
    r = con.execute("SELECT * FROM sv_guzergah WHERE id = ?", [gid]).fetchone()
    if not r:
        raise Hata("Güzergâh bulunamadı.")
    kv.sube_izni_iste(con, k, r["sube_id"])
    return r


def guzergahlar(con, k, subeler, donem, kapali=False):
    kv.izin_iste(k, "egitim_gor")
    subeler = _subeler_iste(con, k, subeler)
    if not subeler:
        return []
    yer = ",".join("?" * len(subeler))
    r = con.execute(f"SELECT g.* FROM sv_guzergah g JOIN subeler s ON s.id = g.sube_id WHERE g.sube_id IN ({yer}) "
                    f"AND g.donem = ? {'' if kapali else 'AND g.aktif = 1 '}ORDER BY s.ad, s.id", subeler + [int(donem)])
    okul = okul_adlari(con)
    liste = [dict(x) | {"okul": okul[x["sube_id"]]} for x in r]
    sira = {s: i for i, s in enumerate(dict.fromkeys(x["sube_id"] for x in liste))}
    return sorted(liste, key=lambda x: (sira[x["sube_id"]], _ad_sirasi(x["ad"])))


_ALFABE = {h: i for i, h in enumerate("ABCÇDEFGĞHIİJKLMNOÖPQRSŞTUÜVWXYZ")}


def _kisi_sirasi(ad):
    return [_ALFABE.get(h, -1) for h in ks.buyuk(ad)]


def _ad_sirasi(ad):
    return [int(p) if p.isdigit() else ks.buyuk(p) for p in re.split(r"(\d+)", ad or "")]


def duraklar(con, k, gid):
    kv.izin_iste(k, "egitim_gor")
    _guzergah(con, k, gid)
    return [dict(r) for r in con.execute("SELECT id, sira, ad FROM sv_durak WHERE guzergah_id = ? ORDER BY sira, id", [gid])]


def guzergah_kaydet(con, k, d, gid=None):
    kv.izin_iste(k, "egitim_yaz")
    eski = _guzergah(con, k, gid) if gid else None
    if not eski:
        kv.sube_izni_iste(con, k, d["sube_id"])
    temiz = lambda x: " ".join(str(x or "").split()) or None
    ad, yon = temiz(d.get("ad")), d.get("yon") or "ikisi"
    if not ad:
        raise Hata("Güzergâhın adını yazın (ör. Güzergâh 1 – Çarşı).")
    if yon not in GUZERGAH_YONLERI:
        raise Hata("Yön geçersiz.")
    try:
        kapasite = int(d.get("kapasite") or 0)
    except (TypeError, ValueError):
        kapasite = 0
    if not 1 <= kapasite <= EN_COK_KAPASITE:
        raise Hata(f"Kapasiteyi (öğrenci koltuğu sayısı) 1 ile {EN_COK_KAPASITE} arasında yazın.")
    if eski and yon != "ikisi" and yon != eski["yon"]:
        obur = "aksam" if yon == "sabah" else "sabah"
        if any(a["yon"] == obur and a["son"] >= gosterim_gunu(eski["donem"]) for a in atamalar(con, kv.PROGRAM, eski["donem"]) if a["guzergah_id"] == gid):
            raise Hata(f"Bu güzergâhta {YONLER[obur].lower()} servisine atanmış öğrenci var; önce onları başka güzergâha atayın.")
    alan = [ad, temiz(d.get("arac")), kapasite, temiz(d.get("firma")), temiz(d.get("fatura_firma")), yon, _ad(k), kv.simdi()]
    sube, donem = (eski["sube_id"], eski["donem"]) if eski else (int(d["sube_id"]), int(d["donem"]))
    if any(ks.buyuk(r[1]) == ks.buyuk(ad) and r[0] != gid for r in con.execute("SELECT id, ad FROM sv_guzergah WHERE sube_id = ? AND donem = ?", [sube, donem])):
        raise Hata(f"Bu okulda {kv.donem_etiketi(donem)} döneminde “{ad}” adlı güzergâh zaten var.")
    if eski:
        con.execute("UPDATE sv_guzergah SET ad = ?, arac = ?, kapasite = ?, firma = ?, fatura_firma = ?, yon = ?, kullanici = ?, zaman = ? WHERE id = ?",
                    alan + [gid])
        kv.gunluk(con, _ad(k), "Servis güzergâhı değişti", f"güzergâh #{gid}", f"{eski['ad']} · {eski['kapasite']} kişi", f"{ad} · {kapasite} kişi")
        return gid
    gid = con.execute("INSERT INTO sv_guzergah (ad, arac, kapasite, firma, fatura_firma, yon, kullanici, zaman, sube_id, donem) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                      alan + [sube, donem]).lastrowid
    kv.gunluk(con, _ad(k), "Servis güzergâhı açıldı", f"güzergâh #{gid} · {kv.donem_etiketi(donem)}", None, f"{ad} · {kapasite} kişi")
    return gid


def duraklari_yaz(con, k, gid, satirlar):
    kv.izin_iste(k, "egitim_yaz")
    _guzergah(con, k, gid)
    eski = {r["id"]: r["ad"] for r in con.execute("SELECT id, ad FROM sv_durak WHERE guzergah_id = ?", [gid])}
    yeni = [(i, " ".join(str(a or "").split())) for i, a in satirlar]
    yeni = [(i, a) for i, a in yeni if a]
    adlar = [ks.buyuk(a) for _, a in yeni]
    if len(set(adlar)) != len(adlar):
        raise Hata("Aynı durak iki kez yazılmış.")
    kalan = {int(i) for i, _ in yeni if i is not None}
    if not kalan <= set(eski):
        raise Hata("Durak listesi bu arada değişti; sayfayı yenileyip yeniden deneyin.")
    for i in set(eski) - kalan:
        if con.execute("SELECT 1 FROM sv_atama WHERE durak_id = ?", [i]).fetchone():
            raise Hata(f"“{eski[i]}” durağında kayıtlı öğrenci var; durak kaldırılamaz. Adını değiştirebilir ya da öğrencileri başka durağa atayabilirsiniz.")
        con.execute("DELETE FROM sv_durak WHERE id = ?", [i])
    for sira, (i, a) in enumerate(yeni, 1):
        if i is None:
            con.execute("INSERT INTO sv_durak (guzergah_id, sira, ad) VALUES (?, ?, ?)", [gid, sira, a])
        else:
            con.execute("UPDATE sv_durak SET sira = ?, ad = ? WHERE id = ?", [sira, a, int(i)])
    kv.gunluk(con, _ad(k), "Servis durakları yazıldı", f"güzergâh #{gid}", f"{len(eski)} durak", f"{len(yeni)} durak")


def guzergah_ac_kapat(con, k, gid, aktif):
    kv.izin_iste(k, "egitim_yaz")
    g = _guzergah(con, k, gid)
    if not aktif:
        n = len({a["sozlesme_id"] for a in atamalar(con, kv.PROGRAM, g["donem"]) if a["guzergah_id"] == gid and a["son"] >= gosterim_gunu(g["donem"])})
        if n:
            raise Hata(f"Bu güzergâhta {n} öğrenci var; önce onları başka güzergâha atayın ya da servis atamasını bitirin.")
    con.execute("UPDATE sv_guzergah SET aktif = ?, kullanici = ?, zaman = ? WHERE id = ?", [1 if aktif else 0, _ad(k), kv.simdi(), gid])
    kv.gunluk(con, _ad(k), "Servis güzergâhı " + ("yeniden açıldı" if aktif else "kapatıldı"), f"güzergâh #{gid}")


def donem_kopyala(con, k, sube_id, donem):
    kv.izin_iste(k, "egitim_yaz")
    kv.sube_izni_iste(con, k, sube_id)
    var = {ks.buyuk(r[0]) for r in con.execute("SELECT ad FROM sv_guzergah WHERE sube_id = ? AND donem = ?", [sube_id, int(donem)])}
    n = 0
    for g in con.execute("SELECT * FROM sv_guzergah WHERE sube_id = ? AND donem = ? AND aktif = 1 ORDER BY id", [sube_id, int(donem) - 1]).fetchall():
        if ks.buyuk(g["ad"]) in var:
            continue
        yeni = guzergah_kaydet(con, k, dict(g) | {"donem": int(donem)})
        for d in con.execute("SELECT sira, ad FROM sv_durak WHERE guzergah_id = ? ORDER BY sira, id", [g["id"]]).fetchall():
            con.execute("INSERT INTO sv_durak (guzergah_id, sira, ad) VALUES (?, ?, ?)", [yeni, d["sira"], d["ad"]])
        n += 1
    return n


def _servisli(kalemler, kalem_id):
    return any((x.get("kod") == KALEM or x.get("kalem_id") == kalem_id) and ((x.get("belirlenen") or 0) > 0 or (x.get("net") or 0) > 0)
               for x in kalemler or [] if isinstance(x, dict))


def _kalem_cikislari(con, donem):
    kid = (con.execute("SELECT id FROM kalemler WHERE kod = ?", [KALEM]).fetchone() or [None])[0]
    sonuc = {}
    for r in con.execute("SELECT d.sozlesme_id, d.eski, d.veri, d.karar_zaman FROM sozlesme_degisiklik d JOIN sozlesmeler s ON s.id = d.sozlesme_id "
                         "WHERE d.durum = 'onaylandi' AND s.donem = ? ORDER BY d.karar_zaman, d.id", [int(donem)]):
        try:
            once, sonra = (_servisli(json.loads(r[a] or "{}").get("kalemler"), kid) for a in ("eski", "veri"))
        except (ValueError, AttributeError):
            continue
        if once and not sonra:
            sonuc[r["sozlesme_id"]] = str(r["karar_zaman"] or "")[:10]
        elif sonra:
            sonuc.pop(r["sozlesme_id"], None)
    return sonuc


def sozlesmeler(con, k, donem):
    cikis, kisit = _kalem_cikislari(con, donem), kv.okuma_izni(con, k, "egitim_gor")
    return {r["id"]: dict(r) | {"servis": bool(r["servis"]), "cikis": None if r["servis"] else cikis.get(r["id"])} for r in con.execute(
        "SELECT s.id, s.ogrenci_id, o.ad AS ogrenci, COALESCE(c.ad, s.sinif) AS sinif, s.sube_id, s.durum, s.donem, s.tarih, s.ayrilis_tarihi, s.veli_id, "
        "EXISTS (SELECT 1 FROM sozlesme_kalem sk JOIN kalemler k ON k.id = sk.kalem_id WHERE sk.sozlesme_id = s.id AND k.kod = ? "
        "AND (sk.belirlenen > 0 OR sk.net > 0)) AS servis "
        "FROM sozlesmeler s JOIN ogrenciler o ON o.id = s.ogrenci_id LEFT JOIN yk_sinif_ogrenci y ON y.ogrenci_id = s.ogrenci_id AND y.donem = s.donem "
        "LEFT JOIN eg_siniflar c ON c.id = y.sinif_id AND c.sube_id = s.sube_id WHERE s.donem = ? AND s.durum <> 'taslak'", [KALEM, int(donem)]) if kisit is None or r["sube_id"] in kisit}


def atamalar(con, k, donem, soz=None):
    kisit = kv.okuma_izni(con, k, "egitim_gor")
    soz = sozlesmeler(con, kv.PROGRAM, donem) if soz is None else soz
    gecmis, donem_sonu, sonuc = ks.sube_gecmisleri(con), donem_araligi(donem)[1], []
    for r in con.execute("SELECT a.*, g.sube_id, d.ad AS durak, d.sira AS durak_sira FROM sv_atama a JOIN sv_guzergah g ON g.id = a.guzergah_id "
                         "LEFT JOIN sv_durak d ON d.id = a.durak_id WHERE g.donem = ? ORDER BY a.sozlesme_id, a.yon, a.baslangic", [int(donem)]):
        a, s = dict(r), soz.get(r["sozlesme_id"])
        bas, aday = a["baslangic"], [(donem_sonu, "")]
        if a["bitis"]:
            aday.append((a["bitis"], "bitis"))
        if s is None or s["durum"] == "iptal":
            aday.append((_once(bas), "iptal"))
        else:
            if s["durum"] == "ayrildi" and s["ayrilis_tarihi"]:
                aday.append((s["ayrilis_tarihi"][:10], "ayrilis"))
            if s["cikis"] and bas <= s["cikis"]:
                aday.append((s["cikis"], "kalem"))
            nakil = next((g for g, sube in gecmis.get(a["sozlesme_id"], [])[1:] if g >= bas and sube != a["sube_id"]), None)
            if nakil:
                aday.append((_once(nakil), "nakil"))
        a["son"], a["neden"] = min(aday)
        if kisit is None or a["sube_id"] in kisit:
            sonuc.append(a)
    return sonuc


def _gunluk_atama(liste, gun):
    acik = [a for a in liste if a["son"] >= max(gun, a["baslangic"])]
    return min(acik, key=lambda a: a["baslangic"], default=None)


def ogrenciler(con, k, sube_id, donem, gun=None):
    kv.izin_iste(k, "egitim_gor")
    kv.sube_izni_iste(con, k, sube_id)
    gun, soz = gun or gosterim_gunu(donem), sozlesmeler(con, kv.PROGRAM, donem)
    kendi = {}
    for a in atamalar(con, kv.PROGRAM, donem, soz):
        kendi.setdefault((a["sozlesme_id"], a["yon"]), []).append(a)
    sonuc = []
    for sid, s in soz.items():
        if s["durum"] != "onayli" or s["sube_id"] != int(sube_id):
            continue
        y = {yon: _gunluk_atama([a for a in kendi.get((sid, yon), []) if a["sube_id"] == s["sube_id"]], gun) for yon in YONLER}
        eski = [a["son"] for yon in YONLER for a in kendi.get((sid, yon), []) if a["son"] >= a["baslangic"]]
        sonuc.append({"sozlesme_id": sid, "ogrenci_id": s["ogrenci_id"], "ogrenci": s["ogrenci"], "sinif": s["sinif"], "servis": s["servis"], **y,
                      "bitti": max(eski) if eski and not any(y.values()) else None})
    return sorted(sonuc, key=lambda r: (_ad_sirasi(r["sinif"]), _kisi_sirasi(r["ogrenci"])))


def uyarilar(con, k, subeler, donem, gun=None):
    a, b = [], []
    okul = okul_adlari(con)
    for sube in _subeler_iste(con, k, subeler):
        for r in ogrenciler(con, k, sube, donem, gun):
            r = r | {"okul": okul.get(sube, "")}
            if r["servis"] and not (r["sabah"] or r["aksam"]):
                a.append(r | {"neden": f"Servis ataması {_tr(r['bitti'])} günü bitti; sözleşmede servis kalemi duruyor" if r["bitti"] else "Güzergâha atanmadı"})
            elif not r["servis"] and (r["sabah"] or r["aksam"]):
                b.append(r | {"neden": "Sözleşmesinde servis kalemi yok"})
    return a, b


def ata(con, k, sozlesme_idler, donem, guzergah_id, durak_id=None, yonler=None, baslangic=None):
    kv.izin_iste(k, "egitim_yaz")
    g = _guzergah(con, k, guzergah_id)
    if g["donem"] != int(donem) or not g["aktif"]:
        raise Hata("Güzergâh bu dönemde açık değil.")
    yonler = [y for y in YONLER if y in (yonler or YONLER) and g["yon"] in ("ikisi", y)]
    if not yonler:
        raise Hata(f"“{g['ad']}” güzergâhı bu yönde çalışmıyor ({GUZERGAH_YONLERI[g['yon']].lower()}).")
    if not sozlesme_idler:
        raise Hata("Önce öğrenci seçin.")
    if durak_id is not None and not con.execute("SELECT 1 FROM sv_durak WHERE id = ? AND guzergah_id = ?", [durak_id, guzergah_id]).fetchone():
        raise Hata("Durak bu güzergâhta değil.")
    bas0, bit0 = donem_araligi(donem)
    if baslangic is not None:
        baslangic = _gun(baslangic)
        if not bas0 <= baslangic <= bit0:
            raise Hata(f"Başlangıç günü {kv.donem_etiketi(donem)} döneminin içinde olmalı ({_tr(bas0)} – {_tr(bit0)}).")
    soz, gecmis = sozlesmeler(con, kv.PROGRAM, donem), ks.sube_gecmisleri(con)
    kendi = {}
    for a in atamalar(con, kv.PROGRAM, donem, soz):
        kendi.setdefault((a["sozlesme_id"], a["yon"]), []).append(a)
    onceki = _atama_yazisi(con, kendi, sozlesme_idler, yonler, gosterim_gunu(donem))
    for sid in dict.fromkeys(int(s) for s in sozlesme_idler):
        s = soz.get(sid)
        if not s or s["durum"] != "onayli":
            raise Hata("Öğrencinin bu dönemde onaylı sözleşmesi yok.")
        if s["sube_id"] != g["sube_id"]:
            raise Hata("Öğrencinin sözleşmesi bu güzergâhın okulunda değil.")
        nakil = max((g_ for g_, _ in gecmis.get(sid, [])[1:]), default="")
        for yon in yonler:
            if baslangic and baslangic < nakil:
                raise Hata(f"Bir öğrenci bu okula {_tr(nakil)} günü nakil geldi; servis başlangıcı o günden önce olamaz.")
            _yaz(con, k, sid, yon, g["id"], durak_id, baslangic, max(bas0, s["tarih"][:10], nakil), kendi.get((sid, yon), []), gosterim_gunu(donem))
    n = len(set(map(int, sozlesme_idler)))
    kv.gunluk(con, _ad(k), "Servis ataması yazıldı", f"güzergâh #{guzergah_id} · {kv.donem_etiketi(donem)}", onceki,
              f"{g['ad']} · {n} öğrenci · " + ", ".join(YONLER[y].lower() for y in yonler) + " · " + ", ".join(f"sözleşme #{s}" for s in list(sozlesme_idler)[:20]))
    d = next(x for x in doluluk(con, k, [g["sube_id"]], donem)["guzergahlar"] if x["guzergah_id"] == guzergah_id)
    return {"ogrenci": n, "asim": [f"“{g['ad']}” güzergâhının kapasitesi aşıldı: {d['dolu']} öğrenci / {d['kapasite']} koltuk."] if d["asim"] else []}


def _atama_yazisi(con, kendi, sozlesme_idler, yonler, gun):
    ad = {r[0]: r[1] for r in con.execute("SELECT id, ad FROM sv_guzergah")}
    parca = []
    for sid in list(dict.fromkeys(int(s) for s in sozlesme_idler))[:20]:
        y = []
        for yon in yonler:
            a = next((a for a in kendi.get((sid, yon), []) if a["son"] >= max(gun, a["baslangic"])), None)
            y.append(f"{YONLER[yon].lower()} " + (ad.get(a["guzergah_id"], f"güzergâh #{a['guzergah_id']}") if a else "yok"))
        parca.append(f"sözleşme #{sid}: " + ", ".join(y))
    return "; ".join(parca)


def _yaz(con, k, sid, yon, gid, durak_id, istenen, ilk_gun, eskiler, bugun):
    gecerli = [a for a in eskiler if a["son"] >= a["baslangic"]]
    surer = next((a for a in gecerli if a["son"] >= bugun), None)
    if surer and istenen is None and surer["guzergah_id"] == gid:
        con.execute("UPDATE sv_atama SET durak_id = ?, kullanici = ?, zaman = ? WHERE id = ?", [durak_id, _ad(k), kv.simdi(), surer["id"]])
        return
    if istenen:
        bas = istenen
    elif surer:
        bas = max(bugun, surer["baslangic"])
    else:
        bas = max([ilk_gun] + [(date.fromisoformat(a["son"]) + timedelta(days=1)).isoformat() for a in gecerli])
        if bas > ilk_gun:
            bas = max(bas, bugun)
    sonraki = [a for a in eskiler if a["baslangic"] > bas]
    if len(sonraki) > 1 or sonraki and any(a["baslangic"] <= bas for a in gecerli):
        raise Hata(f"Bir öğrencinin {_tr(sonraki[0]['baslangic'])} gününde başlayan başka servis ataması var; başlangıcı o günden önce seçilemez.")
    for a in sonraki:
        con.execute("DELETE FROM sv_atama WHERE id = ?", [a["id"]])
    for a in eskiler:
        if a["baslangic"] < bas and (a["bitis"] is None or a["bitis"] >= bas):
            con.execute("UPDATE sv_atama SET bitis = ? WHERE id = ?", [_once(bas), a["id"]])
    con.execute("INSERT INTO sv_atama (sozlesme_id, yon, guzergah_id, durak_id, baslangic, kullanici, zaman) VALUES (?, ?, ?, ?, ?, ?, ?) "
                "ON CONFLICT(sozlesme_id, yon, baslangic) DO UPDATE SET guzergah_id = excluded.guzergah_id, durak_id = excluded.durak_id, bitis = NULL, "
                "kullanici = excluded.kullanici, zaman = excluded.zaman", [sid, yon, gid, durak_id, bas, _ad(k), kv.simdi()])


def birak(con, k, sozlesme_idler, donem, son_gun, yonler=None):
    kv.izin_iste(k, "egitim_yaz")
    son_gun = _gun(son_gun)
    n, tum = 0, atamalar(con, kv.PROGRAM, donem)
    kendi = {}
    for a in tum:
        kendi.setdefault((a["sozlesme_id"], a["yon"]), []).append(a)
    onceki = _atama_yazisi(con, kendi, sozlesme_idler, [y for y in YONLER if y in (yonler or YONLER)], son_gun)
    for a in tum:
        if a["sozlesme_id"] not in set(map(int, sozlesme_idler)) or a["yon"] not in (yonler or YONLER) or a["son"] <= son_gun and a["neden"] != "":
            continue
        kv.sube_izni_iste(con, k, a["sube_id"])
        if a["baslangic"] > son_gun:
            con.execute("DELETE FROM sv_atama WHERE id = ?", [a["id"]])
        else:
            con.execute("UPDATE sv_atama SET bitis = ?, kullanici = ?, zaman = ? WHERE id = ?", [son_gun, _ad(k), kv.simdi(), a["id"]])
        n += 1
    if not n:
        raise Hata("Seçilen öğrencilerin bu günden sonra süren servis ataması yok.")
    kv.gunluk(con, _ad(k), "Servis ataması bitirildi", ", ".join(f"sözleşme #{s}" for s in list(sozlesme_idler)[:20]), onceki, f"son gün {_tr(son_gun)}")
    return n


def doluluk(con, k, subeler, donem, gun=None):
    kv.izin_iste(k, "egitim_gor")
    gun = _gun(gun) if gun else gosterim_gunu(donem)
    gl = guzergahlar(con, k, subeler, donem)
    yolcu = {}
    for a in atamalar(con, kv.PROGRAM, donem):
        if a["baslangic"] <= gun <= a["son"]:
            yolcu.setdefault(a["guzergah_id"], {"sabah": set(), "aksam": set()})[a["yon"]].add(a["sozlesme_id"])
    satir, grup = [], {}
    for g in gl:
        y = yolcu.get(g["id"], {"sabah": set(), "aksam": set()})
        s = {"guzergah_id": g["id"], "sube_id": g["sube_id"], "okul": g["okul"], "ad": g["ad"], "arac": g["arac"], "firma": g["firma"], "yon": g["yon"],
             "sabah": len(y["sabah"]), "aksam": len(y["aksam"]), "dolu": max(len(y["sabah"]), len(y["aksam"])), "kapasite": g["kapasite"]}
        satir.append(s | {"asim": s["dolu"] > s["kapasite"], "oran": s["dolu"] / s["kapasite"]})
        t = grup.setdefault(g["sube_id"], {"okul": g["okul"], "guzergah": 0, "sabah": 0, "aksam": 0, "dolu": 0, "kapasite": 0, "asim": 0, "kisi": set()})
        for a_ in ("sabah", "aksam", "dolu", "kapasite"):
            t[a_] += s[a_]
        t["guzergah"] += 1
        t["asim"] += s["dolu"] > s["kapasite"]
        t["kisi"] |= y["sabah"] | y["aksam"]
    toplamlar = [t | {"sube_id": s, "ogrenci": len(t["kisi"]), "oran": t["dolu"] / t["kapasite"]} for s, t in grup.items()]
    for t in toplamlar:
        t.pop("kisi")
    top = {a_: sum(t[a_] for t in toplamlar) for a_ in ("guzergah", "sabah", "aksam", "dolu", "kapasite", "asim", "ogrenci")}
    return {"gun": gun, "guzergahlar": satir, "subeler": toplamlar, "toplam": top | {"oran": top["dolu"] / top["kapasite"] if top["kapasite"] else 0}}


def yolcu_listesi(con, k, guzergah_id, gun=None, telefon=False):
    kv.izin_iste(k, "egitim_gor")
    if telefon:
        kv.izin_iste(k, "servis_telefon")
    g = _guzergah(con, k, guzergah_id)
    gun = _gun(gun) if gun else gosterim_gunu(g["donem"])
    soz = sozlesmeler(con, kv.PROGRAM, g["donem"])
    if telefon:
        import kayit_kvkk
        rizali = kayit_kvkk.riza_veren_veliler(con, kayit_kvkk.SERVIS_TELEFON)
    sonuc = {"guzergah": dict(g), "gun": gun, "sabah": [], "aksam": []}
    for a in atamalar(con, kv.PROGRAM, g["donem"], soz):
        if a["guzergah_id"] != g["id"] or not a["baslangic"] <= gun <= a["son"]:
            continue
        s = soz[a["sozlesme_id"]]
        r = {"ogrenci": s["ogrenci"], "sinif": s["sinif"], "durak": a["durak"], "sira": a["durak_sira"]}
        if telefon:
            v = con.execute("SELECT ad, cep FROM veliler WHERE id = ?", [s["veli_id"]]).fetchone()
            riza = (s["ogrenci_id"], s["veli_id"]) in rizali
            r |= {"veli": v["ad"], "telefon": v["cep"] if riza else "", "riza": riza, "veli_id": s["veli_id"]}
        sonuc[a["yon"]].append(r)
    for y in YONLER:
        sonuc[y].sort(key=lambda r: (r["sira"] is None, r["sira"] or 0, _kisi_sirasi(r["ogrenci"])))
    return sonuc


def rizasiz_veli_sayisi(con, k, guzergah_id, gun=None, yonler=None):
    y = yolcu_listesi(con, k, guzergah_id, gun, telefon=True)
    return len({r["veli_id"] for yon in (yonler or YONLER) for r in y[yon] if not r["riza"]})


def yolcu_listesi_bloklari(con, k, guzergah_id, gun=None, yonler=None, telefon=False):
    import kayit_belge as kb
    y = yolcu_listesi(con, k, guzergah_id, gun, telefon)
    g, B = y["guzergah"], lambda m: {"m": m, "b": True}
    sube = con.execute("SELECT * FROM subeler WHERE id = ?", [g["sube_id"]]).fetchone()
    bl = kb._belge_basligi("SERVİS YOLCU LİSTESİ", sube, None, g["ad"])
    bilgi = [("Okul", sube["okul_adi"] or sube["ad"]), ("Dönem", kv.donem_etiketi(g["donem"])), ("Liste günü", _tr(y["gun"])), ("Araç", g["arac"]),
             ("Kapasite", f"{g['kapasite']} öğrenci"), ("Taşıyıcı firma", g["firma"])]
    bl.append(("t", [[B(a), b] for a, b in bilgi if b], [28, 72]))
    for yon in (yonler or YONLER):
        if g["yon"] not in ("ikisi", yon):
            continue
        bl.append(("h2", f"{YONLER[yon]} servisi – {len(y[yon])} öğrenci"))
        if not y[yon]:
            bl.append(("p", "Bu yönde atanmış öğrenci yok.", {}))
            continue
        basliklar = ["No", "Öğrenci", "Sınıf", "Durak"] + (["Veli", "Telefon"] if telefon else [])
        satir = [[B(b) for b in basliklar]]
        for i, r in enumerate(y[yon], 1):
            satir.append([str(i), r["ogrenci"], r["sinif"] or "–", r["durak"] or "–"] + ([r["veli"] or "–", r["telefon"] or ("–" if r["riza"] else "")] if telefon else []))
        bl.append(("t", satir, [7, 27, 12, 20, 18, 16] if telefon else [8, 42, 18, 32], {"bolunur": True}))
    return bl


def gelir_dagilimi(con, k, donem):
    kisit = kv.okuma_izni(con, k, "egitim_gor")
    if k is not kv.PROGRAM:
        kv.izin_iste(k, "tutar_gor")
    h = kv.onbellekli(con, ("servis_gelir", int(donem), date.today().isoformat()), lambda: _gelir_hesapla(con, donem))
    return h if kisit is None else {a: v for a, v in h.items() if a[1] in kisit}


def _gelir_hesapla(con, donem):
    aylar, soz, gecmis = donem_aylari(donem), sozlesmeler(con, kv.PROGRAM, donem), ks.sube_gecmisleri(con)
    kendi, sonuc = {}, {}
    for a in atamalar(con, kv.PROGRAM, donem, soz):
        if a["son"] >= a["baslangic"]:
            kendi.setdefault((a["sozlesme_id"], a["yon"]), []).append(a)
    for sid, s in soz.items():
        if s["durum"] not in ("onayli", "ayrildi"):
            continue
        kalemler = con.execute(ka._KALEM_SQL, [sid]).fetchall()
        if not any(kl["kod"] == KALEM for kl in kalemler):
            continue
        tutar = {}
        for ay, kl, p, kdv, _l in ka.fatura_plani(con, s, kalemler):
            if kl["kod"] == KALEM:
                ay = ay if ay in aylar else aylar[-1]
                tutar[ay] = tutar.get(ay, 0) + p - kdv
        ay_sube = km.ay_subeleri(con, sid, gecmis, s["sube_id"], tutar) if sid in gecmis else {}
        for ay, t in tutar.items():
            sube = ay_sube.get(ay, s["sube_id"])
            yer = [x for x in (_ay_guzergahi(kendi.get((sid, yon), []), ay, sube) for yon in YONLER) if x is not None]
            if len(set(yer)) == 2:
                paylar = [(yer[0], t - t // 2), (yer[1], t // 2)]
            else:
                paylar = [(yer[0] if yer else None, t)]
            for gid, pay in paylar:
                h = sonuc.setdefault((gid, sube), {})
                h[ay] = h.get(ay, 0) + pay
    return sonuc


def _ay_guzergahi(liste, ay, sube):
    liste = [a for a in liste if a["sube_id"] == sube]
    icinde = [a for a in liste if a["baslangic"] <= _ay_sonu(ay) and a["son"] >= f"{ay}-01"]
    if icinde:
        return icinde[-1]["guzergah_id"]
    if liste and liste[-1]["neden"] in ("ayrilis", "kalem") and liste[-1]["son"] < f"{ay}-01":
        return liste[-1]["guzergah_id"]
    return None


def maliyetler(con, k, subeler, donem):
    kv.izin_iste(k, "egitim_gor")
    kv.izin_iste(k, "tutar_gor")
    subeler = _subeler_iste(con, k, subeler)
    return {(r["guzergah_id"], r["ay"]): (r["tutar"], r["kaynak"]) for r in con.execute(
        "SELECT m.*, g.sube_id FROM sv_maliyet m JOIN sv_guzergah g ON g.id = m.guzergah_id WHERE g.donem = ?", [int(donem)]) if r["sube_id"] in subeler}


def maliyet_yaz(con, k, degerler, kaynak=None):
    kv.izin_iste(k, "servis_maliyet")
    n, kartlar = 0, {}
    for (gid, ay), tutar in degerler.items():
        g = kartlar.get(gid) or kartlar.setdefault(gid, _guzergah(con, k, gid))
        if ay not in donem_aylari(g["donem"]):
            raise Hata("Ay, güzergâhın döneminde değil.")
        if tutar is not None and tutar < 0:
            raise Hata("Maliyet eksi olamaz.")
        eski = con.execute("SELECT tutar FROM sv_maliyet WHERE guzergah_id = ? AND ay = ?", [gid, ay]).fetchone()
        if (eski[0] if eski else None) == tutar:
            continue
        if tutar is None:
            con.execute("DELETE FROM sv_maliyet WHERE guzergah_id = ? AND ay = ?", [gid, ay])
        else:
            con.execute("INSERT INTO sv_maliyet (guzergah_id, ay, tutar, kaynak, kullanici, zaman) VALUES (?, ?, ?, ?, ?, ?) ON CONFLICT(guzergah_id, ay) "
                        "DO UPDATE SET tutar = excluded.tutar, kaynak = excluded.kaynak, kullanici = excluded.kullanici, zaman = excluded.zaman",
                        [gid, ay, int(tutar), "fatura" if (gid, ay) in (kaynak or ()) else "elle", _ad(k), kv.simdi()])
        kv.gunluk(con, _ad(k), "Servis maliyeti yazıldı", f"güzergâh #{gid} · {ay[5:7]}.{ay[:4]}", kv.tl(eski[0]) if eski else None,
                  "boş" if tutar is None else kv.tl(tutar))
        n += 1
    return n


def _tasima_satirlari(ana, birim, bas, bit):
    import butce
    import demirbas
    df = pd.read_sql_query(
        "SELECT s.fatura_uuid, s.sira, s.tarih, s.birim, s.grup, COALESCE(s.alt_grup, '') AS alt_grup, s.mal_adi, s.miktar, s.tl_net_tutar AS tutar, "
        "COALESCE(f.satici_unvan, '') AS unvan FROM satirlar s JOIN faturalar f ON f.uuid = s.fatura_uuid "
        "WHERE s.birim = ? AND s.analiz = 1 AND s.tarih >= ? AND s.tarih <= ? AND s.tl_net_tutar IS NOT NULL", ana, params=[birim, bas, bit + "~"])
    if df.empty:
        return df
    elle, sinir = butce.kullanici_eslemesi(ana), demirbas.sinirlar(ana)
    return df[[butce._kod_ve_ad(r, elle, sinir)[0] == GIDER_KODU for r in df.itertuples()]].reset_index(drop=True)


def tasima_firmalari(con, ana, k, sube_id, donem):
    kv.izin_iste(k, "analiz")
    kv.sube_izni_iste(con, k, sube_id)
    birim = kr.sube_birimleri(con).get(int(sube_id))
    if not birim:
        return []
    df = _tasima_satirlari(ana, birim, donem_araligi(int(donem) - 1)[0], donem_araligi(donem)[1])
    return sorted(set(df["unvan"]) - {""}) if len(df) else []


def fatura_onerisi(con, ana, k, sube_id, donem):
    kv.izin_iste(k, "servis_maliyet")
    kv.izin_iste(k, "analiz")
    kv.sube_izni_iste(con, k, sube_id)
    bos = {"oneri": {}, "firmalar": [], "not": None}
    birimler = kr.sube_birimleri(con)
    birim = birimler.get(int(sube_id))
    if not birim:
        return bos | {"not": "Bu okul fatura analizindeki kurumuna bağlı değil (Kayıt ayarları › Kurum); fatura önerisi çıkarılamıyor."}
    kume = [s for s, b in birimler.items() if b == birim]
    kartlar = [g for g in con.execute(f"SELECT id, sube_id, fatura_firma FROM sv_guzergah WHERE donem = ? AND aktif = 1 AND fatura_firma IS NOT NULL "
                                      f"AND sube_id IN ({','.join('?' * len(kume))}) ORDER BY id", [int(donem)] + kume)]
    if not any(g["sube_id"] == int(sube_id) for g in kartlar):
        return bos | {"not": "Güzergâh kartlarında faturayı kesen firma seçilmemiş; seçilince maliyet faturalardan önerilir."}
    df = _tasima_satirlari(ana, birim, *donem_araligi(donem))
    if df.empty:
        return bos | {"not": "Bu dönemde servis ve ulaşım (740.10) faturası yok."}
    df["ay"] = df["tarih"].str.slice(0, 7)
    aylik = df.groupby(["unvan", "ay"])["tutar"].sum()
    oneri, ozet = {}, []
    for firma in dict.fromkeys(g["fatura_firma"] for g in kartlar):
        grup = [g for g in kartlar if g["fatura_firma"] == firma]
        for ay in donem_aylari(donem):
            t = int(round(float(aylik.get((firma, ay), 0.0)) * 100))
            if t <= 0:
                continue
            ozet.append({"firma": firma, "ay": ay, "tutar": t, "guzergah": len(grup)})
            for g, pay in zip(grup, bol(t, len(grup))):
                if g["sube_id"] == int(sube_id):
                    oneri[(g["id"], ay)] = pay
    return {"oneri": oneri, "firmalar": ozet, "not": None if oneri else "Kartlardaki firmaların bu dönemde servis ve ulaşım (740.10) faturası yok."}


def bol(tutar, n):
    pay = tutar // n
    return [pay] * (n - 1) + [tutar - pay * (n - 1)]


def varsayilan_son_ay(con, k, subeler, donem):
    return max((ay for _, ay in maliyetler(con, k, subeler, donem)), default=gosterim_gunu(donem)[:7])


def gelir_maliyet(con, k, subeler, donem, son_ay=None):
    kv.izin_iste(k, "egitim_gor")
    kv.izin_iste(k, "tutar_gor")
    subeler = _subeler_iste(con, k, subeler)
    aylar = [a for a in donem_aylari(donem) if a <= (son_ay or donem_aylari(donem)[-1])]
    gelir, mal = gelir_dagilimi(con, kv.PROGRAM, donem), maliyetler(con, k, subeler, donem)
    fatura_ayi = set(ka.fatura_aylari(con, donem))
    yolcu = {}
    for a in atamalar(con, kv.PROGRAM, donem):
        for ay in aylar:
            if a["baslangic"] <= _ay_sonu(ay) and a["son"] >= f"{ay}-01":
                yolcu.setdefault((a["guzergah_id"], ay), set()).add(a["sozlesme_id"])
    okul = okul_adlari(con)
    kartlar = [g for g in guzergahlar(con, k, subeler, donem, kapali=True)
               if g["aktif"] or any((g["id"], ay) in mal or (g["id"], ay) in yolcu for ay in aylar) or (g["id"], g["sube_id"]) in gelir]

    def satir(ids, sube_, **ek):
        gl = sum(t for (gid, s_), h in gelir.items() if s_ in sube_ and gid in ids for ay, t in h.items() if ay in aylar)
        gercek = [i for i in ids if i is not None]
        girilen = [(i, ay) for i in gercek for ay in aylar if (i, ay) in mal]
        eksik = {ay for i in gercek for ay in aylar if ay in fatura_ayi and (i, ay) not in mal
                 and ((i, ay) in yolcu or any(gelir.get((i, s_), {}).get(ay) for s_ in sube_))}
        m = sum(mal[x][0] for x in girilen) if girilen else None
        kisi = sum(len(set().union(*(yolcu.get((i, ay), set()) for i in gercek if (i, ay) in mal))) for ay in {a_ for _, a_ in girilen})
        return ek | {"gelir": gl, "maliyet": m, "eksik": len(eksik), "fark": gl - m if m is not None and not eksik else None,
                     "ogrenci_basi": int(round(m / kisi)) if m is not None and kisi else None}

    satirlar = [satir([g["id"]], [g["sube_id"]], guzergah_id=g["id"], sube_id=g["sube_id"], okul=g["okul"], ad=g["ad"], firma=g["firma"]) for g in kartlar]
    toplamlar = []
    for s in subeler:
        ids = [g["id"] for g in kartlar if g["sube_id"] == s]
        bosta = satir([None], [s], guzergah_id=None, sube_id=s, okul=okul.get(s), ad="Atanmamış (güzergâhı olmayan öğrenciler)", firma=None)
        if bosta["gelir"]:
            satirlar.append(bosta)
        if ids or bosta["gelir"]:
            toplamlar.append(satir(ids + [None], [s], sube_id=s, okul=okul.get(s)))
    return {"satirlar": satirlar, "subeler": toplamlar, "aylar": aylar, "toplam": satir([g["id"] for g in kartlar] + [None], subeler)}


def gider_karsilastirma(con, ana, k, subeler, donem, son_ay):
    import butce_takip
    kv.izin_iste(k, "analiz")
    kv.izin_iste(k, "tutar_gor")
    birimler, sonuc = kr.sube_birimleri(con), []
    for birim in dict.fromkeys(birimler[s] for s in _subeler_iste(con, k, subeler) if s in birimler):
        gider = int(round(sum(v or 0 for v in butce_takip.aylik_gider(ana, birim, int(donem), son_ay).get(GIDER_KODU, [])) * 100))
        kume = [s for s, b in birimler.items() if b == birim]
        m = sum(t for (_, ay), (t, _k) in maliyetler(con, k, kume, donem).items() if ay <= son_ay)
        sonuc.append({"birim": birim, "gider": gider, "maliyet": m, "fark": gider - m})
    return sonuc


def ozet_tablolari(con, k, subeler, donem, son_ay=None):
    d = doluluk(con, k, subeler, donem)
    s = [[x["okul"], x["ad"], x["arac"], x["firma"], GUZERGAH_YONLERI[x["yon"]], x["sabah"], x["aksam"], x["kapasite"], round(x["oran"] * 100, 1),
          "Kapasite aşıldı" if x["asim"] else ""] for x in d["guzergahlar"]]
    s += [[x["okul"], "OKUL TOPLAMI", None, None, None, x["sabah"], x["aksam"], x["kapasite"], round(x["oran"] * 100, 1), ""] for x in d["subeler"]]
    sayfalar = {"Doluluk": pd.DataFrame(s, columns=["Okul", "Güzergâh", "Araç", "Taşıyıcı firma", "Yön", "Sabah", "Akşam", "Kapasite", "Doluluk (%)", "Durum"])}
    if kv.izin(k, "tutar_gor"):
        g, tl = gelir_maliyet(con, k, subeler, donem, son_ay), lambda x: None if x is None else x / 100
        kol = lambda x: [tl(x["gelir"]), tl(x["maliyet"]), tl(x["fark"]), tl(x["ogrenci_basi"]), x["eksik"] or None]
        s = [[x["okul"], x["ad"], x["firma"]] + kol(x) for x in g["satirlar"]]
        s += [[x["okul"], "OKUL TOPLAMI", None] + kol(x) for x in g["subeler"]]
        if len(g["subeler"]) > 1:
            s.append(["BÜTÜN OKULLAR", None, None] + kol(g["toplam"]))
        sayfalar["Gelir ve maliyet"] = pd.DataFrame(s, columns=["Okul", "Güzergâh", "Taşıyıcı firma", "Gelir (KDV hariç)", "Maliyet (KDV hariç)", "Fark",
                                                                "Öğrenci başı aylık maliyet", "Maliyeti girilmemiş ay"])
    return sayfalar
