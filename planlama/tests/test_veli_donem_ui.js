// Veli Ücret Listesi – kayıt dönemlerine göre uygulanacak ücretler (istek 09.12.2026).
// Erken kayıt indirimi yalnız eğitim + etüde; yemek ve kitap indirimsiz; kişiye bağlı indirimler yok.
// Tutar motorun gelir hesabıyla aynı olmalı; yalnız gösterim (hesap değişmez).
const { JSDOM, VirtualConsole } = require('jsdom');
const fs = require('fs'), path = require('path');
const html = fs.readFileSync(path.join(__dirname, '..', 'web', 'Kayit_Ucreti_Planlama.html'), 'utf8');
const errors = [];
const vc = new VirtualConsole(); vc.on('jsdomError', (e) => errors.push('jsdomError: ' + (e.detail || e.message || e)));
const dom = new JSDOM(html, { runScripts: 'dangerously', pretendToBeVisual: true, url: 'http://localhost/', virtualConsole: vc });
const w = dom.window; w.confirm = () => true; w.alert = () => {};
const ev = (c) => w.eval(c), J = (c) => JSON.parse(ev(`JSON.stringify(${c})`));
let fail = 0; const ok = (c, m) => { if (!c) { fail++; console.log('  ✗', m); } else console.log('  ✓', m); };
const tr = (v) => { const r = Math.round(v * 100) / 100; return r.toLocaleString('tr-TR', { minimumFractionDigits: r % 1 ? 2 : 0, maximumFractionDigits: 2 }); };
setTimeout(() => {
  ev('ACT.sample()');
  ev(`S.params.donem.forEach((d, i) => { d.indirim = [0.35, 0.2, 0.1, 0.05, 0][i]; }); touch(); go('veli');`);
  const once = J('R.ozet');
  const tbl = w.document.querySelector('#v-veli #tblDonemFiyat');
  ok(!!tbl, 'Veli Ücret Listesi’nde dönem fiyatları tablosu var');
  const satirlar = [...tbl.querySelectorAll('tbody tr')], tab = once.tablo;
  ok(satirlar.length === tab.length, `her sınıf bir satır (${satirlar.length})`);
  ok(tbl.querySelectorAll('thead tr')[0].querySelectorAll('th[colspan="2"]').length === 5 && /5\. dönem/.test(tbl.textContent),
     'beş dönemin hepsi görünür (indirimi 0 olan 5. dönem dahil)');
  const ilk = tab.findIndex((t) => t.sinif === '3. Sınıf' && t.uygulanan > 0), t0 = tab[ilk], hucre = [...satirlar[ilk].querySelectorAll('td')].map((x) => x.textContent.trim());
  const egEt = t0.uygulanan + t0.etut, diger = t0.paket - egEt;
  const beklenen = [0.35, 0.2, 0.1, 0.05, 0].flatMap((d) => [tr(egEt * (1 - d)), tr(egEt * (1 - d) + diger)]);
  ok(JSON.stringify(hucre.slice(1)) === JSON.stringify(beklenen), `${t0.sinif}: ${hucre.slice(1, 5).join(' / ')} … = (eğitim + etüt) × (1 − indirim); paket = bu + yemek + kitap`);
  ok(hucre[10] === tr(t0.paket) && hucre[9] === tr(egEt), '5. dönem (indirim 0) liste fiyatıyla aynı');
  ok(/\d\.\d{3}/.test(hucre[1]) && !/\d,\d{3}\b/.test(hucre.join(' ')), `tutar yazımı nokta binlik (${hucre[1]})`);
  // motorla aynı formül: yalnız 2. dönemde yeni kayıt alan, kişiye bağlı indirimi olmayan sınıfta tahsil katsayısı = 1 − 2. dönem indirimi
  ev(`(() => { const r = S.ogr[${ilk}]; r.yen = [0, 0, 0, 0, 0]; r.yeni = [0, 12, 0, 0, 0]; r.kardes = 0; r.burslu = 0; r.personelCocuk = 0; r.idariCocuk = 0; r.pesin = 0; r.muaf = 0; touch(); })()`);
  const G = ev(`R.motor[${ilk}].G`), t1 = J(`R.ozet.tablo[${ilk}]`);
  const egEt1 = t1.uygulanan + t1.etut, tablo2 = J('donemFiyatlari()')[ilk].donem[1].egEt;
  ok(Math.abs(G - 0.8) < 1e-12 && Math.abs(tablo2 - egEt1 * G) < 1e-6, `motorun tahsil katsayısı ${G} → 2. dönem eğitim + etüt ${tr(tablo2)} = motorun öğrenci başı geliri`);
  // sadakat yalnız yenilemede ve tabloya girmez
  ev(`S.params.sadakat = 0.1; touch(); go('veli');`);
  ok(J('donemFiyatlari()')[ilk].donem[1].egEt === tablo2, 'sadakat indirimi tabloyu değiştirmez (kişiye bağlı)');
  ok(/kişiye bağlı indirim/i.test(w.document.querySelector('#v-veli').textContent), 'altında kişiye bağlı indirimlerin dahil olmadığını söyleyen not');
  // CSV
  let csv = null; w.__yakala = (n, c) => { csv = c; };
  ev(`download = (n, c) => window.__yakala(n, c); ACT['csv-veli']();`);
  ok(csv && csv.indexOf('Kayıt dönemlerine göre uygulanacak ücretler') >= 0 && csv.indexOf('1. dönem') >= 0 && csv.split('\n').length >= 2 * tab.length + 3, 'CSV indir çıktısında dönem fiyatları');
  // yazdırma: tablo yazdırılan #v-veli içinde
  ok(!!w.document.querySelector('#v-veli #tblDonemFiyat'), 'Yazdır / PDF çıktısında (yazdırılan Veli Ücret Listesi bölümünde)');
  ok(errors.length === 0, 'hata yok ' + JSON.stringify(errors.slice(0, 3)));
  console.log(fail ? `\n${fail} test BAŞARISIZ` : '\nVELİ DÖNEM FİYATLARI TESTLERİ GEÇTİ');
  process.exit(fail ? 1 : 0);
}, 300);
