# Tüm hakları Dijital Eğitim'e aittir.
from datetime import date

import pandas as pd
import pandas_ayar

import kayit_belge as kb
import kayit_muhasebe as km
import kayit_sozlesme as ks
import kayit_vt as kv
import veritabani as vt
from kayit_sozlesme import Hata


def _bugun(b):
    return date.fromisoformat(str(b)[:10]) if b else date.today()


def tahsilat_orani(con, sirket_id, donem, grup="sube", bugun=None, sube_idler=None):
    bugun = _bugun(bugun).isoformat()
    if sube_idler is not None:
        return _tahsilat_orani_sinirli(con, sirket_id, donem, grup, bugun, {int(i) for i in sube_idler})
    t = km.hak_edilene_gore(con, km.taksit_durumu(con, sirket_id=sirket_id, donem=donem, bugun=bugun), (sirket_id, donem, None))
    sutun = ["grup", "ogrenci", "ayrilan", "tutar", "vadesi_gelen", "tahsil", "oran", "geciken"]
    if t.empty:
        return pd.DataFrame(columns=sutun)
    ids = sorted({int(x) for x in t["sozlesme_id"]})
    ayr = {r[0] for r in con.execute(f"SELECT id FROM sozlesmeler WHERE durum = 'ayrildi' AND id IN ({','.join('?' * len(ids))})", ids)}
    gecmis = ks.sube_gecmisleri(con) if grup == "sube" else {}
    if gecmis and set(ids) & set(gecmis):
        return _tahsilat_orani_nakilli(con, t, ayr, sirket_id, donem, bugun, gecmis, sutun)
    t = t.assign(grup=t["sube" if grup == "sube" else "sinif"], vg=t["tutar"].where(t["vade"] <= bugun, 0),
                 sure=t["sozlesme_id"].where(~t["sozlesme_id"].isin(ayr)), ayr=t["sozlesme_id"].where(t["sozlesme_id"].isin(ayr)),
                 vg_od=t["odenen"].where(t["vade"] <= bugun, 0), gec=t["kalan"].where(t["vade"] < bugun, 0))
    g = t.groupby("grup").agg(ogrenci=("sure", "nunique"), ayrilan=("ayr", "nunique"), tutar=("tutar", "sum"), vadesi_gelen=("vg", "sum"),
                              tahsil=("odenen", "sum"), vg_od=("vg_od", "sum"), geciken=("gec", "sum")).reset_index()
    g["oran"] = [round(o / v * 100, 1) if v else None for o, v in zip(g["vg_od"], g["vadesi_gelen"])]
    if grup == "sinif":
        g = g.assign(s=g["grup"].map(lambda x: ks.SINIFLAR.index(x) if x in ks.SINIFLAR else 99)).sort_values("s")
    return g[sutun].reset_index(drop=True)


def _tahsilat_orani_sinirli(con, sirket_id, donem, grup, bugun, kume):
    if grup == "sube":
        g = tahsilat_orani(con, sirket_id, donem, "sube", bugun)
        adlar = {r[0] for r in con.execute("SELECT ad FROM subeler WHERE sirket_id = ? AND id IN (%s)" % (",".join(str(i) for i in kume) or "NULL"), [sirket_id])}
        giden = g.attrs.get("nakil_giden") or {}
        g = g[g["grup"].isin(adlar)].reset_index(drop=True)
        g.attrs = {"nakil_giden": {a: n for a, n in giden.items() if a in adlar}}
        return g
    sutun = ["grup", "ogrenci", "ayrilan", "tutar", "vadesi_gelen", "tahsil", "oran", "geciken"]
    d = km.subeye_dagit(con, km.hak_edilene_gore(con, km.taksit_durumu(con, sirket_id=sirket_id, donem=donem, bugun=bugun), (sirket_id, donem, None)), bugun)
    d = d[d["sube_id"].isin(kume)]
    if d.empty:
        return pd.DataFrame(columns=sutun)
    ids, gecmis = sorted({int(x) for x in d["sozlesme_id"]}), ks.sube_gecmisleri(con)
    bilgi = {r[0]: r for r in con.execute(
        f"SELECT id, sinif, sube_id, durum, ayrilis_tarihi FROM sozlesmeler WHERE id IN ({','.join('?' * len(ids))})", ids)}
    ogrenci, ayrilan = {}, {}
    for sid, r in bilgi.items():
        ayr = r["durum"] == "ayrildi"
        gun = min(bugun, str(r["ayrilis_tarihi"])[:10]) if ayr and r["ayrilis_tarihi"] else bugun
        if ks.sube_tarihte(gecmis, sid, r["sube_id"], gun) in kume:
            s_ = ayrilan if ayr else ogrenci
            s_[r["sinif"]] = s_.get(r["sinif"], 0) + 1
    g = d.assign(grup=d["sozlesme_id"].map(lambda i: bilgi[int(i)]["sinif"])).groupby("grup").agg(
        tutar=("tutar", "sum"), vadesi_gelen=("vg", "sum"), tahsil=("tahsil", "sum"), vg_od=("vg_od", "sum"), geciken=("gec", "sum")).reset_index()
    g["ogrenci"], g["ayrilan"] = [ogrenci.get(x, 0) for x in g["grup"]], [ayrilan.get(x, 0) for x in g["grup"]]
    g["oran"] = [round(o / v * 100, 1) if v else None for o, v in zip(g["vg_od"], g["vadesi_gelen"])]
    g = g.assign(s=g["grup"].map(lambda x: ks.SINIFLAR.index(x) if x in ks.SINIFLAR else 99)).sort_values("s")
    return g[sutun].reset_index(drop=True)


def _tahsilat_orani_nakilli(con, t, ayr, sirket_id, donem, bugun, gecmis, sutun):
    d = km.subeye_dagit(con, t, bugun)
    adlar = {r[0]: r[1] for r in con.execute("SELECT id, ad FROM subeler")}
    ids = sorted({int(x) for x in d["sozlesme_id"]})
    bilgi = {r[0]: (r[1], r[2]) for r in con.execute(
        f"SELECT id, sube_id, ayrilis_tarihi FROM sozlesmeler WHERE id IN ({','.join('?' * len(ids))})", ids)}
    ogrenci, ayrilan = {}, {}
    for sid in ids:
        gun, ayr_t = bilgi[sid]
        if sid in ayr:
            ad = adlar.get(ks.sube_tarihte(gecmis, sid, gun, min(bugun, str(ayr_t)[:10]) if ayr_t else bugun))
            ayrilan[ad] = ayrilan.get(ad, 0) + 1
        else:
            ad = adlar.get(ks.sube_tarihte(gecmis, sid, gun, bugun))
            ogrenci[ad] = ogrenci.get(ad, 0) + 1
    d = d.assign(grup=d["sube_id"].map(adlar))
    g = d.groupby("grup").agg(tutar=("tutar", "sum"), vadesi_gelen=("vg", "sum"), tahsil=("tahsil", "sum"), vg_od=("vg_od", "sum"),
                              geciken=("gec", "sum")).reset_index()
    g["ogrenci"] = g["grup"].map(ogrenci).fillna(0).astype("int64")
    g["ayrilan"] = g["grup"].map(ayrilan).fillna(0).astype("int64")
    g["oran"] = [round(o / v * 100, 1) if v else None for o, v in zip(g["vg_od"], g["vadesi_gelen"])]
    g = g[sutun].reset_index(drop=True)
    g.attrs["nakil_giden"] = {adlar.get(s_): n for s_, n in km.nakil_gidenler(con, sirket_id, donem, None, bugun, ("onayli", "ayrildi")).items()}
    return g


def sube_birimleri(con):
    return {r["id"]: r["birim"] for r in con.execute("SELECT id, birim FROM subeler WHERE birim IS NOT NULL AND birim <> ''")}


def sube_birim_yaz(con, k, sube_id, birim):
    kv.izin_iste(k, "yonetim_yaz")
    yeni = (birim or "").strip() or None
    s = con.execute("SELECT sirket_id, birim FROM subeler WHERE id = ?", [sube_id]).fetchone()
    if not s:
        raise ks.Hata("Şube bulunamadı.")
    if yeni == (s["birim"] or None):
        return
    zaman = {r["ay"]: r["zaman"] or "" for r in kv.kapali_aylar(con, s["sirket_id"])}
    if zaman:
        ortak = lambda b: con.execute("SELECT 1 FROM subeler WHERE sirket_id = ? AND birim = ? AND id <> ?", [s["sirket_id"], b, sube_id]).fetchone()
        _, acilan, islenen = kv.fis_kapanislari(kv.yol())
        ana = vt.baglan()
        try:
            for b in (s["birim"], yeni):
                if not b or ortak(b):
                    continue
                uuidler = [u for u, in ana.execute("SELECT uuid FROM faturalar WHERE birim = ? AND uuid NOT IN (SELECT uuid FROM fatura_durum)", [b])]
                kapanis = ({(b, a): z for a, z in zaman.items()}, acilan, islenen)
                bulunan = vt.kapali_fisler(ana, uuidler, kapanis=kapanis) or vt.butce_ayi_kapali(ana, uuidler, kapanis=kapanis) \
                    or {u: a[0] for u, a in vt.kapali_ayda_reddedilenler(ana, b).items()}
                if bulunan:
                    raise vt.KapaliAy(vt.kapali_ay_iletisi(min(bulunan.values()), "bütçe bağı değişikliği", hic=min(bulunan.values()) not in zaman)
                                      + f" “{b}” biriminin kapalı aylarda {len(bulunan)} faturası var.")
        finally:
            ana.close()
    con.execute("UPDATE subeler SET birim = ? WHERE id = ?", [yeni, sube_id])
    kv.gunluk(con, k["ad"], "Şube bütçe birimine bağlandı", f"şube #{sube_id}", s["birim"], yeni or "bağ kaldırıldı")
    con.commit()


def kesin_kayit(con, birim, donem):
    subeler = [s for s, b in sube_birimleri(con).items() if b == birim]
    if not subeler:
        return None
    return con.execute(f"SELECT COUNT(*) FROM sozlesmeler WHERE sube_id IN ({','.join('?' * len(subeler))}) AND donem = ? "
                       "AND durum = 'onayli'", subeler + [int(donem)]).fetchone()[0]


def butce_gerceklesen(con, birim, donem, fatura_ay_sayisi=None):
    subeler = [s for s, b in sube_birimleri(con).items() if b == birim]
    if not subeler:
        return None
    aylar = [ks.ay_ekle(date(int(donem), 9, 1), i).strftime("%Y-%m") for i in range(12)]
    n = max(1, min(12, int(fatura_ay_sayisi or kv.ayar_sayi(con, "fatura_ay_sayisi", 10))))
    yer = ",".join("?" * len(subeler))
    tahakkuk, tahsilat, tahsilat_k = [0] * 12, [0] * 12, [0] * 12
    ogrenci = sozlesme_k = 0
    oranlar = {}
    gecmis = ks.sube_gecmisleri(con)
    kume, bugun_ = set(subeler), date.today().isoformat()
    ek_id = [sid for sid, l in gecmis.items() if any(s_ in kume for _, s_ in l)]
    ek_kosul = f" OR id IN ({','.join(str(int(i)) for i in ek_id)})" if ek_id else ""
    sirketi, kapali, listesiz = {r[0]: r[1] for r in con.execute("SELECT id, sirket_id FROM subeler")}, {}, set()
    sakli = {(r[0], r[1]) for r in con.execute("SELECT sirket_id, ay FROM kapali_aylar WHERE tahakkuk = 1")}
    kapali_fark = 0
    for s in con.execute(f"SELECT id, durum, donem, ayrilis_tarihi, tarih, sube_id FROM sozlesmeler WHERE (sube_id IN ({yer}){ek_kosul}) AND donem = ? "
                         "AND durum IN ('onayli', 'ayrildi')", subeler + [int(donem)]).fetchall():
        nakilli = s["id"] in gecmis
        ay_sube = km.ay_subeleri(con, s["id"], gecmis, s["sube_id"], aylar) if nakilli else None
        icinde = (lambda ay_: ay_sube.get(ay_) in kume) if nakilli else (lambda ay_: True)
        ogrenci += s["durum"] == "onayli" and ks.sube_tarihte(gecmis, s["id"], s["sube_id"], bugun_) in kume
        top = kdvsiz = sayilan = 0
        import kayit_aktarim as ka
        kalemler_ = con.execute(ka._KALEM_SQL, [s["id"]]).fetchall()
        sirket = sirketi.get(s["sube_id"])
        if sirket not in kapali:
            kapali[sirket] = {r["ay"] for r in kv.kapali_aylar(con, sirket)}
        for ay, _kl, p_, k_, l_ in ka.fatura_plani(con, s, kalemler_):
            sakli_mi = (sirket, ay) in sakli
            if not l_ and ay in kapali[sirket] and not sakli_mi:
                listesiz.add(ay)
            ay = ay if ay in aylar else aylar[-1]
            if icinde(ay):
                sayilan += p_ - k_
                if sakli_mi:
                    kapali_fark -= p_ - k_
                else:
                    tahakkuk[aylar.index(ay)] += p_ - k_
        for kl in kalemler_:
            dag = ka.kalem_dagilimi(con, kl["net"], kl["kdv_oran"], kl["kalem_id"], donem, s["tarih"], soz=s["id"])
            top += kl["net"]; kdvsiz += sum(p_ - k_ for _, p_, k_, _ in dag)
        sozlesme_k += sayilan
        oranlar[s["id"]] = kdvsiz / top if top else 1.0
    for sr, ay, tutar in con.execute(f"SELECT sirket_id, ay, SUM(tutar) FROM kapali_ay_tahakkuk WHERE sube_id IN ({yer}) AND donem = ? GROUP BY sirket_id, ay",
                                     subeler + [int(donem)]):
        if (sr, ay) in sakli:
            tahakkuk[aylar.index(ay) if ay in aylar else -1] += tutar
            kapali_fark += tutar

    def _subede(sid, sube_id, tarih, zaman):
        return (sube_id in kume) if sid not in gecmis else ks.tahsilat_subesi(con, gecmis, sid, sube_id, tarih, zaman) in kume

    for r in con.execute(f"SELECT h.tarih, h.tutar, h.sozlesme_id, s.sube_id, h.zaman FROM hareketler h JOIN sozlesmeler s ON s.id = h.sozlesme_id "
                         f"WHERE h.tur = 'tahsilat' AND h.iptal = 0 AND (s.sube_id IN ({yer}){ek_kosul.replace('id IN', 's.id IN')}) AND s.donem = ?",
                         subeler + [int(donem)]):
        if not _subede(r["sozlesme_id"], r["sube_id"], r["tarih"], r["zaman"]):
            continue
        a = r["tarih"][:7]
        i = aylar.index(a) if a in aylar else (0 if a < aylar[0] else None)
        if i is not None:
            tahsilat[i] += r["tutar"]
            tahsilat_k[i] += int(round(r["tutar"] * oranlar.get(r["sozlesme_id"], 1.0)))
    for r in con.execute(f"SELECT h.tarih, h.tutar, h.sozlesme_id, s.sube_id, h.tur, h.iptal_id, "
                         f"COALESCE((SELECT x.tarih FROM hareketler x WHERE x.id = h.iptal_id AND x.tur = 'tahsilat'), (SELECT MIN(t.tarih) FROM hareketler t WHERE "
                         f"t.tur = 'tahsilat' AND t.evrak_id = COALESCE((SELECT x.evrak_id FROM hareketler x WHERE x.id = h.iptal_id), h.evrak_id))) AS asil, "
                         f"COALESCE((SELECT x.zaman FROM hareketler x WHERE x.id = h.iptal_id AND x.tur = 'tahsilat'), (SELECT t.zaman FROM hareketler t WHERE "
                         f"t.tur = 'tahsilat' AND t.evrak_id = COALESCE((SELECT x.evrak_id FROM hareketler x WHERE x.id = h.iptal_id), h.evrak_id) "
                         f"ORDER BY t.tarih, t.id LIMIT 1)) AS asil_zaman, "
                         f"(SELECT x.tur FROM hareketler x WHERE x.id = h.iptal_id) AS asil_tur "
                         f"FROM hareketler h JOIN sozlesmeler s ON s.id = h.sozlesme_id "
                         f"WHERE h.iptal = 0 AND (h.tur = 'cek_karsiliksiz' OR (h.tur = 'ters' AND h.iptal_id IN (SELECT id FROM hareketler WHERE tur IN ('tahsilat', 'cek_karsiliksiz')))) "
                         f"AND (s.sube_id IN ({yer}){ek_kosul.replace('id IN', 's.id IN')}) AND s.donem = ?", subeler + [int(donem)]):
        if not _subede(r["sozlesme_id"], r["sube_id"], r["asil"] or r["tarih"], r["asil_zaman"]):
            continue
        a, yon = r["tarih"][:7], 1 if r["asil_tur"] == "cek_karsiliksiz" else -1
        i = aylar.index(a) if a in aylar else (0 if a < aylar[0] else None)
        if i is not None:
            tahsilat[i] += yon * r["tutar"]
            tahsilat_k[i] += yon * int(round(r["tutar"] * oranlar.get(r["sozlesme_id"], 1.0)))
    return {"aylar": aylar, "tahakkuk": tahakkuk, "tahsilat": tahsilat, "tahsilat_kdvsiz": tahsilat_k, "ogrenci": ogrenci,
            "sozlesme_kdvsiz": sozlesme_k, "subeler": subeler, "kapali_listesiz": sorted(listesiz), "kapali_fark": kapali_fark}


def kapali_listesiz_notu(g):
    a = (g or {}).get("kapali_listesiz")
    return (", ".join(f"{x[5:7]}/{x[:4]}" for x in a) + " kapalı ama fatura listesi üretilmemiş: bu aylardaki tahakkuk sözleşmelerin bugünkü hâline göre "
            "hesaplanır, sözleşme değişirse değişir. Listelenmiş ay değişmez.") if a else None


def kapali_fark_notu(g):
    f = (g or {}).get("kapali_fark")
    return (f"Kapalı aylar kapandıkları günkü rakamla gösterilir. Sözleşmeler sonradan değiştiği için bu ayların tablodaki toplamı, sözleşmelerin bugünkü "
            f"hâline göre {kv.tl(abs(f), False)} TL {'fazladır' if f > 0 else 'eksiktir'}.") if f else None


def plan_sinifi(ad):
    a = ks.buyuk(str(ad or ""))
    if "ANA" in a or "YAŞ" in a or "KREŞ" in a:
        return "Ana Sınıfı"
    rakam = "".join(c for c in a.split(".")[0] if c.isdigit()) or "".join(c for c in a if c.isdigit())
    return f"{int(rakam)}. Sınıf" if rakam and 1 <= int(rakam) <= 12 else None


def kontenjan(con, sube_id, donem, plan_siniflari=None):
    import json
    try:
        elle = json.loads(kv.ayar(con, f"kontenjan|{sube_id}|{donem}") or "null")
    except ValueError:
        elle = None
    if elle:
        return {k_: int(v) for k_, v in elle.items() if v not in (None, "")}, "ayar"
    if plan_siniflari:
        k = {}
        for s in plan_siniflari:
            ad = plan_sinifi(s.get("ad"))
            if ad and s.get("ogrenci"):
                k[ad] = k.get(ad, 0) + int(round(float(s["ogrenci"])))
        if k:
            return k, "plan"
    return {}, None


def kontenjan_yaz(con, k, sube_id, donem, siniflar):
    import json
    kv.izin_iste(k, "yonetim_yaz")
    temiz = {s: int(v) for s, v in (siniflar or {}).items() if v not in (None, "") and int(v) >= 0}
    kv.ayar_yaz(con, f"kontenjan|{sube_id}|{donem}", json.dumps(temiz, ensure_ascii=False) if temiz else None, k["ad"])


GORUSME_DURUMLARI = {"gorusuldu": "Görüşüldü", "dusunuyor": "Düşünüyor", "kayit": "Kayıt oldu", "vazgecti": "Vazgeçti"}
KAYNAKLAR = ["Tavsiye (veli / öğrenci)", "Tanıtım günü", "İnternet sitesi", "Sosyal medya", "Okulun önünden / tabela", "Diğer"]


def gorusme_kaydet(con, k, veri, gid=None):
    kv.izin_iste(k, "kayit_yaz")
    kv.sube_izni_iste(con, k, veri.get("sube_id"))
    if gid:
        _eski = con.execute("SELECT sube_id FROM gorusmeler WHERE id = ?", [gid]).fetchone()
        if not _eski:
            raise Hata("Görüşme bulunamadı.")
        kv.sube_izni_iste(con, k, _eski[0])
    veri = {a: (kv.vt.denetim_karakterlerini_at(d) if isinstance(d, str) else d) for a, d in veri.items()}
    ad = (veri.get("ogrenci_ad") or "").strip()
    if not ad and not (veri.get("veli_ad") or "").strip():
        raise Hata("Öğrenci ya da veli adını yazın.")
    durum = veri.get("durum") or "gorusuldu"
    if durum not in GORUSME_DURUMLARI:
        raise Hata("Geçersiz durum.")
    alan = ["sube_id", "donem", "tarih", "ogrenci_ad", "veli_ad", "telefon", "eposta", "sinif", "kaynak", "durum", "notlar", "ogrenci_id", "aydinlatma"]
    d = {a: veri.get(a) for a in alan}
    d["tarih"] = km._tarih(d["tarih"] or date.today())
    d["donem"] = int(d["donem"] or kv.donem_bugun())
    d["ogrenci_ad"], d["veli_ad"] = ks.buyuk(ad) if ad else None, ks.buyuk(veri.get("veli_ad").strip()) if (veri.get("veli_ad") or "").strip() else None
    d["durum"] = durum
    for a in ("telefon", "eposta", "sinif", "kaynak", "notlar"):
        d[a] = (str(d[a]).strip() or None) if d[a] else None
    if gid and "aydinlatma" not in veri:
        r = con.execute("SELECT aydinlatma FROM gorusmeler WHERE id = ?", [gid]).fetchone()
        d["aydinlatma"] = r[0] if r else 0
    else:
        d["aydinlatma"] = 1 if veri.get("aydinlatma") else 0
    if gid:
        con.execute(f"UPDATE gorusmeler SET {', '.join(a + ' = ?' for a in alan)} WHERE id = ?", [d[a] for a in alan] + [gid])
        kv.gunluk(con, k["ad"], "Görüşme güncellendi", f"görüşme #{gid}", None, GORUSME_DURUMLARI[durum])
    else:
        con.execute(f"INSERT INTO gorusmeler ({', '.join(alan)}, kaydeden, zaman) VALUES ({', '.join('?' * len(alan))}, ?, ?)",
                    [d[a] for a in alan] + [k["ad"], kv.simdi()])
        gid = con.execute("SELECT last_insert_rowid()").fetchone()[0]
        kv.gunluk(con, k["ad"], "Görüşme kaydedildi", f"görüşme #{gid}")
    con.commit()
    return gid


def gorusmeler(con, donem, sube_idler=None):
    k, d = ["g.donem = ?"], [int(donem)]
    if sube_idler is not None:
        k.append(f"g.sube_id IN ({','.join('?' * len(sube_idler)) or 'NULL'})"); d += list(sube_idler)
    return [dict(r) for r in con.execute(f"SELECT g.*, su.ad AS sube FROM gorusmeler g LEFT JOIN subeler su ON su.id = g.sube_id "
                                         f"WHERE {' AND '.join(k)} ORDER BY g.tarih DESC, g.id DESC", d)]


def _kayda_donen(con, g, donem):
    if g["ogrenci_id"]:
        oid = [g["ogrenci_id"]]
    elif g["ogrenci_ad"]:
        oid = [r[0] for r in con.execute("SELECT id, ad FROM ogrenciler").fetchall() if ks.buyuk(r[1]) == ks.buyuk(g["ogrenci_ad"])]
    else:
        return None
    if not oid:
        return None
    return con.execute(f"SELECT id, durum, tarih FROM sozlesmeler WHERE ogrenci_id IN ({','.join('?' * len(oid))}) AND donem = ? "
                       "AND durum <> 'iptal' ORDER BY id LIMIT 1", oid + [int(donem)]).fetchone()


def kayit_hunisi(con, donem, sube_idler=None):
    gl = gorusmeler(con, donem, sube_idler)
    sk = "" if sube_idler is None else f" AND sube_id IN ({','.join(str(int(i)) for i in sube_idler) or 'NULL'})"
    yeni = {r[0]: r[1] for r in con.execute(f"SELECT durum, COUNT(*) FROM sozlesmeler WHERE donem = ? AND onceki_id IS NULL AND durum <> 'iptal'{sk} "
                                            "GROUP BY durum", [int(donem)])}
    on_kayit = sum(yeni.values())
    kesin = yeni.get("onayli", 0) + yeni.get("ayrildi", 0)
    ayrilan = yeni.get("ayrildi", 0)
    donusen, gunler, kaynak = 0, [], {}
    for g in gl:
        s = _kayda_donen(con, g, donem)
        kk = kaynak.setdefault(g["kaynak"] or "Belirtilmedi", [0, 0])
        kk[0] += 1
        if s:
            donusen += 1; kk[1] += 1
            gunler.append(max(0, (date.fromisoformat(s["tarih"][:10]) - date.fromisoformat(g["tarih"][:10])).days))
    oran = lambda a, b: round(a / b * 100, 1) if b else None
    return {"asamalar": [("Görüşme", len(gl)), ("Taslak sözleşme", on_kayit), ("Onaylı kayıt", kesin), ("Ayrılan", ayrilan)],
            "oranlar": {"gorusmeden_kayda": oran(donusen, len(gl)), "on_kayittan_kesine": oran(kesin, on_kayit), "ayrilma": oran(ayrilan, kesin)},
            "donusen": donusen, "ort_gun": round(sum(gunler) / len(gunler), 1) if gunler else None,
            "kaynaklar": {a: tuple(v) for a, v in sorted(kaynak.items(), key=lambda x: -x[1][0])},
            "bekleyen": sum(1 for g in gl if g["durum"] in ("gorusuldu", "dusunuyor") and not _kayda_donen(con, g, donem))}


def nakit_durumu(con, sirket_id):
    hb = km.hesap_bakiyeleri(con, sirket_id)
    cek = km.cekler(con, sirket_id)
    ted = km.cari_bakiyeleri(con, sirket_id, "tedarikci")
    pay = lambda df, kosul: int(df[kosul]["bakiye"].sum()) if not df.empty else 0
    return {"hazir": pay(hb, hb["tur"].isin(["kasa", "banka", "pos"])) if not hb.empty else 0,
            "kasa": pay(hb, hb["tur"] == "kasa") if not hb.empty else 0, "banka": pay(hb, hb["tur"] == "banka") if not hb.empty else 0,
            "pos": pay(hb, hb["tur"] == "pos") if not hb.empty else 0,
            "alinan_cek": int(cek[(cek["yon"] == "alinan") & (cek["durum"] == "portfoy")]["tutar"].sum()) if not cek.empty else 0,
            "verilen_cek": int(cek[(cek["yon"] == "verilen") & (cek["durum"] == "verildi")]["tutar"].sum()) if not cek.empty else 0,
            "tedarikci": int(-ted[ted["bakiye"] < 0]["bakiye"].sum()) if not ted.empty else 0}


def merkez_kayit_ozeti(bugun, ana=None):
    import merkez_rapor as mr
    _tl_kurus, _dilimler, ASGARI_KISI = mr._tl_kurus, mr._dilimler, mr.ASGARI_KISI
    try:
        kc = kv.baglan()
    except Exception:
        return []
    sonuc = []
    try:
        donem = kv.donem_bugun(bugun)
        for sid, ad in kc.execute("SELECT id, ad FROM sirketler ORDER BY id").fetchall():
            if not kc.execute("SELECT 1 FROM sozlesmeler s JOIN subeler su ON su.id = s.sube_id WHERE su.sirket_id = ? LIMIT 1",
                              [sid]).fetchone() and not kc.execute("SELECT 1 FROM hesaplar WHERE sirket_id = ? LIMIT 1", [sid]).fetchone():
                continue
            o = km.ana_ozet(kc, sid, donem, bugun)
            td = km.taksit_durumu(kc, sirket_id=sid, donem=donem, bugun=bugun)
            tablo = lambda df: [[r.grup, int(r.ogrenci)] + ([_tl_kurus(r.tutar), _tl_kurus(r.tahsil), None if pd.isna(r.oran) else float(r.oran),
                                 _tl_kurus(r.geciken)] if int(r.ogrenci) >= ASGARI_KISI else [None, None, None, None]) for r in df.itertuples()]
            n = nakit_durumu(kc, sid)
            sonuc.append({
                "sirket": ad, "donem": donem,
                "ozet": {"ogrenci": int(o["ogrenci"]), "onceki": None if o["onceki"] is None else int(o["onceki"]),
                         "taslak": int(o["taslak"]), "ayrilan": int(o["ayrilan"]), "sozlesme": _tl_kurus(o["sozlesme"]),
                         "tahsil": _tl_kurus(o["tahsil"]), "kalan": _tl_kurus(o["kalan"]), "vadesi_gelen": _tl_kurus(o["vadesi_gelen"]),
                         "vadesi_gelen_odenen": _tl_kurus(o["vadesi_gelen_odenen"]), "geciken": _tl_kurus(o["geciken"]),
                         "geciken_veli": int(o["geciken_veli"])},
                "subeler": tablo(tahsilat_orani(kc, sid, donem, "sube", bugun)),
                "siniflar": tablo(tahsilat_orani(kc, sid, donem, "sinif", bugun)),
                "dilimler": _dilimler(td),
                "nakit": {k: _tl_kurus(v) for k, v in n.items()}})
    finally:
        kc.close()
    return sonuc
