"""E-fatura sisteminden (entegratör / GİB portalı) indirilen fatura durum listesini okur ve
reddedilen / iptal edilen faturaları bulur.

Liste Excel (.xlsx) ya da CSV olabilir; sütun adları sistemden sisteme değiştiği için sütunlar
içeriğe ve başlığa bakılarak bulunur, kullanıcı ekrandan değiştirebilir:
  - ETTN (UUID): 8-4-4-4-12 biçiminde değerler
  - Fatura no: 3 karakter + 13 rakam (ör. ABC2026000000125)
  - Durum: başlığında durum / yanıt / cevap / statü geçen ya da değerlerinde kabul / red / iptal geçen sütun
Eşleştirme önce ETTN ile, yoksa fatura numarasıyla yapılır."""
import io
import re

import pandas as pd
import pandas_ayar  # noqa: F401  (Akıllı Uygulama Denetimi: pyarrow parçalarına gerek kalmasın)

import gruplama as g
import veritabani as vt

UUID_DESENI = re.compile(r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$")
NO_DESENI = re.compile(r"^[A-Z0-9ÇĞİÖŞÜ]{3}\d{13}$")
DURUM_BASLIK = ("durum", "yanit", "cevap", "statu", "status", "sonuc")


def durum_cevir(deger):
    """Sistemdeki durum metnini programın durumuna çevirir; ilgisizse None."""
    t = g.anahtar(str(deger or ""))
    if not t:
        return None
    if "iptal" in t:
        return vt.DURUM_IPTAL
    if re.search(r"\bred\b|reddedil|\bret\b|reject", t):
        return vt.DURUM_REDDEDILDI
    return None


def oku(icerik, dosya_adi):
    """Dosyayı tablo olarak okur; başlık satırını ilk 20 satır içinde arar. Dönen: DataFrame (metin)."""
    ad = dosya_adi.lower()
    if ad.endswith((".csv", ".txt")):
        metin = None
        for kod in ("utf-8-sig", "cp1254", "latin-1"):
            try:
                metin = icerik.decode(kod); break
            except UnicodeDecodeError:
                continue
        ayirici = ";" if metin.count(";") > metin.count(",") else ","
        ham = pd.read_csv(io.StringIO(metin), sep=ayirici, header=None, dtype=str)
    elif ad.endswith(".xls"):
        raise ValueError("Eski .xls biçimi okunamıyor; dosyayı Excel'de açıp “.xlsx” olarak kaydedin.")
    else:
        import dosya_aktar as da
        try:
            da.excel_denetle(icerik, 100000)
        except da.Hata as e:
            raise ValueError(str(e)) from None
        ham = pd.read_excel(io.BytesIO(icerik), header=None, dtype=str)
    ham = ham.dropna(how="all").reset_index(drop=True)
    # başlık: en çok dolu ve metin hücreli, içinde bilinen bir anahtar kelime geçen ilk satır
    bas = 0
    for i in range(min(20, len(ham))):
        satir = " ".join(g.anahtar(str(x)) for x in ham.iloc[i].dropna())
        if any(k in satir for k in ("fatura", "ettn", "uuid", "durum", "yanit")) and ham.iloc[i].notna().sum() >= 2:
            bas = i; break
    basliklar = []
    for j, x in enumerate(ham.iloc[bas]):
        b = str(x).strip() if pd.notna(x) else f"Sütun {j + 1}"
        while b in basliklar: b += " "
        basliklar.append(b)
    df = ham.iloc[bas + 1:].copy()
    df.columns = basliklar
    return df.dropna(how="all").reset_index(drop=True)


def sutunlari_bul(df):
    """{'uuid': ad|None, 'no': ad|None, 'durum': ad|None}"""
    def oran(sutun, desen):
        d = df[sutun].dropna().astype(str).str.strip()
        return (d.str.match(desen)).mean() if len(d) else 0
    sonuc = {"uuid": None, "no": None, "durum": None}
    puan = {k: 0.0 for k in sonuc}
    for s in df.columns:
        u = oran(s, UUID_DESENI)
        if u > puan["uuid"] and u >= 0.5: sonuc["uuid"], puan["uuid"] = s, u
        n = oran(s, NO_DESENI)
        if n > puan["no"] and n >= 0.5: sonuc["no"], puan["no"] = s, n
        d = df[s].dropna().astype(str)
        tanin = d.map(lambda v: durum_cevir(v) is not None or "kabul" in g.anahtar(v)).mean() if len(d) else 0
        baslik = any(k in g.anahtar(str(s)) for k in DURUM_BASLIK)
        p = tanin + (0.5 if baslik else 0)
        if p > puan["durum"] and (tanin > 0 or baslik): sonuc["durum"], puan["durum"] = s, p
    return sonuc


def eslestir(con, df, sutunlar):
    """Listede reddedildi / iptal görünen faturaları programdaki faturalarla eşleştirir.
    Dönen: (eşleşenler DataFrame, listedeki red/iptal satır sayısı, eşleşmeyen satırlar DataFrame)"""
    if not sutunlar.get("durum") or not (sutunlar.get("uuid") or sutunlar.get("no")):
        raise ValueError("Durum sütunu ile ETTN ya da fatura no sütunu seçilmeli.")
    liste = df.copy()
    liste["_durum"] = liste[sutunlar["durum"]].map(durum_cevir)
    liste = liste[liste["_durum"].notna()]
    faturalar = pd.read_sql_query(
        "SELECT f.uuid, f.fatura_no, f.tarih, COALESCE(sa.unvan, f.satici_unvan) AS firma, f.birim, "
        "f.tl_gider, (SELECT durum FROM fatura_durum d WHERE d.uuid = f.uuid) AS mevcut "
        "FROM faturalar f LEFT JOIN saticilar sa ON sa.vkn = f.satici_vkn", con)
    uuid_ile = {u.lower(): i for i, u in enumerate(faturalar["uuid"])}
    no_ile = {}
    for i, n in enumerate(faturalar["fatura_no"]):
        no_ile.setdefault(str(n).strip().upper(), []).append(i)
    kayit, eslesmeyen = [], []
    for _, r in liste.iterrows():
        idx = None
        if sutunlar.get("uuid"):
            idx = uuid_ile.get(str(r[sutunlar["uuid"]]).strip().lower())
        if idx is None and sutunlar.get("no"):
            adaylar = no_ile.get(str(r[sutunlar["no"]]).strip().upper(), [])
            idx = adaylar[0] if len(adaylar) == 1 else None
        if idx is None:
            eslesmeyen.append(r); continue
        f = faturalar.iloc[idx]
        kayit.append({"uuid": f["uuid"], "fatura_no": f["fatura_no"], "tarih": f["tarih"], "firma": f["firma"],
                      "birim": f["birim"], "tutar": f["tl_gider"], "yeni": r["_durum"], "mevcut": f["mevcut"],
                      "listedeki": str(r[sutunlar["durum"]])})
    es = pd.DataFrame(kayit, columns=["uuid", "fatura_no", "tarih", "firma", "birim", "tutar", "yeni", "mevcut", "listedeki"])
    es = es.drop_duplicates("uuid")
    return es, len(liste), pd.DataFrame(eslesmeyen)


SON_ATLANAN = []      # son `uygula` çağrısında, satırları stoğa alınmış olduğu için işaretlenmeyen faturaların numaraları


def uygula(con, eslesenler, dosya_adi):
    """Eşleşen faturaları işaretler (zaten aynı durumda olanlara dokunmaz). Satırları stoğa alınmış fatura işaretlenmez (önce stok girişi
    geri alınır – yayın öncesi inceleme 28.11.2026); numaraları SON_ATLANAN'da kalır. Dönen: işaretlenen sayı."""
    from datetime import datetime
    n = 0
    zaman = datetime.now().isoformat(timespec="seconds")
    stokta = vt.stoga_alinmis_faturalar(list(eslesenler["uuid"])) if len(eslesenler) else set()
    SON_ATLANAN.clear()
    for r in eslesenler.itertuples():
        if r.mevcut == r.yeni:
            continue
        if r.uuid in stokta:
            SON_ATLANAN.append(str(r.fatura_no))
            continue
        con.execute("INSERT OR REPLACE INTO fatura_durum VALUES (?, ?, ?, ?)",
                    [r.uuid, r.yeni, f"E-fatura durum listesinden ({dosya_adi}): {r.listedeki}", zaman])
        n += 1
    vt.durumlari_uygula(con)
    vt.veri_degisti(con)          # tek yedek, önbellek yenilenir
    return n
