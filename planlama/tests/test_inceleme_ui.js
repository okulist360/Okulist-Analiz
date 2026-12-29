// 28.11.2026: beyannameden personel ekleme (aynı kısaltma, boş ad, 100 satır sınırı), meslek kodundan
// görev / branş (istek), bozuk yedek yükleme, yıl devri engeli ve 29 Şubat, sıfır ders haftası, bozuk gider kalemi.
// Bütün kişiler hayalidir.
const { JSDOM, VirtualConsole } = require('jsdom');
const fs = require('fs'), path = require('path');
const HTML = fs.readFileSync(path.join(__dirname, '..', 'web', 'Kayit_Ucreti_Planlama.html'), 'utf8');
let fail = 0; const ok = (c, m) => { if (!c) { fail++; console.log('  ✗', m); } else console.log('  ✓', m); };
const gom = (veri) => HTML.replace('<!--FATURA_VERISI-->', '<script id="fatura-verisi" type="application/json">' + JSON.stringify(veri).replace(/<\//g, '<\\/').replace(/<!--/g, '\\u003c!--') + '</script>');
const FV = (ek) => Object.assign({ tur: 'fatura-okuyucu/kayit-ucreti', surum: 2, kimlik: 'K|2027|x', olusturma: '2026-11-28T10:00:00', kurum: 'Deneme Okulu', butceYili: 2027, mizan: [], dagilim: [], digerGelir: [], satis: null, ufeTufe: null, gider: null, personel: null }, ek);
async function ac(html) {
  const errors = [], alerts = [];
  const vc = new VirtualConsole(); vc.on('jsdomError', (e) => errors.push('jsdomError: ' + (e.detail || e.message || e))); vc.on('error', (e) => errors.push('console.error: ' + e));
  const dom = new JSDOM(html || HTML, { runScripts: 'dangerously', pretendToBeVisual: true, url: 'http://localhost/', virtualConsole: vc });
  const w = dom.window; w.confirm = () => true; w.alert = (m) => alerts.push(String(m));
  w.URL.createObjectURL = () => 'blob:x'; w.URL.revokeObjectURL = () => {};
  await new Promise((r) => setTimeout(r, 250));
  return { w, errors, alerts, ev: (c) => w.eval(c), J: (c) => JSON.parse(w.eval(`JSON.stringify(${c})`)) };
}
// ham hesap: ekranda hesaplanamayan ücretler (eksik giriş) bilerek “—” yazılır
const sonsuz = (t, expr) => JSON.parse(t.ev(`(function(){ const out=[]; const seen=new Set(); (function walk(o,p,d){ if(d>12||out.length>20) return; if(typeof o==='number'){ if(!isFinite(o)) out.push(p+'='+o); return; } if(o&&typeof o==='object'){ if(seen.has(o)) return; seen.add(o); for(const k in o) walk(o[k],p+'.'+k,d+1); } })(${expr.replace(/^R\b/, 'E.compute(S)')},'${expr}',0); return JSON.stringify(out); })()`));
const kisi = (ad, grup, meslek, brut, gorev) => ({ ad, grup, meslek, gun: 30, brut, giris: null, gorev: gorev === undefined ? null : gorev });

(async () => {
  // ---- 4 + 5: aynı kısaltmaya düşen kişiler ayrı satır, boş ad atlanır, ileti eklenen satır sayısını söyler
  const kis = [kisi('Can.. Hay..', 'Eğitim', '2341.04', 40000, 'Sınıf Öğretmeni'), kisi('Can.. Hay..', 'Eğitim', '2341.04', 45000, 'Sınıf Öğretmeni'),
    kisi('Işı.. Uyd..', 'Destek', '9112.06', 30000, 'Hizmetli / Temizlik Personeli'), kisi('', 'İdari', '', 10000), kisi('Zey.. Mis..', 'Eğitim', '2330.04', 60000, null),
    kisi('Ker.. Örn..', 'Eğitim', '2330.10', 55000, 'Olmayan Görev Adı'), kisi('Der.. Den..', 'Eğitim', '2341.02', 52000, '  Türkçe Öğretmeni ')];
  let t = await ac(gom(FV({ personel: { ay: '2026-09', kisiler: kis } })));
  let ad = t.J('S.personel.filter((p) => !E.blank(p.ad)).map((p) => [p.ad, p.belge && p.belge.brut, p.gorev, p.sinif, p.tur])');
  ok(ad.length === 6 && ad.filter((x) => x[0] === 'Can.. Hay..').map((x) => x[1]).sort().join() === '40000,45000',
     'aynı kısaltmaya düşen iki kişi ayrı satırlar olarak eklenir (brüt 40.000 ve 45.000); adı boş kayıt eklenmez (6 kişi)');
  ok(t.ev('FATURA_MSG.metin').indexOf('6 kişi beyannameden') >= 0 && t.ev('FATURA_MSG.metin').indexOf('kesinleşen kadro (6 kişi)') >= 0,
     'ileti gerçekten eklenen satır sayısını söyler (6)');
  let k = t.J('(function(k){return {toplam:k.toplam, plan:k.plan, es:k.eslesen.length, bey:k.beyanda.length, pl:k.planda.length, bel:k.belirsiz};})(kadroKarsilastir())');
  ok(k.toplam === 6 && k.es === 6 && k.bey === 0 && k.pl === 0 && k.bel.length === 0, 'eklenen kişilerin hepsi eşleşmiş görünür; aynı kısaltmalı iki satır “belirsiz” sayılmaz');
  // ---- B: görev / branş ve personel sınıfı meslek kodundan
  const sat = (a, brut) => ad.find((x) => x[0] === a && (brut === undefined || x[1] === brut));
  ok(sat('Can.. Hay..', 40000)[2] === 'Sınıf Öğretmeni' && sat('Can.. Hay..', 40000)[3] === 'Eğitim personeli' && sat('Can.. Hay..', 45000)[2] === 'Sınıf Öğretmeni'
     && sat('Işı.. Uyd..')[2] === 'Hizmetli / Temizlik Personeli' && sat('Işı.. Uyd..')[3] === 'Destek personeli' && sat('Işı.. Uyd..')[4] === 'Kadrolu',
     'eklenen kişinin Görev / branş alanı meslek kodundan gelen görevle, Personel sınıfı görevin grubuyla dolar');
  ok(sat('Der.. Den..')[2] === 'Türkçe Öğretmeni', 'görev adı baş / son boşluk fark etmeden eşleşir');
  ok(sat('Zey.. Mis..')[2] === null && sat('Zey.. Mis..')[3] === null && sat('Ker.. Örn..')[2] === null && sat('Ker.. Örn..')[3] === null,
     'görevi bilinmeyen (boş) ya da bu çalışmanın görev listesinde olmayan ad: Görev / branş ve sınıf boş kalır');
  const iA = t.ev(`S.personel.findIndex((p) => p.ad === 'Can.. Hay..' && p.belge.brut === 40000)`);
  ok(t.ev(`S.personel[${iA}].maasaDahil`) === t.ev('S.ui.maasaDahilVars') && t.ev(`R.pers[${iA}].grup`) === 'Eğitim', 'eğitim personelinde maaşa dahil saat de varsayılanla dolar; hesap görevi tanır');
  t.ev(`go('personel')`);
  ok(t.w.document.querySelector(`select[data-path="personel.${iA}.gorev"]`).value === 'Sınıf Öğretmeni' && t.w.document.querySelector(`select[data-path="personel.${iA}.sinif"]`).value === 'Eğitim personeli',
     'Personel ekranında görev ve sınıf kutuları dolu görünür');
  // elle seçilen görev korunur; boş görev sonraki yenilemede dolar; kullanıcının sildiği görev yeniden yazılmaz
  const iZ = t.ev(`S.personel.findIndex((p) => p.ad === 'Zey.. Mis..')`), iI = t.ev(`S.personel.findIndex((p) => p.ad === 'Işı.. Uyd..')`), iD = t.ev(`S.personel.findIndex((p) => p.ad === 'Der.. Den..')`);
  t.ev(`S.personel[${iI}].gorev = 'Bahçıvan'; S.personel[${iD}].gorev = null; touch();`);
  const kis2 = kis.map((x) => Object.assign({}, x));
  kis2[4].gorev = 'Matematik Öğretmeni'; kis2[2].gorev = 'Aşçı'; kis2[6].gorev = 'Türkçe Öğretmeni';
  t.ev(`faturaDosyasi(${JSON.stringify(FV({ kimlik: 'K|2027|y', personel: { ay: '2026-10', kisiler: kis2 } }))})`);
  ok(t.ev(`S.personel[${iZ}].gorev`) === 'Matematik Öğretmeni' && t.ev(`S.personel[${iZ}].sinif`) === 'Eğitim personeli' && t.ev('FATURA_MSG.metin').indexOf('1 kişinin boş olan görev / branş alanı') >= 0,
     'daha önce eklenmiş, görevi boş satır sonraki kadro yenilemesinde dolar (eşleme sonradan yapılınca)');
  ok(t.ev(`S.personel[${iI}].gorev`) === 'Bahçıvan', 'elle seçilen görev değiştirilmez (beyanname başka görev söylese de)');
  ok(t.ev(`S.personel[${iD}].gorev`) === null, 'kullanıcının sildiği görev, aynı öneriyle yeniden yazılmaz');
  ok(t.ev('S.personel.filter((p) => !E.blank(p.ad)).length') === 6, 'yenilemede kimse ikinci kez eklenmez');
  // sınıfı elle seçilmiş ve görevin grubuyla çelişen satır: görev yazılmaz
  t.ev(`S.personel[${iD}].sinif = 'İdari personel'; S.personel[${iD}].belge.gorev = null; touch();`);
  t.ev(`faturaDosyasi(${JSON.stringify(FV({ kimlik: 'K|2027|z', personel: { ay: '2026-10', kisiler: kis2 } }))})`);
  ok(t.ev(`S.personel[${iD}].gorev`) === null && t.ev(`S.personel[${iD}].sinif`) === 'İdari personel', 'elle seçilen personel sınıfı görevin grubuyla çelişiyorsa görev yazılmaz, sınıf değişmez');
  // biri silinince yeniden eklenmez; beyannamede aynı addan üçüncü kişi çıkınca yalnız o eklenir
  t.ev(`S.personel[${iA}].ad = null; delete S.personel[${iA}].belge; touch();`);
  t.ev(`faturaDosyasi(${JSON.stringify(FV({ kimlik: 'K|2027|q', personel: { ay: '2026-10', kisiler: kis2 } }))})`);
  ok(t.ev(`S.personel.filter((p) => p.ad === 'Can.. Hay..').length`) === 1, 'aynı kısaltmalı iki kişiden silinen yeniden eklenmez');
  const kis3 = kis2.concat([kisi('Can.. Hay..', 'Eğitim', '2341.04', 47000, 'Sınıf Öğretmeni')]);
  t.ev(`faturaDosyasi(${JSON.stringify(FV({ kimlik: 'K|2027|w', personel: { ay: '2026-11', kisiler: kis3 } }))})`);
  ok(t.ev(`S.personel.filter((p) => p.ad === 'Can.. Hay..').length`) === 2 && t.ev('FATURA_MSG.metin').indexOf('1 kişi beyannameden') >= 0,
     'beyannamede aynı addan yeni bir kişi çıkınca yalnız bir satır eklenir');
  ok(t.errors.length === 0 && t.alerts.length === 0, 'hata yok ' + JSON.stringify(t.errors.concat(t.alerts).slice(0, 3)));

  // ---- 5: 100 satır sınırı yok
  const cok = Array.from({ length: 180 }, (_, i) => kisi('Kiş' + i + '.. Soy' + i + '..', i % 3 ? 'Eğitim' : 'Destek', '2341.04', 50000 + i, i % 2 ? 'Sınıf Öğretmeni' : null));
  t = await ac(gom(FV({ personel: { ay: '2026-09', kisiler: cok } })));
  ok(t.ev('S.personel.filter((p) => !E.blank(p.ad)).length') === 180 && t.ev('S.personel.length') >= 190 && t.ev('FATURA_MSG.metin').indexOf('180 kişi beyannameden') >= 0,
     `180 kişilik beyanname: hepsi eklenir (liste ${t.ev('S.personel.length')} satıra uzar, sonda boş satır kalır)`);
  ok(t.ev('R.pers.length') === t.ev('S.personel.length') && t.ev('R.personelToplam.kisi') === 180 && sonsuz(t, 'R').length === 0, 'hesap 180 kişiyle çalışır (R.pers satır sayısı listeyle aynı, sonsuz / tanımsız sayı yok)');
  t.ev(`go('personel')`);
  ok(t.w.document.querySelectorAll('input[data-path$=".ad"][data-path^="personel."]').length === t.ev('S.personel.length') && t.ev(`document.getElementById('v-personel').textContent`).indexOf(t.ev('S.personel.length') + ' satır') >= 0
     && t.w.document.querySelector('select[data-path="personel.150.gorev"]').options.length > 1,
     'Personel ekranı bütün satırları çizer; 100. satırdan sonraki görev kutuları da seçenekleriyle dolu');
  const yedek = t.ev('JSON.stringify(S)');
  const t2 = await ac(); t2.ev(`loadObj(JSON.parse(${JSON.stringify(yedek)}))`);
  ok(t2.ev('S.personel.filter((p) => !E.blank(p.ad)).length') === 180, 'yedekten yüklenince 180 kişi de korunur (satır kesilmez)');
  ok(t.errors.length === 0 && t2.errors.length === 0, 'hata yok ' + JSON.stringify(t.errors.concat(t2.errors).slice(0, 3)));

  // ---- 12: bozuk / eski yedek
  t = await ac(); t.ev('ACT.sample()');
  const s1 = t.ev('JSON.stringify(S)'), ozet1 = t.ev('JSON.stringify(R.ozet.topGelir)');
  const onar = {
    'öğrenci satırlarında yen / yeni yok': (o) => { o.ogr.forEach((r) => { delete r.yen; delete r.yeni; }); },
    'kayıt dönemleri kısa (2 dönem)': (o) => { o.params.donem = o.params.donem.slice(0, 2); },
    'personel satırları boş (null)': (o) => { o.personel = [null, {}, { ad: 'Hayali Kişi' }]; },
    'yanlış türler (ogr metin, personel sayı, donem yok)': (o) => { o.ogr = 'abc'; o.personel = 5; o.params.donem = null; o.params.digerGelir = 'x'; },
    'norm ve ücret bölümü yok': (o) => { delete o.norm; delete o.ucret; },
  };
  for (const [adi, fn] of Object.entries(onar)) {
    const o = JSON.parse(s1); fn(o);
    const x = await ac(); let sonuc = 'yüklendi';
    try { x.ev(`loadObj(JSON.parse(${JSON.stringify(JSON.stringify(o))}))`); } catch (e) { sonuc = 'HATA: ' + e.message; }
    let gorunum = '';
    if (sonuc === 'yüklendi') { for (const v of ['baslangic', 'ogrenci', 'personel', 'ucret', 'ozet', 'nakit', 'norm', 'yildevri']) { try { x.ev(`go('${v}')`); } catch (e) { gorunum += v + ': ' + e.message + ' '; } } }
    ok(sonuc === 'yüklendi' && !gorunum && sonsuz(x, 'R').length === 0 && x.ev('S.ogr.every((r) => r.yen.length === 5 && r.yeni.length === 5)') && x.ev('S.params.donem.length') === 5
       && x.ev('S.personel.every((p) => p && typeof p === "object")') && x.errors.length === 0, `eksik / bozuk yedek onarılarak açılır: ${adi} ${sonuc === 'yüklendi' ? gorunum : sonuc}`);
  }
  // onarılamayan dosya: açık çalışma yerinde kalır, Türkçe ileti
  t.ev(`E.compute_asil = E.compute; E.compute = (s) => { if (s.meta && s.meta.okul === 'BOZUK') throw new TypeError('x is undefined'); return E.compute_asil(s); };`);
  const bozuk = JSON.parse(s1); bozuk.meta.okul = 'BOZUK';
  let ileti = '';
  try { t.ev(`loadObj(JSON.parse(${JSON.stringify(JSON.stringify(bozuk))}))`); } catch (e) { ileti = e.message; }
  ok(ileti.indexOf('bozuk ya da eksik') >= 0 && ileti.indexOf('undefined') < 0 && t.ev('S.meta.okul') === 'Örnek Okul' && t.ev('JSON.stringify(R.ozet.topGelir)') === ozet1,
     'hesaplanamayan yedek yüklenmez: Türkçe ileti, açık çalışma ve sonuçları aynen durur');
  t.ev('touch()'); await new Promise((r) => setTimeout(r, 600));
  ok(t.ev('JSON.parse(localStorage.getItem(STORE_KEY)).meta.okul') === 'Örnek Okul' && t.ev('typeof S.ogr') === 'object', 'başarısız yüklemeden sonra uygulama çalışır, tarayıcı kaydı bozulmaz');
  let ileti2 = ''; try { t.ev(`loadObj({ baska: 1 })`); } catch (e) { ileti2 = e.message; }
  ok(ileti2.indexOf('yedeği gibi görünmüyor') >= 0, 'yedek olmayan dosya tanınır');
  t.ev('E.compute = E.compute_asil');

  // ---- 13: yıl devri
  t = await ac(); t.ev('ACT.sample()');
  const y0 = t.ev('S.meta.butceYili');
  t.ev('S.params.donem[0].bit = "2028-02-29"; touch(); ACT["roll-apply"]()');
  ok(t.ev('S.meta.butceYili') === y0 + 1 && t.ev('S.params.donem[0].bit') === '2029-02-28' && t.ev('S.params.donem[1].bit').slice(0, 4) === String(Number(JSON.parse(s1).params.donem[1].bit.slice(0, 4)) + 1),
     'yıl devri: 29 Şubat artık olmayan yılda 28 Şubat olur (2029-02-29 gibi olmayan bir gün yazılmaz); öbür tarihler bir yıl ilerler');
  ok(t.ev(`yilEkle('2027-02-29')`) === '2028-02-29' && t.ev(`yilEkle('2026-12-31')`) === '2027-12-31' && t.ev('yilEkle(null)') === null, 'yilEkle: artık yıla denk gelen 29 Şubat korunur');
  const ilan1 = t.ev('JSON.stringify(S.ucret.ilan)'), mev1 = t.ev('JSON.stringify(S.ogr.map((o) => o.mevcut))');
  ok(t.ev('R.ogrToplam') === 0 && t.ev('yilDevriEngeli()') !== null, 'devirden sonra yeni yılda henüz öğrenci yok: ikinci devir engellenir');
  t.ev('ACT["roll-apply"](); ACT["roll-download"]()');
  ok(t.ev('S.meta.butceYili') === y0 + 1 && t.ev('JSON.stringify(S.ucret.ilan)') === ilan1 && t.ev('JSON.stringify(S.ogr.map((o) => o.mevcut))') === mev1
     && t.alerts.length === 2 && t.alerts[0].indexOf('Yıl devri yapılamadı') >= 0 && t.alerts[0].indexOf('öğrenci') >= 0,
     'öğrencisi olmayan yılda devir yapılmaz (ücretler ve mevcut öğrenci silinmez), nedeni söylenir');
  t.ev(`go('yildevri')`);
  const yd = t.ev(`document.getElementById('v-yildevri').textContent`);
  ok(yd.indexOf('Yıl devri şimdi yapılamaz') >= 0 && yd.indexOf('işletme giderlerinin bütün tutar sütunları') >= 0 && yd.indexOf('bu yılın tahminine') < 0,
     'Yıl Devri ekranı engeli gösterir; açıklama kodun yaptığını anlatır (gider tutarları taşınmaz, temizlenir)');
  const t3 = await ac(); t3.ev('ACT.sample(); S.ig.filter((r) => r.tip === "veri").slice(0, 3).forEach((r, i) => { r.c = 1000 * (i + 1); r.e = 300; }); touch();');   // örnek verinin ig satırları 17.12.2026: boş: tutar elle yazılır
  const once = t3.J('S.ig.filter((r) => r.tip === "veri" && !E.blank(r.c)).length');
  t3.ev('ACT["roll-apply"]()');
  ok(once > 0 && t3.J('S.ig.filter((r) => r.tip === "veri" && (!E.blank(r.c) || !E.blank(r.d) || !E.blank(r.e))).length') === 0 && t3.ev('S.personel.filter((p) => !E.blank(p.ad)).length') > 0,
     'devirde gider tutarları gerçekten temizlenir, personel taşınır (açıklamayla aynı)');
  ok(t.errors.length === 0 && t3.errors.length === 0, 'hata yok ' + JSON.stringify(t.errors.concat(t3.errors).slice(0, 3)));

  // ---- 16: sıfır ders haftası / ay haftası, bozuk gider kalemi
  t = await ac(); t.ev('ACT.sample()');
  t.ev('S.params.dersHaftasi = 0; S.params.ayHafta = 0; touch()');
  ok(sonsuz(t, 'R.norm').length === 0 && sonsuz(t, 'R').length === 0, 'yıllık ders haftası ve aylık hafta katsayısı 0 iken norm kadro satırlarında sonsuz / tanımsız sayı çıkmaz ' + JSON.stringify(sonsuz(t, 'R').slice(0, 3)));
  t.ev('S.params.dersHaftasi = null; S.params.ayHafta = null; touch()');
  ok(sonsuz(t, 'R').length === 0, 'boş bırakılınca da çıkmaz');
  const gider = { calismaYili: 2026, kesim: '2026-10', gercekAy: 2, gercekDonem: 'Eylül–Ekim 2026', tahminDonem: '', kurumBuyume: 0.26, kurumKalemSayisi: 1, buyumeDonemi: '',
    kalemler: [{ kod: '740.06', ad: 'Elektrik', gecenDonem: 12000, gecenAyni: 2000, gercek: 2600, gecenKalan: 10000, buyume: 0.26, kalemBuyume: 0.26, buyumeKaynak: 'kalem', beklenen: 15200, satir: 120, eylulAralikPay: 0.3333 }, null, 'bozuk', { kod: null }] };
  t = await ac(gom(FV({ gider })));
  ok(t.ev('typeof S') === 'object' && t.ev('S.fatura && S.fatura.gider.kalemler.length') === 2 && t.ev('FATURA_MSG.hata') === false && t.errors.length === 0,
     'gömülü verideki boş (null) gider kalemi açılışı durdurmaz; geçerli kalemler yüklenir ' + JSON.stringify(t.errors.slice(0, 2)));
  let gorunum = ''; for (const v of ['baslangic', 'ig', 'ozet', 'nakit']) { try { t.ev(`go('${v}')`); } catch (e) { gorunum += v + ': ' + e.message; } }
  ok(!gorunum && sonsuz(t, 'R').length === 0, 'ekranlar açılır ' + gorunum);
  // plan dosyası kurumun görev adlarını taşır (programdaki eşleme ekranının seçenekleri için)
  t = await ac(); t.ev('ACT.sample()');
  ok(t.J('planVerisi(S, R).gorevler').indexOf('Sınıf Öğretmeni') >= 0 && t.J('planVerisi(S, R).gorevler').every((g) => typeof g === 'string' && g), 'plan dosyasında görev adları listesi var');

  console.log(fail ? `\n${fail} test BAŞARISIZ` : '\nİNCELEME DÜZELTMELERİ TESTLERİ GEÇTİ');
  process.exit(fail ? 1 : 0);
})();
