"""Tablo verisinin Excel (.xlsx) ya da CSV dosyasından içe aktarılması için ortak yardımcılar.

Kullanım (sayfalarda): dosya_aktar_ekran.bolum(anahtar, sutunlar, zorunlu, ornekler, isle) – açılır bölümde “şablonu indir”, dosya seçimi,
ön izleme ve “içe aktar” düğmesi. `isle(df)` okunan tabloyu (sütunları şablondaki adlarla, hücreleri temizlenmiş) alır ve kullanıcıya
gösterilecek sonuç metnini döndürür; bütün yazım tek işlemde yapılır (kys.dene – hata olursa hiçbir satır yazılmaz).
Kural: içe aktarma EKLER ve GÜNCELLER, dosyada olmayan kaydı SİLMEZ. Dosya yalnız okunur; bir yere kopyalanmaz.
"""
import io
import re
from datetime import date, datetime
from decimal import Decimal

import pandas as pd




class Hata(ValueError):
    """Kullanıcıya gösterilecek, işlemi durduran hata. (Okulist Analiz açık kopyası, 14.12.2026: kayit_sozlesme'den buraya taşındı;
    kayit_sozlesme.Hata AYNI sınıftır – `except ks.Hata` her yerde aynen çalışır.)"""


EN_BUYUK_BAYT = 5 * 1024 * 1024
EN_COK_SATIR = 5000
_TR = str.maketrans("ıİşŞğĞüÜöÖçÇâÂîÎûÛ", "iisSgGuUoOcCaAiIuU")


def anahtar(metin):
    """Sütun / ad eşleştirme anahtarı: büyük-küçük harf, Türkçe harf, boşluk, noktalama ve parantez içi fark etmez."""
    s = re.sub(r"\(.*?\)", "", str(metin or ""))
    return re.sub(r"[^a-z0-9]", "", s.translate(_TR).lower())


def bos(v):
    return v is None or (isinstance(v, float) and pd.isna(v)) or (not isinstance(v, (int, float, date, datetime, pd.Timestamp)) and str(v).strip() in ("", "nan", "None", "NaT"))


def metin(v):
    if bos(v):
        return ""
    if isinstance(v, float) and v == int(v):
        v = int(v)                       # Excel'de 5 olarak yazılan sınıf adı “5.0” olmasın
    return " ".join(str(v).split())


EN_COK_ACIK_BAYT = 200 * 1024 * 1024


def excel_denetle(veri, en_cok_satir, en_cok_sutun=600):
    """Excel dosyası okunmadan önce boyut denetimi (V.1.2): birkaç kilobaytlık dosya açılınca yüz binlerce satır olabilir ve okuma
    programı dakikalarca meşgul eder. Açılmış toplam boyut ZIP dizininden, satır / sütun sayısı sayfa metni parça parça taranarak bulunur.
    ZIP olmayan (bozuk / parolalı) dosyada bir şey yapmaz; hatayı okuyan işlev söyler."""
    import zipfile
    try:
        z = zipfile.ZipFile(io.BytesIO(veri))
    except (zipfile.BadZipFile, OSError):
        return
    with z:
        if sum(i.file_size for i in z.infolist()) > EN_COK_ACIK_BAYT:
            raise Hata("Excel dosyası açılınca çok büyüyor (200 MB'tan fazla). Gereksiz satır ve sayfaları silip yeniden deneyin.")
        for i in z.infolist():
            if not re.match(r"xl/worksheets/[^/]+\.xml$", i.filename):
                continue
            satir = en_satir = en_sutun = 0
            kalan = b""
            try:
                with z.open(i) as f:
                    while parca := f.read(1 << 20):
                        p = kalan + parca
                        kes = p.rfind(b"<")                    # yarım kalan etiket sonraki parçayla okunur
                        p, kalan = (p[:kes], p[kes:]) if kes > 0 else (p, b"")
                        satir += len(re.findall(rb"<(?:\w+:)?row[\s>/]", p))
                        for r in re.findall(rb"<(?:\w+:)?row\s[^>]*?\br=\"(\d{1,9})\"", p):
                            en_satir = max(en_satir, int(r))
                        for h, r in re.findall(rb"(?:<(?:\w+:)?c\s[^>]*?\br=\"|<(?:\w+:)?mergeCell\s[^>]*?:)\$?([A-Z]{1,3})\$?(\d{1,9})\"", p):
                            n = 0
                            for b in h:
                                n = n * 26 + b - 64
                            en_sutun, en_satir = max(en_sutun, n), max(en_satir, int(r))
                        if max(satir, en_satir) > en_cok_satir or en_sutun > en_cok_sutun:
                            sinir = f"{en_cok_satir:,}".replace(",", ".")
                            raise Hata(f"Excel dosyasında çok fazla satır ya da sütun var (en çok {sinir} satır, {en_cok_sutun} sütun okunur). Boş görünen "
                                       "satırlar biçimlendirilmiş olabilir: yalnız dolu bölümü yeni bir dosyaya kopyalayıp yeniden deneyin.")
            except (zipfile.BadZipFile, OSError, EOFError, NotImplementedError, RuntimeError):
                return


def oku(veri, ad):
    """Dosyayı tabloya çevirir (bütün hücreler olduğu gibi; tamamen boş satır ve sütunlar atılır)."""
    if len(veri) > EN_BUYUK_BAYT:
        raise Hata("Dosya 5 MB'tan büyük; satırları azaltın.")
    uzanti = str(ad or "").lower().rsplit(".", 1)[-1]
    try:
        if uzanti in ("xlsx", "xlsm"):
            excel_denetle(veri, max(EN_COK_SATIR * 4, 20000))       # biçimlendirilmiş boş satır payıyla
            df = pd.read_excel(io.BytesIO(veri), dtype=object, engine="openpyxl")
        elif uzanti == "csv":
            df = None
            for kodlama in ("utf-8-sig", "cp1254"):
                try:
                    ham = veri.decode(kodlama)
                except UnicodeDecodeError:
                    continue
                ayrac = ";" if ham.split("\n", 1)[0].count(";") >= ham.split("\n", 1)[0].count(",") else ","
                df = pd.read_csv(io.StringIO(ham), sep=ayrac, dtype=object, keep_default_na=False)
                break
            if df is None:
                raise Hata("CSV dosyasının harf kodlaması okunamadı; dosyayı Excel'de “CSV UTF-8” olarak kaydedin.")
        else:
            raise Hata("Yalnız Excel (.xlsx) ya da CSV (.csv) dosyası içe aktarılır.")
    except Hata:
        raise
    except Exception:
        raise Hata("Dosya okunamadı. Şablonu indirip onun üzerine yazmayı deneyin.")
    import veritabani as vt
    df = vt.tablo_denetim_karakterlerini_at(df)          # 28.11.2026: denetim karakteri kayda girmez
    df = df.loc[:, [not str(c).startswith("Unnamed") or not df[c].map(bos).all() for c in df.columns]]
    df = df[~df.apply(lambda r: all(bos(v) for v in r), axis=1)].reset_index(drop=True)
    if len(df) > EN_COK_SATIR:
        raise Hata(f"Dosyada {len(df)} satır var; bir seferde en çok {EN_COK_SATIR} satır içe aktarılır.")
    return df


def sutun_esle(df, sutunlar, zorunlu=()):
    """Dosyanın sütunlarını beklenen adlara çevirir (ad eşleşmesi esnek). Tanınmayan sütun yok sayılır; zorunlu sütun yoksa Hata.
    Dönen: (yalnız beklenen sütunları içeren tablo, yok sayılan sütun adları)."""
    hedef = {anahtar(s): s for s in sutunlar}
    esleme, yoksayilan = {}, []
    for c in df.columns:
        h = hedef.get(anahtar(c))
        if h and h not in esleme.values():
            esleme[c] = h
        else:
            yoksayilan.append(str(c))
    eksik = [z for z in zorunlu if z not in esleme.values()]
    if eksik:
        raise Hata("Dosyada şu sütun(lar) yok: " + ", ".join(eksik) + ". Şablondaki sütun başlıklarını değiştirmeyin.")
    return df[list(esleme)].rename(columns=esleme), [y for y in yoksayilan if not y.startswith("Unnamed")]


MIKTAR_ILETISI = "Ondalık için virgül kullanın: 1,5 (nokta yalnız binlik ayıracıdır: 1.200)."


def ondalik(v, miktar=False):
    """Kullanıcının yazdığı sayı → Decimal (okunamazsa ValueError). Kural (07.12.2026): NOKTA BİNLİK, VİRGÜL
    ONDALIK – '1.234' = bin iki yüz otuz dört, '1.234.567' kabul edilir, '1,5' = bir buçuk. Nokta binlik yazımına uymuyorsa ('12.5') en çok iki
    haneli ondalık sayılır (kv.kurus gibi); '1234.567' belirsizdir, reddedilir.
    miktar=True (miktar alanları – yemekhane, stok, satın alma; V.1.2): nokta YALNIZ binliktir ('1.200' = 1200; '1.200,5' = 1200,5); '1.5', '1.25',
    '0.500' sessizce kabul edilmez, MIKTAR_ILETISI ile reddedilir.
    Excel'in kendi sayısı (int / float) olduğu gibi alınır."""
    if isinstance(v, Decimal):
        return v
    if isinstance(v, bool):
        raise ValueError(v)
    if isinstance(v, (int, float)):
        d = Decimal(str(v))
    else:
        s = str(v if v is not None else "").strip().replace(" ", "").replace(" ", "")
        eksi = s.startswith("-")
        s = s.lstrip("+-")
        if "," in s and "." in s:
            if s.rfind(",") < s.rfind(".") or not re.fullmatch(r"\d{1,3}(\.\d{3})+,\d*", s):
                raise ValueError(v)
            s = s.replace(".", "").replace(",", ".")
        elif "," in s:
            if not re.fullmatch(r"\d*,\d+|\d+,", s):
                raise ValueError(v)
            s = s.replace(",", ".")
        elif "." in s:
            if re.fullmatch(r"\d{1,3}(\.\d{3})+", s) and not (miktar and s[0] == "0"):
                s = s.replace(".", "")
            elif miktar or not re.fullmatch(r"\d*\.\d{1,2}", s):
                raise ValueError(v)
        if not re.fullmatch(r"\d+(\.\d*)?|\.\d+", s):
            raise ValueError(v)
        d = Decimal(s) * (-1 if eksi else 1)
    if not d.is_finite():
        raise ValueError(v)
    return d


def sayi(v, ad, varsayilan=None, tam=False):
    if bos(v):
        return varsayilan
    try:
        f = float(ondalik(v))
    except (ValueError, ArithmeticError):
        raise Hata(f"“{ad}” sütununda sayı olmayan değer var: {v} (Türkçe yazım: nokta binlik, virgül ondalık – 1.234,5)")
    if tam and f != int(f):
        raise Hata(f"“{ad}” sütununda tam sayı bekleniyor: {v}")
    return int(f) if tam else f


def tarih(v, ad):
    if bos(v):
        return None
    if isinstance(v, (datetime, pd.Timestamp)):
        return v.date().isoformat()
    if isinstance(v, date):
        return v.isoformat()
    s = str(v).strip()[:10]
    for bicim in ("%d.%m.%Y", "%Y-%m-%d", "%d/%m/%Y"):
        try:
            return datetime.strptime(s, bicim).date().isoformat()
        except ValueError:
            pass
    raise Hata(f"“{ad}” sütunundaki tarih okunamadı: {v} (GG.AA.YYYY biçiminde yazın).")
