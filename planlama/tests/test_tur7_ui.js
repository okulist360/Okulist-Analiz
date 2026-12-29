// V.1.2, 7. düzeltme (25.12.2026): boş bırakılan bordro, vergi, tavan ve ek ders varsayımı eksik veri sayılır; 0 yazılırsa hesap sürer, uyarı çıkar;
// kırmızı kutunun bağlantısı kutunun bulunduğu sayfaya götürür. Veriler HAYALİDİR.
const { JSDOM, VirtualConsole } = require('jsdom');
const fs = require('fs'), path = require('path');
const html = fs.readFileSync(path.join(__dirname, '..', 'web', 'Kayit_Ucreti_Planlama.html'), 'utf8');
let fail = 0; const ok = (c, m) => { if (!c) { fail++; console.log('  ✗', m); } else console.log('  ✓', m); };
const errors = [], vc = new VirtualConsole(); vc.on('jsdomError', (e) => errors.push(String(e.detail || e.message || e)));
const w = new JSDOM(html, { runScripts: 'dangerously', pretendToBeVisual: true, url: 'http://localhost/', virtualConsole: vc }).window;
w.confirm = () => true; w.alert = () => {};
const ev = (c) => w.eval(c), J = (c) => JSON.parse(w.eval(`JSON.stringify(${c})`));
let TEMEL = null;      // örnek veri bir kez kurulur, her deneme onun kopyasıyla başlar (hız)
const kur = (kod) => { if (!TEMEL) { ev('ACT.sample(); S.params.kitapUygulamaOran = 0.9;'); TEMEL = ev('JSON.stringify(S)'); } w.__T = TEMEL; ev(`(() => { S = JSON.parse(window.__T); ${kod || ''}; recalc(); })()`); }, ze = () => J('R.zorunluEksik');
const uyar = () => J('R.ozet.kontrol.filter((k) => !k.ok).map((k) => k.ad)').filter((a) => /0 yazılmış – hesap 0 ile/.test(a));
setTimeout(() => {
  console.log('R3) boş varsayım kârı milyonlarca TL değiştirmez');
  kur(); const vok = ev('R.ozet.vok'), vsk = ev('R.ozet.vsk');
  ok(!ze().length && !uyar().length && !ev('gecersizMi()'), 'tam veride eksik ve 0 uyarısı yok');
  for (const [k, ad, sifir] of [['sgkIsci', 'SGK işçi payı', 1], ['damga', 'damga vergisi oranı', 1], ['ayHafta', 'aylık hafta katsayısı', 1], ['dersHaftasi', 'yıllık ders haftası', 1],
    ['mebDiger', 'diğer hizmetler MEB katsayısı', 1], ['ekUcret', 'saatlik net ek ders ücreti', 1], ['kvOrani', 'kurumlar vergisi oranı', 1], ['sgkTavanKat', 'SGK tavanı katsayısı', 0]]) {
    kur(`S.params.${k} = null`); const fark = Math.max(Math.abs(ev('R.ozet.vok') - vok), Math.abs(ev('R.ozet.vsk') - vsk));
    ok(ze().join() === ad && ev('gecersizMi()') && fark > 400000, `${k} boş: “${ze().join()}” eksik, kâr gizli (gösterilseydi ${(fark / 1e6).toFixed(1).replace('.', ',')} milyon TL oynardı)`);
    kur(`S.params.${k} = 0`);
    ok(sifir ? !ze().length && !ev('gecersizMi()') && uyar().length === 1 && uyar()[0].includes(ad) : ze().join() === ad, `${k} 0: ${sifir ? 'geçerli, uyarı yazar' : 'hesap yapılamaz, eksik sayılır'}`);
  }
  kur('S.params.sgkIsci = null'); ev(`go('sonuc')`);
  ok(!/159[.,]/.test(ev(`$('#v-sonuc').textContent`)) && !/TAMAM/.test(ev(`go('baslangic'), Array.from(document.querySelectorAll('#v-baslangic tr, #v-baslangic .step')).filter((x) => /Kâr \\/ zarar/.test(x.textContent)).map((x) => x.textContent).join()`)),
    'işçi payı boşken 159,1 milyon ve TAMAM görünmez');
  for (const [k, ad] of [['gvOran.2', 'gelir vergisi dilim oranı'], ['gvLimit1.2', 'gelir vergisi dilim sınırı'], ['ekKats.12', 'ek ders takvimi katsayısı'], ['ucretli.12', 'ders saat ücretli takvimi katsayısı']]) {
    kur(`S.params.${k.replace(/\.(\d+)/, '[$1]')} = null`); ok(ze().join() === ad && ev('gecersizMi()'), `${k} boş: “${ad}” eksik`);
  }
  kur('S.params.gvOran[2] = 0'); ok(!ze().length && /gelir vergisi dilim oranı/.test(uyar()[0] || ''), 'dilim oranı 0: geçerli, uyarı yazar');
  console.log('S2) yemek ve kitap marjı, ilan ücreti, boş sayılan kutular');
  const bosU = () => J('R.ozet.kontrol.filter((k) => !k.ok).map((k) => k.ad)').filter((a) => /^Boş bırakılmış kutu/.test(a)).join(), KD = "S.params.fiyatKurali = 'kademe';";
  kur(KD); const kv = ev('R.ozet.vok'); ok(!ze().length && !bosU(), 'kademe bazında tür, tam veri: eksik yok');
  for (const [k, ad] of [['yemekMarj', 'hedef kâr marjı – yemek'], ['kitapMarj', 'hedef kâr marjı – kitap-kırtasiye']]) {
    kur(`${KD} S.params.${k} = null`); ok(ze().join() === ad && ev('gecersizMi()'), `${k} boş: “${ze().join()}” eksik, kâr gizli (fark ${Math.round(ev('R.ozet.vok') - kv)} TL)`);
    ev(`go('sonuc')`); ok(ev(`$('#v-sonuc').textContent`).includes('Eksik veri: ' + ad), `${k}: Sonuç sayfası boş kutunun adını yazar`);
    kur(`${KD} S.params.${k} = 0`); ok(!ze().length && !ev('gecersizMi()') && !uyar().length, `${k} 0: geçerli`);
    for (const t of ['mebbis', 'paket']) { kur(`S.params.fiyatKurali = '${t}'`); const a = ev('R.ozet.vok'); kur(`S.params.fiyatKurali = '${t}'; S.params.${k} = null`); ok(!ze().length && ev('R.ozet.vok') === a, `${k} boş, ${t}: hesapta yok, istenmez`); }
  }
  for (const t of ['mebbis', 'paket']) {
    kur(`S.params.fiyatKurali = '${t}'; S.ucret.ilan[0][0] = null`); ok(/^geçen yıl eğitim ücreti – /.test(ze().join()) && ev('gecersizMi()') && J('R.gecersiz')[0].go === 'fiyat', `${t}: yalnız eğitim ücreti boş sınıf eksik sayılır (${ze().join()})`);
    kur(`S.params.fiyatKurali = '${t}'; S.ucret.ilan[0] = S.ucret.ilan[0].map(() => null)`); ok(ze().length && ze().every((x) => / – Ana Sınıfı/.test(x)) && ev('gecersizMi()'), `${t}: bütün ücretleri boş sınıf sınıf ve alan adıyla sorulur (${ze().join()})`);
    kur(`S.params.fiyatKurali = '${t}'; S.ucret.ilan[0] = [0, 0, 0, 0, 0]`); ok(!ze().length && Math.abs(ev('R.ozet.vok')) < 1e9 && /yeni açılan sınıf/.test(J('eksikAd(R.eksik.uyari)').join()), `${t}: ücretlerine 0 yazılmış (yeni açılan) sınıf kilitlemez, uyarı yazar`);
  }
  for (const t of ['mebbis', 'paket', 'kademe']) { kur(`S.params.fiyatKurali = '${t}'; S.params.hedefMarj = null`); ok(ze().some((x) => /hedef kâr marjı/.test(x)) !== /hedef kâr oranı/.test(bosU()), `hedef kâr oranı boş, ${t}: ya eksik sayılır ya uyarı yazar`); }
  kur('S.params.fiyatKurali = null'); ok(ze().includes('çalışma türü'), 'çalışma türü boş: eksik');
  for (const [kod, ad] of [['S.params.donem[1].indirim', '2. dönem indirimi'], ['S.params.sadakat', 'kayıt yenileme indirimi'], ['S.params.kardesIndirim', 'kardeş indirimi'], ['S.params.personelIndirim', 'personel çocuğu indirimi'],
    ['S.params.idariIndirim', 'idari personel çocuğu indirimi'], ['S.params.finansalOran', 'peşin ödeme indirimi'], ['S.params.yuvarlama', 'fiyat yuvarlama'], ['S.params.enflasyon2', 'enflasyon tahmini'], ['S.params.takUcret', 'takviye ders saat ücreti'], ['S.params.hedefMarj', 'hedef kâr oranı']]) {
    kur(`${kod} = null`); ok(!ze().length && bosU().includes(ad), `${kod} boş: kâr görünür, nasıl sayıldığı Kontroller'de yazar`);
    kur(`${kod} = 0`); ok(!bosU(), `${kod} 0: satır kalkar`);
  }
  kur('S.params.gvLimit1[4] = null; S.params.takUcret = null; S.params.enflasyon2 = null; S.params.sgkIsciEmekli = null; S.params.sgkIsverenEmekli = null');
  ok(!ze().length, 'boşken karşılığı bilinen kutular (5. dilim sınırı, takviye ücreti = ek ders ücreti, sonraki yıl enflasyonu, emekli payları) eksik sayılmaz');
  kur('S.params.sadakat = null; S.params.donem[0].indirim = null; S.params.kardesIndirim = null'); ok(!ze().length, 'indirim oranı boş: indirim yok demektir, eksik sayılmaz');
  kur('S.personel.forEach((p) => { p.ekSaat = null; }); S.params.ekUcret = null');
  const kull = Math.abs(ev('etkiHesap((s) => { s.params.ekUcret = 186; }).kar')) > 0.5; ok(ze().includes('saatlik net ek ders ücreti') === kull, 'ek ders ücreti yalnız hesapta kullanılıyorsa istenir');
  kur('S.personel.forEach((p) => { p.ad = null; }); ["sgkIsci", "damga", "sgkTavanKat"].forEach((k) => { S.params[k] = null; }); S.params.gvOran[1] = null');
  ok(!ze().some((x) => /SGK işçi|damga|tavan|dilim/.test(x)), 'personel yokken bordro oranları istenmez');
  const p = ev('performance.now()'); kur(); for (let i = 0; i < 20; i++) ev('eksikGiris()'); ok(ev('performance.now()') - p < 3000, 'dolu çalışmada kapı ek hesap yapmaz');

  console.log('U2–U4) geçen yıl ücreti boş sınıf');
  const uy = () => J("eksikAd(R.eksik.uyari.filter((x) => x.go === 'fiyat'))").join('|'), gor = (v) => { ev(`go('${v}')`); const e = w.document.querySelector(`#v-${v}`); return e.textContent + Array.from(e.querySelectorAll('input')).map((i) => ` ${i.value} ${i.placeholder}`).join(''); };
  const TUR = (t) => `S.params.fiyatKurali = '${t}';`;
  for (const t of ['mebbis', 'paket']) {
    kur(`${TUR(t)} S.ucret.ilan[0][0] = null; S.ucret.karar[0][0] = 500000`); ok(!ze().length && !ev('gecersizMi()') && Math.abs(ev('R.ozet.vok')) < 1e9, `${t}: geçen yıl ücreti boş, bu yılın kararı 500.000 – kâr görünür`);
    kur(`${TUR(t)} S.ucret.ilan[0][0] = 0; S.ucret.karar[0][0] = 500000`); ok(!ze().length, `${t}: geçen yıl ücreti 0, karar yazılı – kâr görünür`);
    kur(`${TUR(t)} S.ucret.ilan[1][0] = null; S.ucret.karar[1][0] = 500000`); ok(ze().join() === 'geçen yıl eğitim ücreti – 1. Sınıf (2. Sınıf tavanı için)', `${t}: 2. sınıfın tavanı 1. sınıfın ücretinden: ${ze().join()}`);
    kur(`${TUR(t)} S.ucret.ilan[0][3] = null`); ok(ze().join() === 'geçen yıl yemek ücreti – Ana Sınıfı' && J('R.gecersiz')[0].go === 'fiyat', `${t}: yemek boş – ${ze().join()}`);
    kur(`${TUR(t)} S.ucret.ilan[0][3] = 0`); ok(!ze().length && !uy(), `${t}: yemek 0 – hizmet yok, sorulmaz`);
    kur(`${TUR(t)} S.params.kitapUygulamaOran = null; S.ucret.ilan[2][4] = null`); ok(!ze().length && /kitap-kırtasiye ücreti – 2\. Sınıf.*kâr değişmez/.test(uy()), `${t}: kitap boş, gelir uygulama fiyatından – kâr görünür, uyarı yazar`);
    kur(`${TUR(t)} S.ucret.ilan[2][4] = null; S.params.kitapUygulamaOran = 0.8`); ok(ze().join() === 'geçen yıl kitap-kırtasiye ücreti – 2. Sınıf (3. Sınıf tavanı için)', `${t}: kitap boş – ${ze().join()}`);
    kur(`${TUR(t)} S.ucret.ilan[5][1] = null`); ok(!ze().length && /^geçen yıl etüt ücreti – 5\. Sınıf/.test(uy()) && bosU().includes('5. Sınıf'), `${t}: etüt boş, alan öğrenci yazılmamış – kâr görünür, uyarı: ${uy()}`);
    kur(`${TUR(t)} S.ucret.ilan[5][1] = null; S.ogr[5].etutAlan = 40`); ok(/^geçen yıl etüt ücreti – 5\. Sınıf/.test(ze().join()), `${t}: etüt boş, 40 öğrenci yazılı – eksik`);
    kur(`${TUR(t)} S.ucret.ilan[5][1] = null; S.ogr[5].etutAlan = 0; S.ogr[6].etutAlan = 0`); ok(!ze().length && !uy(), `${t}: etüt alan yok – ne eksik ne uyarı`);
    kur(`${TUR(t)} S.ucret.ilan.forEach((u) => { u[3] = null; })`); ok(!ze().length && /yemek ücreti – bütün sınıflar/.test(uy()), `${t}: yemek bütün sınıflarda boş – kilitlenmez, uyarı yazar`);
    kur(`${TUR(t)} S.ucret.ilan.forEach((u) => { u[3] = 0; })`); ok(!ze().length && !uy(), `${t}: yemek bütün sınıflarda 0 – uyarı yok`);
    kur(`${TUR(t)} S.ogr[0].yen = [0,0,0,0,0]; S.ogr[0].yeni = [0,0,0,0,0]; S.ogr[0].mevcut = 0; S.ucret.ilan[0][3] = null; S.ucret.ilan[0][0] = null`); ok(!ze().some((x) => /geçen yıl/.test(x)), `${t}: öğrencisiz sınıf sorulmaz`);
    kur(`${TUR(t)} S.ucret.ilan[0][0] = null`);
    const buyuk = J('Object.keys(TITLES)').filter((v) => /\d{1,3}(\.\d{3}){3,}|NaN|undefined/.test(gor(v)) && v !== 'ig' && v !== 'mizan');
    ok(!buyuk.length, `${t}: eğitim ücreti boş – hiçbir sayfada milyarlık ya da okunmaz sayı yok ${buyuk.join()}`);
    ok(['fiyat', 'veli', 'ucret'].every((v) => /Boş kutu: geçen yıl eğitim ücreti – Ana Sınıfı/.test(gor(v))) && /Ana Sınıfı—/.test(gor('veli')), `${t}: Fiyatlar, Veli Ücret Listesi ve Fiyat Politikası “—” ve eksik kutuyu yazar`);
    ev('window.__c = {}; window.__d = window.__d || download; download = (a, b) => { window.__c[a.replace(/_\\d.*/, "")] = b; }; ACT["csv-veli"](); ACT["csv-ozet"]()'); const c = J('window.__c');
    ok(Object.keys(c).length === 2 && Object.values(c).every((x) => /Ana Sınıfı;.*—/.test(x) && !/NaN|\d{10}/.test(x)) && Object.values(c).filter((x) => /Boş kutu: geçen yıl eğitim/.test(x)).length === 1 && Object.values(c).filter((x) => /Ücretler kesin değildir; okul hesabını tamamlamamıştır\./.test(x) && !/Boş kutu/.test(x)).length === 1, `${t}: CSV dosyaları da “—” yazar; veli listesinde tek cümle, okulun dosyasında kutu adı`); ev('download = window.__d');
    ok(/hesaplanamıyor/.test(ev('yilDevriEngeli()') || ''), `${t}: hesaplanamayan ücret yeni yıla devredilmez`);
  }
  kur(`${TUR('paket')} S.ucret.ilan.forEach((u) => { u[1] = 0; }); S.ucret.ilan[2] = [0, 0, 0, 0, 0]`);
  ok(ev('R.motor.every((o) => !(o.R > 1e8) && !(o.AO > 1e8))') && /yeni açılan sınıf/.test(uy()), 'tek paket: etütsüz okulda ücretleri 0 yazılmış sınıf 1 trilyon TL üretmez, uyarı yazar');

  kur(`${TUR('mebbis')} S.ucret.ilan.forEach((u) => { u[2] = 0; }); S.ucret.ilan[8][2] = null; S.ogr[8].takviyeAlan = 20`); ok(/takviye ders ücreti – 8\. Sınıf/.test(uy()), `mebbis: tek takviye ücreti boş – uyarı: ${uy()}`);
  const ob = () => J('R.ozet.kontrol.filter((k) => !k.ok).map((k) => k.ad)').filter((a) => /Öğrenci tablosunda/.test(a)).join();
  kur(); ok(!ob(), 'örnek veride boş öğrenci kutusu uyarısı yok');
  for (const [k, ad] of [['yen[1]', '2. dönem kayıt yenileme – 3. Sınıf'], ['yeni[0]', '1. dönem yeni kayıt – 3. Sınıf']]) { kur(`S.ogr[3].${k} = null`); ok(ob().includes(ad) && !ze().length, `öğrenci kutusu ${k} boş: ${ad}`); kur(`S.ogr[3].${k} = 0`); ok(!ob(), `${k} 0: uyarı yok`); }
  kur('S.ogr.forEach((r, i) => { r.kardes = 4; r.etutAlan = 10; }); S.ogr[3].kardes = null; S.ogr[3].etutAlan = null'); ok(/kardeş indirimli – 3\. Sınıf \(0\)/.test(ob()) && /etüt alan – 3\. Sınıf \(sınıfın tamamı\)/.test(ob()), 'kardeş ve etüt alan kutusu boş: uyarı nasıl sayıldığını yazar');

  console.log('Mezun kutusu ve öbür kutuların bağlantısı');
  kur('S.params.mezunOgr = 7.5'); ok(J('R.gecersiz').some((x) => /kesirli sayı/.test(x.neden) && x.go === 'ogrenci' && /^Öğrenci/.test(x.neden)), 'mezun öğrenci 7,5: uyarı Öğrenci sayfasına götürür');
  // her sayfa bir kez açılır; hangi kutunun hangi sayfalarda olduğu toplanır, sonra bağlantı bu listeyle karşılaştırılır
  kur(); const yer = {}, sec = 'input[data-path^="params."][data-t="int"], input[data-path^="params."][data-t="num"]';
  ev('Object.keys(TITLES)').forEach((v) => { ev(`go('${v}')`); w.document.querySelectorAll(`#v-${v}`).forEach((s) => s.querySelectorAll(sec).forEach((el) => { (yer[el.dataset.path] = yer[el.dataset.path] || []).push(v); })); });
  const hedef = J(`${JSON.stringify(Object.keys(yer))}.map((p) => [p, yolEkran(p)])`), yanlis = hedef.filter(([p, g]) => !yer[p].includes(g)).map((x) => x.join(' → '));
  ok(hedef.length > 80 && yer['params.mezunOgr'].includes('ogrenci'), `${hedef.length} sayı kutusu denetlendi`);
  ok(!yanlis.length, 'sayı kutularının bağlantısı kutunun bulunduğu sayfayı açar ' + yanlis.join(', '));
  ok(errors.length === 0, 'tarayıcı hatası yok ' + errors.slice(0, 2).join(' | '));
  console.log(fail ? `\n${fail} HATA` : '\nTÜMÜ GEÇTİ'); process.exit(fail ? 1 : 0);
}, 600);
