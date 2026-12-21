//  (planlama): öğrenci için üç olasılık ve başabaş; Eylül kesinleşmesi (faturadaki öğrenci toplamına oranlama);
// plan dosyasına olasılıklar ve kayıt dönemleri
const { JSDOM, VirtualConsole } = require('jsdom');
const fs = require('fs'), path = require('path');
const html = fs.readFileSync(path.join(__dirname, '..', 'web', 'Kayit_Ucreti_Planlama.html'), 'utf8');
let fail = 0; const ok = (c, m) => { if (!c) { fail++; console.log('  ✗', m); } else console.log('  ✓', m); };
const near = (a, b, t) => Math.abs(a - b) <= (t === undefined ? 1 : t);

(async () => {
  const errors = [];
  const vc = new VirtualConsole(); vc.on('jsdomError', (e) => errors.push('jsdomError: ' + (e.detail || e.message || e))); vc.on('error', (e) => errors.push('console.error: ' + e));
  const dom = new JSDOM(html, { runScripts: 'dangerously', pretendToBeVisual: true, url: 'http://localhost/', virtualConsole: vc });
  const w = dom.window; w.confirm = () => true; w.alert = (m) => errors.push('alert: ' + m);
  w.URL.createObjectURL = () => 'blob:x'; w.URL.revokeObjectURL = () => {};
  await new Promise((r) => setTimeout(r, 250));
  const ev = (c) => w.eval(c), J = (c) => JSON.parse(w.eval(`JSON.stringify(${c})`));
  ev(`ACT.sample(); go('ozet');`);
  console.log('A) üç olasılık ve başabaş');
  const uc = J('R.senaryo.uc'), p = ev('R.ogrToplam');
  ok(uc.length === 3 && uc[1].ogr === p && near(uc[1].kar, ev('R.senaryo.plan.kar')) && near(uc[0].oran, -0.1, 1e-12) && near(uc[2].oran, 0.05, 1e-12),
     `düşük / beklenen / yüksek: ${uc.map((u) => Math.round(u.ogr)).join(' / ')} öğrenci`);
  ok(near(uc[0].ogr, p * 0.9, ev('R.og.length') / 2) && Number.isInteger(uc[0].ogr) && near(uc[0].kar, ev('R.senaryoAt(-0.1).kar')) && near(uc[2].kar, ev('R.senaryoAt(0.05).kar')) && uc[2].sube === ev('R.senaryoAt(0.05).sube') && uc[0].kar < uc[1].kar, 'olasılıkların kâr ve şube sayısı Senaryolar hesabıyla aynı; düşük olasılıkta kâr azalır');
  ok(ev(`$('#v-ozet').textContent`).indexOf('Başa baş öğrenci sayısı') >= 0, 'Sonuç ekranında olasılıklar ve başa baş');
  ev(`S.params.senDusuk = -0.2; touch();`);
  ok(near(J('R.senaryo.uc')[0].ogr, p * 0.8, ev('R.og.length') / 2), 'düşük olasılık seçimle değişir (−%20)');
  console.log('B) Eylül kesinleşmesi');
  ok(ev(`$('[data-act="ogr-fatura"]')`) === null, 'fatura verisi yokken oranlama düğmesi yok');
  ev(`S.fatura = { kurum: 'Deneme', satis: { ogrenci: 600, ogrenciAy: '2027-10' } }; touch(); go('ozet');`);
  ok(ev(`!!$('[data-act="ogr-fatura"]')`) && ev(`$('#v-ozet').textContent`).indexOf('600') >= 0, 'faturadaki öğrenci (600) ve düğme görünür');
  const once = J('S.ogr.map((o) => (o.yen || []).concat(o.yeni || []).map((x) => E.N(x)))');
  ev(`ACT['ogr-fatura']()`);
  const sonra = J('S.ogr.map((o) => (o.yen || []).concat(o.yeni || []).map((x) => E.N(x)))');
  ok(ev('R.ogrToplam') === 600 && ev('S.ui.planAdi') === 'Yıllık Bütçe', `öğrenci toplamı tam 600 (önce ${p}); plan adı “Yıllık Bütçe”`);
  const f = 600 / p;
  ok(once.every((r, i) => r.every((v, j) => Math.abs(sonra[i][j] - v * f) < 1)), 'her hücre aynı oranda değişti (yuvarlama farkı < 1)');
  ok(Number.isInteger(sonra.flat().reduce((a, b) => a + b, 0)) && sonra.flat().every((v) => Number.isInteger(v)), 'sayılar tam sayı');
  console.log('C) plan dosyası');
  const pl = J('planVerisi(S, R)');
  ok(pl.ogrenciSenaryo.uc.length === 3 && pl.ogrenciSenaryo.uc[1].ogrenci === 600 && pl.ogrenciSenaryo.basabas > 0, 'olasılıklar ve başa baş plan dosyasında');
  ok(pl.kayitDonemleri.length === 5 && near(pl.kayitDonemleri.reduce((a, d) => a + d.beklenen, 0), 600) && pl.kayitDonemleri.every((d) => d.bit) && pl.kayitDonemleri[0].bas,
     'kayıt dönemleri (başlangıç, bitiş, beklenen kayıt) plan dosyasında; toplam = öğrenci');
  ok(errors.length === 0, 'hata yok ' + JSON.stringify(errors.slice(0, 3)));
  console.log(fail ? `\n${fail} test BAŞARISIZ` : '\nKESİNLEŞME TESTLERİ GEÇTİ');
  process.exit(fail ? 1 : 0);
})();
