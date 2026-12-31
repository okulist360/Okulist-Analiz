// ================================================================ Norm Kadro: İngilizce iki ayrı satır
// “İngilizce – Türk öğretmen” ve “İngilizce – Native
// öğretmen” ayrı girilir, altında salt okunur “İngilizce toplam (bilgi)”. VERİ YAPISI DEĞİŞMEZ: ders planındaki İngilizce saati (yeşil hücre
// S.norm.plan.duz[j][6], gri hücre S.norm.plan.ozel[j][6]) toplamdır, Native S.norm.native.saat[j]; Türk öğretmen = toplam − Native. Böylece
// hesap motoru, ders planı sınırları (Anasınıfı–4 plan seçimi, 5. sınıf aralığı, 40 saat) ve kayıtlı çalışmalar birebir aynı kalır.
// Kural: Türk hücresine yazılan saat korunur – Native değişince toplam = Türk + Native yazılır. Türk hücresi boşsa toplam belgedeki
// saattir ve Türk = belgedeki − Native (silik sayı).
let ING_MSG = false;
const ingSayi = (v) => v !== null && v !== undefined && v !== '' && isFinite(Number(v));
// j: sınıf (0–8) ya da Anasınıfı yaş sütunu ('y0', 'y1', 'y2' – app_ozel.js)
const ingToplamYol = (j) => kolYol(((PLAN_LIB_DATA.sinir && PLAN_LIB_DATA.sinir[String(kolSinif(j))]) || []).some((x) => x[0] === 6) ? 'duz' : 'ozel', j) + '.6';
function ingNative(j) { const a = yasNo(j); if (a >= 0) { if (!E.blank(S.norm.yas.native[a])) return Math.max(0, E.N(S.norm.yas.native[a])); j = 0; } const v = S.norm.native && S.norm.native.saat ? E.N(S.norm.native.saat[j]) : 0; return v > 0 ? v : 0; }
function ingTurkDeger(j) {        // Türk öğretmen saati; toplam yazılmamışsa null (belgedeki saat)
  const t = gp(S, ingToplamYol(j));
  if (!ingSayi(t)) return null;
  return fix(Number(t) - Math.min(ingNative(j), Number(t)), 8);
}
function ingTurkInp(j, c) {
  const ok = okunamadi('turk.' + j);
  return `<input class="in turkin${ok !== null ? ` bad" title="${esc(OK_BASLIK(ok))}` : ''}" data-turk="${j}" data-t="num" data-g="pd" data-r="6" data-c="${c === undefined ? j : c}" data-phf="${kolPlan(j) ? kolPlan(j) + '.saat.6' : `norm.cizelge.6.saat.${j}`}" inputmode="decimal" autocomplete="off" value="${esc(ok !== null ? ok : dispBlur(ingTurkDeger(j), 'num'))}">`;
}
// kayıtlı çalışmada Native saati varsa Başlangıç'ta bir kez not (normalize ikiSatir işaretini yazar)
function ingGecisVar(x) {
  const nv = x && x.norm && x.norm.native;
  return !!(nv && !nv.ikiSatir && Array.isArray(nv.saat) && nv.saat.some((v) => E.N(v) > 0));
}
function ingMsgHtml() {
  return ING_MSG ? '<div class="msg i" id="ingMsg"><b>İngilizce iki ayrı satırda.</b> Norm Kadro’daki ders planında “İngilizce – Türk öğretmen” ve “İngilizce – Native öğretmen” saatleri ayrı yazılır; altındaki “İngilizce toplam” ikisinin toplamıdır (bilgi). Bu çalışmadaki saatler taşındı: Türk öğretmen saati = İngilizce toplamı − Native saati. Ders planı, norm kadro ve maliyet değişmedi.</div>' : '';
}
function ingRender() {
  const okR = R.plan && R.norm && R.norm.cizelge;
  $$('input.turkin').forEach((el) => {
    const j = el.dataset.turk;
    if (el !== document.activeElement && !el.classList.contains('bad')) { const v = dispBlur(ingTurkDeger(j), 'num'); if (el.value !== v) el.value = v; }
    const f = (okR && ((kolSonuc(j) || {}).fark || []).find((x) => x.r === 6)) || null;
    el.classList.toggle('ortakFark', !!f);
    if (!el.classList.contains('bad')) el.title = f ? `İngilizce toplamı ${F(f.deger, 'd1').replace(/,0$/, '')} saat; belgedeki ortak saat: ${f.belge} – Eğitim Birimi ortak saatlerinden farklı` : 'Türk öğretmenin saati; İngilizce toplamı = Türk + Native';
  });
  const m = $('[data-ingtopm]');
  if (m && okR) m.textContent = fmt(R.norm.cizelge[6].M + E.N(R.norm.nativeM), 'int');
}
// Türk öğretmen hücresi: toplam = Türk + Native olarak ders planına yazılır; boş = belgedeki saat
function ingTurkYaz(el) {        // yazılan Türk saatini ders planına toplam olarak yazar; yazılan yolu döndürür (geçersizse null)
  const j = el.dataset.turk, v = parseNum(el.value, false);
  if (v === undefined || (v !== null && (v < 0 || v > 40))) { okunamadiYaz('turk.' + j, el.value); el.classList.add('bad'); el.title = 'Geçerli bir saat girin (0–40)'; return null; }
  el.classList.remove('bad'); okunamadiYaz('turk.' + j, null);
  const yol = ingToplamYol(j);
  sp(S, yol, v === null ? null : fix(v + ingNative(j), 8));
  return yol;
}
document.addEventListener('input', (e) => {
  const el = e.target; if (!el || !el.dataset || el.dataset.turk === undefined) return;
  if (ingTurkYaz(el)) touch(); else saveSoon();
});
// Native değişince Türk öğretmenin yazılmış saati korunur (yakalama evresi: genel işleyici Native'i yazmadan önce çalışır)
document.addEventListener('input', (e) => {
  const el = e.target, m = el && el.dataset && el.dataset.path && el.dataset.path.match(/^norm\.(native\.saat|yas\.native)\.(\d+)$/);
  if (!m) return;
  const j = (m[1] === 'yas.native' ? 'y' : '') + m[2], turk = ingTurkDeger(j);
  if (turk === null) return;
  const yeni = parseNum(el.value, false);
  if (yeni === undefined) return;
  sp(S, ingToplamYol(j), fix(turk + Math.max(0, yeni !== null ? yeni : yasNo(j) >= 0 ? E.N(S.norm.native.saat[0]) : 0), 8));      // yaş kutusu boşsa Anasınıfının Native saati
}, true);
document.addEventListener('focusin', (e) => {
  const el = e.target; if (!el || !el.dataset || el.dataset.turk === undefined) return;
  if (okunamadi('turk.' + el.dataset.turk) === null) el.value = dispIn(ingTurkDeger(el.dataset.turk), 'num'); setTimeout(() => { try { el.select(); } catch (x) { /* yok */ } }, 0);
});
document.addEventListener('focusout', (e) => {
  const el = e.target; if (!el || !el.dataset || el.dataset.turk === undefined || el.classList.contains('bad')) return;
  el.value = dispBlur(ingTurkDeger(el.dataset.turk), 'num');
});

// ================================================================ Norm Kadro: dışarı al / içeri al (eğitim birimiyle çalışma)
// Norm kadroyu eğitim birimiyle dosya üzerinden paylaşma: dışarı al / içeri al.
// Dosya (JSON) yalnız: ders planı (S.norm.plan), okutan atamaları ve yedek satırlar (S.norm.cizelge), İngilizce Native
// saatleri (S.norm.native), görev tanımları (ad, grup, yöntem, ölçüt, dağıtım, ücret kalemi, kapatma) ve hesap için öğrenci / şube sayıları
// (bilgi). PERSONEL ADI, ÜCRET, BİRİM MALİYET YOK. Eğitim birimi dosyayı boş bir planlama dosyasında içeri alır (“norm kadro çalışması”),
// aynı ekranlarda çalışır ve dışarı alıp geri gönderir. Ana çalışmaya alınınca yalnız bu norm alanları değişir (öğrenci, personel, ücret
// değişmez; birim maliyet görev adıyla korunur); önce “ne değişecek” özeti + onay, sonra “Geri al”. Bozuk dosya hiçbir şeyi yazmaz.
const NK_TUR = 'norm_kadro_calismasi', NK_SURUM = 3;       // 2: Anasınıfı yaş grupları (yalnız ayrım açıkken); 3: atölye / kulüp ek ders kutusu ya da addan bulunamayan görev işareti (yalnız doluysa); yoksa 1
const NK_GOREV_ALAN = ['ad', 'grup', 'yontem', 'olcut', 'dagitim', 'kalem', 'kapatma'], NK_EK = ['ek1', 'ek2', 'ek3'];      // ek1–3: o kademede atölye / kulüp dersi ek dersle okutulur
const NK_OKUTAN = ['okutan1', 'okutan2', 'okutan3', 'okutan3E'];
let NORM_GERI = null;
const nkCalisma = () => (S && S.ui && S.ui.normCalisma && typeof S.ui.normCalisma === 'object' ? S.ui.normCalisma : null);
const nkOkul = () => (nkCalisma() ? nkCalisma().okul : S.meta.okul) || '';
// önceki sayfaların bilmediği seçim var mı: ek ders kutusu ya da addan bulunamayan (elle konmuş / elle kaldırılmış) görev işareti
const nkYeniSecim = () => S.norm.cizelge.some((c, i) => [1, 2, 3].some((k) => ekKutusu(c, i, k))) || S.norm.gorevler.some((g) => !E.blank(g.ad) && (g.atolye === 0 || (g.atolye === 1 && !E.atolyeGorevAdi(g.ad))));
function normDisariVeri() {
  const y3 = nkYeniSecim();      // yoksa dosya önceki sayfaların okuduğu biçimdedir
  return {
    tur: NK_TUR, surum: y3 ? 3 : yasAcik() ? 2 : 1, okul: nkOkul(), butceYili: E.N(S.meta.butceYili), tarih: new Date().toISOString(),
    aciklama: 'Kayıt Ücreti Planlama – norm kadro çalışması: ders planı, okutan atamaları ve görev tanımları. Personel adı, ücret ve birim maliyet içermez.',
    plan: clone(S.norm.plan),
    cizelge: S.norm.cizelge.map((c, i) => ({ ders: c.ders === undefined ? null : c.ders, okutan1: c.okutan1 || null, okutan2: c.okutan2 || null, okutan3: c.okutan3 || null, okutan3E: c.okutan3E || null, ...(y3 ? { ek1: ekKutusu(c, i, 1) ? 1 : 0, ek2: ekKutusu(c, i, 2) ? 1 : 0, ek3: ekKutusu(c, i, 3) ? 1 : 0 } : {}), saat: (c.saat || []).slice(0, 9) })),
    native: { okutan1: S.norm.native.okutan1 || null, okutan2: S.norm.native.okutan2 || null, okutan3: S.norm.native.okutan3 || null, okutan3E: S.norm.native.okutan3E || null, saat: S.norm.native.saat.slice(0, 9) },
    gorevler: S.norm.gorevler.map((g) => { const x = {}; NK_GOREV_ALAN.forEach((k) => { x[k] = g[k] === undefined ? null : g[k]; }); if (y3) x.atolye = E.atolyeGorevi(g) ? 1 : 0; return x; }),
    cinsiyetAyri: E.N(S.params.cinsiyetAyri) === 1 ? 1 : 0,
    ...(y3 ? {} : { atolyeOkutan: 'ogretmen' }), kulupGrup: E.blank(S.params.kulupGrup) ? null : E.N(S.params.kulupGrup),
    ogr: S.ogr.map((o, j) => ({ ad: o.ad, kademe: o.kademe, ogrenci: R.og[j].R, sube: R.og[j].sube, kiz: E.blank(o.kiz) ? null : E.N(o.kiz), kizSube: E.blank(o.kizSube) ? null : E.N(o.kizSube) })),
    ...yasDosyaVeri(),
  };
}
// dosya denetimi: her alanın türü ve aralığı; ilk hatada anlaşılır ileti (hiçbir şey yazılmaz)
function normDosyaDenetle(o) {
  const H = (m) => { throw new Error(m); };
  const sayiMi = (v) => typeof v === 'number' && isFinite(v);
  const metinMi = (v, n) => v === null || (typeof v === 'string' && v.length <= (n || 120));
  const duzNesne = (x) => x && typeof x === 'object' && !Array.isArray(x);
  const NC = PLAN_LIB_DATA.courses.length;
  if (!duzNesne(o) || o.tur !== NK_TUR) H('Bu dosya bir norm kadro çalışması dosyası değil (planlamanın “Norm kadroyu dışarı al” düğmesiyle üretilen dosya beklenir).');
  if (!Number.isInteger(o.surum) || o.surum < 1) H('Dosyanın sürüm bilgisi okunamadı.');
  if (o.surum > NK_SURUM) H('Dosya bu programdan daha yeni bir sürümle hazırlanmış; önce planlama dosyasını güncelleyin.');
  if (!metinMi(o.okul, 200) && o.okul !== undefined) H('Kurum adı okunamadı.');
  if (!sayiMi(o.butceYili)) H('Bütçe yılı okunamadı.');
  const p = o.plan;
  if (!duzNesne(p) || !Array.isArray(p.secim) || p.secim.length !== 9) H('Ders planı (sınıf seçimleri) okunamadı.');
  p.secim.forEach((v, j) => { if (planSecenek(j).indexOf(v) < 0) H(`${j === 0 ? 'Ana sınıfı' : j + '. sınıf'} için ders planı tanınmadı: “${String(v)}”.`); });
  if (!Array.isArray(p.okul) || p.okul.length !== 5 || !p.okul.every((v) => sayiMi(v) && v >= 0 && v <= 40)) H('5. sınıf okul programı saatleri okunamadı.');
  ['duz', 'ozel'].forEach((k) => {
    if (p[k] === undefined) return;
    if (!Array.isArray(p[k]) || p[k].length > 9) H('Ders planı saatleri okunamadı.');
    p[k].forEach((d) => {
      if (d === null) return;
      if (!duzNesne(d)) H('Ders planı saatleri okunamadı.');
      Object.keys(d).forEach((r) => { if (!/^\d+$/.test(r) || Number(r) >= NC || !(d[r] === null || (sayiMi(d[r]) && d[r] >= 0 && d[r] <= 40))) H('Ders planında geçersiz saat var (0–40 olmalı).'); });
    });
  });
  if (!Array.isArray(o.cizelge) || o.cizelge.length < NC || o.cizelge.length > 60) H('Okutan atamaları okunamadı.');
  o.cizelge.forEach((c) => {
    if (!duzNesne(c) || !NK_OKUTAN.every((k) => c[k] === undefined || metinMi(c[k])) || !metinMi(c.ders === undefined ? null : c.ders)) H('Okutan atamalarında geçersiz bilgi var.');
    if (!NK_EK.every((k) => c[k] === undefined || c[k] === 0 || c[k] === 1)) H('Atölye / kulüp ek ders seçimi okunamadı.');
    if (c.saat !== undefined && (!Array.isArray(c.saat) || c.saat.length > 9 || !c.saat.every((v) => v === null || (sayiMi(v) && v >= 0 && v <= 40)))) H('Ders saatlerinde geçersiz bilgi var.');
  });
  if (o.atolyeOkutan !== undefined && ['ogretmen', 'ekders'].indexOf(o.atolyeOkutan) < 0) H('Atölye / kulüp saatlerini kimin okutacağı okunamadı.');
  if (o.kulupGrup !== undefined && o.kulupGrup !== null && !(sayiMi(o.kulupGrup) && o.kulupGrup >= 1 && o.kulupGrup <= 60)) H('Atölye / kulüp grup büyüklüğü okunamadı.');
  if (sayiMi(o.kulupGrup) && o.kulupGrup !== Math.round(o.kulupGrup)) H('Atölye / kulüp grup büyüklüğü tam sayı olmalı.');
  yasDosyaDenetle(o.yas, H);
  const n = o.native;
  if (!duzNesne(n) || !Array.isArray(n.saat) || n.saat.length !== 9 || !n.saat.every((v) => v === null || (sayiMi(v) && v >= 0 && v <= 40)) || !NK_OKUTAN.every((k) => n[k] === undefined || metinMi(n[k]))) H('İngilizce Native saatleri okunamadı.');
  const GR = ['Eğitim', 'İdari', 'Destek'], YO = ['Ders saati', 'Şube', 'Öğrenci', 'Sabit'], DG = E.DAG_LIST.concat(['Branş saatleri', 'Ortaokul erkek', 'Ortaokul erkek dışı']), KL = ['Eğitim', 'Takviye Ders', 'Yemek', 'Kitap-Kırtasiye'], KP = ['Yeni kadro', 'Ek ders'];
  if (!Array.isArray(o.gorevler) || !o.gorevler.length || o.gorevler.length > 200) H('Görev tanımları okunamadı.');
  o.gorevler.forEach((g, i) => {
    const yer = `Görev tablosu ${i + 1}. satır`;
    if (!duzNesne(g) || !metinMi(g.ad === undefined ? null : g.ad)) H(`${yer}: görev adı okunamadı.`);
    const sec = (k, l) => { if (g[k] !== undefined && g[k] !== null && l.indexOf(g[k]) < 0) H(`${yer}: “${String(g[k])}” tanınmadı.`); };
    sec('grup', GR); sec('yontem', YO); sec('dagitim', DG); sec('kalem', KL); sec('kapatma', KP);
    if (!(g.atolye === undefined || g.atolye === 0 || g.atolye === 1)) H(`${yer}: atölye / kulüp işareti okunamadı.`);
    if (!(g.olcut === undefined || g.olcut === null || (sayiMi(g.olcut) && g.olcut >= 0 && g.olcut <= 100000))) H(`${yer}: ölçüt geçersiz.`);
  });
  if (!Array.isArray(o.ogr) || o.ogr.length !== 9 || !o.ogr.every((x) => duzNesne(x) && sayiMi(x.ogrenci) && x.ogrenci >= 0 && sayiMi(x.sube) && x.sube >= 0)) H('Öğrenci ve şube sayıları okunamadı.');
  return o;
}
// dosyanın norm alanlarını s'ye yazar (s bir kopyadır)
function normDosyaYaz(s, o) {
  const NC = PLAN_LIB_DATA.courses.length, birim = {}, isaret = {};
  s.norm.gorevler.forEach((g) => { if (g && !E.blank(g.ad) && (g.atolye === 0 || g.atolye === 1) && isaret[g.ad] !== 1) isaret[g.ad] = g.atolye; });      // aynı adlı satırlar tek görevdir: biri işaretliyse işaretli
  s.norm.gorevler.forEach((g) => { if (!E.blank(g.ad) && birim[g.ad] === undefined) birim[g.ad] = g.birim === undefined ? null : g.birim; });
  s.norm.plan = { secim: o.plan.secim.slice(), okul: o.plan.okul.slice(), duz: clone(o.plan.duz || []), ozel: clone(o.plan.ozel || []) };
  const bos = () => ({ ad: null, grup: null, yontem: null, olcut: null, dagitim: null, kalem: null, birim: null, kapatma: null });
  const g = o.gorevler.map((x) => { const y = bos(); NK_GOREV_ALAN.forEach((k) => { if (x[k] !== undefined) y[k] = x[k]; }); y.birim = (!E.blank(y.ad) && birim[y.ad] !== undefined) ? birim[y.ad] : null;
    if (!E.blank(y.ad)) { const v = x.atolye === undefined ? isaret[y.ad] : x.atolye; if (v === 1 || (v === 0 && E.atolyeGorevAdi(y.ad))) y.atolye = v; }      // dosyada işaret yoksa aynı adlı görevin işareti kalır, o da yoksa adından konur
    return y; });
  while (g.length < s.norm.gorevler.length) g.push(bos());
  s.norm.gorevler = g;
  s.norm.cizelge = o.cizelge.map((c, i) => {
    const e = s.norm.cizelge[i] || { ders: null, saat: [0, 0, 0, 0, 0, 0, 0, 0, 0] }, y = clone(e);
    NK_OKUTAN.forEach((k) => { y[k] = c[k] === undefined ? null : c[k]; });
    NK_EK.forEach((k) => { if (c[k] === 1) y[k] = 1; else if (c[k] === 0 || o.atolyeOkutan === 'ogretmen') delete y[k]; });
    if (i >= NC) { y.ders = c.ders === undefined ? null : c.ders; y.saat = [0, 1, 2, 3, 4, 5, 6, 7, 8].map((j) => (Array.isArray(c.saat) && c.saat[j] !== undefined ? c.saat[j] : null)); }
    return y;
  });
  s.norm.native = { okutan1: o.native.okutan1 || null, okutan2: o.native.okutan2 || null, okutan3: o.native.okutan3 || null, okutan3E: o.native.okutan3E || null, saat: o.native.saat.map((v) => (v === null ? 0 : v)), ikiSatir: 1 };
  if (o.kulupGrup !== undefined) s.params.kulupGrup = o.kulupGrup;      // alanı olmayan dosyada seçim olduğu gibi kalır
  if (o.atolyeOkutan === 'ekders') s.params.atolyeOkutan = 'ekders';      // önceki dosyanın okul geneli seçimi kutulara çevrilir
  atolyeKutulari(s);
  yasDosyaYaz(s, o);
  return s;
}
// boş planlama dosyasında eğitim biriminin çalışması: varsayılanlar + dosyadaki öğrenci / şube sayıları (salt okunur) + norm alanları
function normCalismaKur(o) {
  const s = normalize(clone(DEFAULTS));
  s.meta.butceYili = o.butceYili;
  s.params.cinsiyetAyri = o.cinsiyetAyri === 1 ? 1 : 0;
  o.ogr.forEach((x, j) => {
    const r = s.ogr[j]; if (!r) return;
    r.mevcut = x.ogrenci; r.yen = r.yen.map((_, k) => (k === 0 ? x.ogrenci : null)); r.yeni = r.yeni.map(() => null); r.sube = x.sube;
    r.kiz = x.kiz === undefined ? null : x.kiz; r.kizSube = x.kizSube === undefined ? null : x.kizSube;
  });
  normDosyaYaz(s, o);
  s.norm.gorevler.forEach((g) => { g.birim = null; });     // çalışmada maliyet yok (varsayılan birim maliyetler de)
  s.ui.normCalisma = { okul: o.okul || '', butceYili: o.butceYili, tarih: String(o.tarih || '').slice(0, 30) };
  return s;
}
// atölye / kulüp ek ders gideri değişiyorsa saat, tutar ve toplam gider (norm kadro dosyasının özeti ve İK kartı aynı hesabı yazar); değişmiyorsa null
function ekGider(r0, r1) {
  const a = r0.ekDers, b = r1.ekDers, n = (v) => F(v, 'num'), saat = Math.abs(a.saat - b.saat) >= 0.005;
  if (!saat && Math.abs(a.atolye - b.atolye) < 0.5) return null;
  return { yaz: `atölye / kulüp ${saat ? `${n(a.saat)} → ${n(b.saat)} saat, ` : ''}${F(a.atolye, 'int')} → ${F(b.atolye, 'int')} TL`, g0: r0.ozet.topGider, g1: r1.ozet.topGider };
}
const ekGiderFark = (r0, r1) => { const e = ekGider(r0, r1); return e ? `Ek ders gideri: ${e.yaz}; toplam gider ${F(e.g0, 'int')} → ${F(e.g1, 'int')} TL.` : ''; };
// iki durumun norm farkı (onay metni ve “Geri al” notu)
function normFarkOzeti(s0, r0, s1, r1) {
  const NC = PLAN_LIB_DATA.courses.length, ad = (j) => (s0.ogr[j] ? s0.ogr[j].ad : j + '. sınıf'), sat = [], kisa = (l, n) => l.slice(0, n).join('; ') + (l.length > n ? ` (+${l.length - n})` : '');
  const sa = (v) => F(v, 'd1').replace(/,0$/, '');
  const pl = [];
  for (let j = 0; j < 9; j++) for (let i = 0; i < NC; i++) if (r0.plan.eff[j][i] !== r1.plan.eff[j][i]) pl.push(`${ad(j)} ${PLAN_LIB_DATA.courses[i].replace(/ \(.*$/, '')} ${sa(r0.plan.eff[j][i])} → ${sa(r1.plan.eff[j][i])}`);
  for (let j = 0; j < 9; j++) if (r0.plan.ad[j] !== r1.plan.ad[j] && !pl.some((x) => x.indexOf(ad(j)) === 0)) pl.push(`${ad(j)} plan: ${r0.plan.ad[j]} → ${r1.plan.ad[j]}`);
  if (pl.length) sat.push(`• Ders planı (${pl.length} değişiklik): ${kisa(pl, 6)}`);
  const nt = []; for (let j = 0; j < 9; j++) if (E.N(s0.norm.native.saat[j]) !== E.N(s1.norm.native.saat[j])) nt.push(`${ad(j)} ${sa(E.N(s0.norm.native.saat[j]))} → ${sa(E.N(s1.norm.native.saat[j]))}`);
  if (nt.length) sat.push(`• İngilizce – Native öğretmen saati: ${kisa(nt, 6)}`);
  sat.push(...yasFarkOzeti(s0, r0, s1, r1));
  const ek = []; for (let i = 0; i < Math.max(s0.norm.cizelge.length, s1.norm.cizelge.length); i++) {
    const a = s0.norm.cizelge[i] || {}, b = s1.norm.cizelge[i] || {}, d = [1, 2, 3].filter((k) => ekKutusu(a, i, k) !== ekKutusu(b, i, k));
    [true, false].forEach((v) => { const l = d.filter((k) => ekKutusu(b, i, k) === v).map((k) => ['Anaokulu', 'İlkokul', 'Ortaokul'][k - 1]); if (l.length) ek.push(`${dersAdi(v ? b : a, i)} (${l.join(', ')}) → ${v ? 'mevcut öğretmenler (ek ders)' : 'öğretmen'}`); });
  }
  if (ek.length) sat.push(`• Atölye / kulüp dersini okutan: ${kisa(ek, 6)}`);
  if ((s0.params.kulupGrup || null) !== (s1.params.kulupGrup || null)) sat.push(`• Atölye / kulüpte grup büyüklüğü: ${s0.params.kulupGrup || 'boş'} → ${s1.params.kulupGrup || 'boş'}`);
  let ok = 0; const czN = Math.max(s0.norm.cizelge.length, s1.norm.cizelge.length);
  for (let i = 0; i < czN; i++) NK_OKUTAN.forEach((k) => { if (((s0.norm.cizelge[i] || {})[k] || null) !== ((s1.norm.cizelge[i] || {})[k] || null)) ok++; });
  NK_OKUTAN.forEach((k) => { if ((s0.norm.native[k] || null) !== (s1.norm.native[k] || null)) ok++; });
  let yd = 0; for (let i = NC; i < czN; i++) { const a = s0.norm.cizelge[i] || {}, b = s1.norm.cizelge[i] || {}; if ((a.ders || null) !== (b.ders || null) || JSON.stringify((a.saat || []).map(E.N)) !== JSON.stringify((b.saat || []).map(E.N))) yd++; }
  if (ok) sat.push(`• Okutan ataması: ${ok} hücre değişir`);
  if (yd) sat.push(`• Yedek ders satırı: ${yd} satır değişir`);
  const g0 = s0.norm.gorevler.filter((g) => !E.blank(g.ad)), g1 = s1.norm.gorevler.filter((g) => !E.blank(g.ad));
  const adlar0 = g0.map((g) => g.ad), adlar1 = g1.map((g) => g.ad);
  const eklenen = adlar1.filter((a) => adlar0.indexOf(a) < 0), cikan = adlar0.filter((a) => adlar1.indexOf(a) < 0);
  const degisen = g1.filter((g) => { const e = g0.find((x) => x.ad === g.ad); return e && NK_GOREV_ALAN.some((k) => (e[k] === undefined ? null : e[k]) !== (g[k] === undefined ? null : g[k])); }).map((g) => g.ad);
  if (eklenen.length) sat.push(`• Yeni görev: ${kisa(eklenen, 6)}`);
  if (cikan.length) sat.push(`• Kaldırılan görev: ${kisa(cikan, 6)}`);
  const adsiz = (s) => JSON.stringify(s.norm.gorevler.filter((g) => E.blank(g.ad)).map((g) => NK_GOREV_ALAN.map((k) => (g[k] === undefined ? null : g[k]))).filter((x) => !x.every(E.blank)));
  if (adsiz(s0) !== adsiz(s1)) sat.push('• Adı boş görev satırlarındaki bilgiler değişir');
  // “Atölye / kulüp” kutusu: iki tarafta da etkin olan işaretle karşılaştırılır; yeni görevde işaretliyse yazılır. Aynı adlı satırlar tek görevdir (biri işaretliyse işaretli)
  const isaretli = (l, ad) => l.some((x) => x.ad === ad && E.atolyeGorevi(x)), im = [...new Set(adlar1)].map((ad) => { const a = isaretli(g0, ad), b = isaretli(g1, ad); return a === b ? null : `${ad} – ${b ? 'işaretlenir' : 'kaldırılır'}`; }).filter(Boolean);
  if (im.length) sat.push(`• Atölye / kulüp işareti: ${im.join('; ')}`);
  if (degisen.length) sat.push(`• Tanımı değişen görev (grup, yöntem, ölçüt, dağıtım, kalem ya da kapatma): ${kisa(degisen, 6)}`);
  const sira = (l) => JSON.stringify(l);
  if (!eklenen.length && !cikan.length && !degisen.length && sira(adlar0) !== sira(adlar1)) sat.push('• Görev tablosunun satır sırası değişir');
  const kul = [...new Set(s1.personel.filter((p) => !E.blank(p.ad) && !E.blank(p.gorev) && adlar1.indexOf(p.gorev) < 0).map((p) => p.gorev))];
  const sonuc = `Norm kişi ${F(r0.norm.top.H, 'd2')} → ${F(r1.norm.top.H, 'd2')}; açık maliyeti ${F(r0.norm.top.P, 'int')} → ${F(r1.norm.top.P, 'int')} TL.`;
  const bos = !sat.length, duz = (p) => JSON.stringify([p.secim, p.okul, [p.duz, p.ozel].map((l) => [0, 1, 2, 3, 4, 5, 6, 7, 8].map((j) => { const d = (l || [])[j] || {}; return Object.keys(d).filter((k) => !E.blank(d[k])).sort().map((k) => [k, d[k]]); }))]);
  if (!bos && !pl.length && duz(s0.norm.plan) !== duz(s1.norm.plan)) sat.push('• Ders planı: seçili planda kullanılmayan kayıtlı saatler de dosyadakiyle değişir (bugünkü saatler aynı)');
  const g = ekGiderFark(r0, r1);
  return { sat, kul, sonuc: sonuc + (g ? ' ' + g : ''), bos };
}
function normIceAl(o) {         // o: dosyadan okunan nesne. Dönüş: yapılan iş ('calisma' / 'ana') ya da null
  try { normDosyaDenetle(o); } catch (x) { alert('Norm kadro dosyası alınamadı: ' + x.message + '\n\nAçık çalışmanız değişmedi.'); return null; }
  const calisma = !!nkCalisma() || (!(E.N(R.ogrToplam) > 0) && !S.personel.some((p) => !E.blank(p.ad)));
  let yeni, r1;
  try {
    yeni = calisma ? normCalismaKur(o) : normalize(normDosyaYaz(clone(S), o));
    r1 = E.compute(yeni);
    if (!r1 || !r1.norm || !r1.plan) throw new Error('hesap sonucu eksik');
  } catch (x) { alert('Norm kadro dosyasının içeriği bozuk ya da eksik; alınmadı. Açık çalışmanız değişmedi.'); return null; }
  const yer = `${o.okul || '(kurum adı yok)'} · ${o.butceYili}–${String(o.butceYili + 1).slice(2)}`;
  if (calisma) {
    if (!confirm(`Norm kadro çalışması açılsın mı?\n\nDosya: ${yer}\n\nBu ${nkCalisma() ? 'norm kadro çalışmasının' : 'boş planlama dosyasının'} yerine dosyadaki ders planı, okutan atamaları ve görev tanımları gelir; öğrenci ve şube sayıları ana çalışmadan gelir (değiştirilmez). Personel, ücret ve maliyet bilgisi yoktur.\nÇalışma bitince “Norm kadroyu dışarı al” ile dosyayı geri gönderin.`)) return null;
    S = yeni; NORM_GERI = null; GST_GERI = null; buildAll(); touch(); go('norm');
    return 'calisma';
  }
  const f = normFarkOzeti(S, R, yeni, r1), uy = [];
  if (kurumAdiAnahtar(o.okul) !== kurumAdiAnahtar(S.meta.okul)) uy.push(`⚠ Dosya başka bir kurumun: “${o.okul || '(adı yok)'}” (bu çalışma: “${S.meta.okul || '(adı yok)'}”).`);
  if (E.N(o.butceYili) !== E.N(S.meta.butceYili)) uy.push(`⚠ Dosya başka bir bütçe yılının: ${o.butceYili}–${String(o.butceYili + 1).slice(2)} (bu çalışma: ${E.N(S.meta.butceYili)}–${String(E.N(S.meta.butceYili) + 1).slice(2)}).`);
  const ogrFark = o.ogr.some((x, j) => R.og[j] && (Math.abs(x.ogrenci - R.og[j].R) > 1e-6 || x.sube !== R.og[j].sube));
  if (f.bos) { alert(`Dosyadaki norm kadro bu çalışmadakiyle aynı; değişecek bir şey yok.${uy.length ? '\n\n' + uy.join('\n') : ''}`); return null; }
  const metin = `Norm kadro dosyası bu çalışmaya alınsın mı?\nDosya: ${yer}${uy.length ? '\n\n' + uy.join('\n') : ''}\n\nDeğişecekler (yalnız norm kadro):\n${f.sat.join('\n')}\n\n${f.sonuc}`
    + (f.kul.length ? `\n\n⚠ Personel listesinde kullanılan şu görevler yeni görev tablosunda yok: ${f.kul.join(', ')}. Bu kişilerin görevini Personel sayfasında yeniden seçin.` : '')
    + (ogrFark ? '\n\nNot: eğitim birimi farklı öğrenci / şube sayılarıyla çalışmış; bu çalışmanın öğrenci ve şube sayıları DEĞİŞMEZ.' : '')
    + '\n\nÖğrenci, personel, ücret ve birim maliyetler değişmez. Aldıktan sonra “Geri al” ile önceki hâline dönebilirsiniz.';
  if (!confirm(metin)) return null;
  NORM_GERI = { s: clone(S), ozet: `${f.sat.join(' ')} ${f.sonuc}`, kul: f.kul };
  S = yeni; GST_GERI = null; buildAll(); touch(); go('norm');
  return 'ana';
}
function normIceAlMetin(metin) {
  let o; try { o = JSON.parse(metin); } catch (x) { alert('Norm kadro dosyası okunamadı (JSON değil). Açık çalışmanız değişmedi.'); return null; }
  return normIceAl(o);
}
function normAktarHtml() {
  const c = nkCalisma();
  if (NK_DUZENLEME) {           // müdür yardımcılarının düzenleme dosyası: yalnız “Değişiklikleri kaydet”
    return `<div class="msg w" id="nkCalismaMsg"><b>Norm kadro düzenleme dosyası</b> – ${esc((c && c.okul) || '(kurum adı yok)')} · ${donemYaz(E.N(S.meta.butceYili))}. Bu dosyada yalnız norm kadro, ders planı, okutan atamaları ve ders saatleri düzeltilir; öğrenci ve şube sayıları ana çalışmadan geldi (değiştirilmez). Personel adı, ücret ve maliyet bilgisi yoktur.</div>
<div class="card noprint" id="nkAktar"><h2>Değişiklikleri kaydet</h2>
<p class="sub">Düzeltmeler bu tarayıcıda kendiliğinden saklanır. Bitince <b>Değişiklikleri kaydet</b> ile bir dosya (JSON) alın ve ana çalışmayı yürütene gönderin; o dosyayı Norm Kadro sayfasındaki “Norm kadroyu içeri al” ile alır (önce ne değişeceği gösterilir).</p>
<div class="row"><button class="btn pri" data-act="nk-kaydet">Değişiklikleri kaydet</button></div></div>`;
  }
  const ust = c ? `<div class="msg w" id="nkCalismaMsg"><b>Norm kadro çalışması</b> – ${esc(c.okul || '(kurum adı yok)')} · ${donemYaz(E.N(c.butceYili))}. Bu dosya eğitim biriminin norm kadro çalışmasıdır: ders planı, okutan atamaları ve görev tanımları burada düzenlenir. Öğrenci ve şube sayıları ana çalışmadan geldi (değiştirilmez); personel, ücret ve maliyet bilgisi yoktur. Bitince “Norm kadroyu dışarı al” ile dosyayı geri gönderin.</div>` : '';
  const geri = NORM_GERI ? `<div class="msg i" id="nkGeriMsg"><b>Norm kadro dosyadan alındı.</b> ${esc(NORM_GERI.ozet)}${NORM_GERI.kul.length ? ` <b>⚠ Personelde yeni tabloda olmayan görev: ${esc(NORM_GERI.kul.join(', '))}.</b>` : ''} <button class="btn sm noprint" data-act="nk-geri">Geri al (önceki norm kadroya dön)</button></div>` : '';
  return `${ust}<div class="card noprint" id="nkAktar"><h2>Eğitim birimiyle norm kadro çalışması</h2>
<p class="sub">Norm kadroyu bir dosyayla eğitim birimine gönderip geri alırsınız. <b>Personel adı, ücret ve birim maliyet dosyaya girmez.</b></p><details class="ayr"><summary>Ayrıntılar</summary><ul><li><b>Müdür yardımcıları için düzenleme dosyası</b> (aşağıda): tek başına açılan bir dosyadır; çift tıklanınca doğrudan norm kadro çalışması açılır. Müdür yardımcıları yalnız norm kadroyu, ders planını, okutan atamalarını ve ders saatlerini düzeltir, “Değişiklikleri kaydet” ile bir dosya (JSON) alıp size gönderir; siz onu “Norm kadroyu içeri al” ile alırsınız.</li><li><b>Norm kadroyu dışarı al:</b> ders planı, okutan atamaları, İngilizce saatleri ve görev tanımları (ölçüt, dağıtım, ücret kalemi) bir dosyaya (JSON) yazılır.</li><li>Öğrenci ve şube sayıları hesap için bilgi olarak eklenir.</li><li>Eğitim birimi dosyayı <i>boş</i> bir planlama dosyasında “Norm kadroyu içeri al” ile açar, aynı ekranlarda çalışır ve dışarı alıp geri gönderir.</li><li><b>Norm kadroyu içeri al:</b> ana çalışmada yalnız norm kadro değişir (ders planı, okutanlar, Native saatleri, görev tanımları).</li><li>Önce ne değişeceği gösterilir; onaydan sonra “Geri al” ile dönülebilir.</li></ul></details>
<div class="row"><button class="btn pri" data-act="nk-disari">Norm kadroyu dışarı al</button><button class="btn" data-act="nk-iceri">Norm kadroyu içeri al</button><input type="file" id="nkDosya" accept=".json,application/json" hidden></div>${geri}</div>`;
}
function nkBaslangicHtml() {
  const c = nkCalisma();
  return c ? `<div class="msg w" id="nkBasMsg"><b>Bu bir norm kadro çalışmasıdır</b> (${esc(c.okul || '(kurum adı yok)')} · ${donemYaz(E.N(c.butceYili))}). Yalnız <a href="#norm" data-go="norm">Norm Kadro</a> sayfasında çalışın; bitince “Norm kadroyu dışarı al” ile dosyayı geri gönderin. Bütçe, ücret ve personel ekranları bu çalışmada kullanılmaz.</div>` : '';
}
ACT['nk-disari'] = () => {
  const o = normDisariVeri(), ad = String(o.okul || 'Okul').replace(/[^0-9A-Za-zÇĞİÖŞÜçğıöşü]+/g, '_').replace(/^_+|_+$/g, '') || 'Okul';
  download(`Norm_Kadro_Calismasi_${ad}_${o.butceYili}_${stamp()}.json`, JSON.stringify(o, null, 1));
};
ACT['nk-kaydet'] = () => ACT['nk-disari']();          // düzenleme dosyası: aynı biçimde (dışarı al dosyası) kaydeder
ACT['nk-iceri'] = () => { const f = $('#nkDosya'); if (!f) return; f.value = ''; f.click(); };
ACT['nk-geri'] = () => {
  if (!NORM_GERI || !confirm('Dosyadan almadan önceki norm kadroya dönülsün mü? Aldıktan sonra yaptığınız değişiklikler de geri alınır.')) return;
  S = NORM_GERI.s; NORM_GERI = null; buildAll(); touch(); go('norm');
};
document.addEventListener('change', (e) => {
  const el = e.target; if (!el || el.id !== 'nkDosya') return;
  const f = el.files && el.files[0]; if (!f) return;
  const r = new FileReader(); r.onload = () => normIceAlMetin(String(r.result)); r.readAsText(f);
});
// ================================================================ Müdür yardımcıları için düzenleme dosyası
// “Paylaşım dosyası” (salt okunur) yerine: bugünkü “dışarı al” verisi (normDisariVeri – personel adı, ücret, birim maliyet YOK) şablonla birlikte
// TEK HTML'e gömülür (<script type="application/json" id="norm-kadro-verisi">). Dosya çift tıklanınca doğrudan norm kadro çalışması kipinde açılır
// (içeri alma adımı yok); yalnız Norm Kadro (ve Yardım) sayfası görünür. “Değişiklikleri kaydet” dışarı al biçiminde dosya verir; ana çalışmada
// “Norm kadroyu içeri al” ile alınır (özet, onay, Geri al, kurum / yıl uyarısı aynen). Şablon: açılıştaki (henüz çizilmemiş) sayfanın kopyası;
// gömülü program verisi (fatura-verisi) ve önceki gömülü norm verisi çıkarılır. Logo eklenmez. Tarayıcı kaydı ana çalışmanın anahtarından ayrıdır.
const NK_GOMULU_ID = 'norm-kadro-verisi', NK_DUZ_SAYFALAR = ['norm', 'yardim'];
let NK_SABLON = null, NK_DUZENLEME = false;
function nkSablonAl() { try { NK_SABLON = document.documentElement.cloneNode(true); } catch (x) { NK_SABLON = null; } }
const nkDepoAnahtari = (o) => STORE_BASE + '|norm|' + kurumAdiAnahtar(o.okul || '') + '|' + E.N(o.butceYili);
function nkGomuluOku() {          // gömülü norm verisi: denetlenmiş nesne, yoksa null; bozuksa { hata }
  const el = document.getElementById(NK_GOMULU_ID); if (!el) return null;
  try { return normDosyaDenetle(JSON.parse(el.textContent)); } catch (x) { return { hata: x.message }; }
}
function nkDuzenlemeAc(o) {       // init: tarayıcıda aynı dosyanın (tarih) kaydı varsa o, yoksa gömülü veriden çalışma
  STORE_KEY = nkDepoAnahtari(o);
  const k = loadState(), tarih = String(o.tarih || '').slice(0, 30);
  S = (k && k.ui && k.ui.normCalisma && k.ui.normCalisma.tarih === tarih) ? k : normCalismaKur(o);
  S.ui.normCalisma.duzenleme = 1; NK_DUZENLEME = true;
}
function nkDuzenlemeHtml(o) {
  if (!NK_SABLON) throw new Error('sayfa şablonu okunamadı');
  const k = NK_SABLON.cloneNode(true);
  k.querySelectorAll('#fatura-verisi, #' + NK_GOMULU_ID).forEach((e) => e.remove());
  const sc = document.createElement('script'); sc.type = 'application/json'; sc.id = NK_GOMULU_ID;
  sc.textContent = JSON.stringify(o).replace(/</g, '\\u003c');
  const body = k.querySelector('body'); if (!body) throw new Error('sayfa şablonu eksik');
  body.insertBefore(sc, body.querySelector('script'));
  return '<!DOCTYPE html>\n' + k.outerHTML;
}
ACT['nk-duzenleme'] = () => {
  const o = normDisariVeri(), ad = String(o.okul || 'Okul').replace(/[^0-9A-Za-zÇĞİÖŞÜçğıöşü]+/g, '_').replace(/^_+|_+$/g, '') || 'Okul';
  let h; try { h = nkDuzenlemeHtml(o); } catch (x) { alert('Düzenleme dosyası oluşturulamadı: ' + x.message); return; }
  download(`Norm_Kadro_Duzenleme_${ad}_${o.butceYili}_${stamp()}.html`, h, 'text/html');
};
// düzenleme dosyasında yalnız Norm Kadro ve Yardım açılır (öbür sayfalara gidiş Norm Kadro'ya döner)
const NK_GO_ASIL = go;
// İK personel dosyasında (aşağıda) yalnız Personel ve Yardım
const nkIzinliSayfalar = () => (NK_DUZENLEME ? NK_DUZ_SAYFALAR : IK_KIP ? IK_SAYFALAR : null);
go = function (id) { const iz = nkIzinliSayfalar(); return NK_GO_ASIL(iz && iz.indexOf(id) < 0 ? iz[0] : id); };
function nkNavSadelestir() {
  const iz = nkIzinliSayfalar(); if (!iz) return;
  $$('#nav a').forEach((a) => { if (iz.indexOf(a.dataset.v) < 0) a.style.display = 'none'; });
  $$('#nav .grp').forEach((g) => { g.style.display = 'none'; });
}

// norm kadro çalışmasında öğrenci ve şube sayıları ana çalışmadan gelir: Öğrenci sayfası salt okunur
const NK_OGR_RENDER = RENDER.ogrenci;
RENDER.ogrenci = function () {
  if (NK_OGR_RENDER) NK_OGR_RENDER();
  const c = !!nkCalisma(), v = $('#v-ogrenci'); if (!v) return;
  $$('input.in, select.in, button[data-act^="ogr-"]', v).forEach((el) => { if (el.disabled !== c) { el.disabled = c; el.title = c ? 'Norm kadro çalışması: öğrenci ve şube sayıları ana çalışmadan gelir' : ''; } });
  let m = $('#nkOgrMsg'); if (c && !m) { m = document.createElement('div'); m.id = 'nkOgrMsg'; m.className = 'msg w'; m.textContent = 'Norm kadro çalışması: öğrenci ve şube sayıları ana çalışmadan geldi; burada değiştirilmez.'; v.insertBefore(m, v.firstChild); }
  if (!c && m) m.remove();
};

// ================================================================ Açıklamalar: kısa özet + açılır “Ayrıntılar”
// Yazdırırken kapalı ayrıntılar açık basılır, sonra eski hâline döner.
// Yazdır düğmeleri ve tarayıcının kendi yazdırması (Ctrl+P) aynı çıktıyı verir (V.1.2): Ctrl+P'de sınıf, açık sayfanın düğmesinden bulunur
const YAZDIR_SINIF = { veli: 'print-lp', ozet: 'print-oz', pano: 'print-pano', yonetim: 'print-yon', fiyat: 'print-ul' };
let YAZDIR_KENDI = false;
function yazdir(sinif) { document.body.className = sinif; window.print(); setTimeout(() => { document.body.className = ''; }, 300); }
window.addEventListener('beforeprint', () => { if (/print-/.test(document.body.className)) return; const v = ($('.view.act') || {}).id || ''; YAZDIR_KENDI = true; document.body.className = YAZDIR_SINIF[v.replace(/^v-/, '')] || 'print-cur'; });
window.addEventListener('afterprint', () => { if (YAZDIR_KENDI) { YAZDIR_KENDI = false; document.body.className = ''; } });
window.addEventListener('beforeprint', () => { $$('details.ayr').forEach((d) => { if (!d.open) { d.open = true; d.dataset.yazdir = '1'; } }); });
window.addEventListener('afterprint', () => { $$('details.ayr[data-yazdir]').forEach((d) => { d.open = false; d.removeAttribute('data-yazdir'); }); });

// ================================================================ İK için personel düzenleme dosyası
// Norm kadro düzenleme dosyasının düzeni: şablon + gömülü veri, TEK HTML, doğrudan “personel çalışması” kipinde açılır; yalnız Personel (ve Yardım)
// sayfası görünür. Fark: kişisel veri içerdiği için PAROLAYLA ŞİFRELİ – Web Crypto, PBKDF2-SHA256 (IK_TUR tur) + AES-GCM 256, rastgele tuz ve iv.
// Dosyanın kaynağında yalnız kurum adı, bütçe yılı, tarih ve şifreli kap durur; kişi adı / tutar düz metin olarak YOK. Parola hiçbir yere yazılmaz
// (yalnız açık sayfanın belleğinde); unutulursa kurtarma yolu yoktur. Tarayıcı kaydı da aynı parolayla şifreli (düz metin kayıt yapılmaz).
// Dosyaya ücret, gider, mizan ve program (fatura) verisi girmez. “Değişiklikleri kaydet” aynı parolayla şifreli aktarım dosyası (JSON) verir; ana
// çalışmada “Personeli içeri al”: parola → özet (eklenen / çıkan, adı düzeltilen, maaşı değişen, ders saati çakışması, maliyet farkı) → onay →
// Geri al. Eşleştirme kalıcı satır kimliğiyle (personel[].id; ad düzeltmesi aynı kişidir). Yalnız personel değişir. Logo eklenmez.
const IK_GOMULU_ID = 'ik-personel-verisi', IK_SAYFALAR = ['personel', 'yardim'], IK_TUR = 250000;
const IK_DOSYA_TUR = 'okulist-ik-personel', IK_AKTARIM_TUR = 'okulist-ik-aktarim';
const IK_DERS = ['maasaDahil', 'ekDers', 'nobet', 'takviyeSaat'];            // ders saati alanları (çakışma denetimi)
const IK_DERS_AD = { maasaDahil: 'maaşa dahil ders', ekDers: 'ek ders', nobet: 'nöbet', takviyeSaat: 'takviye' };
const IK_ALAN_AD = { ad: 'ad soyad', sinif: 'personel sınıfı', gorev: 'görev / branş', tur: 'çalışma türü', dagitim: 'maliyet dağıtımı', pay: 'dağıtım oranları', mevcutNet: 'mevcut net maaş', ucretliSaat: 'ders saati net ücreti', yeniNetOverride: 'yeni net (elle)',
  sonrakiNetOverride: 'bir sonraki net (elle)', ozelEkDers: 'özel ek ders ücreti', digerEk: 'diğer ek ödeme', basAy: 'başlama ayı', calismaOran: 'çalışma oranı', emekli: 'emekli', zamAyiOverride: 'zam ayı', zamSayisiOverride: 'zam sayısı', kira: 'kira', kiraAy: 'kira artış ayı', kiraBrut: 'kira brüte dahil mi',
  odenek: 'hazırlık ödeneği', odenekTutar: 'hazırlık ödeneği tutarı', odenekOran: 'hazırlık ödeneği oranı', bransSaat: 'branş ders saati' };
const ikDeger = (v) => (Array.isArray(v) ? v.map(ikDeger).join(' / ') : E.blank(v) ? 'boş' : typeof v === 'number' ? v.toLocaleString('tr-TR', { maximumFractionDigits: 2 }) : String(v));
// Kartın yazısı. Fark ham değerle aranır (ikFarkli – uygulama yolunun karşılaştırması); yazı yalnız gösterir: oran yüzde, tutar kuruşluysa iki ondalık,
// iki değer yuvarlanınca aynı görünüyorsa farkı gösterecek kadar ondalık. Alanın iç adı karta yazılmaz.
const IK_KART_AD = { netOnay: 'net onayı' };
const IK_PARA = ['mevcutNet', 'ucretliSaat', 'yeniNetOverride', 'sonrakiNetOverride', 'ozelEkDers', 'digerEk', 'kira', 'odenekTutar', 'netOnay'], IK_YUZDE = ['calismaOran', 'odenekOran'];
const ikAlanAd = (k) => IK_ALAN_AD[k] || IK_DERS_AD[k] || IK_KART_AD[k] || (k.indexOf('gorevSaat.') === 0 ? (S.params.gorevDisi.find((g) => 'gorevSaat.' + g.id === k) || {}).ad || 'ders dışı görev' : 'diğer bilgi');
const ikHam = (x) => (E.blank(x) ? 'null' : JSON.stringify(x)), ikFarkli = (a, b) => ikHam(a) !== ikHam(b);
const ikSayi = (v, k) => (IK_YUZDE.includes(k) ? Number((v * 100).toPrecision(15)) : v);
function ikYaz(v, k, d) {
  if (Array.isArray(v)) return v.map((x) => ikYaz(x, k, d)).join(' / ');
  if (E.blank(v) || typeof v !== 'number') return ikDeger(v);
  const x = ikSayi(v, k), ond = d || 2;
  return (k === 'pay' || IK_YUZDE.includes(k) ? '%' : '') + x.toLocaleString('tr-TR', { minimumFractionDigits: IK_PARA.includes(k) && !Number.isInteger(x) ? 2 : 0, maximumFractionDigits: ond });
}
function ikCift(a, b, k) {         // [eski, sonraki]: ham değerler farklıysa iki yazı da farklıdır
  if (Array.isArray(a) && Array.isArray(b)) { const c = a.map((x, i) => ikCift(x, b[i], k)); return [0, 1].map((j) => c.map((x) => x[j]).join(' / ')); }
  if (!ikFarkli(a, b)) return [ikYaz(a, k), ikYaz(b, k)];
  let d = 2;
  if (typeof a === 'number' && typeof b === 'number') { const x = ikSayi(a, k), y = ikSayi(b, k); while (d < 15 && x.toFixed(d) === y.toFixed(d)) d++; }
  const e = ikYaz(a, k, d), y = ikYaz(b, k, d);
  return ikBosluksuz(e) === ikBosluksuz(y) ? [e, y + (typeof a === 'string' && typeof b === 'string' ? ' (boşluk farkı)' : ' (yazım farkı)')] : [e, y];
}
const ikBosluksuz = (s) => String(s).replace(/\s+/g, ' ').trim();
// Alınınca Fiyatlar sayfasında değişecek ücretler. Aday çalışma, sayfanın kullandığı hesapla (recalc: alt sınır, elle yazılan fiyat, “—” gizlemesi)
// bir an için hesaplanır; canlı çalışma ve hesap geri konur. Karşılaştırılan, sayfada okunan yazıdır.
function ikEkranHesap(n) {
  const s0 = S, r0 = R, ek = [];
  try {
    S = clone(n);
    Object.keys(SINIR).forEach((p) => { if (p.indexOf('personel.0.') === 0) for (let i = s0.personel.length; i < S.personel.length; i++) { const y = `personel.${i}.${p.slice(11)}`; if (!SINIR[y]) { SINIR[y] = SINIR[p]; ek.push(y); } } });      // sona eklenen satırların kutu sınırları
    recalc(); return R;
  } finally { S = s0; R = r0; ek.forEach((y) => { delete SINIR[y]; }); }
}
const IK_FIYAT_AD = ['Eğitim', 'Etüt', 'Takviye ders', 'Yemek', 'Kitap-kırtasiye (ilan)', 'Kitap uygulama fiyatı'];
function ikFiyatEkran(r) {      // sınıf başına Fiyatlar tablosundaki yazılar: [toplam, altı kalem]; kutusuna fiyat yazılmış kalem değişmez (null)
  const y = (v) => (v > 0 ? F(v, 'int') : '—');
  return r.motor.map((o, i) => [F(o.R + o.Y + o.AO, 'int')].concat([o.R, o.E > 0 || o.U > 0 ? o.Y : 0, o.AG, o.AO, o.AW, r.fiyatKurali !== 'kademe' ? o.AWu : 0].map((v, j) => (E.blank(j < 5 ? (S.ucret.karar[i] || [])[j] : (S.ucret.kitapUyg || [])[i]) ? y(v) : null))));
}
function ikFiyatFark(r1) {
  const a = ikFiyatEkran(R), b = ikFiyatEkran(r1), l = [];
  a.forEach((x, i) => x.forEach((e, k) => {
    const y = b[i][k]; if (e === y) return;
    const ad = k ? IK_FIYAT_AD[k - 1] : 'Eğitim + Etüt + Yemek', m = y === '—' ? `${e} TL → —` : `${e} → ${y} TL`, alt = [1, 2, 4].includes(k) && x[0] !== b[i][0];          // toplamı yazılan sınıfta kalemler açılır listede
    const v = l.find((z) => z[0] === ad && z[1] === m && z[3] === alt); if (v) v[2].push(R.motor[i].A); else l.push([ad, m, [R.motor[i].A], alt]);
  }));
  return l;
}
function ikFiyatHtml(l) {
  const yaz = (d) => [...new Set(d.map((x) => x[0]))].map((ad) => `<li><b>${esc(ad)}:</b> ${d.filter((x) => x[0] === ad).map((x) => `<b>${esc(x[1])}</b> (${esc(x[2].length === R.motor.length ? 'bütün sınıflar' : x[2].join(', '))})`).join('; ')}</li>`).join(''), alt = l.filter((x) => x[3]);
  return l.length ? `<div id="ikFiyat"><b>Fiyatlar sayfasında değişecek ücretler</b> (KDV dahil, yıllık):<ul>${yaz(l.filter((x) => !x[3]))}</ul>${alt.length ? `<details class="ayr"><summary>Kalem kalem</summary><ul>${yaz(alt)}</ul></details>` : ''}</div>` : '';
}
// İçeri alınırken ezilen ana çalışma değerleri (kişi, alan, eski, yeni): çalışmada durur, kullanıcı kapatana kadar Personel sayfasında görünür
const ikEzilenListe = (l) => `<ul>${l.map((x) => `<li>${esc(x[0])} – ${esc(IK_KART_AD[x[1]] || x[1])}: ${esc(x[2])} → <b>${esc(x[3])}</b></li>`).join('')}</ul>`;
const ikEzilenHtml = () => { const l = S.ui && Array.isArray(S.ui.ikEzilen) ? S.ui.ikEzilen : []; return l.length ? `<div class="msg w" id="ikEzilen"><b>İK dosyası ana çalışmadaki ${l.length} değerin yerine geçti.</b> Bu değerleri dosya oluşturulduktan sonra siz de değiştirmiştiniz; İK’nın yazdığı geçerli oldu.${ikEzilenListe(l)}<button class="btn sm noprint" data-act="ik-ezilen-tamam">Gördüm, kapat</button></div>` : ''; };
const IK_MAAS = ['mevcutNet', 'ucretliSaat', 'yeniNetOverride', 'sonrakiNetOverride'];
const IK_UYARI = 'Kişisel veri içerir; yalnız yetkili kişiyle paylaşın; parolayı dosyayla aynı kanaldan göndermeyin.';
const IK_KURTARMA = 'Parola hiçbir yere kaydedilmez; unutulursa dosya açılamaz, kurtarma yolu yoktur.';
const IK_YANLIS = 'Parola yanlış ya da dosya bozuk.';
let IK_KIP = false, IK_AKTIF = false, IK_PAROLA = null, IK_BILGI = null, IK_BEKLEYEN = null, IK_GERI = null, IK_DEPO_T = null;

// ---- şifreleme
const ikB64 = (u) => { let s = ''; for (let i = 0; i < u.length; i += 0x8000) s += String.fromCharCode.apply(null, u.subarray(i, i + 0x8000)); return btoa(s); };
const ikB64Coz = (b) => { const s = atob(b), u = new Uint8Array(s.length); for (let i = 0; i < s.length; i++) u[i] = s.charCodeAt(i); return u; };
const ikCryptoVar = () => !!(window.crypto && window.crypto.subtle && window.crypto.getRandomValues);
async function ikAnahtar(parola, tuz, tur) {
  const ham = await crypto.subtle.importKey('raw', new TextEncoder().encode(parola), 'PBKDF2', false, ['deriveKey']);
  return crypto.subtle.deriveKey({ name: 'PBKDF2', salt: tuz, iterations: tur, hash: 'SHA-256' }, ham, { name: 'AES-GCM', length: 256 }, false, ['encrypt', 'decrypt']);
}
async function ikSifrele(nesne, parola) {
  const tuz = crypto.getRandomValues(new Uint8Array(16)), iv = crypto.getRandomValues(new Uint8Array(12));
  const k = await ikAnahtar(parola, tuz, IK_TUR);
  const v = new Uint8Array(await crypto.subtle.encrypt({ name: 'AES-GCM', iv }, k, new TextEncoder().encode(JSON.stringify(nesne))));
  return { alg: 'PBKDF2-SHA256/AES-GCM-256', tur: IK_TUR, tuz: ikB64(tuz), iv: ikB64(iv), veri: ikB64(v) };
}
async function ikCoz(kap, parola) {          // yanlış parolada / bozuk kapta hata fırlatır
  if (!kap || !kap.tuz || !kap.iv || !kap.veri || !(E.N(kap.tur) >= 100000)) throw new Error('kap eksik');
  const k = await ikAnahtar(parola, ikB64Coz(kap.tuz), E.N(kap.tur));
  const d = await crypto.subtle.decrypt({ name: 'AES-GCM', iv: ikB64Coz(kap.iv) }, k, ikB64Coz(kap.veri));
  return JSON.parse(new TextDecoder().decode(d));
}

// ---- parola penceresi (prompt() parolayı açık gösterir; bu pencere type=password)
function ikParolaSor(o) {
  return new Promise((coz) => {
    const eski = document.getElementById('ikPerde'); if (eski) eski.remove();
    const d = document.createElement('div'); d.id = 'ikPerde';
    d.setAttribute('style', 'position:fixed;inset:0;background:rgba(15,25,35,.94);z-index:9999;display:flex;align-items:center;justify-content:center');
    d.innerHTML = `<div class="card" style="max-width:480px;width:92%"><h2>${esc(o.baslik)}</h2>${o.aciklama ? `<p class="sub">${o.aciklama}</p>` : ''}
<div style="display:flex;flex-direction:column;gap:8px;margin:8px 0"><input type="password" id="ikP1" class="in" style="text-align:left" autocomplete="${o.iki ? 'new-password' : 'current-password'}" placeholder="Parola">${o.iki ? '<input type="password" id="ikP2" class="in" style="text-align:left" autocomplete="new-password" placeholder="Parola (yeniden)">' : ''}</div>
<div id="ikPMsg" class="msg e" style="display:none"></div>
<div class="row"><button class="btn pri" id="ikPTamam">${esc(o.dugme || 'Tamam')}</button>${o.vazgecYok ? '' : '<button class="btn" id="ikPVazgec">Vazgeç</button>'}</div></div>`;
    document.body.appendChild(d);
    const p1 = d.querySelector('#ikP1'), p2 = d.querySelector('#ikP2'), msg = d.querySelector('#ikPMsg'), tamam = d.querySelector('#ikPTamam');
    const yaz = (t) => { msg.textContent = t || ''; msg.style.display = t ? '' : 'none'; };
    const bitir = (v) => { d.remove(); coz(v); };
    let mesgul = false;
    const gonder = async () => {
      if (mesgul) return;
      const p = p1.value;
      if (o.iki) {
        if (p.length < 8) { yaz('Parola en az 8 karakter olmalı.'); return; }
        if (p !== p2.value) { yaz('İki parola aynı değil.'); return; }
      } else if (!p) { yaz('Parolayı yazın.'); return; }
      mesgul = true; tamam.disabled = true; yaz('');
      let h = null; try { h = o.dogrula ? await o.dogrula(p) : null; } catch (x) { h = IK_YANLIS; }
      mesgul = false; tamam.disabled = false;
      if (h) { yaz(h); p1.value = ''; if (p2) p2.value = ''; p1.focus(); return; }
      bitir(p);
    };
    tamam.addEventListener('click', gonder);
    d.addEventListener('keydown', (e) => { if (e.key === 'Enter') { e.preventDefault(); gonder(); } });
    const vz = d.querySelector('#ikPVazgec'); if (vz) vz.addEventListener('click', () => bitir(null));
    setTimeout(() => { try { p1.focus(); } catch (x) { /* yok */ } }, 0);
  });
}

// ---- İK dosyasının açılışı (init)
function ikGomuluOku() {           // gömülü İK dosyası bilgisi (şifreli kap), yoksa null; bozuksa { hata }
  const el = document.getElementById(IK_GOMULU_ID); if (!el) return null;
  try {
    const o = JSON.parse(el.textContent);
    if (!o || o.tur !== IK_DOSYA_TUR || !o.kap) throw new Error('dosya türü tanınmadı');
    return o;
  } catch (x) { return { hata: x.message }; }
}
const ikDepoAnahtari = (o) => STORE_BASE + '|ik|' + kurumAdiAnahtar(o.okul || '') + '|' + E.N(o.butceYili);
function ikKilitAc(o) {            // init sonunda: parola sorulur; doğru parolayla şifreli kap çözülür, çalışma açılır
  if (o.hata || !ikCryptoVar()) {
    const m = o.hata ? 'İK personel dosyası okunamadı: ' + o.hata : 'Bu tarayıcı şifreli dosyayı açamıyor (Web Crypto yok). Dosyayı güncel Edge ya da Chrome ile açın.';
    const d = document.createElement('div'); d.id = 'ikPerde'; d.setAttribute('style', 'position:fixed;inset:0;background:rgba(15,25,35,.94);z-index:9999;display:flex;align-items:center;justify-content:center');
    d.innerHTML = `<div class="card" style="max-width:480px"><div class="msg e">${esc(m)}</div></div>`; document.body.appendChild(d); return;
  }
  let veri = null;
  ikParolaSor({ baslik: 'İK personel dosyası', vazgecYok: true, dugme: 'Aç',
    aciklama: `${esc(o.okul || '(kurum adı yok)')} · ${donemYaz(E.N(o.butceYili))}. Dosya parolayla şifrelidir; açmak için parolayı yazın. ${IK_KURTARMA}`,
    dogrula: async (p) => { try { veri = await ikCoz(o.kap, p); } catch (x) { return IK_YANLIS; } return veri && veri.s ? null : IK_YANLIS; } })
    .then(async (p) => {
      IK_BILGI = { okul: o.okul, butceYili: o.butceYili, tarih: o.tarih }; IK_DEPO_SON = ikDepoHam();
      // bu tarayıcıda aynı dosyanın şifreli kaydı varsa (aynı parolayla) o açılır: düzeltmeler kaybolmaz
      try { const k = JSON.parse(localStorage.getItem(ikDepoAnahtari(o)) || 'null'); if (k && k.tarih === o.tarih && k.kap) { const v = await ikCoz(k.kap, p); if (v && v.s) veri = v; } } catch (x) { /* kayıt yok ya da açılmadı: dosyadaki veri */ }
      IK_PAROLA = p;
      S = kayittanYukle(veri.s); IK_AKTIF = true;
      recalc(); buildAll(); go('personel'); touch();
    });
}
// V.1.1.7: İK dosyası iki sekmede açıksa son yazan öbürünü ezmesin (app_core.js depoUyari ile aynı kural, şifreli kayıt anahtarında)
let IK_DEPO_SON = null;
const ikDepoHam = () => { try { return IK_BILGI ? localStorage.getItem(ikDepoAnahtari(IK_BILGI)) : null; } catch (x) { return null; } };
const ikBaskaSekme = () => { const h = ikDepoHam(); return h !== null && h !== IK_DEPO_SON; };
function ikDepoOlayi(e) { if (IK_AKTIF && !DEPO_KAPALI && IK_BILGI && e.key === ikDepoAnahtari(IK_BILGI) && e.newValue !== null && e.newValue !== IK_DEPO_SON) depoUyari(); }
function ikDepoKaydet() {          // İK kipinde saveSoon yerine: şifreli tarayıcı kaydı
  clearTimeout(IK_DEPO_T);
  if (!IK_AKTIF || !IK_PAROLA || DEPO_KAPALI) return;
  IK_DEPO_T = setTimeout(async () => {
    if (ikBaskaSekme()) { depoUyari(); return; }
    try {
      const kap = await ikSifrele({ s: S }, IK_PAROLA);
      if (ikBaskaSekme()) { depoUyari(); return; }       // şifreleme sürerken öbür sekme yazdı
      const m = JSON.stringify({ tarih: IK_BILGI.tarih, kap });
      localStorage.setItem(ikDepoAnahtari(IK_BILGI), m); IK_DEPO_SON = m;
      const t = new Date(), el = $('#savest'); if (el) el.textContent = 'Şifreli kaydedildi ' + t.toTimeString().slice(0, 5);
    } catch (x) { const el = $('#savest'); if (el) el.textContent = 'Tarayıcı kaydı kullanılamıyor – Değişiklikleri kaydet'; }
  }, 700);
}

// ---- ana çalışma: dosyayı oluştur
function ikTaban(personel) {       // dosya oluşturulurken personel (adı dolu satırlar) – içeri almada çakışma denetimi için
  const t = {}; personel.forEach((p) => { if (p && p.id && !E.blank(p.ad)) { const k = clone(p); delete k.belge; t[p.id] = k; } }); return t;
}
// Dosyaya yalnız personel maliyeti ve norm kadro hesabının gerektirdiği varsayımlar girer (fiyat, pazarlık, indirim, nakit,
// gider bilgisi YOK). Öğrenciden yalnız norm kadro dosyasının taşıdığı en az alan: sınıf başına öğrenci, şube, kız öğrenci / kız şube.
const IK_PARAM_KALIR = ['enflasyon', 'enflasyon2', 'tefeTufe', 'asgOcak0', 'asgOcak1', 'asgOcak2', 'maasEk', 'maasEkSinif', 'artisKurali',
  'sgkIsci', 'sgkIsveren', 'sgkIsverenUcretli', 'sgkIsciEmekli', 'sgkIsverenEmekli', 'damga', 'sgkTavanKat', 'gvOran', 'gvLimit1',
  'ekUcret', 'ekUcretYeni', 'ekUcretSonraki', 'ekArtis', 'ekKats', 'ekTakvim', 'ekDersMax', 'takUcret', 'takArtis', 'saatMax1', 'saatMax2',
  'saatDuzeni', 'dersHaftasi', 'ayHafta', 'sinif', 'ucretli', 'ucretliZam', 'normAcikDahil', 'cinsiyetAyri', 'subeKap', 'subeBirles', 'subeKapat', 'kulupGrup', 'atolyeKatsayi', 'ekDersKurali', 'ekDersMahsup', 'gorevDisi'];
function ikDosyaVerisi() {
  const d = clone(DEFAULTS), s = normalize(d), P = S.params;
  s.meta = clone(S.meta); s.personel = clone(S.personel); s.norm = clone(S.norm);
  IK_PARAM_KALIR.forEach((k) => { if (k in P) s.params[k] = clone(P[k]); });
  Object.keys(P).forEach((k) => { if (/Surum$/.test(k)) s.params[k] = P[k]; });       // geçiş işaretleri (açılışta yeniden geçiş / not çıkmasın)
  normDisariVeri().ogr.forEach((x, j) => {
    const r = s.ogr[j]; if (!r) return;
    r.mevcut = x.ogrenci; r.yen = r.yen.map((_, k) => (k === 0 ? x.ogrenci : null)); r.yeni = r.yeni.map(() => null); r.sube = x.sube;
    r.kiz = x.kiz === undefined ? null : x.kiz; r.kizSube = x.kizSube === undefined ? null : x.kizSube;
  });
  const tarih = new Date().toISOString();
  s.ui = { maasaDahilVars: S.ui ? S.ui.maasaDahilVars : null, ik: { tarih, taban: ikTaban(S.personel) } };
  return { s, tarih };
}
function ikDosyaHtml(bilgi) {
  if (!NK_SABLON) throw new Error('sayfa şablonu okunamadı');
  const k = NK_SABLON.cloneNode(true);
  k.querySelectorAll('#fatura-verisi, #' + NK_GOMULU_ID + ', #' + IK_GOMULU_ID).forEach((e) => e.remove());
  const sc = document.createElement('script'); sc.type = 'application/json'; sc.id = IK_GOMULU_ID;
  sc.textContent = JSON.stringify(bilgi).replace(/</g, '\\u003c');
  const body = k.querySelector('body'); if (!body) throw new Error('sayfa şablonu eksik');
  body.insertBefore(sc, body.querySelector('script'));
  return '<!DOCTYPE html>\n' + k.outerHTML;
}
const ikDosyaAdi = (okul) => String(okul || 'Okul').replace(/[^0-9A-Za-zÇĞİÖŞÜçğıöşü]+/g, '_').replace(/^_+|_+$/g, '') || 'Okul';
ACT['ik-olustur'] = async () => {
  if (!ikCryptoVar()) { alert('Bu tarayıcı şifreli dosya oluşturamıyor (Web Crypto yok). Güncel Edge ya da Chrome kullanın.'); return; }
  if (!S.personel.some((p) => !E.blank(p.ad))) { alert('Personel listesi boş; önce personeli girin.'); return; }
  const p = await ikParolaSor({ baslik: 'İK için düzenleme dosyası – parola', iki: true, dugme: 'Dosyayı oluştur',
    aciklama: `<b>${IK_UYARI}</b><br>Parola en az 8 karakter olmalı; iki kez yazın. ${IK_KURTARMA}` });
  if (!p) return;
  try {
    const { s, tarih } = ikDosyaVerisi(), kap = await ikSifrele({ s }, p);
    const bilgi = { tur: IK_DOSYA_TUR, surum: 1, okul: S.meta.okul || null, butceYili: E.N(S.meta.butceYili), tarih, kap };
    download(`Personel_IK_Duzenleme_${ikDosyaAdi(S.meta.okul)}_${E.N(S.meta.butceYili)}_${stamp()}.html`, ikDosyaHtml(bilgi), 'text/html');
  } catch (x) { alert('İK dosyası oluşturulamadı: ' + x.message); }
};

// ---- İK dosyası: Değişiklikleri kaydet (aynı parolayla şifreli aktarım dosyası)
ACT['ik-kaydet'] = async () => {
  if (!IK_AKTIF || !IK_PAROLA) return;
  try {
    const personel = S.personel.filter((p) => !E.blank(p.ad)).map((p) => { const k = clone(p); delete k.belge; return k; });
    const kap = await ikSifrele({ personel, taban: (S.ui.ik && S.ui.ik.taban) || {} }, IK_PAROLA);
    const o = { tur: IK_AKTARIM_TUR, surum: 1, okul: IK_BILGI.okul || null, butceYili: E.N(IK_BILGI.butceYili), tarih: IK_BILGI.tarih, kayit: new Date().toISOString(), kap };
    download(`Personel_IK_Degisiklik_${ikDosyaAdi(IK_BILGI.okul)}_${E.N(IK_BILGI.butceYili)}_${stamp()}.json`, JSON.stringify(o));
  } catch (x) { alert('Kaydedilemedi: ' + x.message); }
};

// ---- ana çalışma: Personeli içeri al
const ikSay = (v) => (E.blank(v) ? null : E.N(v));
// secim: { 'id|alan': 'ana' } (ders saati çakışmasında ana çalışmanın değeri), { 'ad|id': 'ayri' } (aynı adlı kişi ayrı kişidir; varsayılan aynı kişi)
const ikAdEsit = (a, b) => !E.blank(a) && !E.blank(b) && String(a).trim() === String(b).trim();
// Üç yönlü karşılaştırma (t: dosya oluşturulurkenki hâl): İK'nın dokunmadığı, ana çalışmada sonradan değişmiş değer ana çalışmadaki hâliyle kalır.
// Ders dışı görevler görev görev karşılaştırılır. adla: kişi adıyla eşleşti (ana çalışmada satır yeniden yazılmış) – orada ana çalışmanın boş kutusu “silindi” sayılmaz.
// bos: İK'nın boşalttığı alanlar – ana değer her durumda kalır (0 yazılmış kutu boş değildir). ez: iki tarafın da değiştirdiği, İK'nınki yazılan alanlar (ders saatleri ayrıca sorulur, burada yoktur).
// Dağıtım oranı (pay) üç kutusuyla bir bütündür: İK üçünü de doldurduysa uygulanır, kutulardan biri bile boşsa hiçbiri uygulanmaz ve ana çalışmadaki üç
// değer kalır (kutu kutu karıştırmak toplamı bozar). t: dosya oluşturulurkenki kişi (yoksa boş satır). Dönen: { pay, n: sessiz korunan, satir: kartta yazacak }.
const ikPay = (p) => [0, 1, 2].map((i) => { const x = p && p.pay && p.pay[i]; return E.blank(x) ? null : x; });
const ikPayBos = (b) => b.map((v, i) => (v === null ? i : -1)).filter((i) => i >= 0);
function ikOran(eski, ip, t, adla) {
  const a = ikPay(eski), b = ikPay(ip), o = ikPay(t), es = (x, y) => x.every((v, i) => v === y[i]), ayni = es(b, o), bos = ikPayBos(b);
  if (es(a, b)) return { pay: a, n: 0 };
  if (ayni && !(adla && a.every(E.blank))) return { pay: a, n: 1 };          // İK dokunmamış
  return bos.length ? { pay: a, n: 0, satir: { ana: a, ik: b, bos } } : { pay: b, n: 0, satir: { ana: a, ik: b, bos, iki: !es(a, o) && !(adla && a.every(E.blank)) } };
}
function ikBirlestir(eski, ip, t, adla) {
  const p = clone(ip), es = (x) => (E.blank(x) ? 'null' : JSON.stringify(x)), ez = [], bos = []; let n = 0;
  const kalsin = (a, b, o) => es(b) === es(o) && es(a) !== es(o) && !(adla && E.blank(a));
  new Set(Object.keys(eski).concat(Object.keys(ip))).forEach((k) => {
    if (k === 'id' || k === 'belge' || k === 'gorevSaat' || k === 'pay') return;
    if (E.blank(ip[k]) && !E.blank(eski[k])) { p[k] = clone(eski[k]); if (E.blank(t[k])) n++; else bos.push([k, eski[k]]); }
    else if (kalsin(eski[k], ip[k], t[k])) { p[k] = eski[k] === undefined ? null : clone(eski[k]); n++; }
    else if (!IK_DERS.includes(k) && es(eski[k]) !== es(t[k]) && es(ip[k]) !== es(eski[k]) && !(adla && E.blank(eski[k]))) ez.push([k, eski[k], ip[k]]);
  });
  const ga = eski.gorevSaat || {}, gb = ip.gorevSaat || {}, go = t.gorevSaat || {};
  new Set(Object.keys(ga).concat(Object.keys(gb))).forEach((k) => {
    if (E.blank(gb[k]) && !E.blank(ga[k])) { p.gorevSaat = p.gorevSaat || {}; p.gorevSaat[k] = ga[k]; if (E.blank(go[k])) n++; else bos.push(['gorevSaat.' + k, ga[k]]); }
    else if (kalsin(ga[k], gb[k], go[k])) { p.gorevSaat = p.gorevSaat || {}; if (E.blank(ga[k])) delete p.gorevSaat[k]; else p.gorevSaat[k] = ga[k]; n++; }
  });
  const oran = ikOran(eski, ip, t, adla); p.pay = oran.pay; n += oran.n;
  return { p, n, ez, bos, oran: oran.satir };
}
function ikFark(veri, secim) {     // aday çalışma + özet
  const T = veri.taban || {}, ik = (veri.personel || []).filter((p) => p && typeof p.id === 'string' && p.id && !E.blank(p.ad));
  const yeni = clone(S), idx = {}; yeni.personel.forEach((p, i) => { if (p.id) idx[p.id] = i; });
  const ikIds = new Set(ik.map((p) => p.id)), silinen = [], ekl = [], cik = [], adDuz = [], maas = [], cak = [], adEs = [], ezilen = [], ezilenKart = [], bosalan = [], oranlar = [], eslesen = [], kullanilan = new Set(); let korunan = 0;
  ik.forEach((ip) => {
    let i = idx[ip.id];
    // aynı kimlik, dosya oluşturulduktan sonra iki tarafta ayrı ayrı eklenmiş farklı kişilerde olabilir (tabanda yok, ana tarafta ad dolu):
    // o zaman İK'nın kişisi YENİ sayılır, ana çalışmanın kişisi kalır
    const ayri = i !== undefined && !T[ip.id] && !E.blank(S.personel[i].ad);
    let eski = (i === undefined || ayri) ? null : S.personel[i], hedef = -1;
    // İK'dan “eklenen” görünen kişiyle ana çalışmada eşleşmemiş bir kişinin adı birebir aynıysa (ana çalışma adı silip yeniden yazmış → yeni
    // kimlik; ya da iki taraf aynı kişiyi ayrı ayrı eklemiş): varsayılan AYNI KİŞİ – İK değerleri ana satıra yazılır (çift sayım olmasın)
    if (!eski || E.blank(eski.ad)) {
      const j = S.personel.findIndex((p, k) => !kullanilan.has(k) && !ikIds.has(p.id) && ikAdEsit(p.ad, ip.ad));
      if (j >= 0) { const ayn = !(secim && secim['ad|' + ip.id] === 'ayri'); adEs.push({ id: ip.id, ad: ip.ad, ayni: ayn }); if (ayn) { hedef = j; kullanilan.add(j); } }
    }
    // dosyada vardı, ana çalışmada sonradan silindi: İK bir değerini değiştirmiş olsa da kendiliğinden geri gelmez; istenirse eklenir
    if (hedef < 0 && !ayri && T[ip.id] && (!eski || E.blank(eski.ad))) {
      const ekle = !!secim && secim['sil|' + ip.id] === 'ekle';
      silinen.push({ id: ip.id, ad: ip.ad, ekle }); if (!ekle) return;
    }
    if (hedef >= 0) { i = hedef; eski = S.personel[hedef]; }
    else if (i === undefined || ayri) {   // yeni kişi: bütünüyle boş satıra (yoksa sona)
      i = yeni.personel.findIndex((p) => bosPersonelSatiri(p) && !ikIds.has(p.id));
      if (i < 0) { yeni.personel.push(clone(DEFAULTS.personel[0])); i = yeni.personel.length - 1; }
    }
    // iki tarafın ayrı ayrı eklediği aynı kişi: ortak başlangıç boş satırdır; İK'nın boş bıraktığı kutu ana değeri silmez
    const mp = yeni.personel[i], t = T[ip.id] || (hedef >= 0 ? DEFAULTS.personel[0] : undefined);
    if (!eski || E.blank(eski.ad)) {
      ekl.push(ip.ad);
      const a = ikPay(T[ip.id]), b = ikPay(ip);          // yeni (ya da yeniden eklenen) kişi: eksik oran burada da uygulanmaz
      if (b.some(E.blank) && b.some((v, k) => v !== a[k])) { oranlar.push({ ad: ip.ad, ana: a, ik: b, bos: ikPayBos(b) }); ip = Object.assign({}, ip, { pay: a }); }
    } else {
      const yazili = new Set(['ad']);          // kartın başka bölümünde yazan alanlar
      eslesen.push({ eski, i, ad: ip.ad, yazili });
      if (t) { const b = ikBirlestir(eski, ip, t, hedef >= 0); ip = b.p; korunan += b.n; b.ez.forEach(([k]) => yazili.add(k)); if (b.oran) { if (!b.oran.bos.length) yazili.add('pay'); if (b.oran.iki) { ezilen.push([ip.ad, IK_ALAN_AD.pay, ikDeger(b.oran.ana), ikDeger(b.oran.ik)]); ezilenKart.push([ip.ad, IK_ALAN_AD.pay].concat(ikCift(b.oran.ana, b.oran.ik, 'pay'))); } else oranlar.push(Object.assign({ ad: ip.ad }, b.oran)); } b.bos.forEach(([k, a]) => bosalan.push([ip.ad, ikAlanAd(k), ikYaz(a, k)])); b.ez.forEach(([k, a, y]) => { ezilen.push([ip.ad, IK_ALAN_AD[k] || k, ikDeger(a), ikDeger(y)]); ezilenKart.push([ip.ad, ikAlanAd(k)].concat(ikCift(a, y, k))); }); }
      if (eski.ad !== ip.ad) adDuz.push([eski.ad, ip.ad]);
      if (IK_MAAS.some((k) => ikSay(eski[k]) !== ikSay(ip[k]))) maas.push([ip.ad, ikSay(eski.mevcutNet), ikSay(ip.mevcutNet)]);
      if (ikSay(eski.mevcutNet) !== ikSay(ip.mevcutNet)) yazili.add('mevcutNet');
      if (t) IK_DERS.concat(S.params.gorevDisi.map((g) => 'gorevSaat.' + g.id)).forEach((k) => { const gs = (x) => (k.indexOf('gorevSaat.') === 0 ? ikSay((x.gorevSaat || {})[k.slice(10)]) : ikSay(x[k])), a = gs(eski), b = gs(ip), o = gs(t); if (a !== o && b !== o && a !== b) yazili.add(k) && cak.push({ id: ip.id, ad: ip.ad, alan: k, ana: a, ik: b, gecerli: (secim && secim[ip.id + '|' + k]) || 'ik' }); });
    }
    const belge = mp.belge && eski && !E.blank(eski.ad) ? mp.belge : undefined;
    Object.keys(ip).forEach((k) => { if (k !== 'belge') mp[k] = clone(ip[k]); });
    if (belge) mp.belge = belge; else delete mp.belge;
    if (hedef >= 0) mp.id = eski.id; else if (ayri) mp.id = persYeniId();
    cak.filter((c) => c.id === ip.id && c.gecerli === 'ana').forEach((c) => { sp(mp, c.alan, c.ana); });
  });
  S.personel.forEach((p, i) => {     // İK'nın listeden çıkardığı kişiler (dosya oluşturulduğunda vardı); sonradan ana çalışmada eklenen kişiye dokunulmaz
    if (p && p.id && !E.blank(p.ad) && T[p.id] && !ikIds.has(p.id) && !kullanilan.has(i)) { cik.push(p.ad); const b = clone(DEFAULTS.personel[0]); b.id = persYeniId(); yeni.personel[i] = b; }
  });
  const n = normalize(yeni), r1 = ikEkranHesap(n), bosKayit = [];
  // İK'nın değiştirdiği öbür alanların hepsi: yazılacak kişi ana çalışmadakiyle alan alan karşılaştırılır (alan listesi tutulmaz)
  const degisen = [], duz = (p) => { const d = Object.assign({}, p); delete d.id; delete d.belge; delete d.gorevSaat; if (ikPay(d).every(E.blank)) d.pay = null; Object.keys(p.gorevSaat || {}).forEach((k) => { d['gorevSaat.' + k] = p.gorevSaat[k]; }); return d; };
  eslesen.forEach((x) => {
    const a = duz(x.eski), b = duz(n.personel[x.i]);
    new Set(Object.keys(a).concat(Object.keys(b))).forEach((k) => {
      const pay = k === 'pay' && !E.blank(a[k] && b[k]), e = pay ? ikPay(a) : a[k], y = pay ? ikPay(b) : b[k];          // oranın boş kutuları tek biçimde
      if (ikFarkli(e, y) && !x.yazili.has(k)) degisen.push([x.ad, ikAlanAd(k)].concat(ikCift(e, y, k)));
    });
    const ham = (p) => { const d = Object.assign({}, p); delete d.id; delete d.belge; delete d.gorevSaat; Object.keys(p.gorevSaat || {}).forEach((k) => { d['gorevSaat.' + k] = p.gorevSaat[k]; }); return d; }, h0 = ham(x.eski), h1 = ham(n.personel[x.i]);
    new Set(Object.keys(h0).concat(Object.keys(h1))).forEach((k) => { if (JSON.stringify(h0[k]) !== JSON.stringify(h1[k])) bosKayit.push(`${x.ad} – ${ikAlanAd(k)}: boş → boş`); });          // yalnız kartta başka satır yokken yazılır
  });
  const kademe = (r) => [0, 1, 2].map((k) => r.pers.reduce((t, p) => t + E.N(p.Y) * E.N(p.pay && p.pay[k]), 0)), k0 = kademe(R), dagilim = kademe(r1).map((v, k) => v - k0[k]);
  return { yeni: n, degisen, bosKayit, dagilim, ezilenKart, ek: ekGider(R, r1), fiyat: ikFiyatFark(r1), ekl, silinen, cik, adDuz, maas, cak, adEs, korunan, ezilen, bosalan, oranlar, y0: E.N(R.personelToplam.Y), y1: E.N(r1.personelToplam.Y), bos: !ekl.length && !cik.length && !adDuz.length && !maas.length && JSON.stringify(S.personel) === JSON.stringify(n.personel) };
}
function ikUyari(o) {
  const uy = [];
  if (kurumAdiAnahtar(o.okul) !== kurumAdiAnahtar(S.meta.okul)) uy.push(`⚠ Dosya başka bir kurumun: “${o.okul || '(adı yok)'}” (bu çalışma: “${S.meta.okul || '(adı yok)'}”).`);
  if (E.N(o.butceYili) !== E.N(S.meta.butceYili)) uy.push(`⚠ Dosya başka bir bütçe yılının: ${donemYaz(E.N(o.butceYili))} (bu çalışma: ${donemYaz(E.N(S.meta.butceYili))}).`);
  return uy;
}
// Kart hep o anki çalışmaya göredir: Personel sayfası her çizilişte bakar, çalışma değiştiyse kartı yeniler; b.html ekranda duran karttır
const ikIz = (b) => JSON.stringify([S, b.secim]);
const ikYenile = (b) => { b.uy = ikUyari(b.o); b.f = ikFark(b.veri, b.secim); b.iz = ikIz(b); };
const ikKartCiz = () => { const k = $('#ikIceriKart'); if (k) k.outerHTML = ikBekleyenHtml(); };
const ikPersonelCiz = RENDER.personel;
RENDER.personel = function () {
  ikPersonelCiz();
  const b = IK_BEKLEYEN; if (!b || b.iz === ikIz(b)) return;
  const h = b.html; ikYenile(b); if (ikBekleyenHtml() !== h) ikKartCiz();
};
function ikIceriHazirla(o, veri) {
  IK_BEKLEYEN = { o, veri, secim: {} }; ikYenile(IK_BEKLEYEN);
  persYenidenCiz(); if (CUR !== 'personel') go('personel');
  const k = $('#ikIceriKart'); if (k) k.scrollIntoView && k.scrollIntoView({ block: 'start' });
}
// kartta dağıtım oranı satırları: uygulanan (eski → yeni) ve eksik bırakıldığı için uygulanmayan
function ikOranHtml(l) {
  const uyg = l.filter((x) => !x.bos.length), eksik = l.filter((x) => x.bos.length), kutu = (x) => (x.bos.length === 3 ? 'üç kutu da' : x.bos.map((i) => ['Anaokulu', 'İlkokul', 'Ortaokul'][i]).join(' ve ') + (x.bos.length > 1 ? ' kutuları' : ' kutusu')) + ' boş';
  const kalan = (x) => (x.ana.every(E.blank) ? 'oran boş kaldı' : `<b>${esc(ikYaz(x.ana, 'pay'))}</b> korundu`);
  return (uyg.length ? `<div class="msg i" id="ikOranDegisen">Dağıtım oranı değişen ${uyg.length} kişi (Anaokulu / İlkokul / Ortaokul):<ul>${uyg.map((x) => `<li>${esc(x.ad)} – dağıtım oranı: ${esc(ikCift(x.ana, x.ik, 'pay')[0])} → <b>${esc(ikCift(x.ana, x.ik, 'pay')[1])}</b></li>`).join('')}</ul></div>` : '')
    + (eksik.length ? `<div class="msg w" id="ikOranEksik">Eksik bırakılan dağıtım oranı uygulanmaz (Anaokulu / İlkokul / Ortaokul):<ul>${eksik.map((x) => `<li>${esc(x.ad)} – dağıtım oranı: İK dosyasında eksik bırakılmış (${kutu(x)}), ${kalan(x)}${x.bos.length < 3 ? `; İK’nın yazdığı: ${esc(ikYaz(x.ik, 'pay'))}` : ''}</li>`).join('')}</ul></div>` : '');
}
function ikBekleyenHtml() {
  const b = IK_BEKLEYEN; if (!b) return '';
  const f = b.f, li = (a, fn) => (a.length ? `<ul class="eksik">${a.map(fn).join('')}</ul>` : '<p class="sub">Yok.</p>');
  const cift = (a, b, k) => ikCift(a, b, k).map((x, i) => ((i ? b : a) === null ? '—' : x));
  const fark = f.y1 - f.y0, satirYok = !f.bos && !f.ek && ![f.ekl, f.cik, f.adDuz, f.maas, f.degisen, f.ezilen, f.cak.filter((c) => c.gecerli !== 'ana'), f.oranlar.filter((x) => !x.bos.length)].some((x) => x.length);
  const cak = f.cak.length ? `<h3>Ders saati çakışması (${f.cak.length})</h3><p class="sub">Bu kişilerin ders saati dosya oluşturulduktan sonra ana çalışmada da (ör. norm kadro dosyasıyla) değişti ve İK başka bir değer gönderdi. Hangisi geçerli olsun?</p>
<div class="tw"><table id="ikCakisma"><thead><tr><th>Kişi</th><th>Saat</th><th>Ana çalışma</th><th>İK dosyası</th><th>Geçerli olan</th></tr></thead><tbody>${f.cak.map((c) => { const ad = c.id + '|' + c.alan, ana = c.gecerli === 'ana'; return `<tr><td>${esc(c.ad)}</td><td>${esc(IK_DERS_AD[c.alan] || (S.params.gorevDisi.find((g) => 'gorevSaat.' + g.id === c.alan) || {}).ad || 'ders dışı görev')}</td>${cift(c.ana, c.ik, c.alan).map((x) => `<td class="n">${x}</td>`).join('')}<td><label><input type="radio" name="ikc|${esc(ad)}" data-ikc="${esc(ad)}" value="ik"${ana ? '' : ' checked'}> İK dosyası</label> <label><input type="radio" name="ikc|${esc(ad)}" data-ikc="${esc(ad)}" value="ana"${ana ? ' checked' : ''}> Ana çalışma</label></td></tr>`; }).join('')}</tbody></table></div>` : '';
  const adEs = f.adEs.length ? `<h3>Ana çalışmada aynı adlı kişi (${f.adEs.length})</h3><div class="msg w">⚠ Ana çalışmada aynı adlı kişi var; aynı kişiyse “Aynı kişi” seçin.</div>
<div class="tw"><table id="ikAdEs"><thead><tr><th>Kişi</th><th>Seçim</th></tr></thead><tbody>${f.adEs.map((a) => { const ad = 'ad|' + a.id; return `<tr><td>${esc(a.ad)}</td><td><label><input type="radio" name="ikc|${esc(ad)}" data-ikc="${esc(ad)}" value="ayni"${a.ayni ? ' checked' : ''}> Aynı kişi (İK’nın doldurduğu kutular ana satıra yazılsın)</label> <label><input type="radio" name="ikc|${esc(ad)}" data-ikc="${esc(ad)}" value="ayri"${a.ayni ? '' : ' checked'}> Ayrı kişi</label></td></tr>`; }).join('')}</tbody></table></div>` : '';
  return b.html = `<div class="card noprint" id="ikIceriKart"><h2>Personeli içeri al – özet</h2>
${b.yenilendi ? `<div class="msg w" id="ikYenilendi">Çalışma, dosya alındıktan sonra değişti; kart yenilendi.${f.bos ? '' : ' Yeniden bakıp “Onayla ve personeli al” düğmesine basın.'}</div>` : ''}
<p class="sub">Dosya: ${esc(b.o.okul || '(kurum adı yok)')} · ${donemYaz(E.N(b.o.butceYili))}. Yalnız personel listesi değişir; öğrenci, ücret, ${f.ek ? 'işletme gideri' : 'gider'} ve norm kadro değişmez.</p>
${b.uy.map((u) => `<div class="msg w">${esc(u)}</div>`).join('')}
${f.bos && !f.silinen.length ? `<div class="msg i">${f.cak.length ? 'Uygulanacak değişiklik yok; ders saati çakışmasında ana çalışmadaki değer kalır.' : f.oranlar.length || f.bosalan.length || f.korunan ? 'Uygulanacak değişiklik yok.' : 'Dosyadaki personel bu çalışmadakiyle aynı; değişecek bir şey yok.'}</div>` : ''}${satirYok ? '<div class="msg i">Kişi, bilgi ve tutar değişmiyor; dosya yalnız boş kutuların kaydını yeniler' + (f.bosKayit.length ? ` (${esc(f.bosKayit.join('; '))})` : '') + '.</div>' : ''}
<div class="grid2"><div><h3>Eklenen kişiler (${f.ekl.length})</h3>${li(f.ekl, (a) => `<li>${esc(a)}</li>`)}${f.silinen.length ? `<div id="ikSilinen"><b>Ana çalışmada silinmişti (${f.silinen.length}):</b><ul class="eksik">${f.silinen.map((a) => { const ad = esc('sil|' + a.id); return `<li>${esc(a.ad)} <label><input type="radio" name="ikc|${ad}" data-ikc="${ad}" value="ekleme"${a.ekle ? '' : ' checked'}> Ekleme</label> <label><input type="radio" name="ikc|${ad}" data-ikc="${ad}" value="ekle"${a.ekle ? ' checked' : ''}> Yeniden ekle</label></li>`; }).join('')}</ul></div>` : ''}</div><div><h3>Çıkan kişiler (${f.cik.length})</h3>${li(f.cik, (a) => `<li>${esc(a)}</li>`)}</div></div>
<div class="grid2"><div><h3>Maaşı değişenler (${f.maas.length})</h3>${li(f.maas, (m) => `<li>${esc(m[0])}: ${m[1] === m[2] ? 'mevcut net aynı; saat ücreti ya da elle yazılan net değişiyor' : `mevcut net ${cift(m[1], m[2], 'mevcutNet').join(' → ')} TL`}</li>`)}</div><div><h3>Adı düzeltilen (aynı kişi) (${f.adDuz.length})</h3>${li(f.adDuz, (m) => (ikBosluksuz(m[0]) === ikBosluksuz(m[1]) ? `<li>${esc(ikBosluksuz(m[1]))} – ad soyad: boşluk farkı</li>` : `<li>${esc(m[0])} → ${esc(m[1])}</li>`))}</div></div>
${f.degisen.length ? `<div class="msg i" id="ikDegisenAlan">İK’nın değiştirdiği öbür bilgiler (${f.degisen.length}):${ikEzilenListe(f.degisen)}</div>` : ''}${f.korunan ? `<p class="sub" id="ikKorunan">Dosya oluşturulduktan sonra ana çalışmada değişen, İK’nın dokunmadığı ${f.korunan} değer ana çalışmadaki hâliyle kalır.</p>` : ''}${f.bosalan.length ? `<div class="msg w" id="ikBosalan">İK’nın boş bıraktığı ${f.bosalan.length} kutuda ana çalışmadaki değer kalır (kaldırmak isterseniz ana çalışmada siz silin):<ul>${f.bosalan.map((x) => `<li>${esc(x[0])} – ${esc(x[1])}: İK dosyasında boş bırakılmış, <b>${esc(x[2])}</b> korundu</li>`).join('')}</ul></div>` : ''}${ikOranHtml(f.oranlar)}${f.ezilen.length ? `<div class="msg w" id="ikEzilecek">⚠ İki tarafta da değişmiş ${f.ezilen.length} değerde İK’nınki yazılacak (ana çalışma → İK):${ikEzilenListe(f.ezilenKart)}</div>` : ''}${adEs}${cak}
<p id="ikIceriToplam"><b>Personel maliyeti (yıllık${f.ek ? '; atölye / kulüp ek dersi hariç' : ''}):</b> ${F(f.y0, 'int')} → ${F(f.y1, 'int')} TL${f.ek && Math.abs(fark) < 0.5 ? '' : `; fark <b>${fark >= 0 ? '+' : '−'}${F(Math.abs(fark), 'int')} TL</b>`}.${Math.abs(fark) < 0.5 && f.dagilim.some((v) => Math.abs(v) >= 0.5) ? ` <b id="ikDagilim">${f.ek ? 'Bu tutar' : 'Toplam'} değişmiyor; kademelere dağılım değişiyor</b> (${f.dagilim.map((v, k) => [v, ['Anaokulu', 'İlkokul', 'Ortaokul'][k]]).filter(([v]) => Math.abs(v) >= 0.5).map(([v, ad]) => `${ad} ${v > 0 ? '+' : '−'}${F(Math.abs(v), 'int')} TL`).join(', ')}).` : ''}</p>${f.ek ? `<p id="ikEkDers"><b>Ek ders gideri:</b> ${f.ek.yaz}.</p><p id="ikToplamGider"><b>Toplam gider (yıllık):</b> ${F(f.ek.g0, 'int')} → ${F(f.ek.g1, 'int')} TL${Math.abs(f.ek.g1 - f.ek.g0) < 0.5 ? '; değişmiyor' : `; fark <b>${f.ek.g1 > f.ek.g0 ? '+' : '−'}${F(Math.abs(f.ek.g1 - f.ek.g0), 'int')} TL</b>`}.</p>` : ''}${ikFiyatHtml(f.fiyat)}
<div class="row"><button class="btn pri" data-act="ik-uygula"${f.bos ? ' disabled' : ''}>Onayla ve personeli al</button><button class="btn" data-act="ik-vazgec">Vazgeç</button></div></div>`;
}
document.addEventListener('change', (e) => {
  const el = e.target;
  if (el && el.dataset && el.dataset.ikc !== undefined && IK_BEKLEYEN) {
    IK_BEKLEYEN.secim[el.dataset.ikc] = el.value; ikYenile(IK_BEKLEYEN); ikKartCiz();
    return;
  }
  if (!el || el.id !== 'ikDosya') return;
  const fl = el.files && el.files[0]; if (!fl) return;
  const r = new FileReader(); r.onload = () => ikIceriMetin(String(r.result)); r.readAsText(fl);
});
async function ikIceriMetin(metin) {
  let o; try { o = JSON.parse(metin); } catch (x) { alert('Personel dosyası okunamadı (JSON değil). Açık çalışmanız değişmedi.'); return null; }
  if (!o || o.tur !== IK_AKTARIM_TUR || !o.kap) { alert('Bu dosya İK personel dosyası değil (“Değişiklikleri kaydet” ile alınan dosya beklenir). Açık çalışmanız değişmedi.'); return null; }
  if (!ikCryptoVar()) { alert('Bu tarayıcı şifreli dosyayı açamıyor (Web Crypto yok).'); return null; }
  let veri = null;
  const p = await ikParolaSor({ baslik: 'Personeli içeri al – parola', dugme: 'Aç',
    aciklama: `${esc(o.okul || '(kurum adı yok)')} · ${donemYaz(E.N(o.butceYili))}. Dosya, İK dosyasını oluştururken verdiğiniz parolayla şifrelidir.`,
    dogrula: async (q) => { try { veri = await ikCoz(o.kap, q); } catch (x) { return IK_YANLIS; } return veri && Array.isArray(veri.personel) ? null : IK_YANLIS; } });
  if (!p || !veri) return null;
  ikIceriHazirla(o, veri);
  return true;
}
ACT['ik-iceri'] = () => { const f = $('#ikDosya'); if (!f) return; f.value = ''; f.click(); };
ACT['ik-vazgec'] = () => { IK_BEKLEYEN = null; persYenidenCiz(); };
ACT['ik-uygula'] = () => {
  const b = IK_BEKLEYEN; if (!b || b.f.bos) return;
  const h = b.html; ikYenile(b);
  if (ikBekleyenHtml() !== h) { b.yenilendi = true; ikKartCiz(); const k = $('#ikIceriKart'); if (k && k.scrollIntoView) k.scrollIntoView({ block: 'start' }); return; }          // görülmeyen değişiklik uygulanmaz
  const f = b.f, fark = f.y1 - f.y0;
  IK_GERI = { s: clone(S), ozet: `${f.ekl.length} kişi eklendi, ${f.cik.length} kişi çıktı, ${f.maas.length} kişinin maaşı değişti, ${f.adDuz.length} ad düzeltildi${f.degisen.length ? `, ${new Set(f.degisen.map((x) => x[0])).size} kişinin başka bilgisi değişti` : ''}${f.adEs.some((x) => x.ayni) ? `, ${f.adEs.filter((x) => x.ayni).length} aynı adlı kişinin değerleri ana satıra yazıldı` : ''}${f.cak.length ? `, ${f.cak.length} ders saati çakışması seçiminize göre` : ''}; personel maliyeti ${f.ek && Math.abs(fark) < 0.5 ? 'aynı' : `${fark >= 0 ? '+' : '−'}${F(Math.abs(fark), 'int')} TL`}${f.ek ? `; ek ders gideri: ${f.ek.yaz}; toplam gider ${F(f.ek.g0, 'int')} → ${F(f.ek.g1, 'int')} TL` : ''}.` };
  IK_BEKLEYEN = null; S = f.yeni; GST_GERI = null; if (f.ezilen.length) { S.ui = S.ui || {}; S.ui.ikEzilen = (Array.isArray(S.ui.ikEzilen) ? S.ui.ikEzilen : []).concat(f.ezilen); } buildAll(); touch(); go('personel');
};
ACT['ik-ezilen-tamam'] = () => { if (S.ui) delete S.ui.ikEzilen; touch(); persYenidenCiz(); };
ACT['ik-geri'] = () => {
  if (!IK_GERI || !confirm('İK dosyasını almadan önceki personel listesine dönülsün mü? Aldıktan sonra yaptığınız değişiklikler de geri alınır.')) return;
  S = IK_GERI.s; IK_GERI = null; buildAll(); touch(); go('personel');
};
function ikPersKartHtml() {        // Personel sayfasının başı
  if (IK_KIP) {
    return `<div class="msg w" id="ikCalismaMsg"><b>İK personel düzenleme dosyası</b> – ${esc((IK_BILGI && IK_BILGI.okul) || '(kurum adı yok)')} · ${donemYaz(E.N(S.meta.butceYili))}. Bu dosyada yalnız Personel sayfası düzenlenir. Düzeltmeler bu tarayıcıda parolayla şifreli saklanır; bitince <b>Değişiklikleri kaydet</b> ile dosyayı alıp ana çalışmayı yürütene gönderin (aynı parolayla şifrelidir). ${IK_KURTARMA}</div>
<div class="card noprint" id="ikOzet"><h2>Personel maliyeti ve maaş artışı (salt okunur)</h2>
<p>Yıllık personel maliyeti: <b>${outc('personelToplam.Y')}</b> TL · ${outc('personelToplam.kisi')} kişi</p>
<p class="sub">Plandaki maaş artışı (mevcut → ${YIL(0)} net maaş): ${S.params.sinif.map((s, i) => `${esc(s.ad)} <b>${outc(`derived.artisOran1.${i}`, 'pct')}</b>`).join(' · ')}. Oranlar ana çalışmada belirlenir; burada değiştirilmez.</p>
<div class="row"><button class="btn pri" data-act="ik-kaydet">Değişiklikleri kaydet</button></div></div>`;
  }
  const geri = IK_GERI ? `<div class="msg i" id="ikGeriMsg"><b>Personel İK dosyasından alındı.</b> ${esc(IK_GERI.ozet)} <button class="btn sm noprint" data-act="ik-geri">Geri al (önceki personel listesine dön)</button></div>` : '';
  return `<div class="card noprint" id="ikKart"><h2>İK ile personel çalışması</h2>
<p class="sub">Personel listesini parolalı bir dosyayla İK'ya gönderip düzeltilmiş hâlini geri alırsınız.</p><details class="ayr"><summary>Ayrıntılar</summary><ul><li><b>İK için düzenleme dosyası oluştur:</b> tek başına açılan bir dosyadır; çift tıklanınca parola sorulur, doğru parolayla yalnız Personel sayfası açılır (bütün personel sütunları düzenlenir; personel maliyeti toplamı ve maaş artışı salt okunur). Ücret, fiyat, indirim, kayıt dönemi, gider ve nakit bilgisi dosyaya girmez; öğrenciden yalnız sınıf başına öğrenci, şube, kız öğrenci ve kız şube sayısı (norm kadro hesabı için) girer.</li><li><b>Parola:</b> en az 8 karakter; personel verisi parolayla şifrelenir, dosyanın içinde düz metin olarak durmaz. ${IK_KURTARMA} ${IK_UYARI}</li><li>İK “Değişiklikleri kaydet” ile aynı parolayla şifreli bir dosya (JSON) alıp size gönderir.</li><li><b>Personeli içeri al:</b> parola sorulur; önce eklenen / çıkan kişiler, maaşı değişenler, ders saati çakışmaları ve personel maliyetindeki fark gösterilir, onaydan sonra yalnız personel değişir; “Geri al” ile dönülebilir.</li><li>Kişiler kalıcı satır kimliğiyle eşleşir: ad düzeltmesi yeni kişi sayılmaz. İK'dan eklenen bir kişiyle ana çalışmadaki bir kişinin adı birebir aynıysa özette ayrıca sorulur (varsayılan “Aynı kişi”).</li></ul></details>
<div class="row"><button class="btn pri" data-act="ik-olustur">İK için düzenleme dosyası oluştur</button><button class="btn" data-act="ik-iceri">Personeli içeri al</button><input type="file" id="ikDosya" accept=".json,application/json" hidden></div>${geri}</div>${ikEzilenHtml()}${ikBekleyenHtml()}`;
}
