// V.1.2 kapsam genişletme, planlama küçükleri: ücret verisi yokken tavan tablosu, dönem indiriminin veliye giden listelerde
// notu, plan dışı oran kutuları, mezun sayısı isteği, norm ölçütünde eksi sayı, etüt alanı olmayan sınıfta deneme, yıl devri. Hayali örnek veri.
const { JSDOM, VirtualConsole } = require('jsdom'), fs = require('fs'), path = require('path');
const hata = [], vc = new VirtualConsole(); vc.on('jsdomError', (e) => hata.push(String((e.detail && e.detail.stack) || e.message).slice(0, 300)));
const w = new JSDOM(fs.readFileSync(path.join(__dirname, '..', 'web', 'Kayit_Ucreti_Planlama.html'), 'utf8'), { runScripts: 'dangerously', pretendToBeVisual: true, url: 'http://localhost/', virtualConsole: vc }).window;
w.confirm = () => true; w.alert = () => {}; w.scrollTo = () => {};
const ev = (c) => w.eval(c), J = (c) => JSON.parse(ev(`JSON.stringify(${c})`)); let sayac = 0, kaldi = 0;
const ok = (k, ad) => { sayac++; if (!k) { kaldi++; console.log('  ✗ ' + ad); } };
const kur = (tur, ek) => ev(`ACT.sample(); S.params.fiyatKurali = '${tur}'; ${ek || ''}; recalc();`);
const kapat4 = 'S.ogr.forEach((r, i) => { if (i >= 1 && i <= 4) { r.yen = r.yen.map(() => null); r.yeni = r.yeni.map(() => null); } })';
const metin = (v) => ev(`(go('${v}'), document.querySelector('#v-${v}').textContent)`);
setTimeout(() => {
  for (const tur of ['mebbis', 'paket', 'kademe']) {
    // hiçbir ücret ya da hiç öğrenci yokken tavan kontrol tablosu ücret göstermez
    for (const [ad, ek] of [['ücret', 'S.ucret.ilan = S.ucret.ilan.map((r) => r.map(() => null)); S.ucret.karar = S.ucret.karar.map((r) => r.map(() => null))'], ['öğrenci', 'S.ogr.forEach((r) => { r.yen = r.yen.map(() => null); r.yeni = r.yeni.map(() => null); })']]) {
      kur(tur, ek);
      ok(ev('R.tavanKontrol.length > 0 && R.tavanKontrol.every((x) => !(x.uygulanan > 0) && !(x.artis > 0) && x.donem.every((v) => typeof v !== "number"))'), `${tur}: hiç ${ad} yokken tavan tablosu “—”`);
      ok(ev('R.motor.every((o) => !(o.R > 0))'), `${tur}: hiç ${ad} yokken ücret yok`);
    }
    // dönem indirimi ve kayıt yenileme indirimi boşsa veliye giden listelerde yazar; doluysa yazmaz
    kur(tur); const once = J('R.fiyatNot'); ok(!once.some((x) => /indirimi/.test(x)), `${tur}: indirimler doluyken not yok`);
    kur(tur, 'S.params.donem[1].indirim = null'); ok(J('R.fiyatNot').some((x) => /2\. dönem indirimi/.test(x)), `${tur}: boş dönem indirimi notta`);
    ok(/2\. dönem indirimi/.test(metin('veli')), `${tur}: Veli Ücret Listesi’nde yazar`);
    kur(tur, 'S.params.sadakat = null'); ok(J('R.fiyatNot').some((x) => /kayıt yenileme indirimi/.test(x)), `${tur}: boş kayıt yenileme indirimi notta`);
    // personel satırındaki boş kutu notta kişi adı olmadan
    kur(tur, "S.personel[0].ad = 'Zzz.. Qqq..'; S.personel[0].mevcutNet = null"); ok(!J('R.fiyatNot').some((x) => /Zzz/.test(x)) && !/Zzz/.test(metin('veli')), `${tur}: veli listesinde personel adı yok`);
    // olağan değeri 0 olan takvim katsayısı boşken plan kapanmaz ve sonuç aynıdır; 0 olmayanı boşken kapanır
    kur(tur); const vok = ev('R.ozet.vok');
    for (const k of ['ekKats', 'ucretli']) {
      const l = J(`DEFAULTS.params.${k}.map((v, i) => (v === 0 ? i : -1)).filter((i) => i >= 0)`);
      if (!l.length) continue;
      kur(tur, l.map((i) => `S.params.${k}[${i}] = null`).join(';')); ok(!ev('gecersizMi()') && ev('R.ozet.vok') === vok, `${tur}: ${k} olağan 0 kutuları boşken plan açık`);
    }
    kur(tur, 'S.params.ayHafta = null'); ok(ev('gecersizMi()'), `${tur}: aylık hafta boşken kapalı`);
    // öğrenci olasılığı oranı planın verisi değildir
    kur(tur); metin('senaryo'); ev('S.params.senDelta = 1.5; recalc()'); ok(!ev('gecersizMi()') && Math.abs(ev('R.ozet.vok') - vok) < .01, `${tur}: olasılık oranı %150 planı kapatmaz`);
    ok(ev("R.ozet.kontrol.some((k) => /öğrenci olasılığı kutusunda/.test(k.ad) && !k.ok)"), `${tur}: sınır dışı oran Kontroller’de yazar`);
    // norm ölçütüne eksi sayı sınır dışıdır
    kur(tur); metin('norm'); ev('S.norm.gorevler[0].olcut = -1; recalc()'); ok(ev('gecersizMi()'), `${tur}: norm ölçütü −1 kabul edilmez`);
    // etüt alan öğrencisi olmayan sınıfta denemenin artışı etüde yazılmaz
    kur(tur, 'S.ogr[4].etutAlan = 0'); const y0 = ev('R.motor[4].Y'), u = J('E.ucretDegistir(S, R, 0.05)');
    ok(u.sinif.find((x) => x.i === 4).etut === 0 && (u.karar[4][1] === null || Math.abs(u.karar[4][1] - y0) < .5), `${tur}: etüt alanı olmayan sınıfta etüt fiyatı değişmez`);
    // yıl devri “Geri al” satırını taşımaz
    kur(tur, 'S.ui = S.ui || {}; S.ui.kuralGeri = { burs: 1 }'); ok(ev('!(yearRollover(S, R).ui || {}).kuralGeri') && ev('!!S.ui.kuralGeri.burs'), `${tur}: yıl devrinde temizlenir, eldeki çalışma değişmez`);
    // öğrencisi ve dayanağı olmayan sınıfın tutarı yine taşınır; devir ekranı ve devirden sonraki not hangi sınıf olduğunu söyler
    kur(tur); ok(!/Dayanağı olmayan/.test(metin('yildevri')) && !ev("$('#v-yildevri [data-dayanaksiz]')") && ev('!yearRollover(S, R).ui.devirDayanaksiz'), `${tur}: dolu çalışmada devir notu yok`);
    kur(tur, 'const r = S.ogr[1]; r.yen = r.yen.map(() => null); r.yeni = r.yeni.map(() => null); S.ucret.ilan[1] = [0, 0, 0, 0, 0]');
    const beklenen = J('E.compute(S).motor[1]').R, dv = metin('yildevri');
    ok(beklenen > 1000 && ev('Number.isNaN(R.motor[1].R)') && J('yearRollover(S, R).ucret.ilan[1][0]') === beklenen, `${tur}: “—” görünen tutar yeni yıla taşınır (${beklenen})`);
    ok(/Dayanağı olmayan 1 sınıfın tutarı taşınacak, gözden geçirin: 1\. Sınıf\./.test(dv) && J("[...document.querySelectorAll('#v-yildevri tr[data-dayanaksiz]')].map((r) => r.cells[0].textContent)").join() === '1. Sınıf ⚠ dayanağı yok, gözden geçirin', `${tur}: devir ekranında not ve satır işareti`);
    ok(ev('!(S.ui || {}).devirDayanaksiz'), `${tur}: devir ekranı eldeki çalışmayı değiştirmez`);
    ev("ACT['roll-apply']()"); const nt = () => ev("(go('baslangic'), $('#devirNotu') ? $('#devirNotu').textContent : '')");
    ok(/dayanağı olmayan 1 sınıfın tutarı taşındı, gözden geçirin: 1\. Sınıf\./.test(nt()) && ev('S.ucret.ilan[1][0]') === beklenen && /taşındı, gözden geçirin/.test(metin('yildevri')), `${tur}: devirden sonra not`);
    ev('loadObj(clone(S))'); ok(!!nt(), `${tur}: not kayıtla saklanır`);
    ev('S.ucret.ilan[1][0] = 1; recalc()'); ok(!nt(), `${tur}: tutar düzeltilince not kalkar`); ev(`S.ucret.ilan[1][0] = ${beklenen}; recalc()`); ok(!!nt(), `${tur}: not yerinde`);
    ev("document.querySelector('#devirNotu [data-act=\"devir-gozden\"]').click()"); ok(!nt() && ev('S.ucret.ilan[1][0]') === beklenen, `${tur}: “Gözden geçirdim” notu kaldırır, tutar değişmez`);
    // kademe dizisi kesintiliyse mezun sayısı istenir, hesap değişmez; yazılınca ya da dizi kesintisizse istenmez
    const ist = () => ev("R.eksik.uyari.some((m) => m.yol[0] === 'params.mezunOgr')"), kapat = 'S.ogr.forEach((r, i) => { if (i >= 1 && i <= 4) { r.yen = r.yen.map(() => null); r.yeni = r.yeni.map(() => null); r.mevcut = null; } })';
    kur(tur, "S.params.ogrTabanKurali = 'toplam'"); ok(!ist(), `${tur}: kesintisiz dizide istenmez`);
    kur(tur, `S.params.ogrTabanKurali = 'toplam'; S.params.mezunOgr = null; ${kapat}`); ok(ist(), `${tur}: arada kapalı sınıf varsa istenir`);
    kur(tur, `S.params.ogrTabanKurali = 'toplam'; S.params.mezunOgr = 40; ${kapat}`); ok(!ist(), `${tur}: yazılınca istenmez`);
  }
  // K grubu (V.1.2 ikinci denetim)
  for (const tur of ['mebbis', 'paket', 'kademe']) {
    const uy = () => J('eksikAd(R.eksik.uyari)').join(' | '), cip = () => ev("(updateChrome(), $('#chip').textContent)");
    // karşılığı olan boş kutu uyarıdır
    for (const [kod, re] of [['S.personel.find((p) => p.takviyeSaat > 0).takviyeSaat = null', /takviye saati/], ["S.personel.find((p) => p.tur === 'Ders Saat Ücretli').ucretliSaat = null", /ders saati net ücreti/], ["S.personel.find((p) => p.tur === 'Ders Saat Ücretli').maasaDahil = null", /maaşa dahil saat/], ['S.personel.find((p) => p.maasaDahil === 20).maasaDahil = null', /maaşa dahil saat/], ["S.personel.find((p) => p.ekDers > 0 && S.personel.filter((q) => q.gorev === p.gorev).length === 1).ekDers = null", /ek ders saati/]]) {
      kur(tur, kod); ok(re.test(uy()) && !/TAMAM/.test(cip()) && !ev('gecersizMi()'), `${tur}: boş kutu uyarıda ${re} – ${uy()}`); }
    kur(tur, 'S.personel.forEach((p) => { p.takviyeSaat = 0; })'); ok(!/takviye saati/.test(uy()), `${tur}: 0 yazılmış takviye saati uyarı değil`);
    // öğrencisi boş kademede tavan karşılaştırması yazılmaz; öbür satırlar durur
    kur(tur, kapat4); const tk = J('R.tavanKontrol.map((x) => [x.uygulanan, x.artis])'); ok(tk.slice(0, 4).every((x) => tur !== 'kademe' || (x[0] === null && x[1] === null)) && tk.slice(4).every((x) => x[0] > 0), `${tur}: boş kademe “—”, öbür sınıflar hesaplı`);
    ok(!/100,0/.test((metin('senaryo').split('sözleşme tavanı')[1] || '')), `${tur}: −%100 yazmaz`);
    // öğrencisi olmayan kademe: Ücret Esaslı türde eğitim ücreti bulunmaz; yalnız yemek ve kitaptan “paket” yazılmaz, toplamlar değişmez
    if (tur === 'kademe') {
      const pk = J('R.ozet.tablo.map((t) => t.paket)'); ok(pk.slice(1, 5).every((x) => x === null) && pk.filter((_, i) => i < 1 || i > 4).every((x) => x > 0), 'boş kademenin paketi “—”: ' + pk);
      ok(J('[R.ozet.vok, R.ozet.topGelir, R.ozet.tabloTop.paket]').every((x) => typeof x === 'number') && !ev('gecersizMi()'), 'kâr ve toplamlar yazılır');
      for (const v of ['ozet', 'sonuc', 'veli', 'fiyat']) { const s1 = ev(`(go('${v}'), [...document.querySelectorAll('#v-${v} tr')].filter((r) => r.cells[0] && r.cells[0].textContent === '1. Sınıf').map((r) => r.textContent).join(' | '))`); ok(!/%8|— TL|91\.000/.test(s1), `${v}: boş sınıfta tutar yok – ${s1}`); }
    }
    // hesaplanamayan ücret varken gelir toplamı ve ortalama ücret yok
    kur(tur, 'S.ucret.ilan = S.ucret.ilan.map((r) => r.map(() => null)); S.ucret.karar = S.ucret.karar.map((r) => r.map(() => null))');
    const gelir = J('[R.ozet.brut, R.ozet.indirim, R.ozet.netOgr, R.ozet.topGelir, R.senaryo.net, R.senaryo.plan.net, R.indirimDokum.toplam === undefined ? null : R.indirimDokum.toplam]'); ok(gelir.every((x) => x === null), `${tur}: gelir toplamları gizli`);
    ok(!/brüt gelir \d/.test(metin('sonuc')) && !/Net öğrenci geliri \(KDV hariç\)\s*\d/.test(metin('senaryo')), `${tur}: Sonuç ve Senaryolar’da gelir “—”`);
    // sonucu değiştirmeyen boş vergi oranı planı kapatmaz
    kur(tur, 'S.params.gvOran[0] = null'); ok(!ev('gecersizMi()') && /dilim oranı/.test(uy()), `${tur}: etkisiz boş dilim oranı uyarı, plan açık`);
    kur(tur, 'S.params.gvOran[1] = null'); ok(ev('gecersizMi()'), `${tur}: sonucu değiştiren boş dilim oranı planı kapatır`);
    // ücret değişimi denemesi kaydedilmiş fiyatı ve plan sonucunu değiştirmez
    kur(tur, 'S.ogr[4].etutAlan = 0'); const o0 = ev('JSON.stringify([S, R.ozet, R.motor])'); ev('E.ucretDegistir(S, R, 0.05); S.ui = S.ui || {}; const d0_ = S.ui.deneme; S.ui.deneme = { ucret: 0.05 }; denemeHesap(); if (d0_ === undefined) delete S.ui.deneme; else S.ui.deneme = d0_;'); ok(ev('JSON.stringify([S, R.ozet, R.motor])') === o0, `${tur}: deneme çalışmayı değiştirmez`);
  }
  // iki listedeki kitap fiyatı farklıysa ekranda açıklama; yazdırmada çıkmaz
  kur('mebbis', 'S.params.kitapUygulamaOran = 0.4'); metin('veli'); ok(ev("!!document.querySelector('#v-veli .kitapFark.noprint')"), 'kitap fiyatı açıklaması veli listesinde');
  kur('mebbis', 'S.params.kitapUygulamaOran = 1; S.ucret.kitapUyg = (S.ucret.kitapUyg || []).map(() => null)'); metin('veli'); ok(ev("!document.querySelector('#v-veli .kitapFark')"), 'tutarlar aynıyken açıklama yok');
  // “paylaşmak istemiyorsanız” notu veliye giden çıktıda yok
  ok(ev("[...document.querySelectorAll('#v-veli p')].filter((p) => /paylaşmak istemiyorsanız/.test(p.textContent)).every((p) => p.classList.contains('noprint'))"), 'iç not yazdırılmaz');
  // E: sabit başlıklı geniş tablolar – başlık satırı ve sabit sütun işareti (yer hesabı gerçek tarayıcıda sınanır)
  for (const [v, sec, n] of [['personel', '#tblpers', 's2'], ['norm', '#tblders', 's1'], ['norm', '#tblnorm', 's1'], ['ogrenci', '#tblogr', 's1'], ['mizan', '#tblmizan', 's3'], ['dagilim', '#tbldag', 's3'], ['nakit', 'table.nakit', 's1'], ['bordro', '#r-bordro-tum table', 's2'], ['fiyat', '#tblFiyat', 's1'], ['ozet', '.sbt table', 's1']]) {
    metin(v); ok(ev(`(() => { const t = document.querySelector('#v-${v} ${sec}'); return !!t && t.closest('.tw').classList.contains('sbt') && t.closest('.tw').classList.contains('${n}'); })()`), `${v} ${sec}: başlığı ve ilk sütunları sabit tablo`);
  }
  metin('nakit'); ok(ev("[...document.querySelectorAll('#v-nakit table.nakit tr.sec')].length >= 3 && [...document.querySelectorAll('#v-nakit table.nakit tr.sec')].every((r) => r.cells.length === 2 && r.cells[1].colSpan === 13)"), 'Nakit grup başlığı sütunları tam');
  ok(!hata.length, 'sayfa hatası yok ' + hata[0]);
  console.log(`${sayac - kaldi} / ${sayac} kontrol`); console.log(kaldi ? 'HATA VAR' : 'TÜMÜ GEÇTİ – kapsam (planlama)'); process.exit(kaldi ? 1 : 0);
}, 300);
