"""Bütçe – Gerçekleşen: Kayıt Ücreti Planlama'dan gelen plan dosyası dondurulur, yıl içinde gelen faturalar
ay ay bu planla karşılaştırılır. 

Tutarlar KDV hariç TL. Dönem: 1 Eylül Y – 31 Ağustos Y+1 (plan "butceYili" = Y).
Gerçekleşen yalnız kesim ayına kadar (butce.kesim_ayi: son tam ay; ayın faturaları tamamlanmadıysa bir önceki ay) sayılır.
"""

import json
from datetime import date, datetime

import pandas as pd
import pandas_ayar  # noqa: F401  (Akıllı Uygulama Denetimi: pyarrow parçalarına gerek kalmasın)

import bolumler
import butce
from arayuz_ortak import yuzde_iyelik
import demirbas
import veritabani as vt

PLAN_TUR = "kayit-ucreti/plan"
PLAN_METIN_ALANLARI = ("ad", "kademe")   # gelir.sinif satırlarında metin olan alanlar
AY_KISA = ["Eyl", "Eki", "Kas", "Ara", "Oca", "Şub", "Mar", "Nis", "May", "Haz", "Tem", "Ağu"]


class PlanHatasi(ValueError):
    pass


KIMLIKSIZ_PLAN = ("Plan dosyasında kimlik bilgisi yok; dosya eksik ya da değiştirilmiş olabilir. Planlamanın Sonuç ekranındaki "
                  "“Planı indir” düğmesiyle yeniden indirin.")


# ---------------------------------------------------------------- plan dosyası
def plan_oku(metin):
    """JSON metni → plan sözlüğü; sözleşmeye uymuyorsa PlanHatasi."""
    try:
        p = json.loads(metin)
    except (ValueError, TypeError):
        raise PlanHatasi("Dosya okunamadı (JSON değil).")
    if not isinstance(p, dict) or p.get("tur") != PLAN_TUR:
        raise PlanHatasi("Bu dosya Kayıt Ücreti Planlama'nın plan dosyası değil "
                         "(planlamanın Sonuç ekranındaki “Planı indir” düğmesiyle alınır).")
    if not str(p.get("kimlik") or "").strip():
        # planlama her plan dosyasına kimlik yazar; kimliksiz dosya aynı kuruma iki kez yüklenebiliyordu (gözden geçirme 06.12.2026)
        raise PlanHatasi(KIMLIKSIZ_PLAN)
    try:
        y = int(p["butceYili"])
        aylar = list(p["aylar"])
    except (KeyError, TypeError, ValueError):
        raise PlanHatasi("Plan dosyasında bütçe yılı ya da aylar eksik.")
    if aylar != butce.donem_aylari(y):
        raise PlanHatasi("Plan dosyasındaki aylar bütçe yılının Eylül–Ağustos dönemine uymuyor.")
    import math

    def sayi(x, ne):          # sabotaj incelemesi 26.11.2026: metin / NaN / sonsuz değerli plan Bütçe – Gerçekleşen sayfalarını çökertiyordu
        if x is None:
            return
        try:
            v = float(x)
        except (TypeError, ValueError):
            raise PlanHatasi(f"Plan dosyasında sayı olmayan değer var ({ne}). Dosya değiştirilmiş olabilir; planlamadan yeniden indirin.")
        if not math.isfinite(v) or abs(v) > 1e13:
            raise PlanHatasi(f"Plan dosyasında geçersiz tutar var ({ne}).")
    for g in p.get("gider") or []:
        if not isinstance(g, dict) or len(g.get("aylik") or []) != 12:
            raise PlanHatasi(f"{g.get('kod') if isinstance(g, dict) else '?'} gider kaleminin aylık dağılımı 12 ay değil.")
        sayi(g.get("tutar"), f"{g.get('kod')} tutar")
        for x in g["aylik"]:
            sayi(x, f"{g.get('kod')} aylık")
    for bolum in ("personel", "gelir"):
        b = p.get(bolum)
        if b is not None and not isinstance(b, dict):
            raise PlanHatasi(f"Plan dosyasının {bolum} bölümü bozuk.")
        for a, x in (b or {}).items():
            if isinstance(x, list):
                for y in x:
                    if isinstance(y, dict):
                        # planlamanın sınıf satırları (gelir.sinif: ad, kademe + tutarlar; 11.12.2026 düzeltmesi – V.1.0'dan beri her plan
                        # burada reddediliyordu): ad / kademe metin, öbür alanlar sayı denetiminden geçer
                        for k, v in y.items():
                            if k in PLAN_METIN_ALANLARI:
                                if v is not None and not isinstance(v, str):
                                    raise PlanHatasi(f"Plan dosyasında geçersiz değer var ({bolum}.{a}.{k}).")
                            else:
                                sayi(v, f"{bolum}.{a}.{k}")
                    else:
                        sayi(y, f"{bolum}.{a}")
            elif not isinstance(x, (dict, str)):
                sayi(x, f"{bolum}.{a}")
    return p


def plan_kaydet(con, plan, birim):
    """Planı dondurarak kaydeder (içerik değiştirilmez). Aynı kurumda aynı plan dosyası ikinci kez yüklenemez."""
    if not str(plan.get("kimlik") or "").strip():
        raise PlanHatasi(KIMLIKSIZ_PLAN)
    if con.execute("SELECT 1 FROM butce_planlari WHERE birim = ? AND kimlik = ?",
                   [birim, plan.get("kimlik")]).fetchone():
        raise PlanHatasi("Bu plan dosyası bu kurum için zaten yüklenmiş.")
    cur = con.execute(
        "INSERT INTO butce_planlari (birim, donem, ad, kimlik, olusturma, yuklenme, icerik) VALUES (?, ?, ?, ?, ?, ?, ?)",
        [birim, int(plan["butceYili"]), plan.get("ad") or "Plan", plan.get("kimlik"), plan.get("olusturma"),
         datetime.now().isoformat(timespec="seconds"), json.dumps(plan, ensure_ascii=False)])
    import hashlib                 # sabotaj incelemesi: plan yükleme / silme iz bırakır (dondurulmuş planın sessizce değiştirilmesine karşı)
    vt.gunluk(con, "Bütçe planı yüklendi", f"{birim} {plan.get('butceYili')} – {plan.get('ad') or 'Plan'}", None,
              "özet " + hashlib.sha256(json.dumps(plan, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()[:16])
    con.commit()
    return cur.lastrowid


def planlar(con, birim=None, donem=None):
    """Kayıtlı planlar (en yeni önce): [{id, birim, donem, ad, olusturma, yuklenme}]."""
    k, d = ["1=1"], []
    if birim:
        k.append("birim = ?"); d.append(birim)
    if donem is not None:
        k.append("donem = ?"); d.append(int(donem))
    return [dict(zip(["id", "birim", "donem", "ad", "olusturma", "yuklenme"], r)) for r in con.execute(
        f"SELECT id, birim, donem, ad, olusturma, yuklenme FROM butce_planlari WHERE {' AND '.join(k)} "
        "ORDER BY donem DESC, yuklenme DESC, id DESC", d)]


def plan_getir(con, plan_id):
    r = con.execute("SELECT birim, icerik FROM butce_planlari WHERE id = ?", [plan_id]).fetchone()
    if not r:
        return None, None
    return r[0], json.loads(r[1])


def plan_sil(con, plan_id):
    r = con.execute("SELECT birim, donem, ad, icerik FROM butce_planlari WHERE id = ?", [plan_id]).fetchone()
    con.execute("DELETE FROM butce_planlari WHERE id = ?", [plan_id])
    if r:
        import hashlib
        vt.gunluk(con, "Bütçe planı silindi", f"{r[0]} {r[1]} – {r[2]}", "özet " + hashlib.sha256(
            json.dumps(json.loads(r[3]), ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()[:16], None)
    con.commit()


# ---------------------------------------------------------------- gerçekleşen
def aylik_gider(con, birim, donem, kesim):
    """{hesap kodu: [12 ay]} – Bütçe Tablosu eşlemesiyle; kesim ayından sonraki aylar None."""
    aylar = butce.donem_aylari(donem)
    df = pd.read_sql_query(
        "SELECT fatura_uuid, sira, tarih, birim, grup, COALESCE(alt_grup, '') AS alt_grup, mal_adi, miktar, tl_net_tutar AS tutar "
        "FROM satirlar WHERE birim = ? AND analiz = 1 AND tarih >= ? AND tarih < ? AND tl_net_tutar IS NOT NULL",
        con, params=[birim, f"{aylar[0]}-01", f"{butce._ay_ekle(aylar[-1], 1)}-01"])
    sonuc = {}
    if not df.empty:
        elle, sinirlar = butce.kullanici_eslemesi(con), demirbas.sinirlar(con)
        df["kod"] = [butce._kod_ve_ad(r, elle, sinirlar)[0] for r in df.itertuples()]
        df["ay"] = df["tarih"].str.slice(0, 7)
        t = df.groupby(["kod", "ay"])["tutar"].sum()
        for kod in df["kod"].unique():
            sonuc[kod] = [float(t.get((kod, a), 0.0)) for a in aylar]
    # Faturasız kira: muhtasar beyannamesindeki kira (041) ödemeleri Bina kirası (740.07) gerçekleşenine eklenir
    import muhtasar
    kira = muhtasar.kira_odemeleri(con, [birim])
    if not kira.empty:
        k = sonuc.setdefault(KIRA_KODU, [0.0] * 12)
        for r in kira.itertuples():
            if r.ay in aylar:
                k[aylar.index(r.ay)] += float(r.gayrisafi)
    # e-faturası olmayan gider belgeleri (fiş, çalışan adına fatura): Muhasebe › Gider belgeleri
    for kod, aylik in gider_belgeleri(birim, aylar, con).items():
        k = sonuc.setdefault(kod, [0.0] * 12)
        for i, v in enumerate(aylik):
            k[i] += v
    for kod in sonuc:
        sonuc[kod] = [v if kesim and a <= kesim else None for v, a in zip(sonuc[kod], aylar)]
    return sonuc


def gider_belgeleri(birim, aylar, ana_con=None):
    """Kayıt ve Muhasebe modülünde girilen gider belgelerinin bu birime düşen aylık gideri {bütçe kodu: [12 ay TL]}.
    Modül hiç kullanılmadıysa (kayit.db yoksa) boş."""
    if not bolumler.bolum_var("kayit"):        # Okulist Analiz (açık kopya): kayıt bölümünün dosyaları yok
        return {}
    try:
        return bolumler.yukle("kayit_gider").butce_gerceklesen(birim, aylar, ana_con)
    except Exception:            # modül dosyası / veritabanı okunamazsa bütçe ekranı yine açılır
        return {}


def fatura_disi_kodlar(con, birim, aylar):
    """Verilen aylarda gerçekleşenine e-fatura DIŞINDA bir kaynak da giren bütçe kalemleri: beyannamedeki kira, gider belgeleri (V.1.1.7, R-7)."""
    import muhtasar
    aylar = list(aylar)
    kira = muhtasar.kira_odemeleri(con, [birim])
    kodlar = {KIRA_KODU} if not kira.empty and any(r.ay in aylar and abs(float(r.gayrisafi)) >= 0.005 for r in kira.itertuples()) else set()
    return kodlar | {kod for kod, aylik in gider_belgeleri(birim, aylar, con).items() if any(abs(v) >= 0.005 for v in aylik)}


def kalem_durumu(con, birim, ay, ek=None, gercek=None):
    """Bir ayın bütçe kalemi durumu (bütçe aşım uyarısı). ay: 'YYYY-AA'. ek: {bütçe kodu: TL} – kaydedilmek üzere
    olan (henüz gerçekleşene girmemiş) gider; verilirse yalnız bu kodlar döner. gercek: önceden hesaplanmış aylik_gider.
    Dönen: {"plan": plan bilgisi ya da None, "donem", "ay", "satirlar": [{kod, ad, plan_ay, gercek_ay, yeni, sonra_ay,
    plan_ytd, gercek_ytd, sonra_ytd, plan_yil, durum}]}; durum: asim (aylık bütçe aşılıyor), donem_asim (ay içinde ama dönem
    başından bugüne aşılıyor), yaklasti (aylık bütçenin %90'ı), plansiz (planda bu kalem yok / sıfır), ileride (planda yalnız ileriki aylarda var), uygun."""
    y, m = int(ay[:4]), int(ay[5:7])
    donem = y if m >= 9 else y - 1
    pl = planlar(con, birim, donem)
    sonuc = {"plan": pl[0] if pl else None, "donem": donem, "ay": ay, "satirlar": []}
    if not pl:
        return sonuc
    _, p = plan_getir(con, pl[0]["id"])
    aylar = butce.donem_aylari(donem)
    i = aylar.index(ay)
    if gercek is None:
        gercek = aylik_gider(con, birim, donem, aylar[-1])
    plan_kod = {str(g["kod"]): [float(x) for x in g["aylik"]] for g in p.get("gider") or []}
    adlar = {str(g["kod"]): g.get("ad") for g in p.get("gider") or []}
    kodlar = list(ek) if ek else sorted(set(plan_kod) | {k for k, v in gercek.items() if any(v)})
    for kod in kodlar:
        pa = plan_kod.get(kod, [0.0] * 12)
        ga = [v or 0.0 for v in (gercek.get(kod) or [0.0] * 12)]
        yeni = float((ek or {}).get(kod, 0.0))
        plan_ay, gercek_ay = pa[i], ga[i]
        plan_ytd, gercek_ytd = sum(pa[:i + 1]), sum(ga[:i + 1])
        sonra_ay, sonra_ytd = gercek_ay + yeni, gercek_ytd + yeni
        if plan_ay <= 0 and plan_ytd <= 0:
            durum = "ileride" if sum(pa) > 0 else "plansiz"          # R-52: planda var ama yalnız ileriki aylarda
        elif sonra_ay > plan_ay + 0.005:
            durum = "asim"
        elif sonra_ytd > plan_ytd + 0.005:
            durum = "donem_asim"
        elif plan_ay > 0 and sonra_ay >= 0.9 * plan_ay:
            durum = "yaklasti"
        else:
            durum = "uygun"
        sonuc["satirlar"].append({"kod": kod, "ad": adlar.get(kod) or butce.KOD_ADI.get(kod, kod), "plan_ay": plan_ay,
                                  "gercek_ay": gercek_ay, "yeni": yeni, "sonra_ay": sonra_ay, "plan_ytd": plan_ytd,
                                  "gercek_ytd": gercek_ytd, "sonra_ytd": sonra_ytd, "plan_yil": sum(pa), "durum": durum,
                                  # 2.6 (21.12.2026): yıllık bütçenin kullanılan payı – dönemin bütün aylarının gerçekleşeni (bu fiş hariç / dahil)
                                  "gercek_yil": sum(ga), "sonra_yil": sum(ga) + yeni})
    return sonuc


def yillik_kullanim(s):
    """2.6: kalem_durumu satırı → (seviye, metin) ya da None (yıllık bütçe yoksa). Seviye: 'error' (%100 üstü), 'warning' (%90 üstü), 'info'.
    Yalnız bilgidir; kaydı engellemez."""
    if not s.get("plan_yil") or s["plan_yil"] <= 0:
        return None
    x = s["gercek_yil"] / s["plan_yil"] * 100
    y = s["sonra_yil"] / s["plan_yil"] * 100
    seviye = "error" if y > 100 + 1e-9 else "warning" if y > 90 + 1e-9 else "info"
    metin = (f"**{s['kod']} {s['ad']}**: bu kalemde yıllık bütçenin {_yuzde_ekli(x)} kullanıldı; bu fişle %{_yuzde(y)} olur "
             f"({_tl(s['sonra_yil'])} / {_tl(s['plan_yil'])} TL).")
    return seviye, metin


def _yuzde(v):
    return f"{v:.1f}".replace(".", ",") if v < 10 else f"{v:.0f}"


def _yuzde_ekli(v):
    """“%96'sı”, “%5,5'i”, “%3,2'si” (V.1.1.4, sınama F-12 eki): kesirli sayıda ek son okunan rakama (virgülden sonraki) göre."""
    s = _yuzde(v)
    ek = yuzde_iyelik(int(s[-1]) if "," in s else int(s)).split("'")[1]
    return f"%{s}'{ek}"


AY_ADLARI = ["Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık"]


def _tl(v):
    return f"{v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def uyari_metni(s, ay, yeni_var=True):
    """kalem_durumu satırı → kullanıcıya gösterilecek tek cümle (aşım / yaklaşma / plansız); uygunsa None."""
    ad = f"{s['kod']} {s['ad']}"
    ay_adi = f"{AY_ADLARI[int(ay[5:7]) - 1]} {ay[:4]}"
    ile = "bu belgeyle " if yeni_var and s["yeni"] else ""
    if s["durum"] == "asim":
        fark = s["sonra_ay"] - s["plan_ay"]
        yuzde = f" (%{fark / s['plan_ay'] * 100:.0f})" if s["plan_ay"] else ""
        return (f"**{ad}** kaleminin {ay_adi} aylık bütçesini aştınız: bütçe {_tl(s['plan_ay'])} TL, gerçekleşen {ile}"
                f"{_tl(s['sonra_ay'])} TL – aşım {_tl(fark)} TL{yuzde}.")
    if s["durum"] == "donem_asim":
        return (f"**{ad}**: {ay_adi} bütçesi içinde, ancak dönem başından bu aya kadarki bütçe aşılıyor "
                f"(bütçe {_tl(s['plan_ytd'])} TL, gerçekleşen {ile}{_tl(s['sonra_ytd'])} TL).")
    if s["durum"] == "yaklasti":
        return (f"**{ad}**: {ay_adi} bütçesinin {yuzde_iyelik(s['sonra_ay'] / s['plan_ay'] * 100)} kullanıldı "
                f"({_tl(s['sonra_ay'])} / {_tl(s['plan_ay'])} TL).")
    if s["durum"] == "ileride" and (s["sonra_ay"] or s["yeni"]):
        return (f"**{ad}**: bütçe planında ileriki aylarda var ({_tl(s['plan_yil'])} TL), {ay_adi} ayına kadar ayrılan tutar yok; "
                f"bu ay {_tl(s['sonra_ay'])} TL gider yazılıyor.")
    if s["durum"] == "plansiz" and (s["sonra_ay"] or s["yeni"]):
        return f"**{ad}** kalemi bütçe planında yok (ya da sıfır); bu ay {_tl(s['sonra_ay'])} TL gider yazılıyor."
    return None


def asim_ozeti(con, birimler, aylar):
    """Fatura yüklendikten sonra: verilen aylarda bütçesi aşılan kalemler [(birim, ay, satır)] (yalnız 'asim')."""
    sonuc = []
    for b in birimler:
        onbellek = {}
        for ay in sorted(set(aylar)):
            donem = int(ay[:4]) if int(ay[5:7]) >= 9 else int(ay[:4]) - 1
            if not planlar(con, b, donem):
                continue
            if donem not in onbellek:
                onbellek[donem] = aylik_gider(con, b, donem, butce.donem_aylari(donem)[-1])
            d = kalem_durumu(con, b, ay, gercek=onbellek[donem])
            sonuc += [(b, ay, s) for s in d["satirlar"] if s["durum"] == "asim"]
    return sonuc


KIRA_KODU = "740.07"


def kira_cift_sayim(con, birim, donem):
    """Aynı ayda hem faturalı kira (740.07) hem beyannamede kira stopajı (041) varsa o aylar (çift sayım olabilir)."""
    import muhtasar
    aylar = butce.donem_aylari(donem)
    kira = muhtasar.kira_odemeleri(con, [birim])
    if kira.empty:
        return []
    df = pd.read_sql_query(
        "SELECT fatura_uuid, sira, tarih, birim, grup, COALESCE(alt_grup, '') AS alt_grup, mal_adi, miktar, tl_net_tutar AS tutar FROM satirlar "
        "WHERE birim = ? AND analiz = 1 AND tarih >= ? AND tarih < ? AND tl_net_tutar IS NOT NULL",
        con, params=[birim, f"{aylar[0]}-01", f"{butce._ay_ekle(aylar[-1], 1)}-01"])
    if df.empty:
        return []
    elle, sinirlar = butce.kullanici_eslemesi(con), demirbas.sinirlar(con)
    df["kod"] = [butce._kod_ve_ad(r, elle, sinirlar)[0] for r in df.itertuples()]
    fat = set(df.loc[df["kod"] == KIRA_KODU, "tarih"].str.slice(0, 7))
    return sorted(fat & set(kira["ay"]) & set(aylar))


def aylik_satis(con, birim, donem, kesim):
    """Satış faturaları (KDV hariç): {"paket": [12], "kitap": [12], "diger": [12]}, öğrenci {ay: adet}."""
    import satis
    aylar = butce.donem_aylari(donem)
    df = satis.satirlar(con, birim, f"{aylar[0]}-01", f"{aylar[-1]}-31")
    bos = {k: [0.0] * 12 for k in ("paket", "kitap", "diger")}
    if df.empty:
        return bos, {}
    grup = {satis.EGITIM: "paket", satis.YEMEK: "paket", satis.KITAP: "kitap", satis.KIRTASIYE: "kitap"}
    df = df.assign(g=df["kalem"].map(lambda k: grup.get(k, "diger")))
    t = df.groupby(["g", "ay"])["tutar"].sum()
    sonuc = {k: [float(t.get((k, a), 0.0)) if kesim and a <= kesim else None for a in aylar] for k in bos}
    return sonuc, satis.aylik_ogrenci(df)


# ---------------------------------------------------------------- karşılaştırma
def gidisat_kalanlari(con, birim, donem, kesim, bugun=None, eksik=None):
    """gider kaleminin kalan aylarının gidişata göre tahmini {kod: TL} – Bütçe tablosundaki beklenen giderle AYNI hesap
    (butce.beklenen_gider: beklenen − bu dönemin gerçekleşeni = geçen dönemin kalan ayları × (1 + büyüme), yeni kalemde yıla oranlama).
    Faturadan beslenmeyen kalem (kira beyannameden, faturasız giderler) listede yoktur; onlarda kalan aylar için plan kullanılır.
    eksik: sözlük verilirse geçen dönemin ortalamayla tamamlanan aylarıyla doldurulur: {"aylar": [...], "metin": "..."} (V.1.1.7)."""
    try:
        b = butce.beklenen_gider(con, birim, donem, bugun, kesim)
        t = b["tablo"]
    except Exception:
        return {}
    if eksik is not None and b.get("eksik_metin"):
        eksik.update(aylar=list(b["eksik_aylar"]), metin=b["eksik_metin"])
    return {str(r.kod): float(r.beklenen) - float(r.gercek) for r in t.itertuples()}


def _gelir_plani(p):
    g = p.get("gelir") or {}
    paket = float(g.get("egitimPaketi") or 0) + float(g.get("takviye") or 0)
    kitap, diger = float(g.get("kitap") or 0), float(g.get("diger") or 0)
    return {"paket": [paket / 10 if m < 10 else 0.0 for m in range(12)],      # Eylül–Haziran faturalanır
            "kitap": [kitap if m == 0 else 0.0 for m in range(12)],            # dönem başında (Eylül)
            "diger": [diger / 12] * 12}


GELIR_ADLARI = {"paket": "Eğitim paketi (eğitim + etüt + yemek + takviye)", "kitap": "Kitap ve kırtasiye",
                "diger": "Diğer gelirler (yaz okulu, kıyafet, servis, diğer)"}


def _satir(kod, ad, plan, gercek, n, kalan=None):
    """kalan: kalan ayların gidişata göre tahmini (butce.beklenen_gider); None ise kalan aylar için plan."""
    plan_ytd, gercek_ytd = sum(plan[:n]), sum(v or 0.0 for v in gercek[:n])
    fark = gercek_ytd - plan_ytd
    return {"kod": kod, "ad": ad, "plan_yil": sum(plan), "plan_ytd": plan_ytd, "gercek_ytd": gercek_ytd, "fark": fark,
            "fark_yuzde": fark / plan_ytd * 100 if plan_ytd else None,
            "donem_sonu": gercek_ytd + (sum(plan[n:]) if kalan is None else kalan), "donem_sonu_kaynak": "plan" if kalan is None else "gidisat",
            "plan_aylik": plan, "gercek_aylik": gercek}


def karsilastir(con, plan_id, bugun=None, kesim=None):
    """Seçilen planı faturalarla karşılaştırır.

    Dönen: {birim, plan, donem, kesim, n (gerçekleşen ay sayısı), aylar, gider (DataFrame), gelir (DataFrame),
            ogrenci {plan, gercek, ay}, personel {plan_yil, plan_ytd, plan_aylik}, toplam {gider…, gelir…}}
    gider/gelir sütunları: kod, ad, plan_yil, plan_ytd, gercek_ytd, fark, fark_yuzde, donem_sonu, plan_aylik, gercek_aylik.
    eksik_aylar, eksik_metin: gider gidişatında geçen dönemin ortalamayla tamamlanan ayları (yoksa boş).
    satis_var: gerçekleşen aylarda satış faturası var mı (yoksa gelir gerçekleşeni 0'dır, “-%100” gösterilmez).
    donem_sonu = gerçekleşen (kesime kadar) + kalan aylar: giderde gidişat (gidisat_kalanlari – Bütçe tablosuyla aynı hesap),
    gerçekleşenine fatura dışı kaynak (beyanname, gider belgesi) giren gider kaleminde ve gelirde plan. donem_sonu_kaynak: 'gidisat' | 'plan'."""
    birim, p = plan_getir(con, plan_id)
    if p is None:
        return None
    donem = int(p["butceYili"])
    aylar = butce.donem_aylari(donem)
    bugun = str(bugun or date.today().isoformat())[:10]
    kesim = kesim or butce.kesim_ayi(con, birim, bugun)
    n = sum(1 for a in aylar if kesim and a <= kesim)
    # gider
    gercek = aylik_gider(con, birim, donem, kesim)
    plan_kod = {str(g["kod"]): g for g in p.get("gider") or []}
    eksik = {}             # geçen dönemin faturası olmayan, ortalamayla tamamlanan ayları (ekranda not)
    kalanlar = gidisat_kalanlari(con, birim, donem, kesim, bugun, eksik) if n else {}
    # V.1.1.7 (R-7): gidişat yalnız faturaları görür. Gerçekleşenine beyanname ya da gider belgesi de giren kalemde kalan aylar plandan alınır
    # (planda tutarı olmayan kalemde gidişat kalır – planın sıfırı tahmin değildir).
    planli = {kod for kod, g in plan_kod.items() if any(float(x or 0) for x in g["aylik"])}
    for kod in fatura_disi_kodlar(con, birim, aylar[:n]) & planli if n else ():
        kalanlar.pop(kod, None)
    kayit = []
    for kod, ad in butce.KODLAR:
        g = plan_kod.pop(kod, None)
        pl = [float(x) for x in g["aylik"]] if g else [0.0] * 12
        gr = gercek.pop(kod, [None if not (kesim and a <= kesim) else 0.0 for a in aylar])
        if g or any(v for v in gr if v):
            kayit.append(_satir(kod, (g or {}).get("ad") or ad, pl, gr, n, kalanlar.get(kod)))
    for kod, g in plan_kod.items():           # planda olup faturadan beslenmeyen kalemler (ör. kira faturasız olabilir)
        kayit.append(_satir(kod, g.get("ad") or kod, [float(x) for x in g["aylik"]], [None if not (kesim and a <= kesim) else 0.0 for a in aylar], n,
                            kalanlar.get(kod)))
    gider = pd.DataFrame(kayit)
    # gelir
    gp = _gelir_plani(p)
    gs, ogr = aylik_satis(con, birim, donem, kesim)
    gelir = pd.DataFrame([_satir(k, GELIR_ADLARI[k], gp[k], gs[k], n) for k in ("paket", "kitap", "diger")])
    # öğrenci: dönemin kesime kadarki son eğitim ayı (Temmuz–Ağustos hariç)
    ogr_aylar = [a for a in aylar[:n] if ogr.get(a, 0) > 0 and int(a[5:7]) not in (7, 8)]
    ogr_ay = ogr_aylar[-1] if ogr_aylar else None
    pers = p.get("personel") or {}
    pa = [float(x) for x in pers.get("aylik") or [0.0] * 12]
    # personel gerçekleşeni: muhtasar beyannamesi (kesin / ön veri); beyannamesi olmayan sonraki aylar tahmini
    import muhtasar
    pm = muhtasar.aylik_maliyet(con, birim, aylar, pa)
    gercek_aylar = [i for i, x in enumerate(pm) if x["kaynak"] in (muhtasar.KESIN, muhtasar.ON_VERI)]
    p_ytd = sum(pa[i] for i in gercek_aylar)
    g_ytd = sum(pm[i]["tutar"] for i in gercek_aylar)
    plan_kisi = float(pers.get("kisi") or 0)
    pers_sapma = muhtasar.sapma_ayristir(p_ytd, plan_kisi * len(gercek_aylar), g_ytd,
                                         sum(pm[i]["kisi"] for i in gercek_aylar)) if gercek_aylar else None
    toplam = {}
    for ad, df in (("gider", gider), ("gelir", gelir)):
        pyt, gyt = (df["plan_ytd"].sum(), df["gercek_ytd"].sum()) if not df.empty else (0.0, 0.0)
        toplam[ad] = {"plan_yil": float(df["plan_yil"].sum()) if not df.empty else 0.0, "plan_ytd": float(pyt),
                      "gercek_ytd": float(gyt), "fark": float(gyt - pyt), "fark_yuzde": (gyt - pyt) / pyt * 100 if pyt else None,
                      "donem_sonu": float(df["donem_sonu"].sum()) if not df.empty else 0.0}
    satis_var = any(ogr.get(a, 0) > 0 for a in aylar[:n]) or any(v for k_ in gs for v in (gs[k_][:n] or []) if v)
    return {"birim": birim, "plan": p, "donem": donem, "kesim": kesim, "n": n, "aylar": aylar, "gider": gider, "satis_var": satis_var,
            "eksik_aylar": eksik.get("aylar", []), "eksik_metin": eksik.get("metin", ""),
            "gelir": gelir, "ogrenci": {"plan": (p.get("gelir") or {}).get("ogrenci"), "gercek": ogr.get(ogr_ay) if ogr_ay else None, "ay": ogr_ay},
            "personel": {"plan_yil": float(pers.get("tutar") or 0.0), "plan_ytd": sum(pa[:n]), "plan_aylik": pa,
                         "gercek_aylik": pm, "gercek_aylar": gercek_aylar, "karsilastirma_plan": p_ytd, "karsilastirma_gercek": g_ytd,
                         "donem_sonu": sum(x["tutar"] for x in pm if x["tutar"] is not None)
                         + sum(pa[i] for i, x in enumerate(pm) if x["tutar"] is None),
                         "sapma": pers_sapma, "plan_kisi": plan_kisi},
            "kira_cift": kira_cift_sayim(con, birim, donem),
            "toplam": toplam, "ciro": ciro_ayristir(p, aylar[:n], ogr, float(gelir.loc[gelir["kod"] == "paket", "gercek_ytd"].iloc[0]))}


# ---------------------------------------------------------------- ciro farkı: adet etkisi + fiyat etkisi
def ciro_ayristir(p, gecen_aylar, ogr_aylik, gercek):
    """Eğitim paketi gelirinin plandan farkını öğrenci sayısı (adet) ve öğrenci başı gelir (fiyat) etkisine ayırır.

    Öğrenci-ay: planda öğrenci × geçen eğitim ayı (Eylül–Haziran); gerçekte her ayın eğitim faturası adedi toplamı.
      adet etkisi  = (gerçek öğrenci-ay − plan öğrenci-ay) × plan öğrenci-ay başı gelir
      fiyat etkisi = (gerçek − plan öğrenci-ay başı gelir) × plan öğrenci-ay
      karma etki   = (öğrenci-ay farkı) × (öğrenci-ay başı gelir farkı)   – iki değişimin birlikte etkisi
    Toplamı gerçekleşen − plan farkına eşittir. Eğitim ayı yoksa ya da geçen eğitim aylarında hiç eğitim faturası yoksa (satış faturası
    yüklenmemiş – : ayrıştırma anlamsız ±tutar gösteriyordu) None."""
    egitim = [a for a in gecen_aylar if int(a[5:7]) not in (7, 8)]
    g = p.get("gelir") or {}
    Np = float(g.get("ogrenci") or 0)
    yil = float(g.get("egitimPaketi") or 0) + float(g.get("takviye") or 0)
    if not egitim or Np <= 0:
        return None
    Sp = Np * len(egitim)
    rp = yil / 10 / Np
    Sa = float(sum(ogr_aylik.get(a, 0) for a in egitim))
    if Sa <= 0:
        return None
    ra = gercek / Sa
    plan = Sp * rp
    return {"ay": len(egitim), "plan_ogrenci_ay": Sp, "gercek_ogrenci_ay": Sa, "plan_basi": rp, "gercek_basi": ra,
            "plan": plan, "gercek": gercek, "fark": gercek - plan,
            "adet": (Sa - Sp) * rp, "fiyat": (ra - rp) * Sp, "karma": (Sa - Sp) * (ra - rp)}


# ---------------------------------------------------------------- iki plan sürümü
SURUM_SATIRLARI = [
    ("Öğrenci", lambda p: (p.get("gelir") or {}).get("ogrenci")),
    ("Eğitim paketi geliri (eğitim + etüt + yemek)", lambda p: (p.get("gelir") or {}).get("egitimPaketi")),
    ("Takviye ders geliri", lambda p: (p.get("gelir") or {}).get("takviye")),
    ("Kitap-kırtasiye geliri", lambda p: (p.get("gelir") or {}).get("kitap")),
    ("Diğer gelirler", lambda p: (p.get("gelir") or {}).get("diger")),
    ("TOPLAM GELİR", lambda p: (p.get("sonuc") or {}).get("topGelir")),
    ("Personel giderleri", lambda p: (p.get("personel") or {}).get("tutar")),
    ("Personel dışı işletme giderleri", lambda p: (p.get("sonuc") or {}).get("isletme")),
    ("TOPLAM GİDER", lambda p: (p.get("sonuc") or {}).get("topGider")),
    ("VERGİ ÖNCESİ KÂR / ZARAR", lambda p: (p.get("sonuc") or {}).get("vok")),
]


def surum_karsilastir(p1, p2):
    """İki plan sürümünün özeti ve gider kalemi farkları: (özet DataFrame [kalem, p1, p2, fark, fark %], kalem DataFrame)."""
    oz = []
    for ad, f in SURUM_SATIRLARI:
        a, b = f(p1), f(p2)
        a = float(a) if a is not None else None
        b = float(b) if b is not None else None
        fark = (b - a) if a is not None and b is not None else None
        oz.append({"kalem": ad, "p1": a, "p2": b, "fark": fark, "fark_yuzde": fark / abs(a) * 100 if fark is not None and a else None})
    g1 = {str(g["kod"]): g for g in p1.get("gider") or []}
    g2 = {str(g["kod"]): g for g in p2.get("gider") or []}
    kal = []
    for kod in sorted(set(g1) | set(g2)):
        a, b = float((g1.get(kod) or {}).get("tutar") or 0), float((g2.get(kod) or {}).get("tutar") or 0)
        if abs(b - a) >= 0.5:
            kal.append({"kod": kod, "ad": (g2.get(kod) or g1.get(kod)).get("ad") or kod, "p1": a, "p2": b, "fark": b - a})
    kal = pd.DataFrame(kal, columns=["kod", "ad", "p1", "p2", "fark"])
    if not kal.empty:
        kal = kal.reindex(kal["fark"].abs().sort_values(ascending=False).index).reset_index(drop=True)
    return pd.DataFrame(oz), kal


# ---------------------------------------------------------------- kayıt takibi (karar 18.11.2026)
def kayit_ekle(con, birim, donem, tarih, kayit):
    """Bugüne kadar kesin kayıt yaptıran öğrenci sayısı (birikimli). Aynı tarihte tek kayıt tutulur."""
    con.execute("DELETE FROM kayit_takip WHERE birim = ? AND donem = ? AND tarih = ?", [birim, int(donem), str(tarih)[:10]])
    con.execute("INSERT INTO kayit_takip (birim, donem, tarih, kayit) VALUES (?, ?, ?, ?)",
                [birim, int(donem), str(tarih)[:10], int(kayit)])
    con.commit()


def kayitlar(con, birim, donem):
    return [dict(zip(["id", "tarih", "kayit"], r)) for r in con.execute(
        "SELECT id, tarih, kayit FROM kayit_takip WHERE birim = ? AND donem = ? ORDER BY tarih", [birim, int(donem)])]


def kayit_sil(con, kayit_id):
    con.execute("DELETE FROM kayit_takip WHERE id = ?", [kayit_id])
    con.commit()


def _gun(t):
    return date.fromisoformat(str(t)[:10])


def beklenen_kayit(plan, tarih):
    """Plandaki kayıt dönemlerine göre o tarihe kadar beklenen birikimli kesin kayıt: her dönemin beklenen kaydı,
    dönem içinde günlere eşit yayılır."""
    t = _gun(tarih)
    toplam = 0.0
    for d in plan.get("kayitDonemleri") or []:
        if not d.get("bas") or not d.get("bit"):
            continue
        b, e = _gun(d["bas"]), _gun(d["bit"])
        uz = (e - b).days + 1
        if uz <= 0:
            continue
        oran = min(1.0, max(0.0, ((t - b).days + 1) / uz))
        toplam += float(d.get("beklenen") or 0) * oran
    return toplam


def _ara_deger(noktalar, t):
    """[(tarih, kayıt)] sıralı noktalarda t tarihindeki değer (doğrusal); ilk noktadan önceyse None."""
    if not noktalar or t < noktalar[0][0]:
        return None
    for (t0, v0), (t1, v1) in zip(noktalar, noktalar[1:]):
        if t0 <= t <= t1:
            return v0 + (v1 - v0) * ((t - t0).days / max(1, (t1 - t0).days))
    return float(noktalar[-1][1])


def kayit_gidisat(con, birim, donem, plan, bugun=None):
    """Son girilen kayıt sayısına göre gidişat.

    Dönen: {son {tarih, kayit}, hedef, beklenen (o tarihe kadar), tahmin (dönem başında beklenen öğrenci),
            tahmin_yuzde, ciro_etkisi (eğitim paketi geliri), gecen_yil (geçen yıl aynı tarihte), egri [(tarih, beklenen)]}
    tahmin = kayıt ÷ beklenen × hedef (kayıtlar planlanan hızla sürerse). Kayıt yoksa ya da beklenen 0 ise tahmin None."""
    hedef = float((plan.get("gelir") or {}).get("ogrenci") or 0)
    k = kayitlar(con, birim, donem)
    sonuc = {"son": k[-1] if k else None, "hedef": hedef, "beklenen": None, "tahmin": None, "tahmin_yuzde": None,
             "ciro_etkisi": None, "gecen_yil": None, "egri": []}
    donemler_ = [d for d in plan.get("kayitDonemleri") or [] if d.get("bas") and d.get("bit")]
    if donemler_:
        noktalar = sorted({_gun(d["bas"]) for d in donemler_} | {_gun(d["bit"]) for d in donemler_})
        sonuc["egri"] = [(n.isoformat(), beklenen_kayit(plan, n)) for n in noktalar]
    if not k:
        return sonuc
    t = _gun(k[-1]["tarih"])
    bek = beklenen_kayit(plan, t)
    sonuc["beklenen"] = bek
    if bek > 0 and hedef > 0:
        tahmin = k[-1]["kayit"] / bek * hedef
        g = plan.get("gelir") or {}
        sonuc["tahmin"] = tahmin
        sonuc["tahmin_yuzde"] = (tahmin / hedef - 1) * 100
        sonuc["ciro_etkisi"] = (tahmin / hedef - 1) * (float(g.get("egitimPaketi") or 0) + float(g.get("takviye") or 0))
    onceki = [(_gun(x["tarih"]), x["kayit"]) for x in kayitlar(con, birim, int(donem) - 1)]
    try:
        gecen_t = t.replace(year=t.year - 1)
    except ValueError:                      # 29 Şubat
        gecen_t = t.replace(year=t.year - 1, day=28)
    sonuc["gecen_yil"] = _ara_deger(onceki, gecen_t)
    return sonuc


def en_cok_sapanlar(gider, adet=5):
    """Mutlak farka göre en çok sapan gider kalemleri (gerçekleşen ay yoksa boş)."""
    if gider.empty:
        return gider
    d = gider[gider["fark"].abs() >= 1].copy()
    return d.reindex(d["fark"].abs().sort_values(ascending=False).index).head(adet)


def ana_sayfa_ozeti(con, birimler, bugun=None):
    """İçinde bulunulan dönem için her kurumun en son yüklenen planına göre gider durumu (toplam).
    Plan yoksa None. Dönen: {plan_ytd, gercek_ytd, fark_yuzde, kurum (adet), donem, ad}"""
    bugun = str(bugun or date.today().isoformat())[:10]
    y, m = int(bugun[:4]), int(bugun[5:7])
    donem = y if m >= 9 else y - 1
    pyt = gyt = 0.0
    adlar, sayi = set(), 0
    for b in birimler:
        pl = planlar(con, b, donem)
        if not pl:
            continue
        k = karsilastir(con, pl[0]["id"], bugun)
        if not k or k["n"] == 0:
            continue
        pyt += k["toplam"]["gider"]["plan_ytd"]; gyt += k["toplam"]["gider"]["gercek_ytd"]
        adlar.add(pl[0]["ad"]); sayi += 1
    if not sayi:
        return None
    return {"plan_ytd": pyt, "gercek_ytd": gyt, "fark_yuzde": (gyt - pyt) / pyt * 100 if pyt else None,
            "kurum": sayi, "donem": donem, "ad": ", ".join(sorted(adlar))}


# ---------------------------------------------------------------- öğrenci senaryoları ve başabaş (01.12.2026)
SENARYO_ADLARI = ("Düşük", "Beklenen", "Yüksek")


def senaryolar(plan):
    """Planın öğrenci olasılıkları: [{ad, ogrenci, kar}] (Düşük / Beklenen / Yüksek sırasıyla) ya da [] (eski plan)."""
    import math
    os_ = (plan or {}).get("ogrenciSenaryo")
    uc = (os_.get("uc") if isinstance(os_, dict) else None) or []
    sonuc = []
    for u in uc if isinstance(uc, list) else []:
        if not isinstance(u, dict) or u.get("ad") not in SENARYO_ADLARI:
            continue
        try:
            o, k = float(u.get("ogrenci") or 0), float(u.get("kar") or 0)
        except (TypeError, ValueError):
            continue
        if math.isfinite(o) and math.isfinite(k) and 0 < o <= 1e7 and abs(k) <= 1e13:      # plan_oku tavanı (incelemesi 02.12.2026)
            sonuc.append({"ad": u["ad"], "ogrenci": o, "kar": k})
    return sorted(sonuc, key=lambda u: SENARYO_ADLARI.index(u["ad"]))


def senaryo_ozeti(plan, kesin):
    """Plan olasılıkları + bugünkü kesin kayıt. Dönen None (plan olasılık taşımıyorsa) ya da
    {uc, basabas, kesin, katki (öğrenci başı kâr katkısı), kar_bugun, fark (kesin − başa baş)}.
    V11: bugünkü kayıtla kâr = Beklenen kârı + (kesin − Beklenen öğrenci) × katkı; katkı planın Beklenen ile Düşük olasılığı
    arasındaki kâr farkı ÷ öğrenci farkı (planın kendi hesabı; yeniden hesaplanmaz)."""
    import math
    uc = senaryolar(plan)
    if not uc:
        return None
    try:
        bb = float(plan["ogrenciSenaryo"]["basabas"])
        bb = bb if math.isfinite(bb) and 0 < bb <= 1e7 else None
    except (KeyError, TypeError, ValueError):
        bb = None
    d = {u["ad"]: u for u in uc}
    b = d.get("Beklenen") or uc[len(uc) // 2]
    alt = d.get("Düşük") if d.get("Düşük") and d["Düşük"]["ogrenci"] != b["ogrenci"] else \
        d.get("Yüksek") if d.get("Yüksek") and d["Yüksek"]["ogrenci"] != b["ogrenci"] else None
    katki = (b["kar"] - alt["kar"]) / (b["ogrenci"] - alt["ogrenci"]) if alt else None
    kar_bugun = b["kar"] + (kesin - b["ogrenci"]) * katki if kesin is not None and katki is not None else None
    if kar_bugun is not None and not (math.isfinite(kar_bugun) and abs(kar_bugun) <= 1e13):
        katki = kar_bugun = None
    return {"uc": uc, "basabas": bb, "kesin": kesin, "katki": katki, "kar_bugun": kar_bugun,
            "fark": (kesin - bb) if kesin is not None and bb is not None else None}
