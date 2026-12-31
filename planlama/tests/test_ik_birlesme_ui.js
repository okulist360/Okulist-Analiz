// İK dosyasını içeri alma: ikinci dosyada ezilenler listesi, iki tarafın ayrı eklediği kişi, ana çalışmada silinen kişi; bozuk liste; kesirli grup büyüklüğü. Adlar HAYALİDİR.
const { JSDOM, VirtualConsole } = require('jsdom');
const fs = require('fs'), path = require('path');
const html = fs.readFileSync(process.argv[2] || path.join(__dirname, '..', 'web', 'Kayit_Ucreti_Planlama.html'), 'utf8');
let fail = 0; const ok = (c, m) => { if (!c) { fail++; console.log('  ✗', m); } else console.log('  ✓', m); };
const hata = [], vc = new VirtualConsole(); vc.on('jsdomError', (e) => hata.push(String(e.detail || e.message || e)));
const w = new JSDOM(html, { runScripts: 'dangerously', pretendToBeVisual: true, url: 'http://localhost/', virtualConsole: vc }).window; w.confirm = () => true; w.alert = () => {}; w.scrollTo = () => {};
const ev = (c) => w.eval(c), J = (c) => JSON.parse(ev(`JSON.stringify(${c})`)), q = (s) => w.document.querySelector(s), yazi = (s) => (q(s) ? q(s).textContent.replace(/\s+/g, ' ') : '');
const kisi = (id, ad, ek) => Object.assign(J('clone(DEFAULTS.personel[0])'), { id, ad, tur: 'Kadrolu', sinif: 'Eğitim personeli', gorev: 'Sınıf Öğretmeni', mevcutNet: 50000 }, ek);
const kur = (l) => { w.__p = JSON.stringify(l); ev(`(() => { const s = clone(DEFAULTS); JSON.parse(window.__p).forEach((p, i) => { s.personel[i] = p; }); s.personel.length = 12; s.params.gorevDisi = [{ id: 'g1', ad: 'Hayali görev', katsayi: 2 }]; loadObj(s); JSON.parse(window.__p).forEach((p, i) => { S.personel[i] = p; }); touch(); go('personel'); })()`); };
const al = (personel, taban) => { w.__v = JSON.stringify({ personel, taban: Object.fromEntries(taban.map((p) => [p.id, p])) }); ev('ikIceriHazirla({ okul: S.meta.okul, butceYili: S.meta.butceYili, tarih: "2026-12-29" }, JSON.parse(window.__v))'); };
const uygula = () => ev(`ACT['ik-uygula']()`), P = (ad) => J('S.personel').filter((p) => p.ad === ad);
const sec = (k, v) => { const e = Array.from(w.document.querySelectorAll('[data-ikc]')).find((x) => x.dataset.ikc === k && x.value === v); if (!e) return false; e.checked = true; e.dispatchEvent(new w.Event('change', { bubbles: true })); return true; };
setTimeout(() => {
  const a = kisi('a1', 'Hayali Bir'), b = kisi('b1', 'Hayali İki');
  // ezilenler listesi: birinci dosyanın listesi kapatılmadan ikinci dosya alınır
  kur([kisi('a1', 'Hayali Bir', { mevcutNet: 52000 }), kisi('b1', 'Hayali İki', { digerEk: 1000 })]);
  al([kisi('a1', 'Hayali Bir', { mevcutNet: 55000 }), b], [a, b]); uygula(); const l1 = J('S.ui.ikEzilen || []');
  al([kisi('a1', 'Hayali Bir', { mevcutNet: 55000 }), kisi('b1', 'Hayali İki', { digerEk: 2000 })], [kisi('a1', 'Hayali Bir', { mevcutNet: 55000 }), b]); uygula();
  ok(l1.length === 1 && J('S.ui.ikEzilen').length === 2 && /52\.000 → 55\.000/.test(yazi('#ikEzilen')) && /1\.000 → 2\.000/.test(yazi('#ikEzilen')), 'ikinci dosyada ilk liste silinmez: ' + yazi('#ikEzilen').slice(0, 260));
  ev(`ACT['ik-ezilen-tamam']()`); ok(!q('#ikEzilen') && ev('S.ui.ikEzilen === undefined'), 'kullanıcı kapatınca liste kalkar');
  // iki tarafın ayrı eklediği aynı kişi: İK'nın boş kutusu ana değeri silmez, dolu kutusu listede görünür
  kur([a, kisi('x9', 'Hayali Üç', { maasaDahil: 18, ekDers: 5, mevcutNet: 60000, digerEk: 700, gorevSaat: { g1: 2 } })]);
  al([a, kisi('y9', 'Hayali Üç', { maasaDahil: null, ekDers: 6, mevcutNet: 61000, digerEk: null })], [a]);
  ok(/Ders saati çakışması \(1\)/.test(yazi('#ikIceriKart')) && /5/.test(yazi('#ikCakisma')) && /60\.000 → 61\.000/.test(yazi('#ikEzilecek')), 'iki tarafta da dolu değer onaydan önce görünür'); uygula();
  const u = P('Hayali Üç'); ok(u.length === 1 && u[0].maasaDahil === 18 && u[0].digerEk === 700 && u[0].ekDers === 6 && u[0].mevcutNet === 61000 && u[0].gorevSaat && u[0].gorevSaat.g1 === 2, 'boş kutu ana değeri silmez: ' + JSON.stringify(u.map((p) => [p.maasaDahil, p.ekDers, p.digerEk, p.mevcutNet, p.gorevSaat])));
  // ana çalışmada silinmiş kişi: İK dokunmadıysa varsayılan “Ekleme”
  kur([a]); al([a, b], [a, b]);
  ok(/Eklenen kişiler \(0\)/.test(yazi('#ikIceriKart')) && /Ana çalışmada silinmişti \(1\): ?Hayali İki/.test(yazi('#ikSilinen')), 'silinen kişi işaretli, eklenenlerde değil: ' + yazi('#ikSilinen'));
  ok(ev('IK_BEKLEYEN.f.bos') === true && Math.abs(ev('IK_BEKLEYEN.f.y1 - IK_BEKLEYEN.f.y0')) < 0.01, 'maliyet değişmez');
  ok(sec('sil|b1', 'ekle') && /Eklenen kişiler \(1\)/.test(yazi('#ikIceriKart')), '“Yeniden ekle” seçilince eklenir'); uygula(); ok(P('Hayali İki').length === 1, 'onayla listeye girer');
  // İK bir değerini değiştirmiş olsa da silinen kişi kendiliğinden geri gelmez; seçilirse eklenir
  kur([a]); al([a, kisi('b1', 'Hayali İki', { mevcutNet: 58000 })], [a, b]);
  ok(/Eklenen kişiler \(0\)/.test(yazi('#ikIceriKart')) && /Ana çalışmada silinmişti \(1\): ?Hayali İki/.test(yazi('#ikSilinen')) && Array.from(w.document.querySelectorAll('[data-ikc="sil|b1"]')).find((x) => x.checked).value === 'ekleme', 'İK değiştirdiyse de varsayılan “Ekleme”');
  ok(Math.abs(ev('IK_BEKLEYEN.f.y1 - IK_BEKLEYEN.f.y0')) < 0.01 && !!q('#ikIceriToplam') && sec('sil|b1', 'ekle') && /Eklenen kişiler \(1\)/.test(yazi('#ikIceriKart')) && ev('IK_BEKLEYEN.f.y1 - IK_BEKLEYEN.f.y0') > 0, 'maliyet farkı seçime göre yazar'); uygula();
  ok(P('Hayali İki').length === 1 && P('Hayali İki')[0].mevcutNet === 58000, 'seçilince İK değeriyle gelir');
  // İK'nın boşalttığı kutu ana değeri hiçbir durumda silmez, listede yazar (iki taraf da değiştirmiş; ders saati ve ders dışı görev de)
  const c0 = kisi('c1', 'Hayali Dört', { digerEk: 500, ekDers: 4, gorevSaat: { g1: 1 } });
  kur([kisi('c1', 'Hayali Dört', { digerEk: 900, ekDers: 6, gorevSaat: { g1: 3 } })]);
  al([kisi('c1', 'Hayali Dört', { digerEk: null, ekDers: null })], [c0]);
  ok(/3 kutu/.test(yazi('#ikBosalan')) && /Hayali Dört/.test(yazi('#ikBosalan')) && /900/.test(yazi('#ikBosalan')) && /Hayali görev: ?İK dosyasında boş bırakılmış, 3 korundu/.test(yazi('#ikBosalan')) && !q('#ikEzilecek'), 'boşaltılan kutu onaydan önce listede: ' + yazi('#ikBosalan'));
  ok(!q('#ikCakisma'), 'boş ders saati çakışma olarak sorulmaz'); uygula();
  const d1 = P('Hayali Dört')[0]; ok(d1.digerEk === 900 && d1.ekDers === 6 && d1.gorevSaat && d1.gorevSaat.g1 === 3, 'ana değerler silinmez: ' + JSON.stringify([d1.digerEk, d1.ekDers, d1.gorevSaat]));
  // ana çalışma kutuya dokunmamış, İK boşaltmış: değer ve toplam aynı kalır, kart kişiyi ve kutuyu yazar
  const e0 = kisi('e1', 'Hayali Beş', { mevcutNet: 60000, kira: 9000, ekDers: 4, digerEk: 0, gorevSaat: { g1: 1 } }), fark = () => ev('IK_BEKLEYEN.f.y1 - IK_BEKLEYEN.f.y0');
  for (const [k, ad, deger] of [['kira', 'kira', '9.000'], ['mevcutNet', 'mevcut net maaş', '60.000'], ['ekDers', 'ek ders', '4']]) {
    kur([e0]); al([Object.assign({}, e0, { [k]: null })], [e0]); const m = yazi('#ikBosalan');
    ok(m.includes('Hayali Beş') && m.toLowerCase().includes(ad + ': i̇k dosyasında boş bırakılmış, ' + deger + ' korundu') && Math.abs(fark()) < 0.01 && !q('#ikCakisma') && ev('IK_BEKLEYEN.f.maas.length') === 0, `İK ${ad} kutusunu boşalttı: kart yazar, toplam değişmez: ${m}`);
  }
  kur([e0]); al([Object.assign({}, e0, { kira: null, mevcutNet: null, ekDers: null, gorevSaat: undefined, digerEk: null, yol: 700 }), b], [e0]);
  ok(/5 kutu/.test(yazi('#ikBosalan')), 'beş boş kutunun hepsi yazar: ' + yazi('#ikBosalan')); uygula();
  let e1 = P('Hayali Beş')[0]; const hepsi = (x) => x.kira === 9000 && x.mevcutNet === 60000 && x.ekDers === 4 && x.digerEk === 0 && x.gorevSaat && x.gorevSaat.g1 === 1 && x.yol === 700;
  ok(hepsi(e1), 'boş kutular korunur, dolu değişiklik uygulanır: ' + JSON.stringify([e1.kira, e1.mevcutNet, e1.ekDers, e1.digerEk, e1.gorevSaat, e1.yol]));
  ev('loadObj(JSON.parse(JSON.stringify(S)))'); e1 = P('Hayali Beş')[0]; ok(hepsi(e1), 'kaydedilip açılınca aynı');
  // dağıtım oranı üç kutusuyla bir bütündür: biri bile boşsa hiçbiri uygulanmaz, kart kişiyi, boş kutuyu ve İK'nın yazdığını söyler; üçü doluysa (0 dahil) uygulanır
  const f0 = kisi('f1', 'Hayali Altı', { pay: [50, 30, 20] }), payi = () => P('Hayali Altı')[0].pay, kademe = () => J('[0, 1, 2].map((k) => R.pers[0].pay[k] * R.pers[0].Y)');
  const oranla = (ana, ikPayi, taban) => { kur([Object.assign({}, f0, { pay: ana })]); const k = kademe(); al([Object.assign({}, f0, { pay: ikPayi, yol: 700 })], [Object.assign({}, f0, { pay: taban || ana })]); return k; };
  for (const [ik, kutu, yazdi] of [[[50, null, 20], 'İlkokul kutusu boş', '%50 / boş / %20'], [[70, null, 30], 'İlkokul kutusu boş', '%70 / boş / %30'], [[null, 60, 40], 'Anaokulu kutusu boş', 'boş / %60 / %40'], [[100, null, null], 'İlkokul ve Ortaokul kutuları boş', '%100 / boş / boş'], [[null, null, null], 'üç kutu da boş', '']]) {
    const k0 = oranla([50, 30, 20], ik), m = yazi('#ikOranEksik');
    ok(m.includes(`Hayali Altı – dağıtım oranı: İK dosyasında eksik bırakılmış (${kutu}), %50 / %30 / %20 korundu`) && (yazdi ? m.includes('İK’nın yazdığı: ' + yazdi) : !m.includes('yazdığı')) && !q('#ikOranDegisen') && !q('#ikBosalan'), `eksik oran (${ik.map((x) => (x === null ? 'boş' : x)).join(' / ')}) kartta: ${m}`);
    uygula(); ok(JSON.stringify(payi()) === '[50,30,20]' && P('Hayali Altı')[0].yol === 700 && kademe().every((x, i) => Math.abs(x - k0[i]) < 0.01), 'üç oran ve kademe maliyetleri aynı, öbür değişiklik uygulanır: ' + JSON.stringify(payi()));
    ev('loadObj(JSON.parse(JSON.stringify(S)))'); ok(JSON.stringify(payi()) === '[50,30,20]', 'kaydedilip açılınca aynı');
  }
  for (const ik of [[70, 10, 20], [100, 0, 0]]) {
    oranla([50, 30, 20], ik); const yaz = ik.map((x) => '%' + x).join(' / ');
    ok(yazi('#ikOranDegisen').includes('Hayali Altı – dağıtım oranı: %50 / %30 / %20 → ' + yaz) && !q('#ikOranEksik') && Math.abs(fark()) < 0.01, 'dolu oran satır olarak yazar, toplam değişmese de: ' + yazi('#ikOranDegisen'));
    uygula(); ok(JSON.stringify(payi()) === JSON.stringify(ik), yaz + ' uygulanır'); ev(`ACT['ik-geri']()`); ok(JSON.stringify(payi()) === '[50,30,20]', 'Geri al 50 / 30 / 20’ye döner');
  }
  oranla([null, null, null], [60, null, 40]); ok(yazi('#ikOranEksik').includes('oran boş kaldı') && yazi('#ikOranEksik').includes('%60 / boş / %40'), 'ana çalışmada oran yokken eksik gelen oran: ' + yazi('#ikOranEksik')); uygula(); ok(payi().every((x) => x === null), 'oran boş kalır');
  oranla([null, null, null], [60, 0, 40]); uygula(); ok(JSON.stringify(payi()) === '[60,0,40]', 'ana çalışmada oran yokken dolu oran uygulanır');
  oranla([40, 40, 20], [50, 30, 20], [50, 30, 20]); ok(!q('#ikOranEksik') && !q('#ikOranDegisen'), 'İK dokunmadıysa satır yok'); uygula(); ok(JSON.stringify(payi()) === '[40,40,20]', 'ana çalışmanın sonradan yazdığı oran kalır');
  oranla([40, 40, 20], [70, 10, 20], [50, 30, 20]); ok(yazi('#ikEzilecek').includes('dağıtım oranları: %40 / %40 / %20 → %70 / %10 / %20'), 'iki tarafta da değişmiş dolu oran ezilenler listesinde'); uygula(); ok(JSON.stringify(payi()) === '[70,10,20]', 'İK oranı uygulanır');
  kur([a]); al([a, kisi('n1', 'Hayali Yedi', { pay: [70, null, 30] })], [a]); ok(/Hayali Yedi/.test(yazi('#ikOranEksik')) && /Eklenen kişiler \(1\)/.test(yazi('#ikIceriKart')), 'yeni kişinin eksik oranı da kartta'); uygula(); ok(P('Hayali Yedi')[0].pay.every((x) => x === null), 'yeni kişide eksik oran uygulanmaz');
  // örnek çalışmada (tek paket, otomatik fiyat) eksik oran hiçbir hesabı oynatmaz; aynı eksik oran doğrudan yazılsaydı fiyat değişirdi
  ev(`ACT.sample(); S.params.fiyatKurali = 'paket'; S.personel[0].pay = [50, 30, 20]; touch(); go('personel')`); const orn = J('S.personel.filter((p) => p.ad)'), hesap = () => ev('JSON.stringify(E.compute(normalize(clone(S))))'), h0 = hesap();
  al(orn.map((p, i) => Object.assign({}, p, i ? null : { pay: [50, null, 20] })), orn); ok(/%50 \/ %30 \/ %20 korundu/.test(yazi('#ikOranEksik')) && Math.abs(fark()) < 0.01, 'örnek çalışmada kart eksik oranı yazar'); ev(`if (!IK_BEKLEYEN.f.bos) ACT['ik-uygula']()`);
  ok(hesap() === h0, 'kademe maliyetleri, otomatik fiyat ve bütün sonuç aynı'); ok(ev(`(() => { const s = clone(S); s.personel[0].pay = [50, null, 20]; return JSON.stringify(E.compute(normalize(s))); })()`) !== h0, 'eksik oran yazılsaydı sonuç değişirdi'); ev(`ACT['ik-vazgec']()`);
  // İK açıkça 0 yazmış: 0 uygulanır, boş sayılmaz
  kur([e0]); const once = ev('R.personelToplam.Y'); al([Object.assign({}, e0, { kira: 0, ekDers: 0, gorevSaat: { g1: 0 } })], [e0]);
  ok(!q('#ikBosalan') && fark() < -1, '0 yazılan kutu boş sayılmaz: fark ' + fark()); uygula(); e1 = P('Hayali Beş')[0];
  ok(e1.kira === 0 && e1.ekDers === 0 && e1.gorevSaat.g1 === 0, '0 uygulanır'); ev(`ACT['ik-geri']()`); e1 = P('Hayali Beş')[0];
  ok(e1.kira === 9000 && e1.ekDers === 4 && Math.abs(ev('R.personelToplam.Y') - once) < 0.01, 'Geri al önceki değerlere ve toplama döner');
  // kart, İK'nın değiştirdiği her alanı eski → sonraki değeriyle yazar; toplam aynı kalıp kademelere dağılım değişiyorsa onu da söyler; uygulanan değer İK'nınkidir
  ev(`ACT.sample(); S.params.fiyatKurali = 'paket'; touch(); go('personel')`); const or0 = J('S.personel.filter((p) => p.ad)'), ad0 = or0[0].ad, ot = () => ev('R.paket.g.IO.otomatik');
  const GOREV = 'Matematik Öğretmeni', eskiGorev = or0[0].gorev, gir = (deg) => { ev(`IK_BEKLEYEN = null; ACT.sample(); S.params.fiyatKurali = 'paket'; touch(); go('personel')`); al(or0.map((p, i) => (i ? p : Object.assign({}, p, deg))), or0); };
  const satirlar = () => Array.from(w.document.querySelectorAll('#ikDegisenAlan li')).map((x) => x.textContent), DAG = 'Toplam değişmiyor; kademelere dağılım değişiyor';
  for (const [ne, deg, bek] of [['görev', { gorev: GOREV }, [`${ad0} – görev / branş: ${eskiGorev} → ${GOREV}`]], ['maliyet dağıtımı', { dagitim: 'Ortaokul' }, [`${ad0} – maliyet dağıtımı: boş → Ortaokul`]],
    ['görev ve maliyet dağıtımı', { gorev: GOREV, dagitim: 'Anaokulu' }, [`${ad0} – görev / branş: ${eskiGorev} → ${GOREV}`, `${ad0} – maliyet dağıtımı: boş → Anaokulu`]]]) {
    gir(deg); const o0 = ot(), s0 = satirlar(), t0 = yazi('#ikIceriToplam');
    ok(JSON.stringify(s0) === JSON.stringify(bek) && t0.includes(DAG) && /İlkokul −[\d.]+/.test(t0) && Math.abs(fark()) < 0.01, `${ne} değişti: kart yazar: ${JSON.stringify(s0)} | ${t0}`);
    uygula(); const p = J('S.personel[0]'); ok(Object.keys(deg).every((k) => p[k] === deg[k]) && (ne !== 'görev' || ot() < o0) && /1 kişinin başka bilgisi değişti/.test(yazi('#ikGeriMsg')), `${ne}: İK'nın yazdığı uygulanır, otomatik fiyat ${o0} → ${ot()}`);
    ev(`ACT['ik-geri']()`); ok(ot() === o0 && J('S.personel[0]').gorev === eskiGorev, 'Geri al: önceki görev ve fiyat');
  }
  gir({}); ok(!q('#ikDegisenAlan') && !yazi('#ikIceriToplam').includes(DAG) && ev('IK_BEKLEYEN.f.bos') === true && /değişecek bir şey yok/.test(yazi('#ikIceriKart')) && q('[data-act="ik-uygula"]').disabled, 'değişiklik yoksa kart da bir alan yazmaz'); ev(`ACT['ik-vazgec']()`);
  const g0 = kisi('g1', 'Hayali Sekiz', { maasaDahil: 20, ekDers: 1, nobet: 1, takviyeSaat: 1, digerEk: 100, ozelEkDers: 300, ucretliSaat: 200, kira: 9000, kiraAy: 'Ocak', kiraBrut: 'Brüte dahil', basAy: 'Ekim', calismaOran: 1, emekli: null, zamAyiOverride: 'Ocak', zamSayisiOverride: 'Tek zam',
    yeniNetOverride: 60000, sonrakiNetOverride: 70000, odenek: 'Yok', odenekTutar: 1000, odenekOran: 1, gorevSaat: { g1: 1 } });
  const g2 = { sinif: 'Destek personeli', gorev: GOREV, tur: 'Ders Saat Ücretli', dagitim: 'Ortaokul', maasaDahil: 21, ekDers: 2, nobet: 3, takviyeSaat: 4, digerEk: 150, ozelEkDers: 350, ucretliSaat: 250, kira: 9500, kiraAy: 'Mart', kiraBrut: 'Brüte dahil değil', basAy: 'Kasım', calismaOran: 0.5,
    emekli: 'Emekli', zamAyiOverride: 'Mart', zamSayisiOverride: 'İki zam', yeniNetOverride: 61000, sonrakiNetOverride: 71000, odenek: 'Var', odenekTutar: 1100, odenekOran: 0.5, gorevSaat: { g1: 5 } };
  kur([g0]); al([Object.assign({}, g0, g2)], [g0]); const alanlar = satirlar(), adi = Object.assign(J('IK_ALAN_AD'), J('IK_DERS_AD'), { gorevSaat: 'Hayali görev' });
  ok(alanlar.length === Object.keys(g2).length && Object.keys(g2).every((k) => alanlar.some((x) => x.startsWith(`Hayali Sekiz – ${adi[k]}: `))), `Personel tablosunun bütün alanları kartta (${alanlar.length}): ${Object.keys(g2).filter((k) => !alanlar.some((x) => x.startsWith(`Hayali Sekiz – ${adi[k]}: `)))}`);
  ok(yazi('#ikIceriKart').includes('Hayali Sekiz: mevcut net aynı') && !/50\.000 → 50\.000/.test(yazi('#ikIceriKart')), 'mevcut neti değişmeyen kişide “50.000 → 50.000” yazmaz'); ev(`ACT['ik-vazgec']()`);
  kur([kisi('g1', 'Hayali Sekiz', { digerEk: 700 })]); al([kisi('g1', 'Hayali Sekiz', { digerEk: 900, mevcutNet: 51000 })], [kisi('g1', 'Hayali Sekiz')]);
  ok(!q('#ikDegisenAlan') && /700 → 900/.test(yazi('#ikEzilecek')) && /50\.000 → 51\.000/.test(yazi('#ikIceriKart')), 'başka listede yazan değer ikinci kez yazmaz'); ev(`ACT['ik-vazgec']()`);
  // tek değişiklik eksik bırakılmış oran ya da boşaltılmış kutuysa kart çelişmez, düğme kapalıdır
  for (const [deg, kutu] of [[{ pay: [50, null, 20] }, '#ikOranEksik'], [{ kira: null }, '#ikBosalan']]) {
    const h1 = Object.assign({}, f0, { kira: 9000 }); kur([h1]); al([Object.assign({}, h1, deg)], [h1]); const t = yazi('#ikIceriKart');
    ok(!!q(kutu) && !/değişecek bir şey yok|çalışmadakiyle aynı/.test(t) && (t.match(/Uygulanacak değişiklik yok/g) || []).length === 1 && q('[data-act="ik-uygula"]').disabled, 'uygulanacak değişiklik yoksa tek cümle: ' + t.slice(0, 330)); ev(`ACT['ik-vazgec']()`);
  }
  // bozuk liste
  ev(`(() => { const s = clone(S); s.ui.ikEzilen = [null, 5, ['a'], ['Hayali Bir', 'kira', '1', '2']]; loadObj(s); go('personel'); })()`); ok(J('S.ui.ikEzilen').length === 1 && !!q('#ikEzilen'), 'okunamayan satırlar atılır, sağlam satır durur');
  ev(`(() => { const s = clone(S); s.ui.ikEzilen = [null]; loadObj(s); go('personel'); })()`); ok(ev('S.ui.ikEzilen === undefined') && !q('#ikEzilen'), 'yalnız bozuk satır varsa liste kalkar, sayfa açılır');
  // kesirli grup büyüklüğü
  ev(`(() => { ACT.sample(); const s = clone(S); s.params.kulupGrup = 2.5; loadObj(s); })()`); const m = yazi('.hesapGecersiz') || J('R.gecersiz').map((x) => x.neden).join();
  ok(/Norm Kadro › Atölye ve kulüpler: ortalama grup büyüklüğü 2,5 yazılı – tam sayı yazın/.test(m) && J('R.gecersiz').some((x) => x.go === 'norm'), 'ileti sayfayı ve kutuyu söyler: ' + m.slice(0, 200));
  ev(`go('norm')`); const k = q('[data-path="params.kulupGrup"]'); ok(k.classList.contains('bad') && k.title === 'Tam sayı girin', 'kutu açılışta kırmızı');
  k.value = '3'; k.dispatchEvent(new w.Event('input', { bubbles: true })); ok(!k.classList.contains('bad') && !k.title && !J('R.gecersiz').length, 'düzeltilince kalkar');
  ok(!hata.length, 'sayfa hatası yok ' + hata.slice(0, 2).join(' '));
  console.log(fail ? `İK BİRLEŞTİRME TESTİ: ${fail} HATA` : 'İK BİRLEŞTİRME TESTLERİ GEÇTİ'); process.exit(fail ? 1 : 0);
}, 100);
