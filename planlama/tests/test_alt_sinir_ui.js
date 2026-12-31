// Fiyat politikası 2 – paketin alt sınırı ve “Hedef aşılırsa yemeğe artış yapılmaz” (kararlar 09.12.2026): etüdü her sınıfta kendi
// MEB tavanından veren kuralda paket, yemeği geçen yıl ilan fiyatının altına düşürmeyen en küçük tutarın altına inmez;
// bu sınıra varılırsa hedef kâr aşılır, fazla kâr kalır. Seçenek açıksa yemek her sınıfta geçen yıl fiyatında kalır (paket sınıftan sınıfa
// değişebilir – “Kabul”). Elle hesaplanmış örnek: eğitim tavanı 130.000, etüt tavanı 26.000, geçen yıl yemek 50.000 → alt sınır 206.000.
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
  ok(ev('S.params.yemekArtisYok') === 0, 'seçenek varsayılanı kapalı');
  ev(`go('ucret')`);
  ok(!!q('[data-path="params.yemekArtisYok"]'), 'Fiyat politikasında “Hedef aşılırsa yemeğe artış yapılmaz” seçimi');
  ev(`S.params.tefeTufe = 0.3; S.params.mebGiris = 1; S.params.mebDevam = 1; S.params.mebDiger = 1; S.params.enflasyon = 0.3; S.params.enflasyon2 = 0.3;
      S.ucret.ilan.forEach((r) => { r[0] = 100000; r[1] = 20000; r[3] = 50000; }); S.ucret.karar = S.ucret.karar.map(() => [null, null, null, null, null]);
      S.params.kademeFark = {}; S.params.paketElle = {}; S.params.yuvarlama = 1000; touch();`);
  const io = J(`R.motor.map((o, i) => [i, o.paketGrup, o.D]).filter((x) => x[1] === 'IO' && x[2] > 0).map((x) => x[0])`);
  // 1) hedef düşük (test için kâr oranı −%90): hedef kâr için gereken paket alt sınırın altında kalır → paket 206.000, fazla kâr
  ev('fiyatGizle = () => { R.fiyatEksik = []; R.fiyatEksikSon = []; R.fiyatNot = []; }');      // −%90 kutunun sınırı dışında: ekranda ücretler “—”; burada hesap sınanır
  ev(`S.params.hedefMarj = -0.9; touch();`);
  let g = J('R.paket.g.IO'), m = J('R.motor');
  ok(g.altSinir === 206000 && g.otomatik < 206000 && g.paket === 206000 && g.hedefAsildi, `alt sınır 130.000 + 26.000 + 50.000 = 206.000; hedef için ${g.otomatik.toLocaleString('tr-TR')} TL yeterdi → paket 206.000`);
  ok(io.every((i) => m[i].R === 130000 && m[i].Y === 26000 && m[i].AO === 50000), 'her sınıfta eğitim 130.000, etüt 26.000, yemek 50.000 (geçen yıl fiyatı)');
  ok(g.uyari.join(' ').indexOf('Hedef kâr aşıldı') >= 0 && g.gelir > g.gerekli, 'uyarı: hedef kâr aşıldı, fazla kâr kalır (gelir > gerekli)');
  // 2) bir sınıfın geçen yıl yemeği 40.000: alt sınır yine 206.000 (en yüksek); seçenek kapalıyken o sınıfta yemek 50.000
  const s = io[2];
  ev(`S.ucret.ilan[${s}][3] = 40000; touch();`);
  m = J('R.motor');
  ok(J('R.paket.g.IO').paket === 206000 && m[s].AO === 50000 && m[s].paket === 206000, 'seçenek kapalı: paket her sınıfta 206.000, geçen yıl yemeği 40.000 olan sınıfta yemek 50.000');
  // 3) seçenek açık: yemek her sınıfta geçen yıl fiyatında; paket sınıftan sınıfa değişebilir
  ev(`S.params.yemekArtisYok = 1; touch();`);
  m = J('R.motor'); g = J('R.paket.g.IO');
  ok(m[s].AO === 40000 && m[s].paket === 196000 && io.filter((i) => i !== s).every((i) => m[i].AO === 50000 && m[i].paket === 206000), 'seçenek açık: o sınıfta yemek 40.000, paket 196.000; öbürleri 206.000');
  ok(g.yemekSabit && g.uyari.join(' ').indexOf('yemek her sınıfta geçen yıl fiyatında kaldı') >= 0, 'uyarı seçeneği söyler');
  // 4) hedef yüksekse alt sınır etkisiz: paket = hedef kârın paketi, seçenek uygulanmaz
  ev(`S.params.hedefMarj = 0.5; touch();`);
  g = J('R.paket.g.IO'); m = J('R.motor');
  ok(!g.hedefAsildi && g.paket === g.otomatik && g.otomatik > 206000 && io.every((i) => m[i].paket === g.paket), `hedef kâr %50: paket ${g.paket.toLocaleString('tr-TR')} (alt sınırın üstünde), her sınıfta aynı; seçenek uygulanmaz`);
  // 5) geçen yıl yemeği 0 olan sınıf alt sınıra katılmaz
  ev(`S.params.hedefMarj = -0.9; S.params.yemekArtisYok = 0; S.ucret.ilan.forEach((r) => { r[3] = 0; }); S.ucret.ilan[${s}][3] = 30000; touch();`);
  ok(J('R.paket.g.IO').altSinir === 186000, 'yalnız geçen yıl yemeği olan sınıf: alt sınır 130.000 + 26.000 + 30.000 = 186.000');
  // 6) öbür etüt kurallarında alt sınır yok (yemek tabanı geçerli)
  ev(`S.params.etutKurali = 'doldur'; touch();`);
  ok(J('R.paket.g.IO').altSinir === 0 && !J('R.paket.g.IO').hedefAsildi, '“Önce etüt dolsun”da alt sınır uygulanmaz');
  ok(errors.length === 0, 'hata yok ' + JSON.stringify(errors.slice(0, 3)));
  console.log(fail ? `\n${fail} test BAŞARISIZ` : '\nPAKET ALT SINIRI VE SEÇENEK TESTLERİ GEÇTİ');
  process.exit(fail ? 1 : 0);
}, 300);
