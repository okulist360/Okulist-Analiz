# Tüm hakları Dijital Eğitim'e aittir.
import io
import json
import re
from datetime import date, datetime

import pandas as pd
import pandas_ayar

import kayit_muhasebe as km
import kayit_sozlesme as ks
import kayit_vt as kv
from kayit_sozlesme import Hata

VARSAYILAN_SUTUNLAR = {
    "luca": [["Fiş Tarihi", "tarih"], ["Fiş No", "fis_no"], ["Hesap Kodu", "hesap_kodu"], ["Hesap Adı", "hesap_adi"],
             ["Açıklama", "aciklama"], ["Borç", "borc"], ["Alacak", "alacak"], ["Belge No", "belge_no"]],
    "fatura": [["Fatura Tarihi", "tarih"], ["Alıcı T.C. Kimlik No", "tckn"], ["Alıcı Adı Soyadı", "alici"], ["Vergi Dairesi", "vergi_dairesi"], ["Adres", "adres"],
               ["E-posta", "eposta"], ["Mal / Hizmet", "kalem"], ["Miktar", "miktar"], ["Birim Fiyat (KDV Hariç)", "matrah"],
               ["KDV Oranı", "kdv_oran"], ["KDV Tutarı", "kdv"], ["Toplam (KDV Dahil)", "toplam"], ["Açıklama", "aciklama"]],
    "banka": [["Veli T.C. Kimlik No", "veli_tckn"], ["Veli Adı Soyadı", "veli"], ["Cep Telefonu", "cep"], ["Öğrenci Adı Soyadı", "ogrenci"],
              ["Sözleşme No", "sozlesme"], ["Taksit No", "taksit_no"],
              ["Vade Tarihi", "vade"], ["Tutar", "tutar"]],
}


EK_SUTUNLAR = {"luca": [["Belge Tarihi", "belge_tarihi"], ["Belge Türü", "belge_turu"]]}


def secilebilir_sutunlar(tur):
    return VARSAYILAN_SUTUNLAR[tur] + EK_SUTUNLAR.get(tur, [])


def sutunlar(con, tur):
    ham = kv.ayar(con, f"sutunlar|{tur}")
    try:
        s = json.loads(ham) if ham else None
    except ValueError:
        s = None
    gecerli = {a for _, a in secilebilir_sutunlar(tur)}
    s = [x for x in (s or []) if isinstance(x, list) and len(x) == 2 and x[1] in gecerli]
    return s or VARSAYILAN_SUTUNLAR[tur]


def sutunlari_yaz(con, k, tur, liste):
    kv.izin_iste(k, "yonetim_yaz")
    gecerli = {a for _, a in secilebilir_sutunlar(tur)}
    temiz = [[str(b).strip(), a] for b, a in liste if a in gecerli and str(b).strip()]
    if not temiz:
        raise Hata("En az bir sütun kalmalı.")
    kv.ayar_yaz(con, f"sutunlar|{tur}", json.dumps(temiz, ensure_ascii=False), k["ad"])


def _duzenle(df, con, tur):
    s = sutunlar(con, tur)
    df = df.assign(**{a: "" for _, a in s if a not in df.columns})
    return df[[a for _, a in s]].rename(columns={a: b for b, a in s})


def xlsx_gec(sayfalar):
    import arayuz
    kunye = arayuz.rapor_kunyesi()
    return lambda: xlsx(sayfalar, bicim=True, kunye=kunye)


def tutarli_xlsx_gec(kullanici, sayfalar):
    kv.izin_iste(kullanici, "tutar_gor")
    import arayuz
    kunye = arayuz.rapor_kunyesi()

    def uret():
        kv.izin_iste(kullanici, "tutar_gor")
        return xlsx(sayfalar, bicim=True, kunye=kunye)
    return uret


_TARIH_DESENI = re.compile(r"^(\d{4})-(\d{2})-(\d{2})(?:[ T](\d{2}):(\d{2})(?::(\d{2}))?)?$|^(\d{2})\.(\d{2})\.(\d{4})$")


def _tarih_degeri(v):
    m = _TARIH_DESENI.match(str(v).strip()) if isinstance(v, str) else None
    if not m:
        return None
    try:
        if m.group(1):
            saat = m.group(4) is not None
            return datetime(int(m.group(1)), int(m.group(2)), int(m.group(3)), int(m.group(4) or 0), int(m.group(5) or 0), int(m.group(6) or 0)), saat
        return datetime(int(m.group(9)), int(m.group(8)), int(m.group(7))), False
    except ValueError:
        return None


def _excel_bicimle(ws, df):
    for i, sutun in enumerate(df.columns, 1):
        harf = ws.cell(row=1, column=i).column_letter
        dolu = [v for v in df[sutun] if (v.strip() if isinstance(v, str) else not pd.isna(v))]
        tarihler = [v for v in dolu if _tarih_degeri(v)]
        if dolu and len(tarihler) * 2 > len(dolu):
            saatli = any(_tarih_degeri(v)[1] for v in tarihler)
            for hucre in ws[harf][1:]:
                d = _tarih_degeri(hucre.value)
                if d:
                    hucre.value = d[0] if saatli else d[0].date()
                    hucre.number_format = "dd.mm.yyyy hh:mm" if saatli else "dd.mm.yyyy"
        elif pd.api.types.is_datetime64_any_dtype(df[sutun]):
            d = df[sutun].dropna()
            saatli = bool(((d.dt.hour != 0) | (d.dt.minute != 0)).any())
            for hucre in ws[harf][1:]:
                hucre.number_format = "dd.mm.yyyy hh:mm" if saatli else "dd.mm.yyyy"
        elif pd.api.types.is_float_dtype(df[sutun]) or (pd.api.types.is_integer_dtype(df[sutun]) and _tutar_sutunu_mu(sutun)):
            for hucre in ws[harf][1:]:
                hucre.number_format = "#,##0.00"


_TUTAR_SOZCUKLERI = ("TL", "Tutar", "Borç", "Alacak", "Bakiye", "Ücret", "Bedel", "Tahsil", "Kalan", "Ödenen", "Gelir", "Gider", "Maliyet", "Fiyat")
_SAYI_SOZCUKLERI = ("%", "Adet", "Sayı", "Gün", "Saat", "Oran", "Sıra", "No", "Yıl", "Dönem")


def _tutar_sutunu_mu(sutun):
    s = str(sutun)
    return any(k in s for k in _TUTAR_SOZCUKLERI) and not any(k in s for k in _SAYI_SOZCUKLERI)


def xlsx(sayfalar, bicim=False, kunye=""):
    import arayuz
    tampon = io.BytesIO()
    with pd.ExcelWriter(tampon, engine="openpyxl") as yazici:
        for ad, df in sayfalar.items():
            df = kv.vt.tablo_denetim_karakterlerini_at(df)
            df.to_excel(yazici, sheet_name=ad[:31], index=False)
            ws = yazici.sheets[ad[:31]]
            arayuz.formul_korumasi(ws)
            if bicim:
                _excel_bicimle(ws, df)
                ws.freeze_panes = "A2"
                ws.print_title_rows = "1:1"
                arayuz.kunye_yaz(ws, kunye)
            for i, sutun in enumerate(df.columns, 1):
                en = max([len(str(sutun))] + [len(str(v)) for v in df[sutun].head(200)]) if len(df) else len(str(sutun))
                if bicim and len(df) and pd.api.types.is_numeric_dtype(df[sutun]):
                    en = max(len(str(sutun)), max((len(f"{v:,.2f}") for v in df[sutun].dropna()), default=0))
                ws.column_dimensions[ws.cell(row=1, column=i).column_letter].width = min(60, max(10, en + 2))
        yazici.book.properties.creator = "Okulist"
    return tampon.getvalue()


def _tl(k):
    return round(int(k) / 100, 2)


KALEM_SUTUNLARI = [("egitim", "Eğitim Ücreti"), ("kiyafet", "Kıyafet Ücreti"), ("yemek", "Yemek Ücreti"), ("kahvalti", "Kahvaltı Ücreti"),
                   ("takviye", "Takviye Kursu Ücreti"), ("yatakhane", "Yatakhane Ücreti"), ("kitap", "Kitap-Kırtasiye Ücreti"),
                   ("servis", "Servis Ücreti"), ("etut", "Etüt Ücreti"), ("diploma", "Diploma Programı Ücreti")]
INDIRIM_SUTUNLARI = [("kardes", "Kardeş İndirimi %"), ("personel", "Personel Çocuğu İndirimi %"), ("basari", "Başarı İndirimi %"),
                     ("sehit_gazi", "Şehit/Gazi İndirimi %")]
ICE_SUTUNLAR = (["Şube", "Dönem", "Sınıf", "Kayıt Tarihi", "Öğrenci Adı Soyadı", "Öğrenci T.C. Kimlik No", "Öğrenci Adresi",
                 "Veli Adı Soyadı", "Veli T.C. Kimlik No", "Veli Cep Telefonu", "Veli E-posta", "Veli Adresi"]
                + [ad for _, ad in KALEM_SUTUNLARI] + [ad for _, ad in INDIRIM_SUTUNLARI]
                + ["Diğer İndirim Adı", "Diğer İndirim %", "Burs %", "Peşinat", "Peşinat Aracı", "Taksit Sayısı", "İlk Taksit Vadesi",
                   "Taksit Aracı", "Bugüne Kadar Tahsil Edilen", "Tahsilat Hesabı"])
def _arac_anahtari(v):
    return re.sub(r"[^0-9A-ZÇĞÖŞÜ]", "", ks.buyuk(str(v)).replace("İ", "I"))


ARAC_ES_ADLARI = {"havale": ("Havale", "EFT", "Banka havalesi"), "kart": ("Kart",),
                  "kart_taksit": ("Taksitli kredi kartı", "Kredi kartı taksitli"), "okul_odeme": ("Okul ödeme sistemi",)}
ARAC_ADLARI = {**{_arac_anahtari(ad): k for k, adlar in ARAC_ES_ADLARI.items() for ad in adlar},
               **{_arac_anahtari(v): k for k, v in kv.ARACLAR.items()}}


def ice_aktarma_sablonu(con):
    sube = con.execute("SELECT ad FROM subeler ORDER BY id LIMIT 1").fetchone()
    hesap = con.execute("SELECT ad FROM hesaplar WHERE tur = 'banka' ORDER BY id LIMIT 1").fetchone()
    ornek = {s: "" for s in ICE_SUTUNLAR}
    ornek.update({"Şube": sube[0] if sube else "Şube adı", "Dönem": kv.donem_bugun(), "Sınıf": "5. Sınıf", "Kayıt Tarihi": "10.09.2026",
                  "Öğrenci Adı Soyadı": "ÖRNEK ÖĞRENCİ (bu satırı silin)", "Veli Adı Soyadı": "ÖRNEK VELİ", "Veli Cep Telefonu": "(500) 000-0000",
                  "Eğitim Ücreti": 416200, "Yemek Ücreti": 77000, "Kardeş İndirimi %": 10, "Peşinat": 100000, "Peşinat Aracı": "Nakit",
                  "Taksit Sayısı": 8, "İlk Taksit Vadesi": "15.10.2026", "Taksit Aracı": "Senet", "Bugüne Kadar Tahsil Edilen": 100000,
                  "Tahsilat Hesabı": hesap[0] if hesap else "Kasa"})
    aciklama = pd.DataFrame({"Sütun": [
        "Şube", "Dönem", "Sınıf", "Kayıt Tarihi", "T.C. Kimlik No sütunları", "Ücret sütunları", "İndirim sütunları",
        "Peşinat / Taksit", "Araç sütunları", "Bugüne Kadar Tahsil Edilen", "Tahsilat Hesabı", "Genel"],
        "Açıklama": [
        "Programdaki şube adıyla aynı yazılmalı: " + ", ".join(r[0] for r in con.execute("SELECT ad FROM subeler ORDER BY ad")),
        "Öğretim yılının başladığı yıl (2026–27 için 2026).", "Ana Sınıfı, 1. Sınıf … 12. Sınıf.", "GG.AA.YYYY.",
        "11 hane; boş bırakılabilir, yazıldıysa sağlaması tutmalıdır.",
        "Yıllık, KDV dahil, ilan edilen ücret (TL). Kullanılmayan kalem boş bırakılır.",
        "Yüzde olarak (10 = %10). Yalnız eğitim ücretine, sırayla uygulanır.",
        "Peşinat tutarı (TL) ve kalan için taksit sayısı; ilk taksit vadesinden itibaren aylık eşit taksit.",
        "Şunlardan biri: " + ", ".join(kv.ARACLAR.values()) + ". Boşsa Havale / EFT.",
        "Bu sözleşme için bugüne kadar tahsil edilen toplam (TL); tek bir tahsilat olarak, kayıt tarihiyle işlenir.",
        "Tahsilatın işleneceği kasa / banka hesabının programdaki adı.",
        "Her satır bir sözleşmedir. Dosya önce baştan sona denetlenir; tek bir satırda bile hata varsa hiçbir kayıt yazılmaz."]})
    return xlsx({"Sözleşmeler": pd.DataFrame([ornek], columns=ICE_SUTUNLAR), "Açıklamalar": aciklama})


class _TekIslem:

    def __init__(self, con):
        self._con = con

    def commit(self):
        pass

    def rollback(self):
        pass

    def __getattr__(self, ad):
        return getattr(self._con, ad)


def _tarih_oku(v, ad):
    if v is None or (isinstance(v, float) and pd.isna(v)) or str(v).strip() == "":
        raise Hata(f"{ad} boş.")
    if hasattr(v, "date"):
        return v.date() if callable(getattr(v, "date")) else v
    s = str(v).strip().split(" ")[0]
    try:
        m = re.fullmatch(r"(\d{1,2})[./-](\d{1,2})[./-](\d{4})", s)
        if m:
            return date(int(m.group(3)), int(m.group(2)), int(m.group(1)))
        return date.fromisoformat(s[:10])
    except ValueError:
        raise Hata(f"{ad} okunamadı: {s} (GG.AA.YYYY olmalı).")


def _bos(v):
    return v is None or (isinstance(v, float) and pd.isna(v)) or str(v).strip() == ""


def _metin(v):
    if _bos(v):
        return ""
    if isinstance(v, float) and v == int(v):
        return str(int(v))
    return str(v).strip()


def _yuzde(v, ad):
    if _bos(v):
        return 0.0
    try:
        y = float(str(v).replace("%", "").replace(",", "."))
    except ValueError:
        raise Hata(f"{ad} sayı olmalı.")
    if 0 < y <= 1 and "%" not in str(v):
        raise Hata(f"{ad}: oran belirsiz ({str(v).replace('.', ',')}). Hücre yüzde biçimindeyse biçimini “Genel” yapıp oranı düz sayı yazın (yüzde kırk için 40); "
                   f"gerçekten yüzde {str(v).replace('.', ',')} ise başında % işaretiyle metin olarak yazın.")
    if not 0 <= y <= 100:
        raise Hata(f"{ad} 0 ile 100 arasında olmalı.")
    return y


def _arac(v):
    if _bos(v):
        return "havale"
    a = ARAC_ADLARI.get(_arac_anahtari(v))
    if not a:
        raise Hata(f"Ödeme aracı tanınmadı: {_metin(v)}. Şunlardan biri olmalı: " + ", ".join(kv.ARACLAR.values()) + ".")
    return a


def _aktarim_velisi(con, k, veli_bilgi, v_tc, uyarilar):
    if not v_tc:
        ad = ks.buyuk(ks._temiz(veli_bilgi["ad"]) or "")
        ayni_ad = [x for x in con.execute("SELECT id, ad, cep FROM veliler").fetchall() if ks.buyuk(x["ad"]) == ad]
        tel = ks._telefon(veli_bilgi["cep"])
        if not tel:
            ayni_ad = [x for x in ayni_ad if ks.veliye_erisim(con, k, x["id"])]
        if tel:
            es = [x["id"] for x in ayni_ad if x["cep"] == tel]
            for x in es:
                ks.veli_baglama_iste(con, k, x)
            if len(es) == 1:
                return es[0]
            if es:
                raise Hata(f"{ad} adıyla ve aynı cep telefonuyla programda {len(es)} veli kayıtlı; hangisi olduğu anlaşılamadı. Velinin "
                           "kimlik numarasını yazın ya da önce aynı kişiye ait kayıtları “velileri birleştir” ile birleştirin.")
        elif ayni_ad:
            uyarilar.append(f"Velinin kimlik numarası ve cep telefonu yazılmadığı için {ad} yeni veli olarak açılır; programda aynı adla "
                            f"{len(ayni_ad)} veli daha var. Aynı kişiyse dosyaya kimlik numarasını ya da cep telefonunu yazın ya da "
                            "aktarımdan sonra “velileri birleştir”i kullanın.")
    return ks.veli_kaydet(con, k, veli_bilgi)


def _sinif_oku(v):
    ham = _metin(v)
    s = ks.buyuk(ham).replace(" ", "")
    if s in ("ANASINIFI", "ANASINIF", "ANAOKULU", "ANA"):
        return ks.SINIFLAR[0]
    m = re.fullmatch(r"(\d{1,2})\.?(SINIFI|SINIF)?([/\-]?[A-ZÇĞİÖŞÜ])?", s)
    if m and f"{int(m.group(1))}. Sınıf" in ks.SINIFLAR:
        return f"{int(m.group(1))}. Sınıf"
    raise Hata(f"Sınıf tanınmadı: “{ham}”. Şunlardan biri olmalı: {ks.SINIFLAR[0]}, {ks.SINIFLAR[1]} … {ks.SINIFLAR[-1]} "
               "(şube harfi yazılabilir: 5/A).")


def _rakamlar(s):
    return "".join(ch for ch in str(s or "") if ch.isdigit())


def ice_aktar(con, k, veri, yaz=True):
    kv.izin_iste(k, "kayit_muhasebe_yaz")
    import dosya_aktar as da
    try:
        da.excel_denetle(veri, 50000)
        df = pd.read_excel(io.BytesIO(veri), sheet_name=0, dtype=object)
    except Hata:
        raise
    except Exception:
        raise Hata("Dosya okunamadı. Dosya bozuk ya da parolalı olabilir; içe aktarma şablonunu indirip .xlsx olarak kaydedin.") from None
    df = kv.vt.tablo_denetim_karakterlerini_at(df)
    eksik = [s for s in ("Şube", "Dönem", "Sınıf", "Kayıt Tarihi", "Öğrenci Adı Soyadı", "Veli Adı Soyadı", "Eğitim Ücreti") if s not in df.columns]
    if eksik:
        raise Hata("Dosyada şu sütunlar yok: " + ", ".join(eksik) + ". Programın verdiği şablonu kullanın.")
    df = df[[not _bos(v) and "bu satırı silin" not in str(v) for v in df["Öğrenci Adı Soyadı"]]]
    subeler = {ks.buyuk(r["ad"].strip()): r for r in con.execute("SELECT * FROM subeler")}
    kalem = {r["kod"]: r for r in con.execute("SELECT * FROM kalemler")}
    tek = _TekIslem(con)
    hatalar, yazilan, tahsilat_adet, onceki_burs = [], 0, 0, 0
    uyarilar = []
    gorulen = set()
    con.execute("SAVEPOINT ice_aktarma")
    try:
        for no, r in zip(df.index + 2, df.to_dict("records")):
            g = lambda ad: r.get(ad)
            satir_uyari = []
            try:
                sube = subeler.get(ks.buyuk(_metin(g("Şube"))))
                if not sube:
                    raise Hata(f"Şube bulunamadı: {_metin(g('Şube'))}")
                try:
                    donem = int(float(str(g("Dönem")).strip()))
                except (TypeError, ValueError):
                    raise Hata("Dönem yıl olmalı (ör. 2026).")
                tarih = _tarih_oku(g("Kayıt Tarihi"), "Kayıt tarihi")
                sinif = _sinif_oku(g("Sınıf"))
                ogr_ad, veli_ad = _metin(g("Öğrenci Adı Soyadı")), _metin(g("Veli Adı Soyadı"))
                if not veli_ad:
                    raise Hata("Veli adı boş.")
                anahtar = (ks.buyuk(ogr_ad), donem, _metin(g("Öğrenci T.C. Kimlik No")))
                if anahtar in gorulen:
                    raise Hata("Aynı öğrenci ve dönem dosyada iki kez geçiyor.")
                gorulen.add(anahtar)
                kl = []
                kismi = tarih.isoformat()[:7] > f"{donem}-09"
                ilanlar = ks.ilan_oku(con, sube["id"], donem, sinif) if kismi else {}
                fiyat_notu = None
                for kod, ad in KALEM_SUTUNLARI:
                    tutar = 0 if _bos(g(ad)) else kv.kurus(g(ad))
                    if tutar:
                        ilan = ilanlar.get(kalem[kod]["id"]) or tutar
                        if ilan > tutar:
                            ilan, fiyat_notu = int(ilan), "Geçmiş kayıt aktarımı: dönem başladıktan sonraki kayıt, ücret yılın kalan bölümü içindir."
                        else:
                            ilan = tutar
                        kl.append({"kalem_id": kalem[kod]["id"], "kod": kod, "ilan": ilan, "belirlenen": tutar, "kdv_oran": kalem[kod]["kdv_oran"]})
                if not kl:
                    raise Hata("Hiçbir ücret kalemi girilmemiş.")
                indirimler = [{"tur": t, "oran": _yuzde(g(ad), ad)} for t, ad in INDIRIM_SUTUNLARI if _yuzde(g(ad), ad)]
                if _yuzde(g("Diğer İndirim %"), "Diğer indirim"):
                    indirimler.append({"ad": _metin(g("Diğer İndirim Adı")) or "Diğer indirim", "oran": _yuzde(g("Diğer İndirim %"), "Diğer indirim")})
                burs = _yuzde(g("Burs %"), "Burs")
                h = ks.hesapla(kl, indirimler, burs, burs_kurali=None)
                pesinat = 0 if _bos(g("Peşinat")) else kv.kurus(g("Peşinat"))
                try:
                    n = 0 if _bos(g("Taksit Sayısı")) else int(float(str(g("Taksit Sayısı")).replace(",", ".")))
                except ValueError:
                    raise Hata(f"Taksit sayısı tam sayı olmalı (ör. 8); yazılan: {_metin(g('Taksit Sayısı'))}")
                if not n:
                    if pesinat and pesinat != h["toplam"]:
                        raise Hata(f"Peşinat {kv.tl(pesinat)} TL yazılmış ama “Taksit Sayısı” boş. Sözleşme tutarı {kv.tl(h['toplam'])} TL; "
                                   + (f"kalan {kv.tl(h['toplam'] - pesinat)} TL için taksit sayısını ve ilk taksit vadesini yazın. "
                                      if pesinat < h["toplam"] else "peşinat sözleşme tutarından büyük olamaz. ")
                                   + "Tamamı peşin ödendiyse Peşinat sütununu boş bırakın.")
                    pesinat = h["toplam"]
                plan = ks.odeme_plani(h["toplam"], pesinat, n, _tarih_oku(g("İlk Taksit Vadesi"), "İlk taksit vadesi") if n else None,
                                      _arac(g("Taksit Aracı")), _arac(g("Peşinat Aracı")), tarih) if h["toplam"] else []
                tahsil = 0 if _bos(g("Bugüne Kadar Tahsil Edilen")) else kv.kurus(g("Bugüne Kadar Tahsil Edilen"))
                hesap = None
                if tahsil:
                    aranan = ks.buyuk(_metin(g("Tahsilat Hesabı")))
                    hesap = next(((x["id"],) for x in con.execute("SELECT id, ad FROM hesaplar WHERE sirket_id = ? AND aktif = 1",
                                                                [sube["sirket_id"]]) if ks.buyuk(x["ad"]) == aranan), None)
                    if not hesap:
                        raise Hata(f"Tahsilat hesabı bulunamadı: {_metin(g('Tahsilat Hesabı'))}")
                o_tc, v_tc = _rakamlar(g("Öğrenci T.C. Kimlik No")), _rakamlar(g("Veli T.C. Kimlik No"))
                veli_bilgi = {"tckn": _metin(g("Veli T.C. Kimlik No")), "ad": veli_ad, "cep": _metin(g("Veli Cep Telefonu")),
                              "eposta": _metin(g("Veli E-posta")), "ev_adres": _metin(g("Veli Adresi"))}
                if o_tc:
                    mevcut = con.execute("SELECT o.id, o.veli_id, v.ad AS veli, v.tckn AS vtckn FROM ogrenciler o LEFT JOIN veliler v "
                                         "ON v.id = o.veli_id WHERE o.tckn = ?", [o_tc]).fetchone()
                else:
                    mevcut = next((x for x in con.execute(
                        "SELECT o.id, o.ad, o.veli_id, v.ad AS veli, v.tckn AS vtckn FROM ogrenciler o LEFT JOIN veliler v ON v.id = o.veli_id").fetchall()
                        if ks.buyuk(x["ad"]) == ks.buyuk(ogr_ad)
                        and (ks.buyuk(x["veli"] or "") == ks.buyuk(veli_ad) or (v_tc and x["vtckn"] == v_tc))), None)
                    if mevcut:
                        ks.ogrenci_izni_iste(tek, k, mevcut["id"])
                    var = mevcut and con.execute("SELECT no, id FROM sozlesmeler WHERE ogrenci_id = ? AND donem = ? AND durum <> 'iptal'",
                                                 [mevcut["id"], donem]).fetchone()
                    if var:
                        raise Hata(f"{ks.buyuk(ogr_ad)} (velisi aynı, kimlik no yazılmamış) {kv.donem_etiketi(donem)} döneminde programda zaten "
                                   f"kayıtlı ({var[0] or 'taslak #' + str(var[1])}). Dosya daha önce içeri alınmış olabilir; bu satırı dosyadan "
                                   "çıkarın. Gerçekten başka bir öğrenciyse kimlik numarasını yazın.")
                if mevcut:
                    ks.ogrenci_izni_iste(tek, k, mevcut["id"])
                    ogr = mevcut["id"]
                    cakisma = v_tc and mevcut["vtckn"] and mevcut["vtckn"] != v_tc
                    if mevcut["veli_id"] and ((v_tc and mevcut["vtckn"] == v_tc)
                                              or (ks.buyuk(mevcut["veli"] or "") == ks.buyuk(veli_ad) and not cakisma)):
                        veli = mevcut["veli_id"]
                    else:
                        veli = _aktarim_velisi(tek, k, veli_bilgi, v_tc, satir_uyari)
                else:
                    veli = _aktarim_velisi(tek, k, veli_bilgi, v_tc, satir_uyari)
                    ogr = ks.ogrenci_kaydet(tek, k, {"tckn": _metin(g("Öğrenci T.C. Kimlik No")), "ad": ogr_ad, "veli_id": veli,
                                                     "adres": _metin(g("Öğrenci Adresi")), "ilk_kayit": tarih.isoformat(), "ayni_ad_onay": True})
                sid = ks.sozlesme_kaydet(tek, k, {"ogrenci_id": ogr, "veli_id": veli, "sube_id": sube["id"], "donem": donem,
                                                  "sinif": sinif, "tarih": tarih.isoformat(), "kalemler": kl,
                                                  "indirimler": indirimler, "burs_oran": burs, "plan": plan, "gecmis_kayit": True,
                                                  "fiyat_notu": fiyat_notu})
                ks.sozlesme_onayla(tek, k, sid, "Geçmiş kayıt aktarımı", gecmis=True)
                if tahsil:
                    km.tahsilat(tek, k, sid, tarih, tahsil, "havale", hesap[0], aciklama="Geçmiş kayıt aktarımı")
                    tahsilat_adet += 1
                yazilan += 1
                onceki_burs += bool(burs and indirimler)
                uyarilar += [(int(no), u) for u in satir_uyari]
            except (Hata, kv.Yetkisiz, ValueError) as e:
                hatalar.append((int(no), str(e)))
        if hatalar or not yaz:
            con.execute("ROLLBACK TO ice_aktarma")
            con.execute("RELEASE ice_aktarma")
            return {"satir": len(df), "hatalar": hatalar, "yazilan": 0, "tahsilat": 0, "gecerli": yazilan, "uyarilar": uyarilar, "onceki_burs": onceki_burs}
        con.execute("RELEASE ice_aktarma")
        kv.gunluk(con, k["ad"], "Geçmiş kayıtlar içeri alındı", None, None, f"{yazilan} sözleşme, {tahsilat_adet} tahsilat")
        con.commit()
    except Exception:
        con.execute("ROLLBACK TO ice_aktarma")
        con.execute("RELEASE ice_aktarma")
        raise
    return {"satir": len(df), "hatalar": [], "yazilan": yazilan, "tahsilat": tahsilat_adet, "gecerli": yazilan, "uyarilar": uyarilar, "onceki_burs": onceki_burs}


def donem_basi(donem):
    return f"{int(donem)}-09-01"


def _ay_sonu(ay):
    y, a = int(ay[:4]), int(ay[5:7])
    return date.fromordinal(ks.ay_ekle(date(y, a, 1), 1).toordinal() - 1)


def kdv_ayir(pay, sozlesme_orani, ay_orani):
    so, ao = float(sozlesme_orani or 0), float(ay_orani or 0)
    if so == ao:
        return pay, (int(round(pay * so / (100 + so))) if so else 0)
    matrah = int(round(pay * 100 / (100 + so)))
    kdv = int(round(matrah * ao / 100))
    return matrah + kdv, kdv


def kalem_dagilimi(con, net, kdv_oran, kalem_id, donem, tarih=None, sabit=False, onbellek=None, soz=None):
    if soz is None or sabit:
        liste = {}
    elif onbellek is None:
        liste = _liste_oranlari(con, soz)
    else:
        if "liste" not in onbellek:
            onbellek["liste"] = {}
            for r in con.execute("SELECT sozlesme_id, ay, kalem_id, oran FROM fatura_listesi WHERE oran IS NOT NULL"):
                onbellek["liste"].setdefault(r[0], {})[(r[1], r[2])] = r[3]
        liste = onbellek["liste"].get(soz, {})
    gec = bool(tarih) and gec_kayit_mi(con, donem, tarih, onbellek)
    if onbellek is None or gec:
        aylar = sozlesme_fatura_aylari(con, donem, tarih, soz)
    else:
        a_anahtar = ("aylar", int(donem), str(tarih)[:7] if tarih else None)
        if a_anahtar not in onbellek:
            onbellek[a_anahtar] = sozlesme_fatura_aylari(con, donem, tarih)
        aylar = onbellek[a_anahtar]
    n, sonuc = len(aylar), []
    for i, ay in enumerate(aylar):
        pay = net // n if i < n - 1 else net - (net // n) * (n - 1)
        if not pay:
            continue
        if sabit:
            oran = float(kdv_oran or 0)
        elif (ay, kalem_id) in liste:
            oran = liste[(ay, kalem_id)]
        elif gec:
            oran = kv.kdv_orani(con, kalem_id, _ay_sonu(str(tarih)[:7]), kdv_oran)
        elif onbellek is None:
            oran = kv.kdv_orani(con, kalem_id, _ay_sonu(ay), kdv_oran)
        else:
            o_anahtar = ("oran", kalem_id, ay, kdv_oran)
            if o_anahtar not in onbellek:
                onbellek[o_anahtar] = kv.kdv_orani(con, kalem_id, _ay_sonu(ay), kdv_oran)
            oran = onbellek[o_anahtar]
        tutar, kdv = kdv_ayir(pay, kdv_oran, oran)
        sonuc.append((ay, tutar, kdv, oran))
    return sonuc


def _ayrilis_orani(con, sid):
    return con.execute("SELECT ayrilis_oran FROM sozlesmeler WHERE id = ?", [sid]).fetchone()[0]


def _kalem_kdv_farki(con, sid, donem, tarih, kl, sinir):
    yeni = kalem_dagilimi(con, kl["net"], kl["kdv_oran"], kl["kalem_id"], donem, tarih, soz=sid)
    eski = kalem_dagilimi(con, kl["net"], kl["kdv_oran"], kl["kalem_id"], donem, tarih, sabit=True, soz=sid)
    return sum(y[1] - e[1] for y, e in zip(yeni, eski) if sinir is None or y[0] < sinir)


def _vazgecilen_kdv_farki(con, sid, donem, tarih, kl, son_ay):
    oran = _ayrilis_orani(con, sid)
    if oran is None or oran >= 1:
        return 0
    fark = _kalem_kdv_farki(con, sid, donem, tarih, kl, son_ay)
    return fark - int(round(fark * oran))


def kdv_farki_hedefi(con, sid, ayrilis_tarihi=None, oran=None):
    s = con.execute("SELECT donem, tarih, durum, ayrilis_tarihi, ayrilis_oran FROM sozlesmeler WHERE id = ?", [sid]).fetchone()
    if not s or s["durum"] not in ("onayli", "ayrildi"):
        return 0
    sinir = None
    if s["durum"] == "ayrildi" or ayrilis_tarihi:
        s_aylar = sozlesme_fatura_aylari(con, s["donem"], s["tarih"], sid)
        ayr_ay = str(ayrilis_tarihi or s["ayrilis_tarihi"] or "")[:7]
        if not s_aylar or not ayr_ay:
            return 0
        if ayr_ay <= s_aylar[-1]:
            sinir = max(ayr_ay, s_aylar[0])
    if oran is None:
        oran = s["ayrilis_oran"] if s["durum"] == "ayrildi" else None
    top = 0
    for kl in con.execute("SELECT kalem_id, net, kdv_oran FROM sozlesme_kalem WHERE sozlesme_id = ? AND net > 0", [sid]).fetchall():
        fark = _kalem_kdv_farki(con, sid, s["donem"], s["tarih"], kl, sinir)
        top += fark if oran is None or oran >= 1 else int(round(fark * oran))
    return top


def _isaret_duzelt(satir):
    k_, a_, b_, al_ = satir
    if b_ < 0:
        al_, b_ = al_ - b_, 0
    if al_ < 0:
        b_, al_ = b_ - al_, 0
    return (k_, a_, b_, al_)


class _FisBaglami:

    def __init__(self, con, parti=()):
        self.con, self.parti, self._soz, self._kapanis = con, set(parti), {}, {}
        self.kip = gelir_kipi(con)
        self._ayar, self._cari = {}, {}
        self._ck = None
        self._gor, self._turev, self.ay_kodlari = None, {}, None

    def aya_gore(self, h, hesaplar, kalemler):
        return self, hesaplar, kalemler

    def A(self, ad):
        if self.ay_kodlari is not None:
            return self.ay_kodlari.ayar(ad)
        if ad not in self._ayar:
            self._ayar[ad] = kv.ayar(self.con, ad) or kv.VARSAYILAN_AYARLAR.get(ad, "")
        return self._ayar[ad]

    def cari(self, cid):
        if cid not in self._cari:
            self._cari[cid] = self.con.execute("SELECT tur, ad, luca_kod FROM cariler WHERE id = ?", [cid]).fetchone()
        return self._cari[cid]

    @property
    def cari_kodlari(self):
        if self._ck is None:
            self._ck = kv.CariKodlari(self.con)
        return self._ck

    def cari_kodu(self, h):
        return self.cari_kodlari.hareket_kodu(h)

    def sozlesme(self, sid):
        if sid not in self._soz:
            r = self.con.execute("SELECT id, donem, durum FROM sozlesmeler WHERE id = ?", [sid]).fetchone()
            t = self.con.execute("SELECT * FROM hareketler WHERE sozlesme_id = ? AND tur = 'tahakkuk' ORDER BY id LIMIT 1",
                                 [sid]).fetchone()
            s = self._soz[sid] = {"donem": r["donem"] if r else None, "tahakkuk_aktarildi": bool(t and t["aktarim_id"]),
                                  "ilk_tahakkuk": t["id"] if t else None, "eski": False, "kesin": False}
            if t and s["donem"]:
                ay = self._kapali(t["sirket_id"], self.fis_tarihi(t))
                s["kesin"] = bool(t["aktarim_id"]) or ay is not None
                s["eski"] = (bool(t["aktarim_id"]) and t["avans"] != 1) or (ay is not None and ay < 2)
        return self._soz[sid]

    def _kapali(self, sirket_id, tarih):
        if sirket_id not in self._kapanis:
            self._kapanis[sirket_id] = {r["ay"]: r["senet_avans"] or 0 for r in self.con.execute("SELECT ay, senet_avans FROM kapali_aylar WHERE sirket_id = ?", [sirket_id])}
        return self._kapanis[sirket_id].get(str(tarih)[:7])

    def donem_oncesi(self, h):
        if self.kip != "kayit" or not h["sozlesme_id"]:
            return False
        s = self.sozlesme(h["sozlesme_id"])
        if not s["donem"] or h["tarih"] >= donem_basi(s["donem"]) or h["avans"] == 0:
            return False
        return not (s["eski"] and s["tahakkuk_aktarildi"])

    def fis_tarihi(self, h):
        if self.kip == "kayit" and h["tur"] in ("tahakkuk", "tahakkuk_iptal", "ayrilis", "senet_aktarim", "avans_aktarim") and h["sozlesme_id"]:
            s = self.sozlesme(h["sozlesme_id"])
            if s["donem"]:
                return h["fis_gunu"] or max(h["tarih"], donem_basi(s["donem"]))
        return h["tarih"]


def fis_isaretle(con, hid):
    h = con.execute("SELECT * FROM hareketler WHERE id = ?", [hid]).fetchone()
    if not h or not h["sozlesme_id"] or gelir_kipi(con) != "kayit":
        return
    b = _FisBaglami(con)
    s = b.sozlesme(h["sozlesme_id"])
    if not s["donem"] or h["tarih"] >= donem_basi(s["donem"]):
        return
    if h["tur"] in ("tahakkuk", "tahakkuk_iptal", "ayrilis", "senet_aktarim", "avans_aktarim"):
        if kv.ay_kapali_mi(con, h["sirket_id"], donem_basi(s["donem"])):
            gun = km.ilk_acik_gun(con, h["sirket_id"], donem_basi(s["donem"]))
            if not gun:
                raise Hata("Dönemin ilk ayı kapalı ve bu kaydın fişinin yazılabileceği açık ay yok. Yöneticiden bir ayın kilidini açmasını isteyin.")
            con.execute("UPDATE hareketler SET fis_gunu = ? WHERE id = ?", [gun, hid])
    elif h["tur"] in ("tahsilat", "iade", "ters") and s["kesin"]:
        con.execute("UPDATE hareketler SET avans = 0 WHERE id = ?", [hid])


def avansi_kesin(con, h):
    if h["tur"] not in ("tahsilat", "iade") or not h["sozlesme_id"] or gelir_kipi(con) != "kayit":
        return False
    b = _FisBaglami(con)
    return b.sozlesme(h["sozlesme_id"])["kesin"] and b.donem_oncesi(h)


def _senet_toplami(con, sid):
    return con.execute("SELECT COALESCE(SUM(tutar), 0) FROM taksitler WHERE sozlesme_id = ? AND arac = 'senet'", [sid]).fetchone()[0]


def _kalem_imza(kalemler):
    return sorted((int(x["kalem_id"]), int(x["net"] or 0), float(x.get("kdv_oran") or 0)) for x in kalemler if (x.get("net") or 0) > 0)


def tahakkuk_surumu(con, h):
    if h["tur"] not in ("tahakkuk", "tahakkuk_iptal") or not h["sozlesme_id"]:
        return None
    sid = h["sozlesme_id"]
    ds = []
    for r in con.execute("SELECT eski FROM sozlesme_degisiklik WHERE sozlesme_id = ? AND durum = 'onaylandi' AND eski IS NOT NULL ORDER BY id", [sid]):
        try:
            ds.append(json.loads(r[0]))
        except (TypeError, ValueError):
            return None
    if not ds:
        return None

    def surum(d):
        return {"kalemler": [x for x in d.get("kalemler") or [] if (x.get("net") or 0) > 0], "tarih": d.get("tarih"),
                "senet": sum(int(t.get("tutar") or 0) for t in d.get("taksitler") or [] if t.get("arac") == "senet")}
    for i, d in enumerate(ds):
        if h["tur"] == "tahakkuk_iptal" and d.get("iptal_hareket") == h["id"]:
            return surum(d)
        if h["tur"] == "tahakkuk" and d.get("yeni_hareket") == h["id"]:
            return surum(ds[i + 1]) if i + 1 < len(ds) else None
    s = con.execute("SELECT veli_id FROM sozlesmeler WHERE id = ?", [sid]).fetchone()
    simdiki = {"kalemler": [dict(r) for r in con.execute("SELECT kalem_id, net, kdv_oran FROM sozlesme_kalem WHERE sozlesme_id = ?", [sid])],
               "veli_id": s["veli_id"] if s else None}
    simdiki["toplam"] = sum(int(x["net"] or 0) for x in simdiki["kalemler"])
    durumlar = ds + [None]
    borclar, kapatmalar = [], []
    if int(ds[0].get("toplam") or 0):
        borclar.append(0)
    for i, d in enumerate(ds):
        sonraki = ds[i + 1] if i + 1 < len(ds) else simdiki
        if _kalem_imza(d.get("kalemler") or []) == _kalem_imza(sonraki.get("kalemler") or []) and d.get("veli_id") == sonraki.get("veli_id"):
            continue
        if int(d.get("toplam") or 0):
            kapatmalar.append(i)
        if int(sonraki.get("toplam") or 0):
            borclar.append(i + 1)
    tur_sql = "tahakkuk" if h["tur"] == "tahakkuk" else "tahakkuk_iptal"
    sira = [r[0] for r in con.execute("SELECT id FROM hareketler WHERE sozlesme_id = ? AND tur = ? ORDER BY id", [sid, tur_sql])]
    if h["id"] not in sira:
        return None
    j = sira.index(h["id"])
    olaylar = borclar if h["tur"] == "tahakkuk" else kapatmalar
    if j >= len(olaylar) or durumlar[olaylar[j]] is None:
        return None
    return surum(durumlar[olaylar[j]])


def _odenmemis_senet(con, sid):
    return con.execute(
        "SELECT COALESCE(SUM(t.tutar - COALESCE((SELECT SUM(e.tutar) FROM esleme e JOIN hareketler hh ON hh.id = e.hareket_id "
        "WHERE e.taksit_id = t.id AND hh.iptal = 0), 0)), 0) FROM taksitler t WHERE t.sozlesme_id = ? AND t.arac = 'senet' AND t.iptal = 1",
        [sid]).fetchone()[0]


def _senet_borcu(con, h, surum=None):
    if "senet_borc" in h.keys() and h["senet_borc"] is not None:
        return int(h["senet_borc"])
    surum = surum or tahakkuk_surumu(con, h)
    return int(surum["senet"] if surum else _senet_toplami(con, h["sozlesme_id"]))


def _ayrilis_senedi(con, h):
    if "senet_borc" in h.keys() and h["senet_borc"] is not None:
        return int(h["senet_borc"])
    return int(_odenmemis_senet(con, h["sozlesme_id"]))


def senet_farki(con, sid):
    eldeki = con.execute(
        "SELECT COALESCE(SUM(t.tutar - COALESCE((SELECT SUM(e.tutar) FROM esleme e JOIN hareketler hh ON hh.id = e.hareket_id "
        "WHERE e.taksit_id = t.id AND hh.iptal = 0), 0)), 0) FROM taksitler t WHERE t.sozlesme_id = ? AND t.arac = 'senet' AND t.iptal = 0",
        [sid]).fetchone()[0]

    def etki(h):
        t = h["tur"]
        if t in ("tahakkuk", "tahakkuk_iptal"):
            return _senet_borcu(con, h) * (1 if t == "tahakkuk" else -1)
        if t == "ayrilis":
            return -_ayrilis_senedi(con, h)
        if t == "senet_aktarim":
            return int(h["senet_borc"] or 0)
        if t == "tahsilat":
            return -min(int(h["senet_tutar"] or 0), int(h["tutar"]))
        if t == "cek_karsiliksiz":
            r = con.execute("SELECT COALESCE(SUM(senet_tutar), 0) FROM hareketler WHERE evrak_id = ? AND tur = 'tahsilat' AND iptal = 0",
                            [h["evrak_id"]]).fetchone()
            return min(int(r[0] or 0), int(h["tutar"]))
        if t == "ters":
            o = con.execute("SELECT * FROM hareketler WHERE id = ?", [h["iptal_id"]]).fetchone()
            return -etki(o) if o else 0
        return 0
    return int(eldeki) - sum(etki(h) for h in con.execute("SELECT * FROM hareketler WHERE sozlesme_id = ? AND iptal = 0", [sid]).fetchall())


def gelir_kipi(con):
    kip = kv.ayar(con, "gelir_kipi") or kv.VARSAYILAN_AYARLAR["gelir_kipi"]
    return "kayit" if kip == "kayit" else "aylik"


def _verilen_kip_fisi(con):
    if con.execute("SELECT 1 FROM hareketler WHERE aktarim_id IS NOT NULL AND sozlesme_id IS NOT NULL AND iptal = 0 AND tur IN "
                   "('tahakkuk', 'tahakkuk_iptal', 'ayrilis', 'senet_aktarim', 'avans_aktarim', 'kdv_farki') LIMIT 1").fetchone():
        return True
    return any(h["tarih"] < donem_basi(h["donem"]) for h in con.execute(
        "SELECT h.tarih, s.donem FROM hareketler h JOIN sozlesmeler s ON s.id = h.sozlesme_id WHERE h.aktarim_id IS NOT NULL AND h.iptal = 0 "
        "AND h.tur IN ('tahsilat', 'iade', 'ters') AND s.donem IS NOT NULL"))


def kip_engeli(con):
    aylar = sorted({r["ay"] for r in kv.kapali_aylar(con)}, reverse=True)
    if not aylar and _verilen_kip_fisi(con):
        return ("Gelir kipi değiştirilemez: Luca'ya verilmiş sözleşme fişi var. Kip değişirse aynı gelir iki kez yazılır ya da 380 / 340 hesabında kalır."
                + (" Dosya Luca'ya yüklenmediyse Yönetici önce aktarımı geri alır (Aktarımlar › Önceki dosyalar)." if kv.ay_kapanisi_acik() else ""))
    if not aylar:
        verilen = [r[0] for r in con.execute("SELECT DISTINCT ay FROM fatura_listesi ORDER BY ay DESC")]
        aylik = gelir_kipi(con) == "aylik"
        return ("Gelir kipi değiştirilemez: " + ("gelir fişi fatura listesiyle birlikte" if aylik else "fatura listesi") + " verilmiş ay var (" + ", ".join(a[5:7] + "/" + a[:4] for a in verilen[:4])
                + (" …" if len(verilen) > 4 else "") + "). Kip değişirse " + ("bu fişler programın mizanından çıkar, Luca'da kalır." if aylik else "programın mizanında bu ayların gelir fişi görünür, "
                   "verilmiş dosyalarda ise yoktur.") + " Önce listeleri geri alın.") if verilen else ""
    return ("Gelir kipi değiştirilemez: kapatılmış ay var (" + ", ".join(a[5:7] + "/" + a[:4] for a in aylar[:4]) + (" …" if len(aylar) > 4 else "")
            + "). Kip, bu ayların sözleşme ve gelir fişlerini de değiştirir. Değiştirmek gerekiyorsa Yönetici önce kapalı ayların kilidini açar.")


def gelir_kipi_yaz(con, k, kip):
    kv.izin_iste(k, "yonetim_yaz")
    if kip not in ("aylik", "kayit"):
        raise Hata("Gelir kipi 'aylik' ya da 'kayit' olmalı.")
    if kip == gelir_kipi(con):
        return False
    engel = kip_engeli(con)
    if engel:
        raise Hata(engel)
    kv.ayar_yaz(con, "gelir_kipi", kip, k["ad"])
    return True


def aylik_gelir_fisi(con, fatura_df, ay):
    son = f"{fatura_df['tarih'].iloc[0]}" if not fatura_df.empty else ""
    sat = aylik_gelir_satirlari(con, fatura_df)
    ac = f"{ay[5:7]}/{ay[:4]} öğrenci gelirleri (gelecek aylara ait gelirlerden aktarım)"
    sira_no = con.execute("SELECT COUNT(*) FROM aktarimlar WHERE tur = 'fatura' AND aciklama = ?", [ay]).fetchone()[0] + 1
    df = pd.DataFrame([{"tarih": son, "fis_no": f"G{ay}-{sira_no}", "hesap_kodu": k_, "hesap_adi": a, "aciklama": ac, "borc": _tl(b), "alacak": _tl(al),
                        "belge_no": ""} for k_, a, b, al in sat], columns=[a for _, a in VARSAYILAN_SUTUNLAR["luca"]])
    return df


def aylik_gelir_satirlari(con, fatura_df, ay_kodlari=None):
    A = ay_kodlari.ayar if ay_kodlari else lambda ad: kv.ayar(con, ad) or ""
    kalemler = {r["id"]: r for r in con.execute("SELECT * FROM kalemler")}
    if ay_kodlari:
        kalemler = ay_kodlari.kalemler(kalemler)
    matrah, kdv = {}, 0
    for kl, oran, pay in zip(fatura_df["kalem_id"], fatura_df["kdv_oran"], fatura_df["kurus"]):
        k_ = int(round(int(pay) * float(oran) / (100 + float(oran)))) if oran else 0
        matrah[int(kl)] = matrah.get(int(kl), 0) + int(pay) - k_
        kdv += k_
    toplam = sum(matrah.values()) + kdv
    sat = [(A("luca_gelecek_ay"), "Gelecek aylara ait gelirler", toplam, 0)]
    sat += [(kalemler[kl]["luca_kod"] or A("luca_gelir"), kalemler[kl]["ad"], 0, m) for kl, m in matrah.items()]
    if kdv:
        sat.append((A("luca_kdv"), "Hesaplanan KDV", 0, kdv))
    return [_isaret_duzelt(x) for x in sat]


SISTEM = object()


def _aktarim_sube_siniri(con, kullanici):
    if kullanici is SISTEM:
        return None
    if not kullanici:
        raise kv.Yetkisiz("Aktarım dosyalarını görmek için giriş yapılmalıdır.")
    return fatura_sube_siniri(con, kullanici)


def aktarim_listesi(con, tur=None, kullanici=None):
    k, d = ["tur IN ('luca', 'fatura')"], []
    if _aktarim_sube_siniri(con, kullanici) is not None:
        k.append("tur <> 'fatura'")
    if tur:
        k.append("tur = ?"); d.append(tur)
    return pd.read_sql_query(
        "SELECT id, tur, zaman, kullanici, aciklama, adet, dosya IS NOT NULL AS dosya_var, geri_alindi, geri_alan, geri_neden "
        f"FROM aktarimlar WHERE {' AND '.join(k)} ORDER BY id DESC", con, params=d)


def aktarim_dosyasi(con, aid, kullanici=None):
    kisit = _aktarim_sube_siniri(con, kullanici)
    r = con.execute("SELECT dosya, dosya_adi, tur FROM aktarimlar WHERE id = ?", [aid]).fetchone()
    if r and r["tur"] == "fatura" and kisit is not None:
        raise kv.Yetkisiz(FATURA_URETME_NOTU)
    if not r or r["dosya"] is None:
        raise Hata("Bu aktarımın dosyası saklanmamış (bu özellikten önce üretilmiş).")
    return bytes(r["dosya"]), r["dosya_adi"] or f"aktarim_{aid}.xlsx"


def aktarim_geri_al(con, k, aid, neden):
    kv.izin_iste(k, "yonetim_yaz")
    if not (neden or "").strip():
        raise Hata("Geri alma nedenini yazın.")
    a = con.execute("SELECT * FROM aktarimlar WHERE id = ?", [aid]).fetchone()
    if not a or a["tur"] not in ("luca", "fatura"):
        raise Hata("Aktarım bulunamadı.")
    if a["geri_alindi"]:
        raise Hata("Bu aktarım zaten geri alınmış.")
    if a["tur"] == "luca":
        kv.modul_gerekli(3)
        for r in con.execute("SELECT DISTINCT sirket_id, substr(tarih, 1, 7) AS ay FROM hareketler WHERE aktarim_id = ?", [aid]).fetchall():
            if kv.ay_kapali_mi(con, r["sirket_id"], r["ay"] + "-01"):
                raise Hata(f"{r['ay']} ayı kapatılmış; bu aktarım geri alınamaz. Önce ayın kilidini açın.")
        con.execute("DELETE FROM aktarilan_fis WHERE hareket_id IN (SELECT id FROM hareketler WHERE aktarim_id = ?)", [aid])
        n = con.execute("UPDATE hareketler SET aktarim_id = NULL WHERE aktarim_id = ?", [aid]).rowcount
    else:
        for r in con.execute("SELECT DISTINCT su.sirket_id, f.ay FROM fatura_listesi f JOIN sozlesmeler s ON s.id = f.sozlesme_id "
                             "JOIN subeler su ON su.id = s.sube_id WHERE f.aktarim_id = ?", [aid]).fetchall():
            if kv.ay_kapali_mi(con, r["sirket_id"], r["ay"] + "-01"):
                raise Hata(f"{r['ay']} ayı kapatılmış; bu fatura listesi geri alınamaz. Önce ayın kilidini açın.")
        sozler = [r[0] for r in con.execute("SELECT DISTINCT sozlesme_id FROM fatura_listesi WHERE aktarim_id = ?", [aid])]
        n = con.execute("DELETE FROM fatura_listesi WHERE aktarim_id = ?", [aid]).rowcount
        for sid in sozler:
            s = con.execute("SELECT s.no, s.veli_id, su.sirket_id FROM sozlesmeler s JOIN subeler su ON su.id = s.sube_id WHERE s.id = ? AND s.durum = 'onayli'",
                            [sid]).fetchone()
            if s:
                ks._kdv_farkini_yaz(con, k, sid, s["no"], s["sirket_id"], s["veli_id"], date.today().isoformat())
    con.execute("UPDATE aktarimlar SET geri_alindi = ?, geri_alan = ?, geri_neden = ? WHERE id = ?",
                [kv.simdi(), k["ad"], neden.strip()[:300], aid])
    kv.gunluk(con, k["ad"], "Aktarım geri alındı", f"aktarım #{aid} ({a['tur']})", f"{n} satır", neden.strip())
    con.commit()
    return n




def fatura_aylari(con, donem):
    n = max(1, min(12, int(kv.onbellekli(con, "fatura_ay_sayisi", lambda: kv.ayar_sayi(con, "fatura_ay_sayisi", 10)))))
    return [f"{int(donem) + (8 + i) // 12}-{(8 + i) % 12 + 1:02d}" for i in range(n)]


def _sozlesme_kalemleri(con):
    def oku():
        s = {}
        for r in con.execute("SELECT sk.kalem_id, sk.net, sk.kdv_oran, k.ad, k.kod, sk.sozlesme_id FROM sozlesme_kalem sk "
                             "JOIN kalemler k ON k.id = sk.kalem_id WHERE sk.net > 0 ORDER BY k.sira"):
            s.setdefault(r["sozlesme_id"], []).append(r)
        return s
    return kv.onbellekli(con, "sozlesme_kalemleri", oku)


def gec_kayit_mi(con, donem, tarih, onbellek=None):
    a = ("son_ay", int(donem))
    if onbellek is None or a not in onbellek:
        aylar = fatura_aylari(con, donem)
        son = aylar[-1] if aylar else "9999-12"
        if onbellek is not None:
            onbellek[a] = son
    else:
        son = onbellek[a]
    return str(tarih)[:7] > son


def _liste_oranlari(con, sid):
    return {(r[0], r[1]): r[2] for r in con.execute("SELECT ay, kalem_id, oran FROM fatura_listesi WHERE sozlesme_id = ? AND oran IS NOT NULL", [sid])}


def _gec_kayit_ayi(con, donem, tarih, soz):
    ay = str(tarih)[:7]
    if soz is None:
        return ay
    r = con.execute("SELECT MIN(ay) FROM fatura_listesi WHERE sozlesme_id = ?", [soz]).fetchone()[0]
    if r:
        return r
    sirket = con.execute("SELECT su.sirket_id FROM sozlesmeler s JOIN subeler su ON su.id = s.sube_id WHERE s.id = ?", [soz]).fetchone()
    for _ in range(240):
        if not sirket or not kv.ay_kapali_mi(con, sirket[0], ay):
            break
        ay = _sonraki_ay(ay)
    return ay


def sozlesme_fatura_aylari(con, donem, tarih=None, soz=None, aylar=None):
    aylar = fatura_aylari(con, donem) if aylar is None else aylar
    if not tarih:
        return aylar
    kayit_ayi = str(tarih)[:7]
    kalan = [a for a in aylar if a >= kayit_ayi]
    return kalan or ([_gec_kayit_ayi(con, donem, tarih, soz)] if aylar else [])


def _gec_kayitlar(con, sirket_id, donem, sube_sql="", sube_d=()):
    aylar = fatura_aylari(con, donem)
    if not aylar:
        return []
    return con.execute(_FATURA_SOZLESME_SQL + sube_sql + "AND s.donem <= ? AND s.durum IN ('onayli', 'ayrildi') AND "
                       "substr(s.tarih, 1, 7) > (s.donem + ?) || ? ORDER BY s.no",
                       [sirket_id, *sube_d, donem, int(aylar[-1][:4]) - int(donem), aylar[-1][4:7]]).fetchall()


def fatura_sube_siniri(con, k, sirket_id=None):
    kisit = kv.sube_kisiti(con, k)
    if kisit is None:
        return None
    hepsi = {r[0] for r in con.execute("SELECT id FROM subeler" + (" WHERE sirket_id = ?" if sirket_id else ""), [sirket_id] if sirket_id else [])}
    return None if hepsi and hepsi <= set(kisit) else list(kisit)


FATURA_URETME_NOTU = ("Fatura listesi dosyası şirketin bütün şubelerini kapsar; dosyayı şube sınırı olmayan Muhasebe ya da Yönetici üretir. "
                      "Burada yalnız kendi şubenizin satırlarını görürsünüz.")


def _sube_kosulu(sube_idler):
    if sube_idler is None:
        return "", []
    return f"AND s.sube_id IN ({','.join('?' * len(sube_idler)) or 'NULL'}) ", list(sube_idler)


def fatura_listesi(con, sirket_id, ay, sube_idler=None, yalniz=None):
    sube_sql, sube_d = _sube_kosulu(sube_idler)
    ay = str(ay)[:7]
    yil, a = int(ay[:4]), int(ay[5:7])
    donem = yil if a >= 9 else yil - 1
    aylar = fatura_aylari(con, donem)
    sutun = [x for _, x in VARSAYILAN_SUTUNLAR["fatura"]] + ["sozlesme_id", "kalem_id", "kurus"]
    kalemleri = _sozlesme_kalemleri(con)
    oranlar_, onb_ = {}, {}

    def ayin_orani(kl):
        a_ = (kl["kalem_id"], kl["kdv_oran"])
        if a_ not in oranlar_:
            oranlar_[a_] = kv.kdv_orani(con, kl["kalem_id"], tarih, kl["kdv_oran"])
        return oranlar_[a_]
    son_gun = ks.ay_ekle(date(yil, a, 1), 1).toordinal() - 1
    tarih = date.fromordinal(son_gun)
    satirlar = []

    def satir_ekle(s, kl, pay, kdv, oran, ek, s_donem):
        kimlik_, alici_, adres_, vd_ = ks.fatura_alicisi(s)
        satirlar.append({"tarih": tarih.strftime("%d.%m.%Y"), "tckn": kimlik_, "alici": alici_, "vergi_dairesi": vd_, "adres": adres_,
                         "eposta": s["eposta"] or "", "kalem": kl["ad"], "miktar": 1, "matrah": _tl(pay - kdv),
                         "kdv_oran": oran, "kdv": _tl(kdv), "toplam": _tl(pay),
                         "aciklama": f"{s['ogrenci']} – {kv.donem_etiketi(s_donem)} – {s['no']} – {ay[5:7]}/{ay[:4]}{ek}",
                         "sozlesme_id": s["id"], "kalem_id": kl["kalem_id"], "kurus": pay})

    liste_oran = {(r[0], r[1]): r[2] for r in con.execute("SELECT sozlesme_id, kalem_id, oran FROM fatura_listesi WHERE ay = ? AND oran IS NOT NULL", [ay])}
    liste_tutar = {(r[0], r[1]): r[2] for r in con.execute("SELECT sozlesme_id, kalem_id, tutar FROM fatura_listesi WHERE ay = ?", [ay])}
    olagan_ = con.execute(_FATURA_SOZLESME_SQL + sube_sql + "AND s.donem = ? AND s.durum IN ('onayli', 'ayrildi') ORDER BY s.no",
                          [sirket_id, *sube_d, donem]).fetchall() if ay in aylar else []
    _var = {s["id"] for s in olagan_}
    for s in olagan_ + [x for x in _gec_kayitlar(con, sirket_id, donem, sube_sql, sube_d) if x["id"] not in _var]:
        if yalniz is not None and s["id"] not in yalniz:
            continue
        s_aylar = sozlesme_fatura_aylari(con, s["donem"], s["kayit_tarihi"], s["id"], aylar=aylar if s["donem"] == donem else None)
        if ay not in s_aylar:
            continue
        sira, n = s_aylar.index(ay), len(s_aylar)
        pay_ = lambda net, i, n=n: net // n if i < n - 1 else net - (net // n) * (n - 1)
        ayr_ay = (s["ayrilis_tarihi"] or "")[:7] if s["durum"] == "ayrildi" else ""
        son_ay = max(ayr_ay, s_aylar[0]) if ayr_ay and ayr_ay <= s_aylar[-1] else None
        listelenen, bekle = {}, False
        if son_ay and ay >= son_ay:
            listelenen = {(r[0], r[1]): r[2] for r in con.execute(
                "SELECT ay, kalem_id, tutar FROM fatura_listesi WHERE sozlesme_id = ?", [s["id"]])}
            l_aylar = {a_ for a_, _ in listelenen}
            bekle = any(son_ay <= a_ < ay and a_ not in l_aylar for a_ in s_aylar)
        kalemler_ = kalemleri.get(s["id"], [])
        hak = _ayrilis_kalem_haklari(con, s, kalemler_) if son_ay and ay >= son_ay and not bekle else None
        for kl in kalemler_:
            verilen = liste_tutar.get((s["id"], kl["kalem_id"])) if son_ay and ay >= son_ay else None
            if verilen is not None:
                oran = liste_oran.get((s["id"], kl["kalem_id"]))
                oran = ayin_orani(kl) if oran is None else oran
                olagan, kdv = kdv_ayir(pay_(kl["net"], sira), kl["kdv_oran"], oran)
                if verilen != olagan:
                    kdv = int(round(verilen * oran / (100 + oran))) if oran else 0
                satir_ekle(s, kl, verilen, kdv, oran, "" if verilen == olagan else " – ayrılış son faturası" if verilen >= 0 else " – ayrılış iade faturası", s["donem"])
                continue
            if bekle:
                continue
            if hak is None:
                pay = pay_(kl["net"], sira)
                ek = ""
            else:
                pay = hak[kl["kalem_id"]] - _kalem_faturalanan(con, kl, s_aylar, listelenen, son_ay, haric=ay, oranlar=_liste_oranlari(con, s["id"]),
                                                               gec=_ayrilis_orani(con, s["id"]) is not None or gec_kayit_mi(con, s["donem"], s["kayit_tarihi"], onb_),
                                                               vazgecilen=_vazgecilen_kdv_farki(con, s["id"], s["donem"], s["kayit_tarihi"], kl, son_ay))
                ek = " – ayrılış son faturası" if pay >= 0 else " – ayrılış iade faturası"
            if not pay:
                continue
            oran = liste_oran.get((s["id"], kl["kalem_id"]))
            if oran is None:
                oran = (kv.kdv_orani(con, kl["kalem_id"], _ay_sonu(str(s["kayit_tarihi"])[:7]), kl["kdv_oran"])
                        if hak is None and gec_kayit_mi(con, s["donem"], s["kayit_tarihi"], onb_) else ayin_orani(kl))
            if hak is None:
                pay, kdv = kdv_ayir(pay, kl["kdv_oran"], oran)
            else:
                kdv = int(round(pay * oran / (100 + oran))) if oran else 0
            satir_ekle(s, kl, pay, kdv, oran, ek, s["donem"])
    for s, kl, pay, a_, _listelendi in _gec_ayrilis_duzeltmeleri(con, sirket_id, sube_idler=sube_idler):
        if a_ != ay:
            continue
        oran = liste_oran.get((s["id"], kl["kalem_id"]))
        if oran is None:
            oran = kv.kdv_orani(con, kl["kalem_id"], tarih, kl["kdv_oran"])
        satir_ekle(s, kl, pay, int(round(pay * oran / (100 + oran))) if oran else 0, oran,
                   " – ayrılış son faturası" if pay >= 0 else " – ayrılış iade faturası", s["donem"])
    return pd.DataFrame(satirlar, columns=sutun)


_FATURA_SOZLESME_SQL = ("SELECT s.id, s.no, s.durum, s.donem, s.ayrilis_tarihi, s.tarih AS kayit_tarihi, o.ad AS ogrenci, v.ad AS veli, v.tckn, "
                        "v.ev_adres, v.eposta, v.fatura_unvan, v.fatura_vkn, v.fatura_vd, v.fatura_adres "
                        "FROM sozlesmeler s JOIN subeler su ON su.id = s.sube_id JOIN ogrenciler o ON o.id = s.ogrenci_id "
                        "JOIN veliler v ON v.id = s.veli_id WHERE su.sirket_id = ? ")
_KALEM_SQL = ("SELECT sk.kalem_id, sk.net, sk.kdv_oran, k.ad, k.kod FROM sozlesme_kalem sk JOIN kalemler k ON k.id = sk.kalem_id "
              "WHERE sk.sozlesme_id = ? AND sk.net > 0 ORDER BY k.sira")


def _sonraki_ay(ay):
    return ks.ay_ekle(date(int(ay[:4]), int(ay[5:7]), 1), 1).strftime("%Y-%m")


def _kalem_faturalanan(con, kl, s_aylar, listelenen, son_ay, haric=None, oranlar=None, gec=False, vazgecilen=0):
    n, top = len(s_aylar), 0
    for i, a_ in enumerate(s_aylar):
        if a_ == haric:
            continue
        olagan = kl["net"] // n if i < n - 1 else kl["net"] - (kl["net"] // n) * (n - 1)
        if (a_, kl["kalem_id"]) in listelenen:
            t_ = listelenen[(a_, kl["kalem_id"])]
            o_ = (oranlar or {}).get((a_, kl["kalem_id"]))
            normal = kdv_ayir(olagan, kl["kdv_oran"], kv.kdv_orani(con, kl["kalem_id"], _ay_sonu(a_), kl["kdv_oran"]) if o_ is None else o_)[0]
            top += olagan if t_ == normal and not (gec and a_ >= son_ay) else t_
        elif a_ < son_ay:
            top += olagan
    return top + vazgecilen + sum(t_ for (a_, kid), t_ in listelenen.items() if kid == kl["kalem_id"] and a_ not in s_aylar and a_ != haric)


def _gec_ayrilis_duzeltmeleri(con, sirket_id, sozlesme_id=None, sube_idler=None, onaysiz=False):
    sonuc = []
    sube_sql, sube_d = _sube_kosulu(sube_idler)
    kapali = {r[0] for r in con.execute("SELECT ay FROM kapali_aylar WHERE sirket_id = ?", [sirket_id])}
    for s in con.execute(_FATURA_SOZLESME_SQL + sube_sql + "AND s.durum = 'ayrildi' AND s.ayrilis_tarihi IS NOT NULL"
                         + (" AND s.id = ?" if sozlesme_id else "") + " ORDER BY s.no",
                         [sirket_id, *sube_d] + ([sozlesme_id] if sozlesme_id else [])).fetchall():
        s_aylar = sozlesme_fatura_aylari(con, s["donem"], s["kayit_tarihi"], s["id"])
        ayr_ay = s["ayrilis_tarihi"][:7]
        if not s_aylar:
            continue
        bekliyor = ayr_ay > s_aylar[-1] and not con.execute("SELECT 1 FROM hareketler WHERE sozlesme_id = ? AND tur = 'ayrilis' AND iptal = 0 AND "
                                                            "iade_satiri = 1", [s["id"]]).fetchone()
        if bekliyor != onaysiz:
            continue
        son_ay = max(ayr_ay, s_aylar[0])
        listelenen = {(r[0], r[1]): r[2] for r in con.execute(
            "SELECT ay, kalem_id, tutar FROM fatura_listesi WHERE sozlesme_id = ?", [s["id"]])}
        l_aylar = {a_ for a_, _ in listelenen}
        if any(a_ >= son_ay and a_ not in l_aylar for a_ in s_aylar):
            continue
        ek_aylar = l_aylar - set(s_aylar)
        islenen = (con.execute("SELECT MAX(zaman) FROM hareketler WHERE sozlesme_id = ? AND tur = 'ayrilis' AND iptal = 0",
                               [s["id"]]).fetchone()[0] or "")[:7]
        hedef = max(islenen, _sonraki_ay(s_aylar[-1]))
        for _ in range(240):
            if hedef not in kapali and hedef not in ek_aylar:
                break
            hedef = _sonraki_ay(hedef)
        kalemler_ = con.execute(_KALEM_SQL, [s["id"]]).fetchall()
        hak = _ayrilis_kalem_haklari(con, s, kalemler_)
        for kl in kalemler_:
            for a_ in sorted(ek_aylar):
                if (a_, kl["kalem_id"]) in listelenen:
                    sonuc.append((s, kl, listelenen[(a_, kl["kalem_id"])], a_, True))
            kalan = hak[kl["kalem_id"]] - _kalem_faturalanan(con, kl, s_aylar, listelenen, son_ay, oranlar=_liste_oranlari(con, s["id"]),
                                                              gec=_ayrilis_orani(con, s["id"]) is not None or gec_kayit_mi(con, s["donem"], s["kayit_tarihi"]),
                                                              vazgecilen=_vazgecilen_kdv_farki(con, s["id"], s["donem"], s["kayit_tarihi"], kl, son_ay))
            if kalan:
                sonuc.append((s, kl, kalan, hedef, False))
    return sonuc


def fatura_plani(con, s, kalemler_):
    sid, sonuc = s["id"], []
    s_aylar = sozlesme_fatura_aylari(con, s["donem"], s["tarih"], sid)
    if not s_aylar:
        return sonuc
    liste = {(r[0], r[1]): (r[2], r[3]) for r in con.execute("SELECT ay, kalem_id, tutar, oran FROM fatura_listesi WHERE sozlesme_id = ?", [sid])}
    l_aylar, oranlar = {a_ for a_, _ in liste}, {x: o for x, (_, o) in liste.items() if o is not None}
    icindeki = lambda t, o: int(round(t * o / (100 + o))) if o else 0
    ayr_ay = (s["ayrilis_tarihi"] or "")[:7] if s["durum"] == "ayrildi" else ""
    son_ay = max(ayr_ay, s_aylar[0]) if ayr_ay and ayr_ay <= s_aylar[-1] else None
    hak = _ayrilis_kalem_haklari(con, s, kalemler_) if son_ay else None
    hedef = next((a_ for a_ in s_aylar if a_ >= son_ay and a_ not in l_aylar), None) if son_ay else None
    for kl in kalemler_:
        kid = kl["kalem_id"]
        for ay, p_, k_, o_ in kalem_dagilimi(con, kl["net"], kl["kdv_oran"], kid, s["donem"], s["tarih"], soz=sid):
            if son_ay and ay >= son_ay:
                continue
            if (ay, kid) in liste and liste[(ay, kid)][0] != p_:
                p_ = liste[(ay, kid)][0]
                k_ = icindeki(p_, o_)
            sonuc.append((ay, kl, p_, k_, (ay, kid) in liste))
        if not son_ay:
            continue
        for (a_, k__), (t_, o_) in sorted(liste.items()):
            if k__ == kid and (a_ >= son_ay or a_ not in s_aylar):
                sonuc.append((a_, kl, t_, icindeki(t_, kv.kdv_orani(con, kid, _ay_sonu(a_), kl["kdv_oran"]) if o_ is None else o_), True))
        if hedef:
            pay = hak[kid] - _kalem_faturalanan(con, kl, s_aylar, {x: t for x, (t, _) in liste.items()}, son_ay, haric=hedef, oranlar=oranlar,
                                                gec=_ayrilis_orani(con, sid) is not None or gec_kayit_mi(con, s["donem"], s["tarih"]),
                                                vazgecilen=_vazgecilen_kdv_farki(con, sid, s["donem"], s["tarih"], kl, son_ay))
            if pay:
                sonuc.append((hedef, kl, pay, icindeki(pay, kv.kdv_orani(con, kid, _ay_sonu(hedef), kl["kdv_oran"])), False))
    if ayr_ay and not hedef:
        sirket = con.execute("SELECT su.sirket_id FROM sozlesmeler s JOIN subeler su ON su.id = s.sube_id WHERE s.id = ?", [sid]).fetchone()[0]
        for _s, kl, pay, ay, l_ in _gec_ayrilis_duzeltmeleri(con, sirket, sozlesme_id=sid):
            if son_ay and l_:
                continue
            o_ = oranlar.get((ay, kl["kalem_id"]))
            sonuc.append((ay, kl, pay, icindeki(pay, kv.kdv_orani(con, kl["kalem_id"], _ay_sonu(ay), kl["kdv_oran"]) if o_ is None else o_), l_))
    return sonuc


def ayrilis_fatura_bilgisi(con, sid):
    bos = {"ay": None, "tutar": 0}
    s = con.execute("SELECT s.donem, s.tarih, s.durum, s.ayrilis_tarihi, su.sirket_id FROM sozlesmeler s JOIN subeler su ON su.id = s.sube_id "
                    "WHERE s.id = ?", [sid]).fetchone()
    if not s or s["durum"] != "ayrildi" or not s["ayrilis_tarihi"]:
        return bos
    s_aylar = sozlesme_fatura_aylari(con, s["donem"], s["tarih"], sid)
    ayr_ay = s["ayrilis_tarihi"][:7]
    if not s_aylar:
        return bos
    l_aylar = {r[0] for r in con.execute("SELECT DISTINCT ay FROM fatura_listesi WHERE sozlesme_id = ?", [sid])}
    ay = next((a_ for a_ in s_aylar if a_ >= max(ayr_ay, s_aylar[0]) and a_ not in l_aylar), None)
    if ay is None:
        gec = [x for x in _gec_ayrilis_duzeltmeleri(con, s["sirket_id"], sid) if not x[4]]
        return {"ay": gec[0][3], "tutar": int(sum(x[2] for x in gec))} if gec else bos
    df = fatura_listesi(con, s["sirket_id"], ay)
    tutar = int(df[df["sozlesme_id"] == sid]["kurus"].sum())
    return {"ay": ay, "tutar": tutar} if tutar else bos


def _ayrilis_kalem_haklari(con, s, kalemler_):
    toplam_hak = ks.ayrilis_hak_edilen(con, s["id"])
    h = ks.ayrilis_hesapla(con, s["id"], s["ayrilis_tarihi"])
    hesap = {kl["kalem_id"]: 0 for kl in kalemler_}
    adlar = {kl["ad"]: kl["kalem_id"] for kl in kalemler_}
    for x in h["kalemler"]:
        if x["ad"] in adlar:
            hesap[adlar[x["ad"]]] += x["hak"]
    taban = sum(hesap.values())
    if taban <= 0:
        hesap = {kl["kalem_id"]: kl["net"] for kl in kalemler_}
        taban = sum(hesap.values()) or 1
    sonuc = {kid: int(toplam_hak * v // taban) for kid, v in hesap.items()}
    if sonuc:
        en_buyuk = max(hesap, key=hesap.get)
        sonuc[en_buyuk] += toplam_hak - sum(sonuc.values())
    return sonuc


def _eksik_adaylari(con, sirket_id, ay):
    return {r[0] for r in con.execute(
        "SELECT s.id FROM sozlesmeler s JOIN subeler su ON su.id = s.sube_id WHERE su.sirket_id = ? AND (s.durum = 'ayrildi' OR (s.durum = 'onayli' "
        "AND substr(s.tarih, 1, 7) <= ? AND EXISTS (SELECT 1 FROM sozlesme_kalem sk WHERE sk.sozlesme_id = s.id AND sk.net > 0 AND NOT EXISTS ("
        "SELECT 1 FROM fatura_listesi f WHERE f.sozlesme_id = s.id AND f.kalem_id = sk.kalem_id AND f.ay = ?))))", [sirket_id, ay, ay])}


def fatura_eksik_aylar(con, sirket_id, ay, sube_idler=None):
    ay = str(ay)[:7]
    try:
        yil, a = int(ay[:4]), int(ay[5:7])
    except ValueError:
        return []
    sonuc = []
    for onceki in fatura_aylari(con, yil if a >= 9 else yil - 1):
        if onceki >= ay:
            break
        df = fatura_listesi(con, sirket_id, onceki, sube_idler, yalniz=_eksik_adaylari(con, sirket_id, onceki))
        if df.empty:
            continue
        listelenen = {(r[0], r[1]) for r in con.execute("SELECT sozlesme_id, kalem_id FROM fatura_listesi WHERE ay = ?", [onceki])}
        n = sum((s, kl) not in listelenen for s, kl in zip(df["sozlesme_id"], df["kalem_id"]))
        if n:
            sonuc.append((onceki, n))
    donem_aylari, gec = set(fatura_aylari(con, yil if a >= 9 else yil - 1)), {}
    for _s, _kl, _pay, a_, listelendi in _gec_ayrilis_duzeltmeleri(con, sirket_id, sube_idler=sube_idler):
        if not listelendi and a_ < ay and a_ not in donem_aylari:
            gec[a_] = gec.get(a_, 0) + 1
    for s in _gec_kayitlar(con, sirket_id, yil if a >= 9 else yil - 1, *_sube_kosulu(sube_idler)):
        a_ = sozlesme_fatura_aylari(con, s["donem"], s["kayit_tarihi"], s["id"])[0]
        if a_ < ay and a_ not in donem_aylari and not con.execute("SELECT 1 FROM fatura_listesi WHERE sozlesme_id = ? LIMIT 1", [s["id"]]).fetchone():
            gec[a_] = gec.get(a_, 0) + len(con.execute(_KALEM_SQL, [s["id"]]).fetchall())
    return sorted(sonuc + list(gec.items()))


def fatura_dosyasi(con, k, sirket_id, ay, isaretle=True):
    kv.izin_iste(k, "kayit_muhasebe_yaz")
    if fatura_sube_siniri(con, k, sirket_id) is not None:
        raise kv.Yetkisiz(FATURA_URETME_NOTU)
    if isaretle:
        kv.donem_denetle(con, sirket_id, _ay_sonu(str(ay)[:7]).isoformat(), "Fatura listesi (ayın gelir fişi)")
    df = fatura_listesi(con, sirket_id, ay)
    onceki = {(r[0], r[1]) for r in con.execute("SELECT sozlesme_id, kalem_id FROM fatura_listesi WHERE ay = ?", [str(ay)[:7]])}
    df = df[[(s, kl) not in onceki for s, kl in zip(df["sozlesme_id"], df["kalem_id"])]]
    if df.empty:
        raise Hata("Bu ay için listelenmemiş fatura yok (ya da ay, dönemin fatura ayları dışında).")
    olagan, iade = df[df["kurus"] >= 0], df[df["kurus"] < 0].copy()
    sayfalar = {"Faturalar": _duzenle(olagan, con, "fatura")} if not olagan.empty else {}
    if not iade.empty:
        for c_ in ("matrah", "kdv", "toplam"):
            iade[c_] = iade[c_].map(lambda v: str(v).lstrip("-"))
        sayfalar["İade faturaları"] = _duzenle(iade, con, "fatura")
    if gelir_kipi(con) == "aylik":
        sayfalar["Luca gelir fişi"] = _duzenle(aylik_gelir_fisi(con, df, str(ay)[:7]), con, "luca")
    veri = xlsx(sayfalar)
    if isaretle:
        con.execute("INSERT INTO aktarimlar (tur, zaman, kullanici, aciklama, adet, dosya, dosya_adi) VALUES ('fatura', ?, ?, ?, ?, ?, ?)",
                    [kv.simdi(), k["ad"], str(ay)[:7], len(df), veri, f"Fatura_listesi_{str(ay)[:7]}.xlsx"])
        aid = con.execute("SELECT last_insert_rowid()").fetchone()[0]
        con.executemany("INSERT OR IGNORE INTO fatura_listesi (sozlesme_id, ay, kalem_id, tutar, aktarim_id, oran) VALUES (?, ?, ?, ?, ?, ?)",
                        [(int(s), str(ay)[:7], int(kl), int(t), aid, float(o or 0))
                         for s, kl, t, o in zip(df["sozlesme_id"], df["kalem_id"], df["kurus"], df["kdv_oran"])])
        kv.gunluk(con, k["ad"], "Fatura listesi üretildi", f"{str(ay)[:7]} · aktarım #{aid}", None, f"{len(df)} satır")
        kv.erisim_kaydi(con, k["ad"], "toplu dışa aktarım: fatura listesi (kimlik no, ad, adres)", f"liste {str(ay)[:7]}", toplu=True)
        con.commit()
    return veri, len(df)


def banka_plani(con, sozlesme_idleri=None, sirket_id=None, donem=None, arac=None, sube_idler=None):
    k, d = ["t.iptal = 0", "s.durum = 'onayli'"], []
    if sozlesme_idleri:
        k.append(f"s.id IN ({', '.join('?' for _ in sozlesme_idleri)})"); d += list(sozlesme_idleri)
    if sube_idler is not None:
        k.append(f"s.sube_id IN ({', '.join('?' for _ in sube_idler) or 'NULL'})"); d += list(sube_idler)
    for kosul, deger in (("su.sirket_id = ?", sirket_id), ("s.donem = ?", donem), ("t.arac = ?", arac)):
        if deger:
            k.append(kosul); d.append(deger)
    df = pd.read_sql_query(
        "SELECT v.tckn AS veli_tckn, v.ad AS veli, v.cep, o.ad AS ogrenci, o.tckn AS ogrenci_tckn, s.no AS sozlesme, t.sira AS taksit_no, "
        "t.vade, t.tutar FROM taksitler t JOIN sozlesmeler s ON s.id = t.sozlesme_id JOIN subeler su ON su.id = s.sube_id "
        f"JOIN veliler v ON v.id = s.veli_id JOIN ogrenciler o ON o.id = s.ogrenci_id WHERE {' AND '.join(k)} ORDER BY s.no, t.vade", con, params=d)
    df["vade"] = df["vade"].map(lambda x: f"{x[8:10]}.{x[5:7]}.{x[0:4]}")
    df["tutar"] = df["tutar"].map(_tl)
    return df.fillna("")


def banka_dosyasi(con, k, **suzgec):
    kv.izin_iste(k, "tahsilat_yaz")
    suzgec["sube_idler"] = kv.sube_kisiti(con, k)
    df = banka_plani(con, **suzgec)
    if df.empty:
        raise Hata("Bu seçimde bankaya verilecek taksit yok.")
    kv.gunluk(con, k["ad"], "Banka ödeme planı dosyası üretildi", None, None, f"{len(df)} taksit")
    kv.erisim_kaydi(con, k["ad"], "toplu dışa aktarım: banka ödeme planı (kimlik no, ad, telefon)",
                    f"liste {suzgec.get('donem') or ''} {suzgec.get('arac') or ''}".strip(), toplu=True)
    con.commit()
    return xlsx({"Ödeme Planı": _duzenle(df, con, "banka")}), len(df)
