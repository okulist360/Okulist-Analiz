"""Kurumun satış faturaları (öğrenci faturaları) ve Kayıt Ücreti Planlama'ya aktarılan "Fatura verisi".

Satış faturası: alıcısı gerçek kişi (TCKN) olan ya da bilinen bir kurumun kestiği fatura. Gider tablolarına,
ikazlara ve bütçe tablosuna girmez; `satis_faturalar` / `satis_satirlar` tablolarında durur.
TC kimlik numarası, alıcı adı ve dosya adı (bunları içerir) hiçbir yere kaydedilmez.

  - Her öğrenciye her ay (Eylül–Haziran) bir eğitim faturası → bir aydaki eğitim faturası adedi = öğrenci sayısı.
  - Yaz okulu = Temmuz–Ağustos tarihli eğitim faturası; Eylül tarihli eğitim faturası açıklamasında "yaz"
    geçiyorsa ya da eski eğitim yılı etiketini taşıyorsa (Eylül 2026'da "2025-2026") o da yaz okuludur.
  - Bütçe yılı Y: "bu yıl" = Eylül Y−1 – Ağustos Y, "geçen yıl" = Eylül Y−2 – Ağustos Y−1.
"""

import collections
import json
import re
import sqlite3
import statistics
from datetime import date, datetime
from pathlib import Path

import pandas as pd
import pandas_ayar  # noqa: F401  (Akıllı Uygulama Denetimi: pyarrow parçalarına gerek kalmasın)

import gruplama as g

KLASOR = Path(__file__).parent
SABLON_YOLU = KLASOR / "sablon" / "Kayit_Ucreti_Planlama.html"
YER_TUTUCU = "<!--FATURA_VERISI-->"
SAHIPLIK = "Tüm hakları Dijital Eğitim'e aittir."
SURUM = 2   # 2: "gider" bölümü (beklenen gider, tek rakam) ve yaz okulu dönem tarihi eklendi

EGITIM, YAZ, YEMEK, KITAP, KIRTASIYE, KIYAFET, SERVIS, DIGER = (
    "Eğitim", "Yaz okulu", "Yemek", "Kitap", "Kırtasiye", "Kıyafet", "Servis", "Diğer")
KALEMLER = [EGITIM, YAZ, YEMEK, KITAP, KIRTASIYE, KIYAFET, SERVIS, DIGER]
# Kalemlerin JSON'daki adları
JSON_ADI = {EGITIM: "egitim", YAZ: "yazOkulu", YEMEK: "yemek", KITAP: "kitap", KIRTASIYE: "kirtasiye",
            KIYAFET: "kiyafet", SERVIS: "servis", DIGER: "digerKalem"}

# Anahtar kelimeler (Ayarlar sayfasından değiştirilebilir). Türkçe harf ve büyük/küçük harf fark etmez; kelime
# başından aranır ("kitap" → "Kitapları", "kitabı"). Sıra önemlidir: ilk eşleşen kalem geçerlidir. "Okul Eğitim
# Ürünleri" eğitim değil kırtasiyedir; bu yüzden Kitap ve Kırtasiye, Eğitim'den önce aranır. Eğitim, Yemek'ten
# önce aranır: "Eğitim ve yemek bedeli" yemeğin eğitim bedeline dahil olduğu kurumlarda eğitimdir.
ARAMA_SIRASI = [YAZ, KITAP, KIRTASIYE, KIYAFET, SERVIS, EGITIM, YEMEK]
VARSAYILAN_KELIMELER = {
    YAZ: ["yaz okulu", "yaz kampı", "yaz kursu", "yaz dönemi"],
    KITAP: ["kitap", "yayın", "soru bankası", "dergi"],
    KIRTASIYE: ["kırtasiye", "eğitim ürün", "eğitim materyal", "eğitim seti", "defter", "kalem"],
    KIYAFET: ["kıyafet", "forma", "üniforma", "eşofman", "giyim", "tekstil"],
    SERVIS: ["servis", "ulaşım", "taşıma"],
    EGITIM: ["eğitim", "öğretim", "okul ücreti", "etüt"],
    YEMEK: ["yemek", "iaşe", "beslenme", "kahvaltı"],
}
AYAR_ANAHTARI = "satis_kelimeleri"

AY_ADLARI = ["Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos", "Eylül", "Ekim",
             "Kasım", "Aralık"]
DAGILIM_AYLARI = [9, 10, 11, 12, 1, 2, 3, 4, 5, 6, 7, 8]   # Eylül → Ağustos
KDV_KODU = "391"
KDV_KODU_ADI = "Hesaplanan KDV"
KDV_EN_AZ_AY = 8          # 391 satırı: geçen yılın Eylül–Haziran'ının en az bu kadar ayında eğitim faturası olmalı
from fatura_parser import IADE_TIPLERI, iade_mi  # noqa: E402  (tek ortak iade tanımı – gözden geçirme 06.12.2026)
# Satır birimi zaman olan eğitim faturasında miktar süredir (15 gün, 2 ay), öğrenci sayısı değildir
ZAMAN_BIRIMLERI = ("Ay", "Gün", "Yıl", "Saat", "Dakika", "MON", "DAY", "ANN", "HUR", "D61")


# ================================================================== sınıflandırma
def kelimeler(con):
    """Geçerli anahtar kelimeler {kalem: [kelime, ...]} (kullanıcının değiştirdikleri dahil)."""
    import veritabani as vt
    sonuc = {k: list(v) for k, v in VARSAYILAN_KELIMELER.items()}
    kayit = vt.ayar_oku(con, AYAR_ANAHTARI)
    if kayit:
        try:
            for k, v in json.loads(kayit).items():
                if k in sonuc and isinstance(v, list):
                    sonuc[k] = [str(x).strip() for x in v if str(x).strip()]
        except (ValueError, AttributeError):
            pass
    return sonuc


def kelimeler_yaz(con, sozluk):
    """Anahtar kelimeleri kaydeder (varsayılanla aynıysa kaydı siler) ve satış satırlarını yeniden sınıflar."""
    import veritabani as vt
    temiz = {k: [str(x).strip() for x in sozluk.get(k, []) if str(x).strip()] for k in VARSAYILAN_KELIMELER}
    if temiz == VARSAYILAN_KELIMELER:
        con.execute("DELETE FROM ayar WHERE anahtar = ?", [AYAR_ANAHTARI])
    else:
        vt.ayar_yaz(con, AYAR_ANAHTARI, json.dumps(temiz, ensure_ascii=False))
    n = yeniden_siniflandir(con)
    vt.veri_degisti(con)
    return n


def desenler(con_ya_da_kelimeler):
    """Kalem → derlenmiş desen (arama sırasıyla)."""
    sozluk = con_ya_da_kelimeler if isinstance(con_ya_da_kelimeler, dict) else kelimeler(con_ya_da_kelimeler)
    return [(k, g._desen(sozluk.get(k, []))) for k in ARAMA_SIRASI]


_YIL = re.compile(r"(?<!\d)(20\d\d)\s*[-/–]\s*(20\d\d|\d\d)(?!\d)")
_YAZ = re.compile(r"(?<![a-z0-9])yaz(?![a-z0-9])")


def egitim_yili(metin):
    """Metindeki eğitim yılı etiketi: "2025-2026", "2025/26" → "2025-2026"; yoksa None."""
    for m in _YIL.finditer(metin or ""):
        bas, son = int(m.group(1)), m.group(2)
        son = int(son) if len(son) == 4 else 2000 + int(son)
        if son == bas + 1:
            return f"{bas}-{son}"
    return None


def siniflandir(metin, tarih, desen_listesi):
    """(kalem, eğitim yılı etiketi). metin: mal adı + açıklama; tarih: 'YYYY-AA-GG'."""
    sade = g.sadelestir(metin)
    kalem = next((k for k, d in desen_listesi if d is not None and d.search(sade)), DIGER)
    etiket = egitim_yili(metin)
    if kalem == EGITIM and tarih:
        yil, ay = int(tarih[:4]), int(tarih[5:7])
        if ay in (7, 8):
            kalem = YAZ
        elif ay == 9 and (_YAZ.search(sade) or (etiket and int(etiket[:4]) < yil)):
            kalem = YAZ
    return kalem, etiket


def yeniden_siniflandir(con, kaydet=True):
    """Bütün satış satırlarının kalemini geçerli anahtar kelimelerle yeniden hesaplar. Dönen: değişen satır.
    kaydet=False: commit etmez (çağıranın işleminin parçası – ör. yedekten geri yükleme tek işlemdir)."""
    d = desenler(con)
    degisen = []
    for i, metin, tarih, eski in con.execute(
            "SELECT s.id, COALESCE(s.mal_adi, '') || ' ' || COALESCE(s.aciklama, ''), f.tarih, s.kalem "
            "FROM satis_satirlar s JOIN satis_faturalar f ON f.uuid = s.fatura_uuid").fetchall():
        kalem, _ = siniflandir(metin, tarih, d)
        if kalem != eski:
            degisen.append((kalem, i))
    con.executemany("UPDATE satis_satirlar SET kalem = ? WHERE id = ?", degisen)
    if kaydet:
        con.commit()
    return len(degisen)


# ===================================================================== kayıt
def kisisel_temizle(metin, adlar=()):
    """Metinden kişisel veriyi çıkarır: 11 haneli numaralar (TCKN), yıldızlı adlar ("AH*** YA***") ve
    alıcının adındaki kelimeler."""
    if not metin:
        return metin
    import veritabani as vt
    # ortak süzgeç (alış ve satış): sağlaması tutan kimlik numarası (noktalı / boşluklu yazım dahil), öğrenci adı işaretinden sonrası
    metin = vt.satir_metni_temizle(metin)
    if not metin:
        return None
    yasak = {g.anahtar(a) for a in adlar if len(a) >= 2}
    kalan = []
    for kelime in metin.split():
        if re.search(r"\d{11}", kelime) or kelime.count("*") >= 2 or vt.KIMLIK_MASKESI in kelime:
            continue
        if g.anahtar(re.sub(r"[^\wçğıöşüÇĞİÖŞÜ]", "", kelime)) in yasak:
            continue
        kalan.append(kelime)
    return " ".join(kalan) or None


def kaydet(con, fatura, birim, birim_kaynak, desen_listesi):
    """Satış faturasını kaydeder. Aynı UUID zaten varsa dokunmaz ve False döndürür.
    Kişisel veri (TCKN, alıcı adı, dosya adı, satır notu) yazılmaz."""
    alici = fatura.get("alici_vkn") or ""
    kisi = fatura.get("alici_turu") == "TCKN" or (alici.isdigit() and len(alici) == 11)
    kayitli = con.execute("SELECT alici_kisi FROM satis_faturalar WHERE uuid = ?", [fatura["uuid"]]).fetchone()
    if kayitli:
        # önceki sürümde kaydedilmiş faturada “alıcı kişi mi” bilgisi boştur; dosya yeniden okununca yalnız o bilgi tamamlanır
        if kayitli[0] is None and (alici or fatura.get("alici_turu")):
            con.execute("UPDATE satis_faturalar SET alici_kisi = ? WHERE uuid = ?", [1 if kisi else 0, fatura["uuid"]])
        return False
    isaret = -1.0 if iade_mi(fatura.get("tip")) else 1.0
    kur = fatura.get("kur") or 1.0
    satirlar = fatura.get("satirlar") or []
    satir_toplami = sum(s.get("satir_tutari") or 0 for s in satirlar)
    kdv_haric = fatura.get("kdv_haric")
    if kdv_haric is None:
        kdv_haric = satir_toplami
    # Fatura altı iskonto varsa satırlar fatura matrahına oranlanır
    oran = kdv_haric / satir_toplami if abs(satir_toplami) > 0.005 and abs(kdv_haric - satir_toplami) > 0.01 else 1.0
    adlar = (fatura.get("alici_unvan") or "").split() if kisi else []

    def tl(v):
        return round((v or 0.0) * kur * isaret, 2)

    try:
        con.execute(
            "INSERT INTO satis_faturalar (uuid, fatura_no, tarih, tip, satici_vkn, satici_unvan, birim, birim_kaynak, "
            "para_birimi, kdv_haric, kdv, toplam, yuklenme_zamani, alici_kisi) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            [fatura["uuid"], fatura.get("fatura_no"), fatura["tarih"], fatura.get("tip"), fatura.get("satici_vkn"),
             fatura.get("satici_unvan"), birim, birim_kaynak, fatura.get("para_birimi"), tl(kdv_haric),
             tl(fatura.get("kdv")), tl(fatura.get("kdv_dahil") if fatura.get("kdv_dahil") is not None
                                        else kdv_haric + (fatura.get("kdv") or 0)),
             datetime.now().isoformat(timespec="seconds"), 1 if kisi else 0])
    except sqlite3.IntegrityError:          # aynı fatura bu arada başka bir pencereden / süreçten yazıldı: mükerrer (V.1.2)
        if not con.execute("SELECT 1 FROM satis_faturalar WHERE uuid = ?", [fatura["uuid"]]).fetchone():
            raise
        return False
    kayitlar = []
    for s in satirlar:
        mal = kisisel_temizle(s.get("mal_adi"), adlar)
        aciklama = kisisel_temizle(s.get("aciklama"), adlar)
        kalem, etiket = siniflandir(f"{mal or ''} {aciklama or ''}", fatura["tarih"], desen_listesi)
        tutar = tl((s.get("satir_tutari") or 0) * oran)
        kdv = tl(s.get("kdv_tutari")) if s.get("kdv_tutari") is not None else round(tutar * (s.get("kdv_orani") or 0) / 100, 2)
        kayitlar.append([fatura["uuid"], s.get("sira"), mal, aciklama, s.get("miktar"), s.get("birim"), tutar,
                         s.get("kdv_orani"), kdv, kalem, etiket])
    con.executemany(
        "INSERT INTO satis_satirlar (fatura_uuid, sira, mal_adi, aciklama, miktar, birim_kodu, tutar, kdv_orani, "
        "kdv_tutari, kalem, egitim_yili) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", kayitlar)
    return True


def ters_yondekileri_tasi(con):
    """Kurumun bir şirkete kestiği satış faturası, kurumun alış faturalarından önce okunduysa alış sanılmış
    olabilir. Satıcısı bilinen bir kurum olan ve alıcısının başka hiçbir alış faturası olmayan faturalar
    satış tablolarına taşınır. Dönen: taşınan fatura sayısı."""
    import veritabani as vt
    from fatura_parser import iade_mi
    kesin = vt.kesin_kurum_vknleri(con)
    ciftler = con.execute("SELECT uuid, satici_vkn, alici_vkn, tip FROM faturalar").fetchall()
    kurumlar = {a for _, _, a, _ in ciftler if a} | kesin
    # Gerçek kurum: kurum olmayan bir firmadan alış faturası almış alıcı (ya da kesin kurum – 11.12.2026)
    gercek = {a for _, s, a, _ in ciftler if s not in kurumlar} | kesin
    # İade faturası taşınmaz: kurumun tedarikçiye kestiği iade alış iadesidir (önceki sürümün yanlış kaydını yükseltme adımı düzeltir)
    adaylar = [(u,) for u, s, a, t in ciftler if s in kurumlar and a not in gercek and not iade_mi(t)]
    bagli = vt._bagli_faturalar(con, [u for u, in adaylar])        # muhasebe / stok / elle atamaya bağlı fatura taşınmaz (11.12.2026)
    adaylar = [(u,) for u, in adaylar if u not in bagli]
    if not adaylar:
        return 0
    bulucu = vt.SubeBulucu(con)
    d = desenler(con)
    for uuid, in adaylar:
        faturadan_tasi(con, uuid, bulucu, d, commit=False)
    con.commit()
    return len(adaylar)


def faturadan_tasi(con, uuid, bulucu, d, commit=False):
    """Alış tablosundaki faturayı satış tablosuna taşır (kurumun kestiği, yanlışlıkla alış sanılmış fatura)."""
    f = dict(zip(["uuid", "fatura_no", "tarih", "tip", "satici_vkn", "satici_unvan", "para_birimi", "kur",
                  "kdv_haric", "kdv", "kdv_dahil", "alici_vkn"], con.execute(
        "SELECT uuid, fatura_no, tarih, tip, satici_vkn, satici_unvan, para_birimi, kur, kdv_haric, kdv, "
        "kdv_dahil, alici_vkn FROM faturalar WHERE uuid = ?", [uuid]).fetchone()))
    f["satirlar"] = [dict(zip(["sira", "mal_adi", "aciklama", "miktar", "birim", "satir_tutari", "kdv_orani",
                               "kdv_tutari"], r)) for r in con.execute(
        "SELECT sira, mal_adi, aciklama, miktar, birim_adi, satir_tutari, kdv_orani, kdv_tutari FROM satirlar "
        "WHERE fatura_uuid = ? ORDER BY sira", [uuid])]
    kaydet(con, f, *bulucu.bul_satis(f), d)
    con.execute("DELETE FROM satirlar WHERE fatura_uuid = ?", [uuid])
    con.execute("DELETE FROM faturalar WHERE uuid = ?", [uuid])
    if commit:
        con.commit()


def birimleri_esitle(con):
    """Şubesiz kurumun satış faturalarındaki adı, alış faturalarındaki adıyla aynı yapar (iki taraf eşleşsin)."""
    for vkn, birim in con.execute(
            "SELECT alici_vkn, birim FROM faturalar WHERE birim_kaynak = 'alıcı unvanı' "
            "GROUP BY 1, 2 ORDER BY COUNT(*)").fetchall():          # en sık kullanılan ad en son yazılır
        con.execute("UPDATE satis_faturalar SET birim = ? WHERE satici_vkn = ? AND birim_kaynak = ?",
                    [birim, vkn, "satıcı unvanı"])
    con.commit()


# ===================================================================== analiz
def birimler(con):
    return [r[0] for r in con.execute(
        "SELECT birim FROM satis_faturalar GROUP BY birim ORDER BY COUNT(*) DESC")]


def planlama_birimleri(con):
    """Kayıt Ücreti'nde seçilebilecek kurum / şubeler (17.12.2026): satış faturası, alış faturası ya da personel (beyanname) verisi olan
    her birim. Satış verisi olan önce (fatura sayısına göre), sonra öbürleri ada göre. "Şubesi belirsiz" birimler listelenmez."""
    import sube as sb
    satis_ = birimler(con)
    diger = {r[0] for r in con.execute("SELECT DISTINCT birim FROM faturalar WHERE birim IS NOT NULL AND birim <> ''")}
    try:
        diger |= {r[0] for r in con.execute("SELECT DISTINCT birim FROM muhtasar_calisan WHERE birim IS NOT NULL AND birim <> ''")}
    except Exception:          # noqa: BLE001 – personel tablosu yoksa
        pass
    diger = {b for b in diger if b not in satis_ and not str(b).startswith(sb.BELIRSIZ_ONEK)}
    return [b for b in satis_ if not str(b).startswith(sb.BELIRSIZ_ONEK)] + sorted(diger)


def varsayilan_butce_yili(bugun=None):
    bugun = bugun or date.today()
    return bugun.year + 1 if bugun.month >= 9 else bugun.year


def butce_yillari(con, birim, bugun=None):
    """Seçilebilecek bütçe yılları (en yeni önce): satış faturası olan her eğitim yılının ertesi yılı."""
    son = varsayilan_butce_yili(bugun)
    ilk = con.execute("SELECT MIN(tarih) FROM satis_faturalar WHERE birim = ?", [birim]).fetchone()[0]
    ilk_yil = int(ilk[:4]) + (1 if int(ilk[5:7]) >= 9 else 0) if ilk else son
    return list(range(max(son, ilk_yil + 1), ilk_yil, -1))


def donemler(butce_yili):
    """{"bu": (başlangıç, bitiş), "gecen": (...)} – 'YYYY-AA-GG'."""
    y = int(butce_yili)
    return {"bu": (f"{y - 1}-09-01", f"{y}-08-31"), "gecen": (f"{y - 2}-09-01", f"{y - 1}-08-31")}


def ay_adi(ay):
    """'2026-09' → 'Eylül 2026'"""
    return f"{AY_ADLARI[int(ay[5:7]) - 1]} {ay[:4]}"


def satirlar(con, birim, bas=None, son=None):
    """Kurumun satış satırları (kişisel veri içermez)."""
    kosul, deger = "f.birim = ?", [birim]
    if bas:
        kosul += " AND f.tarih BETWEEN ? AND ?"
        deger += [bas, son]
    df = pd.read_sql_query(
        "SELECT f.uuid, f.fatura_no, f.tarih, substr(f.tarih, 1, 7) AS ay, s.sira, s.mal_adi, s.aciklama, s.miktar, "
        "s.birim_kodu, s.tutar, s.kdv_orani, s.kdv_tutari, s.kalem, s.egitim_yili, f.alici_kisi "
        f"FROM satis_satirlar s JOIN satis_faturalar f ON f.uuid = s.fatura_uuid WHERE {kosul} "
        "ORDER BY f.tarih, f.uuid, s.sira", con, params=deger)
    for s in ("miktar", "tutar", "kdv_tutari", "kdv_orani"):
        df[s] = pd.to_numeric(df[s], errors="coerce").fillna(0.0)
    return df


def _faturalik(df, kalem):
    """Bir kalemin fatura başına öğrenci adedi ve tutarı: [uuid, ay, adet, tutar].
    Adet: satır miktarı; faturada birden çok satır varsa en büyüğü. İade eksi sayılır. Gözden geçirme 06.12.2026: satırın birimi
    zamansa (ay, gün, yıl, saat) miktar süredir, kullanılmaz (1); fatura bir kişiye (veliye) kesildiyse miktar ne olursa olsun bir
    öğrencidir (“15 gün” miktarı 15, “Ekim-Kasım” miktarı 2 olan faturalar 15 ve 2 öğrenci sayılıyordu). Alıcı bilgisi boş olan eski
    kayıtta miktar kullanılmaya devam eder (dosya yeniden okununca bilgi tamamlanır)."""
    d = df[df["kalem"] == kalem]
    if d.empty:
        return pd.DataFrame(columns=["uuid", "ay", "adet", "tutar"])
    adet = d["miktar"].where(~d["birim_kodu"].fillna("").isin(ZAMAN_BIRIMLERI), 1.0).abs().where(lambda s: s > 0, 1.0)
    if "alici_kisi" in d.columns:
        adet = adet.where(pd.to_numeric(d["alici_kisi"], errors="coerce").fillna(0) != 1, 1.0)
    d = d.assign(_adet=adet)
    t = d.groupby(["uuid", "ay"], as_index=False).agg(adet=("_adet", "max"), tutar=("tutar", "sum"))
    t["adet"] = t["adet"].where(t["tutar"] >= 0, -t["adet"])
    return t


def aylik_ogrenci(df):
    """{'YYYY-AA': öğrenci sayısı} – eğitim faturası adedi (yaz okulu hariç)."""
    t = _faturalik(df, EGITIM)
    return {} if t.empty else {a: int(round(v)) for a, v in t.groupby("ay")["adet"].sum().items()}


def _aylar(bas, son):
    """'YYYY-AA' listesi, iki tarih (dahil) arası."""
    y, m = int(bas[:4]), int(bas[5:7])
    sonuc = []
    while f"{y:04d}-{m:02d}" <= son[:7]:
        sonuc.append(f"{y:04d}-{m:02d}")
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return sonuc


def alis_kdv_aylik(con, birim, bas, son):
    """Alış faturalarındaki KDV'nin aylık toplamı {'YYYY-AA': TL} (Bütçe Tablosu'nun aylık dağılımıyla aynı yöntem:
    satır KDV'si; yoksa faturanın KDV'si; reddedilen / iptal faturalar hariç)."""
    import butce
    d = butce._kdvli_satirlar(con, birim, bas, son)
    if d.empty:
        return {}
    return d.groupby(d["tarih"].str.slice(0, 7))["kdv"].sum().round(2).to_dict()


def tevkifat_aylik(con, birim, bas, son):
    """Alış faturalarında tevkif edilen KDV'nin aylık toplamı {'YYYY-AA': TL} – satıcıya değil, 2 no'lu KDV beyannamesiyle
    devlete ödenir (26.11.2026; KDVK md. 9). Reddedilen / iptal (analiz dışı) faturalar hariç."""
    r = con.execute(
        "SELECT substr(f.tarih, 1, 7), SUM(f.tevkifat) FROM faturalar f "
        "WHERE f.birim = ? AND f.tarih BETWEEN ? AND ? AND COALESCE(f.tevkifat, 0) <> 0 "
        "AND EXISTS (SELECT 1 FROM satirlar s WHERE s.fatura_uuid = f.uuid AND s.analiz = 1) GROUP BY 1",
        [birim, bas, son]).fetchall()
    return {ay: round(float(t or 0), 2) for ay, t in r}


def aylik_tablo(con, birim, butce_yili, bugun=None):
    """Geçen yıl ve bu yıl (Eylül Y−2 – Ağustos Y, bugünün ayına kadar) ay ay satış özeti.

    Sütunlar: ay, ogrenci, her kalemin tutarı (KDV hariç), toplam, kdv (satış KDV'si), alis_kdv, tevkifat (alışta tevkif edilen KDV,
    2 no'lu beyannameyle ödenir), fark = satış KDV − alış KDV + tevkifat (bu ay ödenecek KDV yaklaşığı; eksiyse devreden)."""
    bugun = bugun or date.today()
    bas, son = donemler(butce_yili)["gecen"][0], donemler(butce_yili)["bu"][1]
    son = min(son, bugun.isoformat())
    df = satirlar(con, birim, bas, son)
    alis = alis_kdv_aylik(con, birim, bas, son)
    tevk = tevkifat_aylik(con, birim, bas, son)
    ogr = aylik_ogrenci(df)
    tut = df.pivot_table(index="ay", columns="kalem", values="tutar", aggfunc="sum") if not df.empty else pd.DataFrame()
    kdv = df.groupby("ay")["kdv_tutari"].sum() if not df.empty else pd.Series(dtype=float)
    kayit = []
    for ay in _aylar(bas, son):
        if ay not in tut.index and ay not in alis:
            continue
        r = {"ay": ay, "ogrenci": ogr.get(ay, 0)}
        for k in KALEMLER:
            r[k] = round(float(tut.loc[ay, k]), 2) if ay in tut.index and k in tut.columns and pd.notna(tut.loc[ay, k]) else 0.0
        r["toplam"] = round(sum(r[k] for k in KALEMLER), 2)
        r["kdv"] = round(float(kdv.get(ay, 0.0)), 2)
        r["alis_kdv"] = round(float(alis.get(ay, 0.0)), 2)
        r["tevkifat"] = round(float(tevk.get(ay, 0.0)), 2)
        r["fark"] = round(r["kdv"] - r["alis_kdv"] + r["tevkifat"], 2)
        kayit.append(r)
    return pd.DataFrame(kayit, columns=["ay", "ogrenci"] + KALEMLER + ["toplam", "kdv", "alis_kdv", "tevkifat", "fark"])


def donem_ogrenci(con, bugun=None):
    """Kurum ve hesap dönemi bazında satış faturasından öğrenci sayısı:
    {(birim, dönem başlangıç yılı): {"ogrenci": n, "ay": "YYYY-AA"}}.

    Dönemin (Eylül Y – Haziran Y+1) tamamlanmış aylarından eğitim faturası adedi en yüksek olan ay alınır (yaz okulu
    sayılmaz; içinde bulunulan ay tamamlanmadığı için sayılmaz). Kurum Bilgileri'nde öğrenci elle girilmemişse bu kullanılır.

    Olağan dışı ay sayılmaz: dönemde en az 3 ay varsa, fatura adedi dönemin ortanca ayından %30'dan fazla yüksek olan
    ay (ör. bir ayın bedeli öğrenci başına iki faturaya bölünmüşse: 2023 Eylül'de 449 fatura, öbür aylarda ≈230)
    öğrenci sayısı olarak alınmaz; "ayiklanan" alanında listelenir."""
    bugun = str(bugun or date.today().isoformat())[:7]
    aylar = {}
    for birim in birimler(con):
        ogr = aylik_ogrenci(satirlar(con, birim))
        for ay, n in ogr.items():
            m = int(ay[5:7])
            if n <= 0 or ay >= bugun or m in (7, 8):
                continue
            aylar.setdefault((birim, int(ay[:4]) if m >= 9 else int(ay[:4]) - 1), []).append((ay, int(n)))
    return {k: donem_ogrenci_sec(liste) for k, liste in aylar.items()}


def donem_ogrenci_sec(liste):
    """[(ay, fatura adedi), ...] (aylar sıralı) → {"ogrenci", "ay", "ayiklanan"}: olağan dışı yüksek aylar (dönemde en
    az 3 ay varken ortancanın %30'dan fazla üstü) ayıklanır, kalanların en yükseği (eşitlikte ilki) alınır."""
    liste = sorted(liste)
    ortanca = float(pd.Series([n for _, n in liste]).median())
    gecerli = [(a, n) for a, n in liste if len(liste) < 3 or n <= ortanca * 1.3]
    ay, n = max(gecerli, key=lambda x: x[1])
    return {"ogrenci": int(n), "ay": ay, "ayiklanan": [a for a, m in liste if (a, m) not in gecerli]}


def _son_tam_egitim_ayi(ogr, bas, son, bugun):
    """Dönemdeki, bugünün ayından önceki, eğitim faturası olan en son ay (Temmuz–Ağustos hariç)."""
    adaylar = [a for a, n in ogr.items() if n > 0 and bas[:7] <= a <= son[:7] and a < bugun.isoformat()[:7]
               and int(a[5:7]) not in (7, 8)]
    return max(adaylar) if adaylar else None


def ogrenci_ozeti(con, birim, butce_yili, bugun=None):
    """Öğrenci sayısı (bu yılın son tam ayı; yoksa geçen yılın) ve o aydaki öğrenci başına aylık eğitim ücreti.

    Dönen: {"ogrenci", "ogrenciAy", "aylikUcret": {ortalama, medyan, enSik, enYuksek, sifir, adet},
            "yillikUcret": {ortalama, enYuksek}, "ucretler": [(tutar, öğrenci)...]}"""
    bugun = bugun or date.today()
    don = donemler(butce_yili)
    df = satirlar(con, birim, don["gecen"][0], don["bu"][1])
    ogr = aylik_ogrenci(df)
    ay = _son_tam_egitim_ayi(ogr, *don["bu"], bugun) or _son_tam_egitim_ayi(ogr, *don["gecen"], bugun)
    bos = {"ortalama": 0.0, "medyan": 0.0, "enSik": 0.0, "enYuksek": 0.0, "sifir": 0, "adet": 0}
    if not ay:
        return {"ogrenci": 0, "ogrenciAy": None, "aylikUcret": bos, "yillikUcret": {"ortalama": 0.0, "enYuksek": 0.0},
                "ucretler": []}
    t = _faturalik(df[df["ay"] == ay], EGITIM)
    t = t[t["adet"] > 0]
    degerler = []
    for r in t.itertuples():
        degerler += [round(r.tutar / r.adet, 2)] * int(round(r.adet))
    sik = collections.Counter(degerler).most_common()
    en_sik = max((v for v, n in sik if n == sik[0][1]), default=0.0) if sik else 0.0
    aylik = {"ortalama": round(statistics.fmean(degerler), 2) if degerler else 0.0,
             "medyan": round(statistics.median(degerler), 2) if degerler else 0.0,
             "enSik": en_sik, "enYuksek": max(degerler, default=0.0),
             "sifir": int((t["tutar"].abs() < 0.005).sum()), "adet": len(degerler)}
    return {"ogrenci": ogr.get(ay, 0), "ogrenciAy": ay, "aylikUcret": aylik,
            "yillikUcret": {"ortalama": round(aylik["ortalama"] * 10, 2), "enYuksek": round(aylik["enYuksek"] * 10, 2)},
            "ucretler": sik}


def _donem_metni(aylar):
    if not aylar:
        return ""
    ilk, son = min(aylar), max(aylar)
    if ilk == son:
        return ay_adi(ilk)
    if ilk[:4] == son[:4]:
        return f"{AY_ADLARI[int(ilk[5:7]) - 1]}–{ay_adi(son)}"
    return f"{ay_adi(ilk)} – {ay_adi(son)}"


def _secilen_donem(df, kalem, don, bugun):
    """Tek seferlik / aylık satışlar için kullanılacak dönemin satırları: bu yılın Eylül'ünden bugüne veri varsa
    o, yoksa geçen yıl tam dönem."""
    bu = df[(df["kalem"] == kalem) & (df["tarih"] >= don["bu"][0]) & (df["tarih"] <= min(don["bu"][1], bugun.isoformat()))]
    if not bu.empty:
        return bu
    return df[(df["kalem"] == kalem) & (df["tarih"] >= don["gecen"][0]) & (df["tarih"] <= don["gecen"][1])]


def _yil_farki(d, butce_yili):
    """Satırların ait olduğu eğitim yılından (Eylül başlangıçlı) bütçe yılına kaç yıl var: bu yılın verisi 1,
    geçen yılın verisi 2 (bu yıl henüz satış yoksa geçen yıl tam dönem kullanılır)."""
    if d.empty:
        return None
    ay = max(d["ay"])
    egitim_yili = int(ay[:4]) + (1 if int(ay[5:7]) >= 9 else 0)   # Eylül 2026 – Ağustos 2027 → 2027
    return max(1, int(butce_yili) - egitim_yili + 1)


def diger_gelirler(con, birim, butce_yili, bugun=None):
    """Kayıt Ücreti'ndeki Diğer Gelirler için son gerçekleşen adet ve birim fiyat (KDV hariç):
    yaz okulu, kıyafet satışı, servis geliri."""
    bugun = bugun or date.today()
    y = int(butce_yili)
    don = donemler(y)
    df = satirlar(con, birim, don["gecen"][0], don["bu"][1])
    sonuc = []
    # Yaz okulu: en son yaz (bu yılın Temmuz–Ağustos'u veriliyse o, yoksa geçen yılın). Eylül'de kesilen yaz
    # okulu faturaları da o yaza sayılır.
    yaz = df[df["kalem"] == YAZ]
    secilen = None
    for yil in (y, y - 1):
        d = yaz[(yaz["tarih"] >= f"{yil}-07-01") & (yaz["tarih"] <= f"{yil}-09-30")]
        if not d.empty:
            secilen = (yil, d)
            break
    if secilen:
        yil, d = secilen
        t = _faturalik(d, YAZ)
        aylik = t.groupby("ay")["adet"].sum()
        adet = int(round(max(aylik.get(f"{yil}-07", 0), aylik.get(f"{yil}-08", 0)) or aylik.max()))
        tutar = float(d["tutar"].sum())
        # Bütçe yılının (Eylül Y – Ağustos Y+1) yaz okulu Temmuz–Ağustos Y+1'dedir; son yazdan bu yana geçen yıl sayısı
        # kadar enflasyon uygulanır (ör. son yaz 2026, bütçe yılı 2027 → yaz 2028 → 2 yıl).
        sonuc.append({"ad": "Yaz okulu", "adet": adet, "fiyat": round(tutar / adet, 2) if adet else 0.0,
                      "donem": f"Temmuz–Ağustos {yil}", "tutar": round(tutar, 2), "yilFarki": y + 1 - yil})
    else:
        sonuc.append({"ad": "Yaz okulu", "adet": 0, "fiyat": 0.0, "donem": "", "tutar": 0.0, "yilFarki": None})
    # Kıyafet: tek seferlik satış; adet = satır miktarları toplamı
    d = _secilen_donem(df, KIYAFET, don, bugun)
    adet = float(d["miktar"].where(d["tutar"] >= 0, -d["miktar"]).sum()) if not d.empty else 0.0
    tutar = float(d["tutar"].sum()) if not d.empty else 0.0
    adet = int(round(adet))
    sonuc.append({"ad": "Kıyafet satışı", "adet": adet, "fiyat": round(tutar / adet, 2) if adet else 0.0,
                  "donem": _donem_metni(d["ay"].tolist()), "tutar": round(tutar, 2), "yilFarki": _yil_farki(d, y)})
    # Servis: aylık tekrar eden; adet = en büyük aylık fatura adedi, fiyat = yıllık (10 ay) tutar ÷ adet
    d = _secilen_donem(df, SERVIS, don, bugun)
    if d.empty:
        sonuc.append({"ad": "Servis geliri", "adet": 0, "fiyat": 0.0, "donem": "", "tutar": 0.0, "yilFarki": None})
    else:
        aylik_adet = d.groupby("ay")["uuid"].nunique()
        adet = int(aylik_adet.max())
        tutar = float(d["tutar"].sum())
        yillik = tutar / len(aylik_adet) * 10
        sonuc.append({"ad": "Servis geliri", "adet": adet, "fiyat": round(yillik / adet, 2) if adet else 0.0,
                      "donem": _donem_metni(d["ay"].tolist()), "tutar": round(tutar, 2), "yilFarki": _yil_farki(d, y)})
    return sonuc


def kdv_dagilim_satiri(con, birim, butce_yili):
    """"391 Hesaplanan KDV" aylık dağılım satırı: geçen yıl tam dönemde satış KDV'sinin aylara yüzde dağılımı.
    Yalnız geçen yılın Eylül–Haziran'ının en az 8 ayında eğitim faturası varsa üretilir; yoksa None.
    Dönen: ({"kod", "ad", "a": [12 yüzde, Eylül→Ağustos], "kdv": None} ya da None, eğitim faturalı ay sayısı)"""
    bas, son = donemler(butce_yili)["gecen"]
    df = satirlar(con, birim, bas, son)
    ogr = aylik_ogrenci(df)
    ay_sayisi = sum(1 for a, n in ogr.items() if n > 0 and int(a[5:7]) not in (7, 8))
    if ay_sayisi < KDV_EN_AZ_AY:
        return None, ay_sayisi
    kdv = df.groupby(df["tarih"].str.slice(5, 7).astype(int))["kdv_tutari"].sum()
    aylik = pd.Series([max(0.0, float(kdv.get(m, 0.0))) for m in DAGILIM_AYLARI])
    if aylik.sum() <= 0:
        return None, ay_sayisi
    yuzde = (aylik / aylik.sum() * 100).round(4)
    yuzde[yuzde.idxmax()] += round(100 - yuzde.sum(), 4)
    return {"kod": KDV_KODU, "ad": KDV_KODU_ADI, "a": [round(float(v), 4) for v in yuzde], "kdv": None}, ay_sayisi


def kalem_ozeti(con, birim, bas=None, son=None):
    """Kalem bazında satır adedi, tutar (KDV hariç) ve KDV."""
    df = satirlar(con, birim, bas, son)
    kayit = []
    for k in KALEMLER:
        d = df[df["kalem"] == k]
        if not d.empty:
            kayit.append({"kalem": k, "satir": int(len(d)), "fatura": int(d["uuid"].nunique()),
                          "tutar": round(float(d["tutar"].sum()), 2), "kdv": round(float(d["kdv_tutari"].sum()), 2)})
    return kayit


def kontrol_edilecekler(con, birim):
    """Sınıflanamayan (kalem "Diğer") satırlar: mal adı / açıklama bazında adet ve tutar."""
    df = satirlar(con, birim)
    d = df[df["kalem"] == DIGER]
    if d.empty:
        return pd.DataFrame(columns=["mal_adi", "aciklama", "satir", "tutar", "ilk", "son"])
    return (d.fillna({"aciklama": ""}).groupby(["mal_adi", "aciklama"], as_index=False)
            .agg(satir=("tutar", "size"), tutar=("tutar", "sum"), ilk=("tarih", "min"), son=("tarih", "max"))
            .sort_values("tutar", ascending=False).reset_index(drop=True))


def aciklama_metinleri(con, birim):
    """Faturalardaki farklı mal adı / açıklama metinleri ve kalemleri (kişisel veri temizlenmiş)."""
    df = satirlar(con, birim)
    if df.empty:
        return pd.DataFrame(columns=["kalem", "mal_adi", "aciklama", "egitim_yili", "satir", "tutar", "ilk", "son"])
    return (df.fillna({"aciklama": "", "egitim_yili": ""})
            .groupby(["kalem", "mal_adi", "aciklama", "egitim_yili"], as_index=False)
            .agg(satir=("tutar", "size"), tutar=("tutar", "sum"), ilk=("tarih", "min"), son=("tarih", "max"))
            .sort_values(["kalem", "ilk"]).reset_index(drop=True))


def _ogr_basi(df, kalem, don, bugun):
    d = _secilen_donem(df, kalem, don, bugun)
    n = d["uuid"].nunique()
    return round(float(d["tutar"].sum()) / n) if n else 0


# ================================================================ fatura verisi
def satis_ozeti(con, birim, butce_yili, bugun=None):
    """Veri sözleşmesindeki "satis" bölümü."""
    bugun = bugun or date.today()
    don = donemler(butce_yili)
    tablo = aylik_tablo(con, birim, butce_yili, bugun)
    satisli = tablo[(tablo["toplam"].abs() > 0) | (tablo["ogrenci"] > 0)] if not tablo.empty else tablo
    aylar = []
    for r in satisli.to_dict("records"):
        aylar.append({"ay": r["ay"], "ogrenci": int(r["ogrenci"]), "egitim": r[EGITIM], "yemek": r[YEMEK],
                      "kitap": r[KITAP], "kirtasiye": r[KIRTASIYE],
                      "diger": round(r[KIYAFET] + r[SERVIS] + r[DIGER], 2), "yazOkulu": r[YAZ],
                      "kiyafet": r[KIYAFET], "servis": r[SERVIS], "digerKalem": r[DIGER],
                      "kdv": r["kdv"], "toplam": r["toplam"], "alisKdv": r["alis_kdv"], "kdvFarki": r["fark"]})
    oz = ogrenci_ozeti(con, birim, butce_yili, bugun)
    df = satirlar(con, birim, don["gecen"][0], don["bu"][1])
    kalemler = kalem_ozeti(con, birim)
    notlar = []
    if oz["ogrenciAy"]:
        notlar.append(f"Öğrenci sayısı {ay_adi(oz['ogrenciAy'])} eğitim faturası adedidir (bugünün ayı hariç son tam ay).")
    else:
        notlar.append("Bu ve geçen eğitim yılında eğitim faturası bulunamadı; öğrenci sayısı hesaplanamadı.")
    if oz["aylikUcret"]["sifir"]:
        notlar.append(f"{oz['aylikUcret']['sifir']} eğitim faturası 0 TL (burslu / tam indirimli öğrenci olabilir).")
    diger_satir = sum(k["satir"] for k in kalemler if k["kalem"] == DIGER)
    if diger_satir:
        notlar.append(f"{diger_satir} satış satırı hiçbir kaleme uymadı (Diğer); Okulist Analiz programında kontrol edilmeli.")
    notlar.append("Tutarlar KDV hariç TL'dir. Faturadan gelen değerler geçmişi gösterir; planlama için öneridir.")
    return {
        "donem": f"{ay_adi(aylar[0]['ay'])} – {ay_adi(aylar[-1]['ay'])}" if aylar else "",
        "aylar": aylar,
        "ogrenci": oz["ogrenci"], "ogrenciAy": oz["ogrenciAy"],
        "aylikUcret": oz["aylikUcret"], "yillikUcret": oz["yillikUcret"],
        "kitapOgrBasi": _ogr_basi(df, KITAP, don, bugun),
        "kirtasiyeOgrBasi": _ogr_basi(df, KIRTASIYE, don, bugun),
        "yemekAyri": any(k["kalem"] == YEMEK for k in kalemler),
        "kalemler": kalemler,
        "notlar": notlar,
    }


def gider_verisi(con, birim, calisma_yili, bugun=None):
    """Veri sözleşmesindeki "gider" bölümü: çalışma dönemi (Eylül Y – Ağustos Y+1) için hesap kodu bazında
    beklenen gider bileşenleri (butce.beklenen_gider). Planlama "bu yıl tahmini"ni bunlardan hesaplar:
    gercek + gecenKalan × (1 + buyume); buyume null ise planlamanın genel enflasyonu; yeni kalemde gercek × 12 ÷ gercekAy."""
    import butce
    r = butce.beklenen_gider(con, birim, calisma_yili, bugun=bugun)
    aylar = r["gercek_aylar"]
    return {
        "calismaYili": int(calisma_yili),
        "kesim": r["kesim"],
        "gercekAy": len(aylar),
        "gercekDonem": _donem_metni(aylar),
        **({"gecenEksik": {"ay": len(r["eksik_aylar"]), "eldeki": r["eldeki_ay"], "metin": r["eksik_metin"]}} if r["eksik_metin"] else {}),
        "tahminDonem": _donem_metni(r["tahmin_aylar"]),
        "kurumBuyume": None if r["kurum_buyume"] is None else round(r["kurum_buyume"], 6),
        "kurumKalemSayisi": r["kurum_kalem_sayisi"],
        "buyumeDonemi": (f"{ay_adi(r['pencere'][0])} – {ay_adi(r['pencere'][1])}, önceki 12 aya göre"
                         if r["pencere"] else ""),
        "kalemler": [{"kod": x["kod"], "ad": x["hesap_adi"], "gecenDonem": x["gecen_donem"],
                      "gecenAyni": x["gecen_ayni"], "gercek": x["gercek"], "gecenKalan": x["gecen_kalan"],
                      "buyume": None if pd.isna(x["buyume"]) else x["buyume"],
                      "kalemBuyume": None if pd.isna(x["kalem_buyume"]) else x["kalem_buyume"],
                      "buyumeKaynak": x["buyume_kaynak"], "beklenen": x["beklenen"], "satir": int(x["satir"]),
                      "eylulAralikPay": None if x.get("eylul_aralik_pay") is None or pd.isna(x.get("eylul_aralik_pay")) else x["eylul_aralik_pay"],
                      "gecenAylik": x.get("gecen_aylik"), "buAylik": x.get("bu_aylik")}
                     for x in r["tablo"].to_dict("records")],
    }


def personel_verisi(con, birim):
    """Veri sözleşmesindeki "personel" bölümü: son beyanname ayındaki kadro, kısaltılmış adla
    (kimlik numarası yok). Beyanname yoksa None."""
    import muhtasar
    ay, kisiler = muhtasar.kadro(con, birim)
    return {"ay": ay, "kisiler": kisiler} if kisiler else None


def fatura_verisi(con, birim, butce_yili, bugun=None, olusturma=None):
    """Kayıt Ücreti Planlama'ya aktarılan "Fatura verisi" (veri sözleşmesi sürüm 2) – JSON'a yazılabilir sözlük.

    birim: kurum / şube adı; butce_yili: Kayıt Ücreti'nin bütçe yılı Y (bu yıl = Eylül Y−1 – Ağustos Y).
    mizan ve dagilim, Bütçe Tablosu sayfasının (çalışma yılı Y−1) tablolarıyla aynıdır; dagilim'e satış
    KDV'sinin "391" satırı eklenir (koşul sağlanırsa)."""
    import butce
    y = int(butce_yili)
    bugun = bugun or date.today()
    olusturma = olusturma or datetime.now().isoformat(timespec="seconds")
    detay = butce.tablo(con, birim, y - 1)
    mizan = [{"kod": r.kod, "ad": r.hesap_adi, **{s: round(float(getattr(r, s)), 2) for s in butce.SUTUNLAR}}
             for r in detay.itertuples()]
    dag, _ = butce.aylik_dagilim(con, birim, y - 1)
    dagilim = [{"kod": r["kod"], "ad": r["hesap_adi"], "a": [round(float(r[a]), 4) for a in butce.AYLAR],
                "kdv": round(float(r["kdv"]), 2)} for _, r in dag.iterrows()]
    satir_391, _ = kdv_dagilim_satiri(con, birim, y)
    if satir_391:
        dagilim.append(satir_391)
    return {
        "tur": "fatura-okuyucu/kayit-ucreti", "surum": SURUM,
        "kimlik": f"{birim}|{y}|{olusturma}",
        "olusturma": olusturma, "kurum": birim, "butceYili": y,
        "sahiplik": SAHIPLIK,
        "mizan": mizan,
        "gider": gider_verisi(con, birim, y - 1, bugun),
        "personel": personel_verisi(con, birim),
        "dagilim": dagilim,
        "digerGelir": [{k: v for k, v in d.items() if k != "tutar"} for d in diger_gelirler(con, birim, y, bugun)],
        "satis": satis_ozeti(con, birim, y, bugun),
        "vukSinir": _vuk_siniri(con, y),    # demirbaş sınırı (VUK md. 313) – sabit kıymet kararındaki tablodan, tek sayı
        "ufeTufe": _ufe_tufe(con),          # son açıklanan ÜFE / TÜFE on iki aylık ortalamaları (BTSO; planlamada öneri – 26.11.2026)
    }


def _vuk_siniri(con, y):
    """Bütçe yılının demirbaş sınırı; tabloda yoksa en yakın önceki yılınki (demirbas.yil_siniri ile aynı kural)."""
    import demirbas
    tablo = demirbas.sinirlar(con)
    sinir = demirbas.yil_siniri(tablo, y)
    if not sinir:
        return None
    return {"yil": y if y in tablo else max((k for k in tablo if k <= y), default=min(tablo)), "sinir": float(sinir)}


def _ufe_tufe(con):
    try:
        import ufe_tufe
        return ufe_tufe.son(con)
    except Exception:
        return None


def json_metni(veri):
    return json.dumps(veri, ensure_ascii=False, indent=1)


def sablon_oku(yol=None):
    """Kayıt Ücreti HTML şablonu (metin) ya da yoksa None."""
    yol = Path(yol) if yol else SABLON_YOLU
    try:
        return yol.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return None


def html_e_gom(sablon, veri):
    """Şablondaki <!--FATURA_VERISI--> yer tutucusunu
    <script id="fatura-verisi" type="application/json">…</script> ile değiştirir.
    JSON içindeki "</" → "<\\/" (betik erken kapanmasın), "<!--" → "\\u003c!--". Yer tutucu yoksa ValueError."""
    if YER_TUTUCU not in sablon:
        raise ValueError("Şablonda <!--FATURA_VERISI--> yer tutucusu yok.")
    metin = json.dumps(veri, ensure_ascii=False).replace("</", "<\\/").replace("<!--", "\\u003c!--")
    return sablon.replace(YER_TUTUCU, f'<script id="fatura-verisi" type="application/json">{metin}</script>', 1)


def dosya_adi(birim, butce_yili, uzanti):
    ad = re.sub(r"[^\w-]+", "_", g.sadelestir(birim).title()).strip("_") or "Kurum"
    return f"Kayit_Ucreti_{ad}_{int(butce_yili)}.{uzanti}"
