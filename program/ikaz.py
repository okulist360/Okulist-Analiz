"""İkaz motoru: olağandışı ya da dikkat çeken alımları bulur.

İkazlar kanıt değil, İNCELEME İŞARETİDİR. Her ikaz bir şiddet (1 sarı, 2 turuncu,
3 kırmızı), tetikleyen kural, açıklama ve olası makul nedenler taşır.
Tutar karşılaştırmaları USD üzerinden yapılır; TL enflasyonu yanıltmasın.
"""

from datetime import datetime

import numpy as np
import pandas as pd
import pandas_ayar  # noqa: F401  (Akıllı Uygulama Denetimi: pyarrow parçalarına gerek kalmasın)

import demirbas
import gruplama as g
import veritabani as vt
from analiz import tl, yuzde

SARI, TURUNCU, KIRMIZI = 1, 2, 3
SIDDET_ADI = {SARI: "🟨 Düşük", TURUNCU: "🟧 Orta", KIRMIZI: "🟥 Yüksek"}

TURLER = {
    "mukerrer": "Mükerrer olabilecek fatura",
    "kapasite": "Kapasiteyi aşan alım",
    "fiyat": "Birim fiyat sapması",
    "yogunlasma": "Tek firmaya bağımlılık",
    "parcali": "Parçalı / sınır altı alım",
    "yilsonu": "Yıl sonu yığılması",
    "yeni_firma": "Yeni firmadan büyük alım",
    "sicrama": "Ani harcama artışı",
    "kullanici": "Kendi kuralım",
    "benzer": "Benzer tutarlı faturalar",
    "ayni_unvan": "Aynı unvan, farklı vergi no",
    "olagandisi": "Olağan dışı miktar / tutar / KDV",
    "ayni_no": "Aynı numaralı kopya fatura",
}
# Faturalar › İkazlı faturalar sekmesinde görünen (tek tek faturalara bağlanan) ikaz türleri
FATURA_TURLERI = ("mukerrer", "fiyat", "parcali", "yeni_firma", "kullanici", "benzer", "olagandisi", "ayni_no")

OLASI = {
    "mukerrer": "aynı tutarda ayrı teslimatlar ya da taksitler; dönemsel sabit bedel (aylık "
                "hizmet, kira); aynı ürünün farklı kişiler için ayrı ayrı faturalanması; "
                "faturanın yanlışlıkla iki kez kesilmesi; mükerrer ödeme riski",
    "yogunlasma": "tek yetkili satıcı ya da yayınevi; anlaşmalı okul kıyafeti / yemek firması; "
                  "uzun süreli sözleşme; rekabetçi teklif alınmaması; ilişkili firma",
    "kapasite": "arıza ya da hasar nedeniyle yenileme; başka kampüs/şube için alım; "
                "kurum bilgilerinin (sınıf, öğrenci, personel) eksik girilmesi; kayıt hatası; "
                "ihtiyaç dışı alım",
    "fiyat": "farklı model ya da özellik (aynı ad, farklı ürün); acil alım; küçük miktar "
             "alımı; nakliye/montaj bedelinin fiyata eklenmesi; fiyatlama hatası",
    "parcali": "farklı teslimatlar için ayrı faturalar; firmanın kendi faturalama düzeni; "
               "yetki/onay sınırının altında kalmak için bölünmüş alım; demirbaş sınırını "
               "aşmamak için bölünmüş fatura",
    "yilsonu": "bütçe dönemi sonu harcaması; planlı yıl sonu alımı; yeni dönem hazırlığı",
    "yeni_firma": "yeni açılan şube/bina; tedarikçi değişikliği; ihale sonucu yeni firma; "
                  "tanıdık/ilişkili firma riski",
    "sicrama": "yeni şube ya da bina; öğrenci sayısında artış; yatırım dönemi; "
               "gruplama değişikliği; olağandışı harcama",
    "kullanici": "kurumun kendi inceleme ölçütüne uyan fatura; olağan bir alım da olabilir, kontrol için listelenir",
    "benzer": "benzer büyüklükte iki ayrı alım; taksit ya da hakediş; mükerrer faturanın tutarı az değiştirilerek ya da "
              "araya gün konarak yeniden kesilmesi",
    "ayni_unvan": "firmanın vergi numarası değişmiş (nevi değişikliği, şube); aynı adlı iki ayrı firma; aynı firmanın "
                  "alımların tek firmada toplanmış görünmemesi için farklı kimlikle fatura kesmesi",
    "olagandisi": "iade (eksi miktar) ya da bedelsiz (sıfır miktar) satır; birim yazım hatası (gram yerine ton); firmanın XML'i "
                  "hatalı üretmesi; değiştirilmiş / sahte fatura",
    "ayni_no": "aynı faturanın ikinci bir kopyası (farklı ETTN ile yeniden gönderilmiş); faturanın iptal edilip aynı numarayla "
               "yeniden kesilmesi; numaranın O / 0, I / 1 gibi karışan harflerle yazılması",
}

# 07.12.2026: olağan dışı satır yükleme sırasında DURDURULMAZ, ikaz listesinde görünür.
STANDART_KDV = (0.0, 1.0, 8.0, 10.0, 18.0, 20.0)
EN_COK_MIKTAR = 1e7               # tek satırda 10 milyon birimden fazlası olağan dışı
EN_COK_TUTAR_TL = 1e9             # tek faturada 1 milyar TL'den fazlası olağan dışı


def belge_no_sade(no):
    """Belge numarası karşılaştırma anahtarı (07.12.2026): büyük harf, boşluk / tire / nokta atılır; karışan harfler
    rakama çevrilir – O → 0, I / l / İ / ı → 1, S → 5 (fişten okunan ya da elle yazılan numara bu harflerle karışabiliyor)."""
    s = "".join(ch for ch in str(no or "").strip() if ch.isalnum())
    s = s.translate(str.maketrans({"O": "0", "o": "0", "I": "1", "l": "1", "İ": "1", "ı": "1", "i": "1", "S": "5", "s": "5"}))
    return s.upper()


def olagandisi_nedenleri(con, uuidler=None, birimler=()):
    """{uuid: [neden metni]} – eksi / sıfır / çok büyük miktarlı satır, standart dışı KDV oranı, çok büyük tutar (iade faturası hariç
    eksi miktar sayılmaz). uuidler verilirse yalnız onlar."""
    kosul, deger = ["f.uuid NOT IN (SELECT uuid FROM fatura_durum)"], []
    if uuidler is not None:
        u = list(uuidler)
        if not u:
            return {}
        kosul.append(f"f.uuid IN ({', '.join('?' for _ in u)})")
        deger += u
    if birimler:
        kosul.append(f"f.birim IN ({', '.join('?' for _ in birimler)})")
        deger += list(birimler)
    sonuc = {}
    for r in con.execute(
            "SELECT f.uuid, COALESCE(f.tip, '') AS tip, f.tl_gider, s.sira, s.mal_adi, s.miktar, s.kdv_orani FROM faturalar f "
            f"LEFT JOIN satirlar s ON s.fatura_uuid = f.uuid WHERE {' AND '.join(kosul)} ORDER BY f.uuid, s.sira", deger):
        n = sonuc.setdefault(r[0], [])
        iade = r[1].upper().endswith("IADE")
        ad = f"{r[3]}. satır" if r[3] is not None else "satır"
        if r[5] is not None:
            if r[5] < 0 and not iade:
                n.append(f"{ad}: eksi miktar ({r[5]:g}) – iade satırı mı?")
            elif r[5] == 0:
                n.append(f"{ad}: sıfır miktar – bedelsiz satır mı?")
            elif r[5] > EN_COK_MIKTAR:
                n.append(f"{ad}: olağan dışı büyük miktar ({r[5]:.3g})")
        if r[6] is not None and (r[6] < 0 or r[6] > 100 or round(float(r[6]), 2) not in STANDART_KDV):
            n.append(f"{ad}: olağan dışı KDV oranı (%{r[6]:g})")
        if r[2] is not None and abs(r[2]) > EN_COK_TUTAR_TL and not any("tutar" in x for x in n):
            n.append(f"fatura tutarı olağan dışı büyük ({r[2]:.3g} TL)")
    return {u: list(dict.fromkeys(n)) for u, n in sonuc.items() if n}


def olagandisi(con, birimler):
    """Olağan dışı miktar / tutar / KDV oranlı faturalar – fatura başına bir ikaz."""
    nedenler = olagandisi_nedenleri(con, birimler=birimler)
    if not nedenler:
        return []
    u = list(nedenler)
    bilgi = {}
    for i in range(0, len(u), 400):
        p = u[i:i + 400]
        for r in con.execute("SELECT f.uuid, f.birim, f.tarih, f.fatura_no, COALESCE(sa.unvan, f.satici_unvan) FROM faturalar f "
                             f"LEFT JOIN saticilar sa ON sa.vkn = f.satici_vkn WHERE f.uuid IN ({', '.join('?' for _ in p)})", p):
            bilgi[r[0]] = r[1:]
    sonuc = []
    for uuid, n in nedenler.items():
        birim, tarih, no, firma = bilgi.get(uuid, (None, None, None, None))
        buyuk = any("büyük" in x or "KDV" in x for x in n)
        sonuc.append(_ikaz(f"olagandisi|{uuid}", "olagandisi", KIRMIZI if buyuk else SARI, birim,
                           f"{(firma or '')[:40]} {no}: olağan dışı satır",
                           f"**{firma or ''}** – {no} ({_g(tarih)}) faturasında: " + "; ".join(n)
                           + ". Fatura yüklendi; faturanın aslıyla karşılaştırın (eksi ve sıfır miktar iade / bedelsiz satır olabilir).",
                           None, tarih, firma, [uuid]))
    return sonuc


def ayni_numarali(con, birimler=(), uuidler=None):
    """Aynı firmanın AYNI numaralı (O/0, I/1, S/5 farkı gözetilmeden) birden çok faturası – ETTN'leri farklı olduğu için ikisi de
    yüklenmiş kopyalar (07.12.2026; tutar sınırı YOK). uuidler verilirse yalnız onları içeren kümeler. Dönen: [[satır]]."""
    kosul, deger = ["f.uuid NOT IN (SELECT uuid FROM fatura_durum)", "COALESCE(f.fatura_no, '') <> ''"], []
    if birimler:
        kosul.append(f"f.birim IN ({', '.join('?' for _ in birimler)})")
        deger += list(birimler)
    kume = {}
    for r in con.execute("SELECT f.uuid, f.birim, f.satici_vkn, COALESCE(sa.unvan, f.satici_unvan) AS firma, f.tarih, f.fatura_no, "
                         "f.kdv_dahil, f.para_birimi, f.tl_gider FROM faturalar f LEFT JOIN saticilar sa ON sa.vkn = f.satici_vkn "
                         f"WHERE {' AND '.join(kosul)}", deger):
        kume.setdefault((r[2], belge_no_sade(r[5])), []).append(dict(zip(
            ("uuid", "birim", "vkn", "firma", "tarih", "fatura_no", "tutar", "para", "tl_gider"), r)))
    secili = set(uuidler) if uuidler is not None else None
    return [k for k in kume.values() if len(k) > 1 and (secili is None or any(x["uuid"] in secili for x in k))]


def ayni_no(con, birimler):
    sonuc = []
    for k in ayni_numarali(con, birimler):
        k = sorted(k, key=lambda x: (x["tarih"] or "", x["uuid"]))
        ilk = k[0]
        fazla = sum(x["tl_gider"] or 0 for x in k[1:])
        sonuc.append(_ikaz(f"ayni_no|{ilk['vkn']}|{belge_no_sade(ilk['fatura_no'])}", "ayni_no", KIRMIZI, ilk["birim"],
                           f"{(ilk['firma'] or ilk['vkn'] or '')[:40]}: {ilk['fatura_no']} numaralı fatura {len(k)} kez yüklü",
                           f"**{ilk['firma'] or ilk['vkn']}** firmasının **{ilk['fatura_no']}** numaralı faturası farklı fatura kimliğiyle (ETTN) "
                           f"{len(k)} kez yüklenmiş: " + ", ".join(f"{x['fatura_no']} ({_g(x['tarih'])}, {tl(x['tutar'], 2)} {x['para']})" for x in k)
                           + f". Biri dışındakiler kopyaysa fazla gider {tl(fazla)} TL – kopyayı “Reddedilen / iptal” olarak işaretleyin.",
                           None, ilk["tarih"], ilk["firma"], [x["uuid"] for x in k]))
    return sonuc

# Kapasite ölçüleri (Kurum Bilgileri sayfasındaki alanlardan)
OLCU_ADLARI = {
    "sınıf": "sınıf sayısı", "öğrenci": "öğrenci sayısı", "öğretmen": "öğretmen sayısı",
    "personel": "toplam personel (öğretmen + idari/destek)",
    "öğrenci+personel": "öğrenci + toplam personel",
}

DISARIDA = {g.ENERJI, g.ILETISIM, g.FINANS, g.KIRA, g.VERGI}
MAL_GRUPLARI = {g.DEMIRBAS, g.KIRTASIYE, g.TEMIZLIK, g.GIYIM, g.YEME}
MAL_ALT_GRUPLARI = {
    "Elektrik Malzemeleri & Tesisatı", "Sıhhi Tesisat & Mekanik", "Hırdavat & Nalburiye",
    "Yapı & Tadilat Malzemeleri", "Eğitim Materyali & Oyuncak", "Spor Malzemeleri",
    "Laboratuvar & Deney Malzemeleri", "Promosyon Ürünleri", "Akaryakıt",
}


ILGILI_EN_COK = 1000      # ikaz başına saklanan ilgili fatura sayısı (dönem ikazlarında çok fatura olabilir)


_ISO_GUN = __import__("re").compile(r"(\d{4})-(\d{2})-(\d{2})")


def _g(tarih):
    """Tarih alanından gelen tek değer: ISO gün (2026-10-20, saatli de olabilir) → 20.10.2026; başka her şey olduğu gibi (15.12.2026).
    Yalnız tarih değerine uygulanır – belge numarası / firma adı içindeki 2026-10-20 benzeri kalıba dokunulmaz (not 15.12.2026)."""
    m = _ISO_GUN.fullmatch(str(tarih)[:10]) if tarih is not None else None
    return f"{m.group(3)}.{m.group(2)}.{m.group(1)}" if m else tarih


def tarih_donem(seri):
    """İkaz tablosunun “Tarih/Dönem” değeri iki sütuna (15.12.2026: ekranda ISO görünüyordu):
    gün (2025-09-04) → Tarih sütununda gerçek tarih (ekranda 04.09.2025, sıralama kronolojik); gün olmayan dönem değeri Dönem sütununda
    metin – ay “2025-12” → “12.2025”, “2023–2025” / “2025” olduğu gibi; takvimde olmayan gün de metin kalır. Dönen: (tarih, donem) Series."""
    import re as _re
    s = pd.Series(seri, dtype=object).map(lambda x: None if x is None or (isinstance(x, float) and pd.isna(x)) else str(x))
    tarih = pd.to_datetime(s.map(lambda x: x[:10] if x and _re.fullmatch(r"\d{4}-\d{2}-\d{2}", x[:10]) else None),
                           format="%Y-%m-%d", errors="coerce")
    donem = s.where(tarih.isna(), None).map(lambda x: f"{x[5:7]}.{x[:4]}" if x and _re.fullmatch(r"\d{4}-\d{2}", x) else x)
    return tarih, donem


def _ikaz(anahtar, tur, siddet, birim, baslik, aciklama, tutar_usd=None, tarih=None, firma=None, faturalar=(), ilgili=()):
    """faturalar: ikazın bağlı olduğu faturaların UUID'leri (Faturalar › İkazlı faturalar sekmesi için).
    ilgili: ikazın hesabına giren öbür faturalar (fiyat sapmasında karşılaştırılan alımlar, dönem ikazlarında dönemin faturaları);
    ikaz ayrıntısında listelenir, faturayı “ikazlı” saymaz (istek 04.12.2026)."""
    ana = list(dict.fromkeys(str(u) for u in faturalar if u))
    return {
        "anahtar": anahtar, "tur": tur, "siddet": siddet, "birim": birim, "baslik": baslik,
        "aciklama": aciklama, "olasi": OLASI[tur], "usd": tutar_usd, "tarih": tarih, "firma": firma,
        "faturalar": ",".join(ana),
        "ilgili": ",".join(list(dict.fromkeys(str(u) for u in ilgili if u and str(u) not in ana))[:ILGILI_EN_COK]),
    }


def _satirlar(con, birimler):
    kosul, deger = ["s.analiz = 1", "s.usd_net_tutar IS NOT NULL"], []
    if birimler:
        kosul.append(f"s.birim IN ({', '.join('?' for _ in birimler)})")
        deger += list(birimler)
    return pd.read_sql_query(
        "SELECT s.fatura_uuid, s.tarih, s.birim, s.satici_vkn, sa.unvan AS firma, f.fatura_no, "
        "s.mal_adi, s.grup, s.alt_grup, s.miktar, s.birim_adi, s.tl_net_tutar AS tl, "
        "s.usd_net_tutar AS usd FROM satirlar s JOIN faturalar f ON f.uuid = s.fatura_uuid "
        "LEFT JOIN saticilar sa ON sa.vkn = s.satici_vkn "
        f"WHERE {' AND '.join(kosul)}", con, params=deger)


# ------------------------------------------------------------------ kapasite
def olcu_degeri(bilgi, olcu):
    s = {k: (bilgi.get(k) or 0) for k in ("sinif", "ogrenci", "ogretmen", "personel")}
    return {
        "sınıf": s["sinif"], "öğrenci": s["ogrenci"], "öğretmen": s["ogretmen"],
        "personel": s["ogretmen"] + s["personel"],
        "öğrenci+personel": s["ogrenci"] + s["ogretmen"] + s["personel"],
    }.get(olcu, 0)


def kapasite(con, df):
    """Faydalı ömür içinde alınan adet, o yılın kurum bilgisine göre kapasiteyi aşıyor mu?"""
    bilgiler = vt.kurum_bilgileri(con, belgeden=True)
    kurallar = con.execute("SELECT alt_grup, olcu, katsayi, omur FROM kapasite_kurallari").fetchall()
    sonuc = []
    if df.empty or not bilgiler:
        return sonuc
    df = df.assign(yil=df["tarih"].str.slice(0, 4).astype(int),
                   adet=df["miktar"].fillna(0) * df["usd"].apply(lambda v: -1 if v < 0 else 1))
    for birim in sorted({b for b, _ in bilgiler}):
        b = df[df["birim"] == birim]
        if b.empty:
            continue
        for alt, olcu, katsayi, omur in kurallar:
            a = b[b["alt_grup"] == alt]
            if a.empty:
                continue
            omur, katsayi = int(omur or 5), float(katsayi or 1)
            yillik = a.groupby("yil")["adet"].sum()
            usd_yillik = a.groupby("yil")["usd"].sum()
            en_kotu = None
            for y in range(int(yillik.index.min()), int(yillik.index.max()) + 1):
                bilgi, bilgi_yili = vt.kurum_bilgisi(bilgiler, birim, y)
                kap = olcu_degeri(bilgi, olcu) * katsayi if bilgi else 0
                if kap <= 0:
                    continue
                pencere = range(y - omur + 1, y + 1)
                miktar = sum(yillik.get(p, 0) for p in pencere)
                oran = miktar / kap
                if en_kotu is None or oran > en_kotu[0]:
                    en_kotu = (oran, y, miktar, sum(usd_yillik.get(p, 0) for p in pencere),
                               kap, bilgi_yili)
            if not en_kotu or en_kotu[0] <= 1.0:
                continue
            oran, y, miktar, usd, kap, bilgi_yili = en_kotu
            siddet = KIRMIZI if oran >= 2 else TURUNCU if oran >= 1.5 else SARI
            bas = max(y - omur + 1, int(yillik.index.min()))
            kaynak = f"{bilgi_yili} yılı kurum bilgisi" + (
                "" if bilgi_yili == y else f"; {y} için girilmediğinden")
            sonuc.append(_ikaz(
                f"kapasite|{birim}|{alt}|{y}", "kapasite", siddet, birim,
                f"{alt}: {tl(miktar)} adet, kapasitenin {tl(oran, 1)} katı",
                f"{bas}–{y} döneminde ({omur} yıllık faydalı ömür içinde) {birim} için "
                f"{tl(miktar)} adet **{alt}** alınmış. Kapasite {tl(kap)} "
                f"({OLCU_ADLARI.get(olcu, olcu)} × {tl(katsayi, 1)}; {kaynak}). Alım, kapasitenin "
                f"**{tl(oran, 1)} katı**.", usd, f"{bas}–{y}",
                ilgili=a.loc[a["yil"].between(bas, y), "fatura_uuid"].unique()))
    return sonuc


# --------------------------------------------------------------- fiyat sapması
def fiyat(con, df, en_az_tl=5000.0):
    sonuc = []
    a = df[(df["miktar"] > 0) & (df["usd"] > 0) & (~df["grup"].isin(DISARIDA))].copy()
    if a.empty:
        return sonuc
    ad = a["mal_adi"].map(g.anahtar)
    # "KİTAP", "MALZEME" gibi genel adlar ve götürü hizmetler karşılaştırılmaz
    genel = ad.str.contains(
        r"online|muhtelif|cesitli|malzeme|materyal|hizmet|bedel|urun|gelir|fark|yonetim|/",
        regex=True)
    mal = a["grup"].isin(MAL_GRUPLARI) | a["alt_grup"].isin(MAL_ALT_GRUPLARI)
    a = a[(ad.str.split().str.len() >= 2) & (ad.str.len() >= 10) & ~genel & mal].copy()
    if a.empty:
        return sonuc
    a["anahtar"] = a["mal_adi"].map(g.anahtar) + "|" + a["birim_adi"].fillna("")
    a["birim_usd"] = a["usd"] / a["miktar"]
    say = a.groupby("anahtar")["fatura_uuid"].nunique()
    a = a[a["anahtar"].isin(say[say >= 4].index)]
    alimlar = a.groupby("anahtar")["fatura_uuid"].unique()     # ortancanın hesaplandığı bütün alımlar (ikaz ayrıntısında)
    medyan = a.groupby("anahtar")["birim_usd"].median()
    a["medyan"] = a["anahtar"].map(medyan)
    a["oran"] = a["birim_usd"] / a["medyan"]
    a = a[(a["oran"] >= 1.6) & (a["tl"] >= en_az_tl)]
    a["fazla_usd"] = a["usd"] - a["medyan"] * a["miktar"]
    for r in a.sort_values("fazla_usd", ascending=False).head(300).itertuples():
        siddet = KIRMIZI if r.oran >= 3 else TURUNCU if r.oran >= 2 else SARI
        sonuc.append(_ikaz(
            f"fiyat|{r.fatura_uuid}|{r.mal_adi}", "fiyat", siddet, r.birim,
            f"{r.mal_adi[:70]}: birim fiyat ortancanın {tl(r.oran, 1)} katı",
            f"{_g(r.tarih)} tarihli {r.fatura_no} numaralı faturada ({r.firma}) {tl(r.miktar, 2)} "
            f"{r.birim_adi or 'adet'} **{r.mal_adi}** birim başına {tl(r.birim_usd, 2)} USD'ye "
            f"alınmış. Aynı kalemin bütün alımlarındaki ortanca fiyat {tl(r.medyan, 2)} USD. "
            f"Ortancaya göre yaklaşık {tl(r.fazla_usd)} USD fazla ödenmiş.",
            r.usd, r.tarih, r.firma, [r.fatura_uuid], ilgili=alimlar.get(r.anahtar, ())))
    return sonuc


# ------------------------------------------------------------ parçalı alım
def parcali(con, df):
    sonuc = []
    if df.empty:
        return sonuc
    # Faturanın baskın grubu (yemek, enerji gibi düzenli faturalar dışarıda)
    fg = df.groupby(["fatura_uuid", "grup"])["usd"].sum().reset_index()
    baskin = fg.sort_values("usd").groupby("fatura_uuid").tail(1).set_index("fatura_uuid")["grup"]
    fat = df.groupby(["fatura_uuid", "tarih", "birim", "satici_vkn", "firma", "fatura_no"]).agg(
        usd=("usd", "sum"), tl=("tl", "sum")).reset_index()
    fat["baskin"] = fat["fatura_uuid"].map(baskin)
    fat = fat[~fat["baskin"].isin(DISARIDA | {g.YEME})]
    gun = fat.groupby(["birim", "satici_vkn", "firma", "tarih"]).agg(
        adet=("fatura_uuid", "count"), usd=("usd", "sum"), tl=("tl", "sum"),
        nolar=("fatura_no", lambda s: ", ".join(s)), uuidler=("fatura_uuid", list)).reset_index()
    gun = gun[(gun["adet"] >= 3) & (gun["usd"] >= 1000)]
    for r in gun.itertuples():
        siddet = TURUNCU if r.adet >= 5 or r.usd >= 10000 else SARI
        sonuc.append(_ikaz(
            f"parcali|{r.birim}|{r.satici_vkn}|{r.tarih}", "parcali", siddet, r.birim,
            f"{r.firma[:50]}: aynı gün {r.adet} fatura",
            f"{_g(r.tarih)} günü {r.birim} için **{r.firma}** firmasından {r.adet} ayrı fatura "
            f"kesilmiş; toplam {tl(r.tl)} TL ({tl(r.usd)} USD). Faturalar: {r.nolar}.",
            r.usd, r.tarih, r.firma, r.uuidler))

    # Demirbaş sınırının hemen altında kalan birim fiyatlar
    tablo = demirbas.sinirlar(con)
    d = df[(df["grup"] == g.DEMIRBAS) & (df["miktar"] > 0) & (df["tl"] > 0)].copy()
    if not d.empty and tablo:
        d["sinir"] = [demirbas.tarih_siniri(tablo, t, u) for t, u in zip(d["tarih"], d["fatura_uuid"])]
        d["birim_tl"] = d["tl"] / d["miktar"]
        d = d[(d["birim_tl"] >= 0.9 * d["sinir"]) & (d["birim_tl"] < d["sinir"]) & (d["tl"] >= 20000)]
        for r in d.itertuples():
            sonuc.append(_ikaz(
                f"sinir|{r.fatura_uuid}|{r.mal_adi}", "parcali", SARI, r.birim,
                f"{r.mal_adi[:60]}: birim fiyat demirbaş sınırının hemen altında",
                f"{_g(r.tarih)} tarihli {r.fatura_no} numaralı faturada **{r.mal_adi}** birim fiyatı "
                f"{tl(r.birim_tl, 2)} TL; o yılın VUK 313 sınırı {tl(r.sinir)} TL. "
                f"{tl(r.miktar)} adet, toplam {tl(r.tl)} TL. Takım halinde kullanılan "
                "mallarsa birlikte değerlendirilmesi gerekebilir.", r.usd, r.tarih, r.firma, [r.fatura_uuid]))
    return sonuc


# ------------------------------------------------------------ yıl sonu
def yilsonu(con, df):
    sonuc = []
    gruplar = {g.DEMIRBAS, g.KIRTASIYE, g.EGITIM, g.TAMIR, g.REKLAM, g.ORGANIZASYON}
    a = df[df["grup"].isin(gruplar)].copy()
    if a.empty:
        return sonuc
    a["yil"], a["ay"] = a["tarih"].str.slice(0, 4), a["tarih"].str.slice(5, 7)
    kapsam = df.assign(yil=df["tarih"].str.slice(0, 4), ay=df["tarih"].str.slice(5, 7)) \
        .groupby(["birim", "yil"])["ay"].nunique()
    for (birim, yil, grup), p in a.groupby(["birim", "yil", "grup"]):
        if kapsam.get((birim, yil), 0) < 12:
            continue
        yillik = p["usd"].sum()
        aralik = p.loc[p["ay"] == "12", "usd"].sum()
        if yillik <= 0 or aralik < 5000:
            continue
        kat = aralik / (yillik / 12)
        if kat < 3:
            continue
        siddet = TURUNCU if kat >= 5 else SARI
        sonuc.append(_ikaz(
            f"yilsonu|{birim}|{yil}|{grup}", "yilsonu", siddet, birim,
            f"{grup}: {yil} Aralık harcaması aylık ortalamanın {tl(kat, 1)} katı",
            f"{birim} için {yil} yılında **{grup}** harcamasının {yuzde(aralik / yillik * 100)} "
            f"kadarı Aralık ayında yapılmış ({tl(aralik)} USD; aylık ortalama {tl(yillik / 12)} USD).",
            aralik, f"{yil}-12", ilgili=p.loc[p["ay"] == "12", "fatura_uuid"].unique()))
    return sonuc


# ------------------------------------------------------------ yeni firma
def yeni_firma(con, df):
    sonuc = []
    if df.empty:
        return sonuc
    a = df.assign(gun=pd.to_datetime(df["tarih"]))
    ilk_veri = a.groupby("birim")["gun"].transform("min")
    ilk = a.groupby(["birim", "satici_vkn"])["gun"].transform("min")
    # Verinin ilk 90 gününde görülen firmalar "yeni" sayılmaz; ilk 30 günlük alım toplanır
    a = a[((ilk - ilk_veri).dt.days >= 90) & ((a["gun"] - ilk).dt.days <= 30)]
    toplam = a.groupby(["birim", "satici_vkn"])["usd"].sum()
    for (birim, vkn), usd in toplam[toplam >= 5000].items():
        ilk_ay = a[(a["birim"] == birim) & (a["satici_vkn"] == vkn)]
        ilk_tarih = ilk_ay["tarih"].min()
        siddet = KIRMIZI if usd >= 50000 else TURUNCU if usd >= 20000 else SARI
        firma = ilk_ay["firma"].iloc[0] or vkn
        gruplar = ilk_ay.groupby("grup")["usd"].sum().sort_values(ascending=False)
        sonuc.append(_ikaz(
            f"yeni|{birim}|{vkn}", "yeni_firma", siddet, birim,
            f"{firma[:50]}: ilk 30 günde {tl(usd)} USD",
            f"**{firma}** {birim} için ilk faturasını {_g(ilk_tarih)} tarihinde kesmiş. İlk 30 günde "
            f"{ilk_ay['fatura_uuid'].nunique()} fatura, {tl(ilk_ay['tl'].sum())} TL "
            f"({tl(usd)} USD). Gruplar: " + ", ".join(gruplar.index[:3]) + ".",
            usd, ilk_tarih, firma, ilk_ay["fatura_uuid"].unique()))
    return sonuc


# ------------------------------------------------------------ ani sıçrama
def sicrama(con, df):
    sonuc = []
    if df.empty:
        return sonuc
    a = df.assign(yil=df["tarih"].str.slice(0, 4), ay=df["tarih"].str.slice(5, 7))
    kapsam = a.groupby(["birim", "yil"])["ay"].nunique()
    yg = a.groupby(["birim", "grup", "yil"])["usd"].sum()
    for (birim, grup), seri in yg.groupby(level=[0, 1]):
        seri = seri.droplevel([0, 1]).sort_index()
        yillar = [y for y in seri.index if kapsam.get((birim, y), 0) >= 10]
        for once, sonra in zip(yillar, yillar[1:]):
            if int(sonra) - int(once) != 1:
                continue
            t0, t1 = seri[once], seri[sonra]
            # Önceki yıl çok küçükse oran yanıltır (ör. 100 USD -> 10.000 USD)
            if t0 < 5000 or t1 - t0 < 25000:
                continue
            kat = t1 / t0
            if kat < 2.5:
                continue
            siddet = KIRMIZI if kat >= 4 else TURUNCU
            sonuc.append(_ikaz(
                f"sicrama|{birim}|{grup}|{sonra}", "sicrama", siddet, birim,
                f"{grup}: {sonra} yılında {tl(kat, 1)} kat artış",
                f"{birim} için **{grup}** harcaması {once} yılında {tl(t0)} USD iken {sonra} "
                f"yılında {tl(t1)} USD olmuş (dolar bazında {tl(kat, 1)} kat).",
                t1 - t0, sonra, ilgili=a.loc[(a["birim"] == birim) & (a["grup"] == grup) & (a["yil"] == sonra), "fatura_uuid"].unique()))
    return sonuc


# ------------------------------------------ yeniden kesilmiş olabilecek faturalar
def yeniden_anahtar(once_uuid, sonra_uuid):
    """Kullanıcı 'ikisi de geçerli' dediğinde çift bu anahtarla ikaz_durum'a yazılır (listeden çıkar)."""
    return f"yeniden|{once_uuid}|{sonra_uuid}"


def yeniden_kesilenler(con, birimler=(), gun=20, en_az_tl=1000.0):
    """Reddedilip (ya da iptal edilip) yeniden kesilmiş olabilecek fatura çiftleri.

    XML'de faturanın kabul / red bilgisi bulunmaz; bu liste yalnız bir öneridir. Ölçüt: aynı firma,
    aynı kurum/şube, kalemleri ve tutarları birebir aynı iki fatura, en çok `gun` gün arayla. Aynı
    içerikte 90 gün içinde ikiden çok fatura varsa bu düzenli (tekrarlayan) alım sayılır ve listelenmez.
    Çiftten biri zaten işaretliyse listelenmez. Dönen: DataFrame (önce, sonra bilgileriyle)."""
    kosul, deger = ["COALESCE(f.tip, '') NOT LIKE '%IADE'", "f.tl_gider >= ?"], [en_az_tl]
    if birimler:
        kosul.append(f"f.birim IN ({', '.join('?' for _ in birimler)})")
        deger += list(birimler)
    df = pd.read_sql_query(
        "SELECT f.uuid, f.fatura_no, f.tarih, f.satici_vkn, COALESCE(sa.unvan, f.satici_unvan) AS firma, "
        "f.birim, f.senaryo, ROUND(f.tl_gider, 2) AS tutar, "
        "(SELECT group_concat(mal_adi || '~' || ROUND(net_tutar, 2), '|') FROM "
        " (SELECT mal_adi, net_tutar FROM satirlar s WHERE s.fatura_uuid = f.uuid ORDER BY sira)) AS kalemler, "
        "(SELECT COUNT(*) FROM satirlar s WHERE s.fatura_uuid = f.uuid) AS kalem_sayisi, "
        "(SELECT durum FROM fatura_durum d WHERE d.uuid = f.uuid) AS durum "
        "FROM faturalar f LEFT JOIN saticilar sa ON sa.vkn = f.satici_vkn "
        f"WHERE {' AND '.join(kosul)} ORDER BY f.tarih, f.fatura_no", con, params=deger)
    sutunlar = ["firma", "birim", "tutar", "kalem_sayisi", "gun_farki",
                "once_uuid", "once_no", "once_tarih", "once_senaryo", "sonra_uuid", "sonra_no", "sonra_tarih"]
    if df.empty:
        return pd.DataFrame(columns=sutunlar)
    df["gun"] = pd.to_datetime(df["tarih"])
    gecerli_sayilan = {a for a, in con.execute("SELECT anahtar FROM ikaz_durum WHERE anahtar LIKE 'yeniden|%'")}
    kayit = []
    for _, p in df.groupby(["satici_vkn", "birim", "tutar", "kalemler"], dropna=False):
        if len(p) < 2:
            continue
        p = p.sort_values(["gun", "fatura_no"]).reset_index(drop=True)
        for i in range(len(p) - 1):
            a, b = p.iloc[i], p.iloc[i + 1]
            fark = (b["gun"] - a["gun"]).days
            if fark > gun:
                continue
            komsu = p[(p["gun"] - a["gun"]).abs().dt.days <= 90]
            if len(komsu) > 2 or a["durum"] or b["durum"] or yeniden_anahtar(a["uuid"], b["uuid"]) in gecerli_sayilan:
                continue
            kayit.append({"firma": a["firma"], "birim": a["birim"], "tutar": a["tutar"],
                          "kalem_sayisi": int(a["kalem_sayisi"]), "gun_farki": fark,
                          "once_uuid": a["uuid"], "once_no": a["fatura_no"], "once_tarih": a["tarih"],
                          "once_senaryo": a["senaryo"], "sonra_uuid": b["uuid"], "sonra_no": b["fatura_no"],
                          "sonra_tarih": b["tarih"]})
    return pd.DataFrame(kayit, columns=sutunlar).sort_values("tutar", ascending=False).reset_index(drop=True)


# ------------------------------------------------------------ mükerrer fatura
def mukerrer(con, birimler, gun=10, en_az_tl=2500.0):
    """Aynı firmadan, aynı kurum için, aynı tutarda (KDV dahil) ve en çok `gun` gün
    arayla kesilmiş faturalar. Aynı fatura numarası zaten ikinci kez yüklenmez; burada
    aranan, numarası farklı ama tutarı aynı olan faturalardır."""
    kosul, deger = ["COALESCE(f.tip, '') NOT LIKE '%IADE'", "f.kdv_dahil * COALESCE(f.kur, 1) >= ?",
                    "f.uuid NOT IN (SELECT uuid FROM fatura_durum)"], [en_az_tl]
    if birimler:
        kosul.append(f"f.birim IN ({', '.join('?' for _ in birimler)})")
        deger += list(birimler)
    df = pd.read_sql_query(
        "SELECT f.uuid, f.birim, f.satici_vkn, sa.unvan AS firma, f.tarih, f.fatura_no, f.para_birimi, "
        "ROUND(f.kdv_dahil, 2) AS tutar, f.tl_gider, f.usd_kur FROM faturalar f "
        "LEFT JOIN saticilar sa ON sa.vkn = f.satici_vkn "
        f"WHERE {' AND '.join(kosul)} ORDER BY f.birim, f.satici_vkn, tutar, f.tarih", con, params=deger)
    sonuc = []
    if df.empty:
        return sonuc
    df["gun"] = pd.to_datetime(df["tarih"])
    anahtar = ["birim", "satici_vkn", "para_birimi", "tutar"]
    df = df[df.duplicated(anahtar, keep=False)]
    for (birim, vkn, para, tutar), p in df.groupby(anahtar):
        # Art arda gelen faturalar arasındaki boşluk `gun` günü aşınca yeni küme başlar
        kume = (p["gun"].diff().dt.days.fillna(0) > gun).cumsum()
        for _, k in p.groupby(kume):
            if len(k) < 2:
                continue
            kur = k["usd_kur"].iloc[0]
            fazla_tl = k["tl_gider"].iloc[1:].sum()
            fazla_usd = fazla_tl / kur if kur else None
            ayni_gun = k["tarih"].nunique() == 1
            if fazla_usd is not None and fazla_usd >= 10000:
                siddet = KIRMIZI
            elif fazla_usd is not None and fazla_usd >= 2000:
                siddet = TURUNCU
            else:
                siddet = SARI
            firma = k["firma"].iloc[0] or vkn
            aralik = "aynı gün" if ayni_gun else f"{_g(k['tarih'].min())} – {_g(k['tarih'].max())} arasında"
            sonuc.append(_ikaz(
                f"mukerrer|{birim}|{vkn}|{tutar}|{k['tarih'].min()}", "mukerrer", siddet, birim,
                f"{firma[:45]}: {len(k)} faturada aynı tutar ({tl(tutar, 2)} {para})",
                f"**{firma}** {birim} için {aralik} KDV dahil **{tl(tutar, 2)} {para}** tutarında "
                f"{len(k)} ayrı fatura kesmiş: "
                + ", ".join(f"{r.fatura_no} ({_g(r.tarih)})" for r in k.itertuples())
                + f". Bunlardan biri dışındakiler mükerrerse fazla gider {tl(fazla_tl)} TL"
                + (f" ({tl(fazla_usd)} USD)." if fazla_usd is not None else "."),
                fazla_usd, k["tarih"].min(), firma, k["uuid"]))
    return sonuc


# ------------------------------------------------------------ tek firmaya bağımlılık
def yogunlasma(con, df, en_az_usd=50000.0, pay=0.8):
    """Bir kurumun bir gider grubundaki harcamasının büyük kısmı tek firmaya gidiyorsa."""
    sonuc = []
    a = df[~df["grup"].isin(DISARIDA)]
    if a.empty:
        return sonuc
    firma = a.groupby(["birim", "grup", "satici_vkn"]).agg(
        usd=("usd", "sum"), unvan=("firma", "first"), fatura=("fatura_uuid", "nunique")).reset_index()
    toplam = firma.groupby(["birim", "grup"])["usd"].transform("sum")
    sayi = firma.groupby(["birim", "grup"])["satici_vkn"].transform("count")
    firma = firma.assign(toplam=toplam, oran=firma["usd"] / toplam, firma_sayisi=sayi)
    for r in firma[(firma["oran"] >= pay) & (firma["usd"] >= en_az_usd)].itertuples():
        siddet = TURUNCU if r.usd >= 250000 else SARI
        unvan = r.unvan or r.satici_vkn
        sonuc.append(_ikaz(
            f"yogunlasma|{r.birim}|{r.grup}|{r.satici_vkn}", "yogunlasma", siddet, r.birim,
            f"{r.grup}: harcamanın {yuzde(r.oran * 100, 0)} kadarı tek firmadan",
            f"{r.birim} için **{r.grup}** harcamasının {yuzde(r.oran * 100)} kadarı "
            f"**{unvan}** firmasına gitmiş: {tl(r.usd)} USD, {r.fatura} fatura "
            f"(grubun toplamı {tl(r.toplam)} USD, {r.firma_sayisi} firma).",
            r.usd, "tüm dönem", unvan,
            ilgili=a.loc[(a["birim"] == r.birim) & (a["grup"] == r.grup) & (a["satici_vkn"] == r.satici_vkn), "fatura_uuid"].unique()))
    return sonuc


# ------------------------------------------------------------ eşiklerin hemen dışında kalanlar
def benzer(con, birimler, gun=30, oran=0.01, en_az_tl=10000.0, duzenli=4):
    """Mükerrer ikazının (birebir aynı tutar, en çok 10 gün) kaçırdıkları: aynı firma ve kurum, tutarı en çok %1 farklı
    iki fatura, en çok `gun` gün arayla; ya da tutarı aynı ama 11–`gun` gün arayla. Düzenli tekrarlayan alımlar
    (aynı firmadan çevredeki 90 günde `duzenli`'den fazla fatura) sayılmaz. Şiddet: düşük."""
    kosul, deger = ["COALESCE(f.tip, '') NOT LIKE '%IADE'", "f.tl_gider >= ?",
                    "f.uuid NOT IN (SELECT uuid FROM fatura_durum)"], [en_az_tl]
    if birimler:
        kosul.append(f"f.birim IN ({', '.join('?' for _ in birimler)})")
        deger += list(birimler)
    df = pd.read_sql_query(
        "SELECT f.uuid, f.birim, f.satici_vkn, COALESCE(sa.unvan, f.satici_unvan) AS firma, f.tarih, f.fatura_no, "
        "f.tl_gider AS tutar, f.usd_kur FROM faturalar f LEFT JOIN saticilar sa ON sa.vkn = f.satici_vkn "
        f"WHERE {' AND '.join(kosul)}", con, params=deger)
    sonuc = []
    if df.empty:
        return sonuc
    df["gun"] = pd.to_datetime(df["tarih"])
    df["gun_no"] = (df["gun"] - pd.Timestamp("2000-01-01")).dt.days
    # 27.11.2026: satır satır iloc + her çiftte tablo süzgeci aynı firmadan çok fatura gelince saniyeler
    # sürüyordu; diziler bir kez çıkarılır, ±45 günlük çevre sıralı gün listesinde ikili aramayla sayılır (sonuç aynı).
    import bisect as _bisect
    for (birim, vkn), p in df.groupby(["birim", "satici_vkn"]):
        if len(p) < 2:
            continue
        p = p.sort_values("tutar").reset_index(drop=True)
        tutar, gun_no, uuid = p["tutar"].tolist(), p["gun_no"].tolist(), p["uuid"].tolist()
        sirali_gun = sorted(gun_no)
        gorulen = set()
        for i in range(len(p) - 1):
            for j in range(i + 1, len(p)):
                if (tutar[j] - tutar[i]) / tutar[j] > oran:
                    break
                fark = abs(gun_no[j] - gun_no[i])
                ayni = round(tutar[i], 2) == round(tutar[j], 2)
                if fark > gun or (ayni and fark <= 10) or uuid[i] in gorulen or uuid[j] in gorulen:
                    continue
                g1, g2 = min(gun_no[i], gun_no[j]), max(gun_no[i], gun_no[j])
                if _bisect.bisect_right(sirali_gun, g2 + 45) - _bisect.bisect_left(sirali_gun, g1 - 45) > duzenli:
                    continue
                a, b = p.iloc[i], p.iloc[j]
                ilk, son = (a, b) if a["gun"] <= b["gun"] else (b, a)
                gorulen.update([a["uuid"], b["uuid"]])
                usd = son["tutar"] / son["usd_kur"] if son["usd_kur"] else None
                sonuc.append(_ikaz(
                    f"benzer|{ilk['uuid']}|{son['uuid']}", "benzer", SARI, birim,
                    f"{(ilk['firma'] or vkn)[:45]}: {fark} gün arayla benzer tutar ({tl(ilk['tutar'])} / {tl(son['tutar'])} TL)",
                    f"**{ilk['firma'] or vkn}** {birim} için {_g(ilk['tarih'])} tarihli {ilk['fatura_no']} ({tl(ilk['tutar'], 2)} TL) ve "
                    f"{_g(son['tarih'])} tarihli {son['fatura_no']} ({tl(son['tutar'], 2)} TL) faturalarını kesmiş: tutar farkı "
                    f"{tl(abs(son['tutar'] - ilk['tutar']), 2)} TL, {fark} gün arayla.",
                    usd, ilk["tarih"], ilk["firma"], [ilk["uuid"], son["uuid"]]))
    return sorted(sonuc, key=lambda x: -(x["usd"] or 0))[:200]


def ayni_unvan(con, birimler):
    """Aynı unvanla (yazım farkları giderilerek) birden çok vergi numarasından fatura kesilmişse."""
    kosul, deger = "", []
    if birimler:
        kosul, deger = f" AND f.birim IN ({', '.join('?' for _ in birimler)})", list(birimler)
    df = pd.read_sql_query(
        "SELECT f.satici_vkn AS vkn, COALESCE(sa.unvan, f.satici_unvan) AS firma, MIN(f.birim) AS birim, COUNT(*) AS fatura, "
        "SUM(f.tl_gider) AS tl, SUM(f.tl_gider / f.usd_kur) AS usd, MIN(f.tarih) AS ilk, GROUP_CONCAT(f.uuid) AS uuidler FROM faturalar f "
        "LEFT JOIN saticilar sa ON sa.vkn = f.satici_vkn WHERE f.uuid NOT IN (SELECT uuid FROM fatura_durum)"
        f"{kosul} GROUP BY f.satici_vkn", con, params=deger)
    sonuc = []
    if df.empty:
        return sonuc
    df = df[~df["vkn"].astype(str).str.startswith("ad:")]
    df["anahtar"] = df["firma"].fillna("").map(g.anahtar)
    for anahtar, p in df[df["anahtar"].str.len() >= 8].groupby("anahtar"):
        if p["vkn"].nunique() < 2:
            continue
        p = p.sort_values("tl", ascending=False)
        sonuc.append(_ikaz(
            f"unvan|{anahtar}|{'|'.join(sorted(p['vkn']))}", "ayni_unvan", SARI, p["birim"].iloc[0],
            f"{p['firma'].iloc[0][:50]}: {p['vkn'].nunique()} farklı vergi no",
            f"**{p['firma'].iloc[0]}** unvanıyla {p['vkn'].nunique()} farklı vergi / kimlik numarasından fatura kesilmiş: "
            + "; ".join(f"{r.vkn} ({r.fatura} fatura, {tl(r.tl)} TL)" for r in p.itertuples())
            + ". Firma toplamları ve tek firmaya bağımlılık hesabı bu numaraları ayrı firma sayar.",
            float(p["usd"].sum()) if p["usd"].notna().any() else None, p["ilk"].min(), p["firma"].iloc[0],
            ilgili=[u for x in p["uuidler"].fillna("") for u in x.split(",")]))
    return sonuc


def parcali_cok_gun(con, df, pencere=3):
    """Aynı gün ikazının kaçırdığı: aynı firmadan `pencere` gün içinde, en az iki ayrı günde 3+ fatura (toplam ≥ 1.000 USD)."""
    sonuc = []
    if df.empty:
        return sonuc
    fg = df.groupby(["fatura_uuid", "grup"])["usd"].sum().reset_index()
    baskin = fg.sort_values("usd").groupby("fatura_uuid").tail(1).set_index("fatura_uuid")["grup"]
    fat = df.groupby(["fatura_uuid", "tarih", "birim", "satici_vkn", "firma", "fatura_no"]).agg(
        usd=("usd", "sum"), tl=("tl", "sum")).reset_index()
    fat = fat[~fat["fatura_uuid"].map(baskin).isin(DISARIDA | {g.YEME})]
    fat["gun"] = pd.to_datetime(fat["tarih"])
    for (birim, vkn), p in fat.groupby(["birim", "satici_vkn"]):
        if len(p) < 3:
            continue
        p = p.sort_values("gun").reset_index(drop=True)
        # Hız: günler sıralı olduğu için pencere ikili aramayla bulunur; her adımda tabloyu süzmek açılışı yavaşlatıyordu.
        gunler, usdler, tarihler = p["gun"].to_numpy(), p["usd"].to_numpy(), p["tarih"].to_numpy()
        bitis = gunler.searchsorted(gunler + np.timedelta64(pencere, "D"), side="left")
        baslangic = gunler.searchsorted(gunler, side="left")
        i = 0
        while i < len(p) - 2:
            lo, hi = int(baslangic[i]), int(bitis[i])
            if hi - lo < 3 or usdler[lo:hi].sum() < 1000:
                i += 1
                continue
            _, adet = np.unique(tarihler[lo:hi], return_counts=True)
            k = p.iloc[lo:hi]
            if len(adet) >= 2 and adet.max() < 3:
                firma = k["firma"].iloc[0] or vkn
                sonuc.append(_ikaz(
                    f"parcali3|{birim}|{vkn}|{k['tarih'].min()}", "parcali", SARI, birim,
                    f"{firma[:50]}: {pencere} gün içinde {len(k)} fatura",
                    f"**{firma}** {birim} için {_g(k['tarih'].min())} – {_g(k['tarih'].max())} arasında {len(k)} ayrı fatura kesmiş; "
                    f"toplam {tl(k['tl'].sum())} TL ({tl(k['usd'].sum())} USD). Faturalar: {', '.join(k['fatura_no'])}.",
                    float(k["usd"].sum()), k["tarih"].min(), firma, list(k["fatura_uuid"])))
                i = k.index.max() + 1
            else:
                i += 1
    return sonuc


def usd_yuvarla(seri):
    """İkaz tablosunun USD sütunu ekranda tam sayıya yuvarlanır. Tutarı olmayan ikazda (ör. “benzer” ikazı) değer None'dır ve sütun nesne
    türünde kalır; `.round` çökerdi (“Düşük” süzgeci seçilince sayfa düşüyordu). Boş tutar boş kalır."""
    return pd.to_numeric(seri, errors="coerce").round(0)


def hepsi(con, f, en_az_tl=5000.0):
    df = _satirlar(con, f[0])
    ikazlar = (mukerrer(con, f[0]) + kapasite(con, df) + fiyat(con, df, en_az_tl)
               + parcali(con, df) + yilsonu(con, df) + yeni_firma(con, df) + sicrama(con, df)
               + yogunlasma(con, df) + kullanici_kurallari(con, f[0])
               + benzer(con, f[0]) + ayni_unvan(con, f[0]) + parcali_cok_gun(con, df)
               + olagandisi(con, f[0]) + ayni_no(con, f[0]))
    durum = {a: (d, ac) for a, d, ac in con.execute("SELECT anahtar, durum, aciklama FROM ikaz_durum")}
    tablo = pd.DataFrame(ikazlar, columns=[
        "anahtar", "tur", "siddet", "birim", "baslik", "aciklama", "olasi", "usd", "tarih", "firma", "faturalar", "ilgili"])
    tablo["durum"] = tablo["anahtar"].map(lambda k: durum.get(k, ("Açık", ""))[0])
    tablo["not"] = tablo["anahtar"].map(lambda k: durum.get(k, ("", ""))[1])
    return tablo.sort_values(["siddet", "usd"], ascending=False).reset_index(drop=True)


def durum_yaz(con, anahtar, durum, aciklama=""):
    if durum == "Açık":
        con.execute("DELETE FROM ikaz_durum WHERE anahtar = ?", [anahtar])
    else:
        con.execute("INSERT OR REPLACE INTO ikaz_durum VALUES (?, ?, ?, ?)",
                    [anahtar, durum, aciklama, datetime.now().isoformat(timespec="seconds")])


# ------------------------------------------------------------ kullanıcının kendi kuralları
KURAL_TURLERI = {
    "tutar": "Tutar sınırı (bugünkü TL)",
    "yuvarlak": "Yuvarlak tutar (KDV dahil)",
    "irsaliyeli": "İrsaliyeli fatura",
    "firma": "Firma adında geçen",
    "kalem": "Kalem adında geçen",
}
KURAL_ACIKLAMA = {
    "tutar": "Değer: TL tutarı, bugünün parasıyla (ör. 100.000). Her fatura kendi tarihindeki USD karşılığıyla, "
             "sınırın bugünkü kurla USD karşılığına göre karşılaştırılır (KDV dahil tutar).",
    "yuvarlak": "Değer: basamak (10.000, 50.000 ya da 100.000). KDV dahil tutarı bu basamağın tam katı olan ve en az "
                "bu kadar olan faturalar (ör. 50.000 → 50.000, 100.000, 150.000 …).",
    "irsaliyeli": "Değer gerekmez. Açıklamasında “irsaliye yerine geçer” vb. geçen faturalar (ifadeler Ayarlar’da).",
    "firma": "Değer: firma adında aranacak kelime (ör. “nakliyat”).",
    "kalem": "Değer: kalem (mal / hizmet) adında aranacak kelime (ör. “nakliye”).",
}


def sayi_oku(metin):
    """'100.000', '100000', '1.250,50' → sayı; okunamazsa None."""
    t = str(metin or "").strip().replace(" ", "").replace("TL", "").replace("tl", "")
    if not t:
        return None
    if "," in t:
        t = t.replace(".", "").replace(",", ".")
    elif t.count(".") >= 1 and all(len(p) == 3 for p in t.split(".")[1:]):
        t = t.replace(".", "")
    try:
        return float(t)
    except ValueError:
        return None


def kurallar(con, yalniz_aktif=False):
    k = pd.read_sql_query("SELECT id, aktif, tur, deger, grup, siddet FROM ikaz_kurallari ORDER BY id", con)
    return k[k["aktif"] == 1] if yalniz_aktif else k


def kurallari_kaydet(con, tablo):
    """tablo: id (yeni satırda boş), aktif, tur, deger, grup, siddet. Silinen kuralların durum kayıtları da silinir."""
    eski = {int(i) for i, in con.execute("SELECT id FROM ikaz_kurallari")}
    kalan = set()
    for r in tablo.itertuples(index=False):
        if not r.tur or r.tur not in KURAL_TURLERI:
            continue
        deger = None if pd.isna(r.deger) else str(r.deger).strip() or None
        grup = None if (pd.isna(r.grup) or r.grup in ("", "Tümü")) else r.grup
        v = [int(bool(r.aktif)), r.tur, deger, grup, int(r.siddet or SARI)]
        if not pd.isna(r.id) and int(r.id) in eski:
            kalan.add(int(r.id))
            con.execute("UPDATE ikaz_kurallari SET aktif = ?, tur = ?, deger = ?, grup = ?, siddet = ? WHERE id = ?",
                        v + [int(r.id)])
        else:
            con.execute("INSERT INTO ikaz_kurallari (aktif, tur, deger, grup, siddet) VALUES (?, ?, ?, ?, ?)", v)
    for i in eski - kalan:
        con.execute("DELETE FROM ikaz_kurallari WHERE id = ?", [i])
        con.execute("DELETE FROM ikaz_durum WHERE anahtar LIKE ?", [f"kural|{i}|%"])
    vt.veri_degisti(con)


def kural_adi(tur, deger):
    if tur == "tutar":
        return f"{tl(sayi_oku(deger) or 0)} TL üzeri"
    if tur == "yuvarlak":
        return f"{tl(sayi_oku(deger) or 0)} TL'nin katı (yuvarlak tutar)"
    if tur == "irsaliyeli":
        return "irsaliyeli fatura"
    return f"{'firma' if tur == 'firma' else 'kalem'} adında “{deger}”"


def kullanici_kurallari(con, birimler=()):
    """Etkin kullanıcı kurallarına uyan faturalar için ikazlar. Reddedilen / iptal faturalar hariç."""
    kur = kurallar(con, yalniz_aktif=True)
    if kur.empty:
        return []
    kosul, deger = ["f.uuid NOT IN (SELECT uuid FROM fatura_durum)"], []
    if birimler:
        kosul.append(f"f.birim IN ({', '.join('?' for _ in birimler)})")
        deger += list(birimler)
    df = pd.read_sql_query(
        "SELECT f.uuid, f.fatura_no, f.tarih, f.birim, COALESCE(sa.unvan, f.satici_unvan) AS firma, f.tip, "
        "f.para_birimi, f.kdv_dahil, CASE WHEN f.para_birimi IN ('TRY', 'TRL', 'TL') THEN 1.0 ELSE COALESCE(f.kur, 1.0) "
        "END AS kur, f.usd_kur, f.irsaliyeli FROM faturalar f LEFT JOIN saticilar sa ON sa.vkn = f.satici_vkn "
        f"WHERE {' AND '.join(kosul)}", con, params=deger)
    if df.empty:
        return []
    df["tl"] = df["kdv_dahil"].fillna(0) * df["kur"]
    df["usd"] = df["tl"] / df["usd_kur"]
    bugun_kur = con.execute("SELECT usd_alis FROM kurlar WHERE usd_alis IS NOT NULL ORDER BY tarih DESC LIMIT 1").fetchone()
    bugun_kur = bugun_kur[0] if bugun_kur else None
    sonuc = []
    for k in kur.itertuples():
        a = df
        if k.grup:
            uuidler = {u for u, in con.execute("SELECT DISTINCT fatura_uuid FROM satirlar WHERE grup = ? AND analiz = 1",
                                               [k.grup])}
            a = a[a["uuid"].isin(uuidler)]
        ek = ""
        if k.tur == "tutar":
            sinir = sayi_oku(k.deger)
            if not sinir or not bugun_kur:
                continue
            sinir_usd = sinir / bugun_kur
            a = a[a["usd"] >= sinir_usd]
            ek = (f" Sınır {tl(sinir)} TL (bugünkü kurla {tl(sinir_usd)} USD); fatura kendi tarihindeki kurla "
                  "karşılaştırıldı.")
        elif k.tur == "yuvarlak":
            basamak = sayi_oku(k.deger)
            if not basamak or basamak <= 0:
                continue
            kalan = (a["kdv_dahil"].abs() / basamak).round(6) % 1
            a = a[(a["kdv_dahil"].abs() >= basamak) & ((kalan < 1e-6) | (kalan > 1 - 1e-6))]
        elif k.tur == "irsaliyeli":
            a = a[a["irsaliyeli"] == 1]
        elif k.tur == "firma":
            aranan = g.anahtar(k.deger or "")
            if not aranan:
                continue
            a = a[a["firma"].fillna("").map(g.anahtar).str.contains(aranan, regex=False)]
        elif k.tur == "kalem":
            aranan = g.anahtar(k.deger or "")
            if not aranan:
                continue
            uuidler = {u for u, m in con.execute("SELECT fatura_uuid, mal_adi FROM satirlar WHERE analiz = 1")
                       if aranan in g.anahtar(m or "")}
            a = a[a["uuid"].isin(uuidler)]
        ad = kural_adi(k.tur, k.deger) + (f" · {k.grup}" if k.grup else "")
        for r in a.itertuples():
            sonuc.append(_ikaz(
                f"kural|{k.id}|{r.uuid}", "kullanici", int(k.siddet or SARI), r.birim,
                f"{(r.firma or '')[:45]}: {ad}",
                f"{_g(r.tarih)} tarihli **{r.fatura_no}** numaralı fatura ({r.firma}), KDV dahil "
                f"**{tl(r.kdv_dahil or 0, 2)} {r.para_birimi}**, kendi kuralınıza uyuyor: {ad}.{ek}",
                r.usd if pd.notna(r.usd) else None, r.tarih, r.firma, [r.uuid]))
    return sonuc


def _uuid_listesi(metin):
    return [u for u in str(metin or "").split(",") if u]


def _parcali_sorgu(con, sorgu, uuidler):
    """SQLite değişken sınırı (999) için uuid listesini parçalara bölerek sorgular."""
    parcalar = [pd.read_sql_query(sorgu.format(yer=", ".join("?" for _ in p)), con, params=p)
                for p in (uuidler[i:i + 900] for i in range(0, len(uuidler), 900))]
    return pd.concat(parcalar, ignore_index=True) if parcalar else pd.DataFrame()


def ikaz_faturalari(con, ikaz_satiri):
    """İkaz ayrıntısında gösterilecek faturalar (istek 04.12.2026): önce ikaza konu olanlar, sonra hesaba girenler.
    Dönen tablo: uuid, İkazdaki yeri, Tarih, Fatura No, Firma, Şube, Ödenecek, Para, Gider (TL), Gider (USD), Durum."""
    ana, ilgili = _uuid_listesi(ikaz_satiri.get("faturalar")), _uuid_listesi(ikaz_satiri.get("ilgili"))
    sutunlar = ["uuid", "İkazdaki yeri", "Tarih", "Fatura No", "Firma", "Şube", "Ödenecek", "Para", "Gider (TL)", "Gider (USD)", "Durum"]
    if not ana and not ilgili:
        return pd.DataFrame(columns=sutunlar)
    df = _parcali_sorgu(con, "SELECT f.uuid, f.tarih AS 'Tarih', f.fatura_no AS 'Fatura No', COALESCE(sa.unvan, f.satici_unvan) AS 'Firma', "
                             "f.birim AS 'Şube', f.odenecek AS 'Ödenecek', f.para_birimi AS 'Para', f.tl_gider AS 'Gider (TL)', "
                             "CASE WHEN f.usd_kur > 0 THEN f.tl_gider / f.usd_kur END AS 'Gider (USD)', d.durum AS 'Durum' "
                             "FROM faturalar f LEFT JOIN saticilar sa ON sa.vkn = f.satici_vkn LEFT JOIN fatura_durum d ON d.uuid = f.uuid "
                             "WHERE f.uuid IN ({yer})", ana + ilgili)
    if df.empty:
        return pd.DataFrame(columns=sutunlar)
    ikinci = "Karşılaştırılan alım" if ikaz_satiri.get("tur") == "fiyat" else "Hesaba giren fatura"
    df["İkazdaki yeri"] = df["uuid"].map(lambda u: "İkaza konu fatura" if u in ana else ikinci)
    df["Durum"] = df["Durum"].fillna("Geçerli")
    df["_sira"] = df["İkazdaki yeri"].ne("İkaza konu fatura")
    return df.sort_values(["_sira", "Tarih", "Fatura No"]).drop(columns="_sira").reset_index(drop=True)[sutunlar]


def fiyat_karsilastirmasi(con, ikaz_satiri):
    """Fiyat sapması ikazında aynı kalemin bütün alımları birim fiyatıyla (ortancanın hesaplandığı satırlar). Boş: ikaz fiyat değilse."""
    if ikaz_satiri.get("tur") != "fiyat":
        return pd.DataFrame()
    parca = str(ikaz_satiri.get("anahtar") or "").split("|", 2)
    if len(parca) < 3:
        return pd.DataFrame()
    hedef_uuid, mal_adi = parca[1], parca[2]
    uuidler = list(dict.fromkeys([hedef_uuid] + _uuid_listesi(ikaz_satiri.get("ilgili"))))
    s = _parcali_sorgu(con, "SELECT s.fatura_uuid AS uuid, f.tarih, f.fatura_no, COALESCE(sa.unvan, f.satici_unvan) AS firma, s.mal_adi, "
                            "s.miktar, s.birim_adi, s.usd_net_tutar AS usd, s.tl_net_tutar AS tl FROM satirlar s "
                            "JOIN faturalar f ON f.uuid = s.fatura_uuid LEFT JOIN saticilar sa ON sa.vkn = f.satici_vkn "
                            "WHERE s.analiz = 1 AND s.fatura_uuid IN ({yer})", uuidler)
    if s.empty:
        return pd.DataFrame()
    hedef = g.anahtar(mal_adi)
    s = s[(s["mal_adi"].map(g.anahtar) == hedef) & (s["miktar"] > 0) & (s["usd"] > 0)].copy()
    birim = s.loc[(s["uuid"] == hedef_uuid) & (s["mal_adi"] == mal_adi), "birim_adi"]
    if not birim.empty:
        s = s[s["birim_adi"].fillna("") == (birim.iloc[0] or "")]
    if s.empty:
        return pd.DataFrame()
    s["birim_usd"] = s["usd"] / s["miktar"]
    ortanca = s["birim_usd"].median()
    return pd.DataFrame({
        "uuid": s["uuid"], "İkaza konu": s["uuid"] == hedef_uuid, "Tarih": s["tarih"], "Fatura No": s["fatura_no"], "Firma": s["firma"],
        "Mal / Hizmet": s["mal_adi"], "Miktar": s["miktar"], "Birim": s["birim_adi"], "Birim fiyat (USD)": s["birim_usd"].round(2),
        "Birim fiyat (TL)": (s["tl"] / s["miktar"]).round(2), "Ortancanın katı": (s["birim_usd"] / ortanca).round(2),
    }).sort_values(["Tarih", "Fatura No"]).reset_index(drop=True)


SORUNLU = "İncelendi, sorunlu"


def hatali_aciklamasi(ikaz_satiri):
    """İkazın hatalı diye çıkardığı faturaya yazılan açıklama; geri alırken yalnız bu ikazın çıkardıkları tanınır."""
    return f"İkaz incelemesi: {str(ikaz_satiri.get('baslik') or '')[:150]}"


def ikazin_hatali_faturalari(con, ikaz_satiri):
    """Bu ikazın incelemesinde hatalı işaretlenmiş (bütçeden çıkarılmış) faturalar."""
    aday = _uuid_listesi(ikaz_satiri.get("faturalar")) + _uuid_listesi(ikaz_satiri.get("ilgili"))
    acik = hatali_aciklamasi(ikaz_satiri)
    return [u for u, (d, a) in vt.fatura_durumlari(con).items() if u in set(aday) and d == vt.DURUM_HATALI and a == acik]


def inceleme_kaydet(con, ikaz_satiri, durum, notu="", hatalilar=()):
    """İkaz durumunu yazar; “İncelendi, sorunlu”da kullanıcının seçtiği faturalar hatalı işaretlenir ve bütün analizlerden / bütçeden
    çıkar (karar 04.12.2026). Seçimden kalkan ya da durum sorunlu olmaktan çıkınca bu ikazın çıkardığı
    faturalar geri gelir; başka nedenle (reddedildi / iptal / başka ikaz) işaretli faturaya dokunulmaz.
    Dönen: (çıkarılan, geri alınan, dokunulmayan [(fatura no, neden)])."""
    aday = set(_uuid_listesi(ikaz_satiri.get("faturalar")) + _uuid_listesi(ikaz_satiri.get("ilgili")))
    istenen = set(hatalilar) & aday if durum == SORUNLU else set()
    acik = hatali_aciklamasi(ikaz_satiri)
    mevcut = vt.fatura_durumlari(con)
    onceki = set(ikazin_hatali_faturalari(con, ikaz_satiri))
    no = lambda u: (con.execute("SELECT fatura_no FROM faturalar WHERE uuid = ?", [u]).fetchone() or [u])[0]
    cikan, geri, dokunulmayan = [], [], []
    for u in sorted(istenen - onceki):
        if u in mevcut:                                   # zaten reddedildi / iptal ya da başka ikazla çıkarılmış
            dokunulmayan.append((no(u), mevcut[u][0]))
            continue
        try:
            vt.fatura_durumu_yaz(con, u, vt.DURUM_HATALI, acik)
            cikan.append(u)
        except (vt.StokGirisiVar, vt.KapaliAy) as e:
            dokunulmayan.append((no(u), str(e)))
    for u in sorted(onceki - istenen):
        try:
            vt.fatura_durumu_yaz(con, u, None)
            geri.append(u)
        except vt.KapaliAy as e:
            dokunulmayan.append((no(u), str(e)))
    durum_yaz(con, ikaz_satiri["anahtar"], durum, notu)
    return cikan, geri, dokunulmayan


def fatura_ikazlari(tablo):
    """İkaz tablosunu fatura bazına açar: uuid, ikaz sayısı, en yüksek şiddet, ikazlar, açık ikaz var mı."""
    t = tablo[tablo["tur"].isin(FATURA_TURLERI) & (tablo["faturalar"].fillna("") != "")].copy()
    if t.empty:
        return pd.DataFrame(columns=["uuid", "ikaz", "siddet", "basliklar", "acik"])
    t["uuid"] = t["faturalar"].str.split(",")
    t = t.explode("uuid")
    t["tur_adi"] = t["tur"].map(TURLER)
    return t.groupby("uuid").agg(
        ikaz=("anahtar", "count"), siddet=("siddet", "max"),
        basliklar=("tur_adi", lambda s: " · ".join(dict.fromkeys(s))),
        acik=("durum", lambda s: bool((s == "Açık").any()))).reset_index()


# İşlem günlüğü: ikaz durumu ve kural değişiklikleri kaydedilir
durum_yaz = vt.gunluklu(durum_yaz, "İkaz durumu", lambda con, anahtar, durum, aciklama="": (
    str(anahtar)[:120], (con.execute("SELECT durum FROM ikaz_durum WHERE anahtar = ?", [anahtar]).fetchone() or ["Açık"])[0],
    durum + (f" ({aciklama})" if aciklama else "")))
kurallari_kaydet = vt.gunluklu(kurallari_kaydet, "Kendi ikaz kuralları değişti", lambda con, tablo: (
    None, f"{con.execute('SELECT COUNT(*) FROM ikaz_kurallari').fetchone()[0]} kural", f"{len(tablo)} kural"))
