// Norm Kadro › Ders planı: İngilizce iki ayrı satır (karar 11.12.2026 – seçimi “İki ayrı satır”).
// “İngilizce – Türk öğretmen” ve “İngilizce – Native öğretmen” ayrı girilir; altında salt okunur “İngilizce toplam (bilgi)”. Veri yapısı
// değişmez: ders planındaki İngilizce saati toplamdır (Türk + Native). Ders planı sınırları toplama bakar; hesap eskisiyle birebir.
const { JSDOM, VirtualConsole } = require('jsdom');
const fs = require('fs'), path = require('path');
const html = fs.readFileSync(path.join(__dirname, '..', 'web', 'Kayit_Ucreti_Planlama.html'), 'utf8');
const errors = [];
const vc = new VirtualConsole(); vc.on('jsdomError', (e) => errors.push('jsdomError: ' + (e.detail || e.message || e)));
const dom = new JSDOM(html, { runScripts: 'dangerously', pretendToBeVisual: true, url: 'http://localhost/', virtualConsole: vc });
const w = dom.window; w.confirm = () => true; w.alert = () => {};
const ev = (c) => w.eval(c), J = (c) => JSON.parse(ev(`JSON.stringify(${c})`));
let fail = 0; const ok = (c, m) => { if (!c) { fail++; console.log('  ✗', m); } else console.log('  ✓', m); };
const q = (s) => w.document.querySelector(s);
const fire = (el, t) => el.dispatchEvent(new w.Event(t, { bubbles: true }));
const yaz = (sec, v) => { const el = q(sec); el.value = v; fire(el, 'input'); return el; };
const OZ = 'JSON.stringify({ n: R.norm.rows.map((r) => [r.G, r.H, r.M, r.P]), cz: R.norm.cizelge.map((r) => [r.saat, r.M]), t: R.plan.toplam, d: R.plan.durum, a: R.plan.ad, g: R.ozet.topGider, k: R.ozet.plan })';
setTimeout(() => {
  // 1) örnek veri: Native 0; ekran üç satır (Türk / Native / toplam), “kalan” yazısı yok
  ev(`ACT.sample(); go('norm');`);
  ok(!!q('tr.ingTurk') && !!q('tr.natRow') && !!q('tr.ingTop') && !q('.natKalan'), 'üç satır: İngilizce – Türk öğretmen, İngilizce – Native öğretmen, İngilizce toplam (bilgi); “kalan” yazısı yok');
  ok(q('tr.ingTurk td').textContent === 'İngilizce – Türk öğretmen' && q('tr.natRow td').textContent === 'İngilizce – Native öğretmen', 'satır adları');
  ok(q('[data-turk="2"]').placeholder === '7' && q('[data-turk="2"]').value === '' && q('[data-p="plan.eff.2.6"]').textContent.trim() === '7', '2. sınıf (3 şube): Türk hücresi boş, silik 7 (belgedeki); toplam 7');
  // 2) Native 2 yazılır, Türk boş: toplam belgedeki 7 kalır, Türk = 7 − 2 = 5 (eski davranış birebir)
  yaz('[data-path="norm.native.saat.2"]', '2');
  ok(ev('R.plan.eff[2][6]') === 7 && ev('R.norm.cizelge[6].saat[2]') === 5 && ev('R.norm.cizelge[22].saat[2]') === 2 && q('[data-turk="2"]').placeholder === '5', 'Türk boş + Native 2 → toplam 7, Türk 5 (silik), Native 2');
  // 3) Türk 6 yazılır: toplam = 6 + 2 = 8 (aralık 7–9) → plan “İngilizce 8 · Atölye 1”, alt toplam 40
  yaz('[data-turk="2"]', '6');
  ok(ev('S.norm.plan.duz[2][6]') === 8 && ev('R.plan.eff[2][6]') === 8 && ev('R.plan.ad[2]') === 'İngilizce 8 · Atölye 1' && ev('R.plan.toplam[2]') === 40, 'Türk 6 + Native 2 → ders planı İngilizce 8 (plan “İngilizce 8 · Atölye 1”, toplam 40)');
  ok(ev('R.norm.cizelge[6].saat[2]') === 6 && ev('R.norm.cizelge[6].M') - J('R.norm.cizelge[6].saat').reduce((a, x, j) => a + x * ev(`R.og[${j}].sube`), 0) === 0, 'Türk satırı haftalık toplamı = Σ saat × şube');
  // elle: İngilizce toplam satırı M = Türk M + Native M; 2. sınıfta (6 + 2) × 3 şube
  const topM = ev('R.norm.cizelge[6].M + R.norm.nativeM');
  ok(q('[data-ingtopm]').textContent.trim() === String(topM) && ev('R.norm.nativeM') === 6, `İngilizce toplam haftalık ${topM} = Türk ${ev('R.norm.cizelge[6].M')} + Native 6 (2 × 3 şube)`);
  // 4) Native 2 → 3: yazılmış Türk saati (6) korunur, toplam 9 olur (aralık 7–9 içinde)
  const tEl = yaz('[data-path="norm.native.saat.2"]', '3');
  ok(ev('S.norm.plan.duz[2][6]') === 9 && ev('R.norm.cizelge[6].saat[2]') === 6 && ev('R.norm.cizelge[22].saat[2]') === 3 && q('[data-turk="2"]').value === '6', 'Native 3 → Türk 6 korunur, toplam 9');
  ok(!q('[data-turk="2"]').classList.contains('ortakFark') && J('R.plan.fark[2]').length === 0, 'toplam 9 izinli aralıkta: uyarı yok');
  // 5) Native 4 → toplam 10, aralık dışı (7–9): Türk hücresi açık sarı, Eğitim Birimi uyarısı – sınır toplama bakar
  yaz('[data-path="norm.native.saat.2"]', '4');
  ok(ev('R.plan.eff[2][6]') === 10 && q('[data-turk="2"]').classList.contains('ortakFark') && /İngilizce/.test(q('#ortakFarkMsg').textContent), 'Türk 6 + Native 4 = 10 > 9 → açık sarı ve “ortak saatlerden farklı” uyarısı');
  // 6) Türk boşaltılır: toplam belgedeki 7'ye döner, Türk = 7 − 4 = 3
  yaz('[data-turk="2"]', '');
  ok(ev('S.norm.plan.duz[2][6]') === null && ev('R.plan.eff[2][6]') === 7 && ev('R.norm.cizelge[6].saat[2]') === 3 && q('[data-turk="2"]').placeholder === '3', 'Türk boş → toplam belgedeki 7, Türk 3 (silik)');
  ok(!tEl.classList.contains('bad'), 'Native kutusu geçerli');
  // 7) gri hücre (7. sınıf: İngilizce belgede sabit 7): Türk 6 + Native 2 = 8 → ozel'e yazılır, Eğitim Birimi farkı; Türk 5 → 7 = belge, fark yok
  yaz('[data-path="norm.native.saat.7"]', '2');
  ok(q('[data-turk="7"]').closest('td').classList.contains('gri'), '7. sınıf İngilizce hücresi gri (belgede sabit)');
  yaz('[data-turk="7"]', '6');
  ok(ev('S.norm.plan.ozel[7][6]') === 8 && ev('R.plan.eff[7][6]') === 8 && ev('R.plan.toplam[7]') === 41 && J('R.plan.fark[7]').some((f) => f.r === 6 && f.belge === '7'), 'gri: Türk 6 + Native 2 = 8 → belgedeki 7’den farklı, alt toplam 41');
  yaz('[data-turk="7"]', '5');
  ok(ev('R.plan.eff[7][6]') === 7 && ev('R.plan.toplam[7]') === 40 && J('R.plan.fark[7]').length === 0, 'gri: Türk 5 + Native 2 = 7 → belgedeki gibi, fark yok');
  // 8) yapıştırma: Türk satırına iki sınıf birden (3. ve 4. sınıf; Native 0) → toplam = Türk
  ev(`pasteGrid('pd', 6, 3, '8\\t9')`);
  ok(ev('R.plan.eff[3][6]') === 8 && ev('R.plan.eff[4][6]') === 9 && ev('R.norm.cizelge[6].saat[4]') === 9 && q('[data-turk="4"]').value === '9', 'Türk satırına yapıştırma: 3. sınıf 8, 4. sınıf 9');
  // 9) hesap birebir: ekrandaki sonuç = aynı veriyle motorun sonucu (veri yapısı değişmedi)
  const ui = ev(OZ), mot = ev(`(function () { const R0 = R; R = E.compute(clone(S)); const x = ${OZ}; R = R0; return x; })()`);
  ok(ui === mot, 'ekran = motor (aynı veri, norm / çizelge / plan / özet birebir)');
  // 10) kayıtlı çalışma (Native var, ikiSatir yok): Başlangıç'ta bir kez not; rakamlar aynen
  const eski = J('S'); delete eski.norm.native.ikiSatir; eski.norm.plan.duz[1] = { 6: 9 }; eski.norm.native.saat[1] = 3;
  const once = ev(`(function () { const R0 = R; R = E.compute(kayittanYukle(${JSON.stringify(eski)})); const x = ${OZ}; R = R0; return x; })()`);
  ev(`loadObj(${JSON.stringify(eski)}); go('baslangic');`);
  ok(!!q('#ingMsg') && /Türk öğretmen saati = İngilizce toplamı − Native/.test(q('#ingMsg').textContent), 'kayıtlı çalışma: Başlangıç’ta “İngilizce artık iki ayrı satırda” notu');
  ok(ev(OZ) === once, 'taşınan çalışmada norm, çizelge, plan ve özet birebir aynı');
  ev(`go('norm')`);
  ok(q('[data-turk="1"]').value === '6' && ev('R.norm.cizelge[6].saat[1]') === 6 && ev('R.plan.eff[1][6]') === 9, 'taşıma: 1. sınıf toplam 9, Native 3 → Türk 6');
  const k = J('S');
  ok(k.norm.native.ikiSatir === 1, 'işaret kaydedilir');
  ev(`loadObj(${JSON.stringify(k)}); go('baslangic');`);
  ok(!q('#ingMsg'), 'ikinci açılışta not yok (bir kez)');
  // 11) yeni çalışma (her sınıfta Native 2): not yok, Türk silik = belgedeki − 2
  ev(`loadObj(clone(DEFAULTS)); go('baslangic');`);
  ok(!q('#ingMsg'), 'yeni çalışmada not yok');
  ev(`go('norm')`);
  ok(J('S.norm.plan.duz').every((d) => !d || d[6] === undefined) && [0, 1, 2].every((j) => q(`[data-turk="${j}"]`).placeholder === String(ev(`R.plan.eff[${j}][6]`) - 2)), 'yeni çalışma: Türk silik = belgedeki İngilizce − 2');
  ok(errors.length === 0, 'hata yok ' + JSON.stringify(errors.slice(0, 3)));
  console.log(fail ? `\n${fail} test BAŞARISIZ` : '\nİNGİLİZCE İKİ SATIR TESTLERİ GEÇTİ');
  process.exit(fail ? 1 : 0);
}, 300);
