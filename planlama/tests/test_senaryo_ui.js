const { JSDOM, VirtualConsole } = require('jsdom');
const fs = require('fs');
const html = fs.readFileSync(require('path').join(__dirname, '..', 'web', 'Kayit_Ucreti_Planlama.html'), 'utf8');
const errors = [];
const vc = new VirtualConsole(); vc.on('jsdomError', (e) => errors.push('jsdomError: ' + (e.detail || e.message || e)));
const dom = new JSDOM(html, { runScripts: 'dangerously', pretendToBeVisual: true, url: 'http://localhost/', virtualConsole: vc });
const w = dom.window; w.confirm = () => true; w.alert = () => {};
const ev = (c) => w.eval(c); let fail = 0; const ok = (c, m) => { if (!c) { fail++; console.log('  ✗', m); } else console.log('  ✓', m); };
const fire = (el, t) => el.dispatchEvent(new w.Event(t, { bubbles: true }));
const q = (s) => w.document.querySelector(s);
setTimeout(() => {
  ok(errors.length === 0, 'açılışta hata yok ' + JSON.stringify(errors.slice(0, 3)));
  ev(`ACT.sample(); go('senaryo')`);
  ok(ev('R.senaryo.delta') === -0.1 && q('[data-path="params.senDelta"]').value === '-10', 'varsayılan senaryo −%10');
  const k0 = ev('R.senaryo.kar'), p0 = ev('R.senaryo.plan.kar');
  ok(Math.abs(p0 - ev('R.ozet.vok')) < 1 && k0 < p0, 'plan kârı Özet ile aynı; −%10 senaryoda kâr düşüyor (' + Math.round(p0) + ' → ' + Math.round(k0) + ')');
  q('[data-act="sen:-0.05"]').dispatchEvent(new w.Event('click', { bubbles: true }));
  ok(ev('S.params.senDelta') === -0.05 && q('[data-path="params.senDelta"]').value === '-5' && ev('R.senaryo.kar') > k0, '−%5 düğmesi senaryoyu güncelledi');
  // şube kuralı: 2 şube × 10 öğrenci → birleştirme önerisi; senaryoda birleşir
  ev(`S.ogr[2].yen = [20,0,0,0,0]; S.ogr[2].yeni = [0,0,0,0,0]; S.ogr[2].mevcut = 20; S.ogr[2].sube = 2; S.params.senDelta = 0; touch()`);
  ok(ev('R.og[2].R') === 20 && ev('R.senaryo.sinif[2].oneri') === 'Birleştirme önerilir' && ev('R.senaryo.sinif[2].senSube') === 1 && ev('R.senaryo.sinif[2].durum') === 'Birleştirildi (2 → 1)', '2 şube × 10 öğrenci → birleştirme (2 → 1)');
  ok(ev('R.senaryo.tasarruf') > 0, 'birleştirme tasarruf üretti (' + Math.round(ev('R.senaryo.tasarruf')) + ' TL)');
  // tek şube, 7 öğrenci → kapatma önerisi ve etkisi
  ev(`S.ogr[3].yen = [7,0,0,0,0]; S.ogr[3].yeni = [0,0,0,0,0]; S.ogr[3].mevcut = 7; S.ogr[3].sube = 1; touch()`);
  ok(ev('R.senaryo.sinif[3].oneri') === 'Kapatma değerlendirilebilir' && ev('R.senaryo.sinif[3].durum') === 'Kapatma önerilir' && ev('R.senaryo.kapatma.length') === 1, 'tek şube 7 öğrenci → kapatma önerilir');
  // sınıf mevcudu görünümü: öneri uygulanırsa şube ve mevcut; Öğrenci ekranı ve Yönetim Özeti
  ok(ev('R.senaryo.sinif[2].kuralSube') === 1 && ev('R.senaryo.sinif[2].kuralBasi') === 20 && ev('R.senaryo.sinif[2].subeBasi') === 10, 'birleştirme uygulanırsa sınıf mevcudu 10 → 20');
  ev(`go('ogrenci')`);
  ok(!!q('#mevcut-kart') && q('#mevcut-kart [data-p="senaryo.sinif.2.kuralBasi"]').textContent.trim() === '20,0' && q('#mevcut-kart [data-p="senaryo.sinif.2.oneri"]').classList.contains('amber'), 'Öğrenci ekranında sınıf mevcutları kartı (öneri renkli, uygulanırsa 20,0)');
  ev(`go('yonetim')`);
  ok(q('#yon-mevcut').textContent.indexOf('2 → 1 şube') >= 0 && q('#yon-mevcut').textContent.indexOf('en kalabalık') >= 0, 'Yönetim Özeti’nde sınıf mevcudu özeti ve birleştirmenin etkisi');
  ev(`go('senaryo')`);
  ok(q('#senKapat').textContent.indexOf('Kapatma önerilen') >= 0 && q('#senBB').textContent.length > 0, 'kapatma etkisi tablosu ve birleştirmeli başabaş görünüyor');
  ok(q('[data-p="senaryo.sinif.3.durum"]').classList.contains('redc') && q('[data-p="senaryo.sinif.2.durum"]').classList.contains('amber'), 'durum renkleri (kırmızı / sarı)');
  // eşik değişimi
  const el = q('[data-path="params.subeBirles"]'); el.value = '9'; fire(el, 'input');
  ok(ev('R.senaryo.sinif[2].senSube') === 2 && ev('R.senaryo.sinif[2].oneri') === 'Uygun', 'birleştirme eşiği 9 → 10 kişilik şubeler kalır');
  el.value = '12'; fire(el, 'input');
  // değişken gider payı
  ev(`go('ig')`);
  const d0 = ev('R.senaryo.plan.degisken');
  const row = ev('S.ig.findIndex(r => r.tip === "veri" && r.kalem === "Eğitim")');
  const di = q(`[data-path="ig.${row}.degisken"]`); di.value = '50'; fire(di, 'input');
  ok(ev(`S.ig[${row}].degisken`) === 0.5 && ev('R.senaryo.plan.degisken') > d0 && Math.abs(ev('R.senaryo.plan.degisken + R.senaryo.plan.sabit') - ev('R.ozet.topGider')) < 1, 'değişken pay %50 → değişken gider arttı, sabit + değişken = toplam gider');
  // ek dersle kapatma
  ev(`go('norm')`);
  const gi = ev('S.norm.gorevler.findIndex(g => g.ad === "Türkçe Öğretmeni")');
  const a0 = ev(`R.norm.rows[${gi}].P`);
  const sl = q(`[data-path="norm.gorevler.${gi}.kapatma"]`); sl.value = 'Ek ders'; fire(sl, 'change');
  const a1 = ev(`R.norm.rows[${gi}].P`);
  ok(a1 < a0 && a1 > 0, 'Türkçe açığı ek dersle kapatılınca maliyet düştü (' + Math.round(a0) + ' → ' + Math.round(a1) + ')');
  ok(ev(`R.norm.rows[${gi}].M > R.norm.rows[${gi}].cap`) && q(`[data-p="norm.rows.${gi}.cap"]`).classList.contains('redc') && ev('R.ozet.kontrol.find(k => k.ad.indexOf("ek dersle") >= 0).v') === 1, 'kapasite aşımı: hücre kırmızı, Özet uyarısı');
  // sözleşme tavanı tablosu
  ev(`go('senaryo')`);
  ok(ev('R.tavanKontrol.length') === 8 && w.document.querySelectorAll('[data-p^="tavanKontrol."][data-f="tav"]').length === 40, 'sözleşme tavanı tablosu 8 sınıf × 5 dönem');
  ev(`S.ucret.ilan.forEach(r => { r[0] = 150000; }); touch()`);
  const t1 = ev('R.tavanKontrol[1]');
  ok(t1.donem[0] !== 'Tümü uygun' && q('[data-p="tavanKontrol.1.donem.0"]').classList.contains(t1.donem[0].indexOf('aşım') >= 0 ? 'redc' : 'amber'), 'düşük geçen yıl ücretiyle 1. dönemden kayma aşım veriyor: ' + t1.donem.join(' | '));
  // yönetim özeti
  ev(`go('yonetim')`);
  const y = q('#v-yonetim');
  ok(y.querySelectorAll('.kpi').length === 6 && y.querySelectorAll('table').length === 3 && y.querySelectorAll('.yon-r li').length >= 3 && y.textContent.indexOf('Başa baş noktası') >= 0, 'yönetim özeti: 6 gösterge, 3 tablo, risk listesi');
  ok(y.textContent.indexOf('Net maaş') < 0 && ev('S.personel.filter(p => p.ad).length') > 0, 'yönetim özetinde kişi bazlı maaş bilgisi yok');
  const im = ev('(function(){ const x = indirimMaliyet(); return { base: x.base, n: x.rows.length, poz: x.rows.filter(r => r.tutar > 0).length, erken: x.rows[0].tutar, fark: Math.abs(x.base - R.ozet.netOgr) }; })()');
  ok(im.fark < 1 && im.n === 7 && im.erken > 0 && y.textContent.indexOf('İndirimlerin gelire maliyeti') >= 0 && y.querySelectorAll('table').length === 3, 'indirim maliyeti tablosu: fiyatlar kilitliyken net gelir aynı (fark ' + im.fark.toFixed(2) + '), erken kayıt maliyeti ' + Math.round(im.erken));
  // eski sürüm yedeği
  const old = ev(`(function(){ const o = clone(S); o.ig.forEach(r => { delete r.degisken; }); o.norm.gorevler.forEach(g => { delete g.kapatma; }); delete o.params.senDelta; delete o.params.subeKap; delete o.params.subeBirles; delete o.params.subeKapat; return JSON.stringify(o); })()`);
  ev(`loadObj(JSON.parse(${JSON.stringify(old)}))`);
  ok(ev('S.params.senDelta') === -0.1 && ev('S.params.subeKap') === 24 && ev('S.ig.find(r => r.kalem === "Yemek" && r.tip === "veri").degisken') === 1 && ev('S.norm.gorevler.find(g => g.ad === "Türkçe Öğretmeni").kapatma') === 'Yeni kadro', 'eski sürüm yedeği yeni alanlarla tamamlandı');
  ['senaryo', 'yonetim', 'pano', 'norm', 'ig'].forEach((id) => ev(`go('${id}')`));
  ok(errors.length === 0, 'tüm testlerde hata yok ' + JSON.stringify(errors.slice(0, 3)));
  console.log(fail ? 'BAŞARISIZ: ' + fail : 'SENARYO ARAYÜZ TESTLERİ GEÇTİ'); process.exit(fail ? 1 : 0);
}, 500);
