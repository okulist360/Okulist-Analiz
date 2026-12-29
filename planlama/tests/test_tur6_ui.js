// V.1.2, 6. düzeltme (25.12.2026): Veli Ücret Listesi'nin dönem fiyatları kayıtlı çalışmada kendiliğinden değişmez, hedefe göre fark geçersiz
// hesapta yazılmaz ve mezun öğrenci kutusu kesirli sayı almaz, Ctrl+P sayfanın yazdır düğmesiyle aynı çıktıyı hazırlar . Veriler HAYALİDİR.
const { JSDOM, VirtualConsole } = require('jsdom');
const fs = require('fs'), path = require('path');
const html = fs.readFileSync(path.join(__dirname, '..', 'web', 'Kayit_Ucreti_Planlama.html'), 'utf8');
let fail = 0; const ok = (c, m) => { if (!c) { fail++; console.log('  ✗', m); } else console.log('  ✓', m); };
const errors = [], vc = new VirtualConsole(); vc.on('jsdomError', (e) => errors.push(String(e.detail || e.message || e)));
const w = new JSDOM(html, { runScripts: 'dangerously', pretendToBeVisual: true, url: 'http://localhost/', virtualConsole: vc }).window;
w.confirm = () => true; w.alert = () => {}; w.print = () => {};
const ev = (c) => w.eval(c), J = (c) => JSON.parse(w.eval(`JSON.stringify(${c})`)), y = (a, b) => Math.abs(a - b) < 0.005;
const msg = (s) => ev(`$('${s}') ? $('${s}').textContent.replace(/\\s+/g, ' ') : ''`);
const eski = (kod) => ev(`(() => { const s = JSON.parse(JSON.stringify(SAMPLE)); delete s.params.veliKurali; ${kod || ''}; S = kayittanYukle(s); buildAll(); touch(); go('baslangic'); })()`);
const satir = () => J(`(go('veli'), Array.from(document.querySelectorAll('#tblDonemFiyat tbody tr')[0].cells).map((c) => c.textContent))`);
const tr = (x) => { const r = Math.round(x * 100) / 100; return r.toLocaleString('tr-TR', { minimumFractionDigits: r % 1 ? 2 : 0, maximumFractionDigits: 2 }); };
setTimeout(() => {
  console.log('N2) Veli Ücret Listesi dönem fiyatları');
  ok(ev('DEFAULTS.params.veliKurali') === 'secim' && ev('SAMPLE.params.veliKurali') === 'secim', 'çalışma ve örnek veri seçime uyan listeyle başlar');
  eski(`s.params.erkenEtut = 0; s.params.erkenYemek = 0; s.params.donem[0].indirim = 0.35`);
  const t = J('R.ozet.tablo[0]'), d = 0.35, diger = t.paket - t.uygulanan - t.etut;
  // el hesabı: önceki liste (eğitim + etüt) × (1 − 0,35); seçime uyan liste eğitim × (1 − 0,35) + etüt
  const e0 = (t.uygulanan + t.etut) * (1 - d), e1 = t.uygulanan * (1 - d) + t.etut;
  ok(t.etut > 0 && !y(e0, e1), `örnekte etüt var (${tr(t.etut)} TL), iki hesap ayrışıyor`);
  const m = msg('#veliMsg'), s0 = satir();
  ok(s0[1] === tr(e0) && s0[2] === tr(e0 + diger), `kayıtlı çalışma önceki değerleri gösterir: ${s0[1]} / ${s0[2]}`);
  ok(m.includes(tr(e0)) && m.includes(tr(e1)) && /siz seçmeden değişmez/.test(m) && /Gelir ve kâr hesabı değişmez/.test(m), 'Başlangıç satırı iki tutarı da yazar');
  ok(/eğitim ve etüt ücretine/.test(msg('#v-veli')), 'listenin altındaki yazı gösterilen hesabı anlatır');
  const vok = ev('R.ozet.vok'), kasa = J('R.nakit.satir.donemBasi');
  ev(`S = kayittanYukle(JSON.parse(JSON.stringify(S))); buildAll(); touch()`); ok(satir()[1] === tr(e0) && ev('S.params.veliKurali') === null, 'yeniden açılınca da aynı');
  ev(`window.__csv = null; const __d6 = download; download = (a, b) => { window.__csv = b; }; ACT['csv-veli']()`); const c0 = ev('String(window.__csv)');
  ev(`go('baslangic'); $('[data-act="veli-uygula"]').click()`); const s1 = satir();
  ok(s1[1] === tr(e1) && s1[2] === tr(e1 + diger), `“Uygula” → seçime uyar: ${s1[1]} / ${s1[2]}`);
  ok(y(ev('R.ozet.vok'), vok) && JSON.stringify(J('R.nakit.satir.donemBasi')) === JSON.stringify(kasa), 'kâr ve nakit değişmez');
  ev(`ACT['csv-veli']()`); const c1 = ev('String(window.__csv)');
  ok(c0 !== c1 && /indirimi: eğitim, etüt;/.test(c0) && /indirimi: eğitim;/.test(c1), 'CSV dosyası ve başlığı listeyle aynı kuralda');
  ev(`S = kayittanYukle(JSON.parse(JSON.stringify(S))); buildAll(); touch()`); ok(satir()[1] === tr(e1), 'karar çalışmayla saklanır');
  ev(`S.ui.kuralGeri = { veli: 1 }; go('baslangic'); ACT['kural-geri']({ dataset: { kural: 'veli' } })`); ok(satir()[1] === tr(e0), '“Geri al” → önceki değerler');
  ev(`go('baslangic'); $('[data-act="veli-kalsin"]').click()`); ok(satir()[1] === tr(e0) && !ev(`go('baslangic'), !!$('#veliMsg')`), '“Bu çalışmadaki kalsın” → değer aynı, soru kapanır');
  eski(`s.params.erkenEtut = 1; s.params.erkenYemek = 0`); ok(!msg('#veliMsg') && ev('S.params.veliKurali') === 'secim', 'iki hesabı aynı olan kayıtta soru çıkmaz');
  eski(`s.params.erkenEtut = 1; s.params.erkenYemek = 1`); const o = J('R.ozet.tablo[0]'), i0 = ev('S.params.donem[0].indirim');
  ok(satir()[2] === tr(o.paket - (o.uygulanan + o.etut) * i0) && msg('#veliMsg').includes(tr(o.paket - (o.uygulanan + o.etut + o.yemek) * i0)), 'yemeğe indirim seçili kayıtta da liste önceki değerde, soru TL etkisini yazar');

  console.log('N6) hedefe göre fark ve mezun öğrenci kutusu');
  const fark = () => J(`(go('ucret'), Array.from(document.querySelectorAll('#r-kademe tr')).filter((r) => /TOPLAM FARK|– fark|karşılama oranı/.test(r.cells[0].textContent)).map((r) => Array.from(r.cells).slice(1).map((c) => c.textContent.trim())))`);
  ev(`ACT.sample()`); ok(fark().length === 6 && fark().every((r) => r.every((x) => /\d|—/.test(x))) && !msg('#r-kademe .hesapGecersiz'), 'doğru veride fark satırları rakam');
  for (const k of ['kdv', 'sgkIsveren']) { ev(`ACT.sample(); S.params.${k} = null; buildAll(); touch()`); ok(fark().every((r) => r.every((x) => x === '–')) && /hedef kâra göre fark gösterilmiyor/.test(msg('#r-kademe .hesapGecersiz')), `${k} boş: hedefe göre fark yazılmaz, nedeni yazar`); }
  ev(`ACT.sample(); go('ogrenci'); S.params.mezunOgr = 7.5; touch()`); ok(J('R.gecersiz').some((x) => /kesirli sayı/.test(x.neden)), 'mezun öğrenci 7,5: kesirli sayı uyarısı, kâr gizlenir');
  ev(`S.params.mezunOgr = 8; touch()`); ok(J('R.gecersiz').length === 0, 'mezun öğrenci 8: uyarı yok');

  console.log('P5) Ctrl+P sayfanın yazdır düğmesiyle aynı');
  ev(`ACT.sample()`); const olay = (a) => ev(`window.dispatchEvent(new Event('${a}'))`), cl = () => ev('document.body.className');
  for (const [v, c] of [['sonuc', 'print-cur'], ['ig', 'print-cur'], ['senaryo', 'print-cur'], ['nakit', 'print-cur'], ['veli', 'print-lp'], ['ozet', 'print-oz'], ['pano', 'print-pano'], ['yonetim', 'print-yon'], ['fiyat', 'print-ul']]) {
    ev(`go('${v}')`); olay('beforeprint'); const a = cl(); olay('afterprint'); ok(a === c && cl() === '', `${v}: ${a}; sonra ekran eski hâline döner`);
    ev(`window.print = () => { window.__cls = document.body.className; }; (document.querySelector('.view.act [data-act^="print"]') || { dataset: { act: 'print' }, click() { ACT.print(); } }).click()`); ok(ev('window.__cls') === c, `${v}: sayfanın düğmesi de ${c}`);
    ev('document.body.className = ""');
  }
  const css = html.slice(html.indexOf('<style>'), html.indexOf('</style>'));
  ok(/html,body,#app,main,#views\{height:auto!important/.test(css) && /#v-senaryo \.grid2\{display:block\}/.test(css) && /body:not\(\[class\*="print-"\]\) \.view\.act/.test(css), 'yazdırma kuralları: boş sayfa, üst üste binme, sınıfsız yazdırma');
  ok(errors.length === 0, 'tarayıcı hatası yok ' + errors.slice(0, 2).join(' | '));
  console.log(fail ? `\n${fail} HATA` : '\nTÜMÜ GEÇTİ'); process.exit(fail ? 1 : 0);
}, 600);
