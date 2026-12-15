// Giriş sınıfı ve MEB artış katsayıları kurumlara kapalı (kararlar 09.12.2026): Öğrenci tablolarındaki “Giriş sınıfı” sütunu ve
// Varsayımlar'daki iki MEB katsayısı (giriş 1,5 / diğer 1,05) yalnız bilgi olarak görünür. Giriş sınıfı her kademenin ilk sınıfıdır (Ana Sınıfı,
// 1. ve 5. sınıf). Kayıtlı çalışmadaki farklı değer açılışta kurala çekilir (rakamlar buna göre değişir) ve Başlangıç'ta bildirilir.
// Elle hesap: 3. sınıfa yanlışlıkla giriş = 1 yazılmış çalışmada, 3. sınıfın tavanı ref × (1 + tefe × 1,5) idi; kurala çekilince ref × (1 + tefe × 1,05).
const { JSDOM, VirtualConsole } = require('jsdom');
const fs = require('fs'), path = require('path');
const html = fs.readFileSync(path.join(__dirname, '..', 'web', 'Kayit_Ucreti_Planlama.html'), 'utf8');
const errors = [];
const vc = new VirtualConsole(); vc.on('jsdomError', (e) => errors.push('jsdomError: ' + (e.detail || e.message || e)));
const dom = new JSDOM(html, { runScripts: 'dangerously', pretendToBeVisual: true, url: 'http://localhost/', virtualConsole: vc });
const w = dom.window; w.confirm = () => true; w.alert = () => {};
const ev = (c) => w.eval(c), J = (c) => JSON.parse(w.eval(`JSON.stringify(${c})`));
let fail = 0; const ok = (c, m) => { if (!c) { fail++; console.log('  ✗', m); } else console.log('  ✓', m); };
const q = (s) => w.document.querySelector(s);
setTimeout(() => {
  ok(errors.length === 0, 'açılışta hata yok ' + JSON.stringify(errors.slice(0, 3)));
  ev('ACT.sample()');
  ok(JSON.stringify(J('S.ogr.map((o) => o.giris)')) === JSON.stringify([1, 1, 0, 0, 0, 1, 0, 0, 0]) && ev('S.params.mebGiris') === 1.5 && ev('S.params.mebDevam') === 1.05,
    'örnek veri: giriş sınıfları Ana Sınıfı, 1. ve 5. sınıf; katsayılar 1,5 / 1,05');
  ev(`go('baslangic')`);
  ok(!q('#mebKuralMsg'), 'kurala uyan çalışmada not çıkmaz');

  const s = J('S'); const tefe = s.params.tefeTufe;
  const ref = J('R.motor[3]');
  s.ogr[3].giris = 1; s.params.mebGiris = 1.6; s.params.mebDevam = 1.1;
  const once = J(`E.compute(${JSON.stringify(s)}).motor[3].K`);
  ev(`loadObj(${JSON.stringify(s)})`);
  ok(ev('S.ogr[3].giris') === 0 && ev('S.params.mebGiris') === 1.5 && ev('S.params.mebDevam') === 1.05, 'kayıtlı çalışmadaki 3. sınıf girişi ve katsayılar kurala çekildi');
  ok(ev('R.motor[3].K') === ref.K && once !== ref.K, `3. sınıf tavanı yeniden hesaplandı (${once} → ${ev('R.motor[3].K')})`);
  ev(`go('baslangic')`);
  const m = q('#mebKuralMsg');
  ok(m && m.textContent.indexOf('3. Sınıf') >= 0 && m.textContent.indexOf('1,6 → 1,5') >= 0, 'Başlangıç’ta değişen değerler bildirildi');

  ev(`go('ogrenci')`);
  ok(!q('select[data-path$=".giris"]') && !q('input[data-path$=".giris"]'), 'Öğrenci tablolarında giriş sınıfı seçilemez (yalnız bilgi)');
  ev(`go('varsayim')`);
  ok(!q('[data-path="params.mebGiris"]') && !q('[data-path="params.mebDevam"]') && q('#roMebGiris') && q('#roMebGiris').textContent === '1,5', 'Varsayımlar’da iki katsayı salt okunur görünür');
  ok(q('[data-path="params.mebDiger"]'), 'diğer hizmetler katsayısı değişmedi (açık)');
  ev('ACT.reset()'); ev(`go('baslangic')`);
  ok(!q('#mebKuralMsg'), 'yeni çalışmada not kalmaz');
  ok(errors.length === 0, 'hata yok ' + JSON.stringify(errors.slice(0, 3)));
  console.log(fail ? `\n${fail} test BAŞARISIZ` : '\nGİRİŞ SINIFI TESTLERİ GEÇTİ');
  process.exit(fail ? 1 : 0);
}, 300);
