// V.1.2 B5–B11: yazım hatası uyarısı, sınır dışı değer, boş çalışmada “Eksik veri”, indirim notu, kadro açığı ayrı, yardım, menü ve son kayıt.
const { JSDOM, VirtualConsole } = require('jsdom');
const fs = require('fs'), path = require('path');
const html = fs.readFileSync(path.join(__dirname, '..', 'web', 'Kayit_Ucreti_Planlama.html'), 'utf8');
const errors = [];
const vc = new VirtualConsole(); vc.on('jsdomError', (e) => errors.push('jsdomError: ' + (e.detail || e.message || e)));
const dom = new JSDOM(html, { runScripts: 'dangerously', pretendToBeVisual: true, url: 'http://localhost/', virtualConsole: vc });
const w = dom.window; w.confirm = () => true; w.alert = () => {};
const ev = (c) => w.eval(c), J = (c) => JSON.parse(ev(`JSON.stringify(${c})`)), $ = (s) => w.document.querySelector(s);
let fail = 0; const ok = (c, m) => { if (!c) { fail++; console.log('  ✗', m); } else console.log('  ✓', m); };
const metin = (s) => ($(s) ? $(s).textContent.replace(/\s+/g, ' ') : '');
const yaz = (yol, deger) => { const el = $(`[data-path="${yol}"]`); el.value = deger; el.dispatchEvent(new w.Event('input', { bubbles: true })); return el; };
setTimeout(() => {
  // B7 boş çalışma
  ok(/Eksik veri: 4/.test(metin('#chip')) && !/TAMAM/.test(metin('#chip')), 'boş çalışma: gri “Eksik veri: 4” – ' + metin('#chip'));
  ok(!/Tüm kontroller TAMAM/.test(metin('#v-baslangic')), 'boş çalışma: Başlangıç “TAMAM” demez');
  ev(`go('sonuc')`);
  ok(!/KÂRDA|ZARARDA/.test(metin('#v-sonuc')) && /eksik veri/.test(metin('#v-sonuc')), 'boş çalışma: Özet “KÂRDA” demez');
  ok(metin('#nav a[data-v="sonuc"] .bd') === '', 'boş çalışma: menüde “kâr” rozeti yok');
  // B8 (örnek veri: indirimler başlangıç oranında ise)
  ev(`ACT.sample(); S.ui.indirimOnay = null; ['sadakat','kardesIndirim','personelIndirim','idariIndirim','finansalOran'].forEach((k) => { S.params[k] = DEFAULTS.params[k]; }); S.params.donem.forEach((d, i) => { d.indirim = DEFAULTS.params.donem[i].indirim; }); S.meta.okul = 'Deneme Okulu'; touch(); go('sonuc');`);
  ok(/başlangıç oranlarıyla hesaplanıyor ve geliri/.test(metin('#indirimNotu')), 'Özet: başlangıç indirimlerinin tutarı yazıyor');
  ev(`go('baslangic')`); ok(/İndirim oranlarını gözden geçirin/.test(metin('#v-baslangic')), 'Varsayımlar adımı indirimler gözden geçirilmeden tamam sayılmaz');
  ev(`S.ui.indirimOnay = 1; touch(); go('sonuc')`); ok(!$('#indirimNotu'), '“Evet” denince not kalkar');
  ev(`S.ui.indirimOnay = null; S.params.sadakat = 0.08; touch()`); ok(!$('#indirimNotu'), 'oran değişince not kalkar');
  // B9
  ok(ev('R.ozet.normAcik') > 0.5 ? /personel \(bordro\) [\d.]+ \+ kadro açığı [\d.]+ \+ işletme/.test(metin('#tblKpi')) : /personel \(bordro\)/.test(metin('#tblKpi')), 'Özet kartı: bordro ve kadro açığı ayrı');
  // B5
  const once = J('[R.ozet.topGelir, R.ozet.uyariSayisi, R.ucDeger.length, R.sinirDisi.length]');
  ok(once[2] === 0 && once[3] === 0, 'örnek veride yanlış uyarı yok ' + JSON.stringify(J('R.ucDeger.concat(R.sinirDisi)')));
  const eski = J('S.ucret.ilan[2][0]'); ev(`go('fiyat')`); yaz('ucret.ilan.2.0', String(eski * 10));
  ok(J('R.ucDeger').some((x) => x.path === 'ucret.ilan.2.0') && ev('R.ozet.uyariSayisi') > once[1], 'on katı yazılan ücret uyarıya giriyor');
  ev(`go('baslangic')`); ok(/Yazım hatası olabilir mi/.test(metin('#girisKontrol')), 'Başlangıç’ta “Yazım hatası olabilir mi?”');
  $('#girisKontrol [data-act="uc-onay"]').click();
  ok(J('R.ucDeger').length === 0 && !$('#girisKontrol'), '“Doğru” denince uyarı kalkar');
  ev(`go('fiyat')`); yaz('ucret.ilan.2.0', String(eski * 20)); ok(J('R.ucDeger').length > 0, 'değer yeniden değişirse yeniden sorulur');
  yaz('ucret.ilan.2.0', String(eski)); ok(J('R.ucDeger').length === 0, 'düzeltilince uyarı yok');
  const kad = J('S.personel.findIndex((p) => p.ad && p.tur === "Kadrolu" && p.mevcutNet > 0)'), net = J(`S.personel[${kad}].mevcutNet`);
  ev(`go('personel')`); yaz(`personel.${kad}.mevcutNet`, String(net * 10)); ok(J('R.ucDeger').some((x) => x.path === `personel.${kad}.mevcutNet`), 'on katı yazılan maaş uyarıya giriyor');
  yaz(`personel.${kad}.mevcutNet`, String(net));
  // B6
  ev(`go('varsayim')`); yaz('params.enflasyon', '300'); ok(J('R.sinirDisi').includes('params.enflasyon'), '%300 enflasyon Kontroller’de sayılıyor');
  ev(`go('ozet')`); ok(/Sınır dışı değer yazılmış kutu/.test(metin('#v-ozet')) && /Varsayımlar \(1 kutu\)/.test(metin('#v-ozet')), 'Kontroller’de satır ve ekran bağlantısı');
  ev(`go('varsayim')`); yaz('params.enflasyon', '30');
  ev(`S.ui.ogrMod = 'ayrinti'; $('#v-ogrenci').innerHTML = viewOgr(); go('ogrenci')`);
  const me = J('S.ogr[1].mevcut'); let el = yaz('ogr.1.mevcut', '-5'); ok(J('R.sinirDisi').includes('ogr.1.mevcut') && el.classList.contains('bad'), '−5 öğrenci sayılıyor');
  el = yaz('ogr.1.mevcut', '12,5'); ok(J('R.sinirDisi').includes('ogr.1.mevcut') && el.classList.contains('bad'), '12,5 öğrenci sayılıyor');
  yaz('ogr.1.mevcut', String(me)); ok(J('R.sinirDisi').length === 0, 'düzeltilince sınır dışı yok');
  // B10
  const y = metin('#v-yardim');
  ok(!/35\.000 \/ 45\.000|\{V:/.test(y) && /açıklanan net tutardır \(36\.521,10\)\. Ocak 2028 asgari ücreti \(53\.000\)/.test(y), 'yardımda asgari ücret başlangıç değerleri');
  ok(/Eğitim ve Takviye %20, Yemek %20, Kitap-Kırtasiye %50/.test(y), 'yardımda marjlar programdan');
  const adim = Array.from(w.document.querySelectorAll('#v-yardim table')).find((t) => /Adım/.test(t.textContent)).textContent;
  ok(['Varsayımlar', 'Öğrenci', 'Norm Kadro', 'Personel', 'İşletme Giderleri', 'Fiyatlar'].every((a) => adim.includes(a)), 'yardımda altı adım');
  // B11
  ok(Array.from(w.document.querySelectorAll('#nav a')).every((a) => a.getAttribute('href')), 'menü bağlantılarına Tab ile gidilir');
  $('#nav a[data-v="personel"]').click(); ok(ev('CUR') === 'personel', 'menü çalışıyor');
  ev(`S.meta.okul = 'Son Yazı Okulu'; touch()`); w.dispatchEvent(new w.Event('pagehide'));
  ok(Object.keys(w.localStorage).some((k) => /Son Yazı Okulu/.test(w.localStorage.getItem(k))), 'sayfa kapanırken son yazılan kaydedilir');
  ok(errors.length === 0, 'hata yok ' + JSON.stringify(errors.slice(0, 3)));
  console.log(fail ? `\n${fail} test BAŞARISIZ` : '\nGİRİŞ KONTROL TESTLERİ GEÇTİ'); process.exit(fail ? 1 : 0);
}, 400);
