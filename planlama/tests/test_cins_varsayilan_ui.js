// Ortaokulda kız ve erkek ayrı şube varsayılan işaretli (karar 11.12.2026): kayıtlı çalışmalar da işaretlenir;
// kız sayısı boşken hesap değişmez, uyarı çıkar; örnek veri 4 şube: 2 kız + 2 erkek.
// Elle: 75 öğrenci, 36 kız / 39 erkek, 4 şube (2 kız + 2 erkek) → kız şube başı 36 / 2 = 18, erkek 39 / 2 = 19,5.
const { JSDOM, VirtualConsole } = require('jsdom');
const fs = require('fs'), path = require('path');
const html = fs.readFileSync(path.join(__dirname, '..', 'web', 'Kayit_Ucreti_Planlama.html'), 'utf8');
const errors = [];
const vc = new VirtualConsole(); vc.on('jsdomError', (e) => errors.push('jsdomError: ' + (e.detail || e.message || e)));
const dom = new JSDOM(html, { runScripts: 'dangerously', pretendToBeVisual: true, url: 'http://localhost/', virtualConsole: vc });
const w = dom.window; w.confirm = () => true; w.alert = () => {};
const ev = (c) => w.eval(c), J = (c) => JSON.parse(ev(`JSON.stringify(${c})`));
let fail = 0; const ok = (c, m) => { if (!c) { fail++; console.log('  ✗', m); } else console.log('  ✓', m); };
const q = (s) => w.document.querySelector(s);
setTimeout(() => {
  ok(ev('DEFAULTS.params.cinsiyetAyri') === 1 && ev('DEFAULTS.params.cinsSurum') === 2, 'yeni çalışma: seçenek işaretli');
  ev(`ACT.sample(); go('baslangic')`);
  const orta = J('S.ogr.map((o, j) => [j, o.kademe]).filter((x) => x[1] === "Ortaokul").map((x) => x[0])');
  ok(ev('S.params.cinsiyetAyri') === 1 && orta.length === 4, 'örnek veri: seçenek işaretli, 4 ortaokul sınıfı');
  const sat = J(`R.cins.satir`);
  ok(orta.every((j) => ev(`R.og[${j}].R`) === 75 && ev(`R.og[${j}].sube`) === 4 && sat[j].kiz === 36 && sat[j].erkek === 39
    && sat[j].kizSube === 2 && sat[j].erkekSube === 2 && sat[j].kizBasi === 18 && sat[j].erkekBasi === 19.5),
    'örnek veri: 75 öğrenci, 4 şube; kız 36 / 2 şube = 18, erkek 39 / 2 şube = 19,5');
  ok(!q('#cinsMsg') && J('R.cins.kizBos').length === 0, 'örnek veride not ve “kız sayısını girin” uyarısı yok');
  // kız sayısı boş → hesap seçenek kapalıymış gibi (norm kadro, şube, özet birebir)
  ev(`for (const j of ${JSON.stringify(orta)}) { S.ogr[j].kiz = null; S.ogr[j].kizSube = null; } S.params.cinsiyetAyri = 0; touch();`);
  const ozetJ = () => { const o = J('R.ozet'); o.kontrol = o.kontrol.filter((k) => !k.bilgi); return o; };      // bilgi satırı (isteğe bağlı boş kutu sayısı) dışında
  const kapali = { norm: J('R.norm'), ozet: ozetJ(), og: J('R.og') };
  ev(`S.params.cinsiyetAyri = 1; touch(); go('baslangic')`);
  ok(JSON.stringify(J('R.norm')) === JSON.stringify(kapali.norm) && JSON.stringify(ozetJ()) === JSON.stringify(kapali.ozet)
    && JSON.stringify(J('R.og')) === JSON.stringify(kapali.og), 'kız sayısı boşken seçenek açık = kapalı: norm kadro, şube ve özet birebir');
  ok(q('#v-baslangic').textContent.indexOf('kız öğrenci sayısını girin: 5. Sınıf, 6. Sınıf, 7. Sınıf, 8. Sınıf') >= 0, 'Başlangıç: “kız öğrenci sayısını girin” uyarısı');
  // bilerek 0: kız yok (hepsi erkek; uyarı yok)
  ev(`S.ogr[${orta[0]}].kiz = 0; touch(); go('baslangic')`);
  const s0 = J(`R.cins.satir[${orta[0]}]`);
  ok(s0.kiz === 0 && s0.erkek === 75 && s0.erkekSube === 4 && !J('R.cins.kizBos').includes(orta[0])
    && q('#v-baslangic').textContent.indexOf('girin: 6. Sınıf, 7. Sınıf, 8. Sınıf') >= 0, 'bilerek 0 yazılan sınıf “kız yok” sayılır, uyarıdan çıkar');
  // kayıtlı çalışma: işaretsiz → bir kez işaretlenir + not; sonradan bilerek Hayır → korunur
  const eski = J('S'); eski.params.cinsiyetAyri = 0; delete eski.params.cinsSurum;
  ev(`loadObj(${JSON.stringify(eski)}); go('baslangic')`);
  ok(ev('S.params.cinsiyetAyri') === 1 && ev('S.params.cinsSurum') === 2 && !!q('#cinsMsg'), 'kayıtlı işaretsiz çalışma: bir kez işaretlenir, Başlangıç’ta not');
  ev(`S.params.cinsiyetAyri = 0; touch();`);
  ev(`loadObj(${JSON.stringify(J('S'))}); go('baslangic')`);
  ok(ev('S.params.cinsiyetAyri') === 0 && !q('#cinsMsg'), 'sonradan bilerek “Hayır” yapılırsa yeniden işaretlenmez');
  const cokEski = J('S'); delete cokEski.params.cinsiyetAyri; delete cokEski.params.cinsSurum;
  ev(`loadObj(${JSON.stringify(cokEski)}); go('baslangic')`);
  ok(ev('S.params.cinsiyetAyri') === 1 && !!q('#cinsMsg'), 'seçeneği hiç olmayan eski kayıt: işaretlenir, not çıkar');
  const isaretli = J('S'); isaretli.params.cinsiyetAyri = 1; delete isaretli.params.cinsSurum;
  ev(`loadObj(${JSON.stringify(isaretli)}); go('baslangic')`);
  ok(ev('S.params.cinsiyetAyri') === 1 && !q('#cinsMsg'), 'zaten işaretli kayıt: not çıkmaz');
  ok(errors.length === 0, 'hata yok ' + JSON.stringify(errors.slice(0, 3)));
  console.log(fail ? `\n${fail} test BAŞARISIZ` : '\nKIZ / ERKEK VARSAYILAN TESTLERİ GEÇTİ');
  process.exit(fail ? 1 : 0);
}, 300);
