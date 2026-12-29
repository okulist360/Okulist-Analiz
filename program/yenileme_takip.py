# Tüm hakları Dijital Eğitim'e aittir.
from datetime import date

import kayit_sozlesme as ks
import kayit_vt as kv
import veritabani as vt
from dosya_aktar import Hata

DURUMLAR = {"yeniledi": "Yeniledi", "kararsiz": "Kararsız", "ayrilacak": "Ayrılacak", "gorusulmedi": "Görüşülmedi"}
ELLE = ("kararsiz", "ayrilacak", "gorusulmedi")
NEDENLER = {"ucret": "Ücret", "tasinma": "Taşınma", "baska_okul": "Başka okul", "memnuniyet": "Memnuniyet", "mezuniyet": "Mezuniyet / kademe sonu",
            "diger": "Diğer"}
KADEME_SONU = {"Ana Sınıfı": "1. Sınıf", "4. Sınıf": "5. Sınıf", "8. Sınıf": "9. Sınıf"}
NOT_SINIRI = 300
NOT_IPUCU = "Sağlık bilgisi ve başka özel nitelikli bilgi yazmayın."


def _sinif_sirasi(s):
    return (ks.SINIFLAR.index(s), "") if s in ks.SINIFLAR else (len(ks.SINIFLAR), s or "")


def _yil_once(gun):
    try:
        return gun.replace(year=gun.year - 1)
    except ValueError:
        return gun.replace(year=gun.year - 1, day=28)


def _mevcut(con, donem, sube_idler=None):
    donem = int(donem)
    k, d = "s.donem = ? AND s.durum = 'onayli'", [donem + 1, donem]
    if sube_idler is not None:
        k += f" AND s.sube_id IN ({','.join('?' * len(sube_idler)) or 'NULL'})"
        d += [int(i) for i in sube_idler]
    satir = [dict(r) for r in con.execute(
        "SELECT s.id, s.ogrenci_id, o.ad AS ogrenci, v.ad AS veli, s.sube_id, su.ad AS sube, s.sinif, y.durum AS yeni_durum, y.tarih AS yeni_tarih, "
        "y.no AS yeni_no FROM sozlesmeler s JOIN ogrenciler o ON o.id = s.ogrenci_id JOIN veliler v ON v.id = s.veli_id "
        "JOIN subeler su ON su.id = s.sube_id LEFT JOIN sozlesmeler y ON y.ogrenci_id = s.ogrenci_id AND y.donem = ? AND y.durum <> 'iptal' "
        f"WHERE {k}", d)]
    var = {r[0] for r in con.execute("SELECT DISTINCT sinif FROM ilan_ucretleri WHERE donem IN (?, ?) AND tutar > 0 UNION "
                                     "SELECT DISTINCT sinif FROM sozlesmeler WHERE donem IN (?, ?) AND durum <> 'iptal'", [donem, donem + 1] * 2)}
    for r in satir:
        mezun = r["sinif"] == ks.SINIFLAR[-1] or (r["sinif"] in KADEME_SONU and KADEME_SONU[r["sinif"]] not in var)
        r["girer"] = not mezun or r["yeni_durum"] in ("onayli", "ayrildi")
    return sorted(satir, key=lambda r: (r["sube"], _sinif_sirasi(r["sinif"]), ks.buyuk(r["ogrenci"])))


def _elle(con, hedef):
    return {r["ogrenci_id"]: dict(r) for r in con.execute(
        "SELECT * FROM yt_durum WHERE id IN (SELECT MAX(id) FROM yt_durum WHERE donem = ? GROUP BY ogrenci_id)", [int(hedef)])}


def liste(con, k, donem, sube_idler=None):
    sube_idler = kv.okuma_izni(con, k, "gor", sube_idler)
    elle = _elle(con, int(donem) + 1)
    satir = _mevcut(con, donem, sube_idler)
    gorur = k is kv.PROGRAM or kv.izin(k, "ayrilma_nedeni")
    for r in satir:
        e = elle.get(r["ogrenci_id"]) or {}
        r["neden_gizli"] = not gorur and bool(e.get("neden") or e.get("notlar"))
        r.update(neden=e.get("neden") if gorur else None, notlar=e.get("notlar") if gorur else None, kullanici=e.get("kullanici"), zaman=e.get("zaman"),
                 taslak=r["yeni_durum"] not in (None, "onayli", "ayrildi"), kaynak="elle" if e else "")
        if r["yeni_durum"] == "onayli":
            r.update(durum="yeniledi", kaynak="sözleşme", neden=None)
        elif r["yeni_durum"] == "ayrildi":
            r.update(durum="ayrilacak", kaynak="sözleşme (ayrıldı)")
        elif not r["girer"]:
            r.update(durum=None)
        else:
            r["durum"] = e.get("durum") or "gorusulmedi"
    return satir


def say(satirlar):
    payda = [r for r in satirlar if r["girer"]]
    n = {d: sum(1 for r in payda if r["durum"] == d) for d in DURUMLAR}
    return {"mevcut": len(satirlar), "mezun": len(satirlar) - len(payda), "payda": len(payda), **n,
            "oran": round(n["yeniledi"] / len(payda) * 100, 1) if payda else None}


def kirilim(satirlar, sinifli=True):
    g = {}
    for r in satirlar:
        g.setdefault((r["sube"], r["sube_id"], r["sinif"] if sinifli else ""), []).append(r)
    return [(x[0], x[2], say(g[x])) for x in sorted(g, key=lambda x: (x[0], x[1], _sinif_sirasi(x[2])))]


def nedenler(satirlar):
    s = {}
    for r in satirlar:
        if r["girer"] and r["durum"] in ("ayrilacak", "kararsiz"):
            s.setdefault(r["neden"], {"ayrilacak": 0, "kararsiz": 0})[r["durum"]] += 1
    return [(NEDENLER.get(n, "Neden yazılmadı"), x["ayrilacak"], x["kararsiz"])
            for n, x in sorted(s.items(), key=lambda a: (a[0] is None, -sum(a[1].values()), a[0] or ""))]


def gecen_yil(con, k, donem, sube_idler=None, bugun=None):
    sube_idler = kv.okuma_izni(con, k, "gor", sube_idler)
    gun = _yil_once(bugun or date.today()).isoformat()
    payda = [r for r in _mevcut(con, int(donem) - 1, sube_idler) if r["girer"]]
    if not payda:
        return None
    yenileyen = [r for r in payda if r["yeni_durum"] == "onayli"]
    n = sum(1 for r in yenileyen if str(r["yeni_tarih"])[:10] <= gun)
    return {"gun": gun, "yenileyen": n, "payda": len(payda), "oran": round(n / len(payda) * 100, 1), "sonuc": len(yenileyen)}


def durum_yaz(con, k, donem, ogrenci_idler, durum, neden=None, notlar=None):
    kv.izin_iste(k, "kayit_yaz")
    if durum not in ELLE:
        raise Hata("Durumu seçin. “Yeniledi” elle yazılmaz; sözleşme onaylanınca kendiliğinden görünür.")
    if neden and neden not in NEDENLER:
        raise Hata("Nedeni listeden seçin.")
    gorur = kv.izin(k, "ayrilma_nedeni")
    if durum == "ayrilacak" and not neden and gorur:
        raise Hata("Ayrılacak öğrenci için neden seçin.")
    if durum == "gorusulmedi":
        neden = notlar = None
    metin = " ".join(vt.denetim_karakterlerini_at(notlar or "").split())
    if len(metin) > NOT_SINIRI:
        raise Hata(f"Not en çok {NOT_SINIRI} karakter olabilir (yazdığınız: {len(metin)}).")
    idler = sorted({int(i) for i in ogrenci_idler})
    if not idler:
        raise Hata("Listeden en az bir öğrenci seçin.")
    satir = {r["ogrenci_id"]: r for r in liste(con, kv.PROGRAM, donem)}
    for i in idler:
        r = satir.get(i)
        if r is None:
            raise Hata(f"Seçilen öğrencinin {kv.donem_etiketi(int(donem))} döneminde onaylı sözleşmesi yok.")
        kv.sube_izni_iste(con, k, r["sube_id"])
        if r["yeni_durum"] in ("onayli", "ayrildi"):
            raise Hata("Gelecek dönem sözleşmesi onaylanan öğrenciye durum yazılmaz; durum sözleşmeden gelir.")
        if not r["girer"]:
            raise Hata("Mezun olacak sınıftaki öğrenci yenileme takibine girmez.")
        if durum == "ayrilacak" and not neden and not (r["durum"] == durum and r["neden"]):
            raise Hata("Ayrılacak öğrenci için neden seçin.")
    hedef, zaman, secilen = int(donem) + 1, kv.simdi(), neden
    ad = lambda d, n: DURUMLAR[d] + (f" ({NEDENLER[n]})" if n else "")
    for i in idler:
        r, neden, notu = satir[i], secilen, kv.kimlik_maskele(metin) or None
        if not gorur and r["durum"] == durum:
            neden, notu = neden or r["neden"], notu or r["notlar"]
        con.execute("INSERT INTO yt_durum (ogrenci_id, donem, durum, neden, notlar, kullanici, zaman) VALUES (?, ?, ?, ?, ?, ?, ?)",
                    [i, hedef, durum, neden or None, notu, k["ad"], zaman])
        kv.gunluk(con, k["ad"], "Yenileme durumu yazıldı", f"öğrenci #{i} · {kv.donem_etiketi(hedef)}", ad(r["durum"], r["neden"]), ad(durum, neden))
    con.commit()
    return len(idler)


def hedef_oran(con, k, donem):
    kv.okuma_izni(con, k, "gor")
    """Elle girilen hedef yenileme oranı (%); girilmemişse None. donem: biten dönem (ayar hedef döneme yazılır)."""
    v = kv.ayar(con, f"yenileme_hedef|{int(donem) + 1}")
    return float(v) if v not in (None, "") else None


def hedef_yaz(con, k, donem, oran):
    kv.izin_iste(k, "yonetim_yaz")
    if oran is not None and not 0 <= float(oran) <= 100:
        raise Hata("Hedef oran 0 ile 100 arasında olmalı.")
    eski = hedef_oran(con, k, donem)
    kv.ayar_yaz(con, f"yenileme_hedef|{int(donem) + 1}", "" if oran is None else f"{float(oran):g}")
    kv.gunluk(con, k["ad"], "Hedef yenileme oranı yazıldı", kv.donem_etiketi(int(donem) + 1), "" if eski is None else f"%{eski:g}",
              "" if oran is None else f"%{float(oran):g}")
    con.commit()


def notlari_sil(con, ogrenci_id):
    con.execute("UPDATE yt_durum SET notlar = NULL WHERE ogrenci_id = ?", [ogrenci_id])


def ogrenci_dokumu(con, veli_id):
    return [(r["ogrenci"], kv.donem_etiketi(r["donem"]), DURUMLAR.get(r["durum"], r["durum"]) + (f" ({NEDENLER.get(r['neden'], r['neden'])})" if r["neden"] else ""),
             r["notlar"] or "")
            for r in con.execute("SELECT y.*, o.ad AS ogrenci FROM yt_durum y JOIN ogrenciler o ON o.id = y.ogrenci_id WHERE o.veli_id = ? "
                                 "OR o.id IN (SELECT ogrenci_id FROM sozlesmeler WHERE veli_id = ?) ORDER BY y.id", [veli_id, veli_id])]
