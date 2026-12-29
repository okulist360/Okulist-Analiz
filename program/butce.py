"""Kayıt ücreti / bütçe çalışması için hesap koduna göre gider tablosu.

Faturaların gider tutarları, Kayıt Ücreti Planlama programının İşletme Giderleri satırlarına
(7/A hesap kodları ve 253–255 sabit kıymet alımları) karşılık gelecek biçimde toplanır.
Program yalnız tutarları verir; tahmin ve enflasyon hesabı Kayıt Ücreti Planlama programında yapılır.

Dönemler (Y = çalışmanın yılı):
  c : geçen yıl tam dönem 01.09. – 31.08.Y
  d : geçen yıl Eylül–Kasım 01.09. – 30.11.
  e  : bu yıl Eylül–Kasım    01.09.Y   – 30.11.Y
  da : geçen yıl Ağustos 01.08. – 31.08.
  ea : bu yıl Ağustos        01.08.Y   – 31.08.Y
Büyüme oranı Kayıt Ücreti Planlama'da (e + ea) ÷ (d + da) − 1 olarak hesaplanır.
"""

import re

import numpy as np
import pandas as pd
import pandas_ayar  # noqa: F401  (Akıllı Uygulama Denetimi: pyarrow parçalarına gerek kalmasın)

import demirbas
import gruplama as g
import veritabani as vt

# Kayıt Ücreti Planlama programındaki gider satırları (faturadan beslenebilenler)
KODLAR = [
    ("740.03", "İaşe ve yemek giderleri"),
    ("740.04", "Kitap, kırtasiye ve eğitim materyali alımı"),
    ("740.05", "Öğrenci kıyafeti alımı"),
    ("740.06", "Elektrik, su, doğalgaz"),
    ("740.07", "Bina kirası"),
    ("740.08", "Bakım ve onarım"),
    ("740.09", "Temizlik ve hijyen malzemeleri"),
    ("740.10", "Servis ve ulaşım giderleri"),
    ("740.11", "Etkinlik, gezi ve yarışma giderleri"),
    ("740.12", "Yaz okulu giderleri"),
    ("740.13", "Sigorta giderleri"),
    ("740.14", "Küçük Demirbaş Alım Giderleri"),
    ("740.15", "Etüt ve deneme sınavı giderleri"),
    ("740.16", "Takviye ders giderleri (materyal)"),
    ("740.99", "Diğer hizmet üretim giderleri"),
    ("760.01", "Reklam ve tanıtım"),
    ("760.02", "Kayıt dönemi etkinlikleri ve tanıtım materyali"),
    ("760.03", "Dijital pazarlama ve web"),
    ("770.02", "Ofis kırtasiye ve sarf malzemeleri"),
    ("770.03", "Haberleşme ve internet"),
    ("770.04", "Danışmanlık, hukuk ve mali müşavirlik"),
    ("770.05", "Yazılım ve lisans"),
    ("770.06", "Vergi, resim ve harçlar"),
    ("770.07", "Seyahat, temsil ve ağırlama"),
    ("770.08", "Kıdem ve ihbar tazminatları"),
    ("770.99", "Diğer genel yönetim giderleri"),
    ("780.01", "Banka vade farkı ve komisyonları"),
    ("780.02", "Kur farkı giderleri"),
    ("253", "Tesis, makine ve cihazlar"),
    ("254", "Taşıtlar"),
    ("255", "Demirbaşlar"),
    ("260", "Haklar"),
    ("264", "Özel maliyetler"),
]
# Planın faturadan gelmeyen tahmini kalemleri (V.1.2). Fatura eşlemesinde hedef değildir; gider belgesiyle elle girilirse karşılaştırılır.
# 610 gelir indirimidir (planlamada gider satırı olarak gelir). Hesap seçimi için mali müşavir teyidi gerekir.
KODSUZ_AYRILIS = "AYRILIS"          # yıl içi ayrılış, hesap kodu olmadan (V.1.2: fatura kesilmediği için gelir kaydı oluşmaz); 610.01 önceki planlardadır
TAHMINI_KODLAR = [(KODSUZ_AYRILIS, "Yıl içi ayrılış: kesilmeyecek faturalar − azalan gider"), ("610.01", "Yıl içi ayrılış (satıştan iadeler -)"), ("654.01", "Tahsil edilemeyen alacak (karşılık giderleri)")]
KOD_ADI = dict(KODLAR + [x for x in TAHMINI_KODLAR if x[0] != KODSUZ_AYRILIS])          # hesap planı buradan beslenir: yalnız gerçek hesap kodları
YEDEK_KOD = "770.99"          # eşlemesi bulunamayan her şey
KUCUK_DEMIRBAS = "740.14"     # VUK sınırının altındaki demirbaş alımları
SIGORTA = "740.13"
HAKLAR, OZEL_MALIYET, TESIS = "260", "264", "253"      # sabit kıymet onay listesi kararları (19.12.2026)
SUTUNLAR = ["c", "d", "e", "da", "ea"]
SUTUN_ADLARI = {
    "c": "Geçen yıl tam dönem (Eyl–Ağu)", "d": "Geçen yıl Eyl–Kas", "e": "Bu yıl Eyl–Kas",
    "da": "Geçen yıl Ağustos", "ea": "Bu yıl Ağustos",
}

# Grup düzeyinde varsayılan (alt grup eşlemesi yoksa)
GRUP_KODU = {
    g.YEME: "740.03", g.EGITIM: "740.99", g.GIYIM: "740.99", g.ENERJI: "740.06",
    g.KIRA: "740.99", g.TAMIR: "740.08", g.TEMIZLIK: "740.09", g.ULASIM: "740.10",
    g.ORGANIZASYON: "740.11", g.SAGLIK: "740.99", g.KIRTASIYE: "770.02", g.REKLAM: "760.01",
    g.BILISIM: "770.05", g.ILETISIM: "770.03", g.DANISMANLIK: "770.04", g.VERGI: "770.06",
    g.FINANS: "780.01", g.KARGO: "770.99", g.DIGER: "770.99", g.GRUPSUZ: "770.99",
    g.DEMIRBAS: "255",
}
# Alt grup düzeyinde varsayılan. Demirbaş alt grupları yalnız VUK sınırını aşan alımlar içindir;
# sınırın altındakiler her zaman 740.14'e gider.
ALT_KODU = {
    (g.EGITIM, "Kitap & Yayın"): "740.04",
    (g.EGITIM, "Dijital Eğitim Platformları & Lisanslar"): "740.04",
    (g.EGITIM, "Sınav, Ölçme & Değerlendirme"): "740.15",
    (g.GIYIM, "Öğrenci & Personel Kıyafeti"): "740.05",
    (g.KIRA, "Bina, Arsa & Salon Kirası"): "740.07",
    (g.KIRA, "Araç Kiralama"): "740.10",
    (g.KIRA, "Yazıcı & Fotokopi Kiralama"): "770.02",
    (g.ULASIM, "Seyahat & Konaklama"): "770.07",
    (g.ORGANIZASYON, "Çiçek & Hediye"): "770.07",
    (g.REKLAM, "Promosyon Ürünleri"): "760.02",
    (g.REKLAM, "Basılı Tanıtım & Tabela"): "760.02",
    (g.REKLAM, "Dijital Reklam & Sosyal Medya"): "760.03",
    (g.DEMIRBAS, "Taşıtlar (Araç Alımı)"): "254",
    (g.DEMIRBAS, "Endüstriyel Mutfak Ekipmanları"): "253",
    (g.DEMIRBAS, "Jeneratör & Enerji Ekipmanları"): "253",
    (g.DEMIRBAS, "Klima, Isıtma & Havalandırma"): "253",
    (g.DEMIRBAS, "Atölye Makineleri & El Aletleri"): "253",
    (g.DEMIRBAS, "Güvenlik Sistemleri"): "253",
    (g.DEMIRBAS, "Yangın Güvenlik Ekipmanları"): "253",
}
# "Banka & Finansal Hizmetler" alt grubunda sigorta poliçeleri de var; adından ayrılır.
SIGORTA_DESENI = re.compile(r"sigorta|kasko|polic|police")


DUZELTME_ADI = "kapalı aya ait düzeltme"          # kapanmış ayın değişen girdisi açık aya bu adla yazılır


def donemler(yil):
    """{sütun: (başlangıç, bitiş)} – tarihler 'YYYY-AA-GG' metni."""
    y, o = int(yil), int(yil) - 1
    return {
        "c": (f"{o}-09-01", f"{y}-08-31"),
        "d": (f"{o}-09-01", f"{o}-11-30"),
        "e": (f"{y}-09-01", f"{y}-11-30"),
        "da": (f"{o}-08-01", f"{o}-08-31"),
        "ea": (f"{y}-08-01", f"{y}-08-31"),
    }


# ---------------------------------------------------------------- eşleme
class _Esleme(dict):
    """Kullanıcının hesap eşlemesi; `sabit` = sabit kıymet onay kararları (demirbas.kararlar) – _kod_ve_ad okur."""
    sabit = None


def kullanici_eslemesi(con):
    e = _Esleme({(gr, alt): kod for gr, alt, kod in con.execute("SELECT grup, alt_grup, kod FROM butce_esleme")})
    e.sabit = demirbas.kararlar(con)
    return e


def varsayilan_kod(grup, alt_grup):
    return ALT_KODU.get((grup, alt_grup)) or GRUP_KODU.get(grup) or YEDEK_KOD


def esleme_tablosu(con):
    """Faturalarda geçen her (grup, alt grup) için varsayılan ve geçerli hesap kodu."""
    elle = kullanici_eslemesi(con)
    satirlar = con.execute(
        "SELECT grup, COALESCE(alt_grup, ''), COUNT(*), SUM(tl_net_tutar) FROM satirlar "
        "WHERE analiz = 1 GROUP BY 1, 2 ORDER BY 1, 2").fetchall()
    kayit = []
    for gr, alt, adet, tutar in satirlar:
        vars_ = varsayilan_kod(gr, alt)
        kayit.append({"grup": gr, "alt_grup": alt, "varsayilan": vars_,
                      "kod": elle.get((gr, alt), vars_), "elle": (gr, alt) in elle,
                      "satir": adet, "tutar": tutar or 0.0})
    return pd.DataFrame(kayit)


def esleme_kaydet(con, degisiklikler):
    """degisiklikler: [(grup, alt_grup, kod)]. Varsayılanla aynı olan kayıt silinir."""
    vt.fis_kodlarini_sabitle(con)
    for gr, alt, kod in degisiklikler:
        if kod not in KOD_ADI or kod in dict(TAHMINI_KODLAR):
            raise ValueError(f"Tanımsız hesap kodu: {kod}")
        eski = (con.execute("SELECT kod FROM butce_esleme WHERE grup = ? AND alt_grup = ?", [gr, alt]).fetchone() or [varsayilan_kod(gr, alt)])[0]
        if eski != kod:
            vt.gunluk(con, "Bütçe hesap kodu eşlemesi", gr + (f" › {alt}" if alt else ""), f"{eski} {KOD_ADI.get(eski, '')}".strip(), f"{kod} {KOD_ADI[kod]}", commit=False)
        if kod == varsayilan_kod(gr, alt):
            con.execute("DELETE FROM butce_esleme WHERE grup = ? AND alt_grup = ?", [gr, alt])
        else:
            con.execute("INSERT OR REPLACE INTO butce_esleme VALUES (?, ?, ?)", [gr, alt, kod])
    con.commit()


def esleme_sifirla(con):
    vt.fis_kodlarini_sabitle(con)
    eski = [f"{gr}{' › ' + alt if alt else ''}: {kod}" for gr, alt, kod in con.execute("SELECT grup, alt_grup, kod FROM butce_esleme ORDER BY grup, alt_grup")]
    n = con.execute("DELETE FROM butce_esleme").rowcount
    if n:
        vt.gunluk(con, "Bütçe hesap kodu eşlemesi varsayılana döndü", f"{n} eşleme", "; ".join(eski), "varsayılan", commit=False)
    con.commit()
    return n


# ---------------------------------------------------------------- tablo
def donmus_satirlar(con, birim, df, bas, son, takip=False):
    """Bugünkü fatura satırları → kapalı ayda ay kapanırken yazılan kayıt, açık ayda bugünkü satırlar ve kapalı aya ait düzeltmeler (V.1.2;
    düzeltme satırları). [bas, son] tam aylardır. Eklenen sütunlar: d_kod, d_ad (kayıttaki hesap kodu / alt satır adı; bugünkü satırda boş), isaret."""
    kb = vt.kapali_butce()
    if kb:
        return kb.satirlari_uygula(con, birim, df, bas, son, takip)
    return df.assign(d_kod=None, d_ad=None, isaret="", asil=None)


def _satirlar(con, birim, yil):
    bas = donemler(yil)["da"][0]
    son = donemler(yil)["e"][1]
    df = pd.read_sql_query(
        "SELECT fatura_uuid, sira, tarih, birim, grup, COALESCE(alt_grup, '') AS alt_grup, mal_adi, miktar, tl_net_tutar AS tutar "
        "FROM satirlar WHERE birim = ? AND analiz = 1 AND tarih BETWEEN ? AND ? "
        "AND tl_net_tutar IS NOT NULL", con, params=[birim, bas, son])
    return donmus_satirlar(con, birim, df, bas, son)


def _kodla(con, df):
    """[(hesap kodu, alt satır adı)]: kapalı ayın kaydında yazılı olan, öbür satırlarda bugünkü eşleme."""
    elle, sinirlar = kullanici_eslemesi(con), demirbas.sinirlar(con)
    return [(r.d_kod, r.d_ad) if isinstance(r.d_kod, str) else _kod_ve_ad(r, elle, sinirlar) for r in df.itertuples()]


def _kod_ve_ad(r, elle, sinir_tablosu):
    """Bir fatura satırının hesap kodu ve tablodaki alt satır adı.
    Sabit kıymet onay kararı (satırda fatura_uuid + sira varsa) bugünkü öneriden önce gelir: Özel maliyet → 264; Sabit kıymet →
    Demirbaş'ta 25x, Tamir Bakım'da 253, Bilişim'de 260; Gider → Demirbaş'ta 740.14, diğerlerinde kendi gider hesabı."""
    karar = demirbas.satir_karari(r, getattr(elle, "sabit", None), sinir_tablosu)
    if karar:
        ad = r.alt_grup or r.grup
        if karar[0] == demirbas.K_OZEL:
            return OZEL_MALIYET, f"{ad} (özel maliyet)"
        if karar[0] == demirbas.K_SABIT and r.grup != g.DEMIRBAS:
            return (HAKLAR if r.grup == g.BILISIM else TESIS), f"{ad} (sabit kıymet)"
        if karar[0] == demirbas.K_SABIT:
            return elle.get((r.grup, r.alt_grup)) or varsayilan_kod(r.grup, r.alt_grup), ad
        if karar[0] == demirbas.K_GIDER and r.grup == g.DEMIRBAS:
            return KUCUK_DEMIRBAS, f"{ad} (gider kararı)"
    if r.grup == g.DEMIRBAS:
        sinir = demirbas.tarih_siniri(sinir_tablosu, r.tarih, getattr(r, "fatura_uuid", None))
        karar = demirbas.karar_ver(r.alt_grup, abs(r.tutar), r.miktar, sinir)
        if karar == demirbas.GIDER:
            return KUCUK_DEMIRBAS, f"{r.alt_grup} (sınır altı)"
    if r.grup == g.FINANS and (r.grup, r.alt_grup) not in elle and SIGORTA_DESENI.search(g.anahtar(r.mal_adi or "")):
        return SIGORTA, "Sigorta poliçeleri"
    kod = elle.get((r.grup, r.alt_grup)) or varsayilan_kod(r.grup, r.alt_grup)
    return kod, (r.alt_grup or r.grup)


def _eslenmis(con, birim, yil):
    """Dönemlere giren fatura satırları; her biri hesap kodu, alt satır adı ve dönem sütunlarıyla."""
    df = _satirlar(con, birim, yil)
    if df.empty:
        return df
    eslesen = _kodla(con, df)
    df["ust_kod"] = [k for k, _ in eslesen]
    df["hesap_adi"] = [a for _, a in eslesen]
    for s, (bas, son) in donemler(yil).items():
        df[s] = df["tutar"].where((df["tarih"] >= bas) & (df["tarih"] <= son), 0.0)
    return df[df[SUTUNLAR].abs().sum(axis=1) > 0]


def satir_dokumu(con, birim, yil, ust_kod, hesap_adi, grup):
    """Tablodaki bir alt satırı oluşturan fatura satırları."""
    df = _eslenmis(con, birim, yil)
    if df.empty:
        return df
    df = df[(df["ust_kod"] == ust_kod) & (df["hesap_adi"] == hesap_adi) & (df["grup"] == grup)]
    df = df.assign(mal_adi=[f"{m} ({DUZELTME_ADI})" if i == "duzeltme" else m for m, i in zip(df["mal_adi"], df["isaret"])])
    return df[["tarih", "mal_adi", "miktar"] + SUTUNLAR].sort_values("tarih").reset_index(drop=True)


def tablo(con, birim, yil):
    """Seçilen kurum/şube için hesap kodu ve alt satır bazında tutarlar.

    Dönen DataFrame sütunları: kod, ust_kod, hesap_adi, grup, c, d, e, da, ea, satir
    (kod = 'KOD.NNN' biçiminde alt satır kodu; ust_kod = Kayıt Ücreti Planlama'daki satır kodu)."""
    df = _eslenmis(con, birim, yil)
    bos = pd.DataFrame(columns=["kod", "ust_kod", "hesap_adi", "grup"] + SUTUNLAR + ["satir"])
    if df.empty:
        return bos
    sonuc = (df.groupby(["ust_kod", "hesap_adi", "grup"], as_index=False)
             .agg(**{s: (s, "sum") for s in SUTUNLAR}, satir=("tutar", "size")))
    sira = {k: i for i, (k, _) in enumerate(KODLAR)}
    sonuc["_sira"] = sonuc["ust_kod"].map(sira)
    sonuc = sonuc.sort_values(["_sira", "grup", "hesap_adi"]).drop(columns="_sira").reset_index(drop=True)
    sonuc["kod"] = sonuc["ust_kod"] + "." + (sonuc.groupby("ust_kod").cumcount() + 1).map("{:03d}".format)
    for s in SUTUNLAR:
        sonuc[s] = sonuc[s].round(2)
    return sonuc[["kod", "ust_kod", "hesap_adi", "grup"] + SUTUNLAR + ["satir"]]


def ozet(detay):
    """Kayıt Ücreti Planlama satırları (üst kod) düzeyinde toplam."""
    if detay.empty:
        return pd.DataFrame(columns=["kod", "hesap_adi"] + SUTUNLAR + ["satir"])
    t = detay.groupby("ust_kod", as_index=False)[SUTUNLAR + ["satir"]].sum()
    t["hesap_adi"] = t["ust_kod"].map(KOD_ADI)
    sira = {k: i for i, (k, _) in enumerate(KODLAR)}
    t = t.sort_values("ust_kod", key=lambda s: s.map(sira)).rename(columns={"ust_kod": "kod"})
    return t[["kod", "hesap_adi"] + SUTUNLAR + ["satir"]].reset_index(drop=True)


def _sayi(v):
    """Türkçe biçim, binlik ayırıcısız: 1234567,89"""
    return f"{v:.2f}".replace(".", ",")


def yapistirma_metni(detay):
    """Kayıt Ücreti Planlama'daki yapıştırma alanına uygun metin (başlıksız, sekmeyle ayrılmış)."""
    return "\n".join("\t".join([r.kod, r.hesap_adi] + [_sayi(getattr(r, s)) for s in SUTUNLAR])
                     for r in detay.itertuples())


# ---------------------------------------------------------------- aylık dağılım
AYLAR = ["Eyl", "Eki", "Kas", "Ara", "Oca", "Şub", "Mar", "Nis", "May", "Haz", "Tem", "Ağu"]
EN_AZ_SATIR = 6        # bundan az satıra dayanan kodda aylara eşit dağıtılır
KDV_UST = 20.0         # genel KDV oranı; ortalama alış KDV oranı bunu aşamaz
YIL_SAYISI = 3


def dagilim_yillari(con, birim, yil):
    """Aylık dağılımın dayanacağı tam bütçe yılları (Eylül–Ağustos), en yeniden eskiye: [(başlangıç, bitiş)]."""
    ilk, son = con.execute("SELECT MIN(tarih), MAX(tarih) FROM faturalar WHERE birim = ?", [birim]).fetchone()
    if not ilk:
        return []
    from datetime import date, timedelta
    ilk_t, son_t = date.fromisoformat(ilk), date.fromisoformat(son)
    sonuc = []
    for k in range(1, YIL_SAYISI + 1):
        bas, bit = date(int(yil) - k, 9, 1), date(int(yil) - k + 1, 8, 31)
        # Kurumun faturaları dönemin başından (bir ay tolerans) sonuna kadar uzanmalı
        if ilk_t <= bas + timedelta(days=31) and son_t >= bit - timedelta(days=15):
            sonuc.append((bas.isoformat(), bit.isoformat()))
    return sonuc


def _kdvli_satirlar(con, birim, bas, son):
    """Dönemdeki satırlar, TL KDV tutarlarıyla. Satır KDV'si yoksa faturanın KDV'si, KDV'si bilinmeyen
    satırlara KDV hariç tutar oranında dağıtılır. İade satırlarında KDV de eksidir."""
    df = pd.read_sql_query(
        "SELECT s.fatura_uuid, s.sira, s.tarih, s.birim, s.grup, COALESCE(s.alt_grup, '') AS alt_grup, s.mal_adi, s.miktar, "
        "s.tl_net_tutar AS tutar, s.net_tutar, s.kdv_tutari, f.kdv AS fatura_kdv, f.kur "
        "FROM satirlar s JOIN faturalar f ON f.uuid = s.fatura_uuid "
        "WHERE s.birim = ? AND s.analiz = 1 AND s.tarih BETWEEN ? AND ? AND s.tl_net_tutar IS NOT NULL",
        con, params=[birim, bas, son])
    if not df.empty:
        df = _kdv_hesapla(df)
    return donmus_satirlar(con, birim, df, str(bas)[:10], str(son)[:10])


def _kdv_hesapla(df):
    """_kdvli_satirlar'ın hesap kısmı (veri tabanından bağımsız; test edilebilsin): "kdv" sütununu ekler."""
    for s in ("tutar", "net_tutar", "kdv_tutari", "fatura_kdv", "kur"):
        df[s] = pd.to_numeric(df[s], errors="coerce")
    kur = (df["tutar"] / df["net_tutar"]).where(df["net_tutar"].fillna(0) != 0, df["kur"].fillna(1.0)).abs()
    isaret = pd.Series(np.where(df["tutar"] < 0, -1.0, 1.0), index=df.index)
    df["kdv"] = df["kdv_tutari"].abs() * kur * isaret
    eksik = df["kdv"].isna()
    if eksik.any():
        # vektörel gruplama (13.12.2026: satır başına lambda 50.000 faturada 15 sn sürüyordu; sonuç aynı)
        ara = pd.DataFrame({"fatura_uuid": df["fatura_uuid"], "bilinen": df["kdv"].fillna(0).abs(),
                            "eksik_tutar": df["tutar"].abs().where(eksik, 0.0), "fatura_kdv": df["fatura_kdv"], "kur": df["kur"]})
        fat = ara.groupby("fatura_uuid").agg(bilinen=("bilinen", "sum"), eksik_tutar=("eksik_tutar", "sum"),
                                             fatura_kdv=("fatura_kdv", "first"), kur=("kur", "first"))
        kalan = ((fat["fatura_kdv"].abs() * fat["kur"].fillna(1.0)) - fat["bilinen"]).clip(lower=0)
        oran = (kalan / fat["eksik_tutar"]).where(fat["eksik_tutar"] > 0, 0.0)
        df.loc[eksik, "kdv"] = df.loc[eksik, "tutar"] * df.loc[eksik, "fatura_uuid"].map(oran).fillna(0.0)
    return df


def aylik_dagilim(con, birim, yil):
    """Her üst hesap kodu için Eylül…Ağustos ay payları (yüzde) ve ortalama alış KDV oranı.

    Son en çok üç tam bütçe yılının ay paylarının ortalamasıdır. Dönen: (DataFrame, kullanılan yıllar)."""
    yillar = dagilim_yillari(con, birim, yil)
    sutunlar = ["kod", "hesap_adi"] + AYLAR + ["kdv", "satir", "esit"]
    if not yillar:
        return pd.DataFrame(columns=sutunlar), []
    paylar, toplam = {}, {}
    for bas, son in yillar:
        df = _kdvli_satirlar(con, birim, bas, son)
        if df.empty:
            continue
        df["kod"] = [k for k, _ in _kodla(con, df)]
        ay = df["tarih"].str.slice(5, 7).astype(int)
        df["ay"] = (ay - 9) % 12                       # Eylül = 0 … Ağustos = 11
        for kod, d in df.groupby("kod"):
            aylik = d.groupby("ay")["tutar"].sum().reindex(range(12), fill_value=0.0).clip(lower=0)
            if aylik.sum() > 0:
                paylar.setdefault(kod, []).append(aylik / aylik.sum())
            t = toplam.setdefault(kod, [0.0, 0.0, 0])
            t[0] += d["tutar"].sum(); t[1] += d["kdv"].sum(); t[2] += len(d)
    kayit = []
    for kod, _ in KODLAR:
        if kod not in toplam:
            continue
        gider, kdv, satir = toplam[kod]
        esit = satir < EN_AZ_SATIR or kod not in paylar
        pay = pd.Series([1 / 12] * 12) if esit else sum(paylar[kod]) / len(paylar[kod])
        yuzde = (pay * 100).round(4)
        yuzde[yuzde.idxmax()] += round(100 - yuzde.sum(), 4)      # toplam tam 100
        kayit.append({"kod": kod, "hesap_adi": KOD_ADI[kod], **dict(zip(AYLAR, yuzde.round(4).tolist())),
                      # %20 üstü (genel oran) veri hatasıdır (ör. harç satırına dağılan fatura KDV'si); %20'de kesilir
                      "kdv": round(min(KDV_UST, max(0.0, kdv / gider * 100)), 2) if gider > 0 else 0.0,
                      "satir": satir, "esit": esit})
    return pd.DataFrame(kayit, columns=sutunlar), yillar


def dagilim_metni(dagilim):
    """Aylık Dağılım yapıştırma metni: kod, ad, 12 ay payı (yüzde), KDV oranı (yüzde)."""
    return "\n".join("\t".join([r["kod"], r["hesap_adi"]] + [f"{r[a]:.4f}".replace(".", ",") for a in AYLAR]
                               + [f"{r['kdv']:.2f}".replace(".", ",")]) for _, r in dagilim.iterrows())


# ---------------------------------------------------------------- beklenen gider (tek rakam)
TAHMIN_EN_AZ_SATIR = 6         # enflasyon önerisi: kalemin iki 12 aylık pencerenin her birinde en az bu kadar satırı
BUYUME_ALT, BUYUME_UST = -0.5, 1.0   # bu aralığın dışındaki kalem büyümesi olağan dışı sayılır; kurum geneli kullanılır
BUYUME_KAYNAKLARI = {
    "kalem": "kalemin bu dönemki ayları / geçen dönemin aynı ayları",
    "kurum": "kurum geneli: bu dönemki aylar / geçen dönemin aynı ayları (kalemin verisi az)",
    "olagandisi": "kurum geneli (kalemin değişimi olağan dışı)",
    "yeni": "yeni kalem: gerçekleşen aylar yıla oranlandı",
    # karar 28.11.2026: gerçekleşen aylardan yalnız birinde görülen yeni kalem yıllığa çarpılmaz
    "tek_seferlik": "yeni kalem, gerçekleşen aylardan yalnız birinde görüldü – tek seferlik olabilir: yıla oranlanmadı (beklenen = gerçekleşen)",
    "yeni_tek": "yeni kalem: gerçekleşen yıla oranlandı – tek seferlik olabilir (henüz tek gerçekleşen ay var)",
    "yok": "ölçülemedi (geçen dönemin aynı aylarında fatura yok ya da henüz gerçekleşen ay yok); planlamada genel enflasyon kullanılır",
    "enflasyon": "enflasyon: (ÜFE + TÜFE) / 2, geçen dönemin aynı ayı × aylık artış (kayan 12 ay)",
}
ENFLASYON_YOK_NOTU = "ÜFE / TÜFE güncellenince (Ayarlar › kur bölümü) kalan aylar enflasyonla hesaplanır; şimdilik kalemin kendi değişimi kullanıldı."
GELECEK_YIL_NOTU = ("Gelecek yılın (bütçe yılı) tahmini ve öğrenci sayısının etkisi Kayıt Ücreti planlamasında hesaplanır; burada yalnız bu "
                    "dönemin tahmini var.")


def ay_kat(oran, yil, ay):
    """Aylık enflasyon katı, kayan 12 ay – planlamanın `engine.js` ayKat işleviyle aynı: o ayın son 12 ayının (12 − ay)/12'si önceki
    yılda, ay/12'si kendi yılında. oran: yıl → yıllık oran (ondalık). Tek oranda kat = 1 + oran."""
    return (1 + oran(yil - 1)) ** ((12 - ay) / 12) * (1 + oran(yil)) ** (ay / 12)


def enflasyon_orani(con):
    """Programdaki son (ÜFE + TÜFE) / 2 (ufe_tufe_son, on iki aylık ortalamalara göre) ondalık olarak; yoksa None."""
    import ufe_tufe
    s_ = ufe_tufe.son(con)
    try:
        return float(s_["ortalama"]) / 100 if s_ else None
    except (TypeError, ValueError):
        return None
AYNI_AY_EN_AZ_SATIR = 1       # aynı ay karşılaştırmasında kalemin iki dilimde de gerçekleşen ay başına en az bu kadar satırı olmalı


def _ay_ekle(ay, n):
    """'2026-09' + n ay."""
    t = int(ay[:4]) * 12 + int(ay[5:7]) - 1 + n
    return f"{t // 12:04d}-{t % 12 + 1:02d}"


def donem_aylari(yil):
    """Çalışma döneminin 12 ayı: Eylül Y … Ağustos Y+1."""
    return [_ay_ekle(f"{int(yil):04d}-09", i) for i in range(12)]


def kesim_ayi(con, birim, bugun):
    """Gerçekleşen sayılacak son ay: bugünden önceki son tam ay; kurumun son faturası o ayın 20'sinden önceyse
    (o ayın faturaları henüz tam yüklenmemiş olabilir) son faturanın ayından bir önceki ay. Fatura yoksa None.
    Yalnız analize giren satırlar sayılır: reddedilen / iptal / hatalı işaretli fatura ve bugünden ileri tarihli fatura “son fatura”
    olamaz (gözden geçirme 06.12.2026: ay sonuna yakın tek reddedilmiş fatura o ayı gerçekleşen = 0 saydırıyordu)."""
    son = con.execute("SELECT MAX(tarih) FROM satirlar WHERE birim = ? AND analiz = 1 AND substr(tarih, 1, 10) <= ?",
                      [birim, str(bugun)[:10]]).fetchone()[0]
    if not son:
        return None
    veri = son[:7] if int(son[8:10]) >= 20 else _ay_ekle(son[:7], -1)
    return min(_ay_ekle(str(bugun)[:7], -1), veri)


def beklenen_gider(con, birim, yil, bugun=None, kesim=None, oran=False):
    """Çalışma dönemi Y (1 Eylül Y – 31 Ağustos Y+1) için hesap kodu bazında beklenen gider.

    karar 19.12.2026 (17.12 planlama modeli, yeni giriş alanı yok): programda (ÜFE + TÜFE) / 2 varsa (ufe_tufe_son)
    beklenen = gerçekleşen aylar + Σ kalan ay (geçen dönemin aynı ayı × ay_kat), ay_kat planlamanın ayKat'ıyla aynı (kayan 12 ay;
    tek oranda 1 + oran); öğrenci etkisi / değişen pay YOK (pay = 0); buyume_kaynak 'enflasyon'. Tek seferlik / yeni kalem kuralı aynen.
    oran: False → programdaki oran; None → oran yok sayılır (yedek yol); sayı → o oran (test).
    Oran yoksa YEDEK YOL (eski yöntem):
    beklenen = bu dönemin gerçekleşen ayları + geçen dönemin kalan ayları × (1 + büyüme)
    büyüme = kalemin bu dönemin gerçekleşen ayları ÷ geçen dönemin aynı ayları − 1 (karar 13.12.2026
               ör. Eylül–Kasım 2026 ÷ Eylül–Kasım 2025; önceki “son 12 ay ÷ önceki 12 ay” kalktı). Kalemin iki dilimde de gerçekleşen ay başına en
               az AYNI_AY_EN_AZ_SATIR satırı yoksa ya da büyüme BUYUME_ALT…BUYUME_UST dışındaysa kurum geneli (düzenli kalemlerin aynı
               karşılaştırması); o da yoksa None, planlama genel enflasyonu kullanır. Bütçe – Gerçekleşen'in dönem sonu tahmini de bu sonuçtan
               gelir (butce_takip.karsilastir).
    Geçen dönemde hiç gideri olmayan yeni kalemde gerçekleşen aylar yıla oranlanır (× 12 ÷ ay sayısı); gerçekleşen aylardan
    yalnız birinde görülen yeni kalem oranlanmaz, beklenen = gerçekleşen (buyume_kaynak 'tek_seferlik'); tek gerçekleşen ay varsa
    oranlanır ama işaretlenir ('yeni_tek') – karar 28.11.2026.

    Dönen sözlük: tablo (DataFrame: kod, hesap_adi, gecen_donem, gecen_ayni, gercek, gecen_kalan, buyume,
    kalem_buyume, buyume_kaynak, beklenen, satir), kesim, gercek_aylar, tahmin_aylar, kurum_buyume,
    kurum_kalem_sayisi, pencere (('YYYY-AA', 'YYYY-AA') son 12 ay – enflasyon önerisi kurum_buyume'nin penceresi), ayni_pencere (beklenen gider
    büyümesinin bu dönem ayları), kurum_ayni_ay (kurum geneli aynı ay büyümesi), kapsam (geçen dönemin aynı ayları var mı).

    Eksik geçmiş (V.1.1.7): geçen dönemin hiç faturası olmayan ayı sıfır sayılmaz; kalemin eldeki aylarının ortalamasıyla tamamlanır
    (gecen_aylik, gecen_ayni, gecen_kalan, gecen_donem tamamlanmış tutardır). Kalemin büyümesi yalnız iki dönemde de elde olan aylardan ölçülür.
    eksik_aylar, eldeki_ay, eksik_metin ekranda ve planlamada gösterilir. Geçen dönemin hiç ayı yoksa tamamlama yapılmaz.

    Kurum geneli büyüme yalnız düzenli kalemlerin (kendi büyümesi ölçülebilen ve olağan aralıktaki) toplamından
    hesaplanır; enflasyon önerisi olarak da gösterilir (fiyat artışını miktar değişiminden ayırmaz)."""
    from datetime import date as _date
    bugun = str(bugun or _date.today().isoformat())[:10]
    aylar = donem_aylari(yil)
    kesim = kesim or kesim_ayi(con, birim, bugun)
    gercek_aylar = [a for a in aylar if kesim and a <= kesim]
    n = len(gercek_aylar)
    gecen_aylar = [_ay_ekle(a, -12) for a in aylar]
    sutunlar = ["kod", "hesap_adi", "gecen_donem", "gecen_ayni", "gercek", "gecen_kalan", "buyume", "kalem_buyume",
                "buyume_kaynak", "beklenen", "satir", "eylul_aralik_pay", "gecen_aylik", "bu_aylik"]
    enf = enflasyon_orani(con) if oran is False else oran
    sonuc = {"tablo": pd.DataFrame(columns=sutunlar), "kesim": kesim, "gercek_aylar": gercek_aylar,
             "tahmin_aylar": aylar[n:], "kurum_buyume": None, "kurum_kalem_sayisi": 0, "pencere": None,
             "kapsam": False, "kurum_ayni_ay": None, "ayni_pencere": None, "enflasyon": enf,
             "eksik_aylar": [], "eldeki_ay": 0, "eksik_metin": ""}
    _yil = lambda a: int(a[:4])                     # noqa: E731
    katlar = [ay_kat(lambda _y: enf, _yil(a), int(a[5:7])) for a in aylar] if enf is not None else None
    if not kesim:
        return sonuc
    # Enflasyon önerisi ayrı ölçüdür: kurumun düzenli giderlerinin son 12 ayı ÷ önceki 12 ay (24 aylık fatura gerekir).
    w1 = (_ay_ekle(kesim, -11), kesim)
    w0 = (_ay_ekle(kesim, -23), _ay_ekle(kesim, -12))
    sonuc["pencere"] = w1
    sonuc["ayni_pencere"] = (gercek_aylar[0], kesim) if n else None     # beklenen gider büyümesinin ölçüldüğü bu dönem ayları
    ilk = con.execute("SELECT MIN(tarih) FROM faturalar WHERE birim = ?", [birim]).fetchone()[0]
    kapsam = bool(ilk) and ilk[:7] <= gecen_aylar[0] and n > 0              # geçen dönemin aynı ayları faturalarda var mı
    sonuc["kapsam"] = kapsam
    kapsam24 = bool(ilk) and ilk[:7] <= w0[0]
    dolu = {r[0] for r in con.execute("SELECT DISTINCT substr(tarih, 1, 7) FROM faturalar WHERE birim = ? AND tarih >= ? AND tarih < ?",
                                      [birim, f"{gecen_aylar[0]}-01", f"{_ay_ekle(gecen_aylar[-1], 1)}-01"])}
    # kesim ayından sonrası eksik değil, henüz gelmemiş aydır (geçen dönemin sonu bu dönem başlamadan bakıldığında)
    eksik = [a for a in gecen_aylar if a not in dolu and a <= kesim] if dolu else []
    eldeki = [a for a in gecen_aylar if a in dolu and a <= kesim]
    if eksik and eldeki:
        sonuc["eksik_aylar"], sonuc["eldeki_ay"] = eksik, len(eldeki)
        sonuc["eksik_metin"] = f"Geçen dönemin {len(eksik)} ayı eksik; tutar eldeki {len(eldeki)} ayın ortalamasıyla tamamlandı"
    else:
        eksik = []
    bas, son = min(gecen_aylar[0], w0[0]), max(aylar[-1], kesim)
    df = pd.read_sql_query(
        "SELECT fatura_uuid, sira, tarih, birim, grup, COALESCE(alt_grup, '') AS alt_grup, mal_adi, miktar, tl_net_tutar AS tutar "
        "FROM satirlar WHERE birim = ? AND analiz = 1 AND tarih >= ? AND tarih < ? AND tl_net_tutar IS NOT NULL",
        con, params=[birim, f"{bas}-01", f"{_ay_ekle(son, 1)}-01"])
    df = donmus_satirlar(con, birim, df, f"{bas}-01", f"{son}-31")
    if df.empty:
        return sonuc
    df["kod"] = [k for k, _ in _kodla(con, df)]
    df["ay"] = df["tarih"].str.slice(0, 7)
    df = df[df["ay"] <= kesim]   # kesim ayından sonraki (henüz tamamlanmamış) aylar sayılmaz
    # 1. geçiş: kalem tutarları ve kalemin kendi büyümesi
    on, yillik_duz = [], []
    for kod, ad in KODLAR:
        d = df[df["kod"] == kod]
        if d.empty:
            continue
        gercek = float(d.loc[d["ay"].isin(gercek_aylar), "tutar"].sum())
        gecen_ayni = float(d.loc[d["ay"].isin(gecen_aylar[:n]), "tutar"].sum())
        gecen_kalan = float(d.loc[d["ay"].isin(gecen_aylar[n:]), "tutar"].sum())
        olculen, gercek_olculen = gecen_ayni, gercek          # büyüme yalnız iki dönemde de faturası olan aylardan
        n_olcum = n
        if eksik:
            ort = (gecen_ayni + gecen_kalan) / len(eldeki)
            gecen_ayni += ort * sum(a in eksik for a in gecen_aylar[:n])
            gecen_kalan += ort * sum(a in eksik for a in gecen_aylar[n:])
            ortak = [b for a, b in zip(gecen_aylar[:n], aylar[:n]) if a not in eksik]
            gercek_olculen, n_olcum = float(d.loc[d["ay"].isin(ortak), "tutar"].sum()), len(ortak)
        if abs(gercek) < 0.005 and abs(gecen_ayni + gecen_kalan) < 0.005:
            continue
        t1, t0 = gercek_olculen, olculen
        s1, s0 = int(d["ay"].isin(gercek_aylar).sum()), int(d["ay"].isin(gecen_aylar[:n]).sum())
        kalem = t1 / t0 - 1 if n_olcum > 0 and t0 > 0 and t1 > 0 and min(s1, s0) >= AYNI_AY_EN_AZ_SATIR * n_olcum else None
        u1, u0 = float(d.loc[d["ay"].between(*w1), "tutar"].sum()), float(d.loc[d["ay"].between(*w0), "tutar"].sum())
        v1, v0 = int(d["ay"].between(*w1).sum()), int(d["ay"].between(*w0).sum())
        yillik = u1 / u0 - 1 if kapsam24 and u0 > 0 and u1 > 0 and min(v1, v0) >= TAHMIN_EN_AZ_SATIR else None
        if yillik is not None and BUYUME_ALT <= yillik <= BUYUME_UST:
            yillik_duz.append((u1, u0))
        on.append((kod, ad, d, gercek, gecen_ayni, gecen_kalan, t1, t0, kalem))
    # Kurum geneli büyüme: yalnız düzenli kalemlerden (kendi büyümesi ölçülebilen ve olağan aralıktaki); böylece
    # geçen yılın tek seferlik onarım / demirbaş alımları oranı bozmaz.
    duzenli = [(t1, t0) for *_, t1, t0, kalem in on if kalem is not None and BUYUME_ALT <= kalem <= BUYUME_UST]
    T1, T0 = sum(x for x, _ in duzenli), sum(y for _, y in duzenli)
    kurum = float(T1 / T0 - 1) if duzenli and T0 > 0 else None          # beklenen giderde kalemi ölçülemeyenin oranı
    sonuc["kurum_ayni_ay"] = kurum
    Y1, Y0 = sum(x for x, _ in yillik_duz), sum(y for _, y in yillik_duz)
    sonuc["kurum_buyume"] = float(Y1 / Y0 - 1) if yillik_duz and Y0 > 0 else None     # enflasyon önerisi
    sonuc["kurum_kalem_sayisi"] = len(yillik_duz)
    # 2. geçiş: kullanılacak büyüme ve beklenen gider
    kayit = []
    for kod, ad, d, gercek, gecen_ayni, gecen_kalan, t1, t0, kalem in on:
        gecen_donem = gecen_ayni + gecen_kalan
        ort = float(d.loc[d["ay"].isin(eldeki), "tutar"].sum()) / len(eldeki) if eksik else 0.0          # eksik ayın yerine konan tutar
        if abs(gecen_donem) < 0.005 and gercek > 0 and n > 0:
            # Karar 28.11.2026: geçmişi olmayan kalem gerçekleşen aylardan YALNIZ BİRİNDE görüldüyse (tek seferlik olabilir)
            # yıllığa çarpılmaz, beklenen = gerçekleşen. Toplamda tek gerçekleşen ay varsa (n = 1) yıla oranlama sürer, yine işaretlenir.
            aylik = d[d["ay"].isin(gercek_aylar)].groupby("ay")["tutar"].sum()
            # yalnız artı toplamlı aylar “görülme”dir: ertesi ayki kısmi iade ikinci alım sayılmaz (gözden geçirme 06.12.2026)
            gorulen = int((aylik >= 0.005).sum())
            buyume = None
            if n == 1:
                kaynak, beklenen = "yeni_tek", gercek * 12
            elif gorulen == 1:
                kaynak, beklenen = "tek_seferlik", gercek
            else:
                kaynak, beklenen = "yeni", gercek * 12 / n
        elif katlar is not None:
            # enflasyon endeksi (planlamanın endeksIg'si, pay = 0): kalan her ay = geçen dönemin aynı ayı × ay_kat
            _ay_g = d.groupby("ay")["tutar"].sum()
            kalan_tah = sum((ort if gecen_aylar[i] in eksik else float(_ay_g.get(gecen_aylar[i], 0.0))) * katlar[i] for i in range(n, 12))
            buyume, kaynak = enf, "enflasyon"
            beklenen = gercek + kalan_tah
        else:
            if kalem is not None and BUYUME_ALT <= kalem <= BUYUME_UST:
                buyume, kaynak = kalem, "kalem"
            elif kurum is not None:
                buyume, kaynak = kurum, ("olagandisi" if kalem is not None else "kurum")
            else:
                buyume, kaynak = None, "yok"
            beklenen = gercek + gecen_kalan * (1 + (buyume or 0.0))
        # Eylül–Aralık payı (karar 26.11.2026, B yöntemi): bütçe yılının Ocak sonrası aylarına sonraki yılın enflasyonu
        # uygulanır; kalemin geçen dönemdeki aylık dağılımı kullanılır (ör. ısınma gideri kışın yoğun)
        ea = float(d.loc[d["ay"].isin(gecen_aylar[:4]), "tutar"].sum()) + ort * sum(a in eksik for a in gecen_aylar[:4])
        ea_pay = round(min(1.0, max(0.0, ea / gecen_donem)), 4) if gecen_donem > 0.005 and ea >= 0 else None
        # aylık tutarlar (17.12.2026, planlamanın endeks yöntemi): geçen dönemin 12 ayı ve bu dönemin gerçekleşen ayları (Eylül … Ağustos)
        _ay = d.groupby("ay")["tutar"].sum()
        gecen_aylik = [round(ort if a in eksik else float(_ay.get(a, 0.0)), 2) for a in gecen_aylar]
        bu_aylik = [round(float(_ay.get(a, 0.0)), 2) if a in gercek_aylar else 0.0 for a in aylar]
        kayit.append({"kod": kod, "hesap_adi": ad, "gecen_donem": round(gecen_donem, 2), "eylul_aralik_pay": ea_pay,
                      "gecen_aylik": gecen_aylik, "bu_aylik": bu_aylik,
                      "gecen_ayni": round(gecen_ayni, 2), "gercek": round(gercek, 2),
                      "gecen_kalan": round(gecen_kalan, 2),
                      "buyume": None if buyume is None else round(buyume, 6),
                      "kalem_buyume": None if kalem is None else round(kalem, 6),
                      "buyume_kaynak": kaynak, "beklenen": round(beklenen, 2), "satir": int(len(d))})
    sonuc["tablo"] = pd.DataFrame(kayit, columns=sutunlar)
    return sonuc


def beklenen_dokumu(con, birim, yil, kod, bugun=None):
    """Beklenen gider tablosunda bir hesap kodunun fatura satırları, iki dilimde: "Bu dönem gerçekleşen" ve
    "Geçen dönemin kalan ayları" (beklenen_gider ile aynı aylar ve aynı süzgeç). Grup düzeltme için satırın
    kimliği (fatura_uuid, sira) ve grubu da döner."""
    from datetime import date as _date
    bugun = str(bugun or _date.today().isoformat())[:10]
    sutunlar = ["dilim", "fatura_uuid", "sira", "tarih", "fatura_no", "firma", "mal_adi", "grup", "alt_grup",
                "grup_kaynak", "tutar"]
    aylar = donem_aylari(yil)
    kesim = kesim_ayi(con, birim, bugun)
    if not kesim:
        return pd.DataFrame(columns=sutunlar)
    gercek_aylar = [a for a in aylar if a <= kesim]
    gecen_kalan = [_ay_ekle(a, -12) for a in aylar][len(gercek_aylar):]
    secili = gercek_aylar + gecen_kalan
    if not secili:
        return pd.DataFrame(columns=sutunlar)
    df = pd.read_sql_query(
        "SELECT s.fatura_uuid, s.sira, s.tarih, f.fatura_no, COALESCE(sa.unvan, f.satici_unvan) AS firma, s.mal_adi, "
        "s.grup, COALESCE(s.alt_grup, '') AS alt_grup, s.grup_kaynak, s.miktar, s.tl_net_tutar AS tutar, s.birim "
        "FROM satirlar s JOIN faturalar f ON f.uuid = s.fatura_uuid LEFT JOIN saticilar sa ON sa.vkn = s.satici_vkn "
        "WHERE s.birim = ? AND s.analiz = 1 AND s.tarih >= ? AND s.tarih < ? AND s.tl_net_tutar IS NOT NULL",
        con, params=[birim, f"{min(secili)}-01", f"{_ay_ekle(max(secili), 1)}-01"])
    df = donmus_satirlar(con, birim, df, f"{min(secili)}-01", f"{max(secili)}-31")
    if df.empty:
        return pd.DataFrame(columns=sutunlar)
    for i, u, isaret in [x[:3] for x in zip(df.index, df["fatura_uuid"], df["isaret"], df["d_kod"]) if isinstance(x[3], str)]:
        no, firma = con.execute("SELECT f.fatura_no, COALESCE(sa.unvan, f.satici_unvan) FROM faturalar f LEFT JOIN saticilar sa ON sa.vkn = f.satici_vkn "
                                "WHERE f.uuid = ?", [u]).fetchone() or ("", "")
        df.loc[i, ["fatura_no", "firma", "grup_kaynak"]] = [no, firma, DUZELTME_ADI if isaret == "duzeltme" else ""]
    df["ay"] = df["tarih"].str.slice(0, 7)
    df = df[df["ay"].isin(secili)]
    df = df[[k == kod for k, _ in _kodla(con, df)]].copy()
    df["dilim"] = df["ay"].map(lambda a: "Bu dönem gerçekleşen" if a in gercek_aylar else "Geçen dönemin kalan ayları")
    return df.sort_values(["dilim", "tarih"], ascending=[False, True])[sutunlar].reset_index(drop=True)


def grup_kodu(con, grup, alt_grup):
    """Bir grubun / alt grubun bütçe hesap kodu (demirbaş sınır altı ve sigorta ayrımı hariç)."""
    return kullanici_eslemesi(con).get((grup, alt_grup or "")) or varsayilan_kod(grup, alt_grup or "")


# ---------------------------------------------------------------- tamlık
def tamlik(con, birim, yil):
    """Ağustos–Kasım dönemlerinin tamlığı: aylık fatura adetleri (iki yıl) ve bu yılın son fatura tarihi."""
    y, o = int(yil), int(yil) - 1
    aylar = ["08", "09", "10", "11"]
    adet = {}
    for yy in (o, y):
        for ay in aylar:
            adet[(yy, ay)] = con.execute(
                "SELECT COUNT(*) FROM faturalar WHERE birim = ? AND substr(tarih, 1, 7) = ?",
                [birim, f"{yy}-{ay}"]).fetchone()[0]
    son = con.execute("SELECT MAX(tarih) FROM faturalar WHERE birim = ? AND tarih BETWEEN ? AND ?",
                      [birim, f"{y}-08-01", f"{y}-11-30"]).fetchone()[0]
    eksik = []
    if son is None or son < f"{y}-11-30":
        # Son ayın faturaları geçen yılın aynı ayının yarısından azsa ya da son fatura Kasım'ın son haftasından önceyse
        if son is None or son < f"{y}-11-24" or adet[(y, "11")] < 0.5 * adet[(o, "11")]:
            eksik.append("Bu yılın Ağustos–Kasım faturaları henüz tamamlanmamış görünüyor"
                         + (f" (son fatura: {son[8:10]}.{son[5:7]}.{son[:4]})." if son else " (hiç fatura yok)."))
    for ay in aylar:
        if adet[(o, ay)] >= 10 and adet[(y, ay)] < 0.5 * adet[(o, ay)] and not eksik:
            eksik.append(f"{ay}/{y} ayında geçen yıla göre belirgin az fatura var "
                         f"({adet[(y, ay)]} / {adet[(o, ay)]}).")
    return {"adet": adet, "son": son, "uyarilar": eksik}


def yillar(con, birim):
    """Seçilebilecek çalışma yılları: kurumun faturası bulunan yıllar (en yeni önce)."""
    return [int(r[0]) for r in con.execute(
        "SELECT DISTINCT substr(tarih, 1, 4) FROM faturalar WHERE birim = ? ORDER BY 1 DESC", [birim])]
