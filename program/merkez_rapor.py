"""Şube raporu (karar 01.12.2026, V.1.0; ad 13.12 / 15.12.2026: “Merkez” sözü ekranlardan kalktı).

Şube, mali durumunun ÖZETİNİ tek, küçük, şifreli bir dosya olarak gönderir; Şubeler panelini kullanan yönetici aynı programın
“Şubeler paneli”nde dosyayı açar ve şubeleri yan yana görür. Amaç denetim değil genel bilgi:
  * fatura içeriği, firma adı, öğrenci / veli / personel adı, taksit ayrıntısı DOSYAYA GİRMEZ – yalnız toplamlar ve sayılar;
  * gider: analiz birimi (kurum / şube) × gider grubu × ay toplamı (TL, tam sayı) ve aylık fatura adedi (son 24 ay);
  * kurum sayıları (sınıf, öğrenci, öğretmen, personel, alan), bütçe planı – gerçekleşen özeti;
  * kayıt: öğrenci sayısı, sözleşme / tahsil / kalan / gecikmiş toplamı, şube ve sınıf tablosu, bakiyesi biten öğrenci sayısı ve
    kalan öğrencilerin ödenen orana göre dilimleri; nakit durumu (kasa, banka, POS, çek, tedarikçi borcu) ve 12 aylık tahmin;
  * personel: son beyanname ayında göreve göre kişi sayısı, ortalama brüt ücret ve ortalama işveren maliyeti (tam ay çalışanlar).

Şifre (15.12.2026:): şubenin KURULUM NUMARASI (modul.kurulum_no, Ayarlar › Okulist modülleri). Şube numarasını panel
kullanıcısına bir kez bildirir; panelde şube adı + numarayla eklenir. Numara gizli değildir (rapor yalnız toplamlar
içerir); sunucu bilgisayar değişince numara değişir, paneldeki kayıt güncellenir. Dosya, numaradan aynı yöntemle (scrypt + HMAC)
türetilen anahtarla şifrelenir; kimlik ve anahtar türetmesi koddan ayrı bir önekle yapılır.
Önceki yol (geçiş için korunur): panel her kuruma bir KOD verirdi (16 harf/rakam, ör. “K7QM-2XPA-9RTD-H4WE”). Dosya bu kodla şifrelenir; merkez kodu
kendisine bir kez tanımlar, gelen dosya o kodla kendiliğinden açılır. Yöntem yalnız Python'un standart kitaplığıyla (ek bileşen yok):
  anahtar = scrypt(kod, rastgele tuz) → 32 bayt şifreleme + 32 bayt doğrulama anahtarı; içerik lzma ile sıkıştırılır, HMAC-SHA256
  sayaç kipi anahtar akışıyla şifrelenir, sonuna HMAC-SHA256 doğrulama etiketi eklenir (şifrele-sonra-doğrula). Kod yanlışsa ya da dosya
  bozulmuş / değiştirilmişse açılmaz. Dosyanın açık başlığında yalnız kodun tek yönlü kimliği durur (hangi kodla açılacağını bulmak için).
"""
import hashlib
import hmac
import json
import lzma
import secrets
from datetime import date, datetime

import pandas as pd

import bolumler
import veritabani as vt

BICIM = b"MABR"                  # dosya imzası
SURUM = 1
UZANTI = ".mrkz"
KOD_HARFLERI = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"     # karışan harfler (0/O, 1/I) yok
KOD_UZUNLUGU = 16
KIMLIK_BAYT = 6
TUZ_BAYT = 16
ETIKET_BAYT = 32
EN_BUYUK_DOSYA = 5 * 1024 * 1024
EN_BUYUK_ACIK = 50 * 1024 * 1024
GIDER_AY_SAYISI = 24

AYAR_KOD = "merkez_kodu"                   # şube tarafı: eski yol – panelin verdiği kod (15.12.2026: yeni rapor numarayla gider)
AYAR_SON = "merkez_son_rapor"              # kurum tarafı: son rapor üretim zamanı
AYAR_KURUMLAR = "merkez_kurumlari"         # panel tarafı: [{"ad", "numara"?, "kod"?}] (kod: eski kayıt)
AYAR_RAPOR = "merkez_raporu|"              # merkez tarafı: + kod kimliği → son gelen raporun içeriği (JSON)


class Hata(ValueError):
    pass


# ================================================================== kod
def kod_uret():
    """Yeni kurum kodu: “XXXX-XXXX-XXXX-XXXX” (32 harfli alfabeden 16 harf ≈ 80 bit)."""
    return kod_duzelt("".join(secrets.choice(KOD_HARFLERI) for _ in range(KOD_UZUNLUGU)))


def kod_duzelt(kod):
    """Kodu “XXXX-XXXX-XXXX-XXXX” biçimine getirir; geçersizse Hata. Boşluk, tire, küçük harf fark etmez."""
    ham = str(kod or "").translate(str.maketrans("ıiİ", "III")).upper()
    k = "".join(c for c in ham if not c.isspace() and c not in "-_.")
    if len(k) != KOD_UZUNLUGU or any(c not in KOD_HARFLERI for c in k):
        raise Hata(f"Kod {KOD_UZUNLUGU} harf / rakamdan oluşur (ör. K7QM-2XPA-9RTD-H4WE); 0, 1, O ve I harfleri kullanılmaz. "
                   "Size verilen kodu olduğu gibi yazın.")
    return "-".join(k[i:i + 4] for i in range(0, KOD_UZUNLUGU, 4))


def kimlik(kod):
    """Kodun tek yönlü kimliği (12 onaltılık hane): dosyanın açık başlığında durur; koddan geri çıkarılamaz."""
    return hashlib.sha256(b"mab-merkez-kimlik|" + kod_duzelt(kod).encode()).hexdigest()[:KIMLIK_BAYT * 2]


def numara_duzelt(numara):
    """Kurulum numarasını “XXXX-XXXX-XXXX-XXXX” biçimine getirir; geçersizse Hata."""
    import modul
    n = modul.kurulum_no_duzelt(numara)
    if not n:
        raise Hata("Kurulum numarası 16 harf / rakamdan oluşur (ör. ABCD-EFGH-2345-JKLM); şubenin Şube raporu sayfasında yazan "
                   "numarayı olduğu gibi yazın.")
    return n


def numara_kimligi(numara):
    """Kurulum numarasının tek yönlü kimliği (dosyanın açık başlığında; kod kimliğinden ayrı önekle)."""
    return hashlib.sha256(b"mab-sube-kurulum|" + numara_duzelt(numara).encode()).hexdigest()[:KIMLIK_BAYT * 2]


def _sir(kod=None, numara=None):
    """(anahtar türetme baytları, kimlik): numara verilirse numara, yoksa kod."""
    if numara:
        n = numara_duzelt(numara)
        return b"okulist-sube-kurulum|" + n.encode(), numara_kimligi(n)
    k = kod_duzelt(kod)
    return k.encode(), kimlik(k)


# ============================================================ şifreleme
def _anahtarlar(sir, tuz):
    k = hashlib.scrypt(sir, salt=tuz, n=2 ** 14, r=8, p=1, maxmem=64 * 1024 * 1024, dklen=64)
    return k[:32], k[32:]


def _akis(anahtar, tuz, uzunluk):
    parca, i = [], 0
    while 32 * len(parca) < uzunluk:
        parca.append(hmac.new(anahtar, tuz + i.to_bytes(8, "big"), hashlib.sha256).digest())
        i += 1
    return b"".join(parca)[:uzunluk]


def _xor(a, b):
    return (int.from_bytes(a, "big") ^ int.from_bytes(b, "big")).to_bytes(len(a), "big") if a else b""


def paketle(veri, kod=None, numara=None):
    """Rapor sözlüğü → şifreli dosya içeriği (bayt). numara: kurulum numarası (yeni yol); kod: eski yol."""
    sir, kim = _sir(kod, numara)
    ham = json.dumps(veri, ensure_ascii=False, separators=(",", ":"), default=str).encode()
    sik = lzma.compress(ham, preset=9 | lzma.PRESET_EXTREME)
    tuz = secrets.token_bytes(TUZ_BAYT)
    sifre_anahtari, dogrulama_anahtari = _anahtarlar(sir, tuz)
    baslik = BICIM + bytes([SURUM]) + bytes.fromhex(kim) + tuz
    sifreli = _xor(sik, _akis(sifre_anahtari, tuz, len(sik)))
    etiket = hmac.new(dogrulama_anahtari, baslik + sifreli, hashlib.sha256).digest()
    return baslik + sifreli + etiket


def dosya_kimligi(icerik):
    """Dosyanın başlığındaki kod kimliği ya da None (merkez raporu dosyası değilse)."""
    if not isinstance(icerik, (bytes, bytearray)) or len(icerik) < len(BICIM) + 1 + KIMLIK_BAYT + TUZ_BAYT + ETIKET_BAYT:
        return None
    if icerik[:len(BICIM)] != BICIM:
        return None
    return bytes(icerik[len(BICIM) + 1:len(BICIM) + 1 + KIMLIK_BAYT]).hex()


def ac(icerik, kod=None, numara=None):
    """Şifreli dosya → rapor sözlüğü. Numara / kod yanlış, dosya bozuk ya da değiştirilmişse Hata."""
    sir, beklenen = _sir(kod, numara)
    if len(icerik or b"") > EN_BUYUK_DOSYA:
        raise Hata("Dosya şube raporu için çok büyük.")
    kim = dosya_kimligi(icerik)
    if kim is None:
        raise Hata("Bu dosya bir şube raporu değil.")
    if icerik[len(BICIM)] != SURUM:
        raise Hata("Bu rapor programın daha yeni bir sürümüyle üretilmiş; programı güncelleyin.")
    if kim != beklenen:
        raise Hata("Dosya bu şubenin kurulum numarasıyla şifrelenmemiş." if numara else "Dosya bu şubenin koduyla şifrelenmemiş.")
    bas = len(BICIM) + 1 + KIMLIK_BAYT
    tuz = bytes(icerik[bas:bas + TUZ_BAYT])
    baslik, sifreli, etiket = bytes(icerik[:bas + TUZ_BAYT]), bytes(icerik[bas + TUZ_BAYT:-ETIKET_BAYT]), bytes(icerik[-ETIKET_BAYT:])
    sifre_anahtari, dogrulama_anahtari = _anahtarlar(sir, tuz)
    if not hmac.compare_digest(hmac.new(dogrulama_anahtari, baslik + sifreli, hashlib.sha256).digest(), etiket):
        raise Hata("Dosya bozuk ya da değiştirilmiş (doğrulama tutmadı); şubeden yeniden göndermesini isteyin.")
    try:
        cozucu = lzma.LZMADecompressor(memlimit=128 * 1024 * 1024)
        ham = cozucu.decompress(_xor(sifreli, _akis(sifre_anahtari, tuz, len(sifreli))), max_length=EN_BUYUK_ACIK)
        veri = json.loads(ham.decode())
    except (lzma.LZMAError, ValueError, UnicodeDecodeError) as e:
        raise Hata(f"Dosya açılamadı ({e}).") from None
    if not isinstance(veri, dict) or veri.get("bicim") != "merkez_raporu":
        raise Hata("Dosyanın içeriği şube raporu değil.")
    return veri


def yapi_hatasi(r):
    """Merkez panelinin okuduğu alanların türü (02.12.2026: eksik / yanlış türde alan paneli her açılışta
    çökertiyordu). Dönen: ilk sorunun kısa açıklaması ya da None."""
    import math
    sayi = lambda v: isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)
    sayi_y = lambda v: v is None or sayi(v)
    metin = lambda v: isinstance(v, str)

    def tarih(v):
        try:
            date.fromisoformat(str(v)[:10])
            return metin(v)
        except ValueError:
            return False

    def liste(v, uzunluk=None):
        return isinstance(v, list) and all(isinstance(x, list) and (uzunluk is None or len(x) == uzunluk) for x in v)
    if not (tarih(r.get("uretim")) and tarih(r.get("tarih"))):
        return "tarih"
    if not (r.get("program") is None or metin(r.get("program"))):
        return "program"
    if not (isinstance(r.get("birimler") or [], list) and all(metin(x) for x in r.get("birimler") or [])):
        return "birimler"
    g = r.get("gider") or {}
    if not (isinstance(g, dict) and liste(g.get("satirlar") or [], 4)
            and all(metin(x[0]) and metin(x[1]) and metin(x[2]) and sayi(x[3]) for x in g.get("satirlar") or [])):
        return "gider"
    if not (isinstance(r.get("butce") or [], list) and all(isinstance(b, dict) and sayi(b.get("gider_plan", 0)) and sayi(b.get("gider_gercek", 0))
                                                         for b in r.get("butce") or [])):
        return "bütçe"
    p = r.get("personel")
    if p is not None and not (isinstance(p, dict) and liste(p.get("gorevler") or [], 6) and sayi_y(p.get("toplam"))):
        return "personel"
    if not liste(r.get("kurum_sayilari") or [], 7):
        return "kurum sayıları"
    ky = r.get("kayit") or []
    if not isinstance(ky, list):
        return "kayıt"
    for x in ky:
        if not (isinstance(x, dict) and metin(x.get("sirket")) and isinstance(x.get("donem"), int) and isinstance(x.get("ozet"), dict)):
            return "kayıt"
        o = x["ozet"]
        if not all(sayi(o.get(a, 0)) for a in ("ogrenci", "sozlesme", "tahsil", "kalan", "geciken", "vadesi_gelen",
                                                "vadesi_gelen_odenen", "geciken_veli", "taslak", "ayrilan")) or not sayi_y(o.get("onceki")):
            return "kayıt özeti"
        if not (liste(x.get("subeler") or [], 6) and liste(x.get("siniflar") or [], 6)):
            return "şube / sınıf"
        if not (isinstance(x.get("dilimler") or {}, dict) and all(sayi(v) for v in (x.get("dilimler") or {}).values())):
            return "ödeme durumu"
        if not (isinstance(x.get("nakit") or {}, dict) and all(sayi(v) for v in (x.get("nakit") or {}).values())):
            return "nakit"
        na_ = x.get("nakit_akisi") or {}
        if not isinstance(na_, dict) or not isinstance(na_.get("sutunlar") or [], list) \
                or not liste(na_.get("satirlar") or [], len(na_.get("sutunlar") or []) if na_.get("satirlar") else None):
            return "nakit akışı"
    return None


# ========================================================= rapor üretimi
def _yuvarla(v):
    try:
        return int(round(float(v or 0)))
    except (TypeError, ValueError):
        return 0


def _tl_kurus(k):
    return int(round((k or 0) / 100))


def _gider(con, bugun):
    ilk = date(bugun.year, bugun.month, 1)
    y, m = ilk.year, ilk.month - (GIDER_AY_SAYISI - 1)
    while m < 1:
        y, m = y - 1, m + 12
    bas = f"{y}-{m:02d}-01"
    satir = [[b, g or "Grupsuz", a, _yuvarla(t)] for b, g, a, t in con.execute(
        "SELECT birim, grup, substr(tarih, 1, 7), SUM(tl_net_tutar) FROM satirlar WHERE analiz = 1 AND tarih >= ? "
        "AND tl_net_tutar IS NOT NULL GROUP BY 1, 2, 3 ORDER BY 1, 2, 3", [bas]) if _yuvarla(t)]
    fatura = [[b, a, n, _yuvarla(t)] for b, a, n, t in con.execute(
        "SELECT birim, substr(tarih, 1, 7), COUNT(*), SUM(tl_gider) FROM faturalar WHERE tarih >= ? "
        "AND uuid NOT IN (SELECT uuid FROM fatura_durum) GROUP BY 1, 2 ORDER BY 1, 2", [bas])]      # reddedilen / iptal fatura sayılmaz
    kb = vt.kapali_butce()
    for b in kb.birimler() if kb else ():          # kapalı ay, ay kapanırken yazılan kayıttan; sonraki değişiklikler açık ayda (V.1.2)
        df = pd.read_sql_query("SELECT fatura_uuid, sira, tarih, grup, tl_net_tutar AS tutar FROM satirlar WHERE birim = ? AND analiz = 1 AND tarih >= ? "
                               "AND tl_net_tutar IS NOT NULL", con, params=[b, bas])
        df = kb.satirlari_uygula(con, b, df, bas, "9999-12-31")
        t = df.groupby([df["grup"].fillna(""), df["tarih"].astype(str).str[:7]])["tutar"].sum() if not df.empty else {}
        satir = [r for r in satir if r[0] != b] + [[b, g or "Grupsuz", a, _yuvarla(v)] for (g, a), v in t.items() if _yuvarla(v)]
        fatura = [r for r in fatura if r[0] != b] + [[b, a, n, _yuvarla(v)] for a, (n, v) in (kb.fatura_sayilari(con, b) or {}).items()
                                                     if a >= bas[:7] and (n or _yuvarla(v))]
    return {"baslangic": bas[:7], "satirlar": sorted(satir), "fatura": sorted(fatura)}


def _kurum_sayilari(con):
    return [[r[0], r[1], r[2], r[3], r[4], r[5], r[6]] for r in con.execute(
        "SELECT birim, yil, sinif, ogrenci, ogretmen, personel, alan FROM kurum_bilgileri ORDER BY birim, yil")]


def _butce(con, birimler, bugun):
    import butce_takip as bt
    donem = bugun.year if bugun.month >= 9 else bugun.year - 1
    sonuc = []
    for b in birimler:
        try:
            pl = bt.planlar(con, b, donem)
            k = bt.karsilastir(con, pl[0]["id"], bugun.isoformat()) if pl else None
        except Exception:          # plan okunamıyorsa rapor yine üretilir
            k = None
        if not k:
            continue
        g, gl, p = k["toplam"]["gider"], k["toplam"]["gelir"], k["personel"]
        sonuc.append({"birim": b, "donem": donem, "ay": k["n"], "gider_plan_yil": _yuvarla(g["plan_yil"]),
                      "gider_plan": _yuvarla(g["plan_ytd"]), "gider_gercek": _yuvarla(g["gercek_ytd"]),
                      "gider_donem_sonu": _yuvarla(g["donem_sonu"]), "gelir_plan": _yuvarla(gl["plan_ytd"]),
                      "gelir_gercek": _yuvarla(gl["gercek_ytd"]), "personel_plan": _yuvarla(p["karsilastirma_plan"]),
                      "personel_gercek": _yuvarla(p["karsilastirma_gercek"]),
                      "ogrenci_plan": k["ogrenci"]["plan"], "ogrenci_gercek": k["ogrenci"]["gercek"]})
    return sonuc


ASGARI_KISI = 3      # 02.12.2026: bundan az kişili grupta tutar yazılmaz (ortalama tek kişinin ücreti / borcu olur)


def _personel(con):
    import muhtasar
    try:
        df = muhtasar.calisanlar(con)
    except Exception:
        return None
    if df is None or df.empty:
        return None
    son = df["hizmet"].max()
    df = df[df["hizmet"] == son].copy()
    elle = muhtasar.gorev_esleme(con)
    df["gorev"] = [muhtasar.gorev_bul(m, elle) or "Görevi belirsiz" for m in df["meslek"]]
    df["maliyet"] = df["pek"] + df["isveren"]
    df["anahtar"] = df["muhtasar_id"].astype(str) + "|" + df["kisi"].astype(str)
    kisi = df.groupby("anahtar").agg(birim=("birim", "first"), gorev=("gorev", "first"), gun=("gun", "sum"), pek=("pek", "sum"),
                                     maliyet=("maliyet", "sum")).reset_index()
    satir = []
    for (b, g), d in kisi.groupby(["birim", "gorev"]):
        tam = d[d["gun"] >= 30]
        yeter = len(tam) >= ASGARI_KISI
        satir.append([b, g, int(len(d)), int(len(tam)), _yuvarla(tam["pek"].mean()) if yeter else None,
                      _yuvarla(tam["maliyet"].mean()) if yeter else None])
    return {"ay": son, "toplam": int(len(kisi)), "gorevler": satir}


def _dilimler(td):
    """Sözleşme başına ödenen oran → {biten, d75, d50, d25, d0} (öğrenci sayısı)."""
    d = {"biten": 0, "d75": 0, "d50": 0, "d25": 0, "d0": 0}
    if td is None or td.empty:
        return d
    g = td.groupby("sozlesme_id").agg(tutar=("tutar", "sum"), odenen=("odenen", "sum"), kalan=("kalan", "sum"))
    for t, o, k in zip(g["tutar"], g["odenen"], g["kalan"]):
        if k <= 0:
            d["biten"] += 1
            continue
        oran = o / t if t else 0
        d["d75" if oran >= .75 else "d50" if oran >= .5 else "d25" if oran >= .25 else "d0"] += 1
    return d


def _kayit(bugun, ana=None):
    kr = bolumler.yukle("kayit_rapor")          # kayıt bölümü (açık kopyada yok)
    return kr.merkez_kayit_ozeti(bugun, ana) if kr else []


def _kayit_acik(con):
    """Okulist Analiz'de (modül anahtarı yok) rapora kayıt / tahsilat bölümü girmez (14.12.2026)."""
    if not bolumler.bolum_var("kayit"):        # Okulist Analiz (açık kopya): kayıt bölümünün dosyaları yok
        return False
    try:
        return bolumler.kayit_vt().acik_mi(con)
    except Exception:
        return False


def rapor_uret(con, bugun=None, kayit=True):
    """Kurumun özet raporu (sözlük). Kişisel veri ve fatura ayrıntısı içermez."""
    bugun = date.fromisoformat(str(bugun)[:10]) if bugun else date.today()
    birimler = [r[0] for r in con.execute("SELECT DISTINCT birim FROM faturalar WHERE birim IS NOT NULL ORDER BY 1")]
    try:
        import guncelleme
        _s = guncelleme.kurulu_surum()
        program = guncelleme.surum_goster(_s) if _s else None
    except Exception:
        program = None
    return {"bicim": "merkez_raporu", "surum": SURUM, "program": program, "uretim": datetime.now().isoformat(timespec="seconds"),
            "tarih": bugun.isoformat(), "birimler": birimler, "gider": _gider(con, bugun), "kurum_sayilari": _kurum_sayilari(con),
            "butce": _butce(con, birimler, bugun), "personel": _personel(con), "kayit": _kayit(bugun, con) if kayit and _kayit_acik(con) else []}


def dosya_adi(bugun=None):
    """Sube_Raporu_<tarih>.mrkz (15.12.2026; eski Merkez_Raporu_… adlı dosyalar da açılır – ad okunmaz, başlık okunur)."""
    return f"Sube_Raporu_{(bugun or date.today()):%Y-%m-%d}{UZANTI}"


# ================================================================ şube tarafı
def kurulum_numarasi():
    """Bu bilgisayarın kurulum numarası ya da None (okunamadı)."""
    import modul
    return modul.kurulum_no()


def kurum_kodu_yaz(con, kod):
    import veritabani as vt
    kod = kod_duzelt(kod) if str(kod or "").strip() else None
    if kod:
        vt.ayar_yaz(con, AYAR_KOD, kod)
    else:
        con.execute("DELETE FROM ayar WHERE anahtar = ?", [AYAR_KOD])
    con.commit()
    vt.gunluk(con, "Şube raporu kodu " + ("kaydedildi" if kod else "silindi"), None, None, None)
    return kod


def rapor_dosyasi(con, bugun=None, numara=None):
    """(dosya adı, şifreli içerik): bu bilgisayarın kurulum numarasıyla şifreli. Numara okunamazsa Hata (rapor üretilmez)."""
    import modul
    import veritabani as vt
    numara = numara or kurulum_numarasi()
    if not numara:
        raise Hata(modul.KURULUM_NO_YOK_RAPOR)
    icerik = paketle(rapor_uret(con, bugun), numara=numara)
    vt.ayar_yaz(con, AYAR_SON, datetime.now().isoformat(timespec="seconds"))
    con.commit()
    vt.gunluk(con, "Şube raporu üretildi", None, None, f"{len(icerik)} bayt")
    return dosya_adi(date.fromisoformat(str(bugun)[:10]) if bugun else None), icerik


def son_rapor(con):
    import veritabani as vt
    return vt.ayar_oku(con, AYAR_SON)


# ================================================================ panel tarafı
def kurumlar(con):
    """Paneldeki şubeler: [{"ad", "numara", "kod", "kimlikler", "kimlik"}]. numara: kurulum numarası (yeni); kod: eski kayıt (geçiş:
    eski kodla şifreli dosya açılmaya devam eder). kimlik: birincil (numara varsa onunki)."""
    import veritabani as vt
    try:
        liste = json.loads(vt.ayar_oku(con, AYAR_KURUMLAR) or "[]")
    except ValueError:
        liste = []
    sonuc = []
    for x in liste if isinstance(liste, list) else []:
        try:
            numara = numara_duzelt(x["numara"]) if x.get("numara") else None
            kod = kod_duzelt(x["kod"]) if x.get("kod") else None
            if not numara and not kod:
                continue
            kimlikler = ([numara_kimligi(numara)] if numara else []) + ([kimlik(kod)] if kod else [])
            sonuc.append({"ad": str(x["ad"]), "numara": numara, "kod": kod, "kimlikler": kimlikler, "kimlik": kimlikler[0]})
        except (Hata, KeyError, TypeError, AttributeError):
            continue
    return sonuc


def kurumlar_yaz(con, satirlar):
    """satirlar: [{"ad", "numara", "kod"?}] – boş satırlar atılır; ad, numara ve kod tekrar edemez. Yeni şube kurulum numarasıyla eklenir;
    eski kayıtların kodu korunur (yanına numara eklenebilir). Hatalı girişte Hata."""
    import veritabani as vt
    temiz, adlar, numaralar, kodlar = [], set(), set(), set()
    for s in satirlar:
        ad = " ".join(str(s.get("ad") or "").split())
        numara, kod = str(s.get("numara") or "").strip(), str(s.get("kod") or "").strip()
        if not ad and not numara and not kod:
            continue
        if not ad:
            raise Hata("Her kurulum numarasının yanına şubenin adını yazın.")
        if not numara and not kod:
            raise Hata(f"“{ad}” için şubenin kurulum numarasını yazın (şubenin Şube raporu sayfasında yazar).")
        numara = numara_duzelt(numara) if numara else None
        kod = kod_duzelt(kod) if kod else None
        if ad.casefold() in adlar:
            raise Hata(f"“{ad}” iki kez yazılmış.")
        if numara and numara in numaralar:
            raise Hata(f"{numara} numarası iki şubeye yazılmış; her şubenin kurulum numarası farklıdır.")
        if kod and kod in kodlar:
            raise Hata(f"{kod} kodu iki şubeye verilmiş; her şubenin kodu farklı olmalı.")
        adlar.add(ad.casefold())
        numaralar.add(numara)
        kodlar.add(kod)
        temiz.append({k: v for k, v in (("ad", ad), ("numara", numara), ("kod", kod)) if v})
    vt.ayar_yaz(con, AYAR_KURUMLAR, json.dumps(temiz, ensure_ascii=False))
    con.commit()
    vt.gunluk(con, "Şubeler paneli şube listesi kaydedildi", None, None, f"{len(temiz)} şube")
    return temiz


def rapor_yukle(con, icerik):
    """Gelen dosyayı tanımlı şubelerin numarası (ya da eski koduyla) açar ve saklar (şube başına son rapor). Dönen: (şube adı, rapor)."""
    import veritabani as vt
    kim = dosya_kimligi(icerik)
    if kim is None:
        raise Hata("Bu dosya bir şube raporu değil.")
    kurum = next((k for k in kurumlar(con) if kim in k["kimlikler"]), None)
    if kurum is None:
        raise Hata("Bu raporu gönderen şube panelde tanımlı değil. Şubenin kurulum numarasını (şubenin Şube raporu sayfasında yazar) "
                   "“Şubeler ve kurulum numaraları” listesine ekleyin; programı başka bilgisayara taşınan şubenin numarası da değişir.")
    if kurum["numara"] and kim == numara_kimligi(kurum["numara"]):
        veri = ac(icerik, numara=kurum["numara"])
    else:
        veri = ac(icerik, kod=kurum["kod"])
    hata = yapi_hatasi(veri)       # 02.12.2026: bozuk / kötü niyetli rapor saklanmaz (panel çökmesin)
    if hata:
        raise Hata(f"Rapor dosyasının yapısı bozuk ({hata}); şubeden programın güncel sürümüyle yeniden üretmesini isteyin.")
    onceki = kurum_raporu(con, kurum)
    if onceki and str(onceki.get("uretim") or "") > str(veri.get("uretim") or ""):
        raise Hata(f"{kurum['ad']} için daha yeni bir rapor zaten yüklü ({onceki.get('uretim', '')[:10]}); eski rapor yüklenmedi.")
    vt.ayar_yaz(con, AYAR_RAPOR + kim, json.dumps(veri, ensure_ascii=False, separators=(",", ":")))
    con.commit()
    vt.gunluk(con, "Şube raporu yüklendi", kurum["ad"], None, str(veri.get("uretim") or ""))
    return kurum["ad"], veri


def saklanan_rapor(con, kim):
    import veritabani as vt
    try:
        v = json.loads(vt.ayar_oku(con, AYAR_RAPOR + kim) or "null")
    except ValueError:
        return None
    if isinstance(v, dict) and yapi_hatasi(v):       # eski sürümde saklanmış bozuk rapor: panel çökmez, silinebilir
        return {"_bozuk": yapi_hatasi(v), "uretim": str(v.get("uretim") or "")[:19] if isinstance(v.get("uretim"), str) else ""}
    return v if isinstance(v, dict) else None


def kurum_raporu(con, kurum):
    """Şubenin en yeni raporu (numarayla ve eski kodla gelenlerden üretim zamanı en yeni olan) ya da None."""
    var = [r for r in (saklanan_rapor(con, k) for k in kurum["kimlikler"]) if r]
    return max(var, key=lambda r: str(r.get("uretim") or "")) if var else None


def raporlar(con):
    """[(şube, rapor ya da None)] – tanım sırasıyla."""
    return [(k, kurum_raporu(con, k)) for k in kurumlar(con)]


def rapor_sil(con, kim):
    """kim: dosya kimliği ya da kurumlar() öğesi (şubenin numara ve eski kod kimlikleriyle saklanan bütün raporları silinir)."""
    import veritabani as vt
    kimlikler = kim["kimlikler"] if isinstance(kim, dict) else [kim]
    for k in kimlikler:
        con.execute("DELETE FROM ayar WHERE anahtar = ?", [AYAR_RAPOR + k])
    con.commit()
    vt.gunluk(con, "Şube raporu silindi", kim["ad"] if isinstance(kim, dict) else kim, None, None)


# ------------------------------------------------------------ panel tabloları
def _donem_gideri(r):
    t = date.fromisoformat(r["tarih"])
    bas = f"{t.year if t.month >= 9 else t.year - 1}-09"
    return sum(x[3] for x in (r.get("gider") or {}).get("satirlar", []) if x[2] >= bas)


def ozet_tablosu(liste):
    """Şubeler yan yana (Şubeler paneli ana tablosu)."""
    satir = []
    for k, r in liste:
        if not r:
            satir.append({"Kurum": k["ad"], "Rapor tarihi": None})
            continue
        if r.get("_bozuk"):
            satir.append({"Kurum": k["ad"], "Rapor tarihi": "okunamadı"})
            continue
        ky = r.get("kayit") or []
        oz = {a: sum((x["ozet"].get(a) or 0) for x in ky) for a in ("ogrenci", "sozlesme", "tahsil", "kalan", "geciken")}
        hazir = sum((x.get("nakit") or {}).get("hazir", 0) for x in ky)
        bt = r.get("butce") or []
        gp, gg = sum(b["gider_plan"] for b in bt), sum(b["gider_gercek"] for b in bt)
        satir.append({"Kurum": k["ad"], "Rapor tarihi": r["uretim"][:16].replace("T", " "),
                      "Öğrenci": oz["ogrenci"] if ky else None, "Sözleşme (TL)": oz["sozlesme"] if ky else None,
                      "Tahsil (TL)": oz["tahsil"] if ky else None,
                      "Tahsil oranı %": round(oz["tahsil"] / oz["sozlesme"] * 100, 1) if ky and oz["sozlesme"] else None,
                      "Kalan alacak (TL)": oz["kalan"] if ky else None, "Gecikmiş (TL)": oz["geciken"] if ky else None,
                      "Hazır değer (TL)": hazir if ky else None,
                      "Personel": (r.get("personel") or {}).get("toplam"),
                      "Dönem gideri (TL)": _donem_gideri(r),
                      "Bütçe sapması %": round((gg - gp) / gp * 100, 1) if gp else None})
    return pd.DataFrame(satir)


def gider_tablosu(r, birim=None):
    """Grup × ay tablosu (TL)."""
    df = pd.DataFrame((r.get("gider") or {}).get("satirlar", []), columns=["Birim", "Grup", "Ay", "Tutar"])
    if birim:
        df = df[df["Birim"] == birim]
    if df.empty:
        return df
    p = df.pivot_table(index="Grup", columns="Ay", values="Tutar", aggfunc="sum", fill_value=0)
    p["Toplam"] = p.sum(axis=1)
    return p.sort_values("Toplam", ascending=False).reset_index()


def personel_tablosu(r):
    p = r.get("personel") or {}
    return pd.DataFrame(p.get("gorevler", []), columns=["Birim", "Görev", "Kişi", "Tam ay çalışan", "Ortalama brüt ücret (TL)",
                                                        "Ortalama işveren maliyeti (TL)"])


def kayit_tablolari(ky):
    """Bir şirketin kayıt bölümünden: (şube tablosu, sınıf tablosu, dilim tablosu, nakit akışı tablosu)."""
    sut = ["Grup", "Öğrenci", "Sözleşme (TL)", "Tahsil (TL)", "Vadesi gelenin tahsil oranı %", "Gecikmiş (TL)"]
    d = ky.get("dilimler") or {}
    dil = pd.DataFrame([["Bakiyesi biten", d.get("biten", 0)], ["%75 ve üzeri ödendi", d.get("d75", 0)],
                        ["%50 – %75 ödendi", d.get("d50", 0)], ["%25 – %50 ödendi", d.get("d25", 0)],
                        ["%25'ten az ödendi", d.get("d0", 0)]], columns=["Durum", "Öğrenci"])
    top = int(dil["Öğrenci"].sum())
    dil["Pay %"] = [round(x / top * 100, 1) if top else None for x in dil["Öğrenci"]]
    na_ = ky.get("nakit_akisi") or {}
    akis = pd.DataFrame(na_.get("satirlar") or [], columns=na_.get("sutunlar") or None) if isinstance(na_, dict) else pd.DataFrame()
    return (pd.DataFrame(ky.get("subeler") or [], columns=sut).rename(columns={"Grup": "Şube"}),
            pd.DataFrame(ky.get("siniflar") or [], columns=sut).rename(columns={"Grup": "Sınıf"}), dil, akis)
