"""Bütün sayfalara uygulanan arayüz kuralları (app.py bir kez `kur(...)` çağırır):

- Tablolar: 'YYYY-AA-GG' tarihler GG.AA.YYYY gösterilir; tutar sütunları 2, tam sayı sütunları 0 haneye yuvarlanır;
  boş hücrelerde "None" yerine "–" yazar. Yalnız GÖSTERİM değişir; çağıranın elindeki tablo (satır seçimi, Excel) aynı kalır.
- Uzun açıklamalar (st.caption): ilk cümle görünür, devamı tıklanınca açılır.
- Sekmeler: uzun sayfalarda bölümleri sekmelere ayırmak için (girintiyi değiştirmeden `sekme.gec(i)`).
"""
import contextlib
import functools
import gc
import html
import re
import threading
import time
from datetime import date as _date, datetime as _datetime

import pandas as pd
import streamlit as st
from streamlit.delta_generator import DeltaGenerator

_ISO = re.compile(r"^\d{4}-\d{2}-\d{2}$")
# ISO tarih-saat ("2026-12-14 18:57", "2026-12-14T18:57:48", saat dilimli ya da salise ile)
_ISO_ZAMAN = re.compile(r"^\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}(:\d{2}(\.\d+)?)?(Z|[+-]\d{2}:?\d{2})?$")
_FMT = re.compile(r"%\.(\d)f")
# bundan uzun tabloda Styler kullanılmaz (yavaşlar); tarih ve yuvarlama yine uygulanır. 14.12.2026: 2000 → 10000 (Faturalar listesi binlerce
# satır olabilir; 10.000 satır × 7 sütunun yazısı ölçümde 0,5 sn – iki haneli kuruş kuralı büyük listede de geçerli olsun)
STIL_SINIRI = 10000
UZUN_ACIKLAMA = 260
BOS = "–"


def tr_tarih(v):
    """'2026-11-12' → '12.11.2026'; başka biçimdeyse olduğu gibi."""
    s = str(v) if v is not None else ""
    return f"{s[8:10]}.{s[5:7]}.{s[0:4]}" if _ISO.match(s[:10]) and len(s) >= 10 else s


def tr_zaman(v, saniye=False):
    """'2026-12-14T18:57:48' → '14.12.2026 18:57' (saniye=True: '14.12.2026 18:57:48'); yalnız tarihse tr_tarih; başka biçimde olduğu gibi.
    Yalnız gösterim: saklanan değer değişmez (14.12.2026)."""
    s = "" if v is None else str(v).strip()
    if _ISO_ZAMAN.match(s):
        return f"{s[8:10]}.{s[5:7]}.{s[0:4]} {s[11:19] if saniye and len(s) >= 19 and s[16] == ':' else s[11:16]}"
    return tr_tarih(s)


def tr_sayi(v, hane=2):
    return f"{v:,.{hane}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def _hane(cc, sutun, tam, para):
    """Sütunun ondalık hanesi: TAM → 0, PARA → 2, '%.Nf' → N; yapılandırılmamışsa None."""
    c = cc.get(sutun)
    if c is tam:
        return 0
    if c is para:
        return 2
    try:
        m = _FMT.search(str((c or {}).get("type_config", {}).get("format") or ""))
    except AttributeError:
        m = None
    return int(m.group(1)) if m else None


def tablo_hazirla(df, cc, tam, para):
    """Gösterilecek tabloyu ve sütun ayarlarını döndürür (özgün tablo değişmez)."""
    if not isinstance(df, pd.DataFrame) or df.empty:
        return df, cc
    g, cc = df.copy(), dict(cc or {})
    gorunen = [s for s in g.columns if not (s in cc and cc[s] is None)]
    tarihler, zamanlar, bos_var = [], [], False
    for s in gorunen:
        k = g[s]
        if pd.api.types.is_bool_dtype(k):
            continue
        if pd.api.types.is_float_dtype(k):
            h = _hane(cc, s, tam, para)
            if h is not None:
                g[s] = k.round(h)
            bos_var = bos_var or bool(k.isna().any())
        elif pd.api.types.is_datetime64_any_dtype(k):
            # gerçek tarih türü (sıralama kronolojik, Excel'e tarih gider): ekranda Türkçe biçim – saatli ise gg.aa.yyyy ss:dd
            # (14.12.2026: işlem günlüğü “Zaman” metin olarak veriliyordu)
            saatli = bool(((k.dropna().dt.hour != 0) | (k.dropna().dt.minute != 0)).any())
            cc.setdefault(s, st.column_config.DatetimeColumn(format="DD.MM.YYYY HH:mm") if saatli else st.column_config.DateColumn(format="DD.MM.YYYY"))
            continue
        elif pd.api.types.is_integer_dtype(k):
            continue
        else:
            # boş metin ("") boş hücre sayılır: boşla karışık ISO sütunu da dönüşür (sınama: Ay kapanışı › Kapanış – kapanmamış ay "")
            bos_metin = k.map(lambda x: isinstance(x, str) and not x.strip())
            d = k[~bos_metin].dropna()
            iso_t = len(d) and all(isinstance(x, str) and _ISO.match(x) for x in d)
            iso_z = not iso_t and len(d) and all(isinstance(x, str) and _ISO_ZAMAN.match(x) for x in d)
            if (iso_t or iso_z) and bos_metin.any():
                g[s] = k = k.where(~bos_metin, None)
            if iso_t:
                tarihler.append(s)
                bos_var = bos_var or bool(k.isna().any())
            elif iso_z:     # tarih-saat: gg.aa.yyyy ss:dd
                zamanlar.append(s)
                bos_var = bos_var or bool(k.isna().any())
            elif k.isna().any():      # metin sütununda boş hücre: "–" doğrudan yazılır (Streamlit metinde biçimi her zaman uygulamıyor)
                g[s] = k.astype(object).where(k.notna(), BOS)
    # '%.2f' biçimli (kuruşlu) sütun varsa da yazı burada üretilir: tarayıcı biçimi "112.192,5" gibi tek ondalık gösterebiliyor
    kuruslu = any(pd.api.types.is_float_dtype(g[s]) and cc.get(s) is not tam and cc.get(s) is not para and _hane(cc, s, tam, para) is not None
                  for s in gorunen)
    # PARA sütunu olan her tabloda da: tarayıcının "localized" biçimi sondaki sıfırı atar ("501.804,6", "39.927"); kural her zaman iki
    # kuruş hanesi (kural 07.12.2026; 14.12.2026 – Arama, Faturalar, fatura ve ikaz ayrıntısı, cari karne …)
    para_var = any(cc.get(s) is para for s in gorunen)
    if (bos_var or kuruslu or para_var) and len(g) <= STIL_SINIRI:       # bütün hücrelerin yazısı burada üretilir
        bicim = {}
        for s in gorunen:
            k = g[s]
            if s in tarihler:
                bicim[s] = tr_tarih
            elif s in zamanlar:
                bicim[s] = tr_zaman
            elif pd.api.types.is_bool_dtype(k):
                continue
            elif pd.api.types.is_float_dtype(k):
                h = _hane(cc, s, tam, para)
                bicim[s] = (lambda v, h=h: tr_sayi(v, h)) if h is not None else \
                    (lambda v: tr_sayi(v, 2).rstrip("0").rstrip(",") if v != int(v) else tr_sayi(v, 0))
            elif pd.api.types.is_integer_dtype(k) and (cc.get(s) is tam or cc.get(s) is para):
                # tamsayı gelen tutar (SQLite SUM / tam lira) da PARA ise iki haneli: "39.927,00"
                bicim[s] = (lambda v: tr_sayi(v, 2)) if cc.get(s) is para else (lambda v: tr_sayi(v, 0))
        # Yazısı burada üretilen sayı sütununun ayarındaki biçim kaldırılır: Streamlit (1.67) sayı sütununda biçim varsa Styler yazısını
        # yok sayar ve kendi biçimini gösterir ("385000.00"; PARA / TAM "localized" iken "501.804,6", "39.927" – tarayıcı sınaması
        # 14.12.2026). Etiket, genişlik, yardım kalır; ortak PARA / TAM nesnesi değiştirilmez (kopya). Sıralama sayısal kalır (veri sayı).
        for s in gorunen:
            if s in bicim and s not in tarihler and s not in zamanlar and isinstance(cc.get(s), dict):
                tc = cc[s].get("type_config") or {}
                if tc.get("format") is not None:
                    cc[s] = {**cc[s], "type_config": {**tc, "format": None}}
        return g.style.format(bicim, na_rep=BOS), cc
    for s in tarihler:
        g[s] = pd.to_datetime(g[s], errors="coerce")
        cc.setdefault(s, st.column_config.DateColumn(format="DD.MM.YYYY"))
    for s in zamanlar:            # sıralama tarih-saate göre kalsın: tarih türüne çevrilip biçimlenir (saat dilimi gösterimde atılır)
        g[s] = pd.to_datetime(g[s].str[:19].str.replace("T", " "), errors="coerce", format="ISO8601")
        cc.setdefault(s, st.column_config.DatetimeColumn(format="DD.MM.YYYY HH:mm"))
    return g, cc


def iso_tarihleri_cevir(df):
    """Excel'e yazmadan önce: bütün dolu hücreleri ISO tarih (2026-10-20) ya da tarih-saat olan metin sütunu gerçek tarih türüne çevrilir
    (boş metin boş hücre olur); öbür sütunlara dokunulmaz. Biçimi ISO olup takvimde olmayan değer (2026-02-30) boş hücre olmaz, metin
    olarak kalır (not 15.12.2026). Dönen: yeni tablo (gerekmiyorsa aynı tablo)."""
    yeni = None
    for s in df.columns:
        k = df[s]
        if not (pd.api.types.is_object_dtype(k) or pd.api.types.is_string_dtype(k)):
            continue
        bos = k.map(lambda x: x is None or (isinstance(x, float) and pd.isna(x)) or (isinstance(x, str) and not x.strip()))
        d = k[~bos]
        if not len(d) or not all(isinstance(x, str) for x in d):
            continue
        if all(_ISO.match(x) for x in d):
            cevrik = pd.to_datetime(k.where(~bos, None), errors="coerce", format="%Y-%m-%d")
        elif all(_ISO_ZAMAN.match(x) for x in d):
            cevrik = pd.to_datetime(k.where(~bos, None).str[:19].str.replace("T", " "), errors="coerce", format="ISO8601")
        else:
            continue
        cevrilemeyen = ~bos & cevrik.isna()
        if cevrilemeyen.any():
            cevrik = cevrik.astype(object).where(~cevrik.isna(), None)
            cevrik[cevrilemeyen] = k[cevrilemeyen]
        if yeni is None:
            yeni = df.copy()
        yeni[s] = cevrik
    return df if yeni is None else yeni


def rapor_kunyesi():
    """Ekrandan alınan rapor / listenin altındaki satır: “Alan: ayse · 25.12.2026 14:05” (V.1.2). Kişi, düğme hazırlanırken okunur (dosya tıklanınca,
    oturum dışında üretilir). Ekran dışında (test, betik) boş. Sözleşme, makbuz gibi belgelere ve başka programa verilen aktarım dosyalarına konmaz."""
    from datetime import datetime
    try:
        from streamlit.runtime.scriptrunner import get_script_run_ctx
        if get_script_run_ctx(suppress_warning=True) is None:
            return ""
    except Exception:      # noqa: BLE001 – künye yazılamasa da rapor alınır
        return ""
    import veritabani as vt
    return f"Alan: {vt.gunluk_kullanicisi()} · {datetime.now():%d.%m.%Y %H:%M}"


def kunye_yaz(ws, kunye):
    """Künye satırı: tablonun iki satır altında ve yazdırınca sayfa altlığında."""
    if kunye:
        from openpyxl.styles import Font
        ws.cell(row=ws.max_row + 2, column=1, value=kunye).font = Font(italic=True, color="666666")
        ws.oddFooter.left.text = kunye.replace("&", "&&")


def formul_korumasi(ws):
    """Excel sayfasında "=" ile başlayan metinleri (ör. satıcının faturaya yazdığı mal adı) formül değil düz metin yapar.
    Program Excel'e hiç formül yazmaz; formül türündeki her hücre dışarıdan gelen metindir. Dönen: düzeltilen hücre sayısı."""
    n = 0
    for satir in ws.iter_rows():          # başlık satırı da: sütun adı da dışarıdan gelebilir (V.1.2)
        for hucre in satir:
            if hucre.data_type == "f":
                hucre.data_type = "s"
                n += 1
    return n


_MD_OZEL = re.compile(r"([\\`*_\[\](){}#~<>$|:!])")


def md_kacis(metin):
    """Dışarıdan gelen metni (veli adı, banka dökümü açıklaması, satıcı unvanı, dosya adı) st.markdown / st.caption içine koymadan
    önce: Markdown özel karakterleri etkisizleştirilir (bağlantı, resim, renkli yazı, başlık, LaTeX oluşturamaz), satır sonu boşluk olur.
    28.11.2026."""
    return _MD_OZEL.sub(r"\\\1", " ".join(str(metin if metin is not None else "").split()))


def excel_sayfa_adi(ad, kullanilan):
    """Excel sayfa adı: yasak işaretler ([ ] : * ? / \\ ') boşluk olur, en çok 31 harf, boşsa “Sayfa”; aynı ada (büyük / küçük harf
    farkı gözetmeden) düşen sonraki sayfa numaralanır; ad kullanilan kümesine eklenir (02.12.2026: kurum adındaki
    işaret Excel indirmeyi bozuyor, ilk 31 harfi aynı iki şirketin sayfası birbirinin üstüne yazılıyordu)."""
    temiz = re.sub(r"[\[\]:*?/\\']", " ", str(ad)).strip()[:31].strip() or "Sayfa"
    aday, ek = temiz, 2
    while aday.casefold() in kullanilan:
        aday = f"{temiz[:31 - len(str(ek)) - 1].rstrip()} {ek}"
        ek += 1
    kullanilan.add(aday.casefold())
    return aday


def _md(metin):
    return re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", html.escape(metin))


def aciklama_bol(metin):
    """Uzun açıklamayı (ilk cümle, devamı) diye böler; kısaysa (metin, None)."""
    if len(metin) <= UZUN_ACIKLAMA:
        return metin, None
    m = re.search(r"[.:;] ", metin[60:])
    if not m:
        return metin, None
    i = 60 + m.start() + 1
    return (metin[:i], metin[i:].strip()) if len(metin) - i > 80 else (metin, None)


_kuruldu = False
# Sütun ayarı nesneleri kimlikle tanınır (TAM → 0 hane, PARA → 2 hane; ikisinin içeriği aynıdır). Modül sabitidir
# 27.11.2026: önceden app.py her çalıştığında yenisini üretip ortak değişkene yazıyordu; aynı anda çalışan oturumlar birbirinin
# nesnesini görmeyip sayı biçimini kaybediyordu. app.py bu nesneleri kullanır (app.TAM is arayuz.TAM).
PARA = st.column_config.NumberColumn(format="localized")
TAM = st.column_config.NumberColumn(format="localized")
# Tam sayı sütunu binlik ayraçla (“1163” → “1.163”; 15.12.2026). Yıl, numara, kod, sıra gibi sütunlar sayı değil
# etikettir – ayraç konmaz (2026 → “2.026” olmasın); adı bu sözcüklerden birini taşıyan sütuna dokunulmaz.
# Etiket (sayı değil kimlik / yıl) sütunları binlik ayraç almaz. (15.12.2026): ad Türkçe harfsiz küçük yazılıp harf öbeklerine
# bölünür ("sozlesme_id" → sozlesme + id); kök ekiyle de eşleşir ("Yılı", "Dönemi", "Eğitim yılı", "Fiş no"). Kısa kökler (no, id, tc) tam sözcük.
_ETIKET_KOKLERI = ("yil", "donem", "numara", "kod", "sira", "vkn", "tckn", "telefon", "iban", "posta", "surum", "versiyon", "sinif", "fis",
                   "belge", "hesap", "cep", "barkod", "makbuz", "seri")
_ETIKET_TAM = ("no", "id", "tc", "nr")
_ETIKET_SOZCUKLERI = _ETIKET_KOKLERI + _ETIKET_TAM
_TR_SADE = str.maketrans("ıışğüöçâîû", "iisguocaiu")


def etiket_sutunu_mu(ad):
    """Sütun adı bir etiket (yıl, numara, kod, kimlik …) mi?"""
    import re as _re
    s = str(ad).replace("İ", "i").replace("I", "ı").lower().translate(_TR_SADE)
    parca = _re.findall(r"[a-z]+", s)
    return any(p in _ETIKET_TAM or any(p.startswith(k) for k in _ETIKET_KOKLERI) for p in parca)


def tam_sayi_bicimleri(df, column_config=None):
    """st.dataframe'e verilecek column_config: tamsayı türündeki, değeri 1.000'e ulaşan ve adı etiket sözcüğü taşımayan sütunlara TAM
    (binlik ayraç) eklenir; çağıranın verdiği ayar korunur. DataFrame değilse ayar olduğu gibi döner."""
    cc = dict(column_config or {})
    if not isinstance(df, pd.DataFrame):
        return column_config
    for s in df.columns:
        if s in cc or not pd.api.types.is_integer_dtype(df[s]) or pd.api.types.is_bool_dtype(df[s]):
            continue
        if etiket_sutunu_mu(s):
            continue
        try:
            buyuk = len(df[s]) and int(df[s].abs().max()) >= 1000
        except (TypeError, ValueError):
            buyuk = False
        if buyuk:
            cc[s] = TAM
    return cc if cc else column_config
_TAM, _PARA = TAM, PARA


def para_sutunu(baslik=None, **k):
    """st.data_editor için kuruşlu tutar sütunu: Türkçe biçim (1.450,00). Düzenlenebilir tablo tablo_hazirla'dan geçmez;
    '%.2f' biçimi orada İngilizce görünür ("1450.00"). "localized" + adım 0,01 tarayıcının dil ayarıyla (tr-TR) iki ondalık yazar."""
    k.setdefault("step", 0.01)
    return st.column_config.NumberColumn(baslik, format="localized", **k)


def miktar_sutunu(baslik=None, **k):
    """st.data_editor için miktar sütunu (kg, adet …; üç ondalığa kadar): Türkçe biçim (1,5). '%.3f' orada İngilizce görünür ve
    1,5 kg “1.500” okunur (Türkçede bin beş yüz)."""
    k.setdefault("step", 0.001)
    return st.column_config.NumberColumn(baslik, format="localized", **k)


def sayi_sutunu(baslik=None, ondalik=0, **k):
    """st.data_editor için tam ya da ondalıklı sayı / oran sütunu: Türkçe biçim (1.500 · 0,5 · 13,75). ondalik: gösterilecek hane."""
    k.setdefault("step", 10 ** -ondalik if ondalik else 1)
    return st.column_config.NumberColumn(baslik, format="localized", **k)


# ---------------------------------------------------------------- elle tutar girişi (14.12.2026, kural 07.12.2026)
# Streamlit'in sayı kutusu / sayı sütunu yazılanı tarayıcıda kendisi sayıya çevirir: "1.234,56" → 1,23 (nokta ondalık sayılır) ve ham metin
# programa hiç gelmez. Elle tutar girilen her yer bu yüzden METİN alır ve yalnız aşağıdaki kesin kuralla okur: nokta YALNIZ binlik
# konumunda (1.234 · 1.234.567,8), virgül her zaman kuruş; başka her yazım ("1.23", "12.5", "1234.56", "1.2345") reddedilir, kayıt durur,
# satır ve sütun adıyla Türkçe ileti verilir. Sessizce yanlış tutar kaydedilmez. Fazla hane yarım yukarı yuvarlanır ("12,345" → 12,35).
_TUTAR_DESENI = re.compile(r"^(\d{1,3}(?:\.\d{3})+|\d+)(?:,(\d+))?$")
TUTAR_ORNEGI = "1.234,56 ya da 1234,56"


class TutarHatasi(ValueError):
    pass


# ---------------------------------------------------------------- tutar kutusunda işlem (21.12.2026)
# "1500+250", "1200*3", "1000-150", "900/3", "(1.500,50+250)×2" yazılabilir. Güvenli ayrıştırıcı: yalnız sayı (tutar kuralıyla: nokta binlik,
# virgül kuruş), + − × ÷ (ayrıca * ve /) ve parantez. eval KULLANILMAZ; metin parçalara ayrılıp elle hesaplanır (Decimal, kuruş kaybı yok).
_ISLEMLER = {"+": "+", "-": "-", "−": "-", "–": "-", "*": "*", "×": "*", "x": None, "/": "/", "÷": "/", ":": None}
_ISLEM_SAYI = re.compile(r"\d[\d.]*(?:,\d+)?")
IFADE_EN_UZUN = 120


def ifade_mi(s):
    """Metin bir işlem mi (baştaki eksi işareti dışında + − × ÷ * / ya da parantez içeriyor mu)?"""
    s = str(s or "").replace(" ", "").replace("\u00a0", "")
    govde = s[1:] if s[:1] in "-−" else s
    return any(c in govde for c in "+-−–*×/÷()")


def ifade_hesapla(s):
    """'1.500,50+250' → Decimal('1750.50'). Yalnız sayı, + − × ÷ * / ve parantez; başka her şey TutarHatasi. eval yok."""
    from decimal import Decimal, DivisionByZero, InvalidOperation, localcontext
    metin = str(s or "").replace("\u00a0", "").replace(" ", "")
    if len(metin) > IFADE_EN_UZUN:
        raise TutarHatasi("İşlem çok uzun.")
    parcalar, i = [], 0
    while i < len(metin):
        c = metin[i]
        m = _ISLEM_SAYI.match(metin, i)
        if m:
            sayi = m.group(0)
            t = _TUTAR_DESENI.match(sayi)
            if not t:
                raise TutarHatasi(f"“{sayi}” okunamadı: kuruşu virgülle, binliği noktayla yazın (ör. {TUTAR_ORNEGI}).")
            parcalar.append(("s", Decimal(t.group(1).replace(".", "") + ("." + t.group(2) if t.group(2) else ""))))
            i = m.end()
        elif _ISLEMLER.get(c):
            parcalar.append(("i", _ISLEMLER[c]))
            i += 1
        elif c in "()":
            parcalar.append(("p", c))
            i += 1
        else:
            raise TutarHatasi(f"“{c}” kullanılamaz: işlemde yalnız sayı, + − × ÷ ve parantez yazılır.")
    konum = [0]

    def bak():
        return parcalar[konum[0]] if konum[0] < len(parcalar) else (None, None)

    def al():
        p = bak()
        konum[0] += 1
        return p

    def ifade(derinlik):
        deger = terim(derinlik)
        while bak() in (("i", "+"), ("i", "-")):
            _, op = al()
            sag = terim(derinlik)
            deger = deger + sag if op == "+" else deger - sag
        return deger

    def terim(derinlik):
        deger = carpan(derinlik)
        while bak() in (("i", "*"), ("i", "/")):
            _, op = al()
            sag = carpan(derinlik)
            if op == "*":
                deger = deger * sag
            else:
                if sag == 0:
                    raise TutarHatasi("Sıfıra bölünemez.")
                deger = deger / sag
        return deger

    def carpan(derinlik):
        if derinlik > 20:
            raise TutarHatasi("İşlemde çok fazla iç içe parantez var.")
        tur, d = al()
        if tur == "s":
            return d
        if (tur, d) == ("i", "-"):
            return -carpan(derinlik + 1)
        if (tur, d) == ("i", "+"):
            return carpan(derinlik + 1)
        if (tur, d) == ("p", "("):
            deger = ifade(derinlik + 1)
            if al() != ("p", ")"):
                raise TutarHatasi("Parantez kapanmamış.")
            return deger
        raise TutarHatasi("İşlem eksik ya da yanlış yazılmış (ör. 1.500,50+250).")

    with localcontext() as ctx:
        ctx.prec = 34
        try:
            sonuc = ifade(0)
        except (InvalidOperation, DivisionByZero):
            raise TutarHatasi("İşlem hesaplanamadı.") from None
    if konum[0] != len(parcalar):
        raise TutarHatasi("İşlem eksik ya da yanlış yazılmış (ör. 1.500,50+250).")
    return sonuc


def tutar_coz(ham, eksi=False, ondalik=2):
    """Elle yazılan tutar → Decimal (ondalik haneye yarım yukarı yuvarlı) ya da None (boş). Okunamazsa TutarHatasi (örnekli Türkçe ileti).
    Baştaki / sondaki boşluk, “TL” ve “₺” hoş görülür; eksi yalnız eksi=True alanda."""
    from decimal import ROUND_HALF_UP, Decimal
    if ham is None or (isinstance(ham, float) and ham != ham):
        return None
    if isinstance(ham, bool):
        raise TutarHatasi(f"“{ham}” bir tutar değil.")
    if isinstance(ham, (int, float)):             # programın kendi yazdığı sayı (metne çevrilmemiş hücre)
        d = Decimal(repr(float(ham))) if isinstance(ham, float) else Decimal(ham)
    else:
        s = str(ham).replace("\u00a0", " ").strip()
        for ek in ("TL", "tl", "Tl", "TRY", "₺"):
            if s.endswith(ek):
                s = s[: -len(ek)].strip()
            if s.startswith(ek):
                s = s[len(ek):].strip()
        s = s.replace(" ", "")
        if not s:
            return None
        if ifade_mi(s):                          # 2.7: "1500+250" gibi işlem – sonucu tutar olur
            try:
                d = ifade_hesapla(s)
            except TutarHatasi as e:
                raise TutarHatasi(f"“{str(ham).strip()}” hesaplanamadı: {e}") from None
        else:
            isaret = 1
            if s.startswith("-"):
                isaret, s = -1, s[1:]
            m = _TUTAR_DESENI.match(s)
            if not m:
                raise TutarHatasi(f"“{str(ham).strip()}” okunamadı: kuruşu virgülle, binliği noktayla yazın (ör. {TUTAR_ORNEGI}); nokta yalnız "
                                  "binlik ayıracıdır.")
            d = isaret * Decimal(m.group(1).replace(".", "") + ("." + m.group(2) if m.group(2) else ""))
    if d < 0 and not eksi:
        raise TutarHatasi(f"“{str(ham).strip()}”: bu alana eksi tutar yazılmaz.")
    d = d.quantize(Decimal(1).scaleb(-ondalik), rounding=ROUND_HALF_UP)
    if abs(d) >= Decimal(10) ** 13:
        raise TutarHatasi(f"“{str(ham).strip()}”: tutar çok büyük.")
    return d


def tutar_kurus(ham, eksi=False):
    """Elle yazılan tutar → kuruş (int) ya da None (boş); okunamazsa TutarHatasi."""
    d = tutar_coz(ham, eksi)
    return None if d is None else int(d * 100)


def tutar_metni(v, ondalik=2):
    """Hücrede gösterilecek tutar: 1234.5 → '1.234,50'; birim fiyatta (ondalik > 2) en az iki, en çok `ondalik` hane. Boş → ''."""
    if v is None or (isinstance(v, float) and v != v) or (isinstance(v, str) and not v.strip()):
        return ""
    if isinstance(v, str):
        try:
            v = tutar_coz(v, eksi=True, ondalik=ondalik)
        except TutarHatasi:
            return v
    y = tr_sayi(float(v), ondalik)
    if ondalik > 2:
        tam, _, kesir = y.partition(",")
        kesir = kesir.rstrip("0")
        y = tam + "," + kesir.ljust(2, "0")
    return y


def tutar_duzenle(veri, sutunlar, *, eksi=(), ondalik=None, column_config=None, **k):
    """st.data_editor; `sutunlar` (TL tutarı / birim fiyat) METİN hücre olarak gösterilir ve kesin kuralla okunur.
    eksi: eksi tutar kabul eden sütunlar; ondalik: {sütun: hane} (birim fiyatta 5'e kadar; varsayılan 2).
    Dönen: (tablo – tutar sütunları TL sayı ya da None (boş hücre), hatalar – ['2. satır, “Borç”: …']). Hata varsa ileti tablonun altında
    gösterilir; çağıran kaydı DURDURUR. Kayıttan sonra hücre biçimli görünsün diye çağıranın anahtarı kayıtta değişmelidir (G() / sayaç)."""
    ondalik = ondalik or {}
    g = veri.copy()
    cc = dict(column_config or {})
    for s in sutunlar:
        g[s] = [tutar_metni(v, ondalik.get(s, 2)) for v in g[s]]
        g[s] = g[s].astype(object)
        eski = cc.get(s) if isinstance(cc.get(s), dict) else {}
        cc[s] = st.column_config.TextColumn(
            eski.get("label"), width=eski.get("width"), required=eski.get("required"), disabled=eski.get("disabled"), default="",
            help=eski.get("help") or f"Tutarı {TUTAR_ORNEGI} biçiminde yazın: nokta binlik, virgül kuruş ayracıdır.")
        # İstemci tarafı desen (validate) YOK: tarayıcı uymayan yazımı sessizce eski değere döndürüyor, ileti çıkmıyordu (sınama
        # 15.12.2026). Her yazım Python'a gelir; tutar_tablosu_oku satır / sütun adıyla iletir, kayıt durur.
        if eski.get("alignment") is None:
            cc[s]["alignment"] = "right"
    k.setdefault("placeholder", "")            # boş hücre boş görünsün (gri “None” değil)
    dz = st.data_editor(g, column_config=cc, **k)
    sonuc, hatalar = tutar_tablosu_oku(dz, sutunlar, eksi=eksi, ondalik=ondalik)
    if hatalar:
        st.error(tutar_hata_metni(hatalar))
    return sonuc, hatalar


def tutar_hata_metni(hatalar, en_cok=12):
    """Okunamayan tutarların ekran iletisi (Markdown). Her madde “- ” ile başlar; maddenin kendisi “2. satır” diye başladığından nokta
    kaçışlanır (“2\\.”) – yoksa Markdown iç içe numaralı liste kurar ve satır numarası yeniden sayılır (not 15.12.2026). Kullanıcının
    yazdığı metin md_kacis'ten geçer (bağlantı / vurgu oluşmaz)."""
    import re as _re
    maddeler = [_re.sub(r"^(\d+)\.", r"\1\\.", md_kacis(str(h))) for h in hatalar[:en_cok]]
    if len(hatalar) > en_cok:
        maddeler.append(f"… ve {len(hatalar) - en_cok} hücre daha")
    return "Kaydedilmedi – şu tutarlar okunamadı:\n\n" + "\n".join(f"- {m}" for m in maddeler)


def tutar_tablosu_oku(df, sutunlar, eksi=(), ondalik=None):
    """Metin tutar hücrelerini okur: (tablo – TL sayı / None, hatalar). Okunamayan hücre None olur ve hatalara yazılır."""
    ondalik = ondalik or {}
    g = df.copy()
    hatalar = []
    for s in sutunlar:
        degerler = []
        for sira, v in enumerate(g[s], start=1):
            try:
                d = tutar_coz(v, eksi=s in eksi, ondalik=ondalik.get(s, 2))
                degerler.append(None if d is None else float(d))
            except TutarHatasi as e:
                degerler.append(None)
                hatalar.append(f"{sira}. satır, “{s}”: {e}")
        g[s] = pd.Series(degerler, index=g.index, dtype=object)
    return g, hatalar


def ifade_sonucunu_yaz(anahtar, ondalik=2):
    """Tutar kutusunun on_change'i (2.7): kutuya işlem yazılmışsa (1500+250) kutudan çıkınca sonucu (1.750,00) kutuya yazar.
    İşlem geçersizse kutu olduğu gibi kalır; ileti kutunun altında çağıranın tutar okumasından gelir."""
    v = st.session_state.get(anahtar)
    if isinstance(v, str) and ifade_mi(v):
        try:
            st.session_state[anahtar] = tutar_metni(tutar_coz(v, eksi=True, ondalik=ondalik), ondalik)
        except TutarHatasi:
            pass


def form_icinde(kap):
    """Kutu bir st.form'un içine mi çiziliyor? (Streamlit formda on_change'e izin vermez.)"""
    try:
        from streamlit.elements.lib.form_utils import is_in_form
        return is_in_form(kap if isinstance(kap, DeltaGenerator) else st._main)
    except Exception:
        return False


def tutar_kutusu(kap, etiket, deger=None, eksi=False, ondalik=2, **k):
    """Tek tutar kutusu (st.number_input yerine; telefonda da aynı kural). deger: TL. Dönen: (TL Decimal ya da None, hata metni ya da None).
    Hata varsa kutunun altında kırmızı yazılır; çağıran kaydı durdurur."""
    k.setdefault("placeholder", "0,00")
    deger0 = tutar_metni(deger, ondalik) if deger not in (None, 0, 0.0) else ""
    # st.form içinde yalnız gönder düğmesi on_change alabilir (V.1.1.4, Personel sayfası çöküyordu); formda tutar kuralı gönderilince
    # aşağıdaki tutar_coz ile uygulanır, yalnız "1500+250" sonucunu kutuya yazma adımı olmaz
    if k.get("key") and not form_icinde(kap):
        k.setdefault("on_change", ifade_sonucunu_yaz)
        k.setdefault("args", (k["key"], ondalik))
        if k["key"] in st.session_state:        # değer kutunun durumundan gelir (işlemin sonucu yazılınca uyarı çıkmasın)
            deger0 = ""
    ham = kap.text_input(etiket, value=deger0, **k)
    try:
        return tutar_coz(ham, eksi=eksi, ondalik=ondalik), None
    except TutarHatasi as e:
        kap.caption(f":red[{e}]")
        return None, str(e)


# ---------------------------------------------------------------- miktar girişi (V.1.2): sayı kutusu “1.200”ü tarayıcıda 1,2 yapıyordu
MIKTAR_ORNEGI = "ör. 1.200 ya da 1,5"


def miktar_coz(ham):
    """Yazılan miktar → Decimal ya da None (boş). Tek kural dosya_aktar.ondalik(miktar=True): nokta binlik, virgül ondalık; “1.5” reddedilir."""
    import dosya_aktar as da
    if ham is None or (isinstance(ham, float) and ham != ham) or (isinstance(ham, str) and not ham.strip()):
        return None
    try:
        v = da.ondalik(ham, miktar=True)
    except (ValueError, ArithmeticError):
        raise TutarHatasi(f"“{str(ham).strip()}” okunamadı. {da.MIKTAR_ILETISI}") from None
    if v < 0:
        raise TutarHatasi("Miktar eksi olamaz.")
    return v


def miktar_metni(v):
    """1200.5 → '1.200,5'; 1.0 → '1'; boş → ''. En çok üç hane."""
    if v is None or (isinstance(v, float) and v != v) or (isinstance(v, str) and not v.strip()):
        return ""
    if isinstance(v, str):
        return v
    s = tr_sayi(float(v), 3)
    return s.rstrip("0").rstrip(",") if "," in s else s


def miktar_kutusu(kap, etiket, deger=None, tam=False, **k):
    """Tek miktar kutusu (st.number_input yerine; telefonda da aynı). tam=True: yalnız tam sayı (adet). Dönen: (Decimal ya da None, hata ya da None);
    hata kutunun altında yazar, çağıran kaydı durdurur."""
    k.setdefault("placeholder", "0")
    ham = kap.text_input(etiket, value="" if k.get("key") in st.session_state else miktar_metni(deger), **k)
    try:
        v = miktar_coz(ham)
        if tam and v is not None and v != int(v):
            raise TutarHatasi("Adet tam sayı olmalı.")
        return v, None
    except TutarHatasi as e:
        kap.caption(f":red[{e}]")
        return None, str(e)


def miktar_duzenle(veri, sutunlar, *, column_config=None, **k):
    """st.data_editor; `sutunlar` METİN hücredir ve miktar kuralıyla okunur. Dönen: (tablo – float ya da None, hatalar). Hata varsa ileti tablonun
    altındadır; çağıran kaydı durdurur."""
    g, cc = veri.copy(), dict(column_config or {})
    for s in sutunlar:
        g[s] = pd.Series([miktar_metni(v) for v in g[s]], index=g.index, dtype=object)
        eski = cc.get(s) if isinstance(cc.get(s), dict) else {}
        cc[s] = st.column_config.TextColumn(eski.get("label"), disabled=eski.get("disabled"), default="",
                                            help=eski.get("help") or f"Nokta binlik, virgül ondalık ({MIKTAR_ORNEGI}).")
        cc[s]["alignment"] = "right"
    k.setdefault("placeholder", "")
    return miktar_tablosu_oku(st.data_editor(g, column_config=cc, **k), sutunlar)


def miktar_tablosu_oku(df, sutunlar):
    g, hatalar = df.copy(), []
    for s in sutunlar:
        degerler = []
        for sira, v in enumerate(g[s], start=1):
            try:
                x = miktar_coz(v)
                degerler.append(None if x is None else float(x))
            except TutarHatasi as e:
                degerler.append(None)
                hatalar.append(f"{sira}. satır, “{s}”: {e}")
        g[s] = pd.Series(degerler, index=g.index, dtype=object)
    if hatalar:
        st.error(tutar_hata_metni(hatalar).replace("şu tutarlar", "şu miktarlar"))
    return g, hatalar


HATA_ILETISI = ("Bu sayfa açılırken beklenmeyen bir hata oluştu. Verileriniz etkilenmedi. Sayfayı yenileyin ya da başka bir sayfaya geçip "
                "geri dönün. Sorun sürerse program klasöründeki Sistem\\veri\\program.log dosyasıyla destek hattına bildirin.")


# ---- ortak tarih kutusu (V.1.1.7)
# Streamlit'te sınır dışı yazılan gün sunucuya hiç gitmiyor: kutu kızarıyor, kayıt kutunun son geçerli gününe yapılıyordu. Kutuya sınır
# verilmez; ekranda yazan gün her zaman sunucuya gelir, sınır burada denetlenir. Sınır dışı gün varken bu sayfada kayıt yapılmaz.
_TARIH_ALT, _TARIH_UST = _date(1, 1, 1), _date(9999, 12, 31)
_TARIH_ENGEL = "_tarih_engeli"


def _gun_yaz(t):
    return f"{t.day:02d}.{t.month:02d}.{t.year:04d}"


def _on_yil(t, yon):
    """Sınır verilmeyen kutunun sınırı: başlangıç gününden 10 yıl öncesi / sonrası (Streamlit'in kendi kuralı)."""
    try:
        return t.replace(year=t.year + 10 * yon)
    except ValueError:          # 29 Şubat
        return t.replace(year=t.year + 10 * yon, day=28)


def tarih_siniri_iletisi(etiket, gun, en_erken, en_gec):
    """Sınır dışı günün Türkçe iletisi; gün sınırlar içindeyse None."""
    if gun is None or (en_erken <= gun <= en_gec):
        return None
    ad = md_kacis(str(etiket or "Tarih").rstrip(" *"))
    ne = f"en geç {_gun_yaz(en_gec)} olabilir" if gun > en_gec else f"en erken {_gun_yaz(en_erken)} olabilir"
    return f"“{ad}” kutusunda {_gun_yaz(gun)} yazıyor; bu tarih {ne}. Tarihi düzeltin; düzeltilene kadar kayıt yapılmaz."


def tarih_engeli():
    """Bu sayfada sınır dışı gün yazan tarih kutusu varsa iletisi, yoksa None. Kaydetme bununla durur (kys.dene ve kendi düğmesiyle
    kaydeden yerler)."""
    d = st.session_state.get(_TARIH_ENGEL) or {}
    return " ".join(dict.fromkeys(d.values())) or None


def tarih_engelini_sifirla():
    """Sayfa baştan çizilirken (app.py): listeye yalnız bu çizimdeki kutular yazılır."""
    st.session_state.pop(_TARIH_ENGEL, None)


def _tarih_kutusu(asil):
    def date_input(self, label, value="today", min_value=None, max_value=None, key=None, *a, **k):
        bugun = _date.today()
        gun = lambda x: None if x is None else bugun if x == "today" else x.date() if isinstance(x, _datetime) else x
        verilen = [gun(x) for x in value] if isinstance(value, (list, tuple)) else [gun(value)]
        baslar = [x for x in verilen if x is not None] or [bugun]
        alt_, ust_ = gun(min_value) or _on_yil(min(baslar), -1), gun(max_value) or _on_yil(max(baslar), 1)
        sonuc = asil(self, label, value, _TARIH_ALT, _TARIH_UST, key, *a, **k)      # sıra Streamlit'in imzasındaki gibi
        gunler = list(sonuc) if isinstance(sonuc, (list, tuple)) else [sonuc]
        iletiler = [] if k.get("disabled") else [m for m in (tarih_siniri_iletisi(label, x, alt_, ust_) for x in gunler) if m]
        engel, ad = dict(st.session_state.get(_TARIH_ENGEL) or {}), key or label
        if iletiler:
            self.error(iletiler[0])
            engel[ad] = iletiler[0]
            st.session_state[_TARIH_ENGEL] = engel
        elif ad in engel:
            del engel[ad]
            st.session_state[_TARIH_ENGEL] = engel
        if not iletiler:
            return sonuc
        gunler = [None if x is None else min(max(x, alt_), ust_) for x in gunler]        # sayfa hesabı bozulmasın; kayıt zaten durur
        return tuple(gunler) if isinstance(sonuc, (list, tuple)) else gunler[0]
    return date_input


def tablo_tarih_sinirlari(k):
    """st.data_editor ayarlarındaki tarih sütunlarının sınırı ayardan çıkarılır (tarayıcı sınır dışı yazımı sunucuya göndermiyor) ve
    burada denetlenir (V.1.2). Dönen: (yeni ayarlar, {sütun: (en erken, en geç)}). Sınır verilmeyen sütun: 1950 – bugünden 10 yıl sonrası."""
    cc, sinir = dict(k.get("column_config") or {}), {}
    if k.get("disabled") is True:
        return k, sinir
    kapali = set(k.get("disabled") or []) if isinstance(k.get("disabled"), (list, tuple, set)) else set()
    for s, c in cc.items():
        tc = (c.get("type_config") or {}) if isinstance(c, dict) else {}
        if tc.get("type") != "date" or s in kapali or c.get("disabled"):
            continue
        en = [_date.fromisoformat(str(tc[a])[:10]) if tc.get(a) else None for a in ("min_value", "max_value")]
        sinir[s] = (en[0] or _date(1950, 1, 1), en[1] or _on_yil(_date.today(), 1), c.get("label") or s)
        cc[s] = {**c, "type_config": {**tc, "min_value": None, "max_value": None}}
    return ({**k, "column_config": cc} if sinir else k), sinir


def tablo_tarih_denetle(sonuc, sinirlar, k):
    """Tablodaki sınır dışı günler satır numarasıyla tablonun altına yazılır ve bu sayfada kaydetme durur (tarih_engeli)."""
    if not sinirlar or not isinstance(sonuc, pd.DataFrame):
        return sonuc
    iletiler = []
    for s, (alt_, ust_, ad) in sinirlar.items():
        for i, x in enumerate(sonuc[s] if s in sonuc.columns else [], 1):
            if x is None or (not isinstance(x, str) and pd.isna(x)) or not str(x).strip():
                continue
            try:
                m = tarih_siniri_iletisi(ad, _date.fromisoformat(str(x)[:10]), alt_, ust_)
            except ValueError:
                m = f"“{ad}” sütunundaki tarih okunamadı. Tarihi düzeltin; düzeltilene kadar kayıt yapılmaz."
            if m:
                iletiler.append(f"{i}. satır, " + m.replace("” kutusunda ", "” sütununda "))
    if iletiler:
        st.error("  \n".join(re.sub(r"^(\d+)\.", r"\1\\.", x) for x in iletiler[:12]))
        st.session_state[_TARIH_ENGEL] = {**(st.session_state.get(_TARIH_ENGEL) or {}), f"tablo|{k.get('key')}": " ".join(iletiler[:12])}
    return sonuc


# Yarım tarih (gün / ay / yıl eksik ya da yıl dört hane değil) sunucuya gitmez; kutudan çıkınca önceki gün geri gelir. Kaydet'e doğrudan
# basılırsa ekranda yarım tarih dururken önceki güne kayıt olurdu: düğme basışı durdurulur ve ne yapılacağı yazılır.
TARIH_JS = """<script>
(function () {
  if (window.__mabTarih) return; window.__mabTarih = true;
  var KUTU = '[data-testid="stDateInputField"]', dolu = null, durdur = 0;
  function parca(k) { return Array.prototype.slice.call(k.querySelectorAll('[role="spinbutton"]')); }
  function bos(p) { return !p.hasAttribute('aria-valuenow') || p.hasAttribute('data-placeholder') || p.getAttribute('aria-valuetext') === 'Empty'; }
  function metin(k) { return parca(k).map(function (p) { return p.textContent; }).join('.'); }
  function yarim(k) {
    var ps = parca(k); if (!ps.length) return false;
    var b = ps.filter(bos).length;
    if (b === ps.length) return !!(dolu && dolu.kutu === k && !dolu.silinir);
    if (b) return true;
    return ps.some(function (p) { return p.getAttribute('data-type') === 'year' && +p.getAttribute('aria-valuenow') < 1000; });
  }
  function yaz(k, m) {
    var e = document.getElementById('mab-tarih-uyari');
    if (!e) { e = document.createElement('div'); e.id = 'mab-tarih-uyari'; e.setAttribute('role', 'alert');
      e.style.cssText = 'position:fixed;z-index:100001;max-width:340px;background:#fdecea;border:1px solid #c62828;border-radius:8px;padding:10px 14px;' +
        'font:14px sans-serif;color:#7f1d1d;box-shadow:0 4px 16px rgba(0,0,0,.18)'; document.body.appendChild(e); }
    var r = k.getBoundingClientRect(); e.textContent = m;
    e.style.left = Math.max(8, Math.min(r.left, window.innerWidth - 356)) + 'px';
    e.style.top = Math.max(8, r.top - e.offsetHeight - 8) + 'px';
    clearTimeout(e.__z); e.__z = setTimeout(function () { e.remove(); }, 8000);
  }
  document.addEventListener('focusin', function (o) {
    var k = o.target.closest && o.target.closest(KUTU);
    if (k && (!dolu || dolu.kutu !== k)) dolu = parca(k).some(bos) ? null : { kutu: k, metin: metin(k), silinir: !!k.querySelector('[data-testid="stDateInputClearButton"]') };
  }, true);
  document.addEventListener('focusout', function (o) {
    var k = o.target.closest && o.target.closest(KUTU);
    if (!k || (o.relatedTarget && k.contains(o.relatedTarget))) return;
    var y = yarim(k), d = dolu; dolu = null;
    if (y) yaz(k, d && d.kutu === k ? 'Tarih tam yazılmadı; önceki gün (' + d.metin + ') geri geldi. Gün, ay ve yılı (dört hane) yazın.'
                                    : 'Tarih tam yazılmadı. Gün, ay ve yılı (dört hane) yazın.');
  }, true);
  function dugme(o) {
    var b = o.target.closest && o.target.closest('button'); if (!b || b.getAttribute('role') === 'tab') return;
    if (Date.now() < durdur) { o.preventDefault(); o.stopImmediatePropagation(); return; }
    var k = document.activeElement && document.activeElement.closest && document.activeElement.closest(KUTU);
    if (!k || k.contains(b) || b.closest('[data-testid="stDateInputCalendar"]') || !yarim(k)) return;
    o.preventDefault(); o.stopImmediatePropagation(); durdur = Date.now() + 700;
    yaz(k, 'Tarih tam yazılmadı: işlem yapılmadı. Gün, ay ve yılı (dört hane) yazıp yeniden basın.');
  }
  ['pointerdown', 'mousedown', 'pointerup', 'mouseup', 'touchstart', 'click'].forEach(function (t) { document.addEventListener(t, dugme, { capture: true, passive: false }); });
})();
</script>"""


def sabit_yazisi(df, cc):
    """Streamlit yerinde kalan (pinned) sütunun yazısını %60 örtüyle çizer: olağan yazı rengiyle kontrast 4,5'in altına iner. Tam siyah /
    beyaz verilince Açık'ta 5,7, Koyu'da 7'nin üstünde kalır (V.1.2)."""
    sutunlar = [s for s, a in (cc or {}).items() if isinstance(a, dict) and a.get("pinned")]
    stil = df if hasattr(df, "set_properties") else (df.style if isinstance(df, pd.DataFrame) and len(df) <= STIL_SINIRI else None)
    if not sutunlar or stil is None:
        return df
    import tema
    return stil.set_properties(subset=[s for s in sutunlar if s in stil.data.columns], color=tema.renk("#000000", "#ffffff"))


def sira_bekleme_ayari():
    """Aynı anda çok kullanıcı (24.12.2026; 30 oturumluk yük testi): Python'da bir anda tek iş parçacığı yürür. SQLite her satır okuyuşunda
    sırayı bırakır; başka sayfa da hesaplanıyorsa sıranın geri gelmesi Windows'un 15 ms'lik saatine takılır ve 1.000 satırlık okuma saniyeler
    sürer. Geçiş süresi 1 ms yapılır, Windows'tan bu süreç için 1 ms'lik saat istenir (pencere simge durumundayken de). 1 ms'nin altı
    verilmez: Windows'ta 0'a yuvarlanır, bekleyenler işlemciyi boşuna döndürür. Yalnız hız ayarıdır; süreç kapanınca kendiliğinden kalkar."""
    import sys
    sys.setswitchinterval(0.001)
    if sys.platform != "win32":
        return
    try:
        import ctypes

        class Guc(ctypes.Structure):
            _fields_ = [("surum", ctypes.c_ulong), ("denetim", ctypes.c_ulong), ("durum", ctypes.c_ulong)]
        cekirdek = ctypes.WinDLL("kernel32")
        cekirdek.GetCurrentProcess.restype = ctypes.c_void_p
        cekirdek.SetProcessInformation.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p, ctypes.c_ulong]
        g = Guc(1, 4, 0)           # ProcessPowerThrottling kapalı
        cekirdek.SetProcessInformation(cekirdek.GetCurrentProcess(), 4, ctypes.byref(g), ctypes.sizeof(g))
        ctypes.WinDLL("winmm").timeBeginPeriod(1)
    except (OSError, AttributeError):       # ayar verilemezse program eskisi gibi çalışır
        pass


SAYFA_PAYI = 2.0         # sn: bundan uzun süren sayfa (belge okuma, toplu dosya, planlama) sırayı tutmaz; öbür sayfalar onu beklemez
SAYFA_BEKLEME = 20.0     # sn: sıra ne olursa olsun bundan uzun beklenmez
BELLEK_ARALIGI = 60.0    # sn: tam bellek temizliği bekleyen sayfa yokken en erken bu aralıkla, bekleyen varken üç katı aralıkla
_SIRA_KILIDI = threading.Lock()
_SAYFA_BEKLEYEN, _SAYFA_YURUYEN = [], {}         # bekleyen: [Event] geliş sırasıyla; yürüyen: {Event: başlama anı}
_SON_TEMIZLIK = [None]


@contextlib.contextmanager
def sayfa_sirasi():
    """Sayfalar geliş sırasıyla birer birer hesaplanır (24.12.2026; 30 oturumluk yük testi). Python bir anda tek iş parçacığı yürüttüğü için
    on sayfayı birlikte hesaplamak hiçbirini hızlandırmıyor, hepsi her satır okuyuşunda birbirini bekleyerek katlanarak yavaşlıyordu.
    Sıra yalnız hesap içindir: veritabanı kuralları ve kilitleri değişmez, hiçbir işlem reddedilmez. Yalnız sıranın başındaki uyandırılır."""
    ben = threading.Event()
    son = time.monotonic() + SAYFA_BEKLEME
    with _SIRA_KILIDI:
        _SAYFA_BEKLEYEN.append(ben)
    try:
        while True:
            with _SIRA_KILIDI:
                simdi = time.monotonic()
                bas = _SAYFA_BEKLEYEN[0] is ben
                kalan = max((t + SAYFA_PAYI - simdi for t in _SAYFA_YURUYEN.values()), default=0) if bas else son - simdi
                if simdi >= son or (bas and kalan <= 0):
                    _SAYFA_YURUYEN[ben] = simdi
                    break
                ben.clear()
            ben.wait(max(0.001, min(son - simdi, kalan)))
    finally:
        with _SIRA_KILIDI:
            _SAYFA_BEKLEYEN.remove(ben)
            if _SAYFA_BEKLEYEN:
                _SAYFA_BEKLEYEN[0].set()         # yeni baş, yürüyenin payını beklemeye başlar
    try:
        yield
    finally:
        with _SIRA_KILIDI:
            _SAYFA_YURUYEN.pop(ben, None)
            if _SAYFA_BEKLEYEN:
                _SAYFA_BEKLEYEN[0].set()


def bellek_temizligi():
    """Streamlit her tıklamadan sonra tam bellek temizliği yapıyordu; 30 oturumda sunucunun zamanının yarısından çoğu buna gidiyordu
    (24.12.2026). Ayar kapatıldı (config.toml, postScriptGC); temizlik burada aralıklı yapılır. İlk sayfadan sonra bellekte sürekli duran
    program kodu temizlik taramasının dışında bırakılır. Python'un kendi temizliği ayrıca sürer."""
    with _SIRA_KILIDI:
        simdi, son, bekleyen = time.monotonic(), _SON_TEMIZLIK[0], bool(_SAYFA_BEKLEYEN)
        if son is not None and simdi - son < BELLEK_ARALIGI * (3 if bekleyen else 1):
            return
        _SON_TEMIZLIK[0] = simdi
    gc.collect()
    if son is None:
        gc.freeze()


_YAZIM = threading.local()      # .acik: bu sayfa çalışmasında kayıt sürüyor ya da yapıldı; .dugmeler: bu çalışmayı başlatan tıklamalar
_YAZAN = {}                     # oturum → Event: o oturumun kaydı sürüyor (Event kayıt işlenince kurulur)
_KAYDEDEN = {}                  # oturum → kaydı yapan düğme kimlikleri; kayıttan sonraki ilk sayfa bitene kadar
KAYIT_BEKLEME = 180.0           # sn: aynı oturumun yeni sayfası, süren kaydı en çok bu kadar bekler


def _oturum_no():
    try:
        from streamlit.runtime.scriptrunner import get_script_run_ctx
        c = get_script_run_ctx(suppress_warning=True)
        return c.session_id if c else None
    except Exception:  # noqa: BLE001 – sayfa dışı kullanım (testler, araçlar)
        return None


def _yazim_bitti():
    """Bu sayfanın kaydı işlendi (ya da yapılamadı): aynı oturumun bekleyen sayfası yürür."""
    no, _YAZIM.acik, _YAZIM.oturum = getattr(_YAZIM, "oturum", None), False, None
    if no is not None:
        with _SIRA_KILIDI:
            olay = _YAZAN.pop(no, None)
        if olay is not None:
            olay.set()


def kesilmez(asil):
    """dene() için (24.12.2026): çift tıklama aynı kaydı iki kez yazmasın. Streamlit yeni tıklamada eski sayfayı ilk fırsatta keser ve yenisini
    onu beklemeden başlatır; kayıt yavaşsa ikinci tıklama, düğme daha yenilenmeden aynı kaydı yeniden yazabiliyordu. Kayıt başladıktan sonra
    sayfa kesilmez; aynı oturumun yeni sayfası kaydın sonucu işlenene kadar bekler (_kayit_bekle) ve aynı düğmenin tıklaması düşer.
    Öbür oturumlar beklemez. Kayıt yapılamadıysa her şey eskisi gibidir."""
    @functools.wraps(asil)
    def dene(*a, **k):
        if not k.get("yazma", True) or getattr(_YAZIM, "acik", False):
            return asil(*a, **k)
        no = _oturum_no()
        if no is not None:
            with _SIRA_KILIDI:
                _YAZAN[no] = threading.Event()
            _YAZIM.oturum = no
        tamam = False
        try:
            if no is not None:
                st.session_state.get("_kayit_oncesi")     # daha yeni bir tıklama geldiyse bu sayfa burada, hiçbir şey yazmadan durur
            _YAZIM.acik = True
            sonuc = asil(*a, **k)
            tamam = sonuc[0]
            if tamam and no is not None:
                with _SIRA_KILIDI:
                    _KAYDEDEN[no] = _KAYDEDEN.get(no, frozenset()) | getattr(_YAZIM, "dugmeler", frozenset())
            return sonuc
        finally:
            if not tamam:
                _yazim_bitti()
    return dene


def _tiklamalar(veri):
    w = getattr(veri, "widget_states", None)
    return frozenset(x.id for x in w.widgets if x.WhichOneof("value") == "trigger_value" and x.trigger_value) if w is not None else frozenset()


def _ikinci_tiklamayi_dus(no, veri):
    """Kayıt sürerken ya da ekran yenilenmeden aynı düğmeye yeniden basılmışsa o tıklama yok sayılır; öbür girişler kalır."""
    ayni = _KAYDEDEN.get(no, frozenset()) & _tiklamalar(veri)
    if not ayni:
        return veri
    import dataclasses
    w = type(veri.widget_states)()
    w.widgets.extend(x for x in veri.widget_states.widgets if x.id not in ayni)
    return dataclasses.replace(veri, widget_states=w)


def _kesme(asil):
    @functools.wraps(asil)
    def _maybe_handle_execution_control_request(self):
        if getattr(_YAZIM, "acik", False) and self._is_in_script_thread():
            return None
        return asil(self)
    return _maybe_handle_execution_control_request


def _kendi_yenilemesi(asil):
    @functools.wraps(asil)
    def _force_yield_point(*a, **k):
        _yazim_bitti()              # sayfanın kendi st.rerun / st.switch_page çağrısı: kaydın sonucu işlendi
        return asil(*a, **k)
    return _force_yield_point


def _sirali(asil):
    """Sayfanın bütün çalışması (giriş denetimi ve menü dahil) sayfa_sirasi içinde yürür; aynı oturumun kaydı sürüyorsa önce o beklenir."""
    @functools.wraps(asil)
    def _run_script(self, *a, **k):
        no, son = getattr(self, "_session_id", None), time.monotonic() + KAYIT_BEKLEME
        while True:
            with _SIRA_KILIDI:
                olay = _YAZAN.get(no)
            if olay is not None and time.monotonic() < son:
                olay.wait(max(0.0, son - time.monotonic()))
            with sayfa_sirasi():
                with _SIRA_KILIDI:
                    if _YAZAN.get(no) is not None and time.monotonic() < son:     # sıra beklenirken kayıt başladı: sırayı bırak, onu bekle
                        continue
                _yazim_bitti()
                if a and _KAYDEDEN.get(no):
                    a = (_ikinci_tiklamayi_dus(no, a[0]), *a[1:])
                _YAZIM.dugmeler = _tiklamalar(a[0]) if a else frozenset()
                try:
                    return asil(self, *a, **k)
                finally:
                    if not _kesildi(self):
                        with _SIRA_KILIDI:
                            _KAYDEDEN.pop(no, None)      # kayıttan sonraki ekran tamamlandı: aynı düğme yeniden basılabilir
                    _yazim_bitti()
                    bellek_temizligi()
    return _run_script


def _kesildi(calisan):
    """Sayfa çalışırken aynı oturumdan yeni bir tıklama geldi (yeni sayfa sırada); ekran tamamlanmış sayılmaz."""
    return getattr(getattr(getattr(calisan, "_requests", None), "_state", None), "name", "CONTINUE") != "CONTINUE"


def _hizli_stil(asil):
    """Yazısı programda üretilen tablo (Styler) sayfanın en ağır işiydi: pandas her hücre için HTML öğesi kuruyor, Streamlit bunun yalnız
    yazısını ve hücre stilini kullanıyor. Burada aynı ileti doğrudan üretilir (24.12.2026; eszamanli_testler.py bayt bayt aynı olduğunu
    sınar). Beklenmeyen bir özellik (gizli sütun, ipucu, birleştirilmiş tablo …) varsa özgün yol çalışır."""
    from collections import defaultdict
    from streamlit import dataframe_util
    from streamlit.elements.lib import pandas_styler_utils as psu

    def marshall_styler(proto, styler, default_uuid):
        try:
            df = styler.data
            hizli = (df.size <= int(pd.options.styler.render.max_elements) and pd.options.styler.render.max_rows is None
                     and pd.options.styler.render.max_columns is None and styler.cell_ids and not styler.hidden_rows and not styler.hidden_columns
                     and not styler.cell_context and not styler.concatenated and styler.tooltips is None and not styler.table_styles
                     and styler.css["row"] == "row" and styler.css["col"] == "col")
        except (AttributeError, KeyError, TypeError, ValueError):
            hizli = False
        if not hizli:
            return asil(proto, styler, default_uuid)
        psu._marshall_uuid(proto, styler, default_uuid)
        styler._compute()
        yazi, stil, ctx = styler._display_funcs, defaultdict(list), styler.ctx
        satirlar = [[str(yazi[(r, c)](v)) for c, v in enumerate(satir)] for r, satir in enumerate(df.itertuples(index=False, name=None))]
        for r, c in sorted(k for k, v in ctx.items() if v):
            stil[tuple(ctx[r, c])].append(f"row{r}_col{c}")
        psu._marshall_caption(proto, styler)
        psu._marshall_styles(proto, styler, {"cellstyle": [{"props": list(p), "selectors": s} for p, s in stil.items()]})
        g = pd.DataFrame(satirlar, index=df.index, columns=range(df.shape[1]), dtype=str)
        g.columns = df.columns
        proto.styler.display_values = dataframe_util.convert_pandas_df_to_arrow_bytes(g)
    return marshall_styler


def _mesgul_iletisi(asil):
    """Yakalanmamış “database is locked” yerine ortak Türkçe ileti; öbür hatalar eskisi gibi gösterilir (döküm yine program günlüğünde)."""
    @functools.wraps(asil)
    def goster(ex):
        import veritabani as vt
        if isinstance(ex, vt.VeriMesgul) or vt.mesgul_mu(ex):
            st.error(str(ex) if isinstance(ex, vt.VeriMesgul) else vt.MESGUL_ILETISI)
        else:
            asil(ex)
    return goster


def kur():
    """st.dataframe, st.caption ve st.date_input'a ortak kuralları uygular. Yama bir kez yapılır."""
    global _kuruldu
    if _kuruldu:
        return
    _kuruldu = True
    sira_bekleme_ayari()
    try:        # kullanıcıya hata dökümü / dosya yolu gösterilmez (başlatıcı --client.showErrorDetails none verir); ileti Türkçe
        import streamlit.elements.exception as _se
        _se._GENERIC_UNCAUGHT_EXCEPTION_TEXT = HATA_ILETISI
    except Exception:
        pass
    try:        # veri tabanı başka işlemdeyken sayfanın herhangi bir yerinde çıkan hata: sade ileti (26.12.2026)
        import streamlit.error_util as _eu
        _eu.show_uncaught_app_exception = _mesgul_iletisi(_eu.show_uncaught_app_exception)
    except (ImportError, AttributeError):
        pass
    try:
        from streamlit.runtime.scriptrunner import script_runner as _sr
        _sr.ScriptRunner._run_script = _sirali(_sr.ScriptRunner._run_script)
        from streamlit.commands import execution_control as _ec
        _ec._force_yield_point = _kendi_yenilemesi(_ec._force_yield_point)      # önce bu: bulunamazsa kesme kuralı da değişmez
        _sr.ScriptRunner._maybe_handle_execution_control_request = _kesme(_sr.ScriptRunner._maybe_handle_execution_control_request)
    except (ImportError, AttributeError):       # Streamlit'in içi değişirse sayfalar eskisi gibi birlikte hesaplanır
        pass
    try:
        import streamlit.elements.arrow as _sa
        _sa.marshall_styler = _hizli_stil(_sa.marshall_styler)
    except (ImportError, AttributeError):       # Streamlit'in içi değişirse özgün (yavaş) yol
        pass
    tablo, yazi = DeltaGenerator.dataframe, DeltaGenerator.caption

    def dataframe(self, data=None, *a, **k):
        try:
            data, k["column_config"] = tablo_hazirla(data, k.get("column_config"), _TAM, _PARA)
            data = sabit_yazisi(data, k["column_config"])
        except Exception:        # biçimleme başarısız olursa tablo eski hâliyle gösterilir
            pass
        return tablo(self, data, *a, **k)

    def caption(self, body, *a, **k):
        if isinstance(body, str) and not k.get("unsafe_allow_html"):
            ilk, kalan = aciklama_bol(body)
            if kalan:
                return self.markdown(f'<details class="fo-aciklama"><summary>{_md(ilk)} <span>devamı…</span></summary>'
                                     f'<div>{_md(kalan)}</div></details>', unsafe_allow_html=True)
        return yazi(self, body, *a, **k)

    DeltaGenerator.dataframe, DeltaGenerator.caption = dataframe, caption
    DeltaGenerator.date_input = _tarih_kutusu(DeltaGenerator.date_input)
    # st.dataframe / st.caption modül yüklenirken bağlanmış yöntemlerdir; yeni tanıma yeniden bağlanır
    st.dataframe, st.caption, st.date_input = st._main.dataframe, st._main.caption, st._main.date_input


CSS = """
/* 28.11.2026: tablo araç çubuğundaki “CSV olarak indir” gizlenir (hücredeki “=…” metni CSV'de formül olarak
   açılabiliyordu). Arama ve tam ekran düğmeleri kalır; indirme için programın kendi “Excel olarak indir” düğmeleri kullanılır
   (orada formül koruması var). Düğme etiketi Streamlit'in kendi metnidir; sürüm değişirse program testleri haber verir. */
[data-testid="stElementToolbarButton"]:has(button[aria-label^="Download as CSV"]) { display: none !important; }
/* V.1.2: etiket ekranda Türkçeye çevrilir (ceviri.py), düğme çevrilince yeniden görünüyordu – iki etikette de gizlidir. */
[data-testid="stElementToolbarButton"]:has(button[aria-label^="CSV olarak indir"]) { display: none !important; }
details.fo-aciklama { font-size: .875rem; color: #6b7280; margin: -.2rem 0 .6rem 0; }
details.fo-aciklama summary { cursor: pointer; list-style: none; }
details.fo-aciklama summary::-webkit-details-marker { display: none; }
details.fo-aciklama summary span { color: #1F4E79; font-weight: 600; white-space: nowrap; }
details.fo-aciklama[open] summary span { display: none; }
details.fo-aciklama div { margin-top: .3rem; }
"""


class Sekmeler:
    """Uzun sayfayı sekmelere böler: `s = Sekmeler([...])`, her bölümün başında `s.gec(i)`, sonda `s.bitir()`.
    Sayfa erken dönerse açık kalan sekme `Sekmeler.hepsini_kapat()` ile kapatılır (sayfa çalıştırıcısı çağırır).
    Açık sekme listesi iş parçacığına özeldir (27.11.2026): her oturumun her çalışması kendi iş parçacığında
    yürür; ortak bir sınıf listesi bir kullanıcının hepsini_kapat'ını başka kullanıcının sekmelerine de uygulatıyordu."""
    _yerel = threading.local()

    @classmethod
    def _liste(cls):
        acik = getattr(cls._yerel, "acik", None)
        if acik is None:
            acik = cls._yerel.acik = []
        return acik

    def __init__(self, adlar, anahtar=None, varsayilan=None):
        # anahtar (key): sekme kimliği sabit kalır; anahtarsız sekme, sayfadaki bir öğe değişince (ör. seçim kutusu, ileti) ilk sekmeye
        # dönebiliyordu (ekran tuzakları; Ayarlar › Kullanıcılar ve roller'de rol seçince “Genel”e dönüyordu – 28.11.2026)
        self.sekmeler, self.simdiki = (st.tabs(adlar, key=anahtar, default=varsayilan if varsayilan in adlar else None) if anahtar
                                       else st.tabs(adlar)), None
        Sekmeler._liste().append(self)

    def gec(self, i):
        self.bitir()
        self.simdiki = self.sekmeler[i]
        self.simdiki.__enter__()

    def bitir(self):
        if self.simdiki is not None:
            self.simdiki.__exit__(None, None, None)
            self.simdiki = None

    @classmethod
    def hepsini_kapat(cls):
        acik = cls._liste()
        while acik:
            acik.pop().bitir()


# ------------------------------------------------------------------ salt okunur kip (22.11.2026)
SALT_OKUNUR_ANAHTAR = "_salt_okunur"
_YAZAN_ARACLAR = ("button", "form_submit_button", "file_uploader", "data_editor")   # görünüm anahtarları (toggle) serbest


def _metin_sutunlarini_duzelt(a, k):
    """Salt okunur kipte (disabled=True) Streamlit sütun türü denetimini bütün sütunlara uygular: metin (TextColumn) sütununa boş hücre
    (NaN, float) gelince tablo çöküyordu (13.12.2026). Metin sütunlarındaki boşlar "" yapılır; Styler'ın verisi de düzeltilir."""
    veri = a[0] if a else k.get("data")
    df = getattr(veri, "data", veri)                     # Styler → asıl DataFrame
    ayar = k.get("column_config") or {}
    if not isinstance(df, pd.DataFrame):
        return a, k
    metin = [s for s, c in ayar.items() if s in df.columns and isinstance(c, dict) and c.get("type_config", {}).get("type") == "text"]
    if not metin:
        return a, k
    df = df.copy()
    for s in metin:
        df[s] = df[s].astype(object).where(df[s].notna(), "").astype(str)
    if veri is not df and hasattr(veri, "data"):
        veri.data = df
        yeni = veri
    else:
        yeni = df
    return ((yeni, *a[1:]) if a else a), ({**k} if a else {**k, "data": yeni})


def salt_okunur_yamasi():
    """Kayıt modülü açıkken “İzleyici” rolü analiz sayfalarında yalnız görür: o oturumun çalışmasında düğmeler, dosya yükleme,
    düzenlenebilir tablolar ve onay kutuları kendiliğinden pasif olur. Bayrak oturuma özeldir (st.session_state), bu yüzden aynı
    sunucudaki diğer kullanıcılar etkilenmez. İndirme düğmeleri, süzgeçler (seçim kutuları) ve görünüm anahtarları çalışır.
    Yama bir kez uygulanır."""
    if getattr(DeltaGenerator, "_salt_okunur_yamali", False):
        return
    for ad in _YAZAN_ARACLAR:
        asil = getattr(DeltaGenerator, ad, None)
        if asil is None:
            continue

        def sarmal(self, *a, __asil=asil, __ad=ad, **k):
            try:
                if st.session_state.get(SALT_OKUNUR_ANAHTAR):
                    k["disabled"] = True
                    if __ad == "data_editor":
                        a, k = _metin_sutunlarini_duzelt(a, k)
                    if not k.get("help") and __ad in ("button", "form_submit_button", "file_uploader"):
                        # 26.11.2026: düğme neden kapalı, üstüne gelince yazsın
                        k["help"] = "Yalnız görüntüleme: bu düğme kapalı. Girişsiz açıldıysa soldaki giriş düğmesiyle, yetkili bir hesapla giriş yapın."
            except Exception:
                pass
            return __asil(self, *a, **k)
        sarmal.__name__, sarmal.__doc__ = asil.__name__, asil.__doc__
        setattr(DeltaGenerator, ad, sarmal)
        if hasattr(st, ad):                      # st.button gibi kısayollar ana alana önceden bağlanmıştır; yeniden bağlanır
            setattr(st, ad, getattr(st._main, ad))
    DeltaGenerator._salt_okunur_yamali = True


# ---------------------------------------------------------------- hızlı tarih seçici (21.12.2026)
HIZLI_TARIH = ["Bu ay", "Geçen ay", "Dönem başından", "Bu yıl", "Elle"]
TUMU = "Tüm hareketler"


def hizli_aralik(secim, bugun=None):
    """Hızlı seçimin (başlangıç, bitiş) günleri; 'Elle' için None, 'Tüm hareketler' için (None, None). Dönem 1 Eylül'de başlar."""
    from datetime import date, timedelta
    b = bugun or date.today()
    if secim == "Bu ay":
        return b.replace(day=1), b
    if secim == "Geçen ay":
        son = b.replace(day=1) - timedelta(days=1)
        return son.replace(day=1), son
    if secim == "Dönem başından":
        return date(b.year if b.month >= 9 else b.year - 1, 9, 1), b
    if secim == "Bu yıl":
        return date(b.year, 1, 1), b
    if secim == TUMU:
        return None, None
    return None


def _hizli_uygula(kb, kt):
    a = hizli_aralik(st.session_state.get(kb + "|hizli"))
    if a and a[0]:
        st.session_state[kb], st.session_state[kt] = a


def _elle_yap(kb):
    st.session_state[kb + "|hizli"] = "Elle"


def tutar_araligi(q):
    """Arama kutusuna yazılan tutar → (en az, en çok) kuruş; tutar değilse None. “12.500” ve “12500” kuruşlu tutarları da bulur (12.500,00–12.500,99)."""
    q = (q or "").strip().removesuffix("TL").strip()
    if not re.fullmatch(r"(\d{1,3}(\.\d{3})+|\d{3,9})(,\d{1,2})?", q):
        return None
    tam, _, kr_ = q.replace(".", "").partition(",")
    alt = int(tam) * 100 + int((kr_ or "0").ljust(2, "0"))
    return alt, alt if kr_ else alt + 99


def tarih_araligi(kb, kt, bas0, bit0=None, *, tumu=False, ek=0, kap=None, **k):
    """Başlangıç / bitiş kutuları + üstünde hızlı seçim (Bu ay · Geçen ay · Dönem başından · Bu yıl · Elle). kb / kt kutuların
    anahtarıdır (başka sayfadan `git(..., ks_bas=…)` ile gelen değer korunur). Gün elle değişince seçim 'Elle' olur.
    tumu: başa 'Tüm hareketler' seçeneği (varsayılan; bu seçimde (None, None) döner). ek: yanına eklenecek boş sütun sayısı
    (dönüşe eklenir). k: date_input'a geçer (max_value vb.)."""
    from datetime import date
    kap = kap or st
    bit0 = bit0 or date.today()
    secenekler = ([TUMU] if tumu else []) + HIZLI_TARIH
    kh = kb + "|hizli"
    if kh not in st.session_state:
        if kb in st.session_state or kt in st.session_state:      # başka sayfadan belirli günlerle gelindi
            simdi = (st.session_state.get(kb, bas0), st.session_state.get(kt, bit0))
        else:
            simdi = None if tumu else (bas0, bit0)
        st.session_state[kh] = next((s for s in secenekler if hizli_aralik(s) == (simdi or (None, None))), "Elle")
    secim = kap.radio("Tarih aralığı", secenekler, horizontal=True, key=kh, on_change=_hizli_uygula, args=(kb, kt),
                      label_visibility="collapsed")
    if secim == TUMU and not ek:
        return None, None
    c = kap.columns([1, 1] + [1] * ek) if ek else kap.columns(2)
    if secim == TUMU:
        return (None, None, *c[2:])
    a = hizli_aralik(secim)
    if a and kb not in st.session_state:
        bas0, bit0 = a
    bas = c[0].date_input("Başlangıç", value=None if kb in st.session_state else bas0, format="DD.MM.YYYY", key=kb,
                          on_change=_elle_yap, args=(kb,), **k)
    bit = c[1].date_input("Bitiş", value=None if kt in st.session_state else bit0, format="DD.MM.YYYY", key=kt,
                          on_change=_elle_yap, args=(kb,), **k)
    bas, bit = bas or bas0, bit or bit0
    return (bas, bit, *c[2:]) if ek else (bas, bit)
