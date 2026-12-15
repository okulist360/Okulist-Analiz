// Hedef kâr oranı varsayılanları (karar 09.12.2026): yeni çalışmada ve
// örnek veride geçerli; kayıtlı çalışmada kurumun girdiği oran değişmez; alanı olmayan (bozuk / elle hazırlanmış) kayıtta önceki varsayılan
// (%10 / %5 / %0) kalır, rakamlar değişmez.
const { JSDOM, VirtualConsole } = require('jsdom');
const fs = require('fs'), path = require('path');
const html = fs.readFileSync(path.join(__dirname, '..', 'web', 'Kayit_Ucreti_Planlama.html'), 'utf8');
const eski = JSON.parse(fs.readFileSync(path.join(__dirname, 'fixtures', 'eski_durum.json'), 'utf8')).state;
const errors = [];
const vc = new VirtualConsole(); vc.on('jsdomError', (e) => errors.push('jsdomError: ' + (e.detail || e.message || e)));
const dom = new JSDOM(html, { runScripts: 'dangerously', pretendToBeVisual: true, url: 'http://localhost/', virtualConsole: vc });
const w = dom.window; w.confirm = () => true; w.alert = () => {};
const ev = (c) => w.eval(c), J = (c) => JSON.parse(w.eval(`JSON.stringify(${c})`));
let fail = 0; const ok = (c, m) => { if (!c) { fail++; console.log('  ✗', m); } else console.log('  ✓', m); };
const M = () => J('[S.params.hedefMarj, S.params.yemekMarj, S.params.kitapMarj]').join('/');
setTimeout(() => {
  ev('ACT.reset()');
  ok(M() === '0.2/0.2/0.5', `yeni çalışma: eğitim ve takviye %20, yemek %20, kitap-kırtasiye %50 (${M()})`);
  ev('ACT.sample()');
  ok(M() === '0.2/0.2/0.5', `örnek veri: aynı oranlar (${M()})`);
  const s = JSON.parse(JSON.stringify(eski)); s.params.hedefMarj = 0.12; s.params.yemekMarj = 0.07; s.params.kitapMarj = 0.03;
  ev(`loadObj(${JSON.stringify(s)})`);
  ok(M() === '0.12/0.07/0.03', 'kayıtlı çalışmada kurumun oranları değişmedi');
  const s2 = JSON.parse(JSON.stringify(eski)); delete s2.params.hedefMarj; delete s2.params.yemekMarj; delete s2.params.kitapMarj;
  ev(`loadObj(${JSON.stringify(s2)})`);
  ok(M() === '0.1/0.05/0', `alanı olmayan kayıtta önceki varsayılan kaldı (${M()})`);
  ok(errors.length === 0, 'hata yok ' + JSON.stringify(errors.slice(0, 3)));
  console.log(fail ? `\n${fail} test BAŞARISIZ` : '\nKÂR ORANI TESTLERİ GEÇTİ');
  process.exit(fail ? 1 : 0);
}, 300);
