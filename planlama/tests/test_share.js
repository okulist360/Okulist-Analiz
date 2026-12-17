const { JSDOM, VirtualConsole } = require('jsdom');
const fs = require('fs');
const html = fs.readFileSync(require('path').join(__dirname, '..', 'web', 'Kayit_Ucreti_Planlama.html'), 'utf8');
const errors = [];
const vc = new VirtualConsole(); vc.on('jsdomError', (e) => errors.push('jsdomError: ' + (e.detail || e.message || e)));
const dom = new JSDOM(html, { runScripts: 'dangerously', pretendToBeVisual: true, url: 'http://localhost/', virtualConsole: vc });
const w = dom.window; w.confirm = () => true; w.alert = () => {};
const ev = (c) => w.eval(c); let fail = 0; const ok = (c, m) => { if (!c) { fail++; console.log('  ✗', m); } else console.log('  ✓', m); };
setTimeout(() => {
  ev(`ACT.sample(); go('norm')`);
  const got = [];
  ev(`download = function (n, t, ty) { window.__dl.push([n, t, ty]); }`); w.__dl = got;
  ok(!w.document.querySelector('[data-act="share-norm"]') && w.document.querySelector('[data-act="nk-duzenleme"]') && w.document.querySelector('[data-act="share-norm-cost"]'), 'düzenleme dosyası ve maliyetli rapor düğmeleri var; salt okunur paylaşım düğmesi yok');
  ev('normShareSave(false)');   // maliyetsiz salt okunur sürüm düğmesiz kaldı; içeriği yine sınanır
  ok(got.length === 1 && /^Norm_Kadro_.*_2027\.html$/.test(got[0][0]), 'dosya adı: ' + (got[0] && got[0][0]));
  const t = got[0][1];
  ok(t.startsWith('<!DOCTYPE html>') && t.indexOf('<script') < 0, 'tek başına HTML, betik içermiyor (salt okunur)');
  ok(t.indexOf('Sınıf Öğretmeni') > 0 && t.indexOf('NORM KİŞİ') > 0 && t.indexOf('Akademik + İngilizce') > 0 && t.indexOf('Okutan (Ortaokul 5–8)') > 0, 'ders planı, okutan atamaları ve norm tablosu var');
  ok(t.indexOf('Açık maliyeti') < 0 && t.indexOf('birim maliyet') < 0 && t.indexOf('Net maaş') < 0 && t.indexOf('35.000') < 0, 'maliyet / maaş bilgisi yok');
  const names = ev('S.personel.filter(p=>p.ad).map(p=>p.ad)');
  ok(ev(`(function(){ S.personel[0].ad = 'ZZTEST KİŞİ'; const h = normShareHtml(false) + normShareHtml(true); return h.indexOf('ZZTEST') < 0; })()`), 'personel adları iki sürümde de yok');
  const d = new JSDOM(t).window.document;
  ok(d.querySelectorAll('table').length === 3 && d.querySelectorAll('table')[1].querySelectorAll('tbody tr').length === 18, 'üç tablo; program tablosunda 17 ders + alt toplam (boş yedek satırlar gizli)');
  const normRows = d.querySelectorAll('table')[2].querySelectorAll('tbody tr').length;
  ok(normRows === ev('S.norm.gorevler.filter(g=>g.ad).length') + 1, 'norm tablosunda yalnız tanımlı görevler + toplam (' + normRows + ')');
  w.document.querySelector('[data-act="share-norm-cost"]').dispatchEvent(new w.Event('click', { bubbles: true }));
  ok(got.length === 2 && /_maliyetli\.html$/.test(got[1][0]) && got[1][1].indexOf('Açık maliyeti (TL)') > 0, 'maliyetli sürümde açık maliyeti sütunu var');
  ok(t.indexOf('Dijital Eğitim') < 0 && t.indexOf('Tüm hakları') < 0 && got[1][1].indexOf('Dijital Eğitim') < 0 && got[1][1].indexOf('Tüm hakları') < 0,
    'paylaşım dosyasında sahiplik ibaresi yok (üçüncü kişiye giden çıktı, iki sürüm)');
  ok(/@media print\{\.telif\{display:none!important\}\}/.test(fs.readFileSync(require('path').join(__dirname, '..', 'web', 'style.css'), 'utf8')),
    'yazdırılan planlama çıktılarında sahiplik ibaresi gizli');
  ok(errors.length === 0, 'hata yok ' + JSON.stringify(errors.slice(0, 2)));
  fs.mkdirSync(require('path').join(__dirname, 'out'), { recursive: true }); fs.writeFileSync(require('path').join(__dirname, 'out', 'norm_share_sample.html'), t); fs.writeFileSync(require('path').join(__dirname, 'out', 'norm_share_sample_cost.html'), got[1][1]);
  console.log(fail ? 'BAŞARISIZ: ' + fail : 'PAYLAŞIM TESTLERİ GEÇTİ'); process.exit(fail ? 1 : 0);
}, 500);
