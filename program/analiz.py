"""Harcama ve firma analizlerinin hesapları. Arayüzden bağımsızdır.

Her hesap bir "süzgeç" alır: (birimler, ölçü, güncel kur)
  birimler : seçili kurum/şubeler (boş = hepsi)
  ölçü     : "TL"      -> fatura tarihindeki TL tutar (nominal)
             "USD"     -> fatura tarihinden önceki iş günü TCMB kuruyla USD
             "GUNCEL"  -> USD tutar x bugünkü kur (enflasyondan arındırılmış
                          yaklaşık bugünkü değer)
Tutarlar gider tutarıdır: vergiler dahil - KDV (ÖİV, ÖTV gibi vergiler dahil).
İade faturaları eksi tutarla girer ve ilgili alışı netler.

"Dönem" (yil parametresi) hesap dönemidir (donem.py): '2026' = 1 Eylül 2026 – 31 Ağustos 2027
(dönem başlangıç ayı ayarlardan okunur; 1 = takvim yılı).
"""

import pandas as pd
import pandas_ayar  # noqa: F401  (Akıllı Uygulama Denetimi: pyarrow parçalarına gerek kalmasın)
import donem as dn

AY_ADLARI = ["Oca", "Şub", "Mar", "Nis", "May", "Haz", "Tem", "Ağu", "Eyl", "Eki", "Kas", "Ara"]


# --------------------------------------------------------------- biçimlendirme
def tl(x, ondalik=0):
    """1234567.8 -> '1.234.568'"""
    if x is None or pd.isna(x):
        return "-"
    return f"{x:,.{ondalik}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def yuzde(x, ondalik=1):
    if x is None or pd.isna(x):
        return "-"
    return "%" + f"{x:.{ondalik}f}".replace(".", ",")


def ay_etiketi(yyyy_aa):
    return f"{AY_ADLARI[int(yyyy_aa[5:7]) - 1]} {yyyy_aa[:4]}"


# ------------------------------------------------------------------ süzgeç
def tutar_ifadesi(f, onek=""):
    _, olcu, guncel = f
    if olcu == "USD":
        return f"{onek}usd_net_tutar"
    if olcu == "GUNCEL" and guncel:
        return f"({onek}usd_net_tutar * {float(guncel)!r})"
    return f"{onek}tl_net_tutar"


def donem_araligi(con, yil):
    """Dönem anahtarı ('2026') -> (başlangıç, sonraki başlangıç); dönem verilmemişse None."""
    return dn.aralik(yil, dn.bas_ay(con)) if yil else None


def kosul(f, aralik=None, onek=""):
    """WHERE parçası ve parametreleri. aralik: donem_araligi() sonucu ya da None (tüm dönemler)."""
    birimler = f[0]
    parca = [f"{onek}analiz = 1", f"{tutar_ifadesi(f, onek)} IS NOT NULL"]
    deger = []
    if birimler:
        parca.append(f"{onek}birim IN ({', '.join('?' for _ in birimler)})")
        deger += list(birimler)
    if aralik:
        parca.append(f"{onek}tarih >= ? AND {onek}tarih < ?")
        deger += list(aralik)
    return " AND ".join(parca), deger


def _kosul(con, f, yil=None, onek=""):
    return kosul(f, donem_araligi(con, yil), onek)


def _fatura_kosulu(con, f, yil=None):
    birimler = f[0]
    parca, deger = ["uuid NOT IN (SELECT uuid FROM fatura_durum)"], []   # reddedilen / iptal faturalar sayılmaz
    if birimler:
        parca.append(f"birim IN ({', '.join('?' for _ in birimler)})")
        deger += list(birimler)
    if yil:
        parca.append("tarih >= ? AND tarih < ?")
        deger += list(donem_araligi(con, yil))
    return " AND ".join(parca), deger


# -------------------------------------------------------------------- genel
def genel_durum(con, f):
    """Genel sayılar. 'yillar': verisi olan dönemlerin anahtarları ('2025', '2026'…), 'bas_ay': dönem başlangıç ayı."""
    k, d = _fatura_kosulu(con, f)
    fatura, ilk, son = con.execute(
        f"SELECT COUNT(*), MIN(tarih), MAX(tarih) FROM faturalar WHERE {k}", d).fetchone()
    iade = con.execute(
        f"SELECT COUNT(*) FROM faturalar WHERE UPPER(COALESCE(tip, '')) LIKE '%IADE' AND {k}", d).fetchone()[0]
    kursuz = con.execute(
        f"SELECT COUNT(*) FROM faturalar WHERE (tl_gider IS NULL OR usd_kur IS NULL) AND {k}",
        d).fetchone()[0]
    k2, d2 = kosul(f)
    b = dn.bas_ay(con)
    yillar = [r[0] for r in con.execute(
        f"SELECT DISTINCT {dn.anahtar_sql(b)} FROM satirlar WHERE {k2} ORDER BY 1", d2)]
    return {"fatura": fatura, "ilk": ilk, "son": son, "iade": iade, "kursuz": kursuz, "yillar": yillar,
            "bas_ay": b}


def _gecen_yil(gun):
    """'2026-11-13' -> '2025-11-13' (metin olarak; 29 Şubat da üst sınır olarak doğru çalışır)."""
    return f"{int(gun[:4]) - 1:04d}{gun[4:]}"


def ana_ozet(con, f, bugun):
    """Ana sayfa özeti (bugun: 'YYYY-AA-GG').

    Bu dönem: içinde bulunulan hesap döneminin ilk gününden (ör. 1 Eylül) son fatura gününe (bugünü geçmeden)
              kadar; geçen dönemin aynı günleriyle karşılaştırılır (veri bugüne kadar yüklenmemişse karşılaştırma
              yanıltmasın). Sonuçta 'yil' / 'yil_gecen' adlarıyla döner; 'donem' dönemin etiketidir ('2026–27').
    Bu ay   : bugünün ayının 1'inden aynı son güne kadar; geçen yılın aynı ayının aynı günleriyle.
    Aylık   : bugünün ayıyla biten son 12 takvim ayının toplamları (verisi olmayan ay 0).
    """
    k, d = kosul(f)
    t = tutar_ifadesi(f)
    b = dn.bas_ay(con)
    yil_bas = dn.aralik(dn.anahtar(bugun, b), b)[0]
    son = con.execute(f"SELECT MAX(tarih) FROM satirlar WHERE {k} AND tarih BETWEEN ? AND ?",
                      d + [yil_bas, bugun]).fetchone()[0]
    sonuc = {"bugun": bugun, "son": son, "yil": 0.0, "yil_gecen": None, "ay": 0.0, "ay_gecen": None,
             "donem": dn.etiket(dn.anahtar(bugun, b), b), "donem_bas": yil_bas}
    if son:
        ay_bas = f"{bugun[:7]}-01"
        ay_var = son >= ay_bas
        yil_t, yil_g, ay_t, ay_g = con.execute(
            f"SELECT SUM(CASE WHEN tarih BETWEEN ? AND ? THEN {t} END), "
            f"SUM(CASE WHEN tarih BETWEEN ? AND ? THEN {t} END), "
            f"SUM(CASE WHEN tarih BETWEEN ? AND ? THEN {t} END), "
            f"SUM(CASE WHEN tarih BETWEEN ? AND ? THEN {t} END) "
            f"FROM satirlar WHERE {k} AND tarih >= ?",
            [yil_bas, son, _gecen_yil(yil_bas), _gecen_yil(son),
             ay_bas, son, _gecen_yil(ay_bas), _gecen_yil(son)] + d + [_gecen_yil(yil_bas)]).fetchone()
        sonuc.update(yil=yil_t or 0.0, yil_gecen=yil_g, ay=(ay_t or 0.0) if ay_var else 0.0,
                     ay_gecen=ay_g if ay_var else None)
    # Kullanılabilirlik turu 1.4 (21.12.2026): kartın TUTARI Harcama analizinin aynı dönem toplamıyla aynı tanımdır (ozet_sayilar:
    # dönemin bütün faturaları, bugünden sonraki tarihli olanlar dahil). Geçen dönemle karşılaştırma eskisi gibi aynı günlere göre
    # ('yil_karsilastirma' / 'yil_gecen'): ileri tarihli fatura yoksa iki rakam aynıdır.
    sonuc["yil_karsilastirma"] = sonuc["yil"]
    if son or con.execute(f"SELECT 1 FROM satirlar WHERE {k} AND tarih >= ? LIMIT 1", d + [yil_bas]).fetchone():
        sonuc["yil"] = ozet_sayilar(con, f, dn.anahtar(bugun, b))["tutar"]
    sonuc["donem_anahtar"] = dn.anahtar(bugun, b)
    y, m = int(bugun[:4]), int(bugun[5:7])
    aylar = []
    for _ in range(12):
        aylar.append(f"{y:04d}-{m:02d}")
        y, m = (y - 1, 12) if m == 1 else (y, m - 1)
    aylar.reverse()
    tutarlar = dict(con.execute(
        f"SELECT substr(tarih, 1, 7), SUM({t}) FROM satirlar WHERE {k} AND tarih BETWEEN ? AND ? GROUP BY 1",
        d + [f"{aylar[0]}-01", bugun]).fetchall())
    sonuc["aylik"] = [(a, float(tutarlar.get(a) or 0.0)) for a in aylar]
    # Ana sayfa grafiği zenginleştirme (istek 12.12.2026): ay × gider grubu ve geçen yılın aynı ayı (tam ay)
    sonuc["aylik_grup"] = [(a, gr or "", float(tt or 0.0)) for a, gr, tt in con.execute(
        f"SELECT substr(tarih, 1, 7), grup, SUM({t}) FROM satirlar WHERE {k} AND tarih BETWEEN ? AND ? GROUP BY 1, 2 ORDER BY 1, 2",
        d + [f"{aylar[0]}-01", bugun])]
    gecen = dict(con.execute(
        f"SELECT substr(tarih, 1, 7), SUM({t}) FROM satirlar WHERE {k} AND tarih >= ? AND tarih < ? GROUP BY 1",
        d + [f"{_gecen_yil(aylar[0])}-01", f"{_gecen_yil(aylar[-1])}-32"]).fetchall())
    sonuc["aylik_gecen"] = [(a, (float(gecen[_gecen_yil(a)]) if _gecen_yil(a) in gecen else None)) for a in aylar]
    return sonuc


def degisim_orani(bu, gecen):
    """Yüzde değişim; geçen dönem yoksa / sıfırsa None."""
    if not gecen:
        return None
    return (bu - gecen) / abs(gecen) * 100


def ozet_sayilar(con, f, yil=None):
    k, d = _kosul(con, f, yil)
    tutar, fatura, firma = con.execute(
        f"SELECT SUM({tutar_ifadesi(f)}), COUNT(DISTINCT fatura_uuid), COUNT(DISTINCT satici_vkn) "
        f"FROM satirlar WHERE {k}", d).fetchone()
    return {"tutar": tutar or 0.0, "fatura": fatura, "firma": firma}


def birim_ozeti(con, f, yil=None):
    k, d = _kosul(con, f, yil)
    return pd.read_sql_query(
        f"SELECT birim, SUM({tutar_ifadesi(f)}) AS tutar, COUNT(DISTINCT fatura_uuid) AS fatura "
        f"FROM satirlar WHERE {k} GROUP BY birim ORDER BY tutar DESC", con, params=d)


def kisi_basi(con, f):
    """Kurum/şube ve dönem bazında öğrenci, sınıf, personel ve m² başına harcama.

    'yil' dönem anahtarıdır (tamsayı, dönemin başladığı yıl); kurum bilgileri de dönem bazında girilir.
    Kurum bilgisi o dönem için girilmemişse en yakın önceki (yoksa sonraki) dönemin bilgisi kullanılır.
    Öğrenci sayısı: o dönem için elle girildiyse o; girilmediyse satış faturalarından (satis.donem_ogrenci); o da yoksa
    en yakın dönemin elle girilen sayısı. 'ogrenci_kaynak' sütunu hangisinin kullanıldığını söyler.
    """
    import satis
    import veritabani as vt
    bilgiler = vt.kurum_bilgileri(con, belgeden=True)
    elle_girilen = vt.kurum_bilgileri(con)
    fatura_ogr = satis.donem_ogrenci(con) if dn.bas_ay(con) == 9 else {}   # satış dönemi Eylül başlangıçlıdır
    k, d = kosul(f)
    df = pd.read_sql_query(
        f"SELECT birim, CAST({dn.anahtar_sql(dn.bas_ay(con))} AS INTEGER) AS yil, SUM({tutar_ifadesi(f)}) AS tutar, "
        "COUNT(DISTINCT substr(tarih, 1, 7)) AS ay "
        f"FROM satirlar WHERE {k} GROUP BY 1, 2 ORDER BY 1, 2", con, params=d)
    satirlar = []
    for r in df.itertuples():
        bilgi, bilgi_yili = vt.kurum_bilgisi(bilgiler, r.birim, r.yil)
        bilgi = dict(bilgi or {})
        elle = (elle_girilen.get((r.birim, r.yil)) or {}).get("ogrenci")
        fo = fatura_ogr.get((r.birim, r.yil))
        if elle:
            kaynak = "elle"
        elif fo:
            bilgi["ogrenci"], kaynak = fo["ogrenci"], "fatura"
        elif bilgi.get("ogrenci"):
            kaynak = "elle (yakın dönem)"
        else:
            kaynak = None
        if not bilgi:
            continue

        def bol(alan):
            deger = bilgi.get(alan) or 0
            return r.tutar / deger if deger else None

        personel = (bilgi.get("ogretmen") or 0) + (bilgi.get("personel") or 0)
        satirlar.append({
            "birim": r.birim, "yil": r.yil, "ay": r.ay, "tutar": r.tutar,
            "ogrenci": bilgi.get("ogrenci"), "ogrenci_kaynak": kaynak, "ogrenci_basi": bol("ogrenci"),
            "sinif_basi": bol("sinif"), "personel_basi": r.tutar / personel if personel else None,
            "m2_basi": bol("alan"), "bilgi_yili": bilgi_yili if bilgi_yili is not None else r.yil,
        })
    return pd.DataFrame(satirlar)


# --------------------------------------------------------------- harcama analizi
def grup_ozeti(con, f, yil=None):
    k, d = _kosul(con, f, yil)
    df = pd.read_sql_query(
        f"SELECT grup, SUM({tutar_ifadesi(f)}) AS tutar, COUNT(DISTINCT fatura_uuid) AS fatura, "
        f"COUNT(DISTINCT satici_vkn) AS firma FROM satirlar WHERE {k} "
        "GROUP BY grup ORDER BY tutar DESC", con, params=d)
    toplam = df["tutar"].sum()
    df["pay"] = df["tutar"] / toplam * 100 if toplam else 0.0
    return df


def alt_grup_ozeti(con, f, yil=None, grup=None):
    k, d = _kosul(con, f, yil)
    if grup:
        k += " AND grup = ?"
        d = d + [grup]
    df = pd.read_sql_query(
        f"SELECT grup, alt_grup, SUM({tutar_ifadesi(f)}) AS tutar, COUNT(*) AS satir, "
        f"COUNT(DISTINCT satici_vkn) AS firma FROM satirlar WHERE {k} "
        "GROUP BY grup, alt_grup ORDER BY tutar DESC", con, params=d)
    toplam = df["tutar"].sum()
    df["pay"] = df["tutar"] / toplam * 100 if toplam else 0.0
    return df


def yil_grup(con, f):
    """Dönem x grup tutarları; 'yil' sütunu dönemin etiketidir ('2025–26'; sıralaması kronolojiktir)."""
    k, d = kosul(f)
    b = dn.bas_ay(con)
    df = pd.read_sql_query(
        f"SELECT {dn.anahtar_sql(b)} AS yil, grup, SUM({tutar_ifadesi(f)}) AS tutar "
        f"FROM satirlar WHERE {k} GROUP BY 1, 2", con, params=d)
    df["yil"] = df["yil"].map(lambda x: dn.etiket(x, b))
    return df


def ay_grup(con, f, yil=None):
    k, d = _kosul(con, f, yil)
    return pd.read_sql_query(
        f"SELECT substr(tarih, 1, 7) AS ay, grup, SUM({tutar_ifadesi(f)}) AS tutar "
        f"FROM satirlar WHERE {k} GROUP BY 1, 2 ORDER BY 1", con, params=d)


def yil_kapsami(con, f):
    """Her dönem için kaç ayın verisi olduğu (eksik dönemleri belirtmek için).

    'yil' dönem etiketi; 'ilk_ay' / 'son_ay' 'YYYY-AA' biçiminde (dönem iki takvim yılına yayılır)."""
    k, d = kosul(f)
    b = dn.bas_ay(con)
    df = pd.read_sql_query(
        f"SELECT {dn.anahtar_sql(b)} AS yil, COUNT(DISTINCT substr(tarih, 1, 7)) AS ay_sayisi, "
        "MIN(substr(tarih, 1, 7)) AS ilk_ay, MAX(substr(tarih, 1, 7)) AS son_ay "
        f"FROM satirlar WHERE {k} GROUP BY 1 ORDER BY 1", con, params=d)
    df["yil"] = df["yil"].map(lambda x: dn.etiket(x, b))
    return df


def pay_tablosu(yg):
    """yil_grup çıktısından (grup x yıl) tutar ve pay tabloları."""
    tutar = yg.pivot_table(index="grup", columns="yil", values="tutar", aggfunc="sum", fill_value=0.0)
    tutar = tutar[sorted(tutar.columns)]
    pay = tutar / tutar.sum() * 100
    sira = pay[pay.columns[-1]].sort_values(ascending=False).index
    return tutar.loc[sira], pay.loc[sira]


def degisimler(yg, esik=5.0, birim="TL"):
    """Art arda gelen dönemler arasında dikkat çeken pay değişimlerini bulur.

    Karşılaştırma, grubun o dönemki toplam harcamadaki payı üzerinden yapılır;
    böylece enflasyon sonucu yanıltmaz. Bir değişim şu durumlarda dikkat çekicidir:
      - pay en az `esik` puan değişmişse (2 x esik ve üstü "belirgin"),
      - pay en az iki katına çıkmış ya da yarıya inmişse (payı %3'ü bulan gruplarda),
      - grup o dönem ilk kez görülmüş ya da tamamen kaybolmuşsa.
    """
    if yg.empty:
        return []
    tutar, pay = pay_tablosu(yg)
    yillar = list(tutar.columns)
    sonuc = []
    for once, sonra in zip(yillar, yillar[1:]):
        for grup in tutar.index:
            p0, p1 = float(pay.at[grup, once]), float(pay.at[grup, sonra])
            t0, t1 = float(tutar.at[grup, once]), float(tutar.at[grup, sonra])
            fark = p1 - p0
            fark_yazi = f"{fark:+.1f}".replace(".", ",") + " puan"
            tutar_yazi = f"Tutar {tl(t0)} {birim} → {tl(t1)} {birim}."
            if p0 < 0.05 and p1 >= 3:
                tur = "artis"
                cumle = (f"**{grup}** harcaması {sonra} döneminde ortaya çıktı: bir önceki dönem "
                         f"yokken toplam harcamanın {yuzde(p1)} kadarını oluşturdu ({tl(t1)} {birim}).")
            elif p1 < 0.05 and p0 >= 3:
                tur = "azalis"
                cumle = (f"**{grup}** harcaması {sonra} döneminde neredeyse hiç yok: "
                         f"{once} döneminde payı {yuzde(p0)} idi ({tl(t0)} {birim}).")
            elif abs(fark) >= esik or (
                max(p0, p1) >= 3 and min(p0, p1) > 0 and max(p0, p1) / min(p0, p1) >= 2
            ):
                tur = "artis" if fark > 0 else "azalis"
                fiil = "arttı" if fark > 0 else "azaldı"
                cumle = (f"**{grup}** harcamasının payı {fiil}: {once} döneminde {yuzde(p0)} → "
                         f"{sonra} döneminde {yuzde(p1)} ({fark_yazi}). {tutar_yazi}")
                if min(p0, p1) > 0 and max(p0, p1) / min(p0, p1) >= 2:
                    kat = max(p0, p1) / min(p0, p1)
                    kat_yazi = f"{kat:.1f}".replace(".", ",")
                    cumle += (f" Pay yaklaşık {kat_yazi} katına çıktı." if fark > 0
                              else " Pay, önceki dönemdeki düzeyinin yarısının altına indi.")
            else:
                continue
            sonuc.append({
                "once": once, "sonra": sonra, "grup": grup, "tur": tur,
                "belirgin": abs(fark) >= 2 * esik, "fark": fark, "cumle": cumle,
            })
    sonuc.sort(key=lambda d: (d["sonra"], abs(d["fark"])), reverse=True)
    return sonuc


# ----------------------------------------------------------------- firma analizi
def firma_ozeti(con, f, yil=None):
    k, d = _kosul(con, f, yil, "s.")
    df = pd.read_sql_query(
        "SELECT s.satici_vkn AS vkn, sa.unvan AS unvan, COUNT(DISTINCT s.fatura_uuid) AS fatura, "
        f"SUM({tutar_ifadesi(f, 's.')}) AS tutar, MIN(s.tarih) AS ilk, MAX(s.tarih) AS son "
        "FROM satirlar s LEFT JOIN saticilar sa ON sa.vkn = s.satici_vkn "
        f"WHERE {k} GROUP BY s.satici_vkn", con, params=d)
    toplam = df["tutar"].sum()
    df["pay"] = df["tutar"] / toplam * 100 if toplam else 0.0
    df["ortalama"] = df["tutar"] / df["fatura"]

    fg = firma_grup(con, f, yil)
    metinler, ana = {}, {}
    for vkn, parca in fg.groupby("vkn"):
        parca = parca.sort_values("tutar", ascending=False)
        t = parca["tutar"].sum()
        ana[vkn] = parca.iloc[0]["grup"]
        if t:
            metinler[vkn] = " · ".join(
                f"{r.grup} {yuzde(r.tutar / t * 100, 0)}" for r in parca.itertuples()
                if abs(r.tutar / t) >= 0.005)
        else:
            metinler[vkn] = ana[vkn]
    df["ana_grup"] = df["vkn"].map(ana)
    df["gruplar"] = df["vkn"].map(metinler)
    return df


def firma_grup(con, f, yil=None):
    k, d = _kosul(con, f, yil)
    return pd.read_sql_query(
        f"SELECT satici_vkn AS vkn, grup, SUM({tutar_ifadesi(f)}) AS tutar "
        f"FROM satirlar WHERE {k} GROUP BY 1, 2", con, params=d)


def firma_aylik(con, f, vkn, yil=None):
    k, d = _kosul(con, f, yil)
    return pd.read_sql_query(
        f"SELECT substr(tarih, 1, 7) AS ay, grup, SUM({tutar_ifadesi(f)}) AS tutar "
        f"FROM satirlar WHERE {k} AND satici_vkn = ? GROUP BY 1, 2 ORDER BY 1",
        con, params=d + [vkn])


def firma_kalemleri(con, f, vkn, yil=None, sinir=200):
    k, d = _kosul(con, f, yil)
    t = tutar_ifadesi(f)
    return pd.read_sql_query(
        "SELECT mal_adi, grup, alt_grup, COUNT(DISTINCT fatura_uuid) AS fatura, SUM(miktar) AS miktar, "
        f"MAX(birim_adi) AS birim, SUM({t}) AS tutar, "
        f"CASE WHEN SUM(miktar) > 0 THEN SUM({t}) / SUM(miktar) END AS ort_fiyat "
        f"FROM satirlar WHERE {k} AND satici_vkn = ? "
        f"GROUP BY mal_adi, grup, alt_grup ORDER BY tutar DESC LIMIT {int(sinir)}",
        con, params=d + [vkn])


def firma_faturalari(con, f, vkn, yil=None, mal_adlari=None):
    """Firmanın faturaları. mal_adlari (demet): yalnız bu kalemlerden en az birini içeren faturalar."""
    k, d = _fatura_kosulu(con, f, yil)
    if mal_adlari is not None:
        k += (" AND uuid IN (SELECT fatura_uuid FROM satirlar WHERE satici_vkn = ? AND analiz = 1 AND mal_adi IN ("
              + ", ".join("?" for _ in mal_adlari) + "))") if mal_adlari else " AND 0"
        d = d + ([vkn] + list(mal_adlari) if mal_adlari else [])
    return pd.read_sql_query(
        "SELECT tarih, fatura_no, birim, tip, para_birimi, tl_gider, kdv, odenecek, "
        "CASE WHEN para_birimi = 'USD' THEN gider ELSE tl_gider / usd_kur END AS usd "
        f"FROM faturalar WHERE {k} AND satici_vkn = ? ORDER BY tarih DESC",
        con, params=d + [vkn])


def oiv_ozeti(con, f, yil=None):
    """Seçimdeki Özel İletişim Vergisi (TL): {"tutar", "fatura", "okunmamis"} (okunmamis: ÖİV bilgisi henüz olmayan fatura)."""
    k, d = _fatura_kosulu(con, f, yil)
    t, n, bos = con.execute(
        f"SELECT COALESCE(SUM(oiv), 0), SUM(oiv IS NOT NULL AND oiv <> 0), SUM(oiv IS NULL) FROM faturalar WHERE {k}",
        d).fetchone()
    return {"tutar": float(t or 0), "fatura": int(n or 0), "okunmamis": int(bos or 0)}


def grup_firmalari(con, f, yil, grup):
    """Bir gruptaki firmalar: vkn, unvan, tutar, fatura, pay (grubun içindeki payı)."""
    k, d = _kosul(con, f, yil)
    df = pd.read_sql_query(
        f"SELECT satici_vkn AS vkn, (SELECT unvan FROM saticilar sa WHERE sa.vkn = satici_vkn) AS unvan, "
        f"SUM({tutar_ifadesi(f)}) AS tutar, COUNT(DISTINCT fatura_uuid) AS fatura "
        f"FROM satirlar WHERE {k} AND grup = ? GROUP BY 1 ORDER BY tutar DESC", con, params=d + [grup])
    toplam = df["tutar"].sum()
    df["pay"] = df["tutar"] / toplam * 100 if toplam else 0.0
    return df


def grup_kalemleri(con, f, yil, grup, sinir=300):
    """Bir gruptaki kalemler: mal_adi, alt_grup, firma, fatura, miktar, birim, tutar."""
    k, d = _kosul(con, f, yil)
    return pd.read_sql_query(
        f"SELECT mal_adi, alt_grup, (SELECT unvan FROM saticilar sa WHERE sa.vkn = satici_vkn) AS firma, "
        f"COUNT(DISTINCT fatura_uuid) AS fatura, SUM(miktar) AS miktar, MAX(birim_adi) AS birim, "
        f"SUM({tutar_ifadesi(f)}) AS tutar FROM satirlar WHERE {k} AND grup = ? "
        f"GROUP BY mal_adi, alt_grup, satici_vkn ORDER BY tutar DESC LIMIT {int(sinir)}", con, params=d + [grup])


# --------------------------------------------------------------- eğitim harcaması
# Doğrudan eğitime giden harcama: "Eğitim ve Öğretim" grubunun tamamı + başka gruplarda duran, derste ve sınıfta
# kullanılan kalemler (laboratuvar, müzik, spor donanımı, sınıf donanımı, sanat malzemesi, gezi girişleri).
# Bina, enerji, yemek, temizlik, yönetim ve tanıtım giderleri bu tanıma girmez.
_EGITIM_GRUBU = "Eğitim ve Öğretim"
EGITIM_ALANLARI = {
    (_EGITIM_GRUBU, "Kitap & Yayın"): "Kitap ve yayın",
    (_EGITIM_GRUBU, "Dijital Eğitim Platformları & Lisanslar"): "Dijital eğitim platformları",
    (_EGITIM_GRUBU, "Sınav, Ölçme & Değerlendirme"): "Sınav ve ölçme",
    (_EGITIM_GRUBU, "Laboratuvar & Deney Malzemeleri"): "Fen ve laboratuvar",
    ("Demirbaş", "Laboratuvar Ekipmanları"): "Fen ve laboratuvar",
    (_EGITIM_GRUBU, "Spor Malzemeleri"): "Spor ve beden eğitimi",
    ("Demirbaş", "Oyun Parkı & Spor Ekipmanları"): "Spor ve beden eğitimi",
    ("Demirbaş", "Müzik Aletleri"): "Müzik",
    ("Kırtasiye ve Baskı", "Sanat, Hobi & Etkinlik Malzemeleri"): "Görsel sanatlar ve etkinlik malzemesi",
    (_EGITIM_GRUBU, "Eğitim Materyali & Oyuncak"): "Eğitim materyali",
    (_EGITIM_GRUBU, "Eğitim, Atölye & Seminer Hizmetleri"): "Atölye, seminer ve eğitim hizmeti",
    ("Organizasyon, Gezi ve Etkinlik", "Gezi & Etkinlik Giriş Ücretleri"): "Gezi ve etkinlik",
    ("Demirbaş", "Akıllı Tahta & Ekran"): "Sınıf donanımı",
    ("Demirbaş", "Projeksiyon"): "Sınıf donanımı",
    ("Demirbaş", "Yazı Tahtası & Pano"): "Sınıf donanımı",
    ("Demirbaş", "Öğrenci Sırası"): "Sınıf donanımı",
}
EGITIM_DIGER = "Diğer eğitim harcaması"
YABANCI_DIL = "Yabancı dil"
# Kalem adında bu sözcüklerden biri geçen kitap, platform, sınav ve materyal "Yabancı dil" alanına yazılır.
_DIL_SOZCUKLERI = ("ingilizce", "english", "almanca", "deutsch", "fransizca", "ispanyolca", "arapca", "yabanci dil",
                   "cambridge", "oxford", "pearson", "toefl", "ielts")
_DIL_ALANLARI = ("Kitap ve yayın", "Dijital eğitim platformları", "Sınav ve ölçme", "Eğitim materyali", EGITIM_DIGER)


def egitim_alani(grup, alt_grup, mal_adi=""):
    """Kalemin eğitim alanı; doğrudan eğitim harcaması değilse None."""
    alan = EGITIM_ALANLARI.get((grup, alt_grup))
    if alan is None:
        if grup != _EGITIM_GRUBU:
            return None
        alan = EGITIM_DIGER
    if alan in _DIL_ALANLARI and mal_adi:
        import gruplama
        ad = gruplama.sadelestir(mal_adi).lower()
        if any(k in ad for k in _DIL_SOZCUKLERI):
            return YABANCI_DIL
    return alan


def egitim_harcamasi(con, f):
    """Doğrudan eğitime giden harcamanın kalem dökümü: yil (dönem anahtarı), birim, alan, grup, alt_grup, mal_adi,
    firma, tutar. Toplam harcama ve öğrenci sayısı için kisi_basi() kullanılır."""
    k, d = kosul(f)
    gruplar = sorted({g_ for g_, _ in EGITIM_ALANLARI})
    df = pd.read_sql_query(
        f"SELECT CAST({dn.anahtar_sql(dn.bas_ay(con))} AS INTEGER) AS yil, birim, grup, alt_grup, mal_adi, "
        f"(SELECT unvan FROM saticilar sa WHERE sa.vkn = satici_vkn) AS firma, SUM({tutar_ifadesi(f)}) AS tutar "
        f"FROM satirlar WHERE {k} AND grup IN ({', '.join('?' for _ in gruplar)}) "
        "GROUP BY 1, 2, 3, 4, 5, satici_vkn", con, params=d + gruplar)
    df["alan"] = [egitim_alani(r.grup, r.alt_grup, r.mal_adi) for r in df.itertuples()] if len(df) else None
    return df[df["alan"].notna()].reset_index(drop=True)


def egitim_ozeti(eg, kb):
    """Dönem ve kurum bazında: toplam harcama, eğitim harcaması, payı, öğrenci, öğrenci başı eğitim harcaması.
    eg: egitim_harcamasi(); kb: kisi_basi() (boş olabilir)."""
    sutun = ["birim", "yil", "ay", "toplam", "egitim", "pay", "ogrenci", "ogrenci_basi"]
    if kb is None or kb.empty:
        return pd.DataFrame(columns=sutun)
    e = eg.groupby(["birim", "yil"])["tutar"].sum().to_dict() if not eg.empty else {}
    satir = []
    for r in kb.itertuples():
        egt = float(e.get((r.birim, r.yil), 0.0))
        ogr = float(r.ogrenci) if r.ogrenci is not None and r.ogrenci == r.ogrenci and r.ogrenci else None
        satir.append({"birim": r.birim, "yil": r.yil, "ay": r.ay, "toplam": r.tutar, "egitim": egt,
                      "pay": egt / r.tutar * 100 if r.tutar else None, "ogrenci": ogr,
                      "ogrenci_basi": egt / ogr if ogr else None})
    return pd.DataFrame(satir, columns=sutun)
