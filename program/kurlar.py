"""TCMB döviz kurları.

Kurlar yerel 'kurlar' tablosunda tutulur; program internetsiz çalışır.
"Kurları güncelle" yalnızca eksik günleri TCMB'den indirir.

Kural: bir faturaya, fatura tarihinden ÖNCEKİ son iş günü ilan edilen TCMB
döviz alış kuru uygulanır (VUK uygulaması; pazartesi tarihli fatura -> cuma ilanı).
"""

import bisect
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta

from lxml import etree

TCMB_ADRES = "https://www.tcmb.gov.tr/kurlar/{yyyymm}/{ggaayyyy}.xml"
TCMB_BUGUN = "https://www.tcmb.gov.tr/kurlar/today.xml"


BAGLANTI_SINAMA_SN = 8
ULASILAMADI = "TCMB'ye ulaşılamadı. İnternet bağlantınızı denetleyip yeniden deneyin."


def _gunluge(metin):
    """Ham bağlantı hatası ekrana değil program günlüğüne (sunucu çıktısı veri\\program.log'a yazılır)."""
    import sys
    print(f"{datetime.now():%Y-%m-%d %H:%M:%S} Kurlar: {metin}", file=sys.stderr, flush=True)


def _cek(adres, zaman_asimi=15):
    istek = urllib.request.Request(adres, headers={"User-Agent": "Mozilla/5.0 (fatura-okuyucu)"})
    with urllib.request.urlopen(istek, timeout=zaman_asimi) as yanit:
        return yanit.read()


def _coz(veri):
    """TCMB XML'inden (ilan tarihi, usd alış, usd satış, eur alış)."""
    kok = etree.fromstring(veri)
    tarih = datetime.strptime(kok.get("Tarih"), "%d.%m.%Y").date().isoformat()

    def deger(kod, alan):
        el = kok.find(f"Currency[@CurrencyCode='{kod}']/{alan}")
        return float(el.text) if el is not None and el.text else None

    return tarih, deger("USD", "ForexBuying"), deger("USD", "ForexSelling"), deger("EUR", "ForexBuying")


def gecerli_tarih(metin):
    """'YYYY-AA-GG' → date; biçimi bozuk ya da 2000 öncesi tarihte None. Eski sürümde kaydedilmiş bozuk fatura tarihi
    (28.11.2026) kur adımlarını durdurmasın diye kullanılır."""
    try:
        t = date.fromisoformat(str(metin or "")[:10])
    except ValueError:
        return None
    return t if t.year >= 2000 else None


def ilk_fatura_tarihi(con):
    """Kur indirmenin başlayacağı en eski GEÇERLİ fatura tarihi ('YYYY-AA-GG') ya da None."""
    for (t,) in con.execute("SELECT DISTINCT tarih FROM faturalar WHERE tarih >= '2000' ORDER BY tarih"):
        if gecerli_tarih(t):
            return str(t)[:10]
    return None


def son_kur_tarihi(con):
    return con.execute("SELECT MAX(tarih) FROM kurlar").fetchone()[0]      # tatil satırları (boş kur) da dahil: indirme buradan devam eder


def guncelle(con, ilerleme=None, ilk=None):
    """Eksik günlerin kurunu TCMB'den indirir.

    Son kayıtlı günden bugüne kadar olan günler indirilir. `ilk` (en eski fatura
    tarihi, "YYYY-AA-GG") verilirse ve tablodaki ilk günden önceyse, aradaki günler
    de (15 gün payla) indirilir.
    Dönen: (eklenen gün sayısı, hata mesajı ya da None)
    """
    bugun = date.today()
    son = son_kur_tarihi(con)
    en_eski = con.execute("SELECT MIN(tarih) FROM kurlar").fetchone()[0]
    ilk_t = gecerli_tarih(ilk)          # kayıtlı bozuk / çok eski tarih (ör. 0001-01-01) indirme aralığını belirlemez
    ilk_gun = ilk_t - timedelta(days=15) if ilk_t else None
    gunler = []
    if not son:
        bas = ilk_gun or bugun - timedelta(days=30)
        gunler = [bas + timedelta(days=i) for i in range((bugun - bas).days + 1)]
    else:
        if ilk_gun and ilk_gun < date.fromisoformat(en_eski):
            bitis = date.fromisoformat(en_eski)
            gunler += [ilk_gun + timedelta(days=i) for i in range((bitis - ilk_gun).days)]
        bas = date.fromisoformat(son) + timedelta(days=1)
        gunler += [bas + timedelta(days=i) for i in range((bugun - bas).days + 1)]
        # 27.11.2026: aradaki eksik iş günleri (indirme sırasında hata verip atlanmış) yeniden denenir;
        # resmî tatiller (TCMB 404) boş satırla işaretlendiği için tekrar tekrar istenmez.
        kayitli = {r[0] for r in con.execute("SELECT tarih FROM kurlar")}
        e0, s0 = date.fromisoformat(en_eski), date.fromisoformat(son)
        gunler += [g for g in (e0 + timedelta(days=i) for i in range((s0 - e0).days)) if g.isoformat() not in kayitli]
    gunler = sorted({g for g in gunler if g.weekday() < 5})
    if gunler:                  # V.1.1.4: bağlantı yoksa ~80 sn yüzlerce deneme yerine en çok ~10 sn bekleyip kısa ileti
        try:
            _cek(TCMB_BUGUN, zaman_asimi=BAGLANTI_SINAMA_SN)
        except urllib.error.HTTPError:
            pass                # sunucuya ulaşıldı (bugünün kuru henüz ilan edilmemiş olabilir): indirme sürer
        except Exception as e:  # noqa: BLE001 – internet yok, ad çözülemedi, zaman aşımı
            _gunluge(f"TCMB bağlantı denemesi: {e!r}")
            return 0, ULASILAMADI
    def gun_cek(g):
        """(kayıt ya da None, hata ya da None). Resmi tatilde (404) kur ilan edilmez."""
        adres = TCMB_BUGUN if g == bugun else TCMB_ADRES.format(
            yyyymm=g.strftime("%Y%m"), ggaayyyy=g.strftime("%d%m%Y"))
        for deneme in range(3):
            try:
                return _coz(_cek(adres)), None
            except urllib.error.HTTPError as e:
                if e.code == 404:          # resmî tatil: boş satırla işaretlenir (bugünün kuru henüz ilan edilmemiş olabilir – işaretlenmez)
                    return ((g.isoformat(), None, None, None) if g != bugun else None), None
                hata = f"TCMB'ye ulaşılamadı ({e.code})."
            except Exception as e:  # internet yok, zaman aşımı vb. – ham ileti yalnız günlüğe
                _gunluge(f"TCMB {g.isoformat()}: {e!r}")
                hata = ULASILAMADI
        return None, hata

    eklenen, hata, ardisik_hata = 0, None, 0
    # Günlük dosyalar aynı anda birkaç istekle indirilir (tek tek indirmek yıllar için çok sürer)
    with ThreadPoolExecutor(max_workers=8) as havuz:
        for i, (kayit, h) in enumerate(havuz.map(gun_cek, gunler), start=1):
            if h:
                hata, ardisik_hata = h, ardisik_hata + 1
                if ardisik_hata >= 16:  # bağlantı yok: kalan istekleri bekleme
                    havuz.shutdown(wait=False, cancel_futures=True)
                    break
                continue
            ardisik_hata = 0
            if kayit:
                cur = con.execute(
                    "INSERT OR IGNORE INTO kurlar (tarih, usd_alis, usd_satis, eur_alis) "
                    "VALUES (?, ?, ?, ?)", kayit)
                eklenen += cur.rowcount if kayit[1] is not None else 0
            if i % 50 == 0:
                con.commit()  # ilerleme kaydedilsin, veritabanı uzun süre kilitli kalmasın
            if ilerleme:
                ilerleme(i / len(gunler), gunler[i - 1])
    con.commit()
    return eklenen, hata


class KurTablosu:
    """Bellekteki kur tablosu: fatura tarihine göre uygulanacak kuru bulur."""

    def __init__(self, con):
        satirlar = con.execute(
            "SELECT tarih, usd_alis, eur_alis FROM kurlar WHERE usd_alis IS NOT NULL ORDER BY tarih"
        ).fetchall()
        self.tarihler = [r[0] for r in satirlar]
        self.usd = [r[1] for r in satirlar]
        self.eur = [r[2] for r in satirlar]

    def __bool__(self):
        return bool(self.tarihler)

    def uygulanan(self, fatura_tarihi):
        """(kur tarihi, usd alış, eur alış): fatura tarihinden önceki son ilan."""
        gun = gecerli_tarih(fatura_tarihi)
        if gun is None:                    # kayıtlı tarih bozuksa kur uygulanmaz; yükleme / kur güncelleme durmaz
            return None, None, None
        fatura_tarihi = gun.isoformat()
        i = bisect.bisect_left(self.tarihler, fatura_tarihi) - 1
        if i < 0:
            return None, None, None
        # Kur tablosunda uzun bir boşluk varsa (indirilmemiş dönem) kullanma.
        # Bayram tatilleri 9-10 güne uzayabildiği için sınır 15 gün.
        if (gun - date.fromisoformat(self.tarihler[i])).days > 15:
            return None, None, None
        return self.tarihler[i], self.usd[i], self.eur[i]

    def guncel(self):
        if not self.tarihler:
            return None, None
        return self.tarihler[-1], self.usd[-1]


SON_ACILMAZ = []      # bunlardan, ayı hiç kapatılmamış (sonraki Ağustos'u kapalı) olanlar: ayın kilidi ayrıca açılamaz
SON_KAPALI = []       # son faturalara_uygula'da, ayı kapalı olduğu için TL karşılığı yazılmayan dövizli faturaların numaraları


def kapali_iletisi():
    """Son faturalara_uygula'da kapalı ay yüzünden atlanan faturalar için ileti ('' – yok)."""
    if not SON_KAPALI:
        return ""
    acilir = [n for n in SON_KAPALI if n not in SON_ACILMAZ]
    ac, fis = "Yazılması gerekiyorsa Yönetici ayın kilidini açar, sonra kurlar yeniden güncellenir.", "Düzeltme gerekiyorsa ilk açık ayın tarihiyle düzeltme fişi yapılır."
    bas = f"{len(SON_KAPALI)} dövizli fatura kapalı ayda olduğu için TL karşılığı yazılmadı"
    if acilir and SON_ACILMAZ:
        return f"{bas}. {', '.join(acilir)}: {ac} {', '.join(SON_ACILMAZ)}: Ay hiç kapatılmadı ama sonraki Ağustos kapandığı için kapalı sayılır, kilidi açılmaz. {fis}"
    return f"{bas}: {', '.join(SON_KAPALI)}. {ac if acilir else fis}"


def faturalara_uygula(con):
    """Her faturanın kur tarihini, USD kurunu ve USD tutarlarını yeniden hesaplar. Kuru yazmayan dövizli faturanın ayı kapalıysa TL
    karşılığı yazılmaz (V.1.2: kapanmış ayın fişine ve bütçesine sonradan tutar girerdi); numarası SON_KAPALI'da kalır."""
    tablo = KurTablosu(con)
    SON_KAPALI.clear()
    SON_ACILMAZ.clear()
    kursuz = [u for u, in con.execute("SELECT uuid FROM faturalar WHERE para_birimi <> 'TRY' AND kur IS NULL")]
    kapali = {}
    if kursuz:
        import veritabani as vt
        kapali = vt.kapali_ayin_faturalari(con, kursuz)
    guncellenen = 0
    faturalar = con.execute(
        "SELECT uuid, tarih, para_birimi, kur, gider, tl_gider FROM faturalar").fetchall()
    for uuid, tarih, para, fatura_kuru, gider, tl_gider in faturalar:
        kur_tarihi, usd, eur = tablo.uygulanan(tarih)
        # Dövizli faturada kur yazmıyorsa TCMB kuruyla TL karşılığı hesaplanır
        if para != "TRY" and fatura_kuru is None and uuid in kapali:
            SON_KAPALI.append(str(con.execute("SELECT fatura_no FROM faturalar WHERE uuid = ?", [uuid]).fetchone()[0]))
            if vt.hic_kapatilmamis(kapali[uuid], [r[0] for r in con.execute("SELECT birim FROM faturalar WHERE uuid = ?", [uuid])]):
                SON_ACILMAZ.append(SON_KAPALI[-1])
        elif para != "TRY" and fatura_kuru is None:
            fatura_kuru = {"USD": usd, "EUR": eur}.get(para)
            if fatura_kuru:
                # Fatura kur yazmadığında ayrıştırıcı ÖİV ve tevkifatı belge para biriminde bırakır (çarpan 1); kurla birlikte
                # TL'ye çevrilir (24.11.2026: önceden 10 USD ÖİV “10 TL” kalıyordu)
                con.execute(
                    "UPDATE faturalar SET kur = ?, tl_gider = ROUND(gider * ?, 2), tl_kdv_haric = ROUND(kdv_haric * ?, 2), "
                    "oiv = ROUND(oiv * ?, 2), tevkifat = ROUND(tevkifat * ?, 2) WHERE uuid = ?",
                    [fatura_kuru] * 5 + [uuid])
                con.execute(
                    "UPDATE satirlar SET tl_net_tutar = ROUND(net_tutar * ?, 2), "
                    "tl_birim_fiyat = ROUND(birim_fiyat * ?, 2), "
                    "tl_satir_tutari = ROUND(satir_tutari * ?, 2) WHERE fatura_uuid = ?",
                    [fatura_kuru, fatura_kuru, fatura_kuru, uuid])
                # satırlar tek tek yuvarlandığı için toplamları faturanın TL giderinden birkaç kuruş sapabilir: fark en büyük satıra
                fark = con.execute("SELECT ROUND(f.tl_gider - COALESCE(SUM(s.tl_net_tutar), 0), 2) FROM faturalar f "
                                   "LEFT JOIN satirlar s ON s.fatura_uuid = f.uuid WHERE f.uuid = ?", [uuid]).fetchone()[0]
                if fark and abs(fark) < 1:
                    con.execute("UPDATE satirlar SET tl_net_tutar = ROUND(tl_net_tutar + ?, 2) WHERE rowid = (SELECT rowid FROM satirlar "
                                "WHERE fatura_uuid = ? AND tl_net_tutar IS NOT NULL ORDER BY ABS(tl_net_tutar) DESC LIMIT 1)", [fark, uuid])
        if para == "USD":
            # USD faturada faturadaki dolar tutarı esas alınır
            oran, sutun = 1.0, "net_tutar"
        elif usd:
            oran, sutun = 1.0 / usd, "tl_net_tutar"
        else:
            oran, sutun = None, None
        con.execute("UPDATE faturalar SET kur_tarihi = ?, usd_kur = ? WHERE uuid = ?",
                    [kur_tarihi, usd, uuid])
        if oran is None:
            con.execute("UPDATE satirlar SET usd_net_tutar = NULL WHERE fatura_uuid = ?", [uuid])
        else:
            con.execute(f"UPDATE satirlar SET usd_net_tutar = ROUND({sutun} * ?, 4) "
                        "WHERE fatura_uuid = ?", [oran, uuid])
        guncellenen += 1
    tarih, usd = tablo.guncel()
    con.execute("INSERT OR REPLACE INTO ayar (anahtar, deger) VALUES ('guncel_usd', ?)",
                [str(usd or "")])
    con.execute("INSERT OR REPLACE INTO ayar (anahtar, deger) VALUES ('guncel_usd_tarih', ?)",
                [tarih or ""])
    con.commit()
    return guncellenen
