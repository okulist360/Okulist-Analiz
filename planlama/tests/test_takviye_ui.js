// Takviye ders yalnız ortaokulun son sınıfında (karar 09.12.2026). Sınıf kademe yapısından bulunur (Ortaokul'un son satırı). Tek paket kipinde: öbür sınıfların takviye adedi
// hesaba katılmaz, kutusu kapalı; takviyenin MEB tavanı 8. sınıfın kendi geçen yıl takviye fiyatından. Excel başvurusu ('kademe') eski kuralla.
const { JSDOM, VirtualConsole } = require('jsdom');
const fs = require('fs'), path = require('path');
const html = fs.readFileSync(path.join(__dirname, '..', 'web', 'Kayit_Ucreti_Planlama.html'), 'utf8');
const errors = [];
const vc = new VirtualConsole(); vc.on('jsdomError', (e) => errors.push('jsdomError: ' + (e.detail || e.message || e)));
const dom = new JSDOM(html, { runScripts: 'dangerously', pretendToBeVisual: true, url: 'http://localhost/', virtualConsole: vc });
const w = dom.window; w.confirm = () => true; w.alert = () => {};
const ev = (c) => w.eval(c), J = (c) => JSON.parse(ev(`JSON.stringify(${c})`));
let fail = 0; const ok = (c, m) => { if (!c) { fail++; console.log('  ✗', m); } else console.log('  ✓', m); };
const q = (s) => w.document.querySelector(s), qa = (s) => [...w.document.querySelectorAll(s)];
setTimeout(() => {
  ev(`ACT.sample();`);
  const n = ev('S.ogr.length'), t = ev('E.takviyeSinifi(S.ogr)');
  ok(ev(`S.ogr[${t}].kademe`) === 'Ortaokul' && ev(`S.ogr.slice(${t} + 1).every((r) => r.kademe !== 'Ortaokul')`) && ev(`S.ogr[${t}].ad`) === '8. Sınıf', 'takviye sınıfı kademe yapısından: Ortaokul’un son sınıfı (' + ev(`S.ogr[${t}].ad`) + ')');
  // kademe yapısı değişirse (hayali: ortaokul satırı sona eklenirse) son ortaokul satırı seçilir – adla değil
  ok(ev(`E.takviyeSinifi([{ kademe: 'İlkokul' }, { kademe: 'Ortaokul' }, { kademe: 'Ortaokul' }, { kademe: 'Lise' }])`) === 2 && ev(`E.takviyeSinifi([{ kademe: 'İlkokul' }])`) === -1, 'başka kademe düzeninde de doğru (ortaokul yoksa hiçbiri)');
  // 1) örnek veri: takviye yalnız 8. sınıfta
  const F = J('R.motor.map((o) => o.F)');
  ok(F.every((f, i) => (i === t ? f > 0 : f === 0)), 'örnek veri: yalnız 8. sınıfta takviye öğrencisi (' + F[t] + ')');
  ok(J('R.ozet.tablo.map((r) => r.takviye)').every((v, i) => (i === t ? v > 0 : v === 0)), 'ücret tablosunda takviye yalnız 8. sınıfta');
  ok(J('R.takviyeDisi').length === 0, 'örnek veride uyarı yok');
  // 2) giriş: ayrıntılı ve basit – yalnız 8. sınıfta kutu
  ev(`S.ui.ogrMod = 'ayrinti'; buildAll(); go('ogrenci')`);
  const kut = () => qa('[data-path$=".takviyeAlan"]').map((el) => Number(el.dataset.path.split('.')[1]));
  ok(JSON.stringify(kut()) === JSON.stringify([t]) && qa('#v-ogrenci td.tak-kapali').length === n - 1, 'ayrıntılı giriş: takviye kutusu yalnız 8. sınıfta, öbürleri kapalı (0)');
  ev(`S.ui.ogrMod = 'basit'; buildAll(); go('ogrenci')`);
  ok(JSON.stringify(kut()) === JSON.stringify([t]) && qa('#v-ogrenci td.tak-kapali').length === n - 1, 'basit giriş: takviye kutusu yalnız 8. sınıfta');
  // 3) kayıtlı çalışmada başka sınıfa yazılmış takviye: hesaba katılmaz, uyarı, silme düğmesi
  const once = J('[R.ozet.vok, R.motorTop.BC]');
  ev(`S.ogr[${t - 1}].takviyeAlan = 12; S.ogr[1].takviyeAlan = 5; touch(); buildAll(); go('baslangic')`);
  ok(J('[R.ozet.vok, R.motorTop.BC]').join() === once.join(), 'başka sınıfa yazılan takviye hesabı değiştirmez');
  ok(J('R.takviyeDisi').length === 2 && w.document.querySelector('#v-baslangic').textContent.indexOf('Takviye ders yalnız ortaokulun son sınıfında') >= 0, 'Başlangıç’ta uyarı: ' + J('R.takviyeDisi').join(', '));
  ok(ev(`R.V.ogSum.takviyeAlan`) === F[t], 'öğrenci tablosu toplamı yalnız sayılan adedi gösterir');
  ev(`go('ogrenci')`);
  ok(!!q('#takviyeDisiMsg [data-act="takviye-temizle"]'), 'öğrenci sayfasında uyarı + “Bu adetleri sil”');
  q('[data-act="takviye-temizle"]').click();
  ok(J('S.ogr.map((r) => r.takviyeAlan)').every((v, i) => (i === t ? v > 0 : v === null)) && !q('#takviyeDisiMsg') && J('R.takviyeDisi').length === 0, 'sil: yalnız 8. sınıf dışındaki adetler silinir, uyarı kalkar');
  // 4) takviye MEB tavanı: 8. sınıfın KENDİ geçen yıl fiyatı (elle hesap)
  ev(`S.ucret.ilan[${t}][2] = 10000; S.ucret.ilan[${t - 1}][2] = 20000; S.params.tefeTufe = 0.3; S.params.mebDiger = 1; touch();`);
  const o = J(`R.motor[${t}]`);
  ok(o.AB === 13000, '8. sınıf takviye tavanı = 10.000 × (1 + %30) = 13.000 (7. sınıfın 20.000’i değil): ' + o.AB);
  ok(o.AG <= o.AB, 'uygulanan takviye tavanı aşmaz: ' + o.AG);
  // 5) eski kural (Excel başvurusu – 'kademe'): kısıt yok, devam sınıfı kuralı aynen
  ev(`S.params.fiyatKurali = 'kademe'; S.ogr[1].takviyeAlan = 5; touch();`);
  const ok2 = J(`[R.motor[1].F, R.motor[${t}].AB, R.takviyeDisi.length]`);
  ok(ok2[0] === 5 && ok2[1] === 26000 && ok2[2] === 0, 'kademe kuralında eskisi gibi: her sınıf sayılır, tavan bir alt sınıftan (20.000 × 1,3 = 26.000)');
  ev(`S.params.fiyatKurali = 'paket'; S.ogr[1].takviyeAlan = null; touch();`);
  // 6) yıl devri: takviye adedi devretmez (eskisi gibi boş)
  ok(errors.length === 0, 'hata yok ' + JSON.stringify(errors.slice(0, 3)));
  console.log(fail ? `\n${fail} test BAŞARISIZ` : '\nTAKVİYE (YALNIZ 8. SINIF) TESTLERİ GEÇTİ');
  process.exit(fail ? 1 : 0);
}, 300);
