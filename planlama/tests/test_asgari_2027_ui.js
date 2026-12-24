// Açıklanan 2027 asgari ücreti (karar 24.12.2026: brüt 42.966,00 TL, net 36.521,10 TL). Veriler HAYALİDİR.
//  A) yeni çalışma: net girişten brüt, SGK tavanı, damga ve gelir vergisi istisnaları (elle hesap)
//  B) asgari ücretli bir personelin ve SGK tavanını aşan bir personelin bordrosu (elle hesap)
//  C) kayıtlı çalışma kendi değeriyle kalır; bilgi satırı, “2027 asgari ücretini uygula”, kayıtlı değeri koruma düğmesi
//  D) Varsayımlar notu, yıl devri, başka bütçe yılı, örnek veri, Sıfırla
const { JSDOM, VirtualConsole } = require('jsdom');
const fs = require('fs'), path = require('path');
const html = fs.readFileSync(path.join(__dirname, '..', 'web', 'Kayit_Ucreti_Planlama.html'), 'utf8');
let fail = 0; const ok = (c, m) => { if (!c) { fail++; console.log('  ✗', m); } else console.log('  ✓', m); };
const errors = [];
const vc = new VirtualConsole(); vc.on('jsdomError', (e) => errors.push(String(e.detail || e.message || e)));
const w = new JSDOM(html, { runScripts: 'dangerously', pretendToBeVisual: true, url: 'http://localhost/', virtualConsole: vc }).window;
w.confirm = () => true; w.alert = () => {};
const ev = (c) => w.eval(c), J = (c) => JSON.parse(w.eval(`JSON.stringify(${c})`));
const y = (a, b) => Math.abs(a - b) < 0.006;
const msg = (s) => ev(`$('${s}') ? $('${s}').textContent : ''`);
setTimeout(() => {
  console.log('A) türeyen değerler');
  const t = J('R.derived.tk');
  ok(ev('S.params.asgOcak1') === 36521.1 && y(t[0].asgNet, 36521.10) && y(t[0].asgBrut, 42966), 'net 36.521,10 → brüt 42.966,00 (42.966 × 0,85)');
  ok(y(t[0].tavan, 386694), 'SGK tavanı 9 × 42.966 = 386.694,00');
  ok(y(t[0].dvIst, 326.11), 'damga vergisi istisnası 42.966 × %0,759 = 326,11');
  // 2027 dilimi 240.000 (tahmin): Ocak–Haziran 36.521,10 × %15 = 5.478,17; Temmuz 5.478,17 + 15.647,70 × %5 = 6.260,55; Ağustos'tan sonra × %20 = 7.304,22
  ok(y(t[0].gvIst, 5478.165) && y(t[6].gvIst, 6260.55) && y(t[7].gvIst, 7304.22), 'gelir vergisi istisnası 5.478,17 / 6.260,55 / 7.304,22');
  ok(y(t.slice(0, 12).reduce((a, r) => a + r.gvIst, 0), 75650.64), 'yıllık istisna 240.000 × %15 + 198.253,20 × %20 = 75.650,64');
  ok(ev('S.params.asgOcak0') === 28075.5 && ev('S.params.asgOcak2') === 53000, '2026 ve 2028 değerleri aynı');

  console.log('B) bordro');
  ev(`S.params.maasEk = 0; [0, 1].forEach((i) => Object.assign(S.personel[i], { ad: 'Hayali ' + i, sinif: S.params.sinif[0].ad, tur: 'Kadrolu', emekli: null,
    zamAyiOverride: 'Ocak', mevcutNet: 28075.5, yeniNetOverride: i ? 400000 : 36521.1, ekDers: null, nobet: null, takviyeSaat: null, digerEk: null })); touch();`);
  const a = J('R.bordro[0].filter((r) => r.b >= 9 && r.b <= 12)'), b = J('R.bordro[1].filter((r) => r.b >= 9 && r.b <= 12)');
  ok(a.length === 4 && a.every((r) => y(r.G, 36521.10) && y(r.R, 42966) && y(r.S, 6444.90) && y(r.V, 0) && y(r.W, 0)), 'asgari ücretli: brüt 42.966,00, SGK işçi 6.444,90, vergi 0, net 36.521,10');
  ok(a.every((r) => y(r.Z, 9345.105) && y(r.AA, 52311.105)), 'işveren payı 42.966 × %21,75 = 9.345,11; işveren maliyeti 52.311,11');
  ok(b.every((r) => r.R > 386694 && y(r.S, 58004.10) && y(r.Z, 84105.945)), 'tavanı aşan maaş: SGK işçi 386.694 × %15 = 58.004,10; işveren 386.694 × %21,75 = 84.105,95');
  ok(b.every((r) => Math.abs(r.Y) < 0.01), 'tavanı aşan maaşta netten brüt sağlaması');

  console.log('C) kayıtlı çalışma');
  ok(!msg('#asgariMsg'), 'yeni çalışmada bilgi satırı yok');
  const kayit = `(() => { const s = JSON.parse(JSON.stringify(S)); s.params.asgOcak1 = 36500; s.params.asgOcak2 = 50000; delete s.ui; loadObj(s); buildAll(); })()`;
  ev(kayit);
  ok(ev('S.params.asgOcak1') === 36500, 'kayıtlı 36.500 kendiliğinden değişmez');
  let m = msg('#asgariMsg');
  ok(/2027 asgari ücreti açıklandı/.test(m) && m.includes('36.521,10') && m.includes('42.966,00') && m.includes('36.500,00'), 'bilgi satırı: ' + m.replace(/\s+/g, ' ').slice(0, 160));
  ok(!msg('#tahminMsg').includes('36.521') && msg('#tahminMsg').includes('53.000'), 'güncel tahminler uyarısı açıklanan değeri içermez, 2028 tahminini içerir');
  w.document.querySelector('[data-act="asgari-uygula"]').click();
  ok(ev('S.params.asgOcak1') === 36521.1 && ev('S.params.asgOcak2') === 50000 && !msg('#asgariMsg') && y(ev('R.derived.tk[0].asgBrut'), 42966), 'düğme yalnız 2027 değerini yazar, satır kalkar');
  ev(kayit); w.document.querySelector('[data-act="asgari-kapat"]').click();
  ok(ev('S.params.asgOcak1') === 36500 && !msg('#asgariMsg'), '“Bu çalışmadaki kalsın”: değer aynı, satır kalkar');

  console.log('D) not, yıl devri, örnek veri, Sıfırla');
  ok(/Açıklanan asgari ücret \(2027\): net 36\.521,10 TL, brüt 42\.966,00 TL; SGK tavanı 386\.694,00 TL/.test(msg('#asgariNot')), 'Varsayımlar notu');
  ev(`S = yearRollover(S, R); S.ui = {}; buildAll(); touch();`);
  ok(ev('S.meta.butceYili') === 2028 && ev('asgariAlan()') === 'asgOcak0' && msg('#asgariMsg').includes('36.500,00'), 'yıl devrinden sonra 2027 değeri “şu an geçerli” kutusundadır');
  w.document.querySelector('[data-act="asgari-uygula"]').click();
  ok(ev('S.params.asgOcak0') === 36521.1, 'düğme o kutuya yazar');
  ev(`S.meta.butceYili = 2030; buildAll();`);
  ok(ev('asgariAlan()') === null && !msg('#asgariMsg'), '2027 değeri kullanılmayan bütçe yılında satır çıkmaz');
  ev('ACT.sample();');
  ok(ev('S.params.asgOcak1') === 36521.1 && !msg('#asgariMsg'), 'örnek veride açıklanan değer');
  ev('S.params.asgOcak1 = 30000; ACT.reset();');
  ok(ev('S.params.asgOcak1') === 36521.1, 'Sıfırla açıklanan değerle başlatır');
  ok(!errors.length, 'hata yok ' + JSON.stringify(errors.slice(0, 2)));
  console.log(fail ? `\n${fail} test BAŞARISIZ` : '\n2027 ASGARİ ÜCRET TESTLERİ GEÇTİ');
  process.exit(fail ? 1 : 0);
}, 300);
