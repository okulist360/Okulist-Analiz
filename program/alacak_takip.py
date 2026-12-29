# Tüm hakları Dijital Eğitim'e aittir.
from datetime import date

import kayit_muhasebe as km
import kayit_vt as kv
import veritabani as vt
from dosya_aktar import Hata

YOLLAR = {"telefon": "Telefon", "yuz_yuze": "Yüz yüze", "diger": "Diğer"}
SONUCLAR = {"ulasilamadi": "Ulaşılamadı", "soz": "Ödeme sözü", "itiraz": "İtiraz", "diger": "Diğer"}
HATALI = "hatali"
SONUC_ADLARI = {**SONUCLAR, HATALI: "Hatalı kayıt"}
SOZ_DURUMLARI = {"bekliyor": "bekleniyor", "bugun": "bugün", "tutuldu": "tutuldu", "kismen": "kısmen tutuldu", "tutulmadi": "tutulmayan söz",
                 "degisti": "yerine yeni söz alındı"}
NOT_SINIRI = 300
NOT_IPUCU = "Sağlık bilgisi ve başka özel nitelikli bilgi yazmayın."


def _gun(t):
    return f"{t[8:10]}.{t[5:7]}.{t[:4]}" if t else ""


def _bugun(b):
    return km._tarih(b or date.today())


def soz_durumu(soz_tarihi, tutar, odemeler, bugun):
    zamaninda = sum(t for g, t in odemeler if g <= min(soz_tarihi, bugun))
    if zamaninda >= tutar:
        return "tutuldu", zamaninda, False
    if bugun <= soz_tarihi:
        return ("bugun" if bugun == soz_tarihi else "bekliyor"), zamaninda, False
    return ("kismen" if zamaninda > 0 else "tutulmadi"), zamaninda, sum(t for g, t in odemeler if g <= bugun) >= tutar


def _tahsilatlar(con, sirket_id):
    s = {}
    for sid, hid, gun, tutar in con.execute(
            "SELECT h.sozlesme_id, h.id, h.tarih, h.tutar FROM hareketler h LEFT JOIN evraklar ev ON ev.id = h.evrak_id WHERE h.tur = 'tahsilat' "
            "AND h.sirket_id = ? AND h.iptal = 0 AND COALESCE(ev.durum, '') NOT IN ('karsiliksiz', 'iade') "
            "AND h.id NOT IN (SELECT iptal_id FROM hareketler WHERE iptal_id IS NOT NULL) "
            "AND h.sozlesme_id IN (SELECT sozlesme_id FROM at_gorusme_sozlesme)", [sirket_id]):
        s.setdefault(sid, []).append((hid, str(gun)[:10], int(tutar)))
    return s


def _hesapla(con, sirket_id, bugun):
    bag, subeler, donemler, ogrenciler = {}, {}, {}, {}
    for gid, sid, sube, donem, oid in con.execute(
            "SELECT b.gorusme_id, b.sozlesme_id, s.sube_id, s.donem, s.ogrenci_id FROM at_gorusme_sozlesme b JOIN sozlesmeler s ON s.id = b.sozlesme_id "
            "JOIN at_gorusmeler g ON g.id = b.gorusme_id WHERE g.sirket_id = ?", [sirket_id]):
        bag.setdefault(gid, set()).add(sid)
        subeler.setdefault(gid, set()).add(sube)
        donemler.setdefault(gid, set()).add(donem)
        ogrenciler.setdefault(gid, set()).add(oid)
    sube_ad = {r[0]: r[1] for r in con.execute("SELECT id, ad FROM subeler")}
    ogr_ad = {r[0]: r[1] for r in con.execute("SELECT id, ad FROM ogrenciler WHERE id IN (SELECT s.ogrenci_id FROM at_gorusme_sozlesme b "
                                              "JOIN sozlesmeler s ON s.id = b.sozlesme_id)")}
    tahsil = _tahsilatlar(con, sirket_id)
    liste = [dict(r) for r in con.execute("SELECT g.*, v.ad AS veli FROM at_gorusmeler g JOIN veliler v ON v.id = g.veli_id WHERE g.sirket_id = ? "
                                          "ORDER BY g.id", [sirket_id])]
    duzeltilmis = {g["duzeltilen_id"] for g in liste if g["duzeltilen_id"]}
    for g in liste:
        i = g["id"]
        g.update(sozlesmeler=bag.get(i, set()), sube_idler=subeler.get(i, set()), donemler=donemler.get(i, set()), ogrenci_idler=ogrenciler.get(i, set()),
                 sube=", ".join(sorted(sube_ad.get(x, "") for x in subeler.get(i, ()))),
                 ogrenci=", ".join(sorted(ogr_ad.get(x, "") for x in ogrenciler.get(i, ()))),
                 gecerli=i not in duzeltilmis and g["sonuc"] != HATALI, duzeltildi=i in duzeltilmis, soz_durum=None, odenen=0, kapandi=False,
                 esas_tutar=None)
    sozler = [g for g in liste if g["gecerli"] and g["sonuc"] == "soz"]
    for g in sozler:
        g["esas_tutar"] = int(g["soz_tutari"] or g["geciken"])
        yeni = any(x is not g and x["sozlesmeler"] & g["sozlesmeler"] and (x["tarih"], x["sira_id"]) > (g["tarih"], g["sira_id"])
                   and x["tarih"] <= g["soz_tarihi"] for x in sozler if x["veli_id"] == g["veli_id"])
        odemeler = [(gun, t) for sid in g["sozlesmeler"] for hid, gun, t in tahsil.get(sid, ()) if hid > g["son_hareket"] or gun > g["tarih"]]
        g["soz_durum"], g["odenen"], g["kapandi"] = soz_durumu(g["soz_tarihi"], g["esas_tutar"], odemeler, bugun)
        if yeni and g["soz_durum"] != "tutuldu":
            g["soz_durum"], g["kapandi"] = "degisti", False
    return liste


def gorusmeler(con, k, sirket_id, sube_idler=None, donem=None, veli_id=None, ogrenci_id=None, bugun=None, hepsi=False):
    sube_idler, bugun = kv.okuma_izni(con, k, "alacak_takip", sube_idler), _bugun(bugun)
    tum = kv.onbellekli(con, ("alacak_takip", sirket_id, bugun), lambda: _hesapla(con, sirket_id, bugun))
    kume = None if sube_idler is None else {int(i) for i in sube_idler}
    sec = [dict(g) for g in tum if (hepsi or g["gecerli"]) and (kume is None or g["sube_idler"] & kume)
           and (not donem or int(donem) in g["donemler"]) and (not veli_id or g["veli_id"] == int(veli_id))
           and (not ogrenci_id or int(ogrenci_id) in g["ogrenci_idler"])]
    return sorted(sec, key=lambda g: (g["tarih"], g["sira_id"], g["id"]), reverse=True)


def gorebilir(k):
    return kv.izin(k, "alacak_takip")


def geciken_sozlesmeler(con, k, sirket_id, veli_id, sube_id, bugun=None):
    kv.okuma_izni(con, k, "alacak_takip", [sube_id])
    acik = km.taksit_durumu(con, sirket_id=sirket_id, yalniz_acik=True, sube_idler=[int(sube_id)], bugun=bugun)
    g = acik[(acik["gecikme"] > 0) & (acik["veli_id"] == int(veli_id))]
    return sorted({int(i) for i in g["sozlesme_id"]}), int(g["kalan"].sum())


def _temizle(veri):
    yol, sonuc = veri.get("yol"), veri.get("sonuc")
    if yol not in YOLLAR:
        raise Hata("Görüşme yolunu seçin.")
    if sonuc not in SONUC_ADLARI:
        raise Hata("Görüşmenin sonucunu seçin.")
    tarih = km._tarih(veri.get("tarih") or date.today())
    if tarih > km.ileri_tarih_siniri():
        raise Hata("Görüşme tarihi ileri bir gün olamaz.")
    soz_tarihi = soz_tutari = None
    if sonuc == "soz":
        if not veri.get("soz_tarihi"):
            raise Hata("Ödeme sözü için söz verilen tarihi girin.")
        soz_tarihi = km._tarih(veri["soz_tarihi"])
        if soz_tarihi < tarih:
            raise Hata("Söz verilen tarih görüşme tarihinden önce olamaz.")
        if veri.get("soz_tutari") not in (None, 0):
            soz_tutari = int(veri["soz_tutari"])
            if soz_tutari < 0:
                raise Hata("Söz verilen tutar sıfırdan büyük olmalı.")
    metin = " ".join(vt.denetim_karakterlerini_at(veri.get("notlar") or "").split())
    if len(metin) > NOT_SINIRI:
        raise Hata(f"Not en çok {NOT_SINIRI} karakter olabilir (yazdığınız: {len(metin)}).")
    return {"tarih": tarih, "yol": yol, "sonuc": sonuc, "soz_tarihi": soz_tarihi, "soz_tutari": soz_tutari, "notlar": kv.kimlik_maskele(metin) or None}


def _gunluk_ozeti(d):
    return f"{_gun(d['tarih'])} · {YOLLAR[d['yol']]} · {SONUC_ADLARI[d['sonuc']]}" + (f" {_gun(d['soz_tarihi'])}" if d["soz_tarihi"] else "")


def _yaz(con, k, d, sozlesmeler):
    alan = list(d)
    con.execute(f"INSERT INTO at_gorusmeler ({', '.join(alan)}, kullanici, zaman) VALUES ({', '.join('?' * len(alan))}, ?, ?)",
                [d[a] for a in alan] + [k["ad"], kv.simdi()])
    gid = con.execute("SELECT last_insert_rowid()").fetchone()[0]
    if d["sira_id"] is None:
        con.execute("UPDATE at_gorusmeler SET sira_id = ? WHERE id = ?", [gid, gid])
    con.executemany("INSERT INTO at_gorusme_sozlesme (gorusme_id, sozlesme_id) VALUES (?, ?)", [(gid, s) for s in sorted(sozlesmeler)])
    return gid


def gorusme_ekle(con, k, sirket_id, veli_id, sube_id, veri):
    kv.izin_iste(k, "alacak_takip")
    kv.izin_iste(k, "tahsilat_yaz")
    kv.sube_izni_iste(con, k, sube_id)
    d = _temizle(veri)
    if d["sonuc"] == HATALI:
        raise Hata("Görüşmenin sonucunu seçin.")
    sozlesmeler, geciken = geciken_sozlesmeler(con, k, sirket_id, veli_id, sube_id)
    if not sozlesmeler:
        raise Hata("Bu velinin geciken taksidi yok; görüşme kaydı geciken taksitler içindir.")
    son = con.execute("SELECT COALESCE(MAX(id), 0) FROM hareketler").fetchone()[0]
    gid = _yaz(con, k, {"sirket_id": int(sirket_id), "veli_id": int(veli_id), **d, "geciken": geciken, "son_hareket": son, "duzeltilen_id": None,
                        "sira_id": None}, sozlesmeler)
    kv.gunluk(con, k["ad"], "Ödeme görüşmesi kaydedildi", f"veli #{int(veli_id)} · görüşme #{gid}", None, _gunluk_ozeti(d))
    con.commit()
    return gid


def gorusme_duzelt(con, k, gorusme_id, veri):
    kv.izin_iste(k, "alacak_takip")
    kv.izin_iste(k, "tahsilat_yaz")
    e = con.execute("SELECT * FROM at_gorusmeler WHERE id = ?", [int(gorusme_id)]).fetchone()
    if not e:
        raise Hata("Görüşme bulunamadı.")
    bagli = [(r[0], r[1]) for r in con.execute("SELECT b.sozlesme_id, s.sube_id FROM at_gorusme_sozlesme b JOIN sozlesmeler s ON s.id = b.sozlesme_id "
                                               "WHERE b.gorusme_id = ?", [e["id"]])]
    for _, sube in bagli:
        kv.sube_izni_iste(con, k, sube)
    if e["sonuc"] == HATALI or con.execute("SELECT 1 FROM at_gorusmeler WHERE duzeltilen_id = ?", [e["id"]]).fetchone():
        raise Hata("Bu görüşme daha önce düzeltilmiş; listedeki son satırı düzeltin.")
    d = _temizle(veri)
    gid = _yaz(con, k, {"sirket_id": e["sirket_id"], "veli_id": e["veli_id"], **d, "geciken": e["geciken"], "son_hareket": e["son_hareket"],
                        "duzeltilen_id": e["id"], "sira_id": e["sira_id"]}, [s for s, _ in bagli])
    kv.gunluk(con, k["ad"], "Ödeme görüşmesi düzeltildi", f"veli #{e['veli_id']} · görüşme #{gid}", _gunluk_ozeti(e), _gunluk_ozeti(d))
    con.commit()
    return gid


def soz_metni(g):
    if g["sonuc"] != "soz" or not g["soz_tarihi"]:
        return ""
    m = f"{_gun(g['soz_tarihi'])} · {kv.tl(g['esas_tutar'] or g['soz_tutari'] or g['geciken'])} TL"
    if g["soz_durum"]:
        m += " – " + SOZ_DURUMLARI[g["soz_durum"]]
        if g["soz_durum"] in ("kismen", "bugun", "bekliyor") and g["odenen"]:
            m += f" ({kv.tl(g['odenen'])} TL ödendi)"
        if g["kapandi"]:
            m += ", sonra kapandı"
    return m


def son_gorusmeler(con, k, sirket_id, sube_idler=None, bugun=None):
    s = {}
    for g in gorusmeler(con, k, sirket_id, sube_idler, bugun=bugun):
        for sid in g["sozlesmeler"]:
            s.setdefault((g["veli_id"], sid), g)
    return s


def kisa_ozet(g):
    return "" if g is None else f"{_gun(g['tarih'])} {SONUC_ADLARI[g['sonuc']]}" + (f": {soz_metni(g)}" if g["sonuc"] == "soz" else "")


def satir_ozeti(g):
    if g is None:
        return ""
    if g["sonuc"] == "soz" and g["soz_durum"]:
        ad = {"bekliyor": "söz bekleniyor", "bugun": "söz bugün"}.get(g["soz_durum"], SOZ_DURUMLARI[g["soz_durum"]])
        return f"{ad} (söz {_gun(g['soz_tarihi'])})" + (", sonra kapandı" if g["kapandi"] else "")
    return f"{SONUC_ADLARI[g['sonuc']]} ({_gun(g['tarih'])})"


def is_maddeleri(con, k, sirket_id, sube_idler=None, bugun=None, tutar_goster=True):
    sube_idler = kv.okuma_izni(con, k, "alacak_takip", sube_idler)
    liste = gorusmeler(con, k, sirket_id, sube_idler, bugun=bugun)
    bugunku = [g for g in liste if g["soz_durum"] == "bugun"]
    son = {}
    for g in liste:
        son.setdefault((g["veli_id"], frozenset(g["sube_idler"])), g["id"])
    acik = km.taksit_durumu(con, sirket_id=sirket_id, yalniz_acik=True, sube_idler=sube_idler, bugun=bugun) if liste else None
    borclu = set() if acik is None else {int(v) for v in acik[acik["gecikme"] > 0]["veli_id"]}
    tutmayan = {g["veli_id"] for g in liste if g["veli_id"] in borclu and g["soz_durum"] in ("tutulmadi", "kismen") and not g["kapandi"]
                and son[(g["veli_id"], frozenset(g["sube_idler"]))] == g["id"]}
    m = []
    if bugunku:
        t = sum(g["esas_tutar"] - g["odenen"] for g in bugunku)
        m.append(f"Ödeme sözü bugün olan **{len({g['veli_id'] for g in bugunku})}** veli" + (f" ({kv.tl(t, False)} TL)" if tutar_goster else ""))
    if tutmayan:
        m.append(f"Ödeme sözünü tutmayan, yeniden görüşülecek **{len(tutmayan)}** veli")
    return m


def _say(liste, acik):
    g = acik[acik["gecikme"] > 0]
    sozler = [x for x in liste if x["soz_durum"] and x["soz_durum"] != "degisti"]
    n = {d: sum(1 for x in sozler if x["soz_durum"] == d) for d in ("tutuldu", "kismen", "tutulmadi")}
    biten = sum(n.values())
    geciken_veli = {int(v) for v in g["veli_id"]}
    gorusulen = {x["veli_id"] for x in liste if x["sonuc"] != "ulasilamadi"}
    return {"geciken": int(g["kalan"].sum()), "geciken_veli": len(geciken_veli), "gorusme": len(liste), "gorusulen_veli": len(gorusulen),
            "soz": len(sozler), "soz_toplami": sum(x["esas_tutar"] for x in sozler), "bekleyen": len(sozler) - biten, **n,
            "tutulan_oran": round(n["tutuldu"] / biten * 100, 1) if biten else None,
            "tutulmayan_oran": round((n["kismen"] + n["tutulmadi"]) / biten * 100, 1) if biten else None}


def ozet(con, k, sirket_id, sube_idler=None, donem=None, bugun=None):
    sube_idler, bugun = kv.okuma_izni(con, k, "alacak_takip", sube_idler), _bugun(bugun)
    liste = gorusmeler(con, k, sirket_id, sube_idler, donem, bugun=bugun)
    acik = km.taksit_durumu(con, sirket_id=sirket_id, yalniz_acik=True, donem=donem or None, sube_idler=sube_idler, bugun=bugun)
    subeler = [r for r in con.execute("SELECT id, ad FROM subeler WHERE sirket_id = ? ORDER BY ad", [sirket_id])
               if sube_idler is None or r["id"] in set(sube_idler)]
    satir = []
    for s in subeler:
        x = _say([g for g in liste if s["id"] in g["sube_idler"]],
                 km.taksit_durumu(con, sirket_id=sirket_id, yalniz_acik=True, donem=donem or None, sube_idler=[s["id"]], bugun=bugun))
        if x["geciken"] or x["gorusme"]:
            satir.append((s["ad"], x))
    return {"toplam": _say(liste, acik), "subeler": satir}


def notlari_sil(con, veli_id=None, ogrenci_id=None):
    if veli_id:
        con.execute("UPDATE at_gorusmeler SET notlar = NULL WHERE veli_id = ?", [veli_id])
    if ogrenci_id:
        con.execute("UPDATE at_gorusmeler SET notlar = NULL WHERE id IN (SELECT b.gorusme_id FROM at_gorusme_sozlesme b JOIN sozlesmeler s "
                    "ON s.id = b.sozlesme_id WHERE s.ogrenci_id = ?) AND id NOT IN (SELECT b.gorusme_id FROM at_gorusme_sozlesme b JOIN sozlesmeler s "
                    "ON s.id = b.sozlesme_id WHERE s.ogrenci_id <> ?)", [ogrenci_id, ogrenci_id])


def veli_dokumu(con, k, veli_id):
    kisit = kv.okuma_izni(con, k, "alacak_takip")
    kume = "" if kisit is None else (" AND id IN (SELECT b.gorusme_id FROM at_gorusme_sozlesme b JOIN sozlesmeler s ON s.id = b.sozlesme_id "
                                     f"WHERE s.sube_id IN ({','.join(str(int(i)) for i in kisit) or 'NULL'}))")
    return [(_gun(r["tarih"]), YOLLAR.get(r["yol"], r["yol"]), SONUC_ADLARI.get(r["sonuc"], r["sonuc"])
             + (f" {_gun(r['soz_tarihi'])}" if r["soz_tarihi"] else "") + (f" · {kv.tl(r['soz_tutari'])} TL" if r["soz_tutari"] else ""), r["notlar"] or "")
            for r in con.execute(f"SELECT * FROM at_gorusmeler WHERE veli_id = ?{kume} ORDER BY tarih, id", [veli_id])]
