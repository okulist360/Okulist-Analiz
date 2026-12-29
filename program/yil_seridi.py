# Tüm hakları Dijital Eğitim'e aittir.
from datetime import date, timedelta

import arayuz
from okul_yili import RENK, TELEFON

KISA = {9: "Eyl", 10: "Eki", 11: "Kas", 12: "Ara", 1: "Oca", 2: "Şub", 3: "Mar", 4: "Nis", 5: "May", 6: "Haz", 7: "Tem", 8: "Ağu"}
UZUN = {9: "Eylül", 10: "Ekim", 11: "Kasım", 12: "Aralık", 1: "Ocak", 2: "Şubat", 3: "Mart", 4: "Nisan", 5: "Mayıs", 6: "Haziran", 7: "Temmuz", 8: "Ağustos"}
ANAHTAR = "oy_yil_seridi"
ISTEK, YIL = "_ys_istek", "_ys_yil"
GERI, ILERI = 5, 1

SAYFALAR = {
    "tahsilat": {"sirket": "th_sirket", "sekme": "sk_tahsilat", "bolum": [(("Tahsilat listesi", "Girdiğim tahsilatlar"), "tl_bas", "tl_bit")]},
    "kasa": {"sirket": "ks_sirket", "sekme": "sk_kasa", "bolum": [(("Hesap defteri",), "ks_bas", "ks_bit"), (("Gelir – gider özeti",), "gg_bas", "gg_bit")]},
    "cari": {"sirket": "cr_sirket", "sekme": "sk_cari", "bolum": [(("Cari ekstresi",), "ce_bas", "ce_bit")], "tumu": True},
    "rapor": {"sirket": "rp_sirket", "sekme": "sk_rapor", "bolum": [(("Ödeme araçları",), "rp_bas", "rp_bit")], "donem": "rp_donem"},
}


def ay_donemi(gun):
    return gun.year if gun.month >= 9 else gun.year - 1


def aylar(donem):
    return [date(donem + (m < 9), m, 1) for m in KISA]


def ay_sonu(ilk):
    return (ilk + timedelta(days=32)).replace(day=1) - timedelta(days=1)


def ay_araligi(ilk, bugun):
    son = ay_sonu(ilk)
    return ilk, bugun if ilk <= bugun <= son else son


def yil_araligi(donem, bugun):
    return date(donem, 9, 1), bugun if ay_donemi(bugun) == donem else date(donem + 1, 8, 31)


def secili_ay(bas, bit, bugun):
    if not bas or not bit or bas.day != 1 or (bas.year, bas.month) != (bit.year, bit.month):
        return None
    return bas if (bas, bit) == ay_araligi(bas, bugun) or bit == ay_sonu(bas) else None


def _aralik(durum, kb, kt):
    if durum.get(kb + "|hizli") == arayuz.TUMU:
        return None
    a = durum.get(kb), durum.get(kt)
    return a if all(isinstance(x, date) for x in a) else None


def sayfa_araligi(sayfa, durum):
    a = {_aralik(durum, kb, kt) for _, kb, kt in SAYFALAR[sayfa]["bolum"]}
    return a.pop() if len(a) == 1 else None


def _kutulara_yaz(sayfa, durum, bas, bit, bugun, tumu=False):
    for _, kb, kt in SAYFALAR[sayfa]["bolum"]:
        if tumu:
            durum[kb + "|hizli"] = arayuz.TUMU
            continue
        durum[kb], durum[kt] = bas, bit
        durum[kb + "|hizli"] = next((s for s in arayuz.HIZLI_TARIH if arayuz.hizli_aralik(s, bugun) == (bas, bit)), "Elle")


def uygula(sayfa, istek, durum, bugun, donemler=(), hedef=None):
    s = SAYFALAR[sayfa]
    alt, ust = ay_donemi(bugun) - GERI, ay_donemi(bugun) + ILERI
    try:
        if "yil" in istek:
            durum[YIL] = (sayfa, min(ust, max(alt, int(istek["yil"]))))
            return
        if "ay" in istek:
            y, a = str(istek["ay"]).split("-")
            ilk = date(int(y), int(a), 1)
            donem, (bas, bit), tumu = ay_donemi(ilk), ay_araligi(ilk, bugun), False
        else:
            donem = int(istek["butun"])
            (bas, bit), tumu = yil_araligi(donem, bugun), bool(s.get("tumu")) and donem == ay_donemi(bugun)
    except (KeyError, TypeError, ValueError):
        return
    if not alt <= donem <= ust:
        return
    durum.pop(YIL, None)
    _kutulara_yaz(sayfa, durum, bas, bit, bugun, tumu)
    if s.get("donem") and donem in donemler:
        durum[s["donem"]] = donem
    if not any(istek.get("sekme") in adlar for adlar, _, _ in s["bolum"]):
        durum[s["sekme"] + "|zorla"] = hedef or s["bolum"][0][0][0]


def veri(sayfa, durum, kapali, bugun, hedef=None):
    aralik = sayfa_araligi(sayfa, durum)
    y = durum.get(YIL)
    donem = y[1] if y and y[0] == sayfa else ay_donemi(aralik[0]) if aralik else ay_donemi(bugun)
    donem = min(ay_donemi(bugun) + ILERI, max(ay_donemi(bugun) - GERI, donem))
    suzgec = ay_donemi(aralik[0]) if aralik else None
    secili = secili_ay(*aralik, bugun) if aralik and suzgec == donem else None
    hedef = hedef or SAYFALAR[sayfa]["bolum"][0][0][0]
    liste = []
    for ilk in aylar(donem):
        a, bu = ilk.strftime("%Y-%m"), (ilk.year, ilk.month) == (bugun.year, bugun.month)
        liste.append({"ay": a, "ad": KISA[ilk.month], "uzun": f"{UZUN[ilk.month]} {ilk.year}", "kapali": a in kapali, "bu": bu,
                      "alt": "" if a in kapali else f"bugün {bugun.day}" if bu else "", "gelecek": ilk > bugun, "secili": ilk == secili})
    if y and suzgec is not None and suzgec != donem:
        yazi = "Ay seçin"
    elif secili:
        yazi = f"{UZUN[secili.month]} {secili.year}"
    elif aralik and aralik != yil_araligi(ay_donemi(aralik[0]), bugun):
        yazi = f"{aralik[0]:%d.%m.%Y} – {aralik[1]:%d.%m.%Y}"
    elif aralik is None and len(SAYFALAR[sayfa]["bolum"]) > 1:
        yazi = "Ay seçin"
    else:
        yazi = "Tüm hareketler" if aralik is None and SAYFALAR[sayfa].get("tumu") else "Bütün aylar"
    return {"donem": donem, "yil": f"{donem}–{str(donem + 1)[2:]}", "onceki": donem > ay_donemi(bugun) - GERI, "sonraki": donem < ay_donemi(bugun) + ILERI,
            "aylar": liste, "yazi": yazi, "secili": bool(secili), "butun": bool(secili) or yazi == "Ay seçin", "hedef": hedef,
            "sekmeler": [x for adlar, _, _ in SAYFALAR[sayfa]["bolum"] for x in adlar]}


HTML = '<div class="ys" role="group" aria-label="Yıl şeridi"></div>'
CSS = """
.ys { display: flex; align-items: stretch; gap: 14px; color: %(kagit)s; font-family: inherit; font-size: 14px; }
.ys button { font: inherit; color: inherit; background: none; border: 0; cursor: pointer; }
.ys button:focus-visible { outline: 3px solid %(sari)s; outline-offset: -3px; }
.ys button[disabled] { opacity: .35; cursor: default; }
.yil { flex: 0 0 158px; display: flex; flex-direction: column; justify-content: center; min-width: 0; }
.yil .ust { display: flex; align-items: center; margin-left: -8px; }
.yil b { font-size: 18px; white-space: nowrap; }
.yil .ok { width: 28px; height: 30px; font-size: 20px; line-height: 1; border-radius: 6px; padding: 0; }
.yil .ok:not([disabled]):hover, .ys .butun:hover { background: rgba(255, 255, 255, .14); }
.yil .yazi { color: %(acik_yazi)s; font-size: 13px; line-height: 1.3; white-space: nowrap; }
.ys .butun { text-decoration: underline; padding: 2px 6px; margin-left: -6px; border-radius: 6px; font-size: 13px; text-align: left; white-space: nowrap; }
.sira { flex: 1 1 auto; min-width: 0; display: flex; gap: 2px; overflow-x: auto; scrollbar-width: none; }
.sira::-webkit-scrollbar { display: none; }
.ys .ay { flex: 1 0 52px; min-height: 56px; padding: 8px 2px 6px; border-radius: 9px 9px 0 0; display: flex; flex-direction: column; align-items: center; justify-content: center;
    gap: 2px; border-bottom: 3px solid transparent; }
@media (hover: hover) { .ys .ay:hover { background: rgba(255, 255, 255, .12); } }
.ay .ad { font-size: 15px; line-height: 1.2; }
.ay .alt { height: 16px; font-size: 12px; line-height: 16px; color: %(acik_yazi)s; white-space: nowrap; }
.ay svg { width: 14px; height: 14px; display: block; margin: 1px auto; fill: none; stroke: currentColor; stroke-width: 2; }
.ay.bu { border-bottom-color: %(sari)s; }
.ay.bu .ad { font-weight: 700; }
.ys .ay[aria-pressed=true] { background: %(zemin)s; color: %(yazi)s; }
.ys .ay[aria-pressed=true] .ad { font-weight: 700; }
.ys .ay[aria-pressed=true] .alt { color: %(soluk)s; }
.ys .ay[aria-pressed=true]:focus-visible { outline-color: %(kap)s; }
@media (max-width: %(telefon)spx) {
    .ys { flex-direction: column; gap: 4px; }
    .yil { flex: 0 0 auto; flex-direction: row; justify-content: flex-start; align-items: center; gap: 12px; }
    .yil .ok { width: 44px; height: 44px; }
    .yil .ust { margin-left: -14px; }
    .ys .butun { min-height: 44px; }
    .ys .ay { flex: 0 0 62px; }      /* kenarda yarım ay görünür: kaydırılabildiği anlaşılır */
}
""" % {**RENK, "telefon": TELEFON}
JS = """
const KILIT = '<svg viewBox="0 0 24 24" aria-hidden="true"><rect x="5" y="11" width="14" height="10" rx="2"/><path d="M8 11V7a4 4 0 0 1 8 0v4"/></svg>';
export default function (component) {
  const { data, parentElement, setTriggerValue } = component;
  const kok = parentElement.querySelector('.ys');
  if (!kok || !data) return;
  const oge = (ad, sinif, yazi) => { const e = document.createElement(ad); if (sinif) e.className = sinif; if (yazi) e.textContent = yazi; if (ad === 'button') e.type = 'button'; return e; };
  const etkin = kok.getRootNode().activeElement, odak = etkin && kok.contains(etkin) ? etkin.dataset.k : null;
  const eski = kok.querySelector('.sira'), kayma = eski ? eski.scrollLeft : 0, oncekiIz = kok.dataset.iz;
  const acikSekme = () => { const t = document.querySelector('[data-testid="stMain"] [data-testid="stTabs"] [role="tab"][aria-selected="true"]'); return t ? t.textContent.trim() : ''; };
  const gonder = (x) => setTriggerValue('istek', { ...x, sekme: acikSekme() });
  kok.replaceChildren();
  const yil = oge('div', 'yil'), ust = oge('div', 'ust');
  const ok = (yon, isaret, ad, acik) => { const b = oge('button', 'ok', isaret); b.dataset.k = yon; b.disabled = !acik; b.setAttribute('aria-label', ad); b.title = ad;
    b.onclick = () => gonder({ yil: data.donem + (yon === 'geri' ? -1 : 1) }); return b; };
  ust.append(ok('geri', '\\u2039', 'Önceki eğitim yılı', data.onceki), oge('b', '', data.yil), ok('ileri', '\\u203a', 'Sonraki eğitim yılı', data.sonraki));
  yil.append(ust);
  if (data.butun) { const b = oge('button', 'butun', 'Bütün ayları göster'); b.dataset.k = 'butun'; b.title = data.yil + ' yılının bütün ayları'; b.onclick = () => gonder({ butun: data.donem }); yil.append(b); }
  else yil.append(oge('span', 'yazi', data.yazi));
  const sira = oge('div', 'sira');
  data.aylar.forEach((a) => {
    const b = oge('button', 'ay' + (a.bu ? ' bu' : '')); b.dataset.k = a.ay;
    b.setAttribute('aria-pressed', a.secili ? 'true' : 'false');
    const ek = (a.bu ? ', bulunulan ay' : '') + (a.kapali ? ', kapalı ay' : '');
    b.setAttribute('aria-label', a.uzun + ek);
    b.title = a.uzun + ek + (a.secili ? ' – yeniden basınca bütün aylar' : data.sekmeler.includes(acikSekme()) ? '' : ' – ' + data.hedef + ' sekmesi bu ayla açılır');
    const alt = oge('span', 'alt', a.alt); if (a.kapali) alt.innerHTML = KILIT;
    b.append(oge('span', 'ad', a.ad), alt);
    b.onclick = () => gonder(a.secili ? { butun: data.donem } : { ay: a.ay });
    sira.append(b);
  });
  kok.append(yil, sira);
  sira.scrollLeft = kayma;
  const hedefAy = sira.querySelector('[aria-pressed=true]') || sira.querySelector('.bu'), iz = data.yil + (hedefAy ? hedefAy.dataset.k : '');
  if (iz !== oncekiIz && hedefAy) {   // telefonda seçili (yoksa bulunulan) ay görünür yere gelir
    const orta = () => { sira.scrollLeft = hedefAy.offsetLeft - sira.offsetLeft - (sira.clientWidth - hedefAy.offsetWidth) / 2; };
    orta(); requestAnimationFrame(orta);
  }
  kok.dataset.iz = iz;
  if (odak) {   // basılan düğme kaybolduysa klavye bulunulan aydan sürer
    const g = [...kok.querySelectorAll('button')].find((b) => b.dataset.k === odak && !b.disabled) || sira.querySelector('.bu') || sira.firstChild;
    g.focus({ preventScroll: true });
  }
}
"""
_bilesen = None


def _istek_al(sayfa):
    import streamlit as st
    r = st.session_state.get(ANAHTAR)
    x = r.get("istek") if r is not None else None
    if x:
        st.session_state[ISTEK] = (sayfa, dict(x))


def ciz(yer, sayfa, kv, kullanici):
    import streamlit as st
    global _bilesen
    if sayfa not in SAYFALAR:
        st.session_state.pop(YIL, None)
        return
    s, bugun, durum = SAYFALAR[sayfa], date.today(), st.session_state
    if YIL in durum and durum[YIL][0] != sayfa:
        durum.pop(YIL)
    con = kv.baglan()
    try:
        subeler = kv.sube_kisiti(con, kullanici)
        olan = None if subeler is None else {r[1] for r in con.execute("SELECT id, sirket_id FROM subeler") if r[0] in subeler}
        sirketler = [r[0] for r in con.execute("SELECT id FROM sirketler WHERE aktif = 1 ORDER BY ad") if olan is None or r[0] in olan]
        if not sirketler:
            return
        sirket = durum.get(s["sirket"]) if durum.get(s["sirket"]) in sirketler else sirketler[0]
        kapali = {r["ay"] for r in kv.kapali_aylar(con, sirket)}
        donemler = [r[0] for r in con.execute("SELECT DISTINCT donem FROM sozlesmeler")] if s.get("donem") else []
    finally:
        con.close()
    hedef = "Girdiğim tahsilatlar" if sayfa == "tahsilat" and not kv.izin(kullanici, "tutar_gor") else None
    istek = durum.pop(ISTEK, None)
    if istek and istek[0] == sayfa:
        uygula(sayfa, istek[1], durum, bugun, donemler, hedef)
    if _bilesen is None:
        _bilesen = st.components.v2.component("okulist_yil_seridi", html=HTML, css=CSS, js=JS)
    with yer:
        _bilesen(key=ANAHTAR, data=veri(sayfa, durum, kapali, bugun, hedef), on_istek_change=lambda: _istek_al(sayfa))
