# Tüm hakları Dijital Eğitim'e aittir.
from datetime import date

import kayit_vt as kv

KISI_TURLERI = {"kullanici": "Program kullanıcısı", "ogretmen": "Öğretmen", "personel": "Personel (cari)", "elle": "Elle yazılan",
                "anonim": "Anonimleştirildi"}
ANONIM = "[anonimleştirildi]"


class Hata(ValueError):
    pass


def _ad(k):
    return (k or {}).get("ad") or ""


def fatura_anahtari(uuid, sira):
    return f"f:{uuid}:{int(sira)}"


def kisiler(con):
    sonuc = []
    for r in con.execute("SELECT ad, tam_ad FROM kullanicilar WHERE aktif = 1 ORDER BY tam_ad"):
        sonuc.append({"tur": "kullanici", "ref": r["ad"], "ad": r["tam_ad"] or r["ad"]})
    for r in con.execute("SELECT id, ad, brans FROM eg_ogretmenler WHERE aktif = 1 ORDER BY ad"):
        sonuc.append({"tur": "ogretmen", "ref": str(r["id"]), "ad": r["ad"]})
    for r in con.execute("SELECT id, ad FROM cariler WHERE tur = 'personel' AND aktif = 1 ORDER BY ad"):
        sonuc.append({"tur": "personel", "ref": str(r["id"]), "ad": r["ad"]})
    for k in sonuc:
        k["etiket"] = f"{k['ad']} ({KISI_TURLERI[k['tur']].lower()})"
    return sonuc


def gider_kiymetleri(con):
    sonuc = []
    return sonuc


def _elle_anahtar(ad):
    return " ".join(str(ad or "").split()).casefold()


def _kisi_bul(con, tur, ref):
    if tur == "elle":
        ad = " ".join(str(ref or "").split())
        if len(ad) < 3 or len(ad) > 80 or any(ch.isdigit() for ch in ad):
            raise Hata("Kişinin adını soyadını yazın (3–80 harf, rakam olmadan).")
        return {"tur": "elle", "ref": _elle_anahtar(ad), "ad": ad}
    if tur not in KISI_TURLERI or tur == "anonim":
        raise Hata("Zimmet verilecek kişiyi listeden seçin.")
    k = next((x for x in kisiler(con) if x["tur"] == tur and x["ref"] == str(ref)), None)
    if not k:
        raise Hata("Kişi bulunamadı ya da etkin değil.")
    return k


def etkin(con, kiymet=None, kisi=None):
    q, p = "SELECT * FROM zm_zimmet WHERE bitis IS NULL", []
    if kiymet:
        q += " AND kiymet = ?"; p.append(kiymet)
    if kisi:
        q += " AND kisi_tur = ? AND kisi_ref = ?"; p += [kisi[0], str(kisi[1])]
    return [dict(r) for r in con.execute(q + " ORDER BY teslim, id", p)]


def gecmis(con, kiymet=None):
    q, p = "SELECT * FROM zm_zimmet", []
    if kiymet:
        q += " WHERE kiymet = ?"; p.append(kiymet)
    return [dict(r) for r in con.execute(q + " ORDER BY id DESC", p)]


def _tarih(t):
    t = (t or date.today().isoformat())[:10]
    try:
        date.fromisoformat(t)
    except ValueError:
        raise Hata("Tarih geçersiz.") from None
    if t > date.today().isoformat():
        raise Hata("İleri tarihli zimmet yazılamaz.")
    return t


def zimmetle(con, kullanici, kiymet, kiymet_adi, kisi_tur, kisi_ref, yer="", teslim=None, adet=1, toplam_adet=None, aciklama=""):
    kv.izin_iste(kullanici, "analiz_yaz")
    if not kiymet or not str(kiymet).startswith(("f:", "g:")):
        raise Hata("Zimmetlenecek kıymeti seçin.")
    k = _kisi_bul(con, kisi_tur, kisi_ref)
    adet = int(adet or 0)
    if adet < 1:
        raise Hata("Adet en az 1 olmalı.")
    if toplam_adet:
        kullanilan = sum(z["adet"] for z in etkin(con, kiymet))
        if kullanilan + adet > int(toplam_adet):
            raise Hata(f"Bu kalemden {int(toplam_adet)} adet var; {kullanilan} adedi zaten zimmetli. En çok {int(toplam_adet) - kullanilan} adet "
                       "zimmetlenebilir.")
    teslim = _tarih(teslim)
    cur = con.execute("INSERT INTO zm_zimmet (kiymet, kiymet_adi, kisi_tur, kisi_ref, kisi_ad, yer, adet, teslim, aciklama, kullanici, zaman) "
                      "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                      [kiymet, (kiymet_adi or "")[:200], k["tur"], k["ref"], k["ad"], (yer or "").strip()[:120] or None, adet, teslim,
                       (aciklama or "").strip()[:300] or None, _ad(kullanici), kv.simdi()])
    zid = cur.lastrowid
    kv.gunluk(con, _ad(kullanici), "zimmet verildi", f"zimmet #{zid}", None, kiymet)
    return zid


def _kapat(con, kullanici, zid, tarih, neden, not_):
    r = con.execute("SELECT * FROM zm_zimmet WHERE id = ?", [zid]).fetchone()
    if not r:
        raise Hata("Zimmet bulunamadı.")
    if r["bitis"]:
        raise kv.Catisma("Bu zimmet zaten kapatılmış (sayfayı yenileyin).")
    tarih = _tarih(tarih)
    if tarih < r["teslim"]:
        raise Hata("İade / devir tarihi teslim tarihinden önce olamaz.")
    cur = con.execute("UPDATE zm_zimmet SET bitis = ?, bitis_neden = ?, bitis_not = ?, bitis_kullanici = ? WHERE id = ? AND bitis IS NULL",
                      [tarih, neden, (not_ or "").strip()[:300] or None, _ad(kullanici), zid])
    if cur.rowcount != 1:
        raise kv.Catisma("Zimmet bu arada başka bir kullanıcı tarafından değiştirildi; sayfayı yenileyin.")
    return r


def iade_al(con, kullanici, zid, tarih=None, not_=""):
    kv.izin_iste(kullanici, "analiz_yaz")
    _kapat(con, kullanici, zid, tarih, "iade", not_)
    kv.gunluk(con, _ad(kullanici), "zimmet iadesi", f"zimmet #{zid}")


def devret(con, kullanici, zid, kisi_tur, kisi_ref, yer=None, tarih=None, not_=""):
    kv.izin_iste(kullanici, "analiz_yaz")
    r = _kapat(con, kullanici, zid, tarih, "devir", not_)
    if (r["kisi_tur"], r["kisi_ref"]) == (kisi_tur, _elle_anahtar(kisi_ref) if kisi_tur == "elle" else str(kisi_ref)):
        raise Hata("Devir için başka bir kişi seçin.")
    yeni = zimmetle(con, kullanici, r["kiymet"], r["kiymet_adi"], kisi_tur, kisi_ref, r["yer"] if yer is None else yer,
                    tarih or date.today().isoformat(), r["adet"], aciklama=f"zimmet #{zid}'den devir")
    con.execute("UPDATE zm_zimmet SET onceki_id = ? WHERE id = ?", [zid, yeni])
    kv.gunluk(con, _ad(kullanici), "zimmet devri", f"zimmet #{zid}", None, f"zimmet #{yeni}")
    return yeni


def tutanak_bloklari(con, zimmetler, sirket_id=None, tarih=None, kisi_adi=None):
    import kayit_belge as kb
    if not zimmetler:
        raise Hata("Tutanak için en az bir zimmet seçin.")
    kisi = " ".join(str(kisi_adi or "").split()) or zimmetler[0]["kisi_ad"]
    sirket = con.execute("SELECT ad FROM sirketler WHERE id = ?", [sirket_id]).fetchone() if sirket_id else \
        con.execute("SELECT ad FROM sirketler WHERE aktif = 1 ORDER BY id LIMIT 1").fetchone()
    B = lambda m: {"m": m, "b": True}
    bl = kb._belge_basligi("DEMİRBAŞ ZİMMET / TESLİM TUTANAĞI", None, sirket_id, sirket["ad"] if sirket else None)
    bl.append(("p", f"Aşağıda dökümü yazılı demirbaş, sağlam ve çalışır durumda {kisi} adlı çalışana teslim edilmiştir. Teslim alan, demirbaşı "
                    "özenle kullanmayı, görev yerinden izinsiz çıkarmamayı ve görev değişikliğinde ya da ayrılışta eksiksiz iade etmeyi kabul eder.", {}))
    satirlar = [[B("Sıra"), B("Demirbaş"), B("Adet"), B("Bulunduğu yer"), B("Teslim tarihi")]]
    for i, z in enumerate(zimmetler, 1):
        satirlar.append([str(i), z["kiymet_adi"] or "", str(z["adet"]), z["yer"] or "", kb.tr_tarih(z["teslim"])])
    bl.append(("t", satirlar, [8, 46, 10, 20, 16]))
    bl.append(("p", f"Tutanak tarihi: {kb.tr_tarih(tarih or date.today().isoformat())}", {}))
    bl.append(("imza", "Teslim Eden\nAdı-Soyadı:\nİmza:", f"Teslim Alan\nAdı-Soyadı: {kisi}\nİmza:"))
    return bl


def kisinin_zimmetleri(con, kisi_tur, kisi_ref):
    return [dict(r) for r in con.execute("SELECT * FROM zm_zimmet WHERE kisi_tur = ? AND kisi_ref = ? ORDER BY teslim, id",
                                         [kisi_tur, str(kisi_ref)])]


def kisiler_kayitli(con):
    return {(r["kisi_tur"], r["kisi_ref"]): r["kisi_ad"] for r in
            con.execute("SELECT kisi_tur, kisi_ref, kisi_ad FROM zm_zimmet WHERE kisi_tur <> 'anonim' ORDER BY id")}


def kisi_dokumu_bloklari(con, kullanici, kisi_tur, kisi_ref):
    import kayit_belge as kb
    kv.izin_iste(kullanici, "kvkk_yaz")
    zl = kisinin_zimmetleri(con, kisi_tur, kisi_ref)
    if not zl:
        raise Hata("Bu kişinin zimmet kaydı yok.")
    B = lambda m: {"m": m, "b": True}
    neden = {"iade": "İade", "devir": "Devir"}
    bl = kb._belge_basligi("KİŞİSEL VERİ DÖKÜMÜ – DEMİRBAŞ ZİMMET KAYITLARI", None, None, None)
    bl.append(("p", f"{kb.tr_tarih(date.today().isoformat())} tarihinde, 6698 sayılı Kanun'un 11. maddesi kapsamındaki başvuru üzerine "
                    f"{zl[0]['kisi_ad']} adına tutulan zimmet kayıtlarının dökümüdür (ad, demirbaş, yer, teslim / iade / devir tarihleri).", {}))
    satirlar = [[B("Demirbaş"), B("Adet"), B("Bulunduğu yer"), B("Teslim"), B("Bitiş"), B("Durum")]]
    for z in zl:
        satirlar.append([z["kiymet_adi"] or "", str(z["adet"]), z["yer"] or "", kb.tr_tarih(z["teslim"]), kb.tr_tarih(z["bitis"] or ""),
                         neden.get(z["bitis_neden"], "Sürüyor")])
    bl.append(("t", satirlar, [34, 8, 22, 12, 12, 12]))
    bl.append(("imza", "Başvuru sahibi\nAdı-Soyadı:\nİmza:", "Veri sorumlusu adına\nAdı-Soyadı:\nİmza:"))
    return bl


def kisi_anonimlestir(con, kullanici, kisi_tur, kisi_ref):
    kv.izin_iste(kullanici, "kvkk_yaz")
    zl = kisinin_zimmetleri(con, kisi_tur, kisi_ref)
    if not zl:
        raise Hata("Bu kişinin zimmet kaydı yok.")
    if any(z["bitis"] is None for z in zl):
        raise Hata("Kişide süren zimmet var; önce iade alın ya da devredin.")
    ref = f"#{zl[0]['id']}"
    cur = con.execute("UPDATE zm_zimmet SET kisi_tur = 'anonim', kisi_ref = ?, kisi_ad = ?, bitis_not = NULL "
                      "WHERE kisi_tur = ? AND kisi_ref = ?", [ref, f"{ANONIM} Kişi {ref}", kisi_tur, str(kisi_ref)])
    kv.gunluk(con, _ad(kullanici), "zimmet kişisi anonimleştirildi", f"zimmet kişisi {ref}", None, str(cur.rowcount))
    return cur.rowcount
