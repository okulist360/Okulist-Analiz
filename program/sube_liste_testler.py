"""Şube listesiyle geçmiş alış faturalarını ayırma testleri (istek 09.12.2026; sube_liste.py). Geçici veri klasöründe, hayali
kurum / şube / firma / fatura numaralarıyla çalışır. Çalıştırma (program klasöründen): .venv\\Scripts\\python.exe sube_liste_testler.py"""
import io
import os
import sys
import tempfile
from pathlib import Path

_gecici = tempfile.TemporaryDirectory(prefix="sube_liste_test_", ignore_cleanup_errors=True)
os.environ["FATURA_VERI_KLASORU"] = _gecici.name
os.environ["KAYIT_DISK_DENETIMI"] = "kapali"
sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, str(Path(__file__).parent))
import modul as _md_sinama; _md_sinama.SINAMA = __import__("os").environ
os.chdir(Path(__file__).parent)

import pandas as pd  # noqa: E402

import dosya_aktar as da  # noqa: E402
import sube as sb  # noqa: E402
import sube_liste as sl  # noqa: E402
import veritabani as vt  # noqa: E402

sonuclar = []


def kontrol(ad, kosul, ek=None):
    sonuclar.append((ad, bool(kosul)))
    print(("  TAMAM  " if kosul else "  HATA   ") + ad + ("" if kosul or ek is None else f"\n         → {str(ek)[:900]}"))


con = vt.baglan()
KURUM = "9090909090"
F = {"A": ("1010101010", "HAYALİ KIRTASİYE TİCARET LİMİTED ŞİRKETİ"), "B": ("2020202020", "HAYALİ TEMİZLİK ÜRÜNLERİ A.Ş."),
     "C": ("3030303030", "HAYALİ GIDA SANAYİ VE TİCARET A.Ş."), "D": ("4040404040", "ÖRNEK BİLGİSAYAR HİZMETLERİ LTD. ŞTİ.")}
# (uuid, fatura no, firma, birim, kaynak)
_FAT = [("u01", "HKR2025000000001", "A", "Şubesi belirsiz (Hayali Kurum)", vt.KAYNAK_BELIRSIZ),
        ("u02", "HKR2025000000002", "A", "Kuzey", vt.KAYNAK_METIN),                  # liste Güney diyecek → çelişen
        ("u03", "HKR2025000000003", "A", "Şubesi belirsiz (Hayali Kurum)", vt.KAYNAK_BELIRSIZ),
        ("u04", "HTM2025000000010", "B", "Kuzey", "elle"),                           # elle: dokunulmaz
        ("u05", "HTM2025000000011", "B", "Şubesi belirsiz (Hayali Kurum)", vt.KAYNAK_BELIRSIZ),
        ("u06", "ORT2025000000100", "C", "Şubesi belirsiz (Hayali Kurum)", vt.KAYNAK_BELIRSIZ),   # aynı numara iki firmada
        ("u07", "ORT2025000000100", "D", "Şubesi belirsiz (Hayali Kurum)", vt.KAYNAK_BELIRSIZ),
        ("u08", "HKR2025000000004", "A", "Şubesi belirsiz (Hayali Kurum)", vt.KAYNAK_BELIRSIZ),   # listede yok: firma kuralıyla dolacak
        ("u09", "HGD2025000000050", "C", "Güney", vt.KAYNAK_METIN),
        ("u10", "HBL2025000000070", "D", "Kuzey", vt.KAYNAK_METIN)]
for k, (v, ad) in F.items():
    con.execute("INSERT INTO saticilar (vkn, unvan) VALUES (?, ?)", [v, ad])
for u, no, f, b, kay in _FAT:
    con.execute("INSERT INTO faturalar (uuid, fatura_no, tarih, satici_vkn, satici_unvan, alici_vkn, alici_unvan, birim, birim_kaynak, gider) "
                "VALUES (?, ?, '2025-10-01', ?, ?, ?, 'HAYALİ KURUM EĞİTİM A.Ş.', ?, ?, 100)", [u, no, F[f][0], F[f][1], KURUM, b, kay])
    con.execute("INSERT INTO satirlar (fatura_uuid, tarih, birim, sira, mal_adi) VALUES (?, '2025-10-01', ?, 1, 'MALZEME')", [u, b])
con.execute("INSERT INTO kurum_adlari (vkn, ad) VALUES (?, 'Hayali Kurum')", [KURUM])
con.commit()
sb.tanim_yaz(con, KURUM, [{"ad": "Kuzey"}, {"ad": "Güney"}])
durum = lambda u: con.execute("SELECT birim, birim_kaynak FROM faturalar WHERE uuid = ?", [u]).fetchone()

# ---------------------------------------------------------------- yardımcılar
kontrol("Fatura numarası anahtarı: boşluk, tire ve küçük harf fark etmez",
        sl.no_anahtari(" hkr 2025-000000001 ") == sl.no_anahtari("HKR2025000000001") and sl.no_anahtari(2025000001) == "2025000001")
kontrol("Firma adı doğrulaması: kısaltma ve şirket ekleri hoş görülür, başka firma tutmaz",
        sl.ad_tutuyor("Hayali Kırtasiye Ltd. Şti.", F["A"][1]) and sl.ad_tutuyor("HAYALI KIRTASIYE", F["A"][1])
        and sl.ad_tutuyor("Hayali Kırt.", F["A"][1]) and not sl.ad_tutuyor("Örnek Bilgisayar", F["A"][1])
        and not sl.ad_tutuyor("Hayali Temizlik", F["A"][1]) and sl.ad_tutuyor("Ltd. Şti.", F["A"][1])
        and not sl.ad_tutuyor("Kurmaca Gıda", "KURMACA KIRTASİYE TİCARET LİMİTED ŞİRKETİ")
        and not sl.ad_tutuyor("Düş İnşaat", "DÜŞ TEMİZLİK HİZMETLERİ LTD. ŞTİ.")
        and sl.ad_tutuyor("Düş Temizlik Hizmetleri", "DÜŞ TEMİZLİK HİZMETLERİ LTD. ŞTİ."))

# ---------------------------------------------------------------- dosya okuma
_csv = "Belge No;Cari Adı;Tutar\nHKR2025000000001;Hayali Kırtasiye;120,00\n".encode("utf-8-sig")
_t, _sn, _y = sl.dosya_oku(_csv, "liste.csv")
kontrol("CSV: esnek başlık (“Belge No”, “Cari Adı”) tanınır, tanınmayan sütun bildirilir",
        list(_t.columns) == [sl.FATURA_NO, sl.FIRMA] and _t.iloc[0][sl.FATURA_NO] == "HKR2025000000001" and _sn == [2] and _y == ["Tutar"],
        (list(_t.columns), _sn, _y))
_b = io.BytesIO()
pd.DataFrame([["Hayali Kurum – şube fatura listesi", None, None], [None, None, None], ["Fatura Numarası", "Unvan", "VKN"],
              ["HTM2025000000011", "Hayali Temizlik", "2020202020"]], columns=["Rapor", "x", "y"]).to_excel(_b, index=False)
_t2, _sn2, _ = sl.dosya_oku(_b.getvalue(), "liste.xlsx")
kontrol("Excel: başlık üstteki rapor satırlarının altında olsa da bulunur; satır numarası Excel'deki gibi",
        list(_t2.columns) == [sl.FATURA_NO, sl.FIRMA, sl.FIRMA_VKN] and len(_t2) == 1 and _t2.iloc[0][sl.FIRMA_VKN] == "2020202020" and _sn2 == [5],
        (list(_t2.columns), len(_t2), _sn2))
try:
    sl.dosya_oku("Ad;Tutar\nx;1\n".encode(), "x.csv")
    _hata = None
except da.Hata as e:
    _hata = str(e)
kontrol("Fatura numarası sütunu olmayan dosya anlaşılır iletiyle reddedilir", _hata and "fatura numarası sütunu" in _hata, _hata)
kontrol("Şablon indirilebilir (Fatura No / Firma / Firma Vergi No)",
        list(pd.read_excel(io.BytesIO(sl.sablon())).columns) == list(sl.SUTUNLAR))

# ---------------------------------------------------------------- çözümleme (Güney listesi)
_liste = pd.DataFrame([
    {sl.FATURA_NO: "HKR2025000000001", sl.FIRMA: "Hayali Kırtasiye Ltd. Şti."},
    {sl.FATURA_NO: "HKR2025000000002", sl.FIRMA: "Hayali Kırtasiye"},            # metinle Kuzey → çelişen, liste geçerli
    {sl.FATURA_NO: "hkr 2025-000000003", sl.FIRMA: ""},                          # firma boş, numara biçimi farklı
    {sl.FATURA_NO: "HTM2025000000010", sl.FIRMA: "Hayali Temizlik"},             # elle atanmış → dokunulmaz
    {sl.FATURA_NO: "HTM2025000000011", sl.FIRMA: "Örnek Bilgisayar"},            # adı tutmuyor → sorun
    {sl.FATURA_NO: "ORT2025000000100", sl.FIRMA: ""},                            # iki faturaya uyuyor → sorun
    {sl.FATURA_NO: "ORT2025000000100", sl.FIRMA: "Hayali Gıda"},                 # firma adıyla ayrıldı
    {sl.FATURA_NO: "YOK2025000000999", sl.FIRMA: "Hayali Kırtasiye"},            # yüklü değil → sorun
    {sl.FATURA_NO: "HKR2025000000001", sl.FIRMA: "Hayali Kırtasiye"},            # dosyada tekrar
    {sl.FATURA_NO: "", sl.FIRMA: "Hayali Kırtasiye"},                            # numara boş → sorun
])
_once = {u: durum(u) for u, *_ in _FAT}
_c = sl.cozumle(con, KURUM, "Güney", _liste)
_yaz = sorted(u for u, *_ in _c["yazilacak"])
_neden = {r[0]: r[3] for r in _c["sorun"]}
kontrol("Çözümleme: eşleşen 4 fatura (firma adı / numara biçimi / aynı numarada firma adıyla ayrım), hiçbir şey yazılmaz",
        _yaz == ["u01", "u02", "u03", "u06"] and {u: durum(u) for u, *_ in _FAT} == _once, (_yaz, _c["sorun"]))
kontrol("Sorunlu satırlar gerekçesiyle ve Excel satır numarasıyla: adı tutmuyor, iki faturaya uyuyor, yüklü değil, numara boş",
        "firma adı faturadakiyle tutmuyor" in _neden.get(6, "") and "2 faturaya uyuyor" in _neden.get(7, "")
        and "yüklü değil" in _neden.get(9, "") and "numarası boş" in _neden.get(11, "") and len(_c["sorun"]) == 4, _c["sorun"])
kontrol("Elle atanmış fatura listelenir ama yazılmaz; metinle çelişen fatura ayrıca sayılır; dosyadaki tekrar bir kez",
        [x[1] for x in _c["elle"]] == ["HTM2025000000010"] and [x[0] for x in _c["celisen"]] == ["HKR2025000000002"] and _c["tekrar"] == 1
        and _c["okunan"] == 9, (_c["elle"], _c["celisen"], _c["tekrar"], _c["okunan"]))
try:
    sl.cozumle(con, KURUM, "Batı", _liste)
    _hata = None
except ValueError as e:
    _hata = str(e)
kontrol("Kurumun şubesi olmayan ad reddedilir", _hata and "şubelerinden biri değil" in _hata, _hata)

# ---------------------------------------------------------------- yazma
_s = sl.yaz(con, KURUM, "Güney", _c)
kontrol("Yazma: 4 fatura “Güney”, kaynak “şube listesi”; fatura satırlarının şubesi de değişir; elle atanmış ve sorunlu satırlar aynen",
        all(durum(u) == ("Güney", vt.KAYNAK_LISTE) for u in ("u01", "u02", "u03", "u06")) and durum("u04") == ("Kuzey", "elle")
        and durum("u05") == _once["u05"] and durum("u07") == _once["u07"]
        and con.execute("SELECT birim FROM satirlar WHERE fatura_uuid = 'u02'").fetchone()[0] == "Güney"
        and _s["yazilan"] == 4 and _s["degisen"] == 4 and _s["celisen"] == 1, (_s, {u: durum(u) for u, *_ in _FAT}))
kontrol("Firmanın geçmişinden tamamlama listeden gelenleri kesinleşmiş sayar (A firmasının 3 faturası Güney → u08 Güney)",
        durum("u08") == ("Güney", vt.KAYNAK_GECMIS) and _s["tamamlanan"] >= 1, (durum("u08"), _s))
kontrol("İşlem günlüğüne yazılır", con.execute("SELECT COUNT(*) FROM islem_gunlugu WHERE islem = 'Şube listesi içe aktarıldı'").fetchone()[0] == 1)

# ---------------------------------------------------------------- ikinci liste (Kuzey) ve çakışma
_c2 = sl.cozumle(con, KURUM, "Kuzey", pd.DataFrame([{sl.FATURA_NO: "HKR2025000000001"}, {sl.FATURA_NO: "HBL2025000000070"}]))
kontrol("Başka şubenin listesinde yazılı fatura sorun olarak gösterilir (iki liste çelişirse kullanıcı düzeltir); öbürü yazılabilir",
        [u for u, *_ in _c2["yazilacak"]] == ["u10"] and "“Güney” şubesinin listesinde" in _c2["sorun"][0][3]
        and "listesini geri alın" in _c2["sorun"][0][3], _c2["sorun"])
_c3 = sl.cozumle(con, KURUM, "Güney", pd.DataFrame([{sl.FATURA_NO: "HKR2025000000001"}]))
kontrol("Aynı liste yeniden yüklenirse zaten yazılmış fatura yeniden yazılmaz (sayılır)", _c3["zaten"] == 1 and not _c3["yazilacak"], _c3)

# ---------------------------------------------------------------- “Şubelere ayır” listeyi ezmez
_r = sb.subelere_ayir(con, KURUM, dosyadan=False)
kontrol("“Şubelere ayır” listeden gelen şubeyi ezmez (elle gibi korunur) ve özette ayrıca söyler",
        all(durum(u) == ("Güney", vt.KAYNAK_LISTE) for u in ("u01", "u02", "u03", "u06")) and durum("u04") == ("Kuzey", "elle")
        and _r["liste"] == 4 and "şube listesinden" in sb.ozet(_r), (_r, sb.ozet(_r)))

# ---------------------------------------------------------------- firma kuralı önerisi
_o = sl.firma_onerileri(con, KURUM)
kontrol("Firma kuralı önerisi: listedeki faturalarının hepsi aynı şubede ve en az 2 fatura olan firma (A → Güney); tek faturalı C önerilmez",
        [(s, sube, n) for s, _, sube, n, _ in _o] == [(F["A"][0], "Güney", 3)], _o)
con.execute("UPDATE faturalar SET birim = ?, birim_kaynak = ? WHERE uuid = 'u08'", ["Şubesi belirsiz (Hayali Kurum)", vt.KAYNAK_BELIRSIZ])
con.commit()
_n, _ek = sl.firma_kurallarini_yaz(con, KURUM, [(F["A"][0], "Güney")])
kontrol("Öneri onaylanınca firma kuralı yazılır, firmanın şubesi belirsiz faturası kurala geçer; öneri listeden düşer",
        _n == 1 and _ek == 1 and durum("u08") == ("Güney", vt.KAYNAK_FIRMA)
        and [r[3] for r in sb.firma_kurallari(con, KURUM)] == ["Güney"] and sl.firma_onerileri(con, KURUM) == [], (_n, _ek, durum("u08")))

# ---------------------------------------------------------------- yanlış şube listesini geri alma (bağımsız sınama bulgusu 09.12.2026)
_ycoz = sl.cozumle(con, KURUM, "Kuzey", pd.DataFrame([{sl.FATURA_NO: "HGD2025000000050"}]))     # metinle Güney; yanlışlıkla Kuzey listesi
sl.yaz(con, KURUM, "Kuzey", _ycoz)
kontrol("Yanlış şube seçilerek yüklenen liste yazılır (liste geçerli) ve yüklenmiş listelerde görünür",
        durum("u09") == ("Kuzey", vt.KAYNAK_LISTE) and dict(sl.listeler(con, KURUM)).get("Kuzey") == 1, (durum("u09"), sl.listeler(con, KURUM)))
_g, _kalan = sl.liste_geri_al(con, KURUM, "Kuzey")
_dcoz = sl.cozumle(con, KURUM, "Güney", pd.DataFrame([{sl.FATURA_NO: "HGD2025000000050"}]))
kontrol("“Bu şubenin listesini geri al”: fatura listeden çıkar, yeniden ayrılır; doğru şubenin listesi artık sorunsuz yüklenir; "
        "öbür şubenin listesi ve elle atama değişmez; günlüğe yazılır",
        _g == 1 and durum("u09")[1] != vt.KAYNAK_LISTE and [u for u, *_ in _dcoz["yazilacak"]] == ["u09"] and not _dcoz["sorun"]
        and all(durum(u) == ("Güney", vt.KAYNAK_LISTE) for u in ("u01", "u02", "u03", "u06")) and durum("u04") == ("Kuzey", "elle")
        and con.execute("SELECT COUNT(*) FROM islem_gunlugu WHERE islem = 'Şube listesi geri alındı'").fetchone()[0] == 1,
        (_g, _kalan, durum("u09"), _dcoz))
kontrol("Listesi olmayan şubede geri alma bir şey yapmaz; kurumun şubesi olmayan ad reddedilir",
        sl.liste_geri_al(con, KURUM, "Kuzey") == (0, 0))

# ---------------------------------------------------------------- yedek
_v = vt.kullanici_verisi(con)
kontrol("Kullanıcı verisi yedeğinde listeden verilen şubeler ayrıca saklanır",
        sorted(u for u, _ in _v.get("liste_subeler", [])) == ["u01", "u02", "u03", "u06"], _v.get("liste_subeler"))

# ---------------------------------------------------------------- sayfa
from streamlit.testing.v1 import AppTest  # noqa: E402
from streamlit.util import calc_hash  # noqa: E402

at = AppTest.from_file("app.py", default_timeout=240)
at.session_state["giris_tamam"] = True   # Okulist Analiz: zorunlu giriş şifresi atlanır (14.12.2026)
at._page_hash = calc_hash("kurum-bilgileri")
at.run()
_hata = [str(e.value)[:300] for e in at.exception]
kontrol("Kurum bilgileri › Şubeler hatasız açılır; “Geçmiş faturaların şube listesi” bölümü ve şube seçimi görünür",
        not _hata and any("şube listesi" in e.label for e in at.expander) and any(s.label == "Listenin şubesi" for s in at.selectbox), _hata)

con.close()
hata = [a for a, d in sonuclar if not d]
print(f"\n{len(sonuclar) - len(hata)} / {len(sonuclar)} test geçti")
sys.exit(1 if hata else 0)
