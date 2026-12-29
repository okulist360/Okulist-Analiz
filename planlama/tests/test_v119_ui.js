// V.1.1.9 – Kayıt Ücreti Planlama düzeltmeleri (24.12.2026; bağımsız ve vergi dilimleri). Veriler HAYALİDİR.
// Beklenen değerler elle hesaplanmıştır (her bölümün başında).
const { JSDOM, VirtualConsole } = require('jsdom');
const fs = require('fs'), path = require('path');
const html = fs.readFileSync(path.join(__dirname, '..', 'web', 'Kayit_Ucreti_Planlama.html'), 'utf8');
let fail = 0; const ok = (c, m) => { if (!c) { fail++; console.log('  ✗', m); } else console.log('  ✓', m); };
const errors = [], vc = new VirtualConsole(); vc.on('jsdomError', (e) => errors.push(String(e.detail || e.message || e)));
const w = new JSDOM(html, { runScripts: 'dangerously', pretendToBeVisual: true, url: 'http://localhost/', virtualConsole: vc }).window;
w.confirm = () => true; w.alert = () => {};
const ev = (c) => w.eval(c), J = (c) => JSON.parse(w.eval(`JSON.stringify(${c})`));
const y = (a, b, t) => Math.abs(a - b) < (t || 0.01);
const msg = (s) => ev(`$('${s}') ? $('${s}').textContent.replace(/\\s+/g, ' ') : ''`);
// işletme gideri girilmemiş veride kâr, ücret ve etki tutarları “—”; hesabı sınamak için kapı açılıp sayfa yeniden çizilir
const ham = (s) => { const g = msg(s); ev(`R.gecersiz = []; R.fiyatEksik = []; R = Object.assign(R, { motor: E.compute(S).motor }); updateView('baslangic')`); return { g, m: msg(s) }; };
const kontrol = (bas) => J('R.ozet.kontrol').find((k) => k.ad.indexOf(bas) >= 0);
// hayali okul: 400 öğrenci, 20 şube; personel verilen satırlar
const kur = (pers) => ev(`(() => { ACT.reset(); S.ogr.forEach((r, i) => { const n = [40, 45, 45, 45, 45, 45, 45, 45, 45][i]; r.mevcut = i ? n : 0; r.yen[0] = i ? n - 5 : null; r.yeni[0] = i ? 5 : n; r.sube = i ? 2 : 4; });
  S.ucret.ilan.forEach((r) => { r[0] = 350000; r[1] = 40000; r[3] = 55000; r[4] = 20000; });
  (${JSON.stringify(pers)}).forEach((p, i) => Object.assign(S.personel[i], p)); touch(); })()`);
const kisi = (ad, sinif, gorev, net, ek) => Object.assign({ ad, sinif, gorev, tur: 'Kadrolu', mevcutNet: net }, ek || {});
const EG = 'Eğitim personeli', DS = 'Destek personeli', DE1 = 'D. Eğitimi Öğretmeni Erkek', DE2 = 'D. Eğitimi Öğretmeni Hanım', HZ = 'Hizmetli / Temizlik Personeli';
const satir = (ad) => J(`(() => { const i = S.norm.gorevler.findIndex((g) => g.ad === ${JSON.stringify(ad)}); return Object.assign({ birim: S.norm.gorevler[i].birim, i }, R.norm.rows[i]); })()`);
setTimeout(() => {
  console.log('A1) kişi bazlı görevde birim maliyet');
  // asgari ücretli: brüt 42.966,00 / 62.352,94; işveren payı %21,75 → 4 × 52.311,105 + 8 × 75.914,706 = 816.562,07
  kur([]);
  const T = 4 * 42966 * 1.2175 + 8 * (53000 / 0.85) * 1.2175;
  ok(y(ev('R.derived.asgYillik'), T) && y(T, 816562.07), 'asgari ücretlinin yıllık işveren maliyeti 816.562,07');
  let d = satir(DE1), h = satir(DE2);
  ok(d.birim === null && d.N + h.N === 16 && y(d.W, T) && d.X === 'Asgari ücret tabanı' && y(d.P + h.P, 16 * T, 0.1), 'personel yokken: 400 ÷ 25 = 16 kişi × 816.562,07');
  ok(J('S.norm.gorevler.filter((g) => g.ad && g.yontem !== "Ders saati" && g.birim !== null && g.birim < R.derived.asgYillik)').length === 0, 'hiçbir kişi bazlı görevin varsayılanı tabanın altında değil');
  ok(y(satir(HZ).W, T), 'hizmetli birimi 650.000 yerine taban (816.562)');
  kur([kisi('Öğretmen A', EG, 'Sınıf Öğretmeni', 45000, { maasaDahil: 20, ekDers: 5 }), kisi('Öğretmen B', EG, 'Türkçe Öğretmeni', 55000, { maasaDahil: 20, ekDers: 0 })]);
  const ort = ev('(R.pers[0].Ykirasiz + R.pers[1].Ykirasiz) / 2'); d = satir(DE1);
  ok(ort > T && y(d.W, ort) && d.X === 'Grup ortalaması', `hepsinin ders saati dolu iki öğretmen: birim ikisinin ortalaması (${Math.round(ort)})`);
  h = satir(DE2);      // kız öğrenci girilmediği için açık bu görevde
  ev(`S.norm.gorevler[${h.i}].birim = 500000; touch();`);
  let k = kontrol('Norm kadro açığında birim maliyeti');
  ok(satir(DE2).W === 500000 && k.v === 1 && !k.ok && k.ad.includes(DE2), 'kurumun yazdığı 500.000 kullanılır, Kontroller uyarır');
  ev(`S.norm.gorevler[${h.i}].birim = 1200000; touch();`);
  ok(satir(DE2).W === 1200000 && kontrol('Norm kadro açığında birim maliyeti').ok, '1.200.000 kullanılır, uyarı yok');
  ev(`S.norm.gorevler[${d.i}].yontem = 'Ders saati'; S.norm.gorevler[${d.i}].olcut = 20; S.norm.gorevler[${d.i}].birim = null; [0, 1].forEach((i) => { S.personel[i].ad = null; }); touch();`);
  ok(y(satir(DE1).W, T / (20 * 36)), 'ders saatine çevrilen, elle birimi boş görev: taban ÷ (20 saat × 36 hafta)');
  // 1.000 yazılırsa olduğu gibi kullanılır, uyarı çıkar (motor sessizce yok saymaz)
  kur([]); h = satir(DE2); ev(`S.norm.gorevler[${h.i}].birim = 1000; touch();`); k = kontrol('olamayacak kadar küçük');
  ok(satir(DE2).W === 1000 && k.v === 1 && k.ad.includes(DE2), 'yeni çalışmada elle 1.000: aynen kullanılır, Kontroller uyarır');
  // grup ortalaması taban altı: Eylül zamlı, neti 10.000 olan (kısmi) tek destek personeli
  kur([kisi('Hizmetli', DS, HZ, 10000)]); const kn = satir('Teknik Personel');
  ok(ev('R.pers[0].Ykirasiz') < T && y(kn.W, T) && kn.X === 'Asgari ücret tabanı', 'grup ortalaması tabanın altında: taban uygulanır');
  ev(`S.params.birimKurali = 'kalsin'; touch();`); ok(y(satir('Teknik Personel').W, ev('R.pers[0].Ykirasiz')), '“kalsın” kuralında grup ortalaması aynen');

  console.log('Kayıtlı çalışma: sorulmadan hiçbir sonuç değişmez');
  // 1.1.8'in kaydı: kural alanları yok, eski dilimler ve eski varsayılan birimler
  const eskiKayit = (ek) => `(() => { const s = JSON.parse(JSON.stringify(S)); delete s.params.birimKurali; delete s.params.dilimKurali; delete s.params.adsizKurali; s.params.gvLimit1 = [228000, 480000, 1800000, 6360000];
    s.norm.gorevler.forEach((g) => { if (BIRIM_ESKI[g.ad] !== undefined) g.birim = BIRIM_ESKI[g.ad]; }); ${ek || ''}; loadObj(s); go('baslangic'); })()`;
  const bas = (a) => w.document.querySelector(`#v-baslangic [data-act="${a}"]`);
  kur([]); ev(eskiKayit());
  ok(satir(DE1).birim === 1000 && satir(DE2).W === 1000 && satir(HZ).birim === 650000 && y(satir(DE1).P + satir(DE2).P, 16000), '1.000 ve 650.000 yerinde, 16 kişi × 1.000 = 16.000 TL');
  // sonraki yıl eski kural: 228.000 × 53.000 ÷ 36.521,10 = 330.877 → 331.000
  ok(J('S.params.gvLimit1')[0] === 228000 && ev('R.derived.lim2[0]') === 331000, 'dilimler 228.000 / 331.000 (asgari ücret oranı)');
  const kapaliM = msg('#birimMsg'); let m = ham('#birimMsg').m; ok(/Norm açığına toplam etkisi hesaplanamadı, çünkü personel eksik; vergi öncesi kâr etkisi hesaplanamadı, çünkü personel, işletme gideri eksik\./.test(kapaliM) && !/—/.test(kapaliM) && !/Maliyete göre belirlenen ücretler/.test(kapaliM), 'eksik giriş varken etki ve ücret rakamı yazılmaz');
  ok(m.includes(DE2 + ': 1.000 → 816.562 TL') && /etkisi \+13\.048\.993 TL|etkisi \+\d+\.\d+\.\d+ TL/.test(m) && m.includes(HZ + ': 650.000 → 816.562 TL') && /eski varsayılanıyla aynı; kendi yazdığınız rakamsa “kalsın” deyin/.test(m) && /Toplam etkisi: norm açığı \+/.test(m), 'bilgi satırı görevleri adıyla, eski → hesaplanan ve etkisiyle yazar');
  ok(ev(`go('norm'); $('#birimNormMsg') !== null`) === true, 'aynı satır Norm Kadro’nun üstünde'); ev(`go('baslangic')`);
  const norm0 = ev('R.ozet.normAcik'), kar0 = ev('R.ozet.vok');
  ok(m.includes('istediğiniz görevin birimini Norm Kadro’da yeniden yazabilirsiniz'), 'sonradan yeniden yazılabileceği söylenir');
  bas('birim-kalsin').click();
  ok(ev('R.ozet.normAcik') === norm0 && ev('R.ozet.vok') === kar0 && !msg('#birimMsg') && kontrol('olamayacak kadar küçük').v >= 1, '“kalsın”: sonuç aynı, satır kalkar, Kontroller uyarısı kalır');
  ev(`loadObj(JSON.parse(JSON.stringify(S))); go('baslangic');`); ok(!msg('#birimMsg') && satir(DE2).W === 1000, 'karar kaydedildi, bir daha sorulmaz');
  ok(ev('viewNorm()').includes('data-act="birim-uygula"'), 'Norm Kadro › Ayrıntılar’dan sonradan da hesaplatılabilir');
  kur([]); ev(eskiKayit()); const beklenen = ev('etkiHesap(birimUygula).norm'); bas('birim-uygula').click();
  ok(satir(DE1).birim === null && satir(HZ).birim === null && y(satir(DE2).W, T) && y(ev('R.ozet.normAcik') - norm0, beklenen, 0.01) && beklenen > 13e6 && !msg('#birimMsg'), '“uygula”: birimler hesaplanır, değişim yazılan etkiyle aynı');
  kur([]); ev(eskiKayit(`s.norm.gorevler.forEach((g) => { if (g.ad === '${DE2}') g.birim = 45000; if (g.ad === '${HZ}') g.birim = 900000; })`));
  ok(/D\. Eğitimi Öğretmeni Hanım: 45\.000 → 816\.562 TL – yıllık kişi maliyeti olamayacak kadar küçük/.test(msg('#birimMsg')) && !msg('#birimMsg').includes(HZ + ':'), '1.000 dışındaki küçük birim sorulur; kurumun 900.000’i sorulmaz');
  bas('birim-uygula').click(); ok(satir(HZ).birim === 900000 && satir(HZ).W === 900000, 'uygulanınca da 900.000 kalır');
  kur([]); ev(eskiKayit(`Object.assign(s.norm.gorevler[45], { ad: 'Hayali Görev', grup: 'Destek', yontem: 'Sabit', olcut: 2, birim: null, kalem: 'Eğitim' }); Object.assign(s.norm.gorevler.find((g) => g.ad === 'Türkçe Öğretmeni'), { birim: null })`));
  ok(satir('Hayali Görev').W === 0 && satir('Hayali Görev').N === 2 && satir('Türkçe Öğretmeni').W === 0, 'birimi boş kurum görevi ve ders saati görevi eskisi gibi 0');
  k = kontrol('olamayacak kadar küçük'); ok(k.ad.includes('Hayali Görev') && /Hayali Görev: 0 → 816\.562 TL – birim boş/.test(msg('#birimMsg')) && /Türkçe Öğretmeni: 0 → 945 TL \/ ders saati – birim boş/.test(msg('#birimMsg')), 'ikisi de sorulur (816.562 ÷ (24 × 36) = 945) ve uyarılır');
  bas('birim-uygula').click(); ok(y(satir('Hayali Görev').P, 2 * T, 0.1), 'uygulanınca 2 × 816.562,07');
  kur([kisi('Hizmetli', DS, HZ, 10000)]); ev(eskiKayit()); ok(/Teknik Personel: [\d.]+ → 816\.562 TL – grup ortalaması/.test(msg('#birimMsg')), 'grup ortalaması taban altındaki görev de sorulur');
  // 1.1.8 sayfasında açılınca okunan [toplam gider, norm açığı, vergi öncesi kâr, sınıf ücretleri toplamı]; düğmeye basılmadan kuruşuna aynı
  const V118 = {"fatura": [81798857.07, 66417980.69, 8678528.61, 2188000],
    "nakit": [76054341.57, 66417980.69, 8931066.6, 2042000],
    "normal": [74519975.57, 66417980.69, 7542770.77, 1989000],
    "plan": [97643721.1, 87743760.72, 9969436.29, 2611000],
    "plan2": [65105825.66, 57003830.78, 6715183.36, 1743000],
    "plan3": [69117474.35, 60716568.47, 7489134.67, 1852000],
    "stres": [92104988.06, 67210536.21, 8243077.94, 2529000],
    "tavan": [78064430.57, 66417980.69, 6030217.65, 1859507]};
  Object.keys(V118).forEach((ad) => {
    const st = JSON.parse(fs.readFileSync(path.join(__dirname, '..', 'web', `sc_${ad}.json`), 'utf8')).state; ev(`loadObj(${JSON.stringify(st)})`);
    const r = J('[R.ozet.topGider, R.ozet.normAcik, R.ozet.vok, E.compute(S).motor.reduce((t, m) => t + m.R + m.Y + m.AG + m.AO + m.AW, 0)]');
    ok(r.every((x, i) => y(x, V118[ad][i], 0.0051)), `kayıt “${ad}”: gider, norm açığı, kâr ve ücretler 1.1.8 ile kuruşuna aynı`);
  });
  // alanları hiç olmayan kayıt: yeni çalışmanın varsayılanları kayda geçmez
  kur([]); ev(`(() => { const s = JSON.parse(JSON.stringify(S)); delete s.params.gvLimit1; delete s.params.dilimKurali; delete s.params.birimKurali; delete s.norm; loadObj(s); })()`);
  ok(J('S.params.gvLimit1')[0] === 228000 && satir(DE2).birim === 1000, 'dilimi ve görev listesi olmayan kayıt eski varsayılanlarla açılır');

  console.log('Y9) kâr gösterilemezken birim sorusunun etkisi: hesaplanabilen rakamla, hesaplanamayan nedeniyle');
  const ornek = (k) => ev(`ACT.sample(); (() => { const s = clone(S); delete s.params.birimKurali; s.norm.gorevler.forEach((g) => { if (BIRIM_ESKI[g.ad] !== undefined) g.birim = BIRIM_ESKI[g.ad]; }); S = s; ${k || ''}; buildAll(); touch(); go('baslangic'); })()`);
  const sayilar = (t) => (t.match(/[+-]?\d{1,3}(?:\.\d{3})+(?= TL)/g) || []).join();
  ornek(); m = msg('#birimMsg'); const acik = m.match(/norm açığı (\+[\d.]+ TL), vergi öncesi kâr (-[\d.]+ TL)/), li = (t) => t.slice(0, t.indexOf('Toplam etkisi'));
  ok(!ev('gecersizMi()') && !!acik && !/hesaplanamadı|—/.test(m), 'kâr gösterilirken iki etki de rakamla: ' + (acik || [])[0]);
  ornek('S.params.kdv = null'); let m2 = msg('#birimMsg');
  ok(ev('gecersizMi()') && m2.includes(`Toplam etkisi: norm açığı ${acik[1]}; vergi öncesi kâr etkisi hesaplanamadı, çünkü KDV oranı – eğitim ve etüt eksik.`) && !/—/.test(m2) && sayilar(li(m2)) === sayilar(li(m)), 'KDV boş: norm etkisi aynı rakam, kâr etkisi nedeniyle');
  ornek('S.params.kdv = 5'); m2 = msg('#birimMsg'); ok(ev('gecersizMi()') && m2.includes(`norm açığı ${acik[1]}; vergi öncesi kâr etkisi hesaplanamadı, çünkü Varsayımlar sayfasında sınır dışı`) && !/—/.test(m2), 'sınır dışı KDV: aynı');
  ornek('S.params.kdv = null; S.params.ayHafta = null'); m2 = msg('#birimMsg');
  ok(/Norm açığına toplam etkisi hesaplanamadı, çünkü aylık hafta katsayısı eksik; vergi öncesi kâr etkisi hesaplanamadı, çünkü /.test(m2) && /etkisi hesaplanamadı/.test(li(m2)) && !/etkisi \+/.test(m2) && !/—/.test(m2), 'aylık hafta boş: norm etkisi de hesaplanamaz, yalnız onu etkileyen kutu neden yazılır');
  ev(`go('norm')`); ok(/hesaplanamadı, çünkü aylık hafta katsayısı eksik/.test(msg('#birimNormMsg')) && !/—/.test(msg('#birimNormMsg')), 'Norm Kadro’da da aynı'); ev(`go('baslangic')`);
  bas('birim-uygula').click(); ok(!msg('#birimMsg') && satir(DE1).birim === null && ev('S.params.birimKurali') === 'hesapla', 'kapı kapalıyken “uygula” çalışır');
  ornek('S.params.kdv = null'); bas('birim-kalsin').click(); ok(!msg('#birimMsg') && satir(DE1).birim === 1000 && ev('S.params.birimKurali') === 'kalsin', 'kapı kapalıyken “kalsın” çalışır');

  console.log('A2) yıl devri: devirden önce Ocak–Ağustos 2028 bordrosu = devirden sonra');
  // asgari ücretli: 2026 Aralık 28.075,50 → 2027 36.521 → 2028 53.000 → 2029 53.000 × 53.000 ÷ 36.521,10 = 76.914
  const AY = ['Ocak', 'Şubat', 'Temmuz', 'Ağustos', 'Eylül', 'Ekim', 'Aralık'];
  kur(AY.map((a, i) => kisi('Hizmetli ' + i, DS, HZ, 28075.5, { zamAyiOverride: a })).concat([
    kisi('Elle', DS, HZ, 30000, { zamAyiOverride: 'Ocak', yeniNetOverride: 40000, sonrakiNetOverride: 60000 }),
    kisi('Kiralı', DS, HZ, 40000, { zamAyiOverride: 'Ocak', kira: 10000, kiraAy: 'Mart', kiraBrut: 'Brüte dahil' }),
    kisi('Ücretli', DS, HZ, null, { tur: 'Ders Saat Ücretli', zamAyiOverride: 'Ocak', ucretliSaat: 300, maasaDahil: 10 }),
    kisi('Elle Eylül', DS, HZ, 30000, { zamAyiOverride: 'Eylül', yeniNetOverride: 45000 }),
    kisi('Tek', DS, HZ, 28075.5, { zamAyiOverride: 'Ocak', zamSayisiOverride: 'Tek zam' })]));
  const kiraO = J('R.pers[8].kiraAy.slice(12, 20)');
  const once = J('R.bordro.slice(0, 12).map((r) => r.slice(12, 20).map((x) => x.G))'), Yonce = ev('R.pers[0].Y');
  const n = J('yearRollover(S, R)'); ev(`S = normalize(${JSON.stringify(n)}); touch();`);
  const sonra = J('R.bordro.slice(0, 12).map((r) => r.slice(0, 8).map((x) => x.G))');
  AY.forEach((a, i) => ok(once[i].every((x, j) => y(x, sonra[i][j], 1.01)), `${a} zamlı: 8 ay aynı (${sonra[i].join(' ')})`));
  ok(once[7].every((x, j) => y(x, sonra[7][j])) && J('S.personel[7]').yeniNetOverride === 60000, 'elle yazılmış 2028 neti (60.000) yeni yılın elle netine geçer, ay ay aynı');
  // kiranın kendi artışı yılın enflasyon tahminine bağlıdır (Mart artışı iki yılda farklı oran alabilir); maaş bölümü karşılaştırılır
  const kiraS = J('R.pers[8].kiraAy.slice(0, 8)');
  ok(once[8].every((x, j) => y(x - kiraO[j], sonra[8][j] - kiraS[j], 1.01)) && kiraO[0] === kiraS[0], 'brüte dahil kiralı: maaş ay ay aynı, kira bir kez düşülüyor');
  ok(once[9].every((x, j) => y(x, sonra[9][j], 45)), 'ders saat ücretli: ay ay aynı (saat ücreti tam TL)');
  ok(once[10].every((x, j) => y(x, sonra[10][j])) && J('S.personel[10]').mevcutNet === 45000, 'Eylül zamlı, elle 45.000: mevcut net 45.000');
  // Tek zam (Ocak): eski yılda Ocak 2028'de zam yok; Aralık maaşı 36.521 devreder, zam yeni yılın Ocak'ında bir kez uygulanır
  ok(once[11].every((x) => y(x, 36521)) && J('S.personel[11].mevcutNet') === 36521 && y(sonra[11][0], 53000, 1), 'Tek zam: mevcut 36.521, Ocak 2028 53.000');
  const b = J('R.bordro[0].map((x) => x.G)');
  ok(J('S.personel[0].mevcutNet') === 36521 && b.slice(8, 12).every((x) => y(x, 53000, 1)) && b.slice(12).every((x) => y(x, 76914, 2)), 'asgari ücretli: mevcut 36.521; Eylül–Aralık 2028 53.000 (76.914 değil); Ocak 2029 76.914 (111.618 değil)');
  ok(Yonce > 0 && kontrol('Mevcut net maaşı Ocak').ok, 'doğru devirden sonra “zam iki kez” uyarısı yok');
  ev(`S.personel[0].mevcutNet = 53000; touch();`);
  ok(kontrol('Mevcut net maaşı Ocak').v === 1, 'önceki devirle gelmiş zamlı asgari ücret (53.000) uyarılır, kendiliğinden değişmez');
  kur([kisi('Hizmetli', DS, HZ, 28075.5)]); ev(`S.ogr[0].yeni[0] = 40; touch(); go('yildevri');`);
  ok(/Aralık 2027 maaşına/.test(msg('#v-yildevri')), 'devir ekranının açıklaması yeni kuralla');

  console.log('B1) Ocak zamlı net');
  kur([kisi('Hizmetli 1', DS, HZ, 36521.1), kisi('Hizmetli 2', DS, HZ, 28075.5), kisi('Hizmetli 3', DS, HZ, 45000), kisi('Öğretmen', EG, 'Sınıf Öğretmeni', 36521.1)]);
  const u = J('R.pers.slice(0, 4).map((o) => o.uyari)'); k = kontrol('Mevcut net maaşı Ocak');
  ok(k.v === 1 && /ÖNCEKİ \(Aralık\) maaş olmalı; zamlı maaş yazılırsa zam iki kez hesaplanır/.test(u[0]) && !/ÖNCEKİ/.test(u[1] + u[2] + u[3]), 'yalnız asgari ücret bandındaki Ocak zamlı kişide (45.000 ve Eylül zamlıda yok)');
  ok(y(ev('R.pers[0].S'), Math.round(36521.1 * 36521.1 / 28075.5)), 'hesap kendiliğinden değişmez');
  ev(`go('personel')`); const dg = w.document.querySelectorAll('#tblpers .netOnay');
  ok(dg[0].style.display === '' && dg[1].style.display === 'none', '“Doğru” düğmesi yalnız uyarılan satırda');
  dg[0].click(); ok(kontrol('Mevcut net maaşı Ocak').ok && !/ÖNCEKİ/.test(ev('R.pers[0].uyari')), '“Doğru” denince uyarı kalkar');
  ev('loadObj(JSON.parse(JSON.stringify(S)))'); ok(kontrol('Mevcut net maaşı Ocak').ok, 'karar kaydedilir');
  ev('S.personel[0].mevcutNet = 36600; touch();'); ok(kontrol('Mevcut net maaşı Ocak').v === 1, 'net değişirse yeniden sorulur');
  const by = (ay) => ev(`Object.assign(S.personel[2], { mevcutNet: null, belge: { ad: 'Hizmetli 3', ay: '${ay}', brut: 55000, gun: 30, net: 46000 } }); touch();`);
  by('2027-01'); ok(kontrol('Mevcut net maaşı Ocak').v === 2, 'Ocak 2027 beyannamesinden gelen net uyarılır');
  by('2026-12'); ok(kontrol('Mevcut net maaşı Ocak').v === 1, 'Aralık 2026 beyannamesinde uyarı yok');
  by('2027-02'); ev('S.personel[2].mevcutNet = 40000; touch();'); ok(kontrol('Mevcut net maaşı Ocak').v === 1, 'mavi netin üzerine Aralık maaşı yazılınca uyarı kalkar');
  const F = (ay) => ev(`(() => { const m = faturaUygula({ tur: 'fatura-okuyucu/kayit-ucreti', surum: 2, kimlik: 'h|1', kurum: 'Hayali', butceYili: 2027, mizan: [], dagilim: [], digerGelir: [], personel: { ay: '${ay}', kisiler: [{ ad: 'Hay.. Kis..', brut: 50000, gun: 30, net: 42500 }] } }); return typeof m === 'string' ? m : JSON.stringify([m, FATURA_MSG]); })()`);
  let fm = ''; try { fm = F('2027-01'); } catch (e) { fm = 'HATA ' + e.message; }
  ok(/beyanname ayı 2027-01/.test(fm), 'Ocak 2027 beyannamesi uygulanırken not: ' + String(fm).slice(0, 120));

  console.log('B2) adı boş satır');
  kur([kisi('Öğretmen A', EG, 'Sınıf Öğretmeni', 45000), kisi(null, EG, 'Sınıf Öğretmeni', 45000)]);
  const sn = satir('Sınıf Öğretmeni'); k = kontrol('adı boş ama görevi');
  ok(sn.I === 1 && ev('R.pers[1].Y') === 0 && k.v === 1 && /^HATA.*norm kadroda mevcut sayılmadı; açık 1 kişi arttı \(norm açığı —, vergi öncesi kâr —\)/.test(k.ad) && /açık 1 kişi arttı \(norm açığı \+[\d.]+ TL, vergi öncesi kâr [-+]?[\d.]+ TL\)/.test(ev('(() => { const g = R.gecersiz; R.gecersiz = []; const x = adsizEtki(); R.gecersiz = g; return x; })()')) && ev('R.pers[1].sev') === 'hata' && /Ad yazılmadı/.test(ev('R.pers[1].uyari')), 'norm mevcut 1, maliyet 0; Kontroller HATA, satır işaretli');
  ev(`S.personel[1].ad = 'Yeni öğretmen 1'; touch();`);
  ok(satir('Sınıf Öğretmeni').I === 2 && ev('R.pers[1].Y') > 0 && kontrol('adı boş ama görevi').ok, 'ad yazılınca ikisine de girer, uyarı kalkar');

  console.log('B3, B8, B10) öğrenci indirimleri ve diğer gelir');
  ev(`S.ogr[5].burslu = 18; S.ogr[5].bursOran = null; touch();`); k = kontrol('burs oranı boş');
  ok(k.v === 1 && k.ad.includes(ev('S.ogr[5].ad')), 'burslu 18, oran boş: sınıf adıyla uyarı');
  ev(`Object.assign(S.ogr[5], { burslu: 45, bursOran: 1, kardes: 10, personelCocuk: 4 }); touch();`);
  ok(ev('R.motor[5].G') === 0 && ev('R.motor[5].BB') >= 0 && kontrol('%100’ü aşan').v === 1, 'tümü %100 burslu + kardeş + personel çocuğu: eğitim geliri 0, uyarı');
  ok(Math.abs(ev('R.indirimDokum.fark')) < 1, 'indirim dökümü toplamı tutuyor: ' + ev('R.indirimDokum.fark'));
  ev(`Object.assign(S.ogr[5], { burslu: 5, bursOran: 0.5, kardes: null, personelCocuk: null }); touch();`);
  ok(kontrol('burs oranı boş').ok && kontrol('%100’ü aşan').ok, 'olağan girişte uyarı yok');

  console.log('İndirim toplamı %100’ü aşan sınıf: kayıtlı çalışmada sorulur');
  // 1.1.8 sayfasında açılınca okunan: gelir, vergi öncesi kâr, indirim dökümü toplamı, 9 sınıfın ücret toplamı, 1. sınıfın G katsayısı
  const IND = {"maliyetten": [80662239.68, 7768182.9, 49841536.35, 259000, 292000, 292000, 292000, 292000, 206000, 206000, 206000, 206000, -0.081148],
    "tavandan": [228956798.41, 154437822.84, 151934111.75, 734847, 734847, 682377, 682377, 682377, 773592, 721122, 721122, 721122, -0.144791]};
  const indKur = (k, n, ek) => { const s = JSON.parse(fs.readFileSync(path.join(__dirname, '..', 'web', 'sc_normal.json'), 'utf8')).state; s.params.fiyatKurali = k;
    Object.assign(s.ogr[1], { yen: [n, 0, 0, 0, 0], yeni: [0, 0, 0, 0, 0] }, ek); ev(`loadObj(${JSON.stringify(s)}); go('baslangic');`); };
  const oku = () => J('[E.compute(S).ozet.topGelir, R.ozet.vok, E.compute(S).indirimDokum.toplam, ...E.compute(S).motor.map((o) => o.R + o.Y + o.AG + o.AO + o.AW), R.motor[1].G]');
  const ayni = (a) => oku().every((x, i) => y(x, a[i], i === 12 ? 1e-6 : 0.0051));
  [['maliyetten', 'kademe', 12, { burslu: 10, bursOran: 1, kardes: null, personelCocuk: 6 }], ['tavandan', 'mebbis', 45, { burslu: 45, bursOran: 1, kardes: 10, personelCocuk: 20 }]].forEach(([ad, kr, n, ek]) => {
    const kurI = () => indKur(kr, n, ek), dg = (a) => w.document.querySelector(`#v-baslangic [data-act="${a}"]`);
    kurI(); ok(ayni(IND[ad]) && IND[ad][12] < 0, `${ad}: düğmesiz açılışta ücretler, gelir ve kâr 1.1.8 ile kuruşuna aynı`);
    const m = ham('#indirimMsg').m, tutar = (x) => (x > 0 ? '+' : '') + ev(`fmt(${x}, 'int')`) + ' TL', once = oku();
    ok(m.includes(ev('S.ogr[1].ad') + ':') && /toplamı %1\d\d/.test(m) && kontrol('%100’ü aşan').ad.includes('eksi indirimle'), `${ad}: satır sınıfı ve yüzdesini yazar, Kontroller eksi hesabı söyler`);
    dg('indirim-uygula').click(); const son = oku();
    ok(son[12] === 0 && m.includes(`toplam gelir ${ad === 'maliyetten' ? '—' : tutar(son[0] - once[0])}, vergi öncesi kâr ${tutar(son[1] - once[1])}`) && Math.abs(son[0] - once[0]) > 1 && !msg('#indirimMsg'), `${ad}: “Uygula” sonrası değişim = satırın yazdığı (${tutar(son[0] - once[0])})`);
    ok(Math.abs(ev('E.compute(S).indirimDokum.fark')) < 1 && kontrol('%100’ü aşan').ad.includes('geliri 0 alındı'), `${ad}: indirim dökümü tutar, uyarı kalır`);
    if (ad === 'maliyetten') { const f = J('E.compute(S).motor.map((o) => o.R)'); kurI(); const e = J('E.compute(S).motor.map((o) => o.R)');
      ok(e[1] !== f[1] && m.includes(`eğitim ${ev(`fmt(${e[1]}, 'int')`)} → ${ev(`fmt(${f[1]}, 'int')`)} TL`), `ücret değişimi yazılı: ${e[1]} → ${f[1]}`); }
    kurI(); ok(ev('gecersizMi()') !== !!dg('indirim-uygula'), `${ad}: kâr gösterilmiyorsa soru da sorulmaz`); ham('#indirimMsg'); dg('indirim-kalsin').click(); ok(ayni(IND[ad]) && !msg('#indirimMsg') && kontrol('%100’ü aşan').v === 1, `${ad}: “kalsın” sonuç aynı, uyarı kalır`);
    ev(`loadObj(JSON.parse(JSON.stringify(S))); go('baslangic');`); ok(ayni(IND[ad]) && !msg('#indirimMsg') && ev('S.params.indirimKurali') === 'kalsin', `${ad}: bir daha sorulmaz`);
  });
  indKur('kademe', 45, {}); ok(ev('S.params.indirimKurali') === 'sinirla' && !msg('#indirimMsg'), 'böyle sınıfı olmayan kayıtta satır çıkmaz, kural açılır');
  kur([]);
  ev(`S.params.digerGelir[0].fiyat = 30000; touch();`); k = kontrol('Diğer gelirlerde');
  ok(k.v === 1 && k.ad.includes('Yaz okulu'), 'fiyat 30.000, adet boş: uyarı');
  ev(`S.params.digerGelir[0].adet = 10; touch();`); ok(kontrol('Diğer gelirlerde').ok, 'adet yazılınca kalkar');

  console.log('B4) boş ana varsayım');
  const ze = () => J('R.zorunluEksik');
  const z0 = ze().length;
  for (const [a, m] of [['asgOcak0', '2026 asgari ücreti'], ['asgOcak1', '2027 asgari ücreti'], ['asgOcak2', '2028 asgari ücreti'], ['enflasyon', '2027 enflasyon tahmini'], ['tefeTufe', '(ÜFE + TÜFE) / 2 oranı']]) {
    ev(`window.__x = S.params.${a}; S.params.${a} = null; touch();`); ok(ze().length === z0 + 1 && ze().includes(m), `${a} boş → Eksik veri: ${m}`); ev(`S.params.${a} = window.__x; touch();`);
  }
  ev(`window.__x = S.params.enflasyon2; S.params.enflasyon2 = null; touch();`); ok(ze().length === z0, '2028 enflasyonu boş kalabilir'); ev('S.params.enflasyon2 = window.__x; touch();');

  console.log('B5, B6) ek ödeme anlatımı, asgari ücret altı');
  // kadrolu 5.000: Eyl–Oca 5 ay + Şubat yarım + Mar–May 3 ay + Haziran yarım = 9 aylık
  kur([kisi('Öğretmen A', EG, 'Sınıf Öğretmeni', 60000), kisi('Öğretmen B', EG, 'Sınıf Öğretmeni', 60000, { digerEk: 5000 })]);
  const ek = J('R.bordro[1].slice(8).map((x, i) => x.G - R.bordro[0][8 + i].G)');
  ok(ek.join() === '5000,5000,5000,5000,5000,2500,5000,5000,5000,2500,0,0', 'hesap: ' + ek.join(' '));
  ok(/yılda 9 aylık tutar/.test(ev('HELP_HTML')) && !/bütün aylarda aynen/.test(ev('HELP_HTML')) && ev(`viewPers().includes('Şubat ve Haziran yarım, Temmuz ve Ağustos yok')`), 'başlık ve yardım hesapla aynı');
  kur([kisi('Hizmetli', DS, HZ, 20000), kisi('Hizmetli 2', DS, HZ, 28075.5)]);
  ok(kontrol('asgari ücretin altında kalan').v === 1, '20.000 net: Kontroller’de 1 kişi');
  // 28.075 × 36.521,10 ÷ 28.075,50 = 36.520; × 53.000 ÷ 36.521,10 = 52.998 (2 TL pay içinde)
  kur([kisi('Hizmetli', DS, HZ, 28075)]); ok(ev('R.pers[0].S') === 36520 && kontrol('asgari ücretin altında kalan').v === 0, 'kuruşsuz yazılan 28.075: yanlış uyarı yok');

  console.log('Vergi dilimleri');
  kur([]);
  ok(J('S.params.gvLimit1').join() === '240000,500000,1900000,6700000', '2027 beklentisi');
  // × 1,27: 304.800 → 300.000; 635.000 → 630.000; 2.413.000 → 2.400.000; 8.509.000 → 8.500.000
  ok(J('R.derived.lim2').slice(0, 4).join() === '300000,630000,2400000,8500000', '2028 = 2027 × 1,27, iki anlamlı basamağa aşağı');
  ev(`S.params.gvLimit1 = [190000, 400000, 1500000, 5300000]; S.params.enflasyon = 0.2783; touch();`);
  ok(J('R.derived.lim2').slice(0, 4).join() === '240000,510000,1900000,6700000', '190.000 × 1,2783 = 242.877 → 240.000; 1.917.450 → 1.900.000; 6.774.990 → 6.700.000');
  ev(`S.params.asgOcak2 = 80000; touch();`); ok(J('R.derived.lim2')[0] === 240000, 'asgari ücret oranı dilimi değiştirmez');
  ev(`S.params.gvLimit1 = [100000, 250000, 1000000, 5000000]; S.params.enflasyon = 0.2; touch();`);
  ok(J('R.derived.lim2').slice(0, 4).join() === '120000,300000,1200000,6000000', 'tam sayılarda ondalık kayması yok');
  kur([]); ok(J('yearRollover(S, R)').params.gvLimit1.join() === '300000,630000,2400000,8500000', 'yıl devri: yeni yılın dilimi = bu yılın “sonraki yıl” dilimi');
  const kay = `(() => { const s = JSON.parse(JSON.stringify(S)); s.params.gvLimit1 = [228000, 480000, 1800000, 6360000]; delete s.params.dilimKurali; delete s.ui; loadObj(s); go('baslangic'); })()`, ac = "R.gecersiz = []; updateView('baslangic')";
  ok(!msg('#dilimMsg'), 'yeni çalışmada bilgi satırı yok');
  ev(kay); ok(ev('gecersizMi()') && !msg('#dilimMsg'), 'etkisi söylenemezken (kapı kapalı) sorulmaz'); ev(ac); let dm = msg('#dilimMsg');
  ok(J('S.params.gvLimit1')[0] === 228000 && ev('R.derived.lim2[0]') === 331000 && dm.includes('240.000 / 500.000 / 1.900.000 / 6.700.000') && dm.includes('331.000 / 697.000 / 2.612.000 / 9.230.000 → 300.000 / 630.000 / 2.400.000 / 8.500.000') && /tahmin/.test(dm), 'kayıtlı çalışma eski hâliyle; satır iki değişikliği birlikte yazar');
  w.document.querySelector('#v-baslangic [data-act="dilim-uygula"]').click(); ok(J('S.params.gvLimit1')[3] === 6700000 && ev('R.derived.lim2[0]') === 300000 && !msg('#dilimMsg'), 'tek düğme ikisini uygular');
  ev(kay); ev(ac); w.document.querySelector('#v-baslangic [data-act="dilim-kapat"]').click(); ok(J('S.params.gvLimit1')[0] === 228000 && ev('R.derived.lim2[0]') === 331000 && !msg('#dilimMsg'), '“Bu çalışmadaki kalsın”: ikisi de eski');
  ev(`loadObj(JSON.parse(JSON.stringify(S))); go('baslangic'); ${ac}`); ok(!msg('#dilimMsg') && /asgari ücret artışına göre/.test(msg('#dilimKural')), 'bir daha sorulmaz; Varsayımlar geçerli kuralı yazar');
  w.document.querySelector('#dilimKural [data-act]').click(); ok(ev('R.derived.lim2[0]') === 280000 && J('S.params.gvLimit1')[0] === 228000 && /enflasyona göre/.test(msg('#dilimKural')), 'Varsayımlar’dan değiştirilir (228.000 × 1,27 = 289.560 → 280.000)');
  w.document.querySelector('#dilimKural [data-act]').click(); ok(ev('R.derived.lim2[0]') === 331000, 've geri alınır');
  ev(kay.replace('228000, 480000', '230000, 480000')); ev(ac); ok(/sınırlarınız aynen kalır/.test(msg('#dilimMsg')), 'kurumun değiştirdiği sınırda yalnız kural sorulur');
  w.document.querySelector('#v-baslangic [data-act="dilim-uygula"]').click(); ok(J('S.params.gvLimit1')[0] === 230000 && ev('R.derived.lim2[0]') === 290000, 'kurumun 230.000’i ezilmez; 292.100 → 290.000');
  kur([]);
  ok(/enflasyona göre/.test(ev('viewVars ? viewVars() : ""')) && !/2026 tarifesi \+ %20/.test(ev('viewVars()')) && !/2026 \+ %20/.test(ev('HELP_HTML')), 'Varsayımlar ve yardım metni');
  ev('ACT.sample(); go("baslangic");');
  ok(!msg('#birimMsg') && !msg('#dilimMsg') && ev('R.sinirDisi.length') === 0, 'örnek veride geçiş notu yok');
  ok(!errors.length, 'hata yok ' + JSON.stringify(errors.slice(0, 2)));
  console.log(fail ? `\n${fail} test BAŞARISIZ` : '\nV.1.1.9 PLANLAMA TESTLERİ GEÇTİ');
  process.exit(fail ? 1 : 0);
}, 300);
