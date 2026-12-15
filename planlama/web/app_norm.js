// ================================================================ Norm Kadro: İngilizce iki ayrı satır
// karar 11.12.2026 – seçimi “İki ayrı satır”: “İngilizce – Türk öğretmen” ve “İngilizce – Native
// öğretmen” ayrı girilir, altında salt okunur “İngilizce toplam (bilgi)”. VERİ YAPISI DEĞİŞMEZ: ders planındaki İngilizce saati (yeşil hücre
// S.norm.plan.duz[j][6], gri hücre S.norm.plan.ozel[j][6]) toplamdır, Native S.norm.native.saat[j]; Türk öğretmen = toplam − Native. Böylece
// hesap motoru, ders planı sınırları (Anasınıfı–4 plan seçimi, 5. sınıf aralığı, 40 saat) ve kayıtlı çalışmalar birebir aynı kalır.
// Kural: Türk hücresine yazılan saat korunur – Native değişince toplam = Türk + Native yazılır. Türk hücresi boşsa toplam belgedeki
// saattir ve Türk = belgedeki − Native (silik sayı).
let ING_MSG = false;
const ingSayi = (v) => v !== null && v !== undefined && v !== '' && isFinite(Number(v));
const ingToplamYol = (j) => ((PLAN_LIB_DATA.sinir && PLAN_LIB_DATA.sinir[String(j)]) || []).some((x) => x[0] === 6) ? `norm.plan.duz.${j}.6` : `norm.plan.ozel.${j}.6`;
function ingNative(j) { const v = S.norm.native && S.norm.native.saat ? E.N(S.norm.native.saat[j]) : 0; return v > 0 ? v : 0; }
function ingTurkDeger(j) {        // Türk öğretmen saati; toplam yazılmamışsa null (belgedeki saat)
  const t = gp(S, ingToplamYol(j));
  if (!ingSayi(t)) return null;
  return fix(Number(t) - Math.min(ingNative(j), Number(t)), 8);
}
function ingTurkInp(j) {
  return `<input class="in turkin" data-turk="${j}" data-t="num" data-g="pd" data-r="6" data-c="${j}" data-phf="norm.cizelge.6.saat.${j}" inputmode="decimal" autocomplete="off" value="${esc(dispBlur(ingTurkDeger(j), 'num'))}">`;
}
// kayıtlı çalışmada Native saati varsa Başlangıç'ta bir kez not (normalize ikiSatir işaretini yazar)
function ingGecisVar(x) {
  const nv = x && x.norm && x.norm.native;
  return !!(nv && !nv.ikiSatir && Array.isArray(nv.saat) && nv.saat.some((v) => E.N(v) > 0));
}
function ingMsgHtml() {
  return ING_MSG ? '<div class="msg i" id="ingMsg"><b>İngilizce artık iki ayrı satırda.</b> Norm Kadro’daki ders planında “İngilizce – Türk öğretmen” ve “İngilizce – Native öğretmen” saatleri ayrı yazılır; altındaki “İngilizce toplam” ikisinin toplamıdır (bilgi). Bu çalışmadaki saatler taşındı: Türk öğretmen saati = İngilizce toplamı − Native saati. Ders planı, norm kadro ve maliyet değişmedi.</div>' : '';
}
function ingRender() {
  const okR = R.plan && R.norm && R.norm.cizelge;
  $$('input.turkin').forEach((el) => {
    const j = Number(el.dataset.turk);
    if (el !== document.activeElement && !el.classList.contains('bad')) { const v = dispBlur(ingTurkDeger(j), 'num'); if (el.value !== v) el.value = v; }
    const f = okR && R.plan.fark[j] ? R.plan.fark[j].find((x) => x.r === 6) : null;
    el.classList.toggle('ortakFark', !!f);
    if (!el.classList.contains('bad')) el.title = f ? `İngilizce toplamı ${F(f.deger, 'd1').replace(/,0$/, '')} saat; belgedeki ortak saat: ${f.belge} – Eğitim Birimi ortak saatlerinden farklı` : 'Türk öğretmenin saati; İngilizce toplamı = Türk + Native';
  });
  const m = $('[data-ingtopm]');
  if (m && okR) m.textContent = fmt(R.norm.cizelge[6].M + E.N(R.norm.nativeM), 'int');
}
// Türk öğretmen hücresi: toplam = Türk + Native olarak ders planına yazılır; boş = belgedeki saat
function ingTurkYaz(el) {        // yazılan Türk saatini ders planına toplam olarak yazar; yazılan yolu döndürür (geçersizse null)
  const j = Number(el.dataset.turk), v = parseNum(el.value, false);
  if (v === undefined || (v !== null && (v < 0 || v > 40))) { el.classList.add('bad'); el.title = 'Geçerli bir saat girin (0–40)'; return null; }
  el.classList.remove('bad');
  const yol = ingToplamYol(j);
  sp(S, yol, v === null ? null : fix(v + ingNative(j), 8));
  return yol;
}
document.addEventListener('input', (e) => {
  const el = e.target; if (!el || !el.dataset || el.dataset.turk === undefined) return;
  if (ingTurkYaz(el)) touch();
});
// Native değişince Türk öğretmenin yazılmış saati korunur (yakalama evresi: genel işleyici Native'i yazmadan önce çalışır)
document.addEventListener('input', (e) => {
  const el = e.target, m = el && el.dataset && el.dataset.path && el.dataset.path.match(/^norm\.native\.saat\.(\d+)$/);
  if (!m) return;
  const j = Number(m[1]), turk = ingTurkDeger(j);
  if (turk === null) return;
  const yeni = parseNum(el.value, false);
  if (yeni === undefined) return;
  sp(S, ingToplamYol(j), fix(turk + Math.max(0, yeni === null ? 0 : yeni), 8));
}, true);
document.addEventListener('focusin', (e) => {
  const el = e.target; if (!el || !el.dataset || el.dataset.turk === undefined) return;
  el.value = dispIn(ingTurkDeger(Number(el.dataset.turk)), 'num'); setTimeout(() => { try { el.select(); } catch (x) { /* yok */ } }, 0);
});
document.addEventListener('focusout', (e) => {
  const el = e.target; if (!el || !el.dataset || el.dataset.turk === undefined || el.classList.contains('bad')) return;
  el.value = dispBlur(ingTurkDeger(Number(el.dataset.turk)), 'num');
});

// ================================================================ Norm Kadro: dışarı al / içeri al (eğitim birimiyle çalışma)
// Norm kadroyu eğitim birimiyle dosya üzerinden paylaşma (karar 11.12.2026): dışarı al / içeri al – seçimi
// “Planlama dosyası”. Dosya (JSON) yalnız: ders planı (S.norm.plan), okutan atamaları ve yedek satırlar (S.norm.cizelge), İngilizce Native
// saatleri (S.norm.native), görev tanımları (ad, grup, yöntem, ölçüt, dağıtım, ücret kalemi, kapatma) ve hesap için öğrenci / şube sayıları
// (bilgi). PERSONEL ADI, ÜCRET, BİRİM MALİYET YOK. Eğitim birimi dosyayı boş bir planlama dosyasında içeri alır (“norm kadro çalışması”),
// aynı ekranlarda çalışır ve dışarı alıp geri gönderir. Ana çalışmaya alınınca yalnız bu norm alanları değişir (öğrenci, personel, ücret
// değişmez; birim maliyet görev adıyla korunur); önce “ne değişecek” özeti + onay, sonra “Geri al”. Bozuk dosya hiçbir şeyi yazmaz.
const NK_TUR = 'norm_kadro_calismasi', NK_SURUM = 1;
const NK_GOREV_ALAN = ['ad', 'grup', 'yontem', 'olcut', 'dagitim', 'kalem', 'kapatma'];
const NK_OKUTAN = ['okutan1', 'okutan2', 'okutan3', 'okutan3E'];
let NORM_GERI = null;
const nkCalisma = () => (S && S.ui && S.ui.normCalisma && typeof S.ui.normCalisma === 'object' ? S.ui.normCalisma : null);
const nkOkul = () => (nkCalisma() ? nkCalisma().okul : S.meta.okul) || '';
function normDisariVeri() {
  return {
    tur: NK_TUR, surum: NK_SURUM, okul: nkOkul(), butceYili: E.N(S.meta.butceYili), tarih: new Date().toISOString(),
    aciklama: 'Kayıt Ücreti Planlama – norm kadro çalışması: ders planı, okutan atamaları ve görev tanımları. Personel adı, ücret ve birim maliyet içermez.',
    plan: clone(S.norm.plan),
    cizelge: S.norm.cizelge.map((c) => ({ ders: c.ders === undefined ? null : c.ders, okutan1: c.okutan1 || null, okutan2: c.okutan2 || null, okutan3: c.okutan3 || null, okutan3E: c.okutan3E || null, saat: (c.saat || []).slice(0, 9) })),
    native: { okutan1: S.norm.native.okutan1 || null, okutan2: S.norm.native.okutan2 || null, okutan3: S.norm.native.okutan3 || null, okutan3E: S.norm.native.okutan3E || null, saat: S.norm.native.saat.slice(0, 9) },
    gorevler: S.norm.gorevler.map((g) => { const x = {}; NK_GOREV_ALAN.forEach((k) => { x[k] = g[k] === undefined ? null : g[k]; }); return x; }),
    cinsiyetAyri: E.N(S.params.cinsiyetAyri) === 1 ? 1 : 0,
    ogr: S.ogr.map((o, j) => ({ ad: o.ad, kademe: o.kademe, ogrenci: R.og[j].R, sube: R.og[j].sube, kiz: E.blank(o.kiz) ? null : E.N(o.kiz), kizSube: E.blank(o.kizSube) ? null : E.N(o.kizSube) })),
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
    if (c.saat !== undefined && (!Array.isArray(c.saat) || c.saat.length > 9 || !c.saat.every((v) => v === null || (sayiMi(v) && v >= 0 && v <= 40)))) H('Ders saatlerinde geçersiz bilgi var.');
  });
  const n = o.native;
  if (!duzNesne(n) || !Array.isArray(n.saat) || n.saat.length !== 9 || !n.saat.every((v) => v === null || (sayiMi(v) && v >= 0 && v <= 40)) || !NK_OKUTAN.every((k) => n[k] === undefined || metinMi(n[k]))) H('İngilizce Native saatleri okunamadı.');
  const GR = ['Eğitim', 'İdari', 'Destek'], YO = ['Ders saati', 'Şube', 'Öğrenci', 'Sabit'], DG = E.DAG_LIST.concat(['Branş saatleri', 'Ortaokul erkek', 'Ortaokul erkek dışı']), KL = ['Eğitim', 'Takviye Ders', 'Yemek', 'Kitap-Kırtasiye'], KP = ['Yeni kadro', 'Ek ders'];
  if (!Array.isArray(o.gorevler) || !o.gorevler.length || o.gorevler.length > 200) H('Görev tanımları okunamadı.');
  o.gorevler.forEach((g, i) => {
    const yer = `Görev tablosu ${i + 1}. satır`;
    if (!duzNesne(g) || !metinMi(g.ad === undefined ? null : g.ad)) H(`${yer}: görev adı okunamadı.`);
    const sec = (k, l) => { if (g[k] !== undefined && g[k] !== null && l.indexOf(g[k]) < 0) H(`${yer}: “${String(g[k])}” tanınmadı.`); };
    sec('grup', GR); sec('yontem', YO); sec('dagitim', DG); sec('kalem', KL); sec('kapatma', KP);
    if (!(g.olcut === undefined || g.olcut === null || (sayiMi(g.olcut) && g.olcut >= 0 && g.olcut <= 100000))) H(`${yer}: ölçüt geçersiz.`);
  });
  if (!Array.isArray(o.ogr) || o.ogr.length !== 9 || !o.ogr.every((x) => duzNesne(x) && sayiMi(x.ogrenci) && x.ogrenci >= 0 && sayiMi(x.sube) && x.sube >= 0)) H('Öğrenci ve şube sayıları okunamadı.');
  return o;
}
// dosyanın norm alanlarını s'ye yazar (s bir kopyadır)
function normDosyaYaz(s, o) {
  const NC = PLAN_LIB_DATA.courses.length, birim = {};
  s.norm.gorevler.forEach((g) => { if (!E.blank(g.ad) && birim[g.ad] === undefined) birim[g.ad] = g.birim === undefined ? null : g.birim; });
  s.norm.plan = { secim: o.plan.secim.slice(), okul: o.plan.okul.slice(), duz: clone(o.plan.duz || []), ozel: clone(o.plan.ozel || []) };
  const bos = () => ({ ad: null, grup: null, yontem: null, olcut: null, dagitim: null, kalem: null, birim: null, kapatma: null });
  const g = o.gorevler.map((x) => { const y = bos(); NK_GOREV_ALAN.forEach((k) => { if (x[k] !== undefined) y[k] = x[k]; }); y.birim = (!E.blank(y.ad) && birim[y.ad] !== undefined) ? birim[y.ad] : null; return y; });
  while (g.length < s.norm.gorevler.length) g.push(bos());
  s.norm.gorevler = g;
  s.norm.cizelge = o.cizelge.map((c, i) => {
    const e = s.norm.cizelge[i] || { ders: null, saat: [0, 0, 0, 0, 0, 0, 0, 0, 0] }, y = clone(e);
    NK_OKUTAN.forEach((k) => { y[k] = c[k] === undefined ? null : c[k]; });
    if (i >= NC) { y.ders = c.ders === undefined ? null : c.ders; y.saat = [0, 1, 2, 3, 4, 5, 6, 7, 8].map((j) => (Array.isArray(c.saat) && c.saat[j] !== undefined ? c.saat[j] : null)); }
    return y;
  });
  s.norm.native = { okutan1: o.native.okutan1 || null, okutan2: o.native.okutan2 || null, okutan3: o.native.okutan3 || null, okutan3E: o.native.okutan3E || null, saat: o.native.saat.map((v) => (v === null ? 0 : v)), ikiSatir: 1 };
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
  if (degisen.length) sat.push(`• Tanımı değişen görev (grup, yöntem, ölçüt, dağıtım, kalem ya da kapatma): ${kisa(degisen, 6)}`);
  const sira = (l) => JSON.stringify(l);
  if (!eklenen.length && !cikan.length && !degisen.length && sira(adlar0) !== sira(adlar1)) sat.push('• Görev tablosunun satır sırası değişir');
  const kul = [...new Set(s1.personel.filter((p) => !E.blank(p.ad) && !E.blank(p.gorev) && adlar1.indexOf(p.gorev) < 0).map((p) => p.gorev))];
  const sonuc = `Norm kişi ${F(r0.norm.top.H, 'd2')} → ${F(r1.norm.top.H, 'd2')}; açık maliyeti ${F(r0.norm.top.P, 'int')} → ${F(r1.norm.top.P, 'int')} TL.`;
  return { sat, kul, sonuc, bos: !sat.length };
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
  const ust = c ? `<div class="msg w" id="nkCalismaMsg"><b>Norm kadro çalışması</b> – ${esc(c.okul || '(kurum adı yok)')} · ${donemYaz(E.N(c.butceYili))}. Bu dosya eğitim biriminin norm kadro çalışmasıdır: ders planı, okutan atamaları ve görev tanımları burada düzenlenir. Öğrenci ve şube sayıları ana çalışmadan geldi (değiştirilmez); personel, ücret ve maliyet bilgisi yoktur. Bitince “Norm kadroyu dışarı al” ile dosyayı geri gönderin.</div>` : '';
  const geri = NORM_GERI ? `<div class="msg i" id="nkGeriMsg"><b>Norm kadro dosyadan alındı.</b> ${esc(NORM_GERI.ozet)}${NORM_GERI.kul.length ? ` <b>⚠ Personelde yeni tabloda olmayan görev: ${esc(NORM_GERI.kul.join(', '))}.</b>` : ''} <button class="btn sm noprint" data-act="nk-geri">Geri al (önceki norm kadroya dön)</button></div>` : '';
  return `${ust}<div class="card noprint" id="nkAktar"><h2>Eğitim birimiyle norm kadro çalışması</h2>
<p class="sub">Norm kadroyu bir dosyayla eğitim birimine gönderip geri alırsınız. <b>Personel adı, ücret ve birim maliyet dosyaya girmez.</b></p><details class="ayr"><summary>Ayrıntılar</summary><ul><li><b>Norm kadroyu dışarı al:</b> ders planı, okutan atamaları, İngilizce saatleri ve görev tanımları (ölçüt, dağıtım, ücret kalemi) bir dosyaya (JSON) yazılır.</li><li>Öğrenci ve şube sayıları hesap için bilgi olarak eklenir.</li><li>Eğitim birimi dosyayı <i>boş</i> bir planlama dosyasında “Norm kadroyu içeri al” ile açar, aynı ekranlarda çalışır ve dışarı alıp geri gönderir.</li><li><b>Norm kadroyu içeri al:</b> ana çalışmada yalnız norm kadro değişir (ders planı, okutanlar, Native saatleri, görev tanımları).</li><li>Önce ne değişeceği gösterilir; onaydan sonra “Geri al” ile dönülebilir.</li></ul></details>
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
// norm kadro çalışmasında öğrenci ve şube sayıları ana çalışmadan gelir: Öğrenci sayfası salt okunur
const NK_OGR_RENDER = RENDER.ogrenci;
RENDER.ogrenci = function () {
  if (NK_OGR_RENDER) NK_OGR_RENDER();
  const c = !!nkCalisma(), v = $('#v-ogrenci'); if (!v) return;
  $$('input.in, select.in, button[data-act^="ogr-"]', v).forEach((el) => { if (el.disabled !== c) { el.disabled = c; el.title = c ? 'Norm kadro çalışması: öğrenci ve şube sayıları ana çalışmadan gelir' : ''; } });
  let m = $('#nkOgrMsg'); if (c && !m) { m = document.createElement('div'); m.id = 'nkOgrMsg'; m.className = 'msg w'; m.textContent = 'Norm kadro çalışması: öğrenci ve şube sayıları ana çalışmadan geldi; burada değiştirilmez.'; v.insertBefore(m, v.firstChild); }
  if (!c && m) m.remove();
};

// ================================================================ Açıklamalar: kısa özet + açılır “Ayrıntılar” (karar 11.12.2026
// seçimi “Kısa özet + açılır ayrıntı”). Yazdırırken kapalı ayrıntılar açık basılır, sonra eski hâline döner.
window.addEventListener('beforeprint', () => { $$('details.ayr').forEach((d) => { if (!d.open) { d.open = true; d.dataset.yazdir = '1'; } }); });
window.addEventListener('afterprint', () => { $$('details.ayr[data-yazdir]').forEach((d) => { d.open = false; d.removeAttribute('data-yazdir'); }); });
