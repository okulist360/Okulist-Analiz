const { JSDOM, VirtualConsole } = require('jsdom');
const fs = require('fs');
const html = fs.readFileSync(require('path').join(__dirname, '..', 'web', 'Kayit_Ucreti_Planlama.html'), 'utf8');
const errors = [];
const vc = new VirtualConsole(); vc.on('jsdomError', (e) => errors.push('jsdomError: ' + (e.detail || e.message || e))); vc.on('error', (e) => errors.push('console.error: ' + e));
const dom = new JSDOM(html, { runScripts: 'dangerously', pretendToBeVisual: true, url: 'http://localhost/', virtualConsole: vc });
const w = dom.window; w.confirm = () => true; w.alert = (m) => errors.push('alert: ' + m);
w.URL.createObjectURL = () => 'blob:x'; w.URL.revokeObjectURL = () => {};
const ev = (c) => w.eval(c);
let fail = 0; const ok = (c, m) => { if (!c) { fail++; console.log('  ✗', m); } else console.log('  ✓', m); };
setTimeout(() => {
  ok(errors.length === 0, 'başlangıçta hata yok ' + (errors.length ? JSON.stringify(errors.slice(0, 3)) : ''));
  ok(w.document.querySelectorAll('#nav a').length === 20, 'gezinme 20 bağlantı');
  const ids = ['bordro','baslangic', 'pano', 'ozet', 'varsayim', 'ogrenci', 'personel', 'norm', 'ig', 'mizan', 'ucret', 'veli', 'yildevri', 'yardim', 'dagilim', 'nakit'];
  ids.forEach((id) => { try { ev(`go('${id}')`); const n = w.document.querySelector('#v-' + id).innerHTML.length; ok(n > 500, `görünüm ${id} dolu (${n} karakter)`); } catch (e) { ok(false, id + ' hata: ' + e.message); } });
  ok(errors.length === 0, 'gezinme sırasında hata yok ' + JSON.stringify(errors.slice(0, 3)));
  // giriş: öğrenci
  ev(`go('ogrenci')`);
  const el = w.document.querySelector('[data-path="ogr.0.mevcut"]'); el.value = '60'; el.dispatchEvent(new w.Event('input', { bubbles: true }));
  ok(ev('S.ogr[0].mevcut') === 60, 'öğrenci girişi duruma yazıldı');
  w.eval("ACT['ogr-ayrinti']()");   // yeni dosyada varsayılan basit giriştir; bu test ayrıntılı alanları kullanır
  const el2 = w.document.querySelector('[data-path="ogr.0.yen.0"]'); el2.value = '40'; el2.dispatchEvent(new w.Event('input', { bubbles: true }));
  ok(ev('R.og[0].R') === 40 && ev('R.og[0].K') === 20, 'yenileme toplamı / zayiat hesaplandı (R=40, K=20)');
  const outTxt = w.document.querySelector('[data-p="og.0.R"]').textContent; ok(outTxt === '40', 'çıktı hücresi güncellendi: ' + outTxt);
  // yüzde ve virgül
  ev(`go('varsayim')`);
  const pe = w.document.querySelector('[data-path="params.hedefMarj"]'); pe.value = '12,5'; pe.dispatchEvent(new w.Event('input', { bubbles: true }));
  ok(Math.abs(ev('S.params.hedefMarj') - 0.125) < 1e-9, 'yüzde girişi 12,5 → 0.125');
  const bad = w.document.querySelector('[data-path="params.sgkIsci"]'); bad.value = '150'; bad.dispatchEvent(new w.Event('input', { bubbles: true }));
  ok(bad.classList.contains('bad'), 'sınır dışı değer kırmızı işaretlendi');
  bad.value = '15'; bad.dispatchEvent(new w.Event('input', { bubbles: true }));
  const tn = w.document.querySelector('[data-path="params.asgOcak1"]'); tn.value = '35.000'; tn.dispatchEvent(new w.Event('input', { bubbles: true }));
  ok(ev('S.params.asgOcak1') === 35000, 'binlik ayraçlı sayı 35.000 → 35000');
  // örnek veri
  ev(`ACT.sample()`);
  const comp = ev(`JSON.stringify([R.ozet.topGelir, R.ozet.topGider, R.ozet.vok, R.ogrToplam, R.ozet.uyariSayisi])`);
  const ref = ev(`JSON.stringify((function(){ const r = Engine.compute(normalize(clone(SAMPLE))); return [r.ozet.topGelir, r.ozet.topGider, r.ozet.vok, r.ogrToplam, r.ozet.uyariSayisi + 1]; })())`);          // +1: örnekte kitap uygulama oranı boş, ekranda uyarı (motor sormaz)
  ok(JSON.parse(comp).every((v, k) => Math.abs(v - JSON.parse(ref)[k]) < 0.01), 'örnek veri yüklendi, sonuç motorla aynı (kuruş altı fark sayılmaz): ' + comp);
  ev(`go('ozet')`);
  ok(w.document.querySelector('#v-ozet').textContent.indexOf('628') >= 0, 'Özet 628 öğrenciyi gösteriyor');
  ev(`go('pano')`); ok(w.document.querySelectorAll('#v-pano svg').length === 4, 'Pano 4 grafik çizdi');
  ev(`go('veli')`); ok(w.document.querySelector('#v-veli').textContent.indexOf('KAYIT ÜCRETLERİ') >= 0, 'Veli listesi çizildi');
  ev(`go('baslangic')`); ok(w.document.querySelector('#v-baslangic').textContent.indexOf('✔') >= 0, 'Başlangıç ✔ durumları var');
  // yapıştırma
  ev(`go('ogrenci')`);
  const n = ev(`pasteGrid('ogr', 1, 1, '55\\t20\\t15\\n70\\t30\\t20')`);
  ok(ev('S.ogr[1].mevcut') === 55 && ev('S.ogr[2].yen[0]') === 30 && n === 6, 'çok hücreli yapıştırma (6 hücre) çalıştı');
  // personel sınıf → görev filtresi
  ev(`go('personel')`);
  ev(`S.personel[20].sinif='İdari personel'; S.personel[20].gorev=null; fillGorev(20)`);
  const opts = Array.from(w.document.querySelector('[data-path="personel.20.gorev"]').options).map((o) => o.value).filter(Boolean);
  ok(opts.length === 6 && opts.indexOf('Okul Müdürü') >= 0, 'idari görev listesi 6 görev: ' + opts.length);
  // personel girişi → bordro
  const pel = w.document.querySelector('[data-path="personel.30.ad"]'); pel.value = 'Deneme Kişi'; pel.dispatchEvent(new w.Event('input', { bubbles: true }));
  ev(`S.personel[30].sinif='Eğitim personeli'; S.personel[30].gorev='Türkçe Öğretmeni'; S.personel[30].tur='Kadrolu'; S.personel[30].mevcutNet=60000; S.personel[30].maasaDahil=20; S.personel[30].ekDers=6; touch();`);
  ok(ev('R.pers[30].Y') > 0 && ev('R.pers[30].P') === 6, 'personel bordro maliyeti hesaplandı: ' + Math.round(ev('R.pers[30].Y')));
  // yedek / geri yükleme
  const backup = ev('JSON.stringify(S)'); const before = ev('R.ozet.vok');
  ev(`loadObj(JSON.parse(${JSON.stringify(backup)}))`);
  ok(Math.abs(ev('R.ozet.vok') - before) < 1e-6, 'yedekten yükleme aynı sonucu verdi');
  // yıl devri
  const yr = ev(`(function(){ const n = yearRollover(S, R); return JSON.stringify([n.meta.butceYili, n.ucret.ilan[0][0], n.ogr[1].mevcut, R.og[0].R, n.params.asgOcak0, S.params.asgOcak1, n.ig.filter(r=>r.tip==='veri'&&r.c).length]); })()`);
  console.log('   yıl devri örneği:', yr);
  const ry = JSON.parse(yr); ok(ry[0] === 2028 && ry[1] === ev('R.motor[0].R') && ry[2] === ry[3] && ry[4] === ry[5], 'yıl devri: yıl+1, ilan=uygulanan, mevcut=alt sınıf toplamı, asgari kayması');
  // küçük pürüzler 28.11.2026: Ana sınıfının alt sınıfı yok – öneri 0 yerine “–” ve açıklama
  ev(`go('yildevri')`);
  const ilkHucre = w.document.querySelector('#v-yildevri td[data-ilk]');
  ok(ilkHucre && ilkHucre.textContent.indexOf('–') === 0 && ilkHucre.textContent.indexOf('yalnız yeni kayıt') > 0 && ilkHucre.parentNode.firstElementChild.textContent === ev('S.ogr[0].ad'),
     'yıl devri: ilk sınıfın (Ana sınıfı) önerisi “–” ve “alt sınıfı yok; yalnız yeni kayıt” açıklaması: ' + (ilkHucre && ilkHucre.textContent));
  // küçük pürüzler 28.11.2026: Norm kadro başlığındaki “Şube sayısı” rakamları koyu lacivert satırda beyaz okunur
  ev(`go('norm')`);
  const subeSp = [...w.document.querySelectorAll('#v-norm thead tr.g th span.o')];
  ok(subeSp.length > 0 && subeSp.every((s) => w.getComputedStyle(s).color === 'rgb(255, 255, 255)'),
     'norm kadro: başlıktaki şube sayısı rakamları beyaz: ' + (subeSp[0] && w.getComputedStyle(subeSp[0]).color));
  ev(`ACT['roll-apply']()`); ok(ev('S.meta.butceYili') === 2028, 'yeni yıla geçildi (2028)');
  // CSV
  ev(`go('ozet')`); ok(ev(`csv([['a','b;c'],[1,2]])`).indexOf('"b;c"') > 0, 'CSV ayıracı / tırnak');
  // sıfırla
  ev(`ACT.reset()`); ok(ev('R.ogrToplam') === 0 && ev('S.meta.butceYili') === 2027, 'sıfırlandı');
  ok(errors.length === 0, 'tüm testlerde hata yok ' + JSON.stringify(errors.slice(0, 4)));
  console.log(fail ? 'BAŞARISIZ: ' + fail : 'TÜM ARAYÜZ TESTLERİ GEÇTİ');
  process.exit(fail ? 1 : 0);
}, 400);
