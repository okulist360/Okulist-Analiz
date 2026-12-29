// Fiyat politikası 2 – etüt ücreti seçimi ve yemek sınırı (kararlar 09.12.2026): “Her sınıfta kendi MEB tavanından” (varsayılan;
// paket aynı, yemek dengeler), “Önce etüt dolsun”, “Kademenin ortak tutarına tamamlar”. Yemek sınırı = geçen yıl yemek × (1 + 4/12 × enflasyon
// + 8/12 × sonraki yıl enflasyonu + 30 puan); aşan kısım geçen yıl etüdü 0 olan sınıfta etüde, yoksa sınır aşılır + uyarı. Kayıtlı çalışma
// kendiliğinden geçer, Başlangıç'ta bir kez not. Elle hesaplanmış örnekler.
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
  ev(`ACT.sample(); S.params.fiyatKurali = 'paket'; buildAll(); touch();`);   // örnek veri 12.12.2026: Ücret Esaslı; bu test tek paketi sınar
  ok(ev('S.params.etutKurali') === 'tavan' && ev('S.params.fiyatSurum') === 3, 'örnek veri / yeni çalışma: “Her sınıfta kendi MEB tavanından”');
  ok(ev(`DEFAULTS.params.etutKurali`) === 'tavan', 'yeni çalışmanın varsayılanı da');
  ev(`go('ucret')`);
  const sel = q('[data-path="params.etutKurali"]');
  ok(!!sel && [...sel.options].filter((o) => o.value).map((o) => o.textContent).join(' | ').indexOf('Her sınıfta kendi MEB tavanından') === 0 && [...sel.options].filter((o) => o.value).length === 3, 'Fiyat politikasında “Etüt ücreti” seçimi, üç seçenek');
  // elle hesap düzeni: (ÜFE+TÜFE)/2 %30, katsayılar 1 → eğitim tavanı 100.000 × 1,3 = 130.000, etüt 20.000 × 1,3 = 26.000;
  // enflasyon %30, sonraki yıl %30 → yemek sınırı 50.000 × (1 + 4/12 × 0,3 + 8/12 × 0,3 + 0,3) = 50.000 × 1,6 = 80.000
  ev(`S.params.tefeTufe = 0.3; S.params.mebGiris = 1; S.params.mebDevam = 1; S.params.mebDiger = 1; S.params.enflasyon = 0.3; S.params.enflasyon2 = 0.3;
      S.ucret.ilan.forEach((r) => { r[0] = 100000; r[1] = 20000; r[3] = 50000; }); S.ucret.karar = S.ucret.karar.map(() => [null, null, null, null, null]);
      S.params.kademeFark = {}; S.params.paketElle = { IO: 200000 }; touch();`);
  const io = J(`R.motor.map((o, i) => [i, o.paketGrup, o.D]).filter((x) => x[1] === 'IO' && x[2] > 0).map((x) => x[0])`);
  const M = () => J('R.motor');
  let m = M();
  ok(io.every((i) => m[i].K === 130000 && m[i].U === 26000 && m[i].yemekSinir === 80000), 'tavanlar 130.000 / 26.000, yemek sınırı 80.000');
  // 1) tavan: paket 200.000 → eğitim 130.000, etüt 26.000, yemek 44.000
  ok(io.every((i) => m[i].R === 130000 && m[i].Y === 26000 && m[i].AO === 44000), 'Her sınıfta kendi tavanından: eğitim 130.000 + etüt 26.000 + yemek 44.000 = paket 200.000');
  // 2) geçen yıl etüdü 0 olan sınıf: etüt tavansız, 0'dan başlar
  const s = io[io.length - 1];      // ortaokulun son sınıfı (devam sınıfı: etüt tavanı bir alt sınıfın geçen yıl fiyatından)
  ev(`S.ucret.ilan[${s}][1] = 0; S.ucret.ilan[${s - 1}][1] = 0; touch();`);
  m = M();
  ok(m[s].U === 0 && m[s].Y === 0 && m[s].AO === 70000, 'tavansız etüt: etüt 0, yemek 200.000 − 130.000 = 70.000 (sınırın altında)');
  // 3) paket 250.000: tavansız sınıfta yemek 120.000 > 80.000 → 40.000 etüde; tavanlı sınıflarda yemek 94.000 > 80.000 → sınır aşılır, uyarı
  ev(`S.params.paketElle = { IO: 250000 }; touch();`);
  m = M();
  ok(m[s].Y === 40000 && m[s].AO === 80000 && m[s].yemekSinirAktar === 40000, 'yemek sınırı: 120.000 − 80.000 = 40.000 tavansız etüde, yemek 80.000');
  const t = io.find((i) => i !== s && i !== s - 1 && m[i].U > 0);
  ok(m[t].AO === 94000 && m[t].yemekSinirAsim, 'tavansız etüdü olmayan sınıf: yemek 250.000 − 156.000 = 94.000, sınır aşıldı');
  const uy = J('R.paket.g.IO.uyari').join(' ');
  ok(uy.indexOf('Yemek sınırı aşıldı') >= 0 && uy.indexOf('%60') >= 0, 'grup uyarısı: ' + uy.slice(0, 120));
  ok(m[s].W === 'Yemek sınırını aşan kısım etüde', 'etüt durumu: “Yemek sınırını aşan kısım etüde”');
  // elle yazılan yemeğe dokunulmaz
  ev(`S.ucret.karar[${s}][3] = 110000; touch();`);
  ok(M()[s].AO === 110000 && M()[s].Y === 0, 'elle yazılan yemek aynen (aktarım yok)');
  ev(`S.ucret.karar[${s}][3] = null; S.ucret.ilan[${s}][1] = 20000; S.ucret.ilan[${s - 1}][1] = 20000; S.params.paketElle = { IO: 200000 }; touch();`);
  // 4) Önce etüt dolsun: etüt = min(tavan, paket − eğitim − yemek tabanı); eğitim ≤ paket − yemek tabanı
  ev(`S.params.etutKurali = 'doldur'; touch();`);
  m = M(); const yt = ev('R.paket.g.IO.yemekTaban');
  ok(io.every((i) => m[i].R === Math.min(130000, 200000 - yt) && m[i].Y === Math.min(26000, Math.max(0, 200000 - yt - m[i].R))), `Önce etüt dolsun: etüt = min(26.000, 200.000 − ${yt.toLocaleString('tr-TR')} − eğitim)`);
  // 5) Kademenin ortak tutarına tamamlar: eğitim + etüt = min(paket − yemek tabanı, kademedeki en düşük tavan toplamı)
  ev(`S.params.etutKurali = 'ortak'; touch();`);
  m = M(); const ok3 = J('R.paket.g.IO.ortakKademe');
  ok(io.every((i) => { const T = ok3.find((x) => x.kademe === m[i].B).ortak; return m[i].Y === Math.min(Math.max(0, T - m[i].R), 26000); }), 'Kademenin ortak tutarına tamamlar: etüt = min(ortak − eğitim, tavan)');
  // 6) kayıtlı çalışma (eski kural, fiyatSurum yok) kendiliğinden geçer, Başlangıç'ta bir kez not
  const eski = J('S'); eski.params.etutKurali = 'doldur'; delete eski.params.fiyatSurum;
  ev(`loadObj(${JSON.stringify(eski)}); go('baslangic')`);
  ok(ev('S.params.etutKurali') === 'tavan' && ev('S.params.fiyatSurum') === 3, 'kayıtlı çalışma açılışta yeni kurala geçer');
  ok(!!q('#etutMsg') && q('#etutMsg').textContent.indexOf('kendi MEB tavanından” etüt kuralıyla hesaplanıyor') >= 0, 'Başlangıç’ta not');
  // kurumun seçimi korunur (yeni kayıt)
  ev(`S.params.etutKurali = 'ortak'; touch();`); const yeni = J('S');
  ev(`loadObj(${JSON.stringify(yeni)}); go('baslangic')`);
  ok(ev('S.params.etutKurali') === 'ortak' && !q('#etutMsg'), 'yeni kurala geçmiş çalışmada seçim korunur, not çıkmaz');
  ok(errors.length === 0, 'hata yok ' + JSON.stringify(errors.slice(0, 3)));
  console.log(fail ? `\n${fail} test BAŞARISIZ` : '\nETÜT ÜCRETİ SEÇİMİ VE YEMEK SINIRI TESTLERİ GEÇTİ');
  process.exit(fail ? 1 : 0);
}, 300);
