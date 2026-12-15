// Ortaokulda kız ve erkek ayrı şube (istek 02.12.2026). Elle hesaplanmış örnekler:
//  A) seçenek kapalı: hesap birebir eskisi gibi; açılınca ortaokul dışındaki hiçbir şey değişmez
//  B) 5. sınıf 30 öğrenci (15 kız, 15 erkek), 2 şube, birleştirme eşiği 18: ayrımsız “birleştirme” önerilir; ayrımda “Uygun” (kız / erkek birleşmez)
//  C) norm kadro: ortaokul D. Eğitimi saati kız şubelerinde Hanım, erkek şubelerinde Erkek öğretmene; toplam değişmez
//  D) kız şube boşsa öğrenci oranıyla; tek şubede iki cinsiyet varsa kontrol uyarısı; ekran
const { JSDOM, VirtualConsole } = require('jsdom');
const fs = require('fs');
const html = fs.readFileSync(require('path').join(__dirname, '..', 'web', 'Kayit_Ucreti_Planlama.html'), 'utf8');
const errors = [];
const vc = new VirtualConsole(); vc.on('jsdomError', (e) => errors.push('jsdomError: ' + (e.detail || e.message || e)));
const dom = new JSDOM(html, { runScripts: 'dangerously', pretendToBeVisual: true, url: 'http://localhost/', virtualConsole: vc });
const w = dom.window; w.confirm = () => true; w.alert = () => {};
const ev = (c) => w.eval(c), J = (c) => JSON.parse(w.eval(`JSON.stringify(${c})`));
let fail = 0; const ok = (c, m) => { if (!c) { fail++; console.log('  ✗', m); } else console.log('  ✓', m); };
const q = (s) => w.document.querySelector(s);
setTimeout(() => {
  ok(errors.length === 0, 'açılışta hata yok ' + JSON.stringify(errors.slice(0, 3)));
  ev(`ACT.sample(); S.ui.ogrMod = 'ayrinti'; S.params.subeKap = 30; S.params.subeBirles = 18; S.params.subeKapat = 10; S.params.senDelta = 0;
      S.ogr[5].yen = [30,0,0,0,0]; S.ogr[5].yeni = [0,0,0,0,0]; S.ogr[5].mevcut = 30; S.ogr[5].sube = 2; S.ogr[5].kiz = 15; S.ogr[5].kizSube = null;
      S.params.cinsiyetAyri = 0; [6, 7, 8].forEach((j) => { S.ogr[j].kiz = 0; S.ogr[j].kizSube = null; }); touch();`);   // 11.12.2026: örnek veride seçenek açık, 6–8'de kız sayısı var; bu test kapalıdan ve 6–8 “kız yok”tan (0) başlar
  const DE = ev(`S.norm.gorevler.findIndex((g) => g.ad === 'D. Eğitimi Öğretmeni Erkek')`), DH = ev(`S.norm.gorevler.findIndex((g) => g.ad === 'D. Eğitimi Öğretmeni Hanım')`);
  const satir = ev(`S.norm.cizelge.findIndex((c, i) => i < PLAN_LIB_DATA.courses.length && PLAN_LIB_DATA.courses[i] === 'D. Eğitimi')`);

  console.log('A) seçenek kapalı');
  const kapali = J('{ norm: R.norm.rows.map((r) => [r.Q, r.R, r.S]), sen: R.senaryo.sinif, kar: R.ozet.vok, cins: R.cins.aktif }');
  ok(ev('S.params.cinsiyetAyri') === 0 && kapali.cins === false && ev(`S.norm.cizelge[${satir}].okutan3E`) === 'D. Eğitimi Öğretmeni Erkek', 'seçenek kapalı; D. Eğitimi satırında erkek şube okutanı hazır (D. Eğitimi Öğretmeni Erkek)');
  ok(kapali.sen[5].oneri === 'Birleştirme önerilir' && kapali.sen[5].kuralSube === 1, 'ayrımsız: 5. sınıf 2 şube × 15 öğrenci → birleştirme önerilir (eşik 18)');

  console.log('B) kız ve erkek ayrı şube');
  ev(`S.params.cinsiyetAyri = 1; touch();`);
  const c5 = J('R.cins.satir[5]'), s5 = J('R.senaryo.sinif[5]');
  ok(c5.kiz === 15 && c5.erkek === 15 && c5.kizSube === 1 && c5.erkekSube === 1 && c5.kizBasi === 15 && c5.erkekBasi === 15, '5. sınıf: 15 kız / 15 erkek, kız şube boş → oranla 1 + 1');
  ok(s5.oneri === 'Uygun' && s5.kuralSube === 2, 'ayrımda birleştirme önerilmez (kız ve erkek şubesi birleşmez), kural şubesi 2');
  ok(J('R.senaryo.sinif').every((x, j) => j === 5 || j < 5 ? JSON.stringify(x) === JSON.stringify(kapali.sen[j]) || j >= 5 : true), 'ilkokul ve anaokulu satırları değişmez');

  console.log('C) norm kadro – D. Eğitimi');
  const saat = J(`R.norm.cizelge[${satir}].saat`), sube = J('R.og.map((o) => o.sube)'), ks = J('R.cins.satir.map((x) => x ? x.kizSube : 0)');
  let hanim = 0, erkek = 0, top = 0;
  for (let j = 5; j <= 8; j++) { hanim += saat[j] * ks[j]; erkek += saat[j] * (sube[j] - ks[j]); top += saat[j] * sube[j]; }
  const acik = J('R.norm.rows.map((r) => [r.Q, r.R, r.S])');
  const ozelErkek = J(`S.norm.cizelge.filter((c, i) => i !== ${satir} && (c.okutan3 === 'D. Eğitimi Öğretmeni Erkek' || c.okutan3E === 'D. Eğitimi Öğretmeni Erkek')).length`);
  ok(acik[DH][2] === kapali.norm[DH][2] - top + hanim, `Hanım ortaokul saati: ${kapali.norm[DH][2]} − ${top} (D. Eğitimi tamamı) + ${hanim} (kız şubeleri) = ${acik[DH][2]}`);
  ok(acik[DE][2] === kapali.norm[DE][2] + erkek, `Erkek ortaokul saati: ${kapali.norm[DE][2]} + ${erkek} (erkek şubeleri) = ${acik[DE][2]} (öbür dersleri: ${ozelErkek})`);
  ok(acik[DH][1] === kapali.norm[DH][1] && acik[DE][1] === kapali.norm[DE][1] && acik[DH][0] === kapali.norm[DH][0], 'ilkokul ve anaokulu saatleri değişmez (ilkokulda Hanım öğretmen)');
  ok(acik[DH][2] + acik[DE][2] === kapali.norm[DH][2] + kapali.norm[DE][2], 'iki görevin toplam saati değişmez');

  console.log('D) kız şube elle, tek şube uyarısı, ekran');
  ev(`S.ogr[6].yen = [40,0,0,0,0]; S.ogr[6].yeni = [0,0,0,0,0]; S.ogr[6].mevcut = 40; S.ogr[6].sube = 3; S.ogr[6].kiz = 10; S.ogr[6].kizSube = null; touch();`);
  ok(J('R.cins.satir[6].kizSube') === 1 && J('R.cins.satir[6].erkekSube') === 2, '6. sınıf 10 kız / 30 erkek, 3 şube, kız şube boş → 1 kız + 2 erkek şube (en kalabalık şube 15; 2 + 1 olsa 30)');
  ev(`S.ogr[6].kizSube = 2; touch();`);
  ok(J('R.cins.satir[6].kizSube') === 2 && J('R.cins.satir[6].erkekSube') === 1 && J('R.cins.satir[6].erkekBasi') === 30, 'kız şube elle 2 yazılınca erkek şube 1, erkek şube başı 30');
  const k0 = ev(`R.ozet.kontrol.filter((k) => k.ad.indexOf('Kız ve erkek ayrı şubede') >= 0)[0].v`);
  ev(`S.ogr[7].yen = [20,0,0,0,0]; S.ogr[7].yeni = [0,0,0,0,0]; S.ogr[7].mevcut = 20; S.ogr[7].sube = 1; S.ogr[7].kiz = 8; S.ogr[7].kizSube = null; touch();`);
  ok(ev(`R.ozet.kontrol.filter((k) => k.ad.indexOf('Kız ve erkek ayrı şubede') >= 0)[0].v`) === k0 + 1, 'tek şubede kız ve erkek öğrenci varsa kontrol uyarısı');
  ev(`go('ogrenci')`);
  ok(!!q('#cins-kart') && q('#cins-kart .cins-alan').style.display === '' && q('[data-path="ogr.5.kiz"]') && !q('[data-path="ogr.2.kiz"]'), 'Öğrenci ekranında kart; yalnız ortaokul sınıflarında kız öğrenci alanı');
  ev(`go('norm')`);
  ok(!!q('[data-path="norm.cizelge.0.okutan3E"]') && q('th.cins-alan').style.display === '', 'Norm Kadro’da “Okutan (Ortaokul erkek şube)” sütunu görünür');
  ev(`S.params.cinsiyetAyri = 0; touch(); go('norm')`);
  ok(q('th.cins-alan').style.display === 'none' && JSON.stringify(J('R.norm.rows.map((r) => [r.Q, r.R, r.S])')) !== JSON.stringify(acik), 'kapatınca sütun gizlenir ve hesap ayrımsız hâline döner');
  ok(ev(`(function () { const x = clone(S); delete x.params.cinsiyetAyri; x.norm.cizelge.forEach((c) => { delete c.okutan3E; }); const y = kayittanYukle(x); return y.params.cinsiyetAyri === 1 && y.norm.cizelge[${satir}].okutan3E === 'D. Eğitimi Öğretmeni Erkek'; })()`), 'eski kayıt: seçenek işaretli açılır (karar 11.12.2026), erkek şube okutanı varsayılandan gelir');
  ok(errors.length === 0, 'hata yok ' + JSON.stringify(errors.slice(0, 3)));
  console.log(fail ? `\n${fail} test BAŞARISIZ` : '\nKIZ / ERKEK ŞUBE TESTLERİ GEÇTİ');
  process.exit(fail ? 1 : 0);
}, 300);
