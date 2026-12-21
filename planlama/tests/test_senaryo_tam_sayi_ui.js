// Öğrenci sayısı senaryosunda öğrenci tam sayıdır (V.1.1.2, 21.12.2026; karar).
// Eski hesap öğrenciyi kesirli tutuyordu: 46 erkek / 2 şube, kapasite 24, +%5 → 48,3 → şube başı 24,15 > 24 → 3. şube. Şimdi her sınıf şube
// kuralından önce olağan yuvarlamayla tam sayı olur; kız / erkek ayrı sınıfta önce toplam, sonra kız yuvarlanır, erkek = toplam − kız.
// %0'da plan sayıları aynen kalır; %0 kârı plandan birleştirme tasarrufu kadar farklıysa Senaryo sonucu tablosunun altında tek satır açıklama.
// Hayali sayılarla (örnek veri üzerine elle kurulan sınıflar).
const { JSDOM, VirtualConsole } = require('jsdom');
const fs = require('fs');
const html = fs.readFileSync(require('path').join(__dirname, '..', 'web', 'Kayit_Ucreti_Planlama.html'), 'utf8');
const errors = [];
const vc = new VirtualConsole(); vc.on('jsdomError', (e) => errors.push('jsdomError: ' + (e.detail || e.message || e)));
const dom = new JSDOM(html, { runScripts: 'dangerously', pretendToBeVisual: true, url: 'http://localhost/', virtualConsole: vc });
const w = dom.window; w.confirm = () => true; w.alert = () => {};
const ev = (c) => w.eval(c); let fail = 0; const ok = (c, m) => { if (!c) { fail++; console.log('  ✗', m); } else console.log('  ✓', m); };
const q = (s) => w.document.querySelector(s);
const J = (c) => JSON.parse(ev(`JSON.stringify(${c})`));
setTimeout(() => {
  ok(errors.length === 0, 'açılışta hata yok ' + JSON.stringify(errors.slice(0, 3)));
  ev(`ACT.sample(); go('senaryo')`);
  // 5. sınıf (ortaokul): 20 kız / 1 şube + 46 erkek / 2 şube; 2. sınıf (ilkokul): 46 öğrenci / 2 şube; kapasite 24, birleştirme eşiği 12
  ev(`S.params.cinsiyetAyri = 1; [6, 7, 8].forEach((j) => { S.ogr[j].kiz = 0; S.ogr[j].kizSube = null; });
      S.ogr[5].yen = [66,0,0,0,0]; S.ogr[5].yeni = [0,0,0,0,0]; S.ogr[5].mevcut = 66; S.ogr[5].sube = 3; S.ogr[5].kiz = 20; S.ogr[5].kizSube = 1;
      S.ogr[2].yen = [46,0,0,0,0]; S.ogr[2].yeni = [0,0,0,0,0]; S.ogr[2].mevcut = 46; S.ogr[2].sube = 2;
      S.params.subeKap = 24; S.params.subeBirles = 12; S.params.subeKapat = 8; S.params.senDelta = 0.05; touch();`);
  const a = J('R.senaryoAt(0.05)');
  ok(a.sinifOgr[5] === 69 && a.kizOgr[5] === 21 && a.sinif[5].senSube === 3 && a.sinif[5].durum === 'Değişmedi',
    '(a) 46 erkek / 2 şube, +%5 → 48 erkek (69 − 21 kız), şube 2 + 1 kız şube kalır: ' + JSON.stringify([a.sinifOgr[5], a.kizOgr[5], a.sinif[5].senSube, a.sinif[5].durum]));
  ok(a.sinifOgr[2] === 48 && a.sinif[2].senSube === 2, '(a) ilkokul 46 / 2 şube, +%5 → 48 öğrenci, şube 2 kalır: ' + JSON.stringify([a.sinifOgr[2], a.sinif[2].senSube]));
  ev(`S.ogr[5].yen = [68,0,0,0,0]; S.ogr[5].mevcut = 68; S.ogr[2].yen = [48,0,0,0,0]; S.ogr[2].mevcut = 48; touch();`);
  const b = J('R.senaryoAt(0.05)');
  ok(b.sinifOgr[5] === 71 && b.kizOgr[5] === 21 && b.sinif[5].senSube === 4 && b.sinif[5].durum === 'Şube açıldı (3 → 4)',
    '(b) 48 erkek / 2 şube, +%5 → 50 erkek → 3. erkek şube açılır: ' + JSON.stringify([b.sinifOgr[5], b.kizOgr[5], b.sinif[5].senSube, b.sinif[5].durum]));
  ok(b.sinifOgr[2] === 50 && b.sinif[2].senSube === 3, '(b) ilkokul 48 / 2 şube, +%5 → 50 öğrenci → 3. şube: ' + JSON.stringify([b.sinifOgr[2], b.sinif[2].senSube]));
  // (c) her değişimde: sayılar tam, kız ≤ toplam (erkek = toplam − kız ≥ 0), toplam = sınıfların toplamı, ekrandaki sınıf sayısı aynı
  const dl = [-0.2, -0.15, -0.1, -0.07, -0.05, -0.03, 0.03, 0.05, 0.07, 0.1, 0.13];
  const c = dl.map((d) => { const x = J(`R.senaryoAt(${d})`); return { d, tam: x.sinifOgr.every(Number.isInteger) && x.kizOgr.every(Number.isInteger),
    kiz: x.kizOgr.every((k, j) => k >= 0 && k <= x.sinifOgr[j]), top: x.ogr === x.sinifOgr.reduce((s, v) => s + v, 0),
    ekran: x.sinif.every((s, j) => s.senOgr === x.sinifOgr[j]) }; });
  ok(c.every((x) => x.tam && x.kiz && x.top && x.ekran), '(c) her değişimde öğrenci tam sayı, kız + erkek = sınıf toplamı, toplam = sınıfların toplamı: ' + JSON.stringify(c.filter((x) => !(x.tam && x.kiz && x.top && x.ekran))));
  // gelir ve değişken gider aynı tam sayılarla: sınıfın net geliri plan payı × (senaryo öğrenci ÷ plan öğrenci)
  const g = J(`(function () { const x = R.senaryoAt(0.05), M = R.motor, ogr = R.og.map((o) => o.R);
    const net = M.reduce((s, m, j) => s + (ogr[j] > 0 ? (m.BA - m.BG - m.BH) * x.sinifOgr[j] / ogr[j] : 0), 0);
    return { fark: Math.abs(net - x.net), deg: Math.abs(x.degisken - R.senaryo.plan.degisken * x.ogr / R.ogrToplam) }; })()`);
  ok(g.fark < 0.01 && g.deg < 0.01, 'gelir ve değişken gider tam sayılı öğrenciyle hesaplanır: ' + JSON.stringify(g));
  // (d) %0: öğrenci sayıları plandakiyle birebir
  const d0 = J('R.senaryoAt(0)'), plan = J('R.og.map((o) => o.R)');
  ok(JSON.stringify(d0.sinifOgr) === JSON.stringify(plan) && d0.ogr === J('R.ogrToplam') && Math.abs(d0.net - J('R.ozet.netOgr')) < 1e-6,
    '(d) %0 → sınıf sayıları, toplam ve net gelir planla aynı');
  // ekrandaki toplam: tam sayı, sınıfların toplamı
  ev(`go('senaryo')`);
  ok(q('[data-p="senaryo.ogr"]') && q('[data-p="senaryo.ogr"]').textContent.trim() === ev('fmt(R.senaryo.ogr, "int")') && Number.isInteger(ev('R.senaryo.ogr')),
    'Senaryolar tablosundaki öğrenci toplamı yuvarlanmış sayıların toplamı (' + q('[data-p="senaryo.ogr"]').textContent.trim() + ')');
  // (e) açıklama satırı: %0'da birleştirme varsa görünür, tutar = %0 kârı − plan kârı; birleştirme yoksa görünmez
  ev(`S.ogr[3].yen = [20,0,0,0,0]; S.ogr[3].yeni = [0,0,0,0,0]; S.ogr[3].mevcut = 20; S.ogr[3].sube = 2; S.params.senDelta = 0; touch(); go('senaryo')`);
  const sf = ev('R.senaryo.sifirFark'), el = q('#senSifir');
  ok(sf > 0 && Math.abs(sf - (ev('R.senaryoAt(0).kar') - ev('R.senaryo.plan.kar'))) < 1e-6 && el && el.style.display === ''
    && el.textContent.indexOf('birleştirme eşiğinin altında') >= 0 && el.textContent.indexOf('(' + ev(`fmt(${sf}, 'int')`) + ' TL)') >= 0,
    '(e) %0 satırı açıklaması birleştirme varken görünür, tutar doğru: ' + (el ? el.textContent : 'yok'));
  ev(`S.params.senDelta = -0.05; touch(); go('senaryo')`);
  ok(q('#senSifir').style.display === 'none', '(e) değişim %0 değilken açıklama görünmez');
  ev(`S.params.senDelta = 0; S.params.subeBirles = 1; touch(); go('senaryo')`);
  ok(Math.abs(ev('R.senaryo.sifirFark')) < 0.5 && q('#senSifir').style.display === 'none', '(e) birleştirme yokken (%0 kârı = plan kârı) açıklama görünmez');
  // senaryoyu kullanan öbür ekranlar aynı tam sayıları görür
  ev(`S.params.subeBirles = 12; S.params.senYuksek = 0.05; touch(); go('pano'); go('yonetim')`);
  const uc = J('R.senaryo.uc');
  ok(uc.every((u) => Number.isInteger(u.ogr)) && uc[2].ogr === J('R.senaryoAt(0.05).ogr'), 'Pano / Yönetim Özeti olasılıkları tam sayılı öğrenciyle: ' + JSON.stringify(uc.map((u) => u.ogr)));
  ok(errors.length === 0, 'tüm testlerde hata yok ' + JSON.stringify(errors.slice(0, 3)));
  console.log(fail ? 'BAŞARISIZ: ' + fail : 'SENARYO TAM SAYI TESTLERİ GEÇTİ'); process.exit(fail ? 1 : 0);
}, 500);
