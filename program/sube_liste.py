"""Geçmiş alış faturalarının şube listesiyle ayrılması (istek 09.12.2026). Program tahmin etmez, kurumun kendi bildiği bilgiyle eşleştirir.

Kararlar (09.12.2026):
- Her şubeye ayrı dosya; kullanıcı yüklerken şubeyi seçer. Yalnız ALIŞ faturaları. Excel / CSV, sütun adları esnek (şablon da indirilir).
- Eşleme anahtarı fatura numarasıdır (kurumun kendi faturaları içinde); firma adı / vergi no doğrulama içindir. Bulunamayan, birden çok
  faturaya uyan, adı tutmayan ya da başka şubenin listesinde yazılı satır gerekçesiyle gösterilir ve yazılmaz; yazma tek işlemdir.
- Liste geçerlidir: metinden / firma kuralından / geçmişten bulunan şubenin önüne geçer; çelişen faturalar sayısıyla raporlanır. Elle atanmış
  faturaya dokunulmaz.
- Listeden gelen şube ayrı kaynakla (`vt.KAYNAK_LISTE` = “şube listesi”) işaretlenir; “Şubelere ayır” ve otomatik ayırma ezmez (elle gibi).
- Firmanın listedeki faturalarının hepsi aynı şubedeyse “bu firmanın faturaları hep bu şubeye” kuralı ÖNERİLİR; kullanıcı onaylar.
Kurum / şube / firma adı koda ve teste yazılmaz (testler hayali)."""
import collections
import re

import dosya_aktar as da
import sube as sb

FATURA_NO = "Fatura No"
FIRMA = "Firma"
FIRMA_VKN = "Firma Vergi No"
SUTUNLAR = (FATURA_NO, FIRMA, FIRMA_VKN)
# esnek başlıklar (dosya_aktar.anahtar biçiminde: küçük harf, Türkçe harfsiz, boşluk / noktalama yok)
BASLIKLAR = {
    FATURA_NO: ("faturano", "faturanumarasi", "faturanum", "fatno", "faturaid", "belgeno", "belgenumarasi", "evrakno", "evraknumarasi"),
    FIRMA: ("firma", "firmaadi", "firmaunvani", "cari", "cariadi", "cariunvani", "cariunvan", "unvan", "unvani", "satici", "saticiadi",
            "saticiunvani", "tedarikci", "tedarikciadi", "hesapadi"),
    FIRMA_VKN: ("firmavergino", "vergino", "vkn", "vergikimlikno", "vergikimliknumarasi", "vknkimlikno", "vkntckn", "tcknvkn", "saticivkn",
                "carivergino"),
}
EN_COK_SATIR = 20000
BASLIK_ARAMA = 20            # başlık ilk satırda değilse ilk bu kadar satırda aranır (muhasebe programı dökümlerinde üstte başlık satırları)
AD_ORANI = 0.5               # listedeki firma adının anlamlı kelimelerinin YARIDAN FAZLASI faturadaki unvanda geçmeli (“Hayali Temizlik” ≠ “Hayali Kırtasiye”)
ONERI_EN_AZ = 2              # firma kuralı önerisi için firmanın listede en az bu kadar faturası olmalı
# yalnız şirket türü ekleri yok sayılır; sektör kelimeleri (gıda, inşaat, turizm, hizmetleri…) firmayı ayırır (09.12.2026:
# “Kurmaca Gıda” “KURMACA KIRTASİYE …” ile tutuyordu)
_ONEMSIZ = {"ltd", "sti", "ltdsti", "as", "a", "s", "ve", "tic", "san", "limited", "sirketi", "sirket", "anonim", "ticaret", "sanayi"}


def no_anahtari(no):
    """Fatura numarası karşılaştırma anahtarı: boşluk ve ayraçlar atılır, büyük harf (“abc 2025-000000123” = “ABC2025000000123”)."""
    s = da.metin(no)
    return re.sub(r"[^0-9A-Z]", "", s.translate(da._TR).upper())


def _kelimeler(ad):
    return [k for k in (da.anahtar(x) for x in re.split(r"[\s.,;/&\-()]+", str(ad or ""))) if len(k) >= 2]


def ad_tutuyor(liste_adi, unvan):
    """Listedeki firma adı faturadaki unvana uyuyor mu (kısaltma ve şirket ekleri hoş görülür: “Örnek Kırtasiye Ltd.” ~ “ÖRNEK KIRTASİYE
    TİCARET LİMİTED ŞİRKETİ”). Anlamlı kelimesi kalmayan ad (yalnız “Ltd. Şti.”) doğrulamaz, tutmuyor da sayılmaz → True."""
    aranan = [k for k in _kelimeler(liste_adi) if k not in _ONEMSIZ]
    if not aranan:
        return True
    var = _kelimeler(unvan)
    tutan = sum(1 for a in aranan if any(v == a or (min(len(a), len(v)) >= 3 and (v.startswith(a) or a.startswith(v))) for v in var))
    return tutan > AD_ORANI * len(aranan)


def _vkn(v):
    s = re.sub(r"\D", "", da.metin(v))
    return s if len(s) in (10, 11) else ""


def _oku(veri, ad):
    """dosya_aktar.oku gibi (aynı denetimler), ama boş satırlar atılırken satırın dosyadaki yeri (dizin) korunur ve EN_COK_SATIR satıra
    dek okunur (bir şubenin yıllık listesi 5.000 satırı aşabilir)."""
    eski, da.EN_COK_SATIR = da.EN_COK_SATIR, 10 ** 9
    try:
        bos_satir = lambda r: all(da.bos(v) for v in r)
        import pandas as pd
        ham = da.oku(veri, ad)               # biçim / boyut / harf kodlaması / denetim karakteri; satırlar burada sıkışır
    finally:
        da.EN_COK_SATIR = eski
    # dosyadaki satır yerleri: oku boş satırları atıp dizini sıfırladığı için ham dosyada dolu satırların yeri yeniden bulunur
    uzanti = str(ad or "").lower().rsplit(".", 1)[-1]
    if uzanti in ("xlsx", "xlsm"):
        import io
        tam = pd.read_excel(io.BytesIO(veri), dtype=object, engine="openpyxl")
        yerler = [i for i in range(len(tam)) if not bos_satir(tam.iloc[i].tolist())]
        if len(yerler) == len(ham):
            ham.index = yerler
    if len(ham) > EN_COK_SATIR:
        raise da.Hata(f"Dosyada {len(ham)} satır var; bir seferde en çok {EN_COK_SATIR} satır içe aktarılır.")
    return ham


def dosya_oku(veri, ad):
    """Yüklenen dosya → tablo (sütunlar: Fatura No, Firma, Firma Vergi No; yalnız bulunanlar) ve Excel satır numaraları.
    Başlık ilk satırda değilse ilk BASLIK_ARAMA satırda aranır. Dönen: (df, satır numaraları, yok sayılan sütunlar). Hata: da.Hata."""
    df = _oku(veri, ad)

    def esle(basliklar):
        esleme = {}
        for i, c in enumerate(basliklar):
            a = da.anahtar(c)
            for hedef, adlar in BASLIKLAR.items():
                if hedef not in esleme.values() and (a == da.anahtar(hedef) or a in adlar):
                    esleme[i] = hedef
                    break
        return esleme

    esleme, ilk = esle(list(df.columns)), 0
    if FATURA_NO not in esleme.values():
        for r in range(min(BASLIK_ARAMA, len(df))):
            e = esle([da.metin(v) for v in df.iloc[r]])
            if FATURA_NO in e.values():
                esleme, ilk = e, r + 1
                break
        else:
            raise da.Hata("Dosyada fatura numarası sütunu bulunamadı. Başlığı “Fatura No” olan bir sütun gerekir (ör. “Belge No”, "
                          "“Fatura Numarası” da tanınır); şablonu indirip onun üzerine yazabilirsiniz.")
    yoksayilan = [str(c) for i, c in enumerate(df.columns) if i not in esleme and not str(c).startswith("Unnamed")] if ilk == 0 else []
    tablo = df.iloc[ilk:, list(esleme)].copy()
    tablo.columns = [esleme[i] for i in esleme]
    satir_no = [i + 2 for i in tablo.index]              # Excel'deki satır (1. satır başlık; boş satırlar atılsa da dizin korunur)
    tablo = tablo.reset_index(drop=True)
    return tablo, satir_no, yoksayilan


def cozumle(con, vkn, sube, tablo, satir_no=None):
    """Listeyi kurumun alış faturalarıyla eşleştirir; hiçbir şey yazmaz. Dönen sözlük:
    yazilacak [(uuid, fatura no, firma, önceki şube, önceki kaynak)], sorun [(satır, fatura no, firma, neden)], elle [(satır, no, firma, şube)],
    celisen [(fatura no, firma, önceki şube, önceki kaynak)] (yazılacakların içinde), zaten (aynı şubeye listeden yazılmış), tekrar, okunan."""
    vt = sb._vt()
    if sube not in sb.sube_adlari(con, vkn):
        raise ValueError(f"“{sube}” bu kurumun şubelerinden biri değil.")
    satir_no = satir_no or [i + 2 for i in range(len(tablo))]
    dizin = collections.defaultdict(list)
    for u, no, s_vkn, unvan, birim, kaynak in con.execute(
            "SELECT f.uuid, f.fatura_no, f.satici_vkn, COALESCE(sa.unvan, f.satici_unvan), f.birim, f.birim_kaynak FROM faturalar f "
            "LEFT JOIN saticilar sa ON sa.vkn = f.satici_vkn WHERE f.alici_vkn = ?", [vkn]):
        dizin[no_anahtari(no)].append((u, no, s_vkn or "", unvan or "", birim, kaynak))
    sonuc = dict(yazilacak=[], sorun=[], elle=[], celisen=[], zaten=0, tekrar=0, okunan=0)
    gorulen = set()
    sutun = lambda r, ad: da.metin(r.get(ad)) if ad in r else ""
    for i, r in enumerate(tablo.to_dict("records")):
        no, firma, f_vkn = sutun(r, FATURA_NO), sutun(r, FIRMA), _vkn(r.get(FIRMA_VKN)) if FIRMA_VKN in r else ""
        if not no:
            if firma or f_vkn:
                sonuc["sorun"].append((satir_no[i], "", firma, "fatura numarası boş"))
            continue
        sonuc["okunan"] += 1
        adaylar = dizin.get(no_anahtari(no), [])
        if not adaylar:
            sonuc["sorun"].append((satir_no[i], no, firma, "bu numarada kurumun alış faturası yüklü değil"))
            continue
        uyan = adaylar
        if f_vkn:
            uyan = [a for a in uyan if a[2] == f_vkn]
        if firma and len(uyan) != 1:
            uyan = [a for a in uyan if ad_tutuyor(firma, a[3])] or ([] if not f_vkn else uyan)
        if not uyan:
            neden = ("firmanın vergi numarası faturadakiyle tutmuyor" if f_vkn else "firma adı faturadakiyle tutmuyor") + \
                    f" (faturada: {adaylar[0][3]})" if len(adaylar) == 1 else "firma bilgisi bu numaradaki faturalardan hiçbirine uymuyor"
            sonuc["sorun"].append((satir_no[i], no, firma, neden))
            continue
        if len(uyan) > 1:
            sonuc["sorun"].append((satir_no[i], no, firma, f"numara {len(uyan)} faturaya uyuyor (farklı firmalar); firma adını ya da vergi "
                                                           "numarasını yazın"))
            continue
        u, fno, _, unvan, birim, kaynak = uyan[0]
        if firma and not ad_tutuyor(firma, unvan):
            sonuc["sorun"].append((satir_no[i], no, firma, f"firma adı faturadakiyle tutmuyor (faturada: {unvan})"))
            continue
        if u in gorulen:
            sonuc["tekrar"] += 1
            continue
        gorulen.add(u)
        if kaynak == "elle":
            sonuc["elle"].append((satir_no[i], fno, unvan, birim))
            continue
        if kaynak == vt.KAYNAK_LISTE:
            if birim == sube:
                sonuc["zaten"] += 1
            else:
                sonuc["sorun"].append((satir_no[i], fno, firma or unvan, f"“{birim}” şubesinin listesinde de yazılı; o liste yanlışsa "
                                                                          f"önce “{birim}” listesini geri alın"))
            continue
        if birim != sube and vt.kapali_ayin_faturalari(con, [u], sube):
            acilmaz = vt.hic_kapatilmamis(min(vt.kapali_ayin_faturalari(con, [u], sube).values()), [birim, sube])
            sonuc["sorun"].append((satir_no[i], fno, firma or unvan, "faturanın ayı kapalı; şubesi değişmez" + ("" if acilmaz else " (önce Yönetici ayın kilidini açar)")))
            continue
        sonuc["yazilacak"].append((u, fno, unvan, birim, kaynak))
        if birim != sube and kaynak in (vt.KAYNAK_METIN, vt.KAYNAK_FIRMA, vt.KAYNAK_GECMIS, vt.KAYNAK_TEK):
            sonuc["celisen"].append((fno, unvan, birim, kaynak))
    return sonuc


def yaz(con, vkn, sube, cozum):
    """cozumle sonucundaki faturaları şubeye yazar (tek işlem; kaynak “şube listesi”), sonra firmanın geçmişinden tamamlamayı yeniler.
    Dönen: {"yazilan", "degisen", "celisen", "tamamlanan"}."""
    vt = sb._vt()
    if sube not in sb.sube_adlari(con, vkn):
        raise ValueError(f"“{sube}” bu kurumun şubelerinden biri değil.")
    if con.in_transaction:
        con.commit()
    con.execute("BEGIN IMMEDIATE")
    degisen = 0
    try:
        for u, _, _, birim, _ in cozum["yazilacak"]:
            n = con.execute("UPDATE faturalar SET birim = ?, birim_kaynak = ? WHERE uuid = ? AND alici_vkn = ? AND birim_kaynak <> 'elle'",
                            [sube, vt.KAYNAK_LISTE, u, vkn]).rowcount
            if n and birim != sube:
                con.execute("UPDATE satirlar SET birim = ? WHERE fatura_uuid = ?", [sube, u])
                degisen += 1
        con.commit()
    except BaseException:
        con.rollback()
        raise
    tamamlanan = sb.tamamla(con, vkn)
    vt.gunluk(con, "Şube listesi içe aktarıldı", vkn, None,
              f"{sube}: {len(cozum['yazilacak'])} fatura, {degisen} şubesi değişti, {len(cozum['celisen'])} metinle çelişen, "
              f"{len(cozum['sorun'])} sorunlu satır")
    vt.veri_degisti(con)
    return dict(yazilan=len(cozum["yazilacak"]), degisen=degisen, celisen=len(cozum["celisen"]), tamamlanan=tamamlanan)


def listeler(con, vkn):
    """Şube listesinden şubesi verilmiş fatura sayısı, şubeye göre: [(şube, fatura)]."""
    return con.execute("SELECT birim, COUNT(*) FROM faturalar WHERE alici_vkn = ? AND birim_kaynak = ? GROUP BY 1 ORDER BY 1",
                       [vkn, sb._vt().KAYNAK_LISTE]).fetchall()


def liste_geri_al(con, vkn, sube):
    """Bir şubenin listesinden verilmiş şubeleri geri alır (09.12.2026: yanlış şube seçilerek yüklenen liste düzeltilemiyordu):
    o faturalar “şubesi belirsiz” yapılır ve kurum “Şubelere ayır”daki gibi yeniden ayrılır (metin, firma kuralı, firmanın geçmişi; dosyalar
    yeniden okunmaz, saklı kurum metni kullanılır). Firma kuralları ve elle atamalar değişmez. Dönen: (geri alınan, sonra hâlâ belirsiz)."""
    vt = sb._vt()
    if sube not in sb.sube_adlari(con, vkn):
        raise ValueError(f"“{sube}” bu kurumun şubelerinden biri değil.")
    belirsiz = sb.belirsiz_adi(con, vkn, sb.sube_adlari(con, vkn))
    uu = [u for (u,) in con.execute("SELECT uuid FROM faturalar WHERE alici_vkn = ? AND birim_kaynak = ? AND birim = ?",
                                    [vkn, vt.KAYNAK_LISTE, sube])]
    if not uu:
        return 0, 0
    vt.kapali_ay_denetle(con, uu, "şube listesini geri alma", birim=belirsiz)
    if con.in_transaction:
        con.commit()
    con.execute("BEGIN IMMEDIATE")
    try:
        for u in uu:
            con.execute("UPDATE faturalar SET birim = ?, birim_kaynak = ? WHERE uuid = ?", [belirsiz, vt.KAYNAK_BELIRSIZ, u])
            con.execute("UPDATE satirlar SET birim = ? WHERE fatura_uuid = ?", [belirsiz, u])
        con.commit()
    except BaseException:
        con.rollback()
        raise
    sb.subelere_ayir(con, vkn, dosyadan=False)
    kalan = con.execute(f"SELECT COUNT(*) FROM faturalar WHERE uuid IN ({','.join('?' for _ in uu)}) AND birim_kaynak = ?",
                        uu + [vt.KAYNAK_BELIRSIZ]).fetchone()[0]
    vt.gunluk(con, "Şube listesi geri alındı", vkn, sube, f"{len(uu)} fatura; {kalan} tanesi şubesi belirsiz kaldı")
    vt.veri_degisti(con)
    return len(uu), kalan


def firma_onerileri(con, vkn):
    """Listeden şubesi verilmiş faturaları HEP aynı şubede olan (en az ONERI_EN_AZ fatura) ve henüz o şubeye kuralı olmayan firmalar:
    [(satıcı vkn, firma adı, şube, listedeki fatura, şube bulunamamış fatura)]."""
    vt = sb._vt()
    kural = {s: sube for _, s, _, sube, _, _ in sb.firma_kurallari(con, vkn)}
    sonuc = []
    for s, ad, adet, cesit, sube in con.execute(
            "SELECT f.satici_vkn, COALESCE(sa.unvan, MAX(f.satici_unvan)), COUNT(*), COUNT(DISTINCT f.birim), MIN(f.birim) FROM faturalar f "
            "LEFT JOIN saticilar sa ON sa.vkn = f.satici_vkn WHERE f.alici_vkn = ? AND f.birim_kaynak = ? AND COALESCE(f.satici_vkn, '') <> '' "
            "GROUP BY f.satici_vkn ORDER BY 2", [vkn, vt.KAYNAK_LISTE]):
        if cesit != 1 or adet < ONERI_EN_AZ or kural.get(s) == sube:
            continue
        acik = con.execute("SELECT COUNT(*) FROM faturalar WHERE alici_vkn = ? AND satici_vkn = ? AND birim_kaynak IN (?, ?)",
                           [vkn, s, vt.KAYNAK_BELIRSIZ, vt.KAYNAK_GECMIS]).fetchone()[0]
        sonuc.append((s, ad, sube, adet, acik))
    return sonuc


def firma_kurallarini_yaz(con, vkn, secilen):
    """Onaylanan önerileri firma kuralı yapar: secilen [(satıcı vkn, şube)]. Firmanın şubesi belirsiz / geçmişten tamamlanmış faturaları da
    kurala geçer (sube.belirsizleri_ata'daki gibi). Dönen: (kural sayısı, kuralla şubesi yazılan fatura)."""
    vt = sb._vt()
    adlar = set(sb.sube_adlari(con, vkn))
    if any(sube not in adlar for _, sube in secilen):
        raise ValueError("Seçilen şubelerden biri bu kurumun şubelerinden değil.")
    if con.in_transaction:
        con.commit()
    con.execute("BEGIN IMMEDIATE")
    ek = 0
    try:
        for s, sube in secilen:
            con.execute("INSERT OR REPLACE INTO sube_firmalari (vkn, satici_vkn, sube, zaman) VALUES (?, ?, ?, datetime('now', 'localtime'))",
                        [vkn, s, sube])
            for (u,) in con.execute("SELECT uuid FROM faturalar WHERE alici_vkn = ? AND satici_vkn = ? AND birim_kaynak IN (?, ?)",
                                    [vkn, s, vt.KAYNAK_BELIRSIZ, vt.KAYNAK_GECMIS]).fetchall():
                if vt.kapali_ayin_faturalari(con, [u], sube):
                    continue                            # kapalı ayın faturası bugünkü şubesinde kalır
                con.execute("UPDATE faturalar SET birim = ?, birim_kaynak = ? WHERE uuid = ?", [sube, vt.KAYNAK_FIRMA, u])
                con.execute("UPDATE satirlar SET birim = ? WHERE fatura_uuid = ?", [sube, u])
                ek += 1
        con.commit()
    except BaseException:
        con.rollback()
        raise
    vt.gunluk(con, "Şube listesinden firma kuralı", vkn, None, f"{len(secilen)} kural, {ek} fatura")
    vt.veri_degisti(con)
    return len(secilen), ek


def sablon():
    """Boş şablon (.xlsx): başlık + iki hayali örnek satır."""
    import io

    import pandas as pd
    tampon = io.BytesIO()
    with pd.ExcelWriter(tampon, engine="openpyxl") as yazici:
        pd.DataFrame([["ABC2025000000123", "Örnek Kırtasiye Ltd. Şti.", ""], ["XYZ2025000004567", "Örnek Temizlik A.Ş.", "1234567890"]],
                     columns=list(SUTUNLAR)).to_excel(yazici, index=False, sheet_name="Şube listesi")
        yazici.book.properties.creator = "Okulist"
    return tampon.getvalue()
