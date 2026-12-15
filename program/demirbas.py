"""Sabit kıymet (demirbaş) listesi ve amortisman önerisi.

Demirbaş grubundaki her kalem, alındığı yılın VUK md. 313 sınırıyla BİRİM maliyet
üzerinden karşılaştırılır (satır toplamıyla değil). Sınırı aşanlar aktifleştirme
adayıdır. Taşıtlar tutarından bağımsız olarak aktifleştirilir.

Amortisman sınıfı ve faydalı ömür, alt gruptan önerilir (VUK amortisman listesi,
GT 333, 339, 365, 389, 458). Liste bir ÖNERİDİR; nihai karar mali müşavirindir.
Amortisman normal yöntemle ve HESAP DÖNEMİ bazında hesaplanır (VUK 320: süre, kıymetin aktife girdiği hesap
döneminden başlar): alım döneminde tam yıl; taşıtlarda kıst (alındığı ay dahil dönem sonuna kalan ay ÷ 12; binek
otomobil kuralı – ticari araçta tam yıl ayrılır, liste bunu ayırt edemez).

Sınırın yılı: varsayılan fatura tarihinin takvim yılı; Ayarlar'dan "hesap döneminin başladığı yıl" seçilebilir
(özel hesap dönemindeki uygulama mali müşavirle teyit edilmelidir).
"""

from datetime import date

import pandas as pd
import pandas_ayar  # noqa: F401  (Akıllı Uygulama Denetimi: pyarrow parçalarına gerek kalmasın)

import donem as dn
import gruplama as g

ESAS_AYARI = "demirbas_sinir_esasi"      # "takvim" (varsayılan) | "donem"

# alt grup -> (sınıf, liste no, faydalı ömür)
SINIFLAR = {
    "Akıllı Tahta & Ekran": ("Projeksiyon, akıllı tahta / etkileşimli ekran", "3.49.6", 5),
    "Projeksiyon": ("Projeksiyon, akıllı tahta / etkileşimli ekran", "3.49.6", 5),
    "Bilgisayar, Dizüstü & Tablet": ("Kişisel bilgisayar, dizüstü, tablet", "4.1", 4),
    "Bilgisayar Çevre Birimleri & Ağ": ("Bilgisayar donanımı ve ağ ekipmanı", "4.2", 4),
    "Yazıcı & Ofis Makineleri": ("Büro makineleri", "5", 5),
    "Telefon & Telsiz": ("Cep telefonu / telsiz", "3.3", 3),
    "Ses, Görüntü & Sahne Ekipmanları": ("Ses ve görüntü sistemleri", "3.49.5", 5),
    "Güvenlik Sistemleri": ("Kapalı devre kamera, geçiş sistemleri", "3.49.10", 10),
    "Yangın Güvenlik Ekipmanları": ("Yangın söndürme cihazları", "3.28", 5),
    "Klima, Isıtma & Havalandırma": ("Klima cihazları", "3.9.5", 15),
    "Jeneratör & Enerji Ekipmanları": ("Jeneratör, kesintisiz güç kaynağı", "3.14.1", 10),
    "Endüstriyel Mutfak Ekipmanları": ("Merkezi mutfak cihazları", "3.10", 10),
    "Beyaz Eşya & Elektrikli Aletler": ("Buzdolabı, çamaşır makinesi vb.", "3.10.4", 10),
    "Atölye Makineleri & El Aletleri": ("Taşınabilir elektrikli makine ve el aletleri", "3.45", 10),
    "Laboratuvar Ekipmanları": ("Laboratuvar cihazları", "3.13.8.4", 6),
    "Müzik Aletleri": ("Eğitimde kullanılan diğer kıymetler", "52.2", 6),
    "Oyun Parkı & Spor Ekipmanları": ("Spor ve oyun ekipmanı", "59.4.1", 10),
    "Taşıtlar (Araç Alımı)": ("Taşıtlar (otomobil, minibüs, hafif ticari)", "6.1 / 6.2", 5),
    "Halı, Perde & Mefruşat": ("Perde, stor, mefruşat", "3.15", 5),
}
MOBILYA = ("Mobilya ve mefruşat", "3.1", 5)
DIGER_SINIF = ("Diğer demirbaşlar", "3.95", 5)
MOBILYA_ALTLARI = {
    "Masa", "Sandalye", "Koltuk & Kanepe", "Dolap & Vestiyer", "Raf & Kitaplık",
    "Öğrenci Sırası", "Tabure, Puf & Bank", "Yazı Tahtası & Pano", "Diğer Mobilya & Ekipman",
}
TASIT = "Taşıtlar (Araç Alımı)"


def sinif(alt_grup):
    if alt_grup in SINIFLAR:
        return SINIFLAR[alt_grup]
    if alt_grup in MOBILYA_ALTLARI:
        return MOBILYA
    return DIGER_SINIF


class Sinirlar(dict):
    """{yıl: sınır} + sınırın hangi yıla göre seçileceği (esas) ve hesap döneminin başlangıç ayı."""
    esas, bas_ay = "takvim", 1


def sinirlar(con):
    t = Sinirlar(con.execute("SELECT yil, sinir FROM vuk_sinirlari"))
    r = con.execute("SELECT deger FROM ayar WHERE anahtar = ?", [ESAS_AYARI]).fetchone()
    t.esas = "donem" if r and r[0] == "donem" else "takvim"
    t.bas_ay = dn.bas_ay(con)
    return t


def sinir_yili(tablo, tarih):
    """Faturanın tarihine göre sınırı belirleyen yıl (takvim yılı ya da hesap döneminin başladığı yıl)."""
    if getattr(tablo, "esas", "takvim") == "donem":
        return int(dn.anahtar(tarih, getattr(tablo, "bas_ay", 1)))
    return int(str(tarih)[:4])


def tarih_siniri(tablo, tarih):
    return yil_siniri(tablo, sinir_yili(tablo, tarih))


def yil_siniri(tablo, yil):
    """Yılın sınırı; tabloda yoksa en yakın önceki (ya da ilk) yılın sınırı."""
    if not tablo:
        return None
    if yil in tablo:
        return tablo[yil]
    onceki = [y for y in tablo if y <= yil]
    return tablo[max(onceki)] if onceki else tablo[min(tablo)]


AKTIF = "Aktifleştir"
TOPLU = "Toplu alım – değerlendir"
GIDER = "Gider yazılabilir"


def karar_ver(alt_grup, tutar, miktar, sinir):
    """VUK md. 313: birim maliyet sınırı aşıyorsa aktifleştirme adayı. Taşıt her zaman aktif."""
    adet = miktar if miktar and miktar > 0 else 1.0
    if alt_grup == TASIT:
        return AKTIF
    if sinir and tutar / adet > sinir:
        return AKTIF
    if sinir and tutar > 10 * sinir and miktar and miktar >= 10:
        return TOPLU
    return GIDER


def liste(con, f, guncel_kur=None):
    """Demirbaş kalemlerini sabit kıymet önerisiyle döndürür."""
    birimler = f[0]
    kosul, deger = ["s.grup = ?", "s.analiz = 1", "s.tl_net_tutar > 0"], [g.DEMIRBAS]
    if birimler:
        kosul.append(f"s.birim IN ({', '.join('?' for _ in birimler)})")
        deger += list(birimler)
    df = pd.read_sql_query(
        "SELECT s.tarih, s.birim, f.fatura_no, sa.unvan AS firma, s.mal_adi, s.aciklama, "
        "s.alt_grup, s.miktar, s.birim_adi, s.tl_net_tutar AS tutar, s.usd_net_tutar AS usd "
        "FROM satirlar s JOIN faturalar f ON f.uuid = s.fatura_uuid "
        "LEFT JOIN saticilar sa ON sa.vkn = s.satici_vkn "
        f"WHERE {' AND '.join(kosul)} ORDER BY s.tarih", con, params=deger)
    if df.empty:
        return df
    tablo = sinirlar(con)
    bas = tablo.bas_ay
    bu_donem = int(dn.anahtar(date.today().isoformat(), bas))
    df["yil"] = df["tarih"].str.slice(0, 4).astype(int)
    df["donem"] = df["tarih"].map(lambda t: int(dn.anahtar(t, bas)))
    adet = df["miktar"].where(df["miktar"] > 0, 1.0)
    df["birim_maliyet"] = df["tutar"] / adet
    df["sinir"] = df["tarih"].map(lambda t: tarih_siniri(tablo, t))
    siniflar = df["alt_grup"].map(sinif)
    df["sinif"] = siniflar.map(lambda s: s[0])
    df["liste_no"] = siniflar.map(lambda s: s[1])
    df["omur"] = siniflar.map(lambda s: s[2])

    df["karar"] = [karar_ver(r.alt_grup, r.tutar, r.miktar, r.sinir) for r in df.itertuples()]
    yillik = df["tutar"] / df["omur"]
    gecen = (bu_donem - df["donem"] + 1).clip(lower=0)
    # Taşıtta kıst: alındığı ay dahil dönem sonuna kalan ay ÷ 12 (ay kesri tam ay); kalan tutar son yılda itfa edilir
    kalan_ay = df["tarih"].map(lambda t: 12 - ((int(t[5:7]) - bas) % 12))
    df["ilk_donem_orani"] = (kalan_ay / 12.0).where(df["alt_grup"] == TASIT, 1.0)
    df["yillik_amortisman"] = yillik
    birikmis = yillik * df["ilk_donem_orani"] + yillik * (gecen - 1).clip(lower=0)
    # gecen == omur iken taşıtta kıst kalanı henüz itfa edilmemiştir (yazılımcı incelemesi 27.11.2026); diğerlerinde formül zaten tutara eşittir
    df["birikmis"] = birikmis.where(gecen > 0, 0.0).where(gecen <= df["omur"], df["tutar"]).clip(upper=df["tutar"])
    df["net_deger"] = df["tutar"] - df["birikmis"]
    df["bugunku_deger"] = df["usd"] * guncel_kur if guncel_kur else None
    return df
