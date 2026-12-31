// V.1.2'de kaydedilmiş çalışma bu sürümde de aynı sonuçla açılır (kuruşu kuruşuna): örnek veriden rastgele üretilen 240 çalışma. Beklenen değerler V.1.2'nin kendi
// sayfasıyla bir kez üretildi (fixtures/v12_sonuclar.json) ve elle değiştirilmez. Yeniden üretme: node tests/test_kayitli_v12_ui.js --uret <V.1.2 sayfası>. Veriler HAYALİDİR.
const { JSDOM, VirtualConsole } = require('jsdom');
const fs = require('fs'), path = require('path');
const URET = process.argv[2] === '--uret' ? process.argv[3] : null, DOSYA = path.join(__dirname, 'fixtures', 'v12_sonuclar.json');
const html = fs.readFileSync(URET || path.join(__dirname, '..', 'web', 'Kayit_Ucreti_Planlama.html'), 'utf8');
let fail = 0; const ok = (c, m) => { if (!c) { fail++; console.log('  ✗', m); } else console.log('  ✓', m); };
const hata = [], vc = new VirtualConsole(); vc.on('jsdomError', (e) => hata.push(String(e.detail || e.message || e)));
const w = new JSDOM(html, { runScripts: 'dangerously', pretendToBeVisual: true, url: 'http://localhost/', virtualConsole: vc }).window; w.confirm = () => true; w.alert = () => {}; w.scrollTo = () => {};
const ev = (c) => w.eval(c), J = (c) => JSON.parse(ev(`JSON.stringify(${c})`));

// n. çalışma: aynı n her zaman aynı çalışmayı verir
const GOREV = [[], [{ id: 'g1', ad: 'Hayali görev', katsayi: 2 }], [{ id: 'g1', ad: 'Hayali görev', katsayi: 1 }, { id: 'g2', ad: 'Hayali ikinci görev', katsayi: 3 }]];
function calisma(taban, n) {
  let t = 7919 * (n + 1); const r = () => (t = (t * 1103515245 + 12345) % 2147483648) / 2147483648, sec = (...a) => a[Math.floor(r() * a.length)]; for (let i = 0; i < 5; i++) r();
  const s = JSON.parse(taban), P = s.params;
  Object.assign(P, { atolyeOkutan: sec('ekders', 'ogretmen'), kulupGrup: sec(null, null, 8, 10), atolyeKatsayi: sec(null, 3), gorevDisi: JSON.parse(JSON.stringify(sec(...GOREV))), maasEk: sec(0, 0, 0.1), odenekNet: sec(null, 10000), cinsiyetAyri: sec(null, 1) || P.cinsiyetAyri });
  [['bursKurali', 'toplam'], ['indirimKurali', 'sinirla'], ['ogrTabanKurali', 'toplam'], ['birimKurali', 'hesapla'], ['dilimKurali', 'enflasyon'], ['tahsilKurali', 'kkeg']].forEach(([k, v]) => { P[k] = sec(v, v, null, 'kalsin'); if (k === 'dilimKurali' && P[k] === 'kalsin') P[k] = 'asgari'; });
  P.enflasyon = sec(0.2, 0.295, 0.35); P.enflasyon2 = sec(null, 0.25, 0.4);
  s.norm.gorevler.forEach((g) => { if (g.yontem === 'Ders saati' && r() < 0.5) g.kapatma = sec('Ek ders', 'Yeni kadro'); });
  s.ogr.forEach((o) => { if (r() < 0.3 && typeof o.yeni[0] === 'number') o.yeni[0] += sec(3, 8, 15); });
  const kira = sec('Brüte dahil', 'Hariç', null), gv = P.gorevDisi.length && r() < 0.7;
  s.personel.forEach((p) => {
    if (!p.ad) return; const x = Math.floor(r() * 12);
    if (kira && (x === 1 || x === 5)) Object.assign(p, { kira: sec(12000, 20000, 35000), kiraAy: sec('Mart', 'Eylül'), kiraBrut: kira });
    if (x === 2) p.calismaOran = 0.5; if (x === 3) p.basAy = 'Şubat'; if (x === 4) p.emekli = 'Emekli';
    if (gv && x < 6) { p.gorevSaat = { g1: sec(1, 2, 4) }; if (P.gorevDisi[1] && r() < 0.4) p.gorevSaat.g2 = 1; }
  });
  return s;
}
const SAYI = 240, OZET = ['brut', 'indirim', 'kdv', 'netOgr', 'diger', 'topGelir', 'personel', 'normAcik', 'isletme', 'topGider', 'vok', 'hedefVok', 'fark', 'kv', 'vsk'];
// sonuç: özet, görev görev norm açığı, sınıf sınıf ücretler, nakit toplamları
w.eval(`window.__sonuc = (r) => { const y = (x) => (typeof x === 'number' && isFinite(x) ? Math.round(x * 100) / 100 : 0); return [${JSON.stringify(OZET)}.map((k) => y(r.ozet[k])),
  r.norm.rows.map((x) => y(x.P)), r.motor.map((o) => ['R', 'Y', 'AG', 'AO', 'AW'].map((k) => y(o[k]))).flat(), ['net', 'sgk', 'muhtasar', 'norm', 'ekDers', 'kdvOdeme', 'netAkis', 'donemBasi'].map((k) => y(r.nakit.toplam[k])), [y(r.personelToplam.Y), y(r.ekDers.toplam)]]; }`);
const ac = (s) => { w.__j = JSON.stringify(s); return J('__sonuc(E.compute(kayittanYukle(JSON.parse(window.__j))))'); };
setTimeout(() => {
  if (URET) {
    ev('ACT.sample()'); const taban = ev('JSON.stringify(S)'), sonuc = [];
    for (let n = 0; n < SAYI; n++) sonuc.push(ac(calisma(taban, n)));
    fs.writeFileSync(DOSYA, '{"taban":' + taban + ',\n"sonuc":[\n' + sonuc.map((x) => JSON.stringify(x)).join(',\n') + '\n]}\n'); console.log('yazıldı', SAYI); process.exit();
  }
  const D = JSON.parse(fs.readFileSync(DOSYA, 'utf8')), taban = JSON.stringify(D.taban), ayri = [], kosul = { kiraGorev: 0, ekders: 0, uygula: 0 };
  D.sonuc.forEach((b, n) => {
    const s = calisma(taban, n), a = ac(s); let en = 0;
    b.forEach((l, i) => l.forEach((x, j) => { en = Math.max(en, Math.abs(x - a[i][j])); })); if (en > 0.011 || a.length !== b.length) ayri.push([n, en.toFixed(2)]);
    if (s.personel.some((p) => p.kiraBrut === 'Brüte dahil' && p.gorevSaat)) kosul.kiraGorev++; if (b[4][1] > 0) kosul.ekders++;
    s.params.ekDersKurali = 'bordro'; if (Math.abs(ac(s)[0][9] - b[0][9]) > 1) kosul.uygula++;
  });
  ok(D.sonuc.length === SAYI && !ayri.length, `V.1.2'de kaydedilmiş ${SAYI} çalışma aynı sonuçla açılır; ayrılan: ${JSON.stringify(ayri.slice(0, 8))}`);
  ok(kosul.kiraGorev >= 20 && kosul.ekders >= 80 && kosul.uygula >= 80, `örnekler konuyu kapsıyor: brüte dahil kira + görev ${kosul.kiraGorev}, ek ders gideri ${kosul.ekders}, “Uygula” ile değişen ${kosul.uygula}`);
  // brüte dahil kira + ders dışı görev + norm açığı; ek ders gideri yok: soru yine çıkar
  const s = JSON.parse(taban), i = s.personel.findIndex((p) => p.ad && p.gorev === 'Sınıf Öğretmeni');
  s.params.gorevDisi = [{ id: 'g1', ad: 'Hayali görev', katsayi: 2 }]; s.params.atolyeOkutan = 'ogretmen'; s.norm.gorevler.forEach((g) => { if (g.kapatma === 'Ek ders') g.kapatma = 'Yeni kadro'; });
  Object.assign(s.personel[i], { kira: 20000, kiraAy: 'Mart', kiraBrut: 'Brüte dahil', gorevSaat: { g1: 2 } }); w.__j = JSON.stringify(s); ev('loadObj(JSON.parse(window.__j))');
  const gider = () => ev('R.ozet.topGider'), msg = (q) => ev(`$('${q}') ? $('${q}').textContent.replace(/\\s+/g, ' ') : ''`), g0 = gider();
  ok(Math.abs(g0 - ESKI_GIDER) < 0.01, `açılışta V.1.2'nin gideri: ${g0.toFixed(2)}`);
  ok(ev('S.params.ekDersKurali') === null && /siz seçmeden değişmez/.test(msg('#ekdersMsg')) && /görevin payı kirasız bordrodan ayrılır/.test(msg('#ekdersMsg')) && !/\byeni yöntem/.test(msg('#ekdersMsg')), 'ek ders gideri olmasa da soru çıkar: ' + msg('#ekdersMsg').slice(0, 420));
  ev(`$('[data-act="ekders-uygula"]').click()`); const g1 = gider(); ok(Math.abs(g1 - DOGRU_GIDER) < 0.01, `“Uygula”: ${g1.toFixed(2)}`);
  ev(`(() => { const j = JSON.stringify(S); loadObj(JSON.parse(j)); })()`); ok(Math.abs(gider() - g1) < 0.005, 'uygulanmış çalışma kaydedilip açılınca aynı');
  ev(`$('#ekdersGeriMsg [data-act="kural-geri"]').click()`); ok(Math.abs(gider() - g0) < 0.005 && !!msg('#ekdersMsg'), '“Geri al”: açılıştaki gider');
  ev(`$('[data-act="ekders-kalsin"]').click()`); ok(Math.abs(gider() - g0) < 0.005 && !msg('#ekdersMsg'), '“Bu çalışmadaki kalsın”: rakam aynı, soru kalkar');
  ok(!hata.length, 'sayfa hatası yok ' + hata.slice(0, 2).join(' '));
  console.log(fail ? `KAYITLI ÇALIŞMA (V.1.2) TESTİ: ${fail} HATA` : 'KAYITLI ÇALIŞMA (V.1.2) TESTLERİ GEÇTİ'); process.exit(fail ? 1 : 0);
}, 100);
// sabit örnek; ilk değer V.1.2'nin, ikincisi düzeltilmiş hesabın gideri
const ESKI_GIDER = 108684769.81, DOGRU_GIDER = 109008527.59;
