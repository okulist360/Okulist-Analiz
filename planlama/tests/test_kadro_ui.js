//  (planlama): muhtasar beyannamesinden gelen kesinleşen kadronun planlamadaki personel listesiyle karşılaştırılması
const { JSDOM, VirtualConsole } = require('jsdom');
const fs = require('fs'), path = require('path');
const html = fs.readFileSync(path.join(__dirname, '..', 'web', 'Kayit_Ucreti_Planlama.html'), 'utf8');
let fail = 0; const ok = (c, m) => { if (!c) { fail++; console.log('  ✗', m); } else console.log('  ✓', m); };

(async () => {
  const errors = [];
  const vc = new VirtualConsole(); vc.on('jsdomError', (e) => errors.push('jsdomError: ' + (e.detail || e.message || e))); vc.on('error', (e) => errors.push('console.error: ' + e));
  const dom = new JSDOM(html, { runScripts: 'dangerously', pretendToBeVisual: true, url: 'http://localhost/', virtualConsole: vc });
  const w = dom.window; w.confirm = () => true; w.alert = (m) => errors.push('alert: ' + m);
  w.URL.createObjectURL = () => 'blob:x'; w.URL.revokeObjectURL = () => {};
  await new Promise((r) => setTimeout(r, 250));
  const ev = (c) => w.eval(c), J = (c) => JSON.parse(w.eval(`JSON.stringify(${c})`));
  // program (muhtasar.kisalt) ile aynı sonuç: program testlerindeki örnekler
  ok(ev(`kisalt('ÖRNEK KİŞİ SOYAD')`) === 'Örn.. Kiş.. Soy..' && ev(`kisalt('IŞIL İNCE')`) === 'Işı.. İnc..' && ev(`kisalt('MEHMET ÖZ')`) === 'Meh.. Öz'
     && ev(`kisalt('  Ayşe   Nur  Kaya ')`) === 'Ayş.. Nur Kay..', 'ad kısaltma programdakiyle aynı (Türkçe büyük / küçük harf dahil)');
  ev(`ACT.sample(); go('personel');`);
  ok(ev(`$('#kadroKarsi').textContent`) === '', 'beyanname verisi yokken karşılaştırma kartı görünmez');
  const adlar = J(`S.personel.filter((p) => !E.blank(p.ad)).map((p) => p.ad)`);
  const kisi = (ad, grup, brut) => ({ ad, grup, meslek: '2341.04', gun: 30, brut, giris: null });
  const kp = { ay: '2027-09', kisiler: [kisi(ev(`kisalt(${JSON.stringify(adlar[0])})`), 'Eğitim', 90000), kisi(ev(`kisalt(${JSON.stringify(adlar[1])})`), 'Eğitim', 85000),
    kisi('Yen.. Öğr..', 'Eğitim', 70000), kisi('Ayn.. Kıs..', 'Destek', 30000), kisi('Ayn.. Kıs..', 'Destek', 31000)] };
  ev(`S.fatura = { kurum: 'Deneme', personel: ${JSON.stringify(kp)} }; go('personel');`);
  const k = J('kadroKarsilastir()');
  ok(k.toplam === 5 && k.eslesen.length === 2 && k.planda.length === adlar.length - 2 && k.beyanda.length === 3 && k.beyanda.some((b) => b.ad === 'Yen.. Öğr..')
     && k.beyanda.filter((b) => b.ad === 'Ayn.. Kıs..').length === 2,
     `eşleşen 2, planda olup beyannamede olmayan ${k.planda.length}, beyannamede olup planda olmayan 3 (aynı kısaltmalı iki kişi ayrı ayrı)`);
  ok(k.belirsiz.length === 0 || k.belirsiz.indexOf('Ayn.. Kıs..') < 0, 'planda karşılığı olmayan aynı kısaltmalı iki kişi belirsiz sayılmaz');
  ev(`S.personel[2].ad = 'Ayna Kısa'; touch(); go('personel');`);
  const k2 = J('kadroKarsilastir()');
  ok(k2.belirsiz.indexOf('Ayn.. Kıs..') >= 0 && !k2.eslesen.some((e) => e.b.ad === 'Ayn.. Kıs..'), 'aynı kısaltmaya düşen iki kişi eşleştirilmez, “elle kontrol” olarak gösterilir');
  const t = ev(`$('#kadroKarsi').textContent`);
  ok(t.indexOf('Kesinleşen kadro') >= 0 && t.indexOf('Eylül 2027') >= 0 && t.indexOf('Yen.. Öğr..') >= 0 && t.indexOf('Ayn.. Kıs..') >= 0, 'kart: ay, yeni gelen ve belirsiz kişiler');
  ok(JSON.stringify(J('S.personel.map((p) => p.ad)').slice(0, 2)) === JSON.stringify(adlar.slice(0, 2)), 'personel listesi kendiliğinden değişmez');
  const F = { tur: 'fatura-okuyucu/kayit-ucreti', surum: 2, kimlik: 'x|2027|y', kurum: 'Deneme', butceYili: 2027, mizan: [], dagilim: [], digerGelir: [], personel: kp };
  ev(`faturaDosyasi(${JSON.stringify(F)})`);
  ok(J('S.fatura.personel.kisiler').length === 5 && ev('FATURA_MSG.metin').indexOf('kesinleşen kadro (5 kişi)') >= 0, 'fatura verisindeki personel bölümü yüklenir');
  // beyannamede olup planda olmayan kişi listeye kendiliğinden eklenir (mavi), net maaş önerisi brütten
  const yi = ev(`S.personel.findIndex((p) => p.ad === 'Yen.. Öğr..')`);
  ok(yi >= 0 && J(`S.personel[${yi}].belge`).brut === 70000 && ev(`S.personel[${yi}].tur`) === 'Kadrolu' && ev('FATURA_MSG.metin').indexOf('1 kişi beyannameden') >= 0,
     'beyannamedeki yeni kişi boş satıra eklendi (kısaltılmış ad, Kadrolu, brüt bilgisiyle)');
  const no = ev(`R.pers[${yi}].netOneri`);
  ok(no > 45000 && no < 70000 && ev(`R.pers[${yi}].R`) === no, `net maaş önerisi brütten (70.000 → ${no}) ve hesaba girer`);
  ev(`go('personel')`);
  const inpNet = w.document.querySelector(`input[data-path="personel.${yi}.mevcutNet"]`), inpAd = w.document.querySelector(`input[data-path="personel.${yi}.ad"]`);
  ok(inpNet && inpNet.classList.contains('belge') && inpNet.placeholder !== '' && inpNet.value === '' && inpAd.classList.contains('belge'),
     'mevcut net alanı boş, öneri mavi yer tutucu olarak görünür; ad alanı mavi');
  ev(`S.personel[${yi}].mevcutNet = 50000; touch();`);
  ok(ev(`R.pers[${yi}].R`) === 50000, 'elle yazılan net maaş öneriden önce gelir');
  ev(`faturaDosyasi(${JSON.stringify(F)})`);
  ok(ev(`S.personel.filter((p) => p.ad === 'Yen.. Öğr..').length`) === 1, 'veri yeniden yüklenince aynı kişi ikinci kez eklenmez');
  ev(`S.personel[${yi}].ad = null; S.personel[${yi}].mevcutNet = null; delete S.personel[${yi}].belge; faturaDosyasi(${JSON.stringify(F)})`);
  ok(ev(`S.personel.filter((p) => p.ad === 'Yen.. Öğr..').length`) === 0, 'kullanıcının sildiği kişi yeniden eklenmez');
  // asgari ücret uyarısı: mevcut net bugünkü asgari ücretle (asgOcak0) karşılaştırılır; zammı Eylül'de olsa da
  ev(`S.personel[0].mevcutNet = S.params.asgOcak0; S.personel[0].zamAyiOverride = 'Eylül'; touch();`);
  ok(ev('R.pers[0].uyari').indexOf('Mevcut net') < 0, 'mevcut net = bugünkü asgari ücret → uyarı yok (zam Eylül olsa da)');
  ev(`S.personel[0].mevcutNet = S.params.asgOcak0 - 100; touch();`);
  ok(ev('R.pers[0].uyari').indexOf('⛔ Mevcut net') >= 0, 'mevcut net bugünkü asgari ücretin altında → uyarı');
  // Düzeltme 05.12.2026 (gerçek beyanname): kısmi süreli çalışanın (eksik gün nedeni 06) brütü 30 güne tamamlanmaz; kişi yalnız
  // bütünüyle boş satıra eklenir (adı silinmiş ama sınıfı / görevi kalmış satır kullanılmaz); önceden eklenmiş satırın bilgisi tazelenir.
  const bos = ev(`S.personel.findIndex((p) => E.blank(p.ad))`);
  ev(`Object.assign(S.personel[${bos}], { sinif: S.personel[0].sinif, gorev: 'D. Eğitimi', maasaDahil: 0 }); touch();`);
  const kp2 = { ay: '2027-10', kisiler: [Object.assign(kisi('Kıs.. Çal..', 'Destek', 22352.94), { gun: 10, kismi: true }),
    Object.assign(kisi('Ayı.. Ort..', 'Destek', 22352.94), { gun: 10, kismi: false }), kisi('Tam.. Çal..', 'Destek', 33030)] };
  ev(`faturaDosyasi(${JSON.stringify(Object.assign({}, F, { personel: kp2 }))})`);
  const ix = (a) => ev(`S.personel.findIndex((p) => p.ad === ${JSON.stringify(a)})`);
  const ik = ix('Kıs.. Çal..'), io = ix('Ayı.. Ort..'), it = ix('Tam.. Çal..');
  ok(ik >= 0 && io >= 0 && it >= 0 && ik !== bos && io !== bos && it !== bos && ev(`S.personel[${bos}].gorev`) === 'D. Eğitimi' && ev(`E.blank(S.personel[${bos}].ad)`),
     'adı boş ama görevi seçili satıra beyanname kişisi eklenmez (eski seçimini almaz)');
  const nk = ev(`R.pers[${ik}].netOneri`), no2 = ev(`R.pers[${io}].netOneri`), nt = ev(`R.pers[${it}].netOneri`);
  ok(nk > 17000 && nk < 22352.94 && no2 > 3 * nk * 0.8 && nt > nk, `kısmi süreli 22.353 brüt → net ${nk} (30 güne tamamlanmaz); ay ortası giren aynı brüt → ${no2}; tam ay 33.030 → ${nt}`);
  ev(`S.personel[${io}].belge.kismi = false; S.personel[${io}].belge.gun = 10;`);
  const kp3 = { ay: '2027-11', kisiler: [Object.assign(kisi('Ayı.. Ort..', 'Destek', 22352.94), { gun: 10, kismi: true })] };
  ev(`faturaDosyasi(${JSON.stringify(Object.assign({}, F, { personel: kp3 }))})`);
  ok(ev(`S.personel[${io}].belge.kismi`) === true && ev(`S.personel[${io}].belge.ay`) === '2027-11' && Math.abs(ev(`R.pers[${io}].netOneri`) - nk) < 1,
     'veri yeniden yüklenince önceden eklenmiş satırın beyanname bilgisi (kısmi süreli) tazelenir');
  ok(Math.abs(nk - 19000) <= 1, `kısmi süreli: istisnalar gün oranına bölünmez – gerçek beyannamedeki gibi brüt − SGK = 19.000 (${nk})`);
  // beyanname gerçek neti verirse (belge.net) öneri odur; eksik günlü (kısmi olmayan) kişide 30 güne tamamlanır
  const kp4 = { ay: '2027-12', kisiler: [Object.assign(kisi('Ger.. Net..', 'İdari', 171533.61), { net: 114659.25 }), Object.assign(kisi('Yar.. Ay..', 'İdari', 50000), { gun: 15, net: 20000 })] };
  ev(`faturaDosyasi(${JSON.stringify(Object.assign({}, F, { personel: kp4 }))})`);
  const ig = ix('Ger.. Net..'), iy = ix('Yar.. Ay..');
  ok(ev(`R.pers[${ig}].netOneri`) === 114659 && ev(`R.pers[${iy}].netOneri`) === 40000 && ev(`S.personel[${ig}].belge.net`) === 114659.25,
     `gerçek net öneri olur (171.534 brüt → 114.659; brütten tahmin dilim nedeniyle yüksek çıkıyordu); 15 gün 20.000 net → 40.000`);
  // sınıfsız kişinin zam ayı Eylül sayılır: bütçe döneminde tek zam (09.12.2026) – 35.001 net sonraki yılın Ocak asgari ücretinin (45.000) altında
  ok(ev(`R.pers[${it}].uyari`).indexOf(' Ocak asgari ücretinin altında (45.000 TL; zam ayına göre') >= 0, 'tek zamda yeni net sonraki yılın Ocak asgari ücretiyle denetlenir (sınıfsız → Eylül)');
  ev(`S.personel[${it}].sinif = 'Destek personeli'; touch();`);     // Ocak zammı: iki artış, 35.001 × 45.000 / 35.000 ≥ 45.000
  ok(ev(`R.pers[${ik}].uyari`).indexOf('asgari') < 0 && ev(`R.pers[${it}].uyari`).indexOf('asgari') < 0,
     'kısmi süreli çalışanın asgari ücretin altındaki neti uyarı vermez (tam çalışan da asgari ücretin üstünde)');
  ev(`S.personel[0].tur = 'Ders Saat Ücretli'; S.personel[0].mevcutNet = 5000; delete S.personel[0].zamAyiOverride; touch();`);
  ok(ev('R.pers[0].uyari').indexOf('asgari') < 0, 'ders saati ücretli personelde asgari ücret uyarısı yok (05.12.2026)');
  ev(`S.personel[0].tur = 'Kadrolu'; touch();`);
  ok(ev('R.pers[0].uyari').indexOf('⛔ Mevcut net') >= 0, 'aynı tutar kadroluda yine uyarı verir');
  ok(errors.length === 0, 'hata yok ' + JSON.stringify(errors.slice(0, 3)));
  console.log(fail ? `\n${fail} test BAŞARISIZ` : '\nKADRO KARŞILAŞTIRMA TESTLERİ GEÇTİ');
  process.exit(fail ? 1 : 0);
})();
