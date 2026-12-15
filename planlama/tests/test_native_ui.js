// Norm Kadro › Ders planı: İngilizce ve İngilizce (Native) (istek 09.12.2026).
// Kararlar: Native girilir, kalan İngilizce; yeni çalışmada her sınıfta 2 saat; kayıtlı çalışma 0 ile açılır.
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
const NATIVE = 'İngilizce Öğretmeni Native';
setTimeout(() => {
  // 1) yeni çalışma: her sınıfta 2 saat Native, okutan Native görevi
  ev(`loadObj(clone(DEFAULTS)); go('norm');`);
  ok(JSON.stringify(J('S.norm.native.saat')) === JSON.stringify([2, 2, 2, 2, 2, 2, 2, 2, 2]) && ev('S.norm.native.okutan2') === NATIVE, 'yeni çalışma: her sınıfta 2 saat Native, okutan “İngilizce Öğretmeni Native”');
  ok(J('R.plan.native').every((x, j) => x === Math.min(2, ev(`R.plan.eff[${j}][6]`))), 'Native = en çok İngilizce saati');
  // 2) örnek veri (alanı olmayan kayıt): 0 saat, hesap Native'siz motorla birebir
  ev(`ACT.sample(); go('norm');`);
  ok(J('S.norm.native.saat').every((x) => x === 0), 'kayıtlı çalışma (Native alanı yok) 0 saatle açılır');
  const sifir = J('{ g: R.norm.rows.map((r) => [r.G, r.H, r.P]), gider: R.ozet.topGider, cz: R.norm.cizelge.slice(0, 22).map((r) => r.saat) }');
  const yok = J(`(function () { const s = clone(S); delete s.norm.native; const r = E.compute(s); return { g: r.norm.rows.map((x) => [x.G, x.H, x.P]), gider: r.ozet.topGider, cz: r.norm.cizelge.map((x) => x.saat), n: r.norm.cizelge.length }; })()`);
  ok(yok.n === 22 && JSON.stringify(yok.g) === JSON.stringify(sifir.g) && yok.gider === sifir.gider && JSON.stringify(yok.cz) === JSON.stringify(sifir.cz), 'Native 0 = alanı hiç olmayan çalışma (norm, çizelge, toplam gider birebir)');
  ok(!!q('tr.natRow') && q('[data-path="norm.native.saat.2"]') && q('[data-okutan="N.okutan2"]'), '“İngilizce – Native öğretmen” satırı: saat ve okutan kutuları');
  ok(!q('.natKalan') && !!q('tr.ingTurk [data-turk="2"]') && !!q('tr.ingTop'), '“kalan” yazısı yok; Türk öğretmen satırı ve İngilizce toplam satırı var (11.12.2026)');
  // 3) elle örnek: 2. sınıf İngilizce (örnekte 7 saat), Native 2 → İngilizce 5
  const gAd = J('S.norm.gorevler.map((g) => g.ad)'), turk = ev('S.norm.cizelge[6].okutan2');
  const iT = gAd.indexOf(turk), iN = gAd.indexOf(NATIVE);
  ok(iT >= 0 && iN >= 0 && turk !== NATIVE, `iki görev var: “${turk}” ve “${NATIVE}”`);
  const s = q('[data-okutan="N.okutan2"]'); s.value = NATIVE; fire(s, 'change');
  ok(ev('S.norm.native.okutan2') === NATIVE, 'Native okutanı (İlkokul) seçildi');
  const ing2 = ev('R.plan.eff[2][6]'), sube2 = ev('R.og[2].sube'), top2 = ev('R.plan.toplam[2]');
  const oT = J(`R.norm.rows[${iT}]`), oN = J(`R.norm.rows[${iN}]`);
  const el = q('[data-path="norm.native.saat.2"]'); el.value = '2'; fire(el, 'input');
  const nT = J(`R.norm.rows[${iT}]`), nN = J(`R.norm.rows[${iN}]`);
  ok(ing2 === 7 && ev('R.norm.cizelge[6].saat[2]') === 5 && ev('R.norm.cizelge[22].saat[2]') === 2, `2. sınıf İngilizce ${ing2} saat: Native 2 → İngilizce 5`);
  ok(ev('R.plan.toplam[2]') === top2 && ev('R.plan.eff[2][6]') === 7 && J('R.plan.fark[2]').length === 0 && !q('#ortakFarkMsg').textContent.trim(), 'alt toplam ve ders planı değişmez; ortak saat uyarısı çıkmaz (toplam belgedeki gibi)');
  ok(Math.abs((oT.G - nT.G) - 2 * sube2) < 1e-9 && Math.abs((nN.G - oN.G) - 2 * sube2) < 1e-9, `elle: ${turk} haftalık saati ${oT.G} → ${nT.G} (−2 × ${sube2} şube), Native ${oN.G} → ${nN.G} (+2 × ${sube2})`);
  const olN = ev(`E.N(S.norm.gorevler[${iN}].olcut)`), olT = ev(`E.N(S.norm.gorevler[${iT}].olcut)`);
  ok(Math.abs(nN.H - nN.G / olN) < 1e-9 && Math.abs(nT.H - nT.G / olT) < 1e-9, `norm kişi = haftalık saat ÷ ölçüt: Native ${nN.G} ÷ ${olN} = ${nN.H.toFixed(2)}, İngilizce ${nT.G} ÷ ${olT} = ${nT.H.toFixed(2)}`);
  ok(Math.abs(ev('R.norm.nativeM') - 2 * sube2) < 1e-9, 'Native satırının haftalık toplamı = 2 × şube');
  ok(q('[data-turk="2"]').placeholder === '5' && q('[data-p="plan.eff.2.6"]').textContent.trim() === '7', 'Türk öğretmen hücresinde silik 5, İngilizce toplamda 7');
  // 4) Native > İngilizce: hesapta İngilizce saatine indirilir, kutu kırmızı
  const a = q('[data-path="norm.native.saat.0"]'); a.value = '12'; fire(a, 'input');
  ok(ev('R.plan.native[0]') === ev('R.plan.eff[0][6]') && ev('R.norm.cizelge[6].saat[0]') === 0 && a.classList.contains('bad'), 'Anasınıfı Native 12 > İngilizce → hesapta İngilizce saati kadar, kutu kırmızı');
  a.value = ''; fire(a, 'input');
  ok(ev('R.plan.native[0]') === 0 && !a.classList.contains('bad'), 'boşaltınca 0');
  // okutan uyarısı: Native saati olan kademede okutan boşsa
  const s3 = q('[data-okutan="N.okutan3"]'); s3.value = ''; fire(s3, 'change');
  const e5 = q('[data-path="norm.native.saat.6"]'); e5.value = '1'; fire(e5, 'input');
  ev(`go('baslangic')`);
  const bas = q('#v-baslangic').textContent, ix = bas.indexOf('Dersi okutan görev seçilmemiş');
  ok(ix >= 0 && bas.slice(ix, ix + 300).indexOf('İngilizce – Native öğretmen') >= 0, 'okutanı seçilmemiş Native saati Başlangıç’taki eksiklerde');
  ev(`go('norm')`);
  // 5) paylaşım dosyası ve kayıt / geri yükleme
  const sh = ev('normShareHtml(false)');
  ok(sh.indexOf('<td class="l">İngilizce – Native öğretmen</td>') > 0 && sh.indexOf('<td class="l">İngilizce – Türk öğretmen</td>') > 0, 'paylaşım dosyasında İngilizce (Native) satırı');
  const k = J('S');
  ev(`loadObj(${JSON.stringify(k)}); go('norm');`);
  ok(ev('S.norm.native.saat[2]') === 2 && ev('R.norm.cizelge[6].saat[2]') === 5, 'kaydedilen Native saatleri geri yüklenince aynen');
  ok(errors.length === 0, 'hata yok ' + JSON.stringify(errors.slice(0, 3)));
  console.log(fail ? `\n${fail} test BAŞARISIZ` : '\nİNGİLİZCE (NATIVE) TESTLERİ GEÇTİ');
  process.exit(fail ? 1 : 0);
}, 300);
