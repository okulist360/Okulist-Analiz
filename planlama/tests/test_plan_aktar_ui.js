// Plan dosyası: planlama → Okulist Analiz programı. 
const { JSDOM, VirtualConsole } = require('jsdom');
const fs = require('fs'), path = require('path');
const html = fs.readFileSync(path.join(__dirname, '..', 'web', 'Kayit_Ucreti_Planlama.html'), 'utf8');
let fail = 0; const ok = (c, m) => { if (!c) { fail++; console.log('  ✗', m); } else console.log('  ✓', m); };
const near = (a, b, t) => Math.abs(a - b) <= (t === undefined ? 1 : t);

(async () => {
  const errors = [], indirilen = [];
  const vc = new VirtualConsole(); vc.on('jsdomError', (e) => errors.push('jsdomError: ' + (e.detail || e.message || e))); vc.on('error', (e) => errors.push('console.error: ' + e));
  const dom = new JSDOM(html, { runScripts: 'dangerously', pretendToBeVisual: true, url: 'http://localhost/', virtualConsole: vc });
  const w = dom.window; w.confirm = () => true; w.alert = (m) => errors.push('alert: ' + m);
  w.URL.createObjectURL = () => 'blob:x'; w.URL.revokeObjectURL = () => {};
  await new Promise((r) => setTimeout(r, 250));
  const ev = (c) => w.eval(c), J = (c) => JSON.parse(w.eval(`JSON.stringify(${c})`));
  ev(`ACT.sample(); S.ui.planAdi = 'Kayıt Ücreti Çalışması'; window.download = (ad, metin) => { window.__indir = [ad, metin]; }; go('ozet');`);
  ok(ev(`$('#v-ozet').textContent`).indexOf('Planı Okulist Analiz programına aktar') >= 0, 'Sonuç ekranında aktarma kartı var');
  const p = J('planVerisi(S, R)');
  ok(p.tur === 'kayit-ucreti/plan' && p.surum === 1 && p.ad === 'Kayıt Ücreti Çalışması' && p.butceYili === ev('E.N(S.meta.butceYili)') && p.aylar.length === 12
     && p.aylar[0] === `${p.butceYili}-09` && p.aylar[11] === `${p.butceYili + 1}-08`, `başlık alanları; aylar ${p.aylar[0]} … ${p.aylar[11]}`);
  ok(p.gider.every((g) => g.aylik.length === 12 && near(g.aylik.reduce((a, b) => a + b, 0), g.tutar, 0.1)), 'her gider kaleminde 12 ayın toplamı yıllık tutara eşit');
  ok(near(p.gider.reduce((a, g) => a + g.tutar, 0), ev("R.ig.rows.filter((r) => r.tip === 'veri').reduce((s, r) => s + r.J, 0)")), 'gider kalemleri toplamı = İşletme Giderleri veri satırları');
  ok(near(p.personel.aylik.reduce((a, b) => a + b, 0), p.personel.tutar, 1) && near(p.personel.tutar, ev('R.personelGider')), `personel: 12 ay toplamı = yıllık bordro maliyeti (${Math.round(p.personel.tutar)})`);
  ok(near(p.gelir.egitimPaketi + p.gelir.takviye + p.gelir.kitap, p.gelir.ogrenciNet) && near(p.gelir.ogrenciNet + p.gelir.diger, p.gelir.toplam), 'gelir: eğitim paketi + takviye + kitap = net öğrenci geliri; + diğer = toplam');
  ok(near(p.sonuc.topGelir - p.sonuc.topGider, p.sonuc.vok) && near(p.sonuc.vok, ev('R.ozet.vok')), 'sonuç Özet ile aynı');
  ok(p.gelir.ogrenci === ev('R.ogrToplam') && p.gelir.sinif.length === 9, 'öğrenci sayısı ve 9 sınıfın fiyatları');
  ev(`ACT['plan-indir']()`);
  const ind = J('window.__indir');
  const ic = JSON.parse(ind[1]);
  ok(/^Plan_.+_\d{4}-\d{2}_.+\.json$/.test(ind[0]) && ic.tur === 'kayit-ucreti/plan' && ic.ad === 'Kayıt Ücreti Çalışması' && ic.gider.length === p.gider.length, 'indirilen dosya adı ve içeriği: ' + ind[0]);
  ok(ev(`kayittanYukle({ ui: { planAdi: 'Kasım planı' } }).ui.planAdi`) === 'Kayıt Ücreti Çalışması'
     && ev(`kayittanYukle({ ui: { planAdi: 'Eylül kesinleşen' } }).ui.planAdi`) === 'Yıllık Bütçe'
     && ev(`kayittanYukle({ ui: { planAdi: 'Revize plan' } }).ui.planAdi`) === 'Revize plan', 'eski kayıttaki plan adı yeni ada çevrilir');
  ok(errors.length === 0, 'hata yok ' + JSON.stringify(errors.slice(0, 3)));
  console.log(fail ? `\n${fail} test BAŞARISIZ` : '\nPLAN AKTARMA TESTLERİ GEÇTİ');
  process.exit(fail ? 1 : 0);
})();
