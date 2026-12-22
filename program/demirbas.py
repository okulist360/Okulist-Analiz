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

from datetime import date, datetime

import pandas as pd
import pandas_ayar  # noqa: F401  (Akıllı Uygulama Denetimi: pyarrow parçalarına gerek kalmasın)

import donem as dn
import gruplama as g
import vuk_omur as vo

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


def sinif_sec(karar, grup, alt_grup, kalem=None, mal_adi=None):
    """(sınıf, liste no, süre). Sıra (karar 19.12.2026, VUK faydalı ömür listesi): kullanıcının seçtiği kalem → özel maliyet
    (56, 5 yıl; kira süresi girilirse o) → Tamir Bakım / Bilişim'de ürün adından kalem önerisi, yoksa grubun süresi → Demirbaş'ta alt grubun
    sınıfı. Kararla girilen süre (liste içinde) hepsinden önce gelir."""
    if kalem in vo.KALEMLER:
        return vo.kalem(kalem)[:3]
    if karar == K_OZEL:
        return vo.kalem(vo.OZEL_MALIYET)[:3]
    if grup in SABIT_SINIF:
        k = vo.kalem_oner(mal_adi)
        return vo.kalem(k)[:3] if k else SABIT_SINIF[grup]
    return sinif(alt_grup)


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


# ------------------------------------------------------------------ sabit kıymet onay listesi (19.12.2026)
#  tasarımı. Sınırı aşan Demirbaş / Tamir Bakım / Bilişim satırı “onay bekler”;
# karar verilene dek bugünkü öneri geçerlidir (Demirbaş → 25x, diğerleri → kendi gider hesabı). Karar satıra yazılır
# (`sabit_karar`), “bu kalemi hep böyle” aynı gruptaki aynı adlı alımlara (`sabit_kural`). Karar bütçe, fiş dökümü / Luca ve bu
# listeye `butce._kod_ve_ad` üzerinden aynı yansır. Süreler VUK faydalı ömür listesinden (karar 19.12.2026, vuk_omur.py); 264'te kira süresi yazılabilir.
ONAY_GRUPLARI = (g.DEMIRBAS, g.TAMIR, g.BILISIM)
K_SABIT, K_GIDER, K_OZEL = "sabit", "gider", "ozel"
KARARLAR = (K_SABIT, K_GIDER, K_OZEL)
KARAR_ADI = {K_SABIT: "Sabit kıymet", K_GIDER: "Gider", K_OZEL: "Özel maliyet (264)"}
OZEL = "Özel maliyet"            # liste “Karar” sütunu
OZEL_SURE = vo.sure(vo.OZEL_MALIYET)   # kira süresi girilmezse: listenin 56. sırası (kira müddeti belli olmayanlar, 5 yıl)
# Tamir Bakım: yenileme kıymetin kendi süresine bağlıdır; kalem seçilmezse 10 yıl (listede ayrı sıra yok). Bilişim: 4.3 Bilgisayar yazılımları.
SABIT_SINIF = {g.TAMIR: ("Tesis, makine ve cihazlar (tamir / yenileme)", "-", 10),
               g.BILISIM: (vo.KALEMLER[vo.YAZILIM][0], vo.KALEMLER[vo.YAZILIM][1], vo.KALEMLER[vo.YAZILIM][2])}
KARAR_TABLOLARI = (
    "CREATE TABLE IF NOT EXISTS sabit_karar (fatura_uuid TEXT NOT NULL, sira INTEGER NOT NULL, karar TEXT NOT NULL, sure INTEGER, "
    "kim TEXT, zaman TEXT, kalem TEXT, PRIMARY KEY (fatura_uuid, sira))",
    "CREATE TABLE IF NOT EXISTS sabit_kural (grup TEXT NOT NULL, anahtar TEXT NOT NULL, karar TEXT NOT NULL, sure INTEGER, "
    "kim TEXT, zaman TEXT, kalem TEXT, PRIMARY KEY (grup, anahtar))")


def kararlar(con):
    """({(uuid, sıra): (karar, süre, kalem)}, {(grup, ad anahtarı): (karar, süre, kalem)}, {(grup, ad anahtarı): (başlangıç tarihi,
    şube)}, {kilitli fatura uuid}); tablolar yoksa boş. Kapsam (V.1.1.4, sınama F-30): kural yalnız başlangıç tarihinden SONRAKİ
    alımlara, şube doluysa yalnız o şubeye uygulanır; eski kurallarda ikisi boştur (bugünkü gibi). Kilitli faturalara (Luca'ya aktarılmış
    ya da kapalı ayda, sınama F-31) kural uygulanmaz; satır kararı olduğu gibi kalır."""
    try:
        satir = {(u, int(i)): (k, s, m) for u, i, k, s, m in con.execute("SELECT fatura_uuid, sira, karar, sure, kalem FROM sabit_karar")}
        kural = {(gr, a): (k, s, m) for gr, a, k, s, m in con.execute("SELECT grup, anahtar, karar, sure, kalem FROM sabit_kural")}
    except Exception:
        return {}, {}
    try:
        kapsam = {(gr, a): (b or None, br or None, z or "") for gr, a, b, br, z in
                  con.execute("SELECT grup, anahtar, bas_tarih, birim, zaman FROM sabit_kural")}
    except Exception:           # sütunlar henüz yok (yükseltilmemiş veri tabanı): eski davranış
        kapsam = {}
    return satir, kural, kapsam, ({u: z for u, (_, z) in kilitli_faturalar(con).items()} if kural else {})


LUCA_KILIDI = ("Bu fatura Luca'ya aktarıldı ({ay}). Kararı değiştirmek için önce faturanın 'kaydedildi' işaretini kaldırın; "
               "Luca'daki fişi de düzeltmeniz gerekir.")
AY_KILIDI = ("Bu fatura kapatılmış aya ({ay}) düşüyor. Kararı değiştirmek için önce Muhasebe › Ay kapanışı'ndan ayın kilidini açın; "
             "Luca'ya aktardıysanız oradaki fişi de düzeltmeniz gerekir.")


def _kapali_birim_aylari(con):
    """Kayıt modülünde kapatılmış aylar: {(şube birimi, 'YYYY-AA'): kapanış zamanı}; modül / dosya yoksa boş (yalnız okur)."""
    import veritabani as vt_
    return vt_.kayit_kapali_aylari()


def kilitli_faturalar(con):
    """Fiş dökümü kullanıcı görmeden değişmemesi gereken faturalar (V.1.1.4, sınama F-31): {uuid: (ileti, kilit zamanı)}. “Luca'ya
    kaydedildi” işaretli faturalar ile ayı (kayıt ayı, yoksa fatura ayı) Kayıt modülünde kapatılmış faturalar."""
    sonuc = {}
    try:
        for u, ay, z in con.execute("SELECT k.uuid, COALESCE(NULLIF(k.kayit_ay, ''), substr(f.tarih, 1, 7)), k.zaman FROM fatura_kayit k "
                                    "LEFT JOIN faturalar f ON f.uuid = k.uuid WHERE k.kaydedildi = 1"):
            sonuc[u] = (LUCA_KILIDI.format(ay=f"{ay[5:7]}.{ay[:4]}" if ay else ""), z or "")
    except Exception:
        pass
    kapali = _kapali_birim_aylari(con)
    if kapali:
        for u, birim, ay in con.execute("SELECT f.uuid, f.birim, COALESCE(NULLIF(k.kayit_ay, ''), substr(f.tarih, 1, 7)) FROM faturalar f "
                                        "LEFT JOIN fatura_kayit k ON k.uuid = f.uuid"):
            if u not in sonuc and (birim, ay) in kapali:
                sonuc[u] = (AY_KILIDI.format(ay=f"{ay[5:7]}.{ay[:4]}"), kapali[(birim, ay)])
    return sonuc


def _kural_tutar_mi(r, kapsam, kilit=None):
    """Kural bu satıra uygulanır mı: başlangıç tarihinden sonra (aynı gün değil), şube doluysa aynı şube; fatura kilitliyse yalnız
    kilitten önce konmuş kural (Luca'ya giden fiş o kuralla üretildi; sonradan konan kural o fişi değiştirmez)."""
    bas, birim, zaman = kapsam or (None, None, "")
    if kilit is not None and not (zaman and zaman <= kilit):
        return False
    if bas and not str(getattr(r, "tarih", "") or "")[:10] > bas:
        return False
    return not birim or getattr(r, "birim", None) == birim


def onay_adayi(r, sinir_tablosu):
    """Satır onay listesine girer mi: Demirbaş'ta bugünkü kural gider demiyorsa; Tamir / Bilişim'de birim tutar sınırı aşıyorsa."""
    if r.grup not in ONAY_GRUPLARI or not r.tutar or r.tutar <= 0:
        return False
    sinir = tarih_siniri(sinir_tablosu, r.tarih)
    if r.grup == g.DEMIRBAS:
        return karar_ver(r.alt_grup, abs(r.tutar), r.miktar, sinir) != GIDER
    adet = r.miktar if r.miktar and r.miktar > 0 else 1.0
    return bool(sinir) and abs(r.tutar) / adet > sinir


def satir_karari(r, kar, sinir_tablosu):
    """Satıra verilmiş karar (karar, süre) ya da None. Kural yalnız onay adayı satıra uygulanır."""
    if not kar or r.grup not in ONAY_GRUPLARI:
        return None
    satir, kural = kar[0], kar[1]
    kapsam, kilitli = (kar[2], kar[3]) if len(kar) > 3 else ({}, {})
    k = satir.get((getattr(r, "fatura_uuid", None), getattr(r, "sira", None)))
    if k is None and kural and onay_adayi(r, sinir_tablosu):
        a = (r.grup, g.anahtar(r.mal_adi or ""))
        if a in kural and _kural_tutar_mi(r, kapsam.get(a), kilitli.get(getattr(r, "fatura_uuid", None))):
            k = kural[a]
    return k


def onay_bekleyenler(con, birimler=None):
    """Karar bekleyen satırlar, bugünkü öneriyle."""
    kosul = [f"s.grup IN ({', '.join('?' for _ in ONAY_GRUPLARI)})", "s.analiz = 1", "s.tl_net_tutar > 0"]
    deger = list(ONAY_GRUPLARI)
    if birimler:
        kosul.append(f"s.birim IN ({', '.join('?' for _ in birimler)})")
        deger += list(birimler)
    df = pd.read_sql_query(
        "SELECT s.fatura_uuid, s.sira, s.tarih, s.birim, f.fatura_no, COALESCE(sa.unvan, f.satici_unvan) AS firma, s.mal_adi, s.grup, "
        "COALESCE(s.alt_grup, '') AS alt_grup, s.miktar, s.tl_net_tutar AS tutar FROM satirlar s JOIN faturalar f ON f.uuid = s.fatura_uuid "
        f"LEFT JOIN saticilar sa ON sa.vkn = s.satici_vkn WHERE {' AND '.join(kosul)} ORDER BY s.tarih DESC", con, params=deger)
    if df.empty:
        return df
    tablo, kar = sinirlar(con), kararlar(con)
    tut = [onay_adayi(r, tablo) and satir_karari(r, kar, tablo) is None for r in df.itertuples()]
    df = df[tut].copy()
    adet = df["miktar"].where(df["miktar"] > 0, 1.0)
    df["birim_maliyet"] = df["tutar"] / adet
    df["sinir"] = df["tarih"].map(lambda t: tarih_siniri(tablo, t))
    df["oneri"] = df["grup"].map(lambda x: KARAR_ADI[K_SABIT] if x == g.DEMIRBAS else KARAR_ADI[K_GIDER])
    df["kalem_oneri"] = df["mal_adi"].map(vo.kalem_oner)      # emin olunmazsa boş: kullanıcı seçer
    # sınama F-31: Luca'ya aktarılmış / kapalı aydaki faturanın satırı listede kalır ama karar verilemez (önce işaret / kilit kaldırılır)
    kilit = kilitli_faturalar(con)
    df["kilit"] = df["fatura_uuid"].map(lambda u: kilit[u][0] if u in kilit else "")
    return df.reset_index(drop=True)


def onay_sayisi(con, birimler=None):
    """Karar verilebilir bekleyen satır sayısı (Luca'ya aktarılmış / kapalı aydaki faturaların satırları sayılmaz)."""
    df = onay_bekleyenler(con, birimler)
    return int((df["kilit"] == "").sum()) if not df.empty else 0


def karar_yaz(con, satirlar, karar, sure=None, hep=False, kim=None, kalem=None):
    """satirlar: [(uuid, sıra, grup, mal adı)]. Karar satıra (ve “hep böyle” ise gruptaki aynı adlı alımlara) yazılır; veri sürümü artar.
    kalem: VUK faydalı ömür listesi kalemi (vuk_omur); süre boşsa kalemin listedeki süresi geçerlidir, girilen süre her zaman önce gelir."""
    import veritabani as vt
    if karar not in KARARLAR:
        raise ValueError("Geçersiz karar.")
    sure = int(sure) if sure not in (None, "") else None
    if sure is not None and not 1 <= sure <= 50:
        raise ValueError("Süre 1 ile 50 yıl arasında olmalı.")
    kalem = kalem or None
    if kalem is not None and kalem not in vo.KALEMLER:
        raise ValueError("Geçersiz VUK listesi kalemi.")
    if karar == K_GIDER:
        sure = kalem = None
    zaman = date.today().isoformat()
    bilgi = _satir_bilgileri(con, satirlar)
    tablo, kilit = sinirlar(con), kilitli_faturalar(con)
    for u, i, gr, ad in satirlar:
        if gr not in ONAY_GRUPLARI:
            raise ValueError("Yalnız Demirbaş, Tamir Bakım ve Bilişim satırlarına karar verilir.")
        r = bilgi.get((u, int(i)))
        if r is None or not onay_adayi(r, tablo):        # sınama F-32: yalnız onay listesine giren satır
            raise ValueError("Bu satır onay beklemiyor (sınırı aşmıyor ya da gider grubunda değil); karar yalnız onay listesindeki satırlara verilir.")
        if u in kilit:                                    # sınama F-31
            raise ValueError(kilit[u][0])
    kurallar = _kural_kapsamlari(bilgi, satirlar, karar) if hep else {}
    engel = _kilitli_kural_kullanimi(con, list(kurallar))
    if engel:
        raise ValueError(engel)
    for u, i, gr, ad in satirlar:
        con.execute("INSERT OR REPLACE INTO sabit_karar (fatura_uuid, sira, karar, sure, kim, zaman, kalem) VALUES (?, ?, ?, ?, ?, ?, ?)",
                    [u, int(i), karar, sure, kim, zaman, kalem])
    simdi = datetime.now().isoformat(timespec="seconds")      # kilitli faturayla karşılaştırılır (saniyeli)
    for (gr, a), (bas, birim) in kurallar.items():
        con.execute("INSERT OR REPLACE INTO sabit_kural (grup, anahtar, karar, sure, kim, zaman, kalem, bas_tarih, birim) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)", [gr, a, karar, sure, kim, simdi, kalem, bas, birim])
    vt.veri_degisti(con)


def _satir_bilgileri(con, satirlar):
    """{(uuid, sıra): satır} – onay adaylığı ve kural kapsamı için (grup, alt grup, tutar, miktar, tarih, şube, ad)."""
    sonuc = {}
    for u, i, *_ in satirlar:
        df = pd.read_sql_query("SELECT fatura_uuid, sira, grup, COALESCE(alt_grup, '') AS alt_grup, miktar, tl_net_tutar AS tutar, tarih, "
                               "birim, mal_adi FROM satirlar WHERE fatura_uuid = ? AND sira = ?", con, params=[u, int(i)])
        if not df.empty:
            sonuc[(u, int(i))] = next(df.itertuples())
    return sonuc


def _kural_kapsamlari(bilgi, satirlar, karar):
    """“Hep böyle” kuralları: {(grup, ad anahtarı): (başlangıç tarihi, şube)}. Başlangıç: kuralın konduğu satırların en geç fatura
    tarihi (kural yalnız SONRAKİ alımlara); özel maliyette şube o satırların şubesi (kira süresi bir binaya aittir)."""
    sonuc = {}
    for u, i, gr, ad in satirlar:
        if not (ad or "").strip():
            continue
        r = bilgi[(u, int(i))]
        a = (gr, g.anahtar(ad))
        bas, birim = sonuc.get(a, (None, None))
        t = str(r.tarih or "")[:10]
        if karar == K_OZEL and birim is not None and birim != r.birim:
            raise ValueError("Özel maliyette “hep böyle” tek şubenin satırlarıyla kurulur (kira süresi bir binaya aittir). "
                             "Şubeleri ayrı ayrı kaydedin.")
        sonuc[a] = (max(bas or t, t), r.birim if karar == K_OZEL else None)
    return sonuc


def _kilitli_kural_kullanimi(con, anahtarlar):
    """Kuralı değiştirmek / kaldırmak Luca'ya aktarılmış ya da kapalı aydaki bir faturanın fişini değiştirecekse o faturanın iletisi."""
    if not anahtarlar:
        return None
    kar, kilit = kararlar(con), kilitli_faturalar(con)
    if len(kar) < 4 or not kilit or not kar[1]:
        return None
    tablo = sinirlar(con)
    for u, (ileti, _) in kilit.items():
        df = pd.read_sql_query("SELECT fatura_uuid, sira, grup, COALESCE(alt_grup, '') AS alt_grup, miktar, tl_net_tutar AS tutar, tarih, "
                               "birim, mal_adi FROM satirlar WHERE fatura_uuid = ?", con, params=[u])
        for r in df.itertuples():
            a = (r.grup, g.anahtar(r.mal_adi or ""))
            if a in anahtarlar and (u, int(r.sira)) not in kar[0] and satir_karari(r, kar, tablo) is not None:
                return ileti
    return None


def kural_onizleme(con, satirlar, karar):
    """“Hep böyle” kaydedilmeden önce: kuralın ŞU AN alacağı, onay bekleyen öbür satırlar (tarih, şube, tutar) – sınama F-30."""
    bilgi = _satir_bilgileri(con, satirlar)
    if len(bilgi) != len(satirlar):
        return pd.DataFrame(columns=["tarih", "birim", "mal_adi", "tutar"])
    kapsam = _kural_kapsamlari(bilgi, satirlar, karar)
    bek = onay_bekleyenler(con)
    if bek.empty or not kapsam:
        return pd.DataFrame(columns=["tarih", "birim", "mal_adi", "tutar"])
    secili = {(u, int(i)) for u, i, *_ in satirlar}
    kilit = kilitli_faturalar(con)
    tut = []
    for r in bek.itertuples():
        a = (r.grup, g.anahtar(r.mal_adi or ""))
        tut.append(a in kapsam and (r.fatura_uuid, int(r.sira)) not in secili and r.fatura_uuid not in kilit
                   and _kural_tutar_mi(r, (*kapsam[a], "")))
    return bek[tut][["tarih", "birim", "mal_adi", "tutar"]].reset_index(drop=True)


def karar_geri_al(con, satirlar, kural_da=False):
    """Kararı siler: satır yeniden onay bekler (kural_da: aynı adlı alımların “hep böyle” kuralı da kalkar). Luca'ya aktarılmış ya da
    kapalı aydaki faturanın satırında (ya da kuralı böyle bir faturada kullanılıyorsa) geri alınmaz (sınama F-31)."""
    import veritabani as vt
    kilit = kilitli_faturalar(con)
    for u, i, gr, ad in satirlar:
        if u in kilit:
            raise ValueError(kilit[u][0])
    if kural_da:
        engel = _kilitli_kural_kullanimi(con, [(gr, g.anahtar(ad or "")) for _, _, gr, ad in satirlar])
        if engel:
            raise ValueError(engel)
    for u, i, gr, ad in satirlar:
        con.execute("DELETE FROM sabit_karar WHERE fatura_uuid = ? AND sira = ?", [u, int(i)])
        if kural_da:
            con.execute("DELETE FROM sabit_kural WHERE grup = ? AND anahtar = ?", [gr, g.anahtar(ad or "")])
    vt.veri_degisti(con)


def verilen_kararlar(con):
    """Kararı verilmiş satırlar (satır kararı) ve kurallar."""
    try:
        s = pd.read_sql_query(
            "SELECT k.fatura_uuid, k.sira, s.tarih, s.birim, s.mal_adi, s.grup, s.tl_net_tutar AS tutar, k.karar, k.sure, k.kalem, k.zaman "
            "FROM sabit_karar k JOIN satirlar s ON s.fatura_uuid = k.fatura_uuid AND s.sira = k.sira ORDER BY s.tarih DESC", con)
        r = pd.read_sql_query("SELECT grup, anahtar, karar, sure, kalem, zaman FROM sabit_kural ORDER BY grup, anahtar", con)
    except Exception:
        return pd.DataFrame(), pd.DataFrame()
    return s, r


def liste(con, f, guncel_kur=None):
    """Demirbaş kalemlerini sabit kıymet önerisiyle döndürür; onay listesinde sabit kıymet / özel maliyet kararı verilen
    Tamir Bakım ve Bilişim satırları da listeye girer (karar her zaman öneriden önce gelir)."""
    birimler = f[0]
    kosul, deger = [f"s.grup IN ({', '.join('?' for _ in ONAY_GRUPLARI)})", "s.analiz = 1", "s.tl_net_tutar > 0"], list(ONAY_GRUPLARI)
    if birimler:
        kosul.append(f"s.birim IN ({', '.join('?' for _ in birimler)})")
        deger += list(birimler)
    df = pd.read_sql_query(
        "SELECT s.fatura_uuid, s.sira, s.grup, s.tarih, s.birim, f.fatura_no, sa.unvan AS firma, s.mal_adi, s.aciklama, "
        "s.alt_grup, s.miktar, s.birim_adi, s.tl_net_tutar AS tutar, s.usd_net_tutar AS usd "
        "FROM satirlar s JOIN faturalar f ON f.uuid = s.fatura_uuid "
        "LEFT JOIN saticilar sa ON sa.vkn = s.satici_vkn "
        f"WHERE {' AND '.join(kosul)} ORDER BY s.tarih", con, params=deger)
    if df.empty:
        return df
    tablo = sinirlar(con)
    kar = kararlar(con)
    df["tutar"] = df["tutar"].astype(float)
    _k = [satir_karari(r, kar, tablo) for r in df.itertuples()]
    df["_karar"] = [k[0] if k else None for k in _k]
    df["_sure"] = [k[1] if k else None for k in _k]
    df["_kalem"] = [k[2] if k and len(k) > 2 else None for k in _k]
    df = df[(df["grup"] == g.DEMIRBAS) | df["_karar"].isin([K_SABIT, K_OZEL])].reset_index(drop=True)
    if df.empty:
        return df
    bas = tablo.bas_ay
    bu_donem = int(dn.anahtar(date.today().isoformat(), bas))
    df["yil"] = df["tarih"].str.slice(0, 4).astype(int)
    df["donem"] = df["tarih"].map(lambda t: int(dn.anahtar(t, bas)))
    adet = df["miktar"].where(df["miktar"] > 0, 1.0)
    df["birim_maliyet"] = df["tutar"] / adet
    df["sinir"] = df["tarih"].map(lambda t: tarih_siniri(tablo, t))
    siniflar = pd.Series([sinif_sec(k, gr, a, m, ad) for k, gr, a, m, ad in zip(df["_karar"], df["grup"], df["alt_grup"], df["_kalem"], df["mal_adi"])],
                         index=df.index)
    df["sinif"] = siniflar.map(lambda s: s[0])
    df["liste_no"] = siniflar.map(lambda s: s[1])
    df["omur"] = siniflar.map(lambda s: s[2])
    df["omur"] = [int(s) if s and s == s else o for s, o in zip(df["_sure"], df["omur"])]   # kararla girilen süre (kira süresi vb.)

    _oneri = [karar_ver(r.alt_grup, r.tutar, r.miktar, r.sinir) for r in df.itertuples()]
    df["karar"] = [{K_SABIT: AKTIF, K_GIDER: GIDER, K_OZEL: OZEL}.get(k, o) for k, o in zip(df["_karar"], _oneri)]
    df["onay"] = ["Karar verildi" if k else ("Onay bekliyor" if o != GIDER else "") for k, o in zip(df["_karar"], _oneri)]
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
