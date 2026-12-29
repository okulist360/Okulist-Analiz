# Tüm hakları Dijital Eğitim'e aittir.
import json
import re
from datetime import date, datetime, timedelta

import kayit_belge as kb
import kayit_muhasebe as km
import kayit_sozlesme as ks
import kayit_vt as kv
import veritabani as vt
from kayit_sozlesme import Hata

SERVIS_TELEFON = "servis_telefon"
SERVIS_TELEFON_METNI = "Cep telefonu numaramın, öğrencimin servis hizmeti için servis firmasıyla paylaşılması."
SONRADAN_EKLENEN_AMACLAR = (SERVIS_TELEFON,)
VARSAYILAN_RIZA_AMACLARI = [
    ["foto_ogrenci_yayin", "Öğrencinin okul etkinliklerinde çekilen fotoğraf ve videolarının okulun internet sitesinde ve basılı yayınlarında "
                           "(yıllık, bülten) paylaşılması", 1],
    ["foto_ogrenci_sosyal", "Öğrencinin fotoğraf ve videolarının okulun sosyal medya hesaplarında ve tanıtım / reklam çalışmalarında "
                            "(afiş, ilan, broşür) kullanılması", 1],
    ["foto_veli", "Velinin okul etkinliklerinde çekilen fotoğraf ve videolarının okulun internet sitesi, basılı yayınları ve sosyal "
                  "medya hesaplarında paylaşılması", 1],
    ["ticari_sms", "Tanıtım ve kampanya amaçlı ticari elektronik ileti gönderilmesi – SMS (6563 sayılı Kanun)", 1],
    ["ticari_eposta", "Tanıtım ve kampanya amaçlı ticari elektronik ileti gönderilmesi – e-posta (6563 sayılı Kanun)", 1],
    ["ticari_arama", "Tanıtım ve kampanya amaçlı sesli arama (6563 sayılı Kanun)", 1],
    ["saglik", "Öğrencinin sağlık bilgisinin (alerji, kronik hastalık, düzenli kullanılan ilaç) sağlığının korunması amacıyla "
               "yemekhane görevlileri ve ilgili öğretmenlerle paylaşılması (özel nitelikli kişisel veri – KVKK md. 6)", 1],
    [SERVIS_TELEFON, SERVIS_TELEFON_METNI, 1],
    ["ticari_ileti", "Ticari elektronik ileti – SMS / e-posta (kanallara ayrılmadan önce alınmış eski onay)", 0],
    ["yurt_disi", "Yurt dışına aktarım (eski genel onay; kayıtta sorulmaz, arızi aktarımda ayrıca alınır)", 0],
    ["foto_video", "Öğrencinin ve velinin fotoğraf ve videolarının paylaşılması (üç ayrı onaya bölünmeden önce alınmış eski onay)", 0],
]
TICARI_ILETI_KODLARI = ("ticari_sms", "ticari_eposta", "ticari_arama")
IYS_NOTU = ("Ticari elektronik ileti onayı (SMS, e-posta, sesli arama) her kanal için ayrı alınır. 6563 sayılı Kanun ve Ticari İletişim ve "
            "Ticari Elektronik İletiler Hakkında Yönetmelik gereği, İleti Yönetim Sistemi (İYS) dışında alınan onaylar en geç 3 iş günü "
            "içinde İYS'ye kaydedilmelidir; İYS'ye kaydedilmeyen onayla ileti gönderilemez. Veli ret hakkını İYS üzerinden ya da okula "
            "bildirerek her zaman kullanabilir. Ödeme hatırlatması, devamsızlık ve toplantı duyurusu gibi bilgilendirme iletileri bu onaya "
            "bağlı değildir. Program İYS'ye bağlanmaz; kayıt kurum tarafından yapılır.")
VARSAYILAN_RIZA_AMACLARI_V113 = [[k, a.replace("eski genel onay; kayıtta", "eski genel onay; artık kayıtta"), ak]
                                 for k, a, ak in VARSAYILAN_RIZA_AMACLARI if k not in SONRADAN_EKLENEN_AMACLAR]
ESKI_VARSAYILAN_RIZA_AMACLARI = [
    [["foto_video", "Fotoğraf ve videonun okul yayınlarında ve sosyal medyada paylaşılması", 1],
     ["ticari_ileti", "Duyuru ve tanıtım amaçlı SMS / e-posta gönderilmesi (ticari elektronik ileti)", 1],
     ["yurt_disi", "Yurt dışı gezi, değişim ve sınav başvuruları için verilerin yurt dışına aktarılması", 1],
     ["saglik", "Sağlık bilgisinin (alerji, kronik hastalık) okul hemşiresi ve öğretmenlerle paylaşılması", 1]],
    [["foto_video", "Öğrencinin ve velinin okul etkinliklerinde çekilen fotoğraf ve videolarının okulun internet sitesi, basılı "
                    "yayınları ve sosyal medya hesaplarında paylaşılması", 1],
     ["ticari_sms", "Tanıtım ve kampanya amaçlı ticari elektronik ileti gönderilmesi – SMS (6563 sayılı Kanun)", 1],
     ["ticari_eposta", "Tanıtım ve kampanya amaçlı ticari elektronik ileti gönderilmesi – e-posta (6563 sayılı Kanun)", 1],
     ["ticari_arama", "Tanıtım ve kampanya amaçlı sesli arama (6563 sayılı Kanun)", 1],
     ["saglik", "Öğrencinin sağlık bilgisinin (alerji, kronik hastalık, düzenli kullanılan ilaç) sağlığının korunması amacıyla "
                "yemekhane görevlileri ve ilgili öğretmenlerle paylaşılması (özel nitelikli kişisel veri – KVKK md. 6)", 1],
     ["ticari_ileti", "Ticari elektronik ileti – SMS / e-posta (kanallara ayrılmadan önce alınmış eski onay)", 0],
     ["yurt_disi", "Yurt dışına aktarım (eski genel onay; artık kayıtta sorulmaz, arızi aktarımda ayrıca alınır)", 0]],
    [r[:] for r in VARSAYILAN_RIZA_AMACLARI_V113],
    [r[:] for r in VARSAYILAN_RIZA_AMACLARI if r[0] not in SONRADAN_EKLENEN_AMACLAR],
]
ANONIM = "Anonim"


BASVURU_SURESI = 30
BASVURU_TURLERI = {"bilgi": "Bilgi / döküm isteği", "duzeltme": "Düzeltme", "silme": "Silme / yok etme", "itiraz": "İtiraz", "diger": "Diğer"}


def basvuru_ekle(con, k, tarih, tur, veli_id=None):
    kv.izin_iste(k, "yonetim")
    tarih = tarih.isoformat() if hasattr(tarih, "isoformat") else str(tarih)[:10]
    if tarih > date.today().isoformat():
        raise Hata("Başvuru tarihi ileri bir tarih olamaz.")
    if tur not in BASVURU_TURLERI:
        raise Hata("Başvuru türünü seçin.")
    con.execute("INSERT INTO kvkk_basvurular (tarih, tur, veli_id, kayit_eden, zaman) VALUES (?, ?, ?, ?, ?)",
                [tarih, tur, veli_id, k["ad"], kv.simdi()])
    bid = con.execute("SELECT MAX(id) FROM kvkk_basvurular").fetchone()[0]
    kv.gunluk(con, k["ad"], "KVKK başvurusu kaydedildi", f"başvuru #{bid}", None, BASVURU_TURLERI[tur])
    con.commit()
    return bid


def basvuru_yanitla(con, k, bid, tarih=None):
    kv.izin_iste(k, "yonetim")
    tarih = (tarih.isoformat() if hasattr(tarih, "isoformat") else str(tarih)[:10]) if tarih else date.today().isoformat()
    b = con.execute("SELECT tarih FROM kvkk_basvurular WHERE id = ?", [bid]).fetchone()
    if not b:
        raise Hata("Başvuru bulunamadı.")
    if tarih < b["tarih"] or tarih > date.today().isoformat():
        raise Hata("Yanıt tarihi başvuru tarihinden önce ya da ileri bir tarih olamaz.")
    cur = con.execute("UPDATE kvkk_basvurular SET durum = 'yanitlandi', yanit_tarihi = ?, yanitlayan = ? WHERE id = ? AND durum = 'acik'",
                      [tarih, k["ad"], bid])
    if not cur.rowcount:
        raise Hata("Başvuru zaten yanıtlanmış.")
    kv.gunluk(con, k["ad"], "KVKK başvurusu yanıtlandı", f"başvuru #{bid}", None, tarih)
    con.commit()


def basvurular(con, bugun=None):
    bugun = bugun or date.today()
    sonuc = []
    for r in con.execute("SELECT * FROM kvkk_basvurular ORDER BY durum, tarih DESC").fetchall():
        son = date.fromisoformat(r["tarih"]) + timedelta(days=BASVURU_SURESI)
        d = dict(r)
        d["son_gun"] = son.isoformat()
        d["kalan"] = (son - bugun).days if r["durum"] == "acik" else None
        d["sure_icinde"] = None if r["durum"] == "acik" else (r["yanit_tarihi"] or "") <= son.isoformat()
        sonuc.append(d)
    return sonuc


def acik_basvurular(con, bugun=None):
    return [b for b in basvurular(con, bugun) if b["durum"] == "acik"]


def riza_amaclari(con, yalniz_aktif=False):
    try:
        liste = json.loads(kv.ayar(con, "riza_amaclari") or "null") or VARSAYILAN_RIZA_AMACLARI
    except ValueError:
        liste = VARSAYILAN_RIZA_AMACLARI
    sonuc = [{"kod": str(k), "ad": str(a), "aktif": bool(ak)} for k, a, ak in liste]
    return [x for x in sonuc if x["aktif"]] if yalniz_aktif else sonuc


def riza_amaclari_yaz(con, k, liste):
    kv.izin_iste(k, "yonetim")
    eski = {x["kod"]: x for x in riza_amaclari(con)}
    kullanilan = {r[0] for r in con.execute("SELECT DISTINCT amac FROM rizalar")}
    yeni, kodlar = [], set()
    for x in liste:
        ad = (x.get("ad") or "").strip()
        if not ad:
            continue
        kod = (x.get("kod") or "").strip() or (SERVIS_TELEFON if ad == SERVIS_TELEFON_METNI else "") or "amac_" + "".join(c for c in ks.buyuk(ad).lower() if c.isalnum())[:20]
        while kod in kodlar:
            kod += "_"
        kodlar.add(kod)
        yeni.append([kod, ad, 1 if x.get("aktif", True) else 0])
    for kod in eski:
        if kod not in kodlar and kod in kullanilan:
            yeni.append([kod, eski[kod]["ad"], 0])
    if not any(a for *_, a in yeni):
        raise Hata("En az bir etkin amaç kalmalı.")
    kv.ayar_yaz(con, "riza_amaclari", json.dumps(yeni, ensure_ascii=False), k["ad"])


def servis_amaci_ekle(con, k):
    liste = riza_amaclari(con)
    var = next((x for x in liste if x["kod"] == SERVIS_TELEFON), None)
    if var:
        var["aktif"] = True
    else:
        liste.append({"kod": SERVIS_TELEFON, "ad": SERVIS_TELEFON_METNI, "aktif": True})
    riza_amaclari_yaz(con, k, liste)


def riza_amaclari_guncelle(con):
    ham = kv.ayar(con, "riza_amaclari") or ""
    if not ham.strip():
        return False
    try:
        liste = [[str(k), str(a), 1 if ak else 0] for k, a, ak in json.loads(ham)]
    except (ValueError, TypeError):
        return False
    if liste not in ESKI_VARSAYILAN_RIZA_AMACLARI:
        return False
    kv.ayar_yaz(con, "riza_amaclari", "")
    kv.gunluk(con, "program", "Rıza amaçları yeni varsayılana geçti", "programın güncel varsayılan rıza listesi (eski onayların geçmişi korunur)")
    con.commit()
    return True


def riza_velisi(con, ogrenci_id):
    r = con.execute("SELECT veli_id FROM ogrenciler WHERE id = ?", [ogrenci_id]).fetchone()
    s = con.execute("SELECT id, veli_id FROM sozlesmeler WHERE ogrenci_id = ? AND durum IN ('onayli', 'ayrildi') ORDER BY donem DESC, id DESC LIMIT 1",
                    [ogrenci_id]).fetchone()
    if r and s and s["veli_id"] != r["veli_id"]:
        for (e,) in con.execute("SELECT d.eski FROM sozlesme_degisiklik d JOIN sozlesmeler x ON x.id = d.sozlesme_id WHERE x.ogrenci_id = ? "
                                "AND x.durum IN ('onayli', 'ayrildi') AND d.durum = 'onaylandi'", [ogrenci_id]):
            e = json.loads(e or "{}")
            if e.get("riza_veli_id", e.get("veli_id")) == r["veli_id"]:
                return s["veli_id"]
    return r["veli_id"] if r else None


def riza_veli_degisti(con, yapan, ogrenci_id, onceki):
    if riza_velisi(con, ogrenci_id) == onceki:
        return 0
    n = con.execute("UPDATE rizalar SET gecersiz = ? WHERE ogrenci_id = ? AND gecersiz IS NULL", [kv.simdi(), ogrenci_id]).rowcount
    if n:
        kv.gunluk(con, yapan, "Rıza geçersiz oldu: veli değişti", f"öğrenci #{ogrenci_id}", None, f"{n} kayıt")
    return n


def riza_kaydet(con, k, ogrenci_id, amac, verildi, tarih=None):
    kv.izin_iste(k, "kvkk_yaz")
    if amac not in {x["kod"] for x in riza_amaclari(con)}:
        raise Hata("Geçersiz rıza amacı.")
    if not con.execute("SELECT 1 FROM ogrenciler WHERE id = ?", [ogrenci_id]).fetchone():
        raise Hata("Öğrenci bulunamadı.")
    ks.ogrenci_izni_iste(con, k, ogrenci_id)
    t = km._tarih(tarih or date.today())
    veli = riza_velisi(con, ogrenci_id)
    son = con.execute("SELECT verildi FROM rizalar WHERE ogrenci_id = ? AND amac = ? AND veli_id IS ? AND gecersiz IS NULL ORDER BY id DESC LIMIT 1",
                      [ogrenci_id, amac, veli]).fetchone()
    if son is not None and bool(son[0]) == bool(verildi):
        return False
    geri = t if (not verildi and son is not None and son[0]) else None
    con.execute("INSERT INTO rizalar (veli_id, ogrenci_id, amac, verildi, tarih, geri_alma, kaydeden, zaman) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                [veli, ogrenci_id, amac, 1 if verildi else 0, t, geri, k["ad"], kv.simdi()])
    kv.gunluk(con, k["ad"], "Rıza " + ("verildi" if verildi else "geri alındı" if geri else "verilmedi"), f"öğrenci #{ogrenci_id} · {amac}")
    con.commit()
    return True


def riza_durumu(con, ogrenci_id):
    veli = riza_velisi(con, ogrenci_id)
    gecmis = {}
    for r in con.execute("SELECT * FROM rizalar WHERE ogrenci_id = ? ORDER BY id", [ogrenci_id]):
        gecmis.setdefault(r["amac"], []).append(dict(r))
    sonuc = []
    for a in riza_amaclari(con):
        g = gecmis.get(a["kod"], [])
        son = next((x for x in reversed(g) if x["veli_id"] == veli and not x["gecersiz"]), None)
        durum = ("verilmedi" if g else None) if not son else "verildi" if son["verildi"] else ("geri alındı" if son["geri_alma"] else "verilmedi")
        if g or a["aktif"]:
            sonuc.append({**a, "durum": durum, "tarih": son and (son["geri_alma"] or son["tarih"]), "gecmis": g})
    return sonuc


def riza_verenler(con, amac):
    return {o for o, v in riza_veren_veliler(con, amac) if v == riza_velisi(con, o)}


def riza_veren_veliler(con, amac):
    return {(r[0], r[1]) for r in con.execute("SELECT r.ogrenci_id, r.veli_id FROM rizalar r WHERE r.amac = ? AND r.verildi = 1 AND r.id = (SELECT MAX(id) FROM rizalar x "
                                              "WHERE x.ogrenci_id = r.ogrenci_id AND x.amac = r.amac AND x.veli_id = r.veli_id AND x.gecersiz IS NULL)", [amac])}


def saklama_yili(con):
    try:
        y = float(str(kv.ayar(con, "saklama_yil") or "").replace(",", "."))
    except ValueError:
        return None
    return y if y > 0 else None


def _ilisik_tarihi(con, ogrenci_id):
    tarih = None
    for s in con.execute("SELECT durum, donem, ayrilis_tarihi FROM sozlesmeler WHERE ogrenci_id = ? AND durum <> 'iptal'", [ogrenci_id]):
        if s["durum"] in ("onayli", "taslak"):
            son = f"{s['donem'] + 1}-08-31"
        else:
            son = (s["ayrilis_tarihi"] or f"{s['donem'] + 1}-08-31")[:10]
        tarih = max(tarih or son, son)
    if tarih is None:
        o = con.execute("SELECT COALESCE(ilk_kayit, substr(zaman, 1, 10)) FROM ogrenciler WHERE id = ?", [ogrenci_id]).fetchone()
        tarih = (o[0] or "")[:10] if o else None
    return tarih


def imha_adaylari(con, bugun=None):
    yil = saklama_yili(con)
    if yil is None:
        return None
    bugun = date.fromisoformat(km._tarih(bugun or date.today()))
    gun = int(round(yil * 365.25))
    sinir = date.fromordinal(bugun.toordinal() - gun).isoformat()
    sonuc = []
    for o in con.execute("SELECT o.id, o.ad, o.veli_id, v.ad AS veli FROM ogrenciler o LEFT JOIN veliler v ON v.id = o.veli_id "
                         "WHERE o.ad NOT LIKE ? ORDER BY o.id", [ANONIM + " %"]).fetchall():
        t = _ilisik_tarihi(con, o["id"])
        if not t or t >= sinir:
            continue
        bakiye = con.execute("SELECT COALESCE(SUM(h.cari_tutar), 0) FROM hareketler h JOIN cariler c ON c.id = h.cari_id "
                             "WHERE c.veli_id = ? AND h.iptal = 0", [o["veli_id"]]).fetchone()[0] if o["veli_id"] else 0
        if bakiye:
            continue
        sonuc.append({"ogrenci_id": o["id"], "ogrenci": o["ad"], "veli_id": o["veli_id"], "veli": o["veli"], "ilisik": t})
    return sonuc


def gider_gorselleri_imha(con, bugun=None):
    yil = saklama_yili(con)
    if yil is None:
        return 0
    bugun = date.fromisoformat(km._tarih(bugun or date.today()))
    sinir = date.fromordinal(bugun.toordinal() - int(round(yil * 365.25))).isoformat()
    idler = [r[0] for r in con.execute(
        "SELECT DISTINCT g.id FROM gider_belgeleri g JOIN gider_belge_gorsel v ON v.belge_id = g.id "
        "WHERE (g.isletme_adina = 0 OR g.odeme = 'personel') AND g.belge_tarihi < ?", [sinir])]
    if idler:
        con.execute(f"DELETE FROM gider_belge_gorsel WHERE belge_id IN ({','.join('?' * len(idler))})", idler)
    return len(idler)


def yemekhane_gorselleri_imha(con, bugun=None):
    yil = saklama_yili(con)
    if yil is None or not con.execute("SELECT 1 FROM sqlite_master WHERE name = 'ym_irsaliye_gorsel'").fetchone():
        return 0
    import yemekhane
    bugun = date.fromisoformat(km._tarih(bugun or date.today()))
    return yemekhane.gorselleri_imha(con, date.fromordinal(bugun.toordinal() - int(round(yil * 365.25))).isoformat())


def gorusmeleri_anonimlestir(con, bugun=None):
    yil = saklama_yili(con)
    if yil is None or not con.execute("SELECT 1 FROM sqlite_master WHERE name = 'gorusmeler'").fetchone():
        return 0
    bugun = date.fromisoformat(km._tarih(bugun or date.today()))
    sinir = date.fromordinal(bugun.toordinal() - int(round(yil * 365.25))).isoformat()
    return con.execute("UPDATE gorusmeler SET ogrenci_ad = ?, veli_ad = NULL, telefon = NULL, eposta = NULL, notlar = NULL "
                       "WHERE ogrenci_id IS NULL AND tarih < ? AND (ogrenci_ad IS NULL OR ogrenci_ad NOT LIKE ?)",
                       [f"{ANONIM} aday", sinir, ANONIM + "%"]).rowcount


def anonimlestir(con, k, ogrenci_idler, onay_metni, bugun=None):
    kv.izin_iste(k, "yonetim")
    if ks.buyuk((onay_metni or "").strip()) != "ANONİMLEŞTİR":
        raise Hata("Onay için kutuya ANONİMLEŞTİR yazın.")
    adaylar = {a["ogrenci_id"]: a for a in (imha_adaylari(con, bugun) or [])}
    secilen = [int(i) for i in ogrenci_idler]
    if not secilen:
        raise Hata("Anonimleştirilecek öğrenci seçin.")
    disarida = [i for i in secilen if i not in adaylar]
    if disarida:
        raise Hata("Seçilenlerden bazılarının saklama süresi dolmamış ya da carisinde bakiye var; anonimleştirilmedi.")
    con.execute("PRAGMA secure_delete = ON")
    veliler, eski_veliler = set(), set()
    belge_nolari = _belge_nolari(con)
    try:
        import guncelleme
        kopya_kalan = guncelleme.yedekleri_sil(vt.VERI_KLASORU)
    except Exception as e:
        kopya_kalan = [str(e)[:100]]
    if kopya_kalan:
        kv.gunluk(con, k["ad"], "Uyarı: güncelleme öncesi kopyalar silinemedi", "veri klasörü", None, ", ".join(kopya_kalan)[:200])
    for oid in secilen:
        onceki = _onceki_veliler(con, oid)
        _ogrenci_anonim(con, k["ad"], oid)
        if adaylar[oid]["veli_id"]:
            veliler.add(adaylar[oid]["veli_id"])
        eski_veliler |= onceki
    for (oid,) in con.execute("SELECT id FROM ogrenciler WHERE ad LIKE ?", [ANONIM + " %"]).fetchall():
        _degisiklik_anonim(con, oid)
    for (vid,) in con.execute("SELECT id FROM veliler WHERE ad LIKE ?", [ANONIM + " Veli #%"]).fetchall():
        _veli_ozetlerden_cikar(con, vid)
        _veli_aciklamalari_sil(con, vid)
    veliler |= {v for v in eski_veliler - veliler if not _veli_kullaniliyor(con, v)}
    anonim_veli = 0
    anonim_veliler = []
    for vid in veliler:
        if _veli_anonim(con, vid):
            anonim_veli += 1
            anonim_veliler.append(vid)
    _gunluk_temizle(con, k["ad"], belge_nolari)
    con.execute("UPDATE aktarimlar SET dosya = NULL WHERE dosya IS NOT NULL AND zaman < ?",
                [(datetime.now() - timedelta(days=int(365 * (saklama_yili(con) or 10)))).isoformat(timespec="seconds")])
    gorusme = gorusmeleri_anonimlestir(con, bugun)
    gorsel = gider_gorselleri_imha(con, bugun)
    irsaliye_gorsel = yemekhane_gorselleri_imha(con, bugun)
    yil = kv.ayar(con, "saklama_yil")
    con.execute("INSERT INTO imha_tutanaklari (zaman, yapan, ogrenci, veli, saklama_yil, aciklama, kisiler) VALUES (?, ?, ?, ?, ?, ?, ?)",
                [kv.simdi(), k["ad"], len(secilen), anonim_veli, yil, "Saklama süresi dolan kayıtların anonimleştirilmesi"
                 + (f"; kayda dönmemiş {gorusme} görüşme kaydı" if gorusme else "")
                 + (f"; çalışan adına {gorsel} gider belgesinin görüntüsü" if gorsel else "")
                 + (f"; {irsaliye_gorsel} yemekhane irsaliyesinin fotoğrafı" if irsaliye_gorsel else "")
                 + ". Günlük veri tabanı yedekleri (en çok 12 ay) bu kişisel veriyi yedek saklama süresi boyunca taşır; "
                 + (f"güncelleme öncesi kopyalardan silinemeyenler elle silinmelidir: {', '.join(kopya_kalan)[:300]}. " if kopya_kalan
                    else "güncelleme ve veri tabanı yükseltmesi öncesi alınan kopyalar bu işlemde silindi. ") + "Eski bir yedek geri "
                   "yüklenirse bu kişiler program tarafından yeniden anonimleştirilir.",
                 json.dumps({"ogrenci": secilen, "veli": anonim_veliler})])
    tid = con.execute("SELECT last_insert_rowid()").fetchone()[0]
    kv.gunluk(con, k["ad"], "Kişisel veri anonimleştirildi (imha)", f"tutanak #{tid}", None,
              f"{len(secilen)} öğrenci, {anonim_veli} veli, {gorusme} görüşme")
    con.commit()
    bekleyen_belgeleri_sil(con, k["ad"])
    try:
        con.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        con.execute("VACUUM")
    except Exception:
        pass
    return tid


IMHA_BELGESI = "imha edildi"


def bekleyen_belgeleri_sil(con, yapan=None):
    belgeler = con.execute("SELECT id, dosya FROM belgeler WHERE iptal = 1 AND ad = ? AND COALESCE(dosya, '') <> ''", [IMHA_BELGESI]).fetchall()
    if not belgeler:
        return 0
    import kayit_yedek as ky
    kokler, ulasilamayan = [vt.VERI_KLASORU / "belgeler"], False
    try:
        yedek = ky.klasor(con)
        kokler.append(yedek / "belgeler")
        ulasilamayan = bool((kv.ayar(con, "yedek_klasoru") or "").strip()) and not yedek.is_dir()
    except Exception:
        ulasilamayan = True
    silinen, kalan = [], []
    for b in belgeler:
        tamam = not ulasilamayan
        for kok in kokler:
            try:
                (kok / b["dosya"]).unlink(missing_ok=True)
            except OSError:
                tamam = False
        (silinen if tamam else kalan).append(b["id"])
    con.executemany("UPDATE belgeler SET dosya = '' WHERE id = ?", [(i,) for i in silinen])
    if kalan and yapan:
        kv.gunluk(con, yapan, "Uyarı: imha edilen belgenin dosyası silinemedi", f"{len(kalan)} belge", None, "Program açılışında yeniden denenir")
    con.commit()
    return len(kalan)


def bekleyen_belge_sayisi(con):
    return con.execute("SELECT COUNT(*) FROM belgeler WHERE iptal = 1 AND ad = ? AND COALESCE(dosya, '') <> ''", [IMHA_BELGESI]).fetchone()[0]


SILINDI = "[anonimleştirildi]"
_SADE = str.maketrans("İIıŞşĞğÜüÖöÇçÂâÎîÛû", "iiissgguuooccaaiiuu")
_AD_EKI = r"(?:['’`´]\w*|(?:l[ae]r)?(?:[iu]m[iu]z|[iu]n[iu]z|[iu]m)?(?:n?[iu]n|[ny]?[iu]|[ny]?[ae]|n?[dt][ae]n?|y?l[ae]|c[ae]|g[iu]l(?:l[ae]r)?)?)"
_ADDAN_SAYILMAZ = {"veli", "anonim", "ogrenci", "kurum", "okul", "banka", "bankasi", "sozlesme", "taksit", "senet"}


def _sade(m):
    return "".join((c.lower() or c)[0] for c in str(m).translate(_SADE))


def _yumusak(w):
    son = {"t": "[td]", "k": "[kg]", "p": "[pb]"}.get(w[-1])
    return re.escape(w[:-1]) + son if son and len(w) > 3 else re.escape(w)


def _temizleyici(adlar, numaralar=(), metinler=(), tek_sozcuk=True):
    d = []
    adlar = {" ".join(_sade(a).split()) for a in adlar if a and not str(a).startswith(ANONIM + " ")}
    for m in sorted({" ".join(_sade(m).split()) for m in metinler if m} | set(), key=len, reverse=True):
        s = m.split()
        if "@" in m or len(s) < 3:
            d.append(r"(?<!\w)" + r"\s+".join(map(re.escape, s)) + r"(?!\w)")
        else:
            d += [r"(?<!\w)" + r"[\s,]+".join(re.escape(x.strip(",")) for x in s[i:i + 3]) + r"(?!\w)" for i in range(len(s) - 2)]
    for a in sorted(adlar, key=len, reverse=True):
        s = a.split()
        if len(s) > 1:
            d.append(r"(?<!\w)" + r"\s+".join([*map(re.escape, s[:-1]), _yumusak(s[-1])]) + _AD_EKI + r"(?!\w)")
        if tek_sozcuk:
            for w in s:
                w = w.strip(".,")
                if len(w) > 2 and w not in _ADDAN_SAYILMAZ:
                    d.append(r"(?<!\w)" + _yumusak(w) + _AD_EKI + r"(?!\w)")
    for n in {re.sub(r"\D", "", str(n or "")) for n in numaralar}:
        for r in {n, n[-10:]} if len(n) >= 7 else ():
            d.append(r"(?<!\d)(?:\+?9?0?[\s()./-]*)?" + r"[\s()./-]*".join(r) + r"(?!\d)")
    if not d:
        return lambda m: m
    desen = re.compile("|".join(dict.fromkeys(d)))

    def temizle(m):
        if isinstance(m, dict):
            return {a: temizle(x) for a, x in m.items()}
        if isinstance(m, list):
            return [temizle(x) for x in m]
        if not isinstance(m, str) or not m:
            return m
        if m[0] in "[{":
            try:
                j = json.loads(m)
            except ValueError:
                j = None
            if isinstance(j, (dict, list)):
                y = temizle(j)
                return m if y == j else json.dumps(y, ensure_ascii=False)
        s, parca, son = _sade(m), [], 0
        for x in desen.finditer(s):
            parca += [m[son:x.start()], SILINDI]
            son = x.end()
        return re.sub(r"(\[anonimleştirildi\])(?:[\s,/–-]*\1)+", r"\1", "".join(parca) + m[son:]) if parca else m
    return temizle


_METIN_DEGIL = {"kullanici", "olusturan", "onaylayan", "kaydeden", "kayit_eden", "yanitlayan", "iptal_eden", "reddeden", "karar_veren", "yukleyen", "senet_iade_eden",
                "hazirlayan", "teslim_eden", "zaman", "tarih", "tur", "durum", "yon", "sinif", "luca_kod", "hesap_kodu", "cari_kod_sabit", "fis_gunu", "vade", "arac", "ozet",
                "hesap_adi", "cari_ad_sabit", "imza", "tarama", "tarama_tur", "imza_dokum", "dosya", "fatura_uuid", "dokum_anahtar", "amac", "ay"}


def _bagli_metinleri_temizle(con, temizle, sozlesmeler, hareketler, evraklar, satislar, ek=()):
    ic = lambda kume: ",".join(map(str, sorted(kume))) or "NULL"
    isler = [("sozlesmeler", f"id IN ({ic(sozlesmeler)})", []), ("taksitler", f"sozlesme_id IN ({ic(sozlesmeler)})", []),
             ("sozlesme_degisiklik", f"sozlesme_id IN ({ic(sozlesmeler)})", []), ("belgeler", f"sozlesme_id IN ({ic(sozlesmeler)})", []),
             ("hareketler", f"id IN ({ic(hareketler)})", []), ("evraklar", f"id IN ({ic(evraklar)})", []), ("st_satislar", f"id IN ({ic(satislar)})", []),
             ("acilis_fis_satirlari", f"hareket_id IN ({ic(hareketler)})", []), *ek]
    _sakli_fisleri_temizle(con, hareketler, metin=temizle)
    for tablo, kosul, deger in isler:
        sutunlar = [r[1] for r in con.execute(f"PRAGMA table_info({tablo})") if (r[2] or "").upper() == "TEXT" and (r[1] not in _METIN_DEGIL or (tablo, r[1]) == ("sozlesme_degisiklik", "ozet"))]
        if not sutunlar:
            continue
        for r in con.execute(f"SELECT rowid AS _r, {', '.join(sutunlar)} FROM {tablo} WHERE {kosul}", deger).fetchall():
            y = {}
            for a in sutunlar:
                if r[a] is None or (t := temizle(r[a])) == r[a]:
                    continue
                y[a] = t
            if y:
                con.execute(f"UPDATE {tablo} SET {', '.join(a + ' = ?' for a in y)} WHERE rowid = ?", [*y.values(), r["_r"]])


def _sakli_fisleri_temizle(con, hareket_idleri, metin=None, ad=None, acilis_adi=None, devir_adi=None):
    idler = {str(i) for i in hareket_idleri}
    for s, ay, eski in con.execute("SELECT sirket_id, ay, icerik FROM kapali_ay_fis").fetchall():
        i = json.loads(eski)
        for no in idler & set(i["h"]):
            x = i["h"][no]
            if metin:
                x[1], x[2] = metin(x[1]) if x[1] else x[1], metin(x[2]) if x[2] else x[2]
            for r in x[3] if ad else ():
                r[1] = ad(r[0], r[1]) if r[1] else r[1]
        for r in i["diger"]:
            bagli = str(r[8]).startswith("h:") and str(r[8])[2:] in idler
            if bagli and metin:
                r[5] = metin(r[5])
            f = ad if bagli else acilis_adi if str(r[8]).startswith("f:") else None
            if f and r[4]:
                r[4] = f(r[3], r[4])
        for r in (i.get("devir") or ()) if devir_adi else ():
            r[1] = devir_adi(r[0], r[1]) if r[1] else r[1]
        y = json.dumps(i, ensure_ascii=False, separators=(",", ":"))
        if y != eski:
            con.execute("UPDATE kapali_ay_fis SET icerik = ? WHERE sirket_id = ? AND ay = ?", [y, s, ay])


def _kume(con, sorgu, *deger):
    return {int(r[0]) for r in con.execute(sorgu, list(deger)) if r[0] is not None}


def _evrak_kumesi(con, hareketler, sozlesmeler, cari=""):
    ic = lambda kume: ",".join(map(str, sorted(kume))) or "NULL"
    return _kume(con, f"SELECT id FROM evraklar WHERE id IN (SELECT evrak_id FROM hareketler WHERE id IN ({ic(hareketler)})) OR taksit_id IN "
                      f"(SELECT id FROM taksitler WHERE sozlesme_id IN ({ic(sozlesmeler)}))" + (f" OR cari_id IN ({cari})" if cari else ""))


def _ozet_velileri(con, d, veri, eski):
    if eski:
        return eski.get("veli_id"), veri.get("veli_id")
    for (e,) in con.execute("SELECT eski FROM sozlesme_degisiklik WHERE sozlesme_id = ? AND id > ? AND eski IS NOT NULL ORDER BY id", [d["sozlesme_id"], d["id"]]):
        return json.loads(e).get("veli_id"), veri.get("veli_id")
    r = con.execute("SELECT veli_id FROM sozlesmeler WHERE id = ?", [d["sozlesme_id"]]).fetchone()
    return (r[0] if r else None), veri.get("veli_id")


def _veli_ozetlerden_cikar(con, vid, temizle=None):
    ad = f"{ANONIM} Veli #{vid}"
    for d in con.execute("SELECT id, sozlesme_id, veri, eski, ozet, neden, red_neden FROM sozlesme_degisiklik WHERE ozet LIKE '%Veli: %'").fetchall():
        veri, eski = json.loads(d["veri"] or "{}"), json.loads(d["eski"]) if d["eski"] else None
        taraf = _ozet_velileri(con, d, veri, eski)
        if vid not in taraf:
            continue
        ozet = ks._degisiklik_ozeti(d["ozet"])
        yeni = []
        for x in ozet:
            p = str(x)[6:].split(" → ") if str(x).startswith("Veli: ") else None
            if p and len(p) == 2:
                x = "Veli: " + " → ".join(ad if t == vid else y for t, y in zip(taraf, p))
            elif p:
                x = "Veli: " + " → ".join(ad if t == vid else f"veli #{t}" for t in taraf)
            yeni.append(x)
        n = [temizle(d[a]) if temizle and d[a] else d[a] for a in ("neden", "red_neden", "veri", "eski")]
        if yeni != ozet or n != [d[a] for a in ("neden", "red_neden", "veri", "eski")]:
            con.execute("UPDATE sozlesme_degisiklik SET ozet = ?, neden = ?, red_neden = ?, veri = ?, eski = ? WHERE id = ?", [json.dumps(yeni, ensure_ascii=False), *n, d["id"]])


def _veli_kayitlari(con, vid):
    s = _kume(con, "SELECT s.id FROM sozlesmeler s JOIN ogrenciler o ON o.id = s.ogrenci_id WHERE s.veli_id = ? AND o.ad LIKE ?", vid, ANONIM + " %")
    h = _kume(con, "SELECT id FROM hareketler WHERE cari_id IN (SELECT id FROM cariler WHERE veli_id = ?)", vid)
    h |= _kume(con, f"SELECT id FROM hareketler WHERE cari_id IS NULL AND sozlesme_id IN ({','.join(map(str, s)) or 'NULL'})")
    return s, h, _evrak_kumesi(con, h, s, f"SELECT id FROM cariler WHERE veli_id = {int(vid)}"), _kume(
        con, "SELECT id FROM st_satislar WHERE veli_id = ? OR cari_id IN (SELECT id FROM cariler WHERE veli_id = ?)", vid, vid)


def _veli_aciklamalari_sil(con, vid):
    _, h, e, _ = _veli_kayitlari(con, vid)
    for tablo, kume in (("hareketler", h), ("evraklar", e)):
        con.executemany(f"UPDATE {tablo} SET aciklama = '{SILINDI}' WHERE id = ? AND aciklama IS NOT NULL", [(i,) for i in kume])
    _sakli_fisleri_temizle(con, h, metin=lambda m: m.split(" – ")[0] + " – " + SILINDI if " – " in m else m)


_HEDEF_ONEKI = re.compile(r"^(sözleşme taslağı|sözleşme|taslak|satış|onay formu|çek|cari|veli|öğrenci|hareket|belge|başvuru|görüşme)\s+(#?)(.+)$")


def _belge_nolari(con):
    sonuc = {}
    for hid, no in con.execute("SELECT id, belge_no FROM hareketler"):
        sonuc.setdefault(f"#{hid}", []).append(hid)
        if no:
            sonuc.setdefault(str(no), []).append(hid)
    return sonuc


def _gunluk_temizle(con, yapan, belge_nolari):
    ogr = _kume(con, "SELECT id FROM ogrenciler WHERE ad LIKE ?", ANONIM + " %")
    veli = _kume(con, "SELECT id FROM veliler WHERE ad LIKE ?", ANONIM + " Veli #%")
    if not ogr and not veli:
        return 0
    satirlar = con.execute("SELECT id, islem, hedef, onceki, yeni FROM gunluk WHERE anonim IS NULL AND hedef IS NOT NULL AND (onceki IS NOT NULL OR yeni IS NOT NULL) "
                           "ORDER BY id").fetchall()
    ic = lambda kume: ",".join(map(str, sorted(kume))) or "NULL"
    cari = _kume(con, f"SELECT id FROM cariler WHERE veli_id IN ({ic(veli)})")
    soz = _kume(con, f"SELECT id FROM sozlesmeler WHERE ogrenci_id IN ({ic(ogr)})")
    satis = _kume(con, f"SELECT id FROM st_satislar WHERE ogrenci_id IN ({ic(ogr)}) OR veli_id IN ({ic(veli)}) OR cari_id IN ({ic(cari)})")
    har = _kume(con, f"SELECT id FROM hareketler WHERE cari_id IN ({ic(cari)}) OR sozlesme_id IN ({ic(soz)}) OR id IN (SELECT hareket_id FROM st_satislar WHERE id IN "
                     f"({ic(satis)})) OR id IN (SELECT hareket_id FROM st_odeme WHERE satis_id IN ({ic(satis)}))")
    onay = _kume(con, f"SELECT id FROM st_kitap_onay WHERE ogrenci_id IN ({ic(ogr)}) OR veli_id IN ({ic(veli)})")
    soz_no = {str(r[0]): int(r[1]) for r in con.execute("SELECT no, id FROM sozlesmeler WHERE no IS NOT NULL")}
    numaralar = {"satış": {}, "onay formu": {}}
    for ad, tablo in (("satış", "st_satislar"), ("onay formu", "st_kitap_onay")):
        for r in con.execute(f"SELECT no, id FROM {tablo}"):
            numaralar[ad].setdefault(str(r[0]), set()).add(int(r[1]))
    birlesen = [(int(r["hedef"][6:]), int(r["onceki"][6:])) for r in satirlar if r["islem"] == "Veliler birleştirildi"
                and str(r["hedef"])[6:].isdigit() and str(r["onceki"] or "")[6:].isdigit()]
    for kalan, giden in reversed(birlesen):
        if kalan in veli:
            veli.add(giden)
    kumeler = {"sözleşme taslağı": soz, "sözleşme": soz, "taslak": soz, "satış": satis, "onay formu": onay, "cari": cari, "veli": veli, "öğrenci": ogr, "hareket": har,
               "çek": _evrak_kumesi(con, har, soz, ic(cari)),
               "belge": _kume(con, f"SELECT id FROM belgeler WHERE ogrenci_id IN ({ic(ogr)}) OR sozlesme_id IN ({ic(soz)})"),
               "başvuru": _kume(con, f"SELECT id FROM kvkk_basvurular WHERE veli_id IN ({ic(veli)})"),
               "görüşme": _kume(con, f"SELECT id FROM gorusmeler WHERE ogrenci_id IN ({ic(ogr)})")}

    def bagli(r):
        if r["islem"] == "Hareket iptal edildi":
            return _iptal_satiri_bagli(con, r, belge_nolari, har)
        for p in re.split(r" · |, | → | \(", r["hedef"]):
            p = p.strip().rstrip(")")
            m = _HEDEF_ONEKI.match(p)
            tur, kare, no = m.groups() if m else ("sözleşme", "", p)
            if tur == "belge" and not r["islem"].startswith(("Belge yüklendi", "Belge kaldırıldı")) or tur == "görüşme" and not r["islem"].startswith("Görüşme "):
                continue
            if kare:
                if no.isdigit() and int(no) in kumeler[tur]:
                    return True
            elif tur in numaralar:
                ayni = numaralar[tur].get(no, set())
                if ayni & kumeler[tur] and (ayni <= kumeler[tur] or tur == "onay formu" and _onay_iptali_bagli(con, r, ayni - kumeler[tur])):
                    return True
            elif soz_no.get(no) in soz:
                return True
        return False
    idler = [r["id"] for r in satirlar if r["islem"] != kv.MASKE_ISLEMI and bagli(r)]
    return kv.gunluk_maskele(con, yapan, idler) if idler else 0


def _onay_iptali_bagli(con, r, digerleri):
    if "iptal" not in r["islem"] or kv.NEDEN_KAYITTA in str(r["yeni"]):
        return False
    return not any(n and str(n)[:150] in str(r["yeni"]) for (n,) in con.execute(f"SELECT iptal_nedeni FROM st_kitap_onay WHERE id IN ({','.join(map(str, digerleri))})"))


def _iptal_satiri_bagli(con, r, belge_nolari, har):
    s = re.sub(r" \((hareket #\d+|POS komisyonu)\)$", "", str(r["hedef"])).split(" ")
    aday = next((belge_nolari[" ".join(s[i:])] for i in range(1, len(s)) if " ".join(s[i:]) in belge_nolari), [])
    if not har & set(aday):
        return False
    if set(aday) <= har:
        return True
    tut = {h["id"]: str(h["aciklama"] or "") + " " + str(h["ters"] or "") for h in con.execute(
        f"SELECT h.id, h.tutar, h.aciklama, h.iptal, t.aciklama AS ters, t.id AS ters_id FROM hareketler h LEFT JOIN hareketler t ON t.iptal_id = h.id "
        f"WHERE h.id IN ({','.join(map(str, aday))})") if (h["iptal"] or h["ters_id"]) and kv.tl(h["tutar"]) == r["onceki"]}
    oteki = [m for i, m in tut.items() if i not in har]
    if not har & set(tut):
        return False
    return not oteki or str(r["yeni"]) != kv.NEDEN_KAYITTA and not any(r["yeni"] and str(r["yeni"])[:150] in m for m in oteki)


def _onceki_veliler(con, oid):
    idler = {r[0] for r in con.execute("SELECT veli_id FROM sozlesmeler WHERE ogrenci_id = ? UNION SELECT veli_id FROM rizalar WHERE ogrenci_id = ?", [oid, oid])}
    for (e,) in con.execute("SELECT j.v FROM (SELECT d.eski AS v, s.ogrenci_id AS o FROM sozlesme_degisiklik d JOIN sozlesmeler s ON s.id = d.sozlesme_id UNION ALL "
                            "SELECT d.veri, s.ogrenci_id FROM sozlesme_degisiklik d JOIN sozlesmeler s ON s.id = d.sozlesme_id) j WHERE j.o = ?", [oid]).fetchall():
        e = json.loads(e or "{}")
        idler |= {e.get("veli_id"), e.get("riza_veli_id")}
    kart = con.execute("SELECT veli_id FROM ogrenciler WHERE id = ?", [oid]).fetchone()
    return {int(v) for v in idler if v} - {kart[0] if kart else None}


def _veli_kullaniliyor(con, vid):
    return bool(con.execute("SELECT 1 FROM ogrenciler o LEFT JOIN sozlesmeler s ON s.ogrenci_id = o.id WHERE o.ad NOT LIKE ? AND (o.veli_id = ? OR s.veli_id = ?)",
                            [ANONIM + " %", vid, vid]).fetchone()
                or con.execute("SELECT COALESCE(SUM(h.cari_tutar), 0) FROM hareketler h JOIN cariler c ON c.id = h.cari_id WHERE c.veli_id = ? AND h.iptal = 0",
                               [vid]).fetchone()[0])


def _ogrenci_anonim(con, yapan, oid):
    if True:
        kisi = con.execute("SELECT ad, tckn, adres FROM ogrenciler WHERE id = ?", [oid]).fetchone()
        if kisi and not str(kisi["ad"]).startswith(ANONIM + " "):
            sz = _kume(con, "SELECT id FROM sozlesmeler WHERE ogrenci_id = ?", oid)
            satis = _kume(con, "SELECT id FROM st_satislar WHERE ogrenci_id = ?", oid)
            hr = _kume(con, f"SELECT id FROM hareketler WHERE sozlesme_id IN ({','.join(map(str, sz)) or 'NULL'}) OR id IN (SELECT hareket_id FROM st_satislar WHERE ogrenci_id = ?) "
                            "OR id IN (SELECT o.hareket_id FROM st_odeme o JOIN st_satislar x ON x.id = o.satis_id WHERE x.ogrenci_id = ?)", oid, oid)
            _bagli_metinleri_temizle(con, _temizleyici({kisi["ad"]}, [kisi["tckn"]], [kisi["adres"]]), sz, hr, _evrak_kumesi(con, hr, sz), satis,
                                     [("st_kitap_onay", "ogrenci_id = ?", [oid]), ("belgeler", "ogrenci_id = ?", [oid]), ("gorusmeler", "ogrenci_id = ?", [oid])])
        con.execute("UPDATE ogrenciler SET ad = ?, tckn = NULL, adres = NULL, surum = surum + 1 WHERE id = ?", [f"{ANONIM} Öğrenci #{oid}", oid])
        con.execute("DELETE FROM st_teslim_imza WHERE satis_id IN (SELECT id FROM st_satislar WHERE ogrenci_id = ?)", [oid])
        con.execute("UPDATE st_kitap_onay SET tarama = NULL, tarama_tur = NULL, iptal_nedeni = CASE WHEN iptal_nedeni IS NULL THEN NULL ELSE '[anonimleştirildi]' END "
                    "WHERE ogrenci_id = ?", [oid])
        con.execute("UPDATE sozlesmeler SET fiyat_notu = CASE WHEN fiyat_notu IS NULL THEN NULL ELSE '[anonimleştirildi]' END, "
                    "onay_notu = CASE WHEN onay_notu IS NULL THEN NULL ELSE '[anonimleştirildi]' END, "
                    "ayrilis_neden = CASE WHEN ayrilis_neden IS NULL THEN NULL ELSE '[anonimleştirildi]' END, "
                    "ucretsiz_neden = CASE WHEN COALESCE(ucretsiz_neden, '') = '' THEN ucretsiz_neden ELSE '[anonimleştirildi]' END, "
                    "red_neden = CASE WHEN red_neden IS NULL THEN NULL ELSE '[anonimleştirildi]' END, imza_dokum = NULL WHERE ogrenci_id = ?", [oid])
        _degisiklik_anonim(con, oid)
        con.execute("UPDATE belgeler SET iptal = 1, ad = ?, iptal_eden = ?, iptal_neden = 'saklama süresi doldu (imha)' "
                    "WHERE ogrenci_id = ? OR sozlesme_id IN (SELECT id FROM sozlesmeler WHERE ogrenci_id = ?)", [IMHA_BELGESI, yapan, oid, oid])
        if con.execute("SELECT 1 FROM sqlite_master WHERE name = 'gorusmeler'").fetchone():
            con.execute("UPDATE gorusmeler SET ogrenci_ad = ?, veli_ad = NULL, telefon = NULL, eposta = NULL, notlar = NULL WHERE ogrenci_id = ?",
                        [f"{ANONIM} Öğrenci #{oid}", oid])
        if con.execute("SELECT 1 FROM sqlite_master WHERE name = 'yk_yoklama'").fetchone():
            con.execute("DELETE FROM yk_yoklama WHERE ogrenci_id = ?", [oid])
            con.execute("DELETE FROM yk_sinif_ogrenci WHERE ogrenci_id = ?", [oid])
        con.execute("DELETE FROM rizalar WHERE ogrenci_id = ?", [oid])
        import alacak_takip
        alacak_takip.notlari_sil(con, ogrenci_id=oid)
        import yenileme_takip
        yenileme_takip.notlari_sil(con, oid)
        if con.execute("SELECT 1 FROM sqlite_master WHERE name = 'sv_atama'").fetchone():
            con.execute("DELETE FROM sv_atama WHERE sozlesme_id IN (SELECT id FROM sozlesmeler WHERE ogrenci_id = ?)", [oid])


def _notsuz(v):
    if isinstance(v, dict):
        return {a: "[anonimleştirildi]" if a in ("fiyat_notu", "senet_not", "ucretsiz_neden") and x else _notsuz(x) for a, x in v.items()}
    return [_notsuz(x) for x in v] if isinstance(v, list) else v


def _degisiklik_anonim(con, oid):
    con.execute("UPDATE taksitler SET senet_not = '[anonimleştirildi]' WHERE COALESCE(senet_not, '') <> '' AND sozlesme_id IN "
                "(SELECT id FROM sozlesmeler WHERE ogrenci_id = ?)", [oid])
    for d in con.execute("SELECT d.id, d.sozlesme_id, d.veri, d.eski, d.ozet FROM sozlesme_degisiklik d JOIN sozlesmeler s ON s.id = d.sozlesme_id WHERE s.ogrenci_id = ?", [oid]).fetchall():
        veri, eski = _notsuz(json.loads(d["veri"] or "{}")), json.loads(d["eski"]) if d["eski"] else None
        etiket = lambda v: f"{ANONIM} Veli" + (f" #{v}" if v else "")
        ozet = [f"Veli: {' → '.join(etiket(v) for v in _ozet_velileri(con, d, veri, eski))}" if str(x).startswith("Veli: ") else x for x in ks._degisiklik_ozeti(d["ozet"])]
        con.execute("UPDATE sozlesme_degisiklik SET veri = ?, eski = ?, ozet = ?, neden = '[anonimleştirildi]', red_neden = CASE WHEN red_neden IS NULL THEN NULL "
                    "ELSE '[anonimleştirildi]' END WHERE id = ?",
                    [json.dumps(veri, ensure_ascii=False), json.dumps(_notsuz(eski), ensure_ascii=False) if eski is not None else None, json.dumps(ozet, ensure_ascii=False), d["id"]])


def _veli_anonim(con, vid, zorla=False):
    if not zorla and _veli_kullaniliyor(con, vid):
        return False
    ad = f"{ANONIM} Veli #{vid}"
    eski_ad = (con.execute("SELECT ad FROM veliler WHERE id = ?", [vid]).fetchone() or [None])[0]
    ayni = lambda s: " ".join(kv._buyuk(s).split())
    velinin = "(SELECT id FROM cariler WHERE veli_id = ?)"
    adlar = {eski_ad} | {r[0] for r in con.execute(f"SELECT ad FROM cariler WHERE veli_id = ? UNION SELECT cari_ad_sabit FROM hareketler WHERE cari_id IN {velinin}",
                                                   [vid, vid])}
    kodlar = {str(r[0]).rpartition("|")[2] for r in con.execute(
        f"SELECT luca_kod FROM cariler WHERE veli_id = ? UNION SELECT luca_kod FROM cari_donem_kodlari WHERE cari_id IN {velinin} UNION SELECT eski_kod FROM "
        f"cari_kod_eslemeleri WHERE cari_id IN {velinin} UNION SELECT yeni_kod FROM cari_kod_eslemeleri WHERE cari_id IN {velinin} UNION SELECT cari_kod_sabit "
        f"FROM hareketler WHERE cari_id IN {velinin}", [vid] * 5) if r[0]}
    if con.execute("SELECT 1 FROM sqlite_master WHERE name = 'acilis_fis_satirlari'").fetchone():
        adlar |= {r[0] for r in con.execute(f"SELECT hesap_adi FROM acilis_fis_satirlari WHERE cari_id IN {velinin}", [vid])}
    kebir = kv.veli_kebiri(con)
    yazilislar = {a for a in adlar if a}
    adlar = {ayni(a) for a in adlar if a}
    kart = con.execute("SELECT * FROM veliler WHERE id = ?", [vid]).fetchone()
    kayitlar = _veli_kayitlari(con, vid)
    for tablo in ("aktarilan_fis", "hareket_fis"):
        idler = []
        for rid, kod, hesap_adi in con.execute(f"SELECT rowid, hesap_kodu, hesap_adi FROM {tablo} WHERE hesap_adi IS NOT NULL AND hareket_id IN "
                                               f"(SELECT id FROM hareketler WHERE cari_id IN {velinin})", [vid]).fetchall():
            if kod in kodlar or str(kod or "").split(".")[0] == kebir:
                adlar.add(ayni(hesap_adi))
                yazilislar.add(hesap_adi)
                idler.append(rid)
            elif ayni(hesap_adi) in adlar:
                idler.append(rid)
        con.executemany(f"UPDATE {tablo} SET hesap_adi = ? WHERE rowid = ?", [(ad, i) for i in idler])
    cari_sutun = [a for a in ("vkn", "telefon", "adres", "eposta", "yetkili", "iban", "vergi_dairesi") if a in {r[1] for r in con.execute("PRAGMA table_info(cariler)")}]
    kartlar = con.execute(f"SELECT {', '.join(cari_sutun)} FROM cariler WHERE veli_id = ?", [vid]).fetchall()
    al = lambda a: [r[a] for r in kartlar if a in cari_sutun]
    numara = [kart[a] for a in ("tckn", "cep", "is_tel", "fatura_vkn")] + al("vkn") + al("telefon") if kart else []
    metinler = [kart[a] for a in ("eposta", "ev_adres", "is_adres", "fatura_adres", "fatura_unvan")] + al("adres") + al("eposta") + al("iban") if kart else []
    temizle = _temizleyici(yazilislar | set(al("yetkili")), numara, metinler)
    _bagli_metinleri_temizle(con, temizle, *kayitlar, [("cari_kod_eslemeleri", "cari_id IN (SELECT id FROM cariler WHERE veli_id = ?)", [vid]),
                                                       ("st_kitap_onay", "veli_id = ?", [vid]), ("kvkk_basvurular", "veli_id = ?", [vid])])
    tam = _temizleyici(yazilislar, numara, metinler, tek_sozcuk=False)
    for tablo in ("aktarilan_fis", "hareket_fis"):
        for rid, hesap_adi in con.execute(f"SELECT rowid, hesap_adi FROM {tablo} WHERE hesap_adi IS NOT NULL AND hareket_id IN (SELECT id FROM hareketler WHERE "
                                          f"cari_id IN {velinin})", [vid]).fetchall():
            if (y := tam(hesap_adi)) != hesap_adi:
                con.execute(f"UPDATE {tablo} SET hesap_adi = ? WHERE rowid = ?", [y, rid])
    _sakli_fisleri_temizle(con, _kume(con, f"SELECT id FROM hareketler WHERE cari_id IN {velinin}", vid),
                           ad=lambda kod, a: ad if kod in kodlar or str(kod or "").split(".")[0] == kebir or ayni(a) in adlar else tam(a),
                           acilis_adi=lambda kod, a: ad if kod in kodlar and ayni(a) in adlar else a,
                           devir_adi=lambda kod, a: ad if (kod in kodlar or kod == kebir) and ayni(a) in adlar else a if str(kod or "").split(".")[0] == kebir else tam(a))
    con.execute("UPDATE veliler SET ad = ?, tckn = NULL, meslek = NULL, cep = NULL, is_tel = NULL, eposta = NULL, ev_adres = NULL, "
                "is_adres = NULL, fatura_unvan = NULL, fatura_vkn = NULL, fatura_vd = NULL, fatura_adres = NULL, surum = surum + 1 WHERE id = ?", [ad, vid])
    con.execute(f"UPDATE cariler SET ad = ?, {', '.join(a + ' = NULL' for a in cari_sutun)} WHERE veli_id = ?", [ad, vid])
    con.execute("DELETE FROM st_teslim_imza WHERE satis_id IN (SELECT id FROM st_satislar WHERE veli_id = ?)", [vid])
    _veli_ozetlerden_cikar(con, vid, temizle)
    con.execute("UPDATE sozlesmeler SET imza_dokum = json_remove(imza_dokum, '$.veli', '$.ogrenci') WHERE veli_id = ? AND imza_dokum IS NOT NULL", [vid])
    con.execute("DELETE FROM rizalar WHERE veli_id = ? OR (veli_id IS NULL AND ogrenci_id IN (SELECT id FROM ogrenciler WHERE veli_id = ?))", [vid, vid])
    import alacak_takip
    alacak_takip.notlari_sil(con, veli_id=vid)
    if con.execute("SELECT 1 FROM sqlite_master WHERE name = 'acilis_fis_satirlari'").fetchone():
        idler = [r[0] for r in con.execute("SELECT rowid, hesap_adi, hesap_kodu FROM acilis_fis_satirlari WHERE cari_id IS NULL AND hesap_adi IS NOT NULL "
                                           "AND hesap_kodu LIKE '120%'").fetchall() if r[2] in kodlar and ayni(r[1]) in adlar]
        con.executemany("UPDATE acilis_fis_satirlari SET hesap_adi = ? WHERE rowid = ?", [(ad, i) for i in idler])
        con.execute("UPDATE acilis_fis_satirlari SET hesap_adi = ? WHERE hesap_adi IS NOT NULL AND (cari_id IN (SELECT id FROM cariler WHERE "
                    "veli_id = ?) OR hareket_id IN (SELECT id FROM hareketler WHERE cari_id IN (SELECT id FROM cariler WHERE veli_id = ?)))", [ad, vid, vid])
    con.execute("UPDATE hareketler SET cari_ad_sabit = NULL WHERE cari_ad_sabit IS NOT NULL AND cari_id IN (SELECT id FROM cariler WHERE veli_id = ?)", [vid])
    _veli_aciklamalari_sil(con, vid)
    return True


def tutanaklari_yeniden_uygula(con, onceki_db=None):
    import sqlite3
    tutanaklar = {}
    kaynaklar = [con]
    if onceki_db:
        try:
            import guncelleme
            eski = guncelleme.salt_okunur_baglan(onceki_db)
            eski.row_factory = sqlite3.Row
            kaynaklar.append(eski)
        except sqlite3.Error:
            pass
    for c in kaynaklar:
        try:
            for r in c.execute("SELECT * FROM imha_tutanaklari").fetchall():
                tutanaklar.setdefault((r["zaman"], r["yapan"]), dict(r))
        except sqlite3.Error:
            continue
    for c in kaynaklar[1:]:
        c.close()
    var = {(r["zaman"], r["yapan"]) for r in con.execute("SELECT zaman, yapan FROM imha_tutanaklari")}
    belge_nolari = _belge_nolari(con)
    sutunlar = [r[1] for r in con.execute("PRAGMA table_info(imha_tutanaklari)") if r[1] != "id"]
    n = 0
    for a, t in tutanaklar.items():
        if a not in var:
            con.execute(f"INSERT INTO imha_tutanaklari ({', '.join(sutunlar)}) VALUES ({', '.join('?' * len(sutunlar))})",
                        [t.get(s) for s in sutunlar])
        try:
            kisi = json.loads(t.get("kisiler") or "{}")
        except ValueError:
            continue
        for oid in kisi.get("ogrenci") or []:
            o = con.execute("SELECT ad FROM ogrenciler WHERE id = ?", [oid]).fetchone()
            if o and not str(o[0]).startswith(ANONIM + " "):
                _ogrenci_anonim(con, "program", oid)
                n += 1
        for vid in kisi.get("veli") or []:
            v = con.execute("SELECT ad FROM veliler WHERE id = ?", [vid]).fetchone()
            if v and not str(v[0]).startswith(ANONIM + " "):
                _veli_anonim(con, vid, zorla=True)
    _gunluk_temizle(con, "program", belge_nolari)
    if n:
        kv.gunluk(con, "program", "Geri yüklemeden sonra yeniden anonimleştirildi", f"{n} öğrenci")
    con.commit()
    bekleyen_belgeleri_sil(con, "program")
    return n


def imha_tutanagi_bloklari(con, tutanak_id):
    t = con.execute("SELECT * FROM imha_tutanaklari WHERE id = ?", [tutanak_id]).fetchone()
    if not t:
        raise Hata("Tutanak bulunamadı.")
    B = lambda m: {"m": m, "b": True}
    sirket = con.execute("SELECT ad FROM sirketler ORDER BY id LIMIT 1").fetchone()
    return kb._belge_basligi("KİŞİSEL VERİ İMHA (ANONİMLEŞTİRME) TUTANAĞI", None, None, sirket[0] if sirket else "") + [
        ("t", [[B("Tutanak No"), str(t["id"]), B("Tarih"), kb.tr_tarih(t["zaman"])],
               [B("Anonimleştirilen öğrenci"), str(t["ogrenci"]), B("Anonimleştirilen veli"), str(t["veli"])],
               [B("Saklama süresi"), f"{t['saklama_yil']} yıl", B("İşlemi yapan"), kv.kisi_adi(con, t["yapan"])]], [28, 22, 28, 22]),
        ("p", "Saklama süresi dolan öğrenci ve velilerin ad, kimlik numarası, telefon, e-posta, adres ve meslek bilgileri silinmiş; yerlerine "
              "kayıt numarası yazılmıştır. Yüklenmiş belge dosyaları silinmiştir. Mali kayıtlar (tutarlar, sözleşme numaraları, cari bakiyeler) "
              "yasal saklama yükümlülüğü nedeniyle korunmuştur. İşlem geri alınamaz.", {}),
        ("p", "Yöntem: veri tabanında alanların üzerine yazma (secure delete) ve veri tabanı dosyasının yeniden düzenlenmesi (VACUUM). Bu tarihten "
              "önce alınmış yedeklerde eski veriler, yedeklerin saklama süresi (en çok 12 ay) dolunca silinir. Yedekten dönmeden ve deneme verileri "
              "temizlenmeden önce alınan kopyalar, 30 gün dolduktan sonraki ilk yedeklemede silinir.", {}),
        ("imza", "İşlemi Yapan\nAdı-Soyadı:\nİmza:", "Onaylayan (Veri Sorumlusu Temsilcisi)\nAdı-Soyadı:\nİmza:")]


def _hedefler(con, veli_id):
    h = {f"veli #{veli_id}"}
    for o in con.execute("SELECT id FROM ogrenciler WHERE veli_id = ?", [veli_id]):
        h.add(f"öğrenci #{o[0]}")
    for s in con.execute("SELECT id FROM sozlesmeler WHERE veli_id = ?", [veli_id]):
        h.add(f"sözleşme #{s[0]}")
    for c in con.execute("SELECT id FROM cariler WHERE veli_id = ?", [veli_id]):
        h.add(f"cari #{c[0]}")
    return h


ERISIM_ADLARI = {
    "öğrenci kartı": "Öğrenci kartı açıldı",
    "sözleşme ayrıntısı": "Sözleşme ayrıntısı açıldı",
    "görüşme listesi": "Görüşme listesi açıldı",
    "ödeme görüşmeleri listesi": "Ödeme görüşmeleri listesi açıldı",
    "yenileme durumu listesi": "Yenileme durumu listesi açıldı",
    "kişisel bilgi gösterildi": "Kişisel bilgiler gösterildi",
    "ilgili kişi dökümü üretildi": "İlgili kişi dökümü hazırlandı",
    "mutabakat_mektubu": "Mutabakat mektubu hazırlandı",
    "belge indirildi": "Belge indirildi",
}


def erisim_adi(kod):
    kod = str(kod or "").strip()
    if not kod:
        return "–"
    if kod in ERISIM_ADLARI:
        return ERISIM_ADLARI[kod]
    metin = re.sub(r"\s+", " ", kod.replace("_", " ")).strip()
    ilk = {"i": "İ", "ı": "I"}.get(metin[0], metin[0].upper())
    return ilk + metin[1:]


def erisimler(con, veli_id=None, toplu=None, limit=2000):
    k, d = [], []
    if veli_id:
        h = sorted(_hedefler(con, veli_id))
        k.append(f"hedef IN ({','.join('?' * len(h))})"); d += h
    if toplu is not None:
        k.append("toplu = ?"); d.append(1 if toplu else 0)
    return [dict(r) | {"tur": erisim_adi(r["tur"]), "kod": r["tur"]}
            for r in con.execute(f"SELECT zaman, kullanici, tur, hedef, toplu FROM erisim {'WHERE ' + ' AND '.join(k) if k else ''} "
                                 f"ORDER BY id DESC LIMIT {int(limit)}", d)]


def ilgili_kisi_bloklari(con, veli_id):
    v = con.execute("SELECT * FROM veliler WHERE id = ?", [veli_id]).fetchone()
    if not v:
        raise Hata("Veli bulunamadı.")
    B = lambda m: {"m": m, "b": True}
    alan = lambda ad, d: [B(ad), d or "–"]
    sirket = con.execute("SELECT s.ad, s.id FROM cariler c JOIN sirketler s ON s.id = c.sirket_id WHERE c.veli_id = ? LIMIT 1", [veli_id]).fetchone()
    bl = kb._belge_basligi("KİŞİSEL VERİ DÖKÜMÜ (İLGİLİ KİŞİ BAŞVURUSU)", None, sirket["id"] if sirket else None, sirket["ad"] if sirket else "")
    bl += [("p", f"Bu belge {kb.tr_tarih(date.today().isoformat())} tarihinde, 6698 sayılı Kanun'un 11. maddesi kapsamındaki başvuru üzerine "
                 "kurumumuzun okul yönetim programında (Okulist) sizinle ve çocuklarınızla ilgili tutulan verilerin dökümüdür.", {}),
           ("h2", "Veli / vasi bilgileri"),
           ("t", [alan("Adı soyadı", v["ad"]), alan("T.C. kimlik no", v["tckn"]), alan("Mesleği", v["meslek"]), alan("Cep telefonu", v["cep"]),
                  alan("İş telefonu", v["is_tel"]), alan("E-posta", v["eposta"]), alan("Ev adresi", v["ev_adres"]), alan("İş adresi", v["is_adres"]),
                  alan("Kayıt tarihi", kb.tr_tarih(v["zaman"] or ""))]
            + ([alan("Fatura unvanı", v["fatura_unvan"]), alan("Fatura vergi no", v["fatura_vkn"]), alan("Fatura vergi dairesi", v["fatura_vd"]),
                alan("Fatura adresi", v["fatura_adres"])] if any(v[a] for a in ("fatura_unvan", "fatura_vkn", "fatura_vd", "fatura_adres")) else []), [32, 68])]
    for o in con.execute("SELECT * FROM ogrenciler WHERE veli_id = ? ORDER BY id", [veli_id]).fetchall():
        bl += [("h2", f"Öğrenci: {o['ad']}"),
               ("t", [alan("T.C. kimlik no", o["tckn"]), alan("Adres", o["adres"]), alan("İlk kayıt", kb.tr_tarih(o["ilk_kayit"] or ""))], [32, 68])]
        rz = riza_durumu(con, o["id"])
        if rz:
            bl.append(("t", [[B("Açık rıza amacı"), B("Durum"), B("Tarih")]] +
                       [[r["ad"], r["durum"] or "kayıt yok", kb.tr_tarih(r["tarih"] or "")] for r in rz]
                       + [[r["ad"], ("verildi" if g["verildi"] else "geri alındı" if g["geri_alma"] else "verilmedi") + " (veli değiştiği için geçersiz)",
                           kb.tr_tarih(g["geri_alma"] or g["tarih"] or "")] for r in rz for g in r["gecmis"] if g["gecersiz"] and g["veli_id"] == veli_id],
                       [60, 20, 20]))
        sz = con.execute("SELECT s.no, s.donem, s.sinif, s.durum, su.ad AS sube, (SELECT SUM(net) FROM sozlesme_kalem WHERE sozlesme_id = s.id) AS tutar "
                         "FROM sozlesmeler s JOIN subeler su ON su.id = s.sube_id WHERE s.ogrenci_id = ? ORDER BY s.donem", [o["id"]]).fetchall()
        if sz:
            bl.append(("t", [[B("Sözleşme"), B("Dönem"), B("Şube / sınıf"), B("Durum"), {"m": "Tutar (TL)", "b": True, "sag": True}]] +
                       [[s["no"] or "taslak", kv.donem_etiketi(s["donem"]), f"{s['sube']} / {s['sinif']}", ks.DURUMLAR.get(s["durum"], s["durum"]),
                         {"m": kv.tl(s["tutar"] or 0), "sag": True}] for s in sz], [22, 14, 30, 14, 20]))
        sn = _sozlesme_notlari(con, o["id"], veli_id)
        if sn:
            bl.append(("t", [[B("Sözleşme"), B("Kayıtlı bilgi / not"), B("İçerik")]] + sn, [18, 28, 54]))
        bg = con.execute("SELECT tur, ad, zaman FROM belgeler WHERE iptal = 0 AND (ogrenci_id = ? OR sozlesme_id IN "
                         "(SELECT id FROM sozlesmeler WHERE ogrenci_id = ?)) ORDER BY id", [o["id"], o["id"]]).fetchall()
        if bg:
            bl.append(("t", [[B("Yüklenmiş belge"), B("Tür"), B("Tarih")]] +
                       [[b["ad"], ks.BELGE_TURLERI.get(b["tur"], b["tur"]), kb.tr_tarih(b["zaman"] or "")] for b in bg], [50, 30, 20]))
        yk = _yoklama_ozeti(con, o["id"])
        if yk:
            bl.append(("t", [[B("Okul içi yoklama (dönem)"), B("Sınıf"), {"m": "Ders saati", "b": True, "sag": True}, {"m": "Yok", "b": True, "sag": True},
                              {"m": "Geç", "b": True, "sag": True}, {"m": "İzinli", "b": True, "sag": True}]] +
                       [[kv.donem_etiketi(y["donem"]), y["sinif"], {"m": str(y["n"]), "sag": True}, {"m": str(y["yok"]), "sag": True},
                         {"m": str(y["gec"]), "sag": True}, {"m": str(y["izinli"]), "sag": True}] for y in yk], [30, 20, 14, 12, 12, 12]))
        sv = _servis_atamalari(con, o["id"])
        if sv:
            bl.append(("t", [[B("Servis (dönem)"), B("Güzergâh"), B("Durak"), B("Yön"), B("Başlangıç"), B("Bitiş")]] +
                       [[kv.donem_etiketi(r["donem"]), r["guzergah"], r["durak"] or "–", {"sabah": "Sabah", "aksam": "Akşam"}[r["yon"]],
                         kb.tr_tarih(r["baslangic"]), kb.tr_tarih(r["bitis"]) if r["bitis"] else "–"] for r in sv], [16, 24, 20, 12, 14, 14]))
    for c in con.execute("SELECT id FROM cariler WHERE veli_id = ?", [veli_id]).fetchall():
        ek = km.cari_ekstre(con, c["id"])
        if not ek.empty:
            bl += [("h2", "Cari hesap hareketleri"),
                   ("t", [[B("Tarih"), B("İşlem"), B("Belge"), {"m": "Borç", "b": True, "sag": True}, {"m": "Alacak", "b": True, "sag": True},
                           {"m": "Bakiye", "b": True, "sag": True}]] +
                    [[kb.tr_tarih(r.tarih), r.tur, r.belge_no or "", {"m": kv.tl(int(r.borc)) if r.borc else "", "sag": True},
                      {"m": kv.tl(int(r.alacak)) if r.alacak else "", "sag": True}, {"m": kv.tl(int(r.bakiye)), "sag": True}] for r in ek.itertuples()],
                    [14, 24, 20, 14, 14, 14])]
        an = [r for r in con.execute("SELECT tarih, aciklama FROM hareketler WHERE cari_id = ? AND COALESCE(aciklama, '') <> '' ORDER BY tarih, id", [c["id"]])]
        an += [r for r in con.execute("SELECT vade, aciklama FROM evraklar WHERE cari_id = ? AND COALESCE(aciklama, '') <> '' ORDER BY id", [c["id"]])]
        if an:
            bl += [("h2", "Hesap hareketlerinin ve çeklerin açıklamaları"), ("t", [[B("Tarih"), B("Açıklama")]] + [[kb.tr_tarih(t_ or ""), a_] for t_, a_ in an], [18, 82])]
    gn = con.execute("SELECT tarih, ogrenci_ad, veli_ad, telefon, eposta, sinif, kaynak, notlar FROM gorusmeler WHERE ogrenci_id IN (SELECT id FROM ogrenciler WHERE veli_id = ?) "
                     "OR (veli_ad = ? AND COALESCE(telefon, '') <> '' AND telefon = ?) ORDER BY tarih, id", [veli_id, v["ad"], v["cep"]]).fetchall() \
        if con.execute("SELECT 1 FROM sqlite_master WHERE name = 'gorusmeler'").fetchone() else []
    if gn:
        bl += [("h2", "Kayıt görüşmeleri"),
               ("t", [[B("Tarih"), B("Aday öğrenci / sınıf"), B("Veli, iletişim"), B("Okulu nereden duydu"), B("Not")]] +
                [[kb.tr_tarih(g["tarih"]), " / ".join(x for x in (g["ogrenci_ad"], g["sinif"]) if x), ", ".join(x for x in (g["veli_ad"], g["telefon"], g["eposta"]) if x),
                  g["kaynak"] or "–", g["notlar"] or "–"] for g in gn], [13, 20, 25, 14, 28])]
    import alacak_takip
    og = alacak_takip.veli_dokumu(con, kv.PROGRAM, veli_id)
    if og:
        bl += [("h2", "Ödeme görüşmeleri"), ("t", [[B("Tarih"), B("Görüşme yolu"), B("Sonuç"), B("Not")]] + [list(x) for x in og], [14, 16, 32, 38])]
    import yenileme_takip
    yd = yenileme_takip.ogrenci_dokumu(con, veli_id)
    if yd:
        bl += [("h2", "Kayıt yenileme durumu"), ("t", [[B("Öğrenci"), B("Dönem"), B("Durum"), B("Not")]] + [list(x) for x in yd], [26, 14, 28, 32])]
    er = erisimler(con, veli_id, limit=500)
    bl += [("h2", "Verilerinize erişim kayıtları"),
           ("p", f"Son {kv.erisim_saklama_yili(con)} yılda kayıtlarınızı açan program kullanıcıları (kullanıcı adı, tarih, işlem):", {})]
    if er:
        bl.append(("t", [[B("Tarih"), B("Kullanıcı"), B("İşlem")]] + [[kb.tr_tarih(e["zaman"]) + " " + e["zaman"][11:16], e["kullanici"] or "", e["tur"]]
                                                                     for e in er], [25, 25, 50]))
    else:
        bl.append(("p", "Kayıt yok.", {}))
    bl += [("h2", "Verilerin işlenme amacı ve aktarıldığı yerler"),
           ("p", "Amaç: kayıt sözleşmesinin kurulması ve ifası, ücret tahsilatı, yasal yükümlülükler (MEB, vergi mevzuatı). Fatura bilgileri "
                 "e-fatura entegratörüne, ödeme planı (seçildiyse) bankaya aktarılır. Ayrıntı ve hukuki dayanak: sözleşmedeki aydınlatma metni.", {}),
           ("imza", "Başvuru sahibi\nAdı-Soyadı:\nİmza:", "Veri sorumlusu adına\nAdı-Soyadı:\nİmza:")]
    return bl


def _roller(*izinler):
    r = set()
    for i in izinler:
        r |= kv.IZINLER.get(i, set())
    return ", ".join(kv.ROLLER[x] for x in kv.ROLLER if x in r)


def _sozlesme_notlari(con, ogrenci_id, veli_id=None):
    imza = {"veli": (("ad", "Veli adı"), ("meslek", "Mesleği"), ("cep", "Cep telefonu"), ("is_tel", "İş telefonu"), ("eposta", "E-posta"), ("ev_adres", "Ev adresi"),
                     ("is_adres", "İş adresi")), "ogrenci": (("ad", "Öğrenci adı"), ("adres", "Öğrenci adresi"))}
    alanlar = [("burs_oran", "Burs oranı"), ("ucretsiz_neden", "Ücretsiz okuma nedeni"), ("fiyat_notu", "Ücrete ilişkin açıklama"), ("onay_notu", "Onay notu"),
               ("red_neden", "Onaylanmama nedeni"), ("ayrilis_neden", "Ayrılış / iptal nedeni")]
    s = []
    for r in con.execute("SELECT * FROM sozlesmeler WHERE ogrenci_id = ? ORDER BY donem, id", [ogrenci_id]).fetchall():
        no = r["no"] or f"taslak #{r['id']}"
        s += [[no, ad, f"%{r[a]:g}".replace(".", ",") if a == "burs_oran" else ks.UCRETSIZ_NEDENLER.get(r[a], str(r[a])) if a == "ucretsiz_neden" else str(r[a])]
              for a, ad in alanlar if r[a]]
        d = json.loads(r["imza_dokum"]) if r["imza_dokum"] else {}
        yazi = [f"{ad}: {d[b][a]}" for b, al in imza.items() if d.get(b) and (b != "veli" or veli_id in (None, r["veli_id"])) for a, ad in al if d[b].get(a)]
        if yazi:
            s.append([no, "Sözleşmenin onaylandığı gündeki bilgiler", "\n".join(yazi)])
        for g in con.execute("SELECT neden, red_neden, zaman FROM sozlesme_degisiklik WHERE sozlesme_id = ? ORDER BY id", [r["id"]]):
            s += [[no, f"{ad} ({kb.tr_tarih((g['zaman'] or '')[:10])})", m] for ad, m in (("Değişiklik nedeni", g["neden"]), ("Değişikliğin onaylanmama nedeni", g["red_neden"])) if m]
        s += [[no, f"Senet notu ({kb.tr_tarih(t['vade'])})", t["senet_not"]]
              for t in con.execute("SELECT vade, senet_not FROM taksitler WHERE sozlesme_id = ? AND COALESCE(senet_not, '') <> '' ORDER BY sira", [r["id"]])]
    return s


def _servis_atamalari(con, ogrenci_id):
    if not con.execute("SELECT 1 FROM sqlite_master WHERE name = 'sv_atama'").fetchone():
        return []
    return con.execute("SELECT s.donem, g.ad AS guzergah, d.ad AS durak, a.yon, a.baslangic, a.bitis FROM sv_atama a JOIN sozlesmeler s ON s.id = a.sozlesme_id "
                       "JOIN sv_guzergah g ON g.id = a.guzergah_id LEFT JOIN sv_durak d ON d.id = a.durak_id WHERE s.ogrenci_id = ? "
                       "ORDER BY a.baslangic, a.yon DESC", [ogrenci_id]).fetchall()


def _yoklama_ozeti(con, ogrenci_id):
    if not con.execute("SELECT 1 FROM sqlite_master WHERE name = 'yk_yoklama'").fetchone():
        return []
    sonuc = {}
    for r in con.execute("SELECT y.tarih, y.durum, c.ad AS sinif FROM yk_yoklama y LEFT JOIN eg_siniflar c ON c.id = y.sinif_id "
                         "WHERE y.ogrenci_id = ? ORDER BY y.tarih", [ogrenci_id]):
        d = kv.donem_bugun(date.fromisoformat(r["tarih"]))
        o = sonuc.setdefault(d, {"donem": d, "sinif": r["sinif"] or "", "n": 0, "yok": 0, "gec": 0, "izinli": 0})
        o["n"] += 1
        if r["durum"] in ("yok", "gec", "izinli"):
            o[r["durum"]] += 1
    return [sonuc[d] for d in sorted(sonuc)]

def veri_envanteri(con):
    yil = kv.ayar(con, "saklama_yil") or ""
    saklama = f"ilişik kesildikten sonra {yil} yıl (Kayıt ayarları)" if yil else "belirlenmedi – hukukçu belirleyecek (imha kapalı)"
    return [
        {"kategori": "Kimlik", "veri": "Veli ve öğrenci adı soyadı, T.C. kimlik numarası", "kisi": "Veli / vasi, öğrenci",
         "amac": "Kayıt sözleşmesi, fatura, senet", "tablo": "veliler, ogrenciler", "erisen": _roller("gor"), "saklama": saklama},
        {"kategori": "İletişim", "veri": "Cep ve iş telefonu, e-posta, ev ve iş adresi", "kisi": "Veli / vasi, öğrenci (adres)",
         "amac": "Sözleşme tarafına ulaşma, tebligat, fatura", "tablo": "veliler, ogrenciler", "erisen": _roller("gor"), "saklama": saklama},
        {"kategori": "Mesleki", "veri": "Veli mesleği", "kisi": "Veli / vasi", "amac": "MEB sözleşme formu", "tablo": "veliler",
         "erisen": _roller("gor"), "saklama": saklama},
        {"kategori": "Finans", "veri": "Ücret, indirim, ödeme planı, tahsilat, senet, çek, cari bakiye; faturanın kesileceği unvan, vergi no, vergi dairesi ve "
         "adres; hareket, çek ve senet açıklamaları (serbest metin)", "kisi": "Veli / vasi",
         "amac": "Ücret tahsilatı, muhasebe", "tablo": "sozlesmeler, sozlesme_indirim, taksitler, hareketler, evraklar, cariler, veliler (fatura_*); hesap adında veli adı geçebilen kayıtlar: aktarimlar (Luca'ya, "
         "entegratöre, bankaya verilen dosyanın kopyası), aktarilan_fis, hareket_fis, acilis_fis_satirlari, cari_kod_eslemeleri",
         "erisen": _roller("tutar_gor", "tahsilat_yaz"), "saklama": "öneri: mali kayıt 10 yıl (anonimleştirmede silinmez) – hukukçu belirleyecek"},
        {"kategori": "Finans (burs ve ücretsiz okuma)", "veri": "Burs oranı ve uygulanışı; ücretsiz okuma nedeni (şehit / gazi yakını, korunan çocuk gibi – hassas "
         "olabilir, hukukçu teyidi gerekir)", "kisi": "Öğrenci", "amac": "Sözleşme ücretinin hesabı ve MEB sözleşme formu",
         "tablo": "sozlesmeler (burs_*, ucretsiz_neden)", "erisen": _roller("gor") + " (ücretsiz okuma nedenini yalnız Muhasebe, Yönetici ve sözleşmeyi düzenleyen görür)", "saklama": "öneri: mali kayıt 10 yıl (anonimleştirmede silinmez) – hukukçu teyidi gerekir"},
        {"kategori": "Hukuki işlem (sözleşme notları)", "veri": "Ücret açıklaması, onay notu, onaylanmama, ayrılış ve değişiklik nedeni; değişiklikten önceki ve sonraki "
         "sözleşme içeriği (serbest metin; sağlık ve özel nitelikli bilgi yazılmaz)", "kisi": "Veli / vasi, öğrenci", "amac": "Sözleşme değişikliğinin ve onayın dayanağı",
         "tablo": "sozlesmeler, sozlesme_degisiklik", "erisen": _roller("gor"),
         "saklama": saklama + "; sözleşmedeki notlar anonimleştirmede silinir, değişiklik kaydı silinmez – hukukçu teyidi gerekir"},
        {"kategori": "Finans (ödeme görüşmesi)", "veri": "Geciken taksit için yapılan görüşmenin tarihi, yolu, sonucu, söz verilen gün ve tutar, kısa not "
         "(sağlık ve özel nitelikli bilgi yazılmaz)", "kisi": "Veli / vasi", "amac": "Geciken alacağın takibi",
         "tablo": "at_gorusmeler, at_gorusme_sozlesme", "erisen": _roller("alacak_takip"), "saklama": saklama + "; anonimleştirmede not silinir"},
        {"kategori": "Müşteri işlem (kayıt yenileme)", "veri": "Öğrencinin gelecek dönem durumu (kararsız, ayrılacak, görüşülmedi), nedeni, kısa not "
         "(sağlık ve özel nitelikli bilgi yazılmaz)", "kisi": "Öğrenci, veli / vasi", "amac": "Kayıt yenileme takibi", "tablo": "yt_durum",
         "erisen": _roller("gor"), "saklama": saklama + "; anonimleştirmede not silinir"},
        {"kategori": "Hukuki işlem (sözleşmenin imza günü bilgileri)", "veri": "Sözleşmenin onaylandığı gündeki veli ve öğrenci adı, adresi, telefonu, e-postası ve mesleği "
         "(kimlik numarası yazılmaz); okul adı, açık rıza amaçları ve başvuru adresleri", "kisi": "Veli / vasi, öğrenci",
         "amac": "Yeniden basılan sözleşmenin imzalanan hâliyle aynı çıkması", "tablo": "sozlesmeler (imza_dokum)", "erisen": _roller("gor"), "saklama": saklama},
        {"kategori": "Hukuki işlem", "veri": "Sözleşme, imzalı sözleşme ve senet taraması, kimlik belgesi; imzalı kitap satışı veli onay "
                     "formunun taraması (st_kitap_onay)", "kisi": "Veli / vasi, öğrenci",
         "amac": "Sözleşmenin ispatı", "tablo": "belgeler (veri\\belgeler klasörü), st_kitap_onay", "erisen": _roller("gor"), "saklama": saklama},
        {"kategori": "Açık rıza kayıtları", "veri": "Amaç başına rıza verildi / verilmedi, tarih, geri alma",
         "kisi": "Veli / vasi (öğrenci adına)", "amac": "Rızanın ispatı", "tablo": "rizalar", "erisen": _roller("gor"),
         "saklama": saklama + "; veli anonimleştirilince silinir"},
        {"kategori": "Görüşme (aday)", "veri": "Aday öğrenci ve veli adı, telefon, e-posta, görüşme notu", "kisi": "Aday veli, aday öğrenci",
         "amac": "Kayıt görüşmesinin takibi", "tablo": "gorusmeler", "erisen": _roller("kayit_yaz"), "saklama": saklama},
        {"kategori": "Bordro (muhtasar beyannamesi)", "veri": "Çalışanın kısaltılmış adı, ücreti ve ikramiyesi, meslek kodu, giriş ve çıkış tarihi, çıkış nedeni, "
         "eksik gün ve nedeni, kanun numarası, gelir vergisi matrahı ve kesintileri, çalıştığı şube. Kimlik numarası tutulmaz. Eksik gün nedeni (istirahat) ve "
         "kanun numarası (engelli teşviki) sağlık verisi sayılabilir – hukukçu teyidi gerekir", "kisi": "Çalışan",
         "amac": "Personel gideri analizi, bütçe ve nakit akışı", "tablo": "muhtasar_calisan, kisi_sube, personel_ek (fatura analizi verisi)", "erisen": _roller("analiz"),
         "saklama": "öneri: mali kayıt 10 yıl – hukukçu teyidi gerekir; imha işlemi bu bölümü kapsamaz"},
        {"kategori": "Satıcı ve diğer cari kartları", "veri": "Firma unvanı, vergi numarası (şahıs firmasında ad ve T.C. kimlik numarası), vergi dairesi, adres, telefon, "
         "e-posta, yetkilinin adı, IBAN; alış faturası, gider belgesi ve irsaliyedeki satıcı bilgisi; alış faturasının satır metinleri",
         "kisi": "Şahıs işletmesi sahibi, firma yetkilisi", "amac": "Alış faturasının ve ödemenin kaydı",
         "tablo": "cariler, gider_belgeleri, ym_irsaliyeler, ym_porsiyon_belge, sv_guzergah (servis firması), st_esleme, ym_esleme, ym_porsiyon_esleme; fatura analizi verisi: saticilar, "
         "faturalar, satirlar, sube_firmalari", "erisen": _roller("on_muhasebe_gor", "analiz"), "saklama": "öneri: mali kayıt 10 yıl – hukukçu teyidi gerekir"},
        {"kategori": "Satın alma talebi", "veri": "Talebi isteyen kişinin adı, ne istediği, karar ve sipariş notu, onaylayan", "kisi": "Çalışan",
         "amac": "Satın alma onayı", "tablo": "sa_talepler", "erisen": _roller("satinalma_talep"), "saklama": "öneri: mali kayıt 10 yıl – hukukçu teyidi gerekir"},
        {"kategori": "Teslim imzası", "veri": "Ürünü teslim alanın adı ve ekrana attığı imzanın görüntüsü", "kisi": "Veli, öğrenci ya da teslim alan kişi",
         "amac": "Teslimin ispatı", "tablo": "st_teslim_imza", "erisen": _roller("satis_teslim"), "saklama": saklama + "; anonimleştirmede silinir"},
        {"kategori": "Finans (çalışan masrafı)", "veri": "Çalışanın kısaltılmış adı (“Örn.. Kiş..”), IBAN'ı, avans ve masraf tutarları; "
         "gider belgesi görüntüsü (karartılmamış; alıcıda TC kimlik no ve ad bulunabilir)", "kisi": "Çalışan",
         "amac": "İş avansı ve masraf takibi, gider belgesinin ispatı", "tablo": "cariler (personel), hareketler, gider_belgeleri, gider_belge_kalemleri, gider_belge_fis, gider_belge_gorsel (belgenin görüntüsü – çalışan adına belgede adı ve kimlik numarası görünebilir; saklama süresi dolunca imhada silinir)",
         "erisen": _roller("on_muhasebe_gor"), "saklama": "öneri: mali kayıt 10 yıl – hukukçu belirleyecek"},
        {"kategori": "Yemekhane (irsaliye fotoğrafı)", "veri": "Kâğıt irsaliyenin / teslim fişinin fotoğrafı (teslim edenin ya da şoförün adı ve imzası görünebilir)",
         "kisi": "Tedarikçi çalışanı", "amac": "Mal kabulün ispatı, e-İrsaliye ve fatura ile karşılaştırma",
         "tablo": "ym_irsaliye_gorsel, ym_porsiyon_gorsel (saklama süresi dolunca imhada silinir; belge ve stok kayıtları kalır)",
         "erisen": _roller("yemekhane_gor"), "saklama": "öneri: mali kayıt 10 yıl – hukukçu belirleyecek"},
        {"kategori": "Eğitim (öğretmen)", "veri": "Öğretmenin adı soyadı, branşı, görevi, anlaşma saatleri, giriş / çıkış tarihi, ders programı, "
         "cinsiyeti (nöbet çizelgesi için, isteğe bağlı), nöbetleri, ücret saati geçmişi, kesinleşen puantajı, yokluk TÜRÜ (izinli, görevli …; teşhis ve açıklama tutulmaz – “raporlu” türü aşağıda sağlık verisi olarak ayrıca yer alır), "
         "ikame ve puantaj saatleri; ek ders saat ücreti",
         "kisi": "Öğretmen / çalışan", "amac": "Ders programı, ikame görevlendirmesi, puantaj ve ek ders hesabı",
         "tablo": "eg_ogretmenler, eg_atamalar, eg_kartlar, eg_yokluk, eg_ikame, eg_ek_saat, eg_nobet, eg_nobet_islem, eg_maas_gecmis, eg_puantaj_kesin, eg_puantaj_kesin_eski", "erisen": _roller("egitim_gor") + " (ücret: " + _roller("egitim_ucret") + ")",
         "saklama": "öneri: ücret hesabının dayanağı 10 yıl; ayrılan öğretmenin adı Eğitim › Tanımlar'dan silinir – hukukçu belirleyecek"},
        {"kategori": "Sağlık (özel nitelikli – KVKK md. 6)", "veri": "Öğretmenin “raporlu” yokluk kaydı (tarih aralığı ve puantajdaki R kodu); "
         "teşhis, rapor içeriği ve rapor belgesi tutulmaz. Kişinin raporlu olduğu bilgisi tek başına sağlık verisidir. İmzaya dolaşan "
         "puantajda tür gizlenir (yalnız “Y – yok”)",
         "kisi": "Öğretmen / çalışan", "amac": "Puantaj, ücret ve ek ders hesabı, ikame görevlendirmesi (öneri dayanak: md. 6/3-f – istihdam ve "
         "sosyal güvenlik yükümlülükleri; hukukçu teyit edecek)",
         "tablo": "eg_yokluk (tur = raporlu), eg_puantaj_kesin, eg_puantaj_kesin_eski", "erisen": _roller("egitim_gor"),
         "saklama": "öneri: ücret hesabının dayanağı 10 yıl – hukukçu belirleyecek; özel nitelikli veri için ek tedbirler (Kurul kararı 2018/10) uygulanır"},
        {"kategori": "Demirbaş zimmeti", "veri": "Zimmet verilen kişinin adı (program kullanıcısı / öğretmen: tam ad; personel carisi: kısaltılmış "
         "ad; listede olmayan kişi: elle yazılan ad), demirbaş, adet, bulunduğu yer, teslim / iade / devir tarihi ve notu. Tutanakta düzeltilen tam "
         "ad kaydedilmez", "kisi": "Çalışan", "amac": "Demirbaşın kimde olduğunun ve teslimin ispatı", "tablo": "zm_zimmet",
         "erisen": _roller("analiz"), "saklama": "öneri: çalışanın ayrılışından sonra hukukçunun belirleyeceği süre; kişi dökümü ve "
         "anonimleştirme Sabit kıymet › Zimmet › Personele göre"},
        {"kategori": "Sözleşme ve kira takvimi", "veri": "Kurumun taraf olduğu sözleşmelerin karşı tarafı (ekran gerçek kişinin adı yerine “mal sahibi” gibi "
         "niteliğinin yazılmasını ister; yazılmışsa ad bulunabilir), bedeli, tarihleri ve artış notu. Kimlik numarası, adres ve iletişim bilgisi alanı "
         "yoktur; yazılan 11 haneli kimlik numarası gizlenir", "kisi": "Mal sahibi / hizmet veren (gerçek kişiyse)",
         "amac": "Sözleşme bitiş ve artış tarihlerinin takibi", "tablo": "kurum_sozlesmeleri (fatura analizi verisi)", "erisen": _roller("analiz"),
         "saklama": "süre belirlenmedi – hukukçu belirleyecek; ad, takvimde “Düzelt” ile niteliğe çevrilir"},
        {"kategori": "Firma kuralı (sabit kıymet)", "veri": "Satıcının vergi numarası (şahıs firmasında T.C. kimlik numarasıdır) ve ürün adı: “bu firmanın bu "
         "ürünü sabit kıymet değildir” kararı", "kisi": "Şahıs işletmesi sahibi satıcı", "amac": "Alış faturasının muhasebe sınıflandırması",
         "tablo": "sabit_firma_kural (fatura analizi verisi)", "erisen": _roller("analiz"),
         "saklama": "öneri: dayandığı faturayla birlikte 10 yıl – hukukçu belirleyecek; kural Sabit kıymet sayfasından kaldırılabilir"},
        {"kategori": "Eğitim (öğrenci yoklaması)", "veri": "Öğrencinin okul içi yoklaması: tarih, ders saati, var / yok / geç / izinli; "
         "yoklama sınıfı (5-A gibi). Neden ve açıklama tutulmaz; veliye bildirim gönderilmez (resmî devamsızlık e-Okul'dadır)",
         "kisi": "Öğrenci", "amac": "Okul içi devam takibi", "tablo": "yk_yoklama, yk_sinif_ogrenci", "erisen": _roller("egitim_gor"),
         "saklama": saklama + "; anonimleştirmede silinir"},
        {"kategori": "Servis listesi", "veri": "Öğrencinin servis güzergâhı, durak / semt adı, yönü (sabah / akşam), başlangıç ve bitiş günü. Açık adres, "
         "sürücü bilgisi ve plaka alanı yoktur; veli telefonu yalnız yetkili kişi isterse yolcu listesine basılır (ayrıca saklanmaz, erişim kaydına yazılır)",
         "kisi": "Öğrenci", "amac": "Servis yolcu listesi ve doluluk takibi", "tablo": "sv_atama, sv_durak", "erisen": _roller("egitim_gor"),
         "saklama": saklama + "; anonimleştirmede silinir"},
        {"kategori": "Ürün satışı", "veri": "Öğrenciye teslim edilen ürünler, tutar, ödeme durumu (velinin cari hesabında); öğrenci dışı satışta alıcı adı tutulmaz",
         "kisi": "Öğrenci, veli", "amac": "Ürün teslimi, tahsilat ve fatura", "tablo": "st_satislar, st_satis_kalem, hareketler",
         "erisen": _roller("satis_teslim") + " (teslim), " + _roller("tahsilat_yaz") + " (tahsilat)", "saklama": "öneri: mali kayıt 10 yıl – hukukçu belirleyecek"},
        {"kategori": "KVKK başvurusu ve imha", "veri": "Başvurunun tarihi, türü, hangi veliye ait olduğu; imha tutanağında silinen kayıtların numaraları (ad yoktur)",
         "kisi": "Veli / vasi", "amac": "Başvurunun süresinde yanıtlanması, imhanın ispatı", "tablo": "kvkk_basvurular, imha_tutanaklari", "erisen": _roller("yonetim"),
         "saklama": "süre belirlenmedi – hukukçu teyidi gerekir"},
        {"kategori": "Yardım soruları", "veri": "Yardım kutusuna yazılan soru (serbest metin) ve soranın rolü; ad yazılmaz", "kisi": "Çalışan (program kullanıcısı)",
         "amac": "Yardım metninin iyileştirilmesi", "tablo": "yardim_sorular", "erisen": _roller("yonetim"), "saklama": "süre belirlenmedi – hukukçu teyidi gerekir"},
        {"kategori": "İşlem güvenliği", "veri": "Program kullanıcı adı (her kayıtta işlemi yapan olarak), giriş denemesi (bilgisayarın ağ adresi), işlem günlüğü, erişim kaydı",
         "kisi": "Çalışan (program kullanıcısı)", "amac": "Bilgi güvenliği, denetim izi", "tablo": "kullanicilar, giris_denemeleri, gunluk, erisim, islem_gunlugu (fatura analizi verisi)",
         "erisen": _roller("yonetim"), "saklama": f"erişim kaydı {kv.erisim_saklama_yili(con)} yıl; giriş denemesi 30 gün; işlem günlüğü: süre belirlenmedi – hukukçu belirleyecek"},
    ]


def veri_envanteri_bloklari(con):
    B = lambda m: {"m": m, "b": True}
    satir = [[B("Kategori"), B("Veriler"), B("İlgili kişi"), B("Amaç"), B("Erişen roller"), B("Saklama")]]
    for r in veri_envanteri(con):
        satir.append([r["kategori"], r["veri"], r["kisi"], r["amac"], r["erisen"], r["saklama"]])
    sirket = con.execute("SELECT ad, id FROM sirketler ORDER BY id LIMIT 1").fetchone()
    return kb._belge_basligi("KİŞİSEL VERİ ENVANTERİ (PROGRAM)", None, sirket["id"] if sirket else None, sirket["ad"] if sirket else "") + [
        ("p", f"Hazırlanma tarihi: {kb.tr_tarih(date.today().isoformat())}. Bu döküm, Okulist programının tuttuğu kişisel veri "
              "kategorilerini programın yapısından çıkarır; VERBİS kaydı ve kurumun envanter çalışmasına girdi olarak kullanılır. "
              "Hukuki dayanak ve nihai saklama süreleri hukukçu tarafından belirlenir.", {}),
        ("t", satir, [13, 25, 14, 18, 15, 15], {"bolunur": True}),
        ("p", "Teknik tedbirler: veri diski BitLocker ile şifreli olmadan veri girişi kapalıdır; ağ bağlantısı HTTPS ile şifrelidir; kişiye özel "
              "kullanıcı hesabı ve rol bazlı yetki; hareketsizlikte oturum kilidi; zincirli (değiştirilemez) işlem günlüğü; erişim kaydı; "
              "günlük yedek. Fatura analizi bölümünde öğrenci, veli ve personel kimlik numarası tutulmaz; "
              "çalışanın kısaltılmış adı ve bordro bilgisi tutulur (Bordro satırı).", {})]
