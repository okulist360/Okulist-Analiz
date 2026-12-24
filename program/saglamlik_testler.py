"""Yayın öncesi inceleme (28.11.2026) – fatura yükleme sağlamlığı testleri: bozuk / şifreli / yarım ZIP, geçersiz fatura tarihi,
yarıda kesilmiş XML, ekteki hayali fatura, tutar denetimi, kalemsiz fatura, artı-eksi kalem dağıtımı, tevkifat tutarı,
yüklemede internete çıkılmaması. Geçici veri klasöründe, hayali (bilgisayarda üretilmiş) faturalarla çalışır.
Çalıştırma (program klasöründen): .venv\\Scripts\\python.exe saglamlik_testler.py"""
import io
import os
import re
import sys
import tempfile
import zipfile
from pathlib import Path

_gecici = tempfile.TemporaryDirectory(prefix="saglamlik_", ignore_cleanup_errors=True)
os.environ["FATURA_VERI_KLASORU"] = _gecici.name
os.environ["FATURA_KURUM_SORUSU"] = "kapali"     # kurum tanımlanmadan yüklenen küçük setler (11.12.2026 sorusu fatura_yon_testler'de sınanır)
os.environ["USERNAME"] = os.environ["USER"] = "deneme_kullanici"
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, str(Path(__file__).parent))
import modul as _md_sinama; _md_sinama.SINAMA = __import__("os").environ
os.chdir(Path(__file__).parent)

import veritabani as vt  # noqa: E402
import kurlar  # noqa: E402
import analiz  # noqa: E402
import fatura_parser as fp  # noqa: E402

sonuclar = []


def kontrol(ad, kosul, ek=None):
    sonuclar.append((ad, bool(kosul)))
    print(("  TAMAM  " if kosul else "  HATA   ") + ad + ("" if kosul or ek is None else f"\n         → {str(ek)[:900]}"))


def inv(no="ABC2026000000001", uuid="u-1", tarih="2026-10-15", tip="SATIS", para="TRY", kur=None, sat_vkn="1111111111",
        sat_ad="DENEME TEDARIK LTD", lines=(("Kalem", 1, 100.0, 20),), subtot=None, lme=None, te=None, ti=None, pay=None,
        allow=None, charge=None, wh=None, extra="", doc_tax=True):
    """Hayali UBL-TR fatura. lines: (ad, miktar, fiyat, KDV oranı)."""
    lt = sum(round(q * p, 2) for _, q, p, _ in lines)
    if subtot is None:
        d = {}
        for _, q, p, r in lines:
            d[r] = d.get(r, 0) + round(q * p, 2)
        subtot = [("0015", r, round(m * r / 100, 2)) for r, m in d.items()]
    vergi = round(sum(x[2] for x in subtot), 2)
    lme = lt if lme is None else lme
    te = (lme - (allow or 0) + (charge or 0)) if te is None else te
    ti = round(te + vergi, 2) if ti is None else ti
    whs = round(sum(x[2] for x in (wh or [])), 2)
    pay = round(ti - whs, 2) if pay is None else pay
    x = ('<?xml version="1.0" encoding="UTF-8"?>\n<Invoice xmlns="urn:oasis:names:specification:ubl:schema:xsd:Invoice-2" '
         'xmlns:cac="urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2" '
         'xmlns:cbc="urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2">')
    x += f"<cbc:ProfileID>TICARIFATURA</cbc:ProfileID><cbc:ID>{no}</cbc:ID>"
    if uuid:
        x += f"<cbc:UUID>{uuid}</cbc:UUID>"
    x += (f"<cbc:IssueDate>{tarih}</cbc:IssueDate><cbc:InvoiceTypeCode>{tip}</cbc:InvoiceTypeCode>"
          f"<cbc:DocumentCurrencyCode>{para}</cbc:DocumentCurrencyCode>" + extra)
    for tag, vkn, ad in (("AccountingSupplierParty", sat_vkn, sat_ad), ("AccountingCustomerParty", "2222222222", "ORNEK OKULLARI EGITIM A.S.")):
        x += (f'<cac:{tag}><cac:Party><cac:PartyIdentification><cbc:ID schemeID="VKN">{vkn}</cbc:ID></cac:PartyIdentification>'
              f"<cac:PartyName><cbc:Name>{ad}</cbc:Name></cac:PartyName></cac:Party></cac:{tag}>")
    if allow:
        x += f"<cac:AllowanceCharge><cbc:ChargeIndicator>false</cbc:ChargeIndicator><cbc:Amount>{allow}</cbc:Amount></cac:AllowanceCharge>"
    if charge:
        x += f"<cac:AllowanceCharge><cbc:ChargeIndicator>true</cbc:ChargeIndicator><cbc:Amount>{charge}</cbc:Amount></cac:AllowanceCharge>"
    if kur:
        x += f"<cac:PricingExchangeRate><cbc:CalculationRate>{kur}</cbc:CalculationRate></cac:PricingExchangeRate>"
    if doc_tax:
        x += f"<cac:TaxTotal><cbc:TaxAmount>{vergi}</cbc:TaxAmount>"
        for kod, r, t in subtot:
            x += (f"<cac:TaxSubtotal><cbc:TaxAmount>{t}</cbc:TaxAmount><cbc:Percent>{r}</cbc:Percent><cac:TaxCategory><cac:TaxScheme>"
                  f"<cbc:TaxTypeCode>{kod}</cbc:TaxTypeCode></cac:TaxScheme></cac:TaxCategory></cac:TaxSubtotal>")
        x += "</cac:TaxTotal>"
    if wh:
        x += f"<cac:WithholdingTaxTotal><cbc:TaxAmount>{whs}</cbc:TaxAmount></cac:WithholdingTaxTotal>"
    x += (f"<cac:LegalMonetaryTotal><cbc:LineExtensionAmount>{lme}</cbc:LineExtensionAmount><cbc:TaxExclusiveAmount>{te}</cbc:TaxExclusiveAmount>"
          f"<cbc:TaxInclusiveAmount>{ti}</cbc:TaxInclusiveAmount>")
    if allow:
        x += f"<cbc:AllowanceTotalAmount>{allow}</cbc:AllowanceTotalAmount>"
    x += f"<cbc:PayableAmount>{pay}</cbc:PayableAmount></cac:LegalMonetaryTotal>"
    for i, (ad, q, p, r) in enumerate(lines, 1):
        m = round(q * p, 2)
        k = round(m * r / 100, 2)
        x += (f'<cac:InvoiceLine><cbc:ID>{i}</cbc:ID><cbc:InvoicedQuantity unitCode="C62">{q}</cbc:InvoicedQuantity>'
              f"<cbc:LineExtensionAmount>{m}</cbc:LineExtensionAmount><cac:TaxTotal><cbc:TaxAmount>{k}</cbc:TaxAmount><cac:TaxSubtotal>"
              f"<cbc:TaxAmount>{k}</cbc:TaxAmount><cbc:Percent>{r}</cbc:Percent><cac:TaxCategory><cac:TaxScheme><cbc:TaxTypeCode>0015"
              f"</cbc:TaxTypeCode></cac:TaxScheme></cac:TaxCategory></cac:TaxSubtotal></cac:TaxTotal>"
              f"<cac:Item><cbc:Name>{ad}</cbc:Name></cac:Item><cac:Price><cbc:PriceAmount>{p}</cbc:PriceAmount></cac:Price></cac:InvoiceLine>")
    return x + "</Invoice>"


def oku(ad, veri):
    return list(fp.dosyadan_oku(ad, veri if isinstance(veri, bytes) else veri.encode("utf-8")))


def tek(veri):
    """Tek XML → (fatura ya da None, hata ya da None)."""
    p = oku("a.xml", veri)[0]
    return (p["faturalar"][0] if p["faturalar"] else None), p["hata"]


def z(dosyalar):
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w", zipfile.ZIP_DEFLATED) as zz:
        for n, d in dosyalar:
            zz.writestr(n, d if isinstance(d, bytes) else d.encode("utf-8"))
    return b.getvalue()


print("▶ 2. Bozuk, yarım ve şifreli ZIP")
_cok = tuple((f"K{i}", 1, 100, 20) for i in range(50))
_bozuk = bytearray(z([("a.xml", inv(uuid="c1", no="C1")), ("b.xml", inv(uuid="c2", no="C2", lines=_cok)), ("c.xml", inv(uuid="c3", no="C3"))]))
_i = bytes(_bozuk).find(b"b.xml") + 40
for _k in range(_i, _i + 30):
    _bozuk[_k] ^= 0xFF
_p = oku("bozuk_uye.zip", bytes(_bozuk))
kontrol("ZIP içindeki bozuk üye yalnız kendi satırında hata verir (“ZIP içindeki dosya bozuk”); öbür iki fatura okunur",
        [len(x["faturalar"]) for x in _p] == [1, 0, 1] and "ZIP içindeki dosya bozuk" in _p[1]["hata"] and _p[1]["ad"].endswith("b.xml"), _p)
_sifreli = bytearray(z([("a.xml", inv(uuid="s1", no="S1")), ("b.xml", inv(uuid="s2", no="S2"))]))
_ci = bytes(_sifreli).find(b"PK\x01\x02")
_sifreli[6] |= 1
_sifreli[_ci + 8] |= 1
_p = oku("sifreli.zip", bytes(_sifreli))
kontrol("Şifreli ZIP üyesi Türkçe iletiyle bildirilir (“Şifreli ZIP”), aktarım durmaz; şifresiz üye okunur",
        "Şifreli ZIP" in (_p[0]["hata"] or "") and len(_p[1]["faturalar"]) == 1, _p)
_tam = z([("a.xml", inv(uuid="y1", no="Y1")), ("b.xml", inv(uuid="y2", no="Y2", lines=_cok))])
_p = oku("yarim.zip", _tam[:len(_tam) // 2])
kontrol("Yarıda kesilmiş ZIP: baştaki sağlam fatura yüklenir, kesik üye ve ZIP'in kendisi hata olarak bildirilir",
        sum(len(x["faturalar"]) for x in _p) == 1 and _p[0]["faturalar"][0]["fatura_no"] == "Y1"
        and "bozuk / eksik" in _p[-1]["hata"] and "okunabilen 1 dosya" in _p[-1]["hata"], [(x["ad"], x["hata"]) for x in _p])
_p = oku("cop.zip", b"PK\x03\x04" + b"\x00" * 10)
kontrol("ZIP imzalı anlamsız dosya: hata iletisi, çökme yok", len(_p) == 1 and "bozuk / eksik" in _p[0]["hata"], _p)

print("▶ 3. Geçersiz fatura tarihi")
kontrol("Tarih biçimi bozuk (15.10.2026) ya da gerçek olmayan gün (2026-13-45): dosya “tarih geçersiz” diye reddedilir",
        all(f is None and "tarih geçersiz" in h for f, h in (tek(inv(tarih="15.10.2026")), tek(inv(tarih="2026-13-45")))))
kontrol("Aralık dışı tarih (0001-01-01, 2099-01-01) reddedilir; saatli tarih (2026-10-15T10:00:00) ve 29.02.2024 kabul edilir",
        all(f is None and "tarih geçersiz" in h for f, h in (tek(inv(tarih="0001-01-01")), tek(inv(tarih="2099-01-01"))))
        and tek(inv(tarih="2026-10-15T10:00:00"))[0]["tarih"] == "2026-10-15" and tek(inv(tarih="2024-02-29"))[0]["tarih"] == "2024-02-29")
from datetime import date  # noqa: E402
kontrol("tarih_gecerli: bugünden en çok bir yıl ileri (29 Şubat'ta da hata vermez)",
        fp.tarih_gecerli("2027-02-28", date(2026, 2, 28)) and fp.tarih_gecerli("2027-03-01", date(2026, 2, 28)) is None
        and fp.tarih_gecerli("2025-02-28", date(2024, 2, 29)) and fp.tarih_gecerli("2025-03-01", date(2024, 2, 29)) is None)

print("▶ 7. Yarıda kesilmiş / bozuk XML, ekteki fatura öğesi")
_on = inv(lines=tuple((f"K{i}", 1, 100, 20) for i in range(10)))
kontrol("Yarıda kesilmiş XML: eksik kalemli fatura YÜKLENMEZ, “bozuk / eksik” denir (ortadan ve baştan kesik)",
        all(f is None and "bozuk / eksik" in h for f, h in (tek(_on[:len(_on) - 2500]), tek(_on[:700]))))
_f, _h = tek(inv(lines=(("Kalem\x01A &amp; B&#8;", 1, 100, 20), ("Diğer", 2, 50, 20))))
kontrol("Yalnız geçersiz harf (denetim karakteri) içeren ama yapısı tam fatura yüklenir; kalemler eksilmez",
        _h is None and len(_f["satirlar"]) == 2 and _f["gider"] == 200.0 and _f["uyumsuz"] is None, (_f, _h))
_f, _h = tek("")
kontrol("Boş dosya ve XML olmayan içerik Türkçe hata verir", _h == "Dosya boş." and "XML okunamadı" in tek("bu bir xml değil")[1])
_ek = ('<cac:AdditionalDocumentReference><cbc:ID>1</cbc:ID><cac:Attachment><Invoice xmlns="urn:oasis:names:specification:ubl:schema:xsd:Invoice-2">'
       "<cbc:ID>IC</cbc:ID><cbc:IssueDate>2020-01-01</cbc:IssueDate></Invoice></cac:Attachment></cac:AdditionalDocumentReference>")
_p = oku("ek.xml", inv(extra=_ek))
kontrol("Faturanın ekindeki fatura öğesi ayrı (hayali) fatura sayılmaz", len(_p) == 1 and len(_p[0]["faturalar"]) == 1 and _p[0]["hata"] is None, _p)
_zarf = ('<?xml version="1.0"?><sh:StandardBusinessDocument xmlns:sh="x"><Package>' + inv(uuid="e1").split("?>", 1)[1]
         + inv(uuid="e2", no="ABC2").split("?>", 1)[1] + "</Package></sh:StandardBusinessDocument>")
kontrol("Zarf içindeki iki fatura ayrı ayrı okunur", [f["uuid"] for f in oku("zarf.xml", _zarf)[0]["faturalar"]] == ["e1", "e2"])

print("▶ 8. Tutar denetimi ve gider")
_ok = [tek(inv())[0], tek(inv(lines=(("A", 1, 1000, 20),), allow=100, subtot=[("0015", 20, 180.0)]))[0],
       tek(inv(lines=(("A", 1, 1000, 20),), charge=50, subtot=[("0015", 20, 210.0)]))[0],
       tek(inv(lines=(("GSM", 1, 100, 20),), subtot=[("0015", 20, 20.0), ("4080", 10, 10.0)]))[0],
       tek(inv(lines=(("Danışmanlık", 1, 1000, 20),), subtot=[("0015", 20, 200.0), ("0003", 20, 200.0)], ti=1200.0, pay=1000.0))[0],
       tek(inv(tip="IADE"))[0], tek(inv(para="USD", kur=42.5))[0]]
kontrol("Tutarlı faturalar (iskontolu, artırımlı, ÖİV'li, stopajlı, iade, dövizli) uyarı almaz",
        all(f["uyumsuz"] is None for f in _ok), [f["uyumsuz"] for f in _ok])
_f = tek(inv(lines=(("A", 1, 100, 20),), lme=100, te=100, ti=500, pay=500))[0]
kontrol("Vergiler hariç 100 + KDV 20 ≠ vergiler dahil 500: fatura yüklenir ama “tutmuyor” açıklaması taşır",
        _f is not None and "vergiler dahil tutarı (500,00) tutmuyor" in _f["uyumsuz"], _f and _f["uyumsuz"])
_f = tek(inv(lines=(("A", 1, 100, 20),), lme=300, te=300, subtot=[("0015", 20, 60.0)]))[0]
kontrol("Kalem toplamı 100 ≠ vergiler hariç 300: “kalemlerin toplamı … tutmuyor”", "kalemlerin toplamı (100,00)" in _f["uyumsuz"], _f["uyumsuz"])
_f = tek(inv().replace("<cbc:TaxTypeCode>0015</cbc:TaxTypeCode>", "<cbc:Name>KDV</cbc:Name>"))[0]
kontrol("Vergi kodu yazılmamış (0015 yok) ama vergi var: gider vergiler hariç tutardır (120 değil 100)", _f["kdv"] is None and _f["gider"] == 100.0, _f["gider"])
_f = tek(inv(doc_tax=False, ti=120.0))[0]
kontrol("Belge düzeyinde vergi toplamı yok: KDV kalemlerden toplanır, gider 100", _f["kdv"] == 20.0 and _f["gider"] == 100.0, (_f["kdv"], _f["gider"]))
_f, _h = tek(inv(lines=(("A", 1, 1234.56, 20),)).replace(">1481.47<", ">1.481,47<"))
kontrol("Binlik ayraçlı tutar (1.481,47) doğru okunur", _h is None and _f["kdv_dahil"] == 1481.47 and _f["uyumsuz"] is None, (_f, _h))
_f, _h = tek(inv().replace("<cbc:TaxInclusiveAmount>120.0<", "<cbc:TaxInclusiveAmount>yüz yirmi<"))
kontrol("Okunamayan toplam tutar sessizce atlanmaz: “tutar okunamadı” dosya hatası", _f is None and "tutar okunamadı" in _h and "vergiler dahil" in _h, _h)
_f, _h = tek(re.sub(r"<cac:LegalMonetaryTotal>.*?</cac:LegalMonetaryTotal>", "", inv()))
kontrol("Toplam bölümü hiç olmayan fatura: “toplam tutar bulunamadı”", _f is None and "toplam tutar bulunamadı" in _h, _h)

print("▶ 9. Kalemsiz fatura, 16. artı-eksi kalemler ve tevkifat")
_f = tek(inv(lines=(), lme=500, subtot=[("0015", 20, 100.0)]))[0]
kontrol("Kalemsiz fatura: gideri taşıyan tek “(kalem yok)” satırı eklenir (500)",
        len(_f["satirlar"]) == 1 and _f["satirlar"][0]["mal_adi"] == "(kalem yok)" and _f["satirlar"][0]["net_tutar"] == 500.0
        and _f["gider"] == 500.0 and _f["uyumsuz"] is None, _f["satirlar"])
_f = tek(inv(lines=(("A", 1, 100, 20), ("İndirim", 1, -30, 20))))[0]
kontrol("İskonto ayrı (eksi) kalemse ve toplam tutuyorsa kalemler kendi işaretiyle kalır (100, −30)",
        [s["net_tutar"] for s in _f["satirlar"]] == [100.0, -30.0])
_f = tek(inv(lines=(("A", 1, 100, 20), ("B", 1, -99.99, 20)), charge=50, subtot=[("0015", 20, 10.0)]))[0]
_n = [s["net_tutar"] for s in _f["satirlar"]]
kontrol("Artı ve eksi kalemler birbirini götürüyorsa gider mutlak tutarlara göre dağıtılır (500.100 / −500.050 değil 25,01 / 25,00)",
        _f["gider"] == 50.01 and round(sum(_n), 2) == 50.01 and all(0 < x < 30 for x in _n), _n)
_tv = inv().replace("<cac:LegalMonetaryTotal>", "<cac:WithholdingTaxTotal><cbc:TaxAmount>12,50</cbc:TaxAmount></cac:WithholdingTaxTotal><cac:LegalMonetaryTotal>")
_f, _h = tek(_tv)
_f2, _h2 = tek(_tv.replace("12,50", "on iki"))
kontrol("Tevkifat tutarı virgüllü yazılmışsa (12,50) okunur; sayı değilse Türkçe dosya hatası verilir",
        _h is None and _f["tevkifat"] == 12.5 and _f2 is None and "tutar okunamadı (tevkifat tutarı" in _h2, (_h, _h2))

print("▶ İçe aktarma: sonuç özeti her durumda üretilir")
con = vt.baglan()
F = ((), "TL", None)


def aktar(dosyalar, **k):
    return vt.ice_aktar(con, [(n, (lambda d=d: d if isinstance(d, bytes) else d.encode("utf-8"))) for n, d in dosyalar], **k)


_r = aktar([("ok1.xml", inv(uuid="k1", no="K1")), ("sifreli.zip", bytes(_sifreli)), ("bozuk_uye.zip", bytes(_bozuk)),
            ("yarim.zip", _tam[:len(_tam) // 2]), ("kesik.xml", _on[:700]), ("tarih.xml", inv(uuid="t1", no="T1", tarih="2026-13-45")),
            ("ok2.xml", inv(uuid="k2", no="K2"))], kur_indir=False)
_nolar = sorted(r[0] for r in con.execute("SELECT fatura_no FROM faturalar"))
kontrol("Şifreli, bozuk, yarım ZIP ve bozuk XML aynı yüklemede: aktarım durmaz, sağlam 6 fatura yüklenir, 6 sorun listelenir",
        _r["yeni"] == 6 and _nolar == ["C1", "C3", "K1", "K2", "S2", "Y1"] and len(_r["hatalar"]) == 6, (_r["yeni"], _nolar, _r["hatalar"]))


def _patlayan(ad, veri, _derinlik=0):
    if ad == "patlar.zip":
        raise RuntimeError("beklenmeyen okuma hatası")
    yield from _asil(ad, veri)


_asil, fp.dosyadan_oku = fp.dosyadan_oku, _patlayan
try:
    _r = aktar([("patlar.zip", b"x"), ("ok3.xml", inv(uuid="k3", no="K3"))], kur_indir=False)
finally:
    fp.dosyadan_oku = _asil
kontrol("İkinci savunma hattı: okuyucunun yakalamadığı okuma hatası yalnız o kaynağı atlar, sonraki dosya yüklenir",
        _r["yeni"] == 1 and len(_r["hatalar"]) == 1 and "atlandı" in _r["hatalar"][0][1], _r["hatalar"])

_r = aktar([("uyumsuz.xml", inv(uuid="u8", no="U8", lines=(("A", 1, 100, 20),), lme=100, te=100, ti=500, pay=500)),
            ("kalemsiz.xml", inv(uuid="u9", no="U9", lines=(), lme=500, subtot=[("0015", 20, 100.0)]))], kur_indir=False)
_gunluk = con.execute("SELECT COUNT(*) FROM islem_gunlugu WHERE islem LIKE 'Tutarları tutmayan%'").fetchone()[0]
kontrol("Tutarları tutmayan fatura yüklenir ve sonuçta “tutarsiz” listesinde (dosya, no, firma, açıklama) görünür; günlüğe yazılır",
        _r["yeni"] == 2 and len(_r["tutarsiz"]) == 1 and _r["tutarsiz"][0][1] == "U8" and "tutmuyor" in _r["tutarsiz"][0][3] and _gunluk == 1,
        _r["tutarsiz"])
_fat = con.execute("SELECT ROUND(SUM(tl_gider), 2) FROM faturalar").fetchone()[0]
_sat = con.execute("SELECT ROUND(SUM(tl_net_tutar), 2) FROM satirlar WHERE analiz = 1").fetchone()[0]
kontrol("Kalemsiz fatura dahil: fatura giderleri toplamı = satır toplamı = grup özeti toplamı",
        _fat == _sat == round(float(analiz.grup_ozeti(con, F)["tutar"].sum()), 2), (_fat, _sat))

print("▶ 3. Kayıtlı bozuk tarih sonraki yüklemeleri durdurmaz; 14. yüklemede internete çıkılmaz")
con.execute("UPDATE faturalar SET tarih = '2026-13-45' WHERE fatura_no = 'K1'")
con.execute("UPDATE satirlar SET tarih = '2026-13-45' WHERE fatura_uuid = 'k1'")
con.execute("UPDATE faturalar SET tarih = '0001-01-01' WHERE fatura_no = 'K2'")
con.commit()
_cagri = []
_asil_cek = kurlar._cek
kurlar._cek = lambda *a, **k: (_cagri.append(a), (_ for _ in ()).throw(OSError("internet yok")))[1]
try:
    _hata = None
    try:
        _r = aktar([("ok4.xml", inv(uuid="k4", no="K4"))], kur_indir=False)
    except Exception as e:      # noqa: BLE001
        _hata = repr(e)
    kontrol("Veri tabanında bozuk tarihli fatura varken yeni yükleme hata vermez; kur tablosu bozuk tarihe kur uygulamaz",
            _hata is None and _r["yeni"] == 1 and kurlar.KurTablosu(con).uygulanan("2026-13-45") == (None, None, None)
            and kurlar.KurTablosu(con).uygulanan(None) == (None, None, None) and kurlar.ilk_fatura_tarihi(con) == "2026-10-15", _hata)
    kontrol("kur_indir=False iken TCMB'ye hiç istek gitmez; sonuçta kuru eksik fatura sayısı (kur_eksik) bildirilir",
            _cagri == [] and _r["kur_eksik"] == con.execute("SELECT COUNT(*) FROM faturalar WHERE tl_gider IS NULL OR usd_kur IS NULL").fetchone()[0]
            and _r["kur_eksik"] >= 2, (_cagri, _r.get("kur_eksik")))
    _ek, _kh = kurlar.guncelle(con, ilk="2026-13-45")
    kontrol("Kur güncelleme bozuk başlangıç tarihiyle çağrılsa da hata vermez (internet yoksa ileti döner)", _ek == 0 and _kh, (_ek, _kh))
finally:
    kurlar._cek = _asil_cek
_kaynak = (Path(__file__).parent / "app.py").read_bytes().decode("utf-8")
kontrol("Fatura Yükle sayfası vt.ice_aktar'ı kur_indir=False ile çağırır ve “Eksik kur var” uyarısı + “Kurları güncelle” düğmesi gösterir",
        len(re.findall(r"vt\.ice_aktar\(", _kaynak)) == 1 and re.search(r"vt\.ice_aktar\([^)]*\([^)]*\)[^)]*kur_indir=False[^)]*\)", _kaynak)
        and "Eksik kur var" in _kaynak and "yukle_kur_guncelle" in _kaynak and "Tutarları tutmayan faturalar" in _kaynak)
con.close()

hatali = [ad for ad, tamam in sonuclar if not tamam]
print(f"\n{len(sonuclar) - len(hatali)} / {len(sonuclar)} test geçti.")
_gecici.cleanup()
sys.exit(1 if hatali else 0)
