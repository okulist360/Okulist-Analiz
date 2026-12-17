// D. Eğitimi yazımı (karar 15.12.2026): ekranda, varsayılan ve örnek veride “D. Eğitimi”; eski adla kaydedilmiş çalışma açılışta bir kez
// çevrilir (DE_AD_CEVIRI, params.deAdSurum 2). Eski kayıt: fixtures/eski_de_kayit.json (ile kaydedilmiş örnek veri + iki kişinin görevi
// ve İngilizce (Native) erkek şube okutanı eski adla). Sonuçlar (R) çeviriden önce ve sonra birebir aynı (ad yalnız eşleme anahtarı).
const { JSDOM, VirtualConsole } = require('jsdom');
const fs = require('fs'), path = require('path');
const html = fs.readFileSync(path.join(__dirname, '..', 'web', 'Kayit_Ucreti_Planlama.html'), 'utf8');
const errors = [];
const vc = new VirtualConsole(); vc.on('jsdomError', (e) => errors.push('jsdomError: ' + (e.detail || e.message || e)));
const dom = new JSDOM(html, { runScripts: 'dangerously', pretendToBeVisual: true, url: 'http://localhost/', virtualConsole: vc });
const w = dom.window; w.confirm = () => true; w.alert = () => {};
const ev = (c) => w.eval(c);
let fail = 0; const ok = (c, m) => { if (!c) { fail++; console.log('  ✗', m); } else console.log('  ✓', m); };
const ESKI_E = 'Değerler Eğitimi Öğretmeni Erkek', ESKI_H = 'Değerler Eğitimi Öğretmeni Hanım';
const YENI_E = 'D. Eğitimi Öğretmeni Erkek', YENI_H = 'D. Eğitimi Öğretmeni Hanım';
const yeniAdla = (j) => j.split(ESKI_E).join(YENI_E).split(ESKI_H).join(YENI_H);
const eski = JSON.parse(fs.readFileSync(path.join(__dirname, 'fixtures', 'eski_de_kayit.json'), 'utf8')).state;
w.__ESKI = eski;
setTimeout(() => {
  // 1) yeni çalışma ve örnek veri: eski yazım hiçbir yerde yok
  const bos = ev('JSON.stringify(DEFAULTS)'), ornek = ev('JSON.stringify(SAMPLE)'), lib = ev('JSON.stringify(PLAN_LIB_DATA)');
  ok(!/[Dd]eğerler [Ee]ğitimi/.test(bos) && bos.indexOf(YENI_E) >= 0 && bos.indexOf(YENI_H) >= 0, 'yeni çalışma: görevler “D. Eğitimi Öğretmeni Erkek / Hanım”, eski yazım yok');
  ok(!/[Dd]eğerler [Ee]ğitimi/.test(ornek) && ornek.indexOf(YENI_E) >= 0 && JSON.parse(ornek).params.deAdSurum === 2, 'örnek veri: yeni adla, deAdSurum 2');
  ok(!/[Dd]eğerler [Ee]ğitimi/.test(lib) && lib.indexOf(YENI_H) >= 0, 'ders planı kütüphanesi (okutanlar) yeni adla');
  const sayfa = html.split('\n').filter((l) => l.indexOf('const DE_AD_CEVIRI') < 0).join('\n').split('D. Eğitimi (Değerler Eğitimi)').join('');
  ok(!/[Dd]eğerler [Ee]ğitimi/.test(sayfa) && !/[Dd]eğerler [Ee]ğitimi/.test(w.document.getElementById('app').innerHTML), 'sayfada (ekran, yardım, yorumlar) eski yazım yalnız çeviri tablosunda');
  ok(ev(`JSON.stringify(kayittanYukle(clone(DEFAULTS)))`) === ev(`JSON.stringify(kayittanYukle(clone(DEFAULTS)))`) && ev(`kayittanYukle(clone(DEFAULTS)).norm.gorevler.filter((g) => g.ad === ${JSON.stringify(YENI_E)}).length`) === 1,
     'yeni çalışma açılışta değişmez (çeviri yapılacak ad yok)');

  // 2)  ile kaydedilmiş (eski adlı) çalışma
  const eJ = JSON.stringify(eski);
  ok(eJ.indexOf(ESKI_E) >= 0 && eJ.indexOf(ESKI_H) >= 0 && eski.params.deAdSurum === undefined, 'eski kayıt fixture\'ı gerçekten eski adla (deAdSurum yok)');
  const y = JSON.parse(ev('JSON.stringify(kayittanYukle(clone(__ESKI)))')), yJ = JSON.stringify(y);
  ok(!/[Dd]eğerler [Ee]ğitimi/.test(yJ) && y.params.deAdSurum === 2, 'açılışta bütün eski adlar çevrildi, deAdSurum 2');
  ok(y.norm.gorevler.filter((g) => g.ad === YENI_E).length === 1 && y.norm.gorevler.filter((g) => g.ad === YENI_H).length === 1, 'görev listesi: iki görev yeni adla, birer kez');
  ok(y.norm.cizelge.some((c) => c.okutan3E === YENI_E) && y.norm.cizelge.some((c) => c.okutan1 === YENI_H || c.okutan2 === YENI_H || c.okutan3 === YENI_H), 'çizelge okutanları (okutan1–3, okutan3E) yeni adla');
  ok(y.norm.native.okutan3E === YENI_E && y.personel[0].gorev === YENI_E && y.personel[1].gorev === YENI_H, 'İngilizce (Native) okutanı ve personelin görevi yeni adla');
  const u = JSON.parse(ev('JSON.stringify(kayittanYukle(Object.assign(clone(__ESKI), { params: Object.assign(clone(__ESKI.params), { deAdSurum: 2 }) })))'));
  ok(yeniAdla(JSON.stringify(u)) === yJ, 'çeviri adlar dışında hiçbir şeyi değiştirmez (çevrilmeden açılan kayıtla karşılaştırma)');
  // sonuçlar: kayıt olduğu gibi (eski adla) hesaplanınca ve çevrildikten sonra – adlar dışında birebir
  const rEski = ev('JSON.stringify(E.compute(clone(__ESKI)))'), rYeni = ev('JSON.stringify(E.compute(kayittanYukle(Object.assign(clone(__ESKI), { params: Object.assign(clone(__ESKI.params), { igTemizSurum: 1, giderSurum: 1, giderYontem: "eski" }) }))))');   // örnek verinin ig yer tutucu onarımı (17.12.2026) ayrı sınanır (test_ornek_yer_tutucu_ui.js); gider tahmin yöntemi geçişi test_gider_endeks.js
  ok(yeniAdla(rEski) === rYeni, `sonuçlar (R, ${Math.round(rYeni.length / 1024)} KB) çeviriden önce ve sonra birebir aynı`);
  ok(ev('JSON.stringify(kayittanYukle(kayittanYukle(clone(__ESKI))))') === yJ, 'ikinci açılış hiçbir şeyi değiştirmez (bir kez)');
  // ekranda: kişinin görev seçimi listede bulunur
  ev('S = kayittanYukle(clone(__ESKI)); touch();');
  ok(ev(`gorevOpts(S.personel[0].sinif).indexOf(${JSON.stringify(YENI_E)})`) >= 0 && ev(`R.norm.rows[S.norm.gorevler.findIndex((g) => g.ad === ${JSON.stringify(YENI_E)})].H`) > 0,
     'açılan çalışmada kişinin görevi listede, norm kadro satırı hesaplanıyor');

  // 3) elle görev adı değiştirilmiş çalışma ve çakışma
  const z = JSON.parse(ev(`(function () { const x = clone(__ESKI); const g = x.norm.gorevler.find((g) => g.ad === ${JSON.stringify(ESKI_H)}); g.ad = 'D. Eğt. Öğretmeni (Kız)';
    x.norm.cizelge.forEach((c) => ['okutan1', 'okutan2', 'okutan3', 'okutan3E'].forEach((k) => { if (c[k] === ${JSON.stringify(ESKI_H)}) c[k] = 'D. Eğt. Öğretmeni (Kız)'; }));
    x.personel[1].gorev = 'D. Eğt. Öğretmeni (Kız)'; return JSON.stringify(kayittanYukle(x)); })()`));
  ok(z.norm.gorevler.some((g) => g.ad === 'D. Eğt. Öğretmeni (Kız)') && z.personel[1].gorev === 'D. Eğt. Öğretmeni (Kız)' && z.norm.gorevler.some((g) => g.ad === YENI_E) && !z.norm.gorevler.some((g) => g.ad === YENI_H),
     'kurumun kendi adlandırdığı görev olduğu gibi kalır; öbür varsayılan görev çevrilir');
  const c = JSON.parse(ev(`(function () { const x = clone(__ESKI); const i = x.norm.gorevler.findIndex((g) => E.blank(g.ad)); x.norm.gorevler[i].ad = ${JSON.stringify(YENI_E)}; return JSON.stringify(kayittanYukle(x)); })()`));
  ok(c.norm.gorevler.filter((g) => g.ad === YENI_E).length === 1 && c.norm.gorevler.some((g) => g.ad === ESKI_E) && c.personel[0].gorev === ESKI_E && c.norm.gorevler.some((g) => g.ad === YENI_H),
     'yeni ad çalışmada zaten varsa (kurumun kendi görevi) o çift çevrilmez, iki görev birleşmez; öbürü çevrilir');

  // 4) beyannameden gelen kişilerin görev önerisi (S.fatura.personel.kisiler[].gorev) – 15.12.2026
  const kisiE = { ad: 'Aaa.. Bbb..', grup: 'Eğitim', meslek: '2341.04', gun: 30, brut: 40000, giris: null, gorev: ESKI_E };
  const k4 = JSON.parse(ev(`(() => { const x = clone(__ESKI); x.fatura = { kimlik: 'K|2027|e', personel: { ay: '2026-09', kisiler: [${JSON.stringify(kisiE)}, { ad: 'Ccc.. Ddd..', gorev: 'Sınıf Öğretmeni' }] } };
    return JSON.stringify(kayittanYukle(x).fatura.personel.kisiler.map((b) => b.gorev)); })()`));
  ok(k4[0] === YENI_E && k4[1] === 'Sınıf Öğretmeni', 'eski kayıtta saklanan beyanname kişisinin görevi bir kez yeni adla (öbür görevler aynen) ' + JSON.stringify(k4));
  const FV = { tur: 'fatura-okuyucu/kayit-ucreti', surum: 2, kimlik: 'K|2027|de', olusturma: '2026-11-28T10:00:00', kurum: 'Deneme Okulu', butceYili: 2027, mizan: [], dagilim: [], digerGelir: [], satis: null, ufeTufe: null, gider: null,
    personel: { ay: '2026-10', kisiler: [Object.assign({}, kisiE, { ad: 'Eee.. Fff..', gorev: ESKI_H })] } };
  ev(`S = kayittanYukle(clone(DEFAULTS)); recalc(); faturaDosyasi(${JSON.stringify(FV)})`);
  const r4 = JSON.parse(ev(`JSON.stringify(S.personel.filter((p) => p.ad === 'Eee.. Fff..').map((p) => [p.gorev, p.sinif]))`));
  ok(r4.length === 1 && r4[0][0] === YENI_H && r4[0][1] === 'Eğitim personeli' && ev(`S.fatura.personel.kisiler[0].gorev`) === YENI_H && ev(`belgeGorevi({ gorev: ${JSON.stringify(ESKI_E)} }, {})`) === YENI_E,
    'eski aktarım dosyası yüklenince görev önerisi boş kalmaz: “D. Eğitimi Öğretmeni Hanım” yazılır ' + JSON.stringify(r4));

  if (errors.length) { fail++; console.log('  ✗ hata:', errors.join(' | ')); }
  console.log(fail ? `\n${fail} test BAŞARISIZ` : '\nD. EĞİTİMİ AD TESTLERİ GEÇTİ');
  process.exit(fail ? 1 : 0);
}, 1500);
