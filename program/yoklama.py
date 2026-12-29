# Tüm hakları Dijital Eğitim'e aittir.
import re
from datetime import date

import pandas as pd

import kayit_vt as kv

TABLOLAR = kv.YOKLAMA_TABLOLARI

SABIT_TATIL = {(1, 1): "Yılbaşı", (4, 23): "23 Nisan", (5, 1): "1 Mayıs", (5, 19): "19 Mayıs", (7, 15): "15 Temmuz", (8, 30): "30 Ağustos", (10, 29): "29 Ekim"}
CATISMA = "Bu yoklama siz açtıktan sonra değişti – yenileyin. İşaretledikleriniz kaydedilmedi; başkasının yazdığı silinmedi."

DURUMLAR = {"var": "Var", "yok": "Yok", "gec": "Geç", "izinli": "İzinli"}
EOKUL_NOTU = "Resmî devamsızlık kaydı e-Okul'dadır. Bu yoklama okul içi takip içindir; veliye bildirim gönderilmez."


class Hata(ValueError):
    pass


def _ad(k):
    return (k or {}).get("ad") or ""


def _tarih(t):
    t = t.isoformat() if isinstance(t, date) else str(t or "")[:10]
    try:
        return date.fromisoformat(t)
    except ValueError:
        raise Hata("Tarih geçersiz.") from None


def donem_araligi(donem):
    return f"{int(donem)}-09-01", f"{int(donem) + 1}-08-31"


def _kisit(con, k):
    return kv.sube_kisiti(con, k)


def siniflar(con, k, sube_id=None):
    kisit = _kisit(con, k)
    q = ("SELECT c.id, c.ad, c.sube_id, COALESCE(s.okul_adi, s.ad) AS sube FROM eg_siniflar c JOIN subeler s ON s.id = c.sube_id "
         "WHERE c.aktif = 1" + (" AND c.sube_id = ?" if sube_id else ""))
    liste = [dict(r) for r in con.execute(q, [sube_id] if sube_id else []) if kisit is None or r["sube_id"] in kisit]
    return sorted(liste, key=lambda r: (r["sube"], _sinif_sirasi(r["ad"]), r["ad"]))


def _sinif_sirasi(ad):
    d = derece(ad)
    return -1 if d is None else d


def derece(ad):
    a = (ad or "").strip()
    m = re.match(r"^(\d{1,2})", a)
    if m:
        return int(m.group(1))
    return 0 if a.casefold().startswith("ana") else None


def _sinif(con, k, sinif_id):
    r = con.execute("SELECT id, ad, sube_id FROM eg_siniflar WHERE id = ?", [sinif_id]).fetchone()
    if not r:
        raise Hata("Sınıf bulunamadı.")
    kv.sube_izni_iste(con, k, r["sube_id"])
    return r


def atama_listesi(con, k, sube_id, donem):
    kv.izin_iste(k, "egitim_gor")
    kv.sube_izni_iste(con, k, sube_id)
    adaylar = {}
    for c in siniflar(con, k, sube_id):
        adaylar.setdefault(derece(c["ad"]), []).append(c)
    sonuc = []
    for r in con.execute("SELECT o.id, o.ad, s.sinif, c.id AS sinif_id, c.ad AS sinif_ad FROM sozlesmeler s JOIN ogrenciler o ON o.id = s.ogrenci_id "
                         "LEFT JOIN yk_sinif_ogrenci y ON y.ogrenci_id = o.id AND y.donem = s.donem LEFT JOIN eg_siniflar c ON c.id = y.sinif_id AND c.sube_id = s.sube_id "
                         "WHERE s.sube_id = ? AND s.donem = ? AND s.durum = 'onayli' ORDER BY o.ad", [sube_id, int(donem)]):
        uyan = adaylar.get(derece(r["sinif"])) or []
        sonuc.append({"ogrenci_id": r["id"], "ogrenci": r["ad"], "sozlesme_sinif": r["sinif"], "sinif_id": r["sinif_id"],
                      "sinif": r["sinif_ad"], "oneri_id": uyan[0]["id"] if len(uyan) == 1 else None})
    return sonuc


def ata(con, k, ogrenci_id, donem, sinif_id):
    kv.izin_iste(k, "egitim_yaz")
    s = con.execute("SELECT sube_id FROM sozlesmeler WHERE ogrenci_id = ? AND donem = ? AND durum = 'onayli'", [ogrenci_id, int(donem)]).fetchone()
    if not s:
        raise Hata("Öğrencinin bu dönemde onaylı sözleşmesi yok.")
    kv.sube_izni_iste(con, k, s["sube_id"])
    if sinif_id is None:
        con.execute("DELETE FROM yk_sinif_ogrenci WHERE ogrenci_id = ? AND donem = ?", [ogrenci_id, int(donem)])
        kv.gunluk(con, _ad(k), "Yoklama sınıfı kaldırıldı", f"öğrenci #{ogrenci_id} · {kv.donem_etiketi(donem)}")
        return
    c = _sinif(con, k, sinif_id)
    if c["sube_id"] != s["sube_id"]:
        raise Hata("Sınıf, öğrencinin sözleşmesindeki şubede değil.")
    con.execute("INSERT INTO yk_sinif_ogrenci (ogrenci_id, donem, sinif_id, kullanici, zaman) VALUES (?, ?, ?, ?, ?) "
                "ON CONFLICT(ogrenci_id, donem) DO UPDATE SET sinif_id = excluded.sinif_id, kullanici = excluded.kullanici, zaman = excluded.zaman",
                [ogrenci_id, int(donem), c["id"], _ad(k), kv.simdi()])
    kv.gunluk(con, _ad(k), "Yoklama sınıfı atandı", f"öğrenci #{ogrenci_id} · {kv.donem_etiketi(donem)} · {c['ad']}")


def toplu_ata(con, k, ogrenci_idler, donem, sinif_id):
    kv.izin_iste(k, "egitim_yaz")
    if not ogrenci_idler or sinif_id is None:
        raise Hata("Öğrencileri ve sınıfı seçin.")
    for oid in ogrenci_idler:
        ata(con, k, int(oid), donem, sinif_id)
    return len(ogrenci_idler)


def otomatik_ata(con, k, sube_id, donem):
    kv.izin_iste(k, "egitim_yaz")
    n = 0
    for a in atama_listesi(con, k, sube_id, donem):
        if a["sinif_id"] is None and a["oneri_id"]:
            ata(con, k, a["ogrenci_id"], donem, a["oneri_id"])
            n += 1
    return n


def sinif_ogrencileri(con, k, sinif_id, donem):
    kv.izin_iste(k, "egitim_gor")
    _sinif(con, k, sinif_id)
    return [(r["id"], r["ad"]) for r in con.execute(
        "SELECT o.id, o.ad FROM yk_sinif_ogrenci y JOIN ogrenciler o ON o.id = y.ogrenci_id JOIN sozlesmeler s ON s.ogrenci_id = o.id "
        "AND s.donem = y.donem AND s.durum = 'onayli' JOIN eg_siniflar c ON c.id = y.sinif_id AND c.sube_id = s.sube_id WHERE y.sinif_id = ? AND y.donem = ? ORDER BY o.ad", [sinif_id, int(donem)])]


def nakil_atamasini_kapat(con, ad, ogrenci_id, donem, yeni_sube_id):
    r = con.execute("SELECT c.ad, c.sube_id FROM yk_sinif_ogrenci y JOIN eg_siniflar c ON c.id = y.sinif_id WHERE y.ogrenci_id = ? AND y.donem = ?",
                    [ogrenci_id, int(donem)]).fetchone()
    if r and r["sube_id"] != int(yeni_sube_id):
        con.execute("DELETE FROM yk_sinif_ogrenci WHERE ogrenci_id = ? AND donem = ?", [ogrenci_id, int(donem)])
        kv.gunluk(con, ad, "Yoklama sınıfı kaldırıldı", f"öğrenci #{ogrenci_id} · {kv.donem_etiketi(donem)} · nakil", r["ad"], None)


def dolu_siniflar(con, donem):
    return {r[0] for r in con.execute(
        "SELECT DISTINCT y.sinif_id FROM yk_sinif_ogrenci y JOIN eg_siniflar c ON c.id = y.sinif_id JOIN sozlesmeler s ON s.ogrenci_id = y.ogrenci_id "
        "AND s.donem = y.donem AND s.durum = 'onayli' AND s.sube_id = c.sube_id WHERE y.donem = ?", [int(donem)])}


def gun_uyarilari(con, sube_id, tarih, bugun=None):
    t, bugun = _tarih(tarih), bugun or date.today()
    donem, sonuc = kv.donem_bugun(t), []
    if t < bugun:
        sonuc.append("geçmiş bir gün")
    if t.weekday() >= 5:
        sonuc.append("Cumartesi" if t.weekday() == 5 else "Pazar")
    r = con.execute("SELECT ad FROM eg_tatil WHERE sube_id = ? AND tarih = ? AND kod = 'T'", [sube_id, t.isoformat()]).fetchone()
    if r or (t.month, t.day) in SABIT_TATIL:
        sonuc.append("resmî tatil (" + ((r and r["ad"]) or SABIT_TATIL.get((t.month, t.day)) or "okulun tatil günü") + ")")
    bas, bit = kv.ayar(con, f"ogretim_bas|{donem}"), kv.ayar(con, f"ogretim_bit|{donem}")
    if (t.isoformat() < bas if bas else t.month == 8) or (t.isoformat() > bit if bit else t.month in (7, 8)):
        sonuc.append("öğretim yılının dışında")
    return sonuc


def yoklama(con, k, sinif_id, tarih, saat):
    kv.izin_iste(k, "egitim_gor")
    _sinif(con, k, sinif_id)
    return {r["ogrenci_id"]: r["durum"] for r in con.execute(
        "SELECT ogrenci_id, durum FROM yk_yoklama WHERE sinif_id = ? AND tarih = ? AND saat = ?", [sinif_id, _tarih(tarih).isoformat(), int(saat)])}


def baska_sinifta(con, k, sinif_id, tarih, saat, donem=None):
    kv.izin_iste(k, "egitim_gor")
    idler = [i for i, _ in sinif_ogrencileri(con, k, sinif_id, donem or kv.donem_bugun(_tarih(tarih)))]
    if not idler:
        return {}
    return {r["ogrenci_id"]: (r["durum"], r["ad"] or "") for r in con.execute(
        f"SELECT y.ogrenci_id, y.durum, c.ad FROM yk_yoklama y LEFT JOIN eg_siniflar c ON c.id = y.sinif_id WHERE y.tarih = ? AND y.saat = ? AND y.sinif_id <> ? "
        f"AND y.ogrenci_id IN ({','.join('?' * len(idler))})", [_tarih(tarih).isoformat(), int(saat), sinif_id] + idler)}


def yoklama_kaydet(con, k, sinif_id, tarih, saat, durumlar, acilis=None, baska=None):
    import kayit_muhasebe as km
    kv.izin_iste(k, "egitim_yaz")
    c = _sinif(con, k, sinif_id)
    t = _tarih(tarih)
    if t.isoformat() > km.ileri_tarih_siniri():
        raise Hata("Yoklama ileri bir tarihe girilemez.")
    if int(saat) < 0:
        raise Hata("Ders saati geçersiz.")
    if not durumlar:
        raise Hata("Yoklamada öğrenci yok.")
    donem = kv.donem_bugun(t)
    sinifta = {i for i, _ in sinif_ogrencileri(con, k, sinif_id, donem)}
    for oid, d in durumlar.items():
        if d not in DURUMLAR:
            raise Hata("Yoklama durumu var / yok / geç / izinli olmalı.")
        if int(oid) not in sinifta:
            raise Hata("Yoklamadaki bir öğrenci bu sınıfa atanmamış.")
    yer = ",".join("?" * len(durumlar))
    kayitli = {r["ogrenci_id"]: r["durum"] for r in con.execute(f"SELECT ogrenci_id, durum FROM yk_yoklama WHERE tarih = ? AND saat = ? AND ogrenci_id IN ({yer})",
                                                                [t.isoformat(), int(saat)] + [int(o) for o in durumlar])}
    bu_sinifta = {o: d for o, d in yoklama(con, k, sinif_id, t, saat).items() if o in {int(x) for x in durumlar}}
    if acilis is not None and bu_sinifta != {int(o): d for o, d in acilis.items() if int(o) in {int(x) for x in durumlar}}:
        raise kv.Catisma(CATISMA)
    if acilis is not None:
        gorulen = {int(o): v[0] for o, v in (baska or {}).items()}
        for o, (d, sinif) in baska_sinifta(con, k, sinif_id, t, saat, donem).items():
            if o in durumlar and d != "var" and durumlar[o] != d and gorulen.get(o) != d:
                raise kv.Catisma(f"Bir öğrencinin bu saatteki yoklaması {sinif} sınıfında “{DURUMLAR[d]}” olarak yazılmış; ekranınız bunu göstermiyor – yenileyin.")
    degisen = [(int(o), kayitli.get(int(o)), d) for o, d in durumlar.items() if kayitli.get(int(o)) != d and (kayitli or d != "var")]
    simdi = kv.simdi()
    for oid, d in durumlar.items():
        con.execute("INSERT INTO yk_yoklama (sinif_id, ogrenci_id, tarih, saat, durum, kullanici, zaman) VALUES (?, ?, ?, ?, ?, ?, ?) "
                    "ON CONFLICT(ogrenci_id, tarih, saat) DO UPDATE SET sinif_id = excluded.sinif_id, durum = excluded.durum, "
                    "kullanici = excluded.kullanici, zaman = excluded.zaman", [sinif_id, int(oid), t.isoformat(), int(saat), d, _ad(k), simdi])
    sayi = {d: list(durumlar.values()).count(d) for d in DURUMLAR}
    kv.gunluk(con, _ad(k), "Yoklama", f"{c['ad']} · {t.isoformat()} · {int(saat) + 1}. saat",
              " · ".join(f"öğrenci #{o} {DURUMLAR.get(e, 'kayıt yok')}" for o, e, _ in degisen) or None if kayitli else None,
              " / ".join(f"{DURUMLAR[d]} {n}" for d, n in sayi.items() if n) + "".join(f" · öğrenci #{o} {DURUMLAR[y]}" for o, _, y in degisen))
    return len(durumlar)


def ozet(con, k, sinif_idler, bas, bit):
    kv.izin_iste(k, "egitim_gor")
    idler = [c["id"] for c in siniflar(con, k) if c["id"] in {int(i) for i in sinif_idler}]
    kolon = ["Öğrenci", "Sınıf", "Yoklama (saat)", "Yok (saat)", "Yok (gün)", "Geç", "İzinli"]
    if not idler:
        return pd.DataFrame(columns=kolon)
    yer = ",".join("?" * len(idler))
    satirlar = con.execute(
        f"SELECT o.ad, c.ad AS sinif, COUNT(*) AS n, SUM(y.durum = 'yok') AS yok, COUNT(DISTINCT CASE WHEN y.durum = 'yok' THEN y.tarih END) AS yok_gun, "
        f"SUM(y.durum = 'gec') AS gec, SUM(y.durum = 'izinli') AS izinli FROM yk_yoklama y JOIN ogrenciler o ON o.id = y.ogrenci_id "
        f"JOIN eg_siniflar c ON c.id = y.sinif_id WHERE y.sinif_id IN ({yer}) AND y.tarih BETWEEN ? AND ? "
        f"GROUP BY y.ogrenci_id, y.sinif_id ORDER BY c.ad, o.ad", idler + [str(bas)[:10], str(bit)[:10]]).fetchall()
    return pd.DataFrame([[r["ad"], r["sinif"], r["n"], r["yok"], r["yok_gun"], r["gec"], r["izinli"]] for r in satirlar], columns=kolon)


def sinif_listesi(con, k, sinif_id, donem, bas=None, bit=None):
    b, s = donem_araligi(donem)
    bas, bit = bas or b, bit or s
    sayi = {r["ogrenci_id"]: r for r in con.execute(
        "SELECT ogrenci_id, SUM(durum = 'yok') AS yok, COUNT(DISTINCT CASE WHEN durum = 'yok' THEN tarih END) AS yok_gun, "
        "SUM(durum = 'gec') AS gec, SUM(durum = 'izinli') AS izinli FROM yk_yoklama WHERE sinif_id = ? AND tarih BETWEEN ? AND ? "
        "GROUP BY ogrenci_id", [sinif_id, str(bas)[:10], str(bit)[:10]])}
    satir = []
    for n, (oid, ad) in enumerate(sinif_ogrencileri(con, k, sinif_id, donem), 1):
        r = sayi.get(oid)
        satir.append([n, ad] + ([int(r["yok"]), int(r["yok_gun"]), int(r["gec"]), int(r["izinli"])] if r else [0, 0, 0, 0]))
    return pd.DataFrame(satir, columns=["Sıra", "Öğrenci", "Yok (saat)", "Yok (gün)", "Geç", "İzinli"])

