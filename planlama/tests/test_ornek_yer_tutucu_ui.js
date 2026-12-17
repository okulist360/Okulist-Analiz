// İşletme Giderleri yer tutucuları (kullanıcı hata bildirimi 17.12.2026): eski örnek verinin ig satırlarındaki deneme tutarları (50.000, 51.000 …)
// satırı “elle” yapıyor, sonradan aktarılan fatura / mizan verisi kullanılmıyordu.
//  A) örnek veride ig satırları boş, tutarlar örnek mizandan; örneğin sonuçları eskisiyle aynı
//  B) kayıtlı çalışma açılırken (tarayıcı kaydı / yedekten yükle) birebir yer tutucular bir kez temizlenir, bilgi notu çıkar; gerçek elle giriş korunur
//  C) Okulist Analiz verisi aktarılınca yer tutucular ve örnek mizan satırları temizlenir
//  D) “Örnek veri yüklü” şeridi bayrakla: örnek veride görünür, gerçek veri aktarımında ve Sıfırla'da kalkar, yedekle taşınır
//  E) tutarın kaynağı (fatura / mizan / elle) ve birikimli mizan uyarısı
const { JSDOM, VirtualConsole } = require('jsdom');
const fs = require('fs'), path = require('path');
const html = fs.readFileSync(path.join(__dirname, '..', 'web', 'Kayit_Ucreti_Planlama.html'), 'utf8');
let fail = 0; const ok = (c, m) => { if (!c) { fail++; console.log('  ✗', m); } else console.log('  ✓', m); };

async function ac(depo) {
  const errors = [];
  const vc = new VirtualConsole(); vc.on('jsdomError', (e) => errors.push('jsdomError: ' + (e.detail || e.message || e))); vc.on('error', (e) => errors.push('console.error: ' + e));
  const dom = new JSDOM(html, { runScripts: 'dangerously', pretendToBeVisual: true, url: 'http://localhost/', virtualConsole: vc,
    beforeParse(w) { if (depo) w.localStorage.setItem('kucret_planlama_v1', JSON.stringify(depo)); } });
  const w = dom.window; w.confirm = () => true; w.alert = (m) => errors.push('alert: ' + m);
  w.URL.createObjectURL = () => 'blob:x'; w.URL.revokeObjectURL = () => {};
  await new Promise((r) => setTimeout(r, 250));
  return { w, errors, ev: (c) => w.eval(c), J: (c) => JSON.parse(w.eval(`JSON.stringify(${c})`)) };
}
const satir = (t, kod) => t.J(`(() => { const i = S.ig.findIndex((r) => r.tip === 'veri' && String(r.kod) === '${kod}'); return Object.assign({ i, c: S.ig[i].c }, R.ig.rows[i]); })()`);

const F = {
  tur: 'fatura-okuyucu/kayit-ucreti', surum: 2, kimlik: 'hayali-yer-tutucu-1', kurum: 'Hayali Koleji', butceYili: 2027, olusturma: '2026-12-17',
  gider: { calismaYili: 2026, kesim: '2026-11', gercekAy: 3, gercekDonem: 'Eylül–Kasım 2026', tahminDonem: 'Aralık 2026 – Ağustos 2027', kalemler: [
    { kod: '740.03', ad: 'İaşe ve yemek giderleri', gecenDonem: 3000000, gecenAyni: 700000, gercek: 900000, gecenKalan: 2300000, buyume: 0.2, kalemBuyume: 0.2, buyumeKaynak: 'kalem' },
    { kod: '740.06', ad: 'Elektrik, su, doğalgaz', gecenDonem: 800000, gecenAyni: 150000, gercek: 190000, gecenKalan: 650000, buyume: 0.25, kalemBuyume: 0.25, buyumeKaynak: 'kalem' }] },
};

(async () => {
  console.log('A) örnek veri: ig satırları boş, tutarlar örnek mizandan; sonuçlar eskisiyle aynı');
  const a = await ac();
  a.ev('ACT.sample()');
  const igBos = a.ev(`S.ig.filter((r) => r.tip === 'veri').every((r) => E.blank(r.c) && E.blank(r.d) && E.blank(r.e))`);
  const s03 = satir(a, '740.03');
  ok(igBos && s03.kaynak === 'mizan' && s03.C === a.ev(`ORNEK_IG['740.03']`), 'örnek veride ig satırı elle değil; C örnek mizandan: ' + JSON.stringify([s03.kaynak, s03.C]));
  const yeniTop = a.ev('R.ig.top.giderToplam');
  // eski örnek (ig'de yer tutucular, mizan boş) – onarım bayrağı 1 olduğundan temizlenmez: aynı toplam
  a.ev(`(() => { const x = clone(SAMPLE); x.mizan = []; x.ig.forEach((r) => { if (r.tip === 'veri' && ORNEK_IG[String(r.kod)] !== undefined) r.c = ORNEK_IG[String(r.kod)]; }); loadObj(x); })()`);
  ok(a.ev('R.ig.top.giderToplam') === yeniTop && yeniTop > 0, `örneğin gider toplamı eski örnekle aynı (${yeniTop})`);
  ok(a.errors.length === 0, 'hata yok ' + JSON.stringify(a.errors.slice(0, 3)));

  console.log('B) kayıtlı çalışma açılırken bir kez onarım (tarayıcı kaydı)');
  // eski kayıt: örnek veriden kalan yer tutucular + kendi mizanı + gerçek elle yazılmış bir satır; onarım bayrağı yok
  const b0 = await ac(); const eski = b0.J(`(() => { const x = clone(SAMPLE); delete x.params.igTemizSurum; delete x.ui.ornekVeri; x.meta.okul = 'Hayali Koleji';
    x.ig.forEach((r) => { if (r.tip === 'veri' && ORNEK_IG[String(r.kod)] !== undefined) r.c = ORNEK_IG[String(r.kod)]; });
    x.ig.find((r) => r.tip === 'veri' && String(r.kod) === '740.05').c = 98765.5;
    x.mizan = [{ kod: '740.03', ad: 'Yemek', c: 4000000, d: 900000, e: 1100000, da: null, ea: null }, { kod: '740.06', ad: 'Enerji', c: 700000, d: 120000, e: 800000, da: null, ea: null }];
    return x; })()`);
  const b = await ac(eski);
  const b03 = satir(b, '740.03'), b05 = satir(b, '740.05'), b07 = satir(b, '740.07');
  ok(b03.c === null && b03.kaynak === 'mizan' && b03.C === 4000000 && b03.E === 1100000, 'yer tutucu temizlendi; C ve E mizandan: ' + JSON.stringify([b03.c, b03.kaynak, b03.C]));
  ok(b05.kaynak === 'elle' && b05.C === 98765.5, 'gerçek elle yazılmış satır korundu');
  ok(b07.c === null && b07.kaynak !== 'elle' && b07.C === 0, 'mizanı olmayan yer tutucu satır boşaldı (0)');
  ok(b.ev('S.params.igTemizSurum') === 1 && b.ev(`$('#v-baslangic').textContent`).indexOf('Örnek veriden kalan deneme tutarları temizlendi') >= 0,
     'bilgi notu Başlangıç’ta; sürüm bayrağı yazıldı');
  // E) kaynak etiketi ve birikimli mizan uyarısı (740.06: mizanın bu yıl Eylül–Kasım'ı geçen yıl tam dönemden büyük)
  b.ev(`go('ig')`);
  const kyn = (k) => b.ev(`$('span[data-kyn="${satir(b, k).i}"]').textContent`);
  ok(kyn('740.03').indexOf('mizan') >= 0 && kyn('740.05').indexOf('elle') >= 0 && kyn('740.07') === '', 'tutarın kaynağı satırda: ' + JSON.stringify([kyn('740.03'), kyn('740.05'), kyn('740.07')]));
  const bir = b.ev(`$('#igBirikimli').textContent`);
  ok(bir.indexOf('birikimli olabilir') >= 0 && bir.indexOf('740.06') >= 0 && bir.indexOf('740.03') < 0 && kyn('740.06').indexOf('⚠') >= 0,
     'mizanın Eylül–Kasım tutarı geçen yıl tam dönemine eşit / büyükse uyarı (yalnız o kod): ' + bir.slice(0, 90));
  // ikinci açılış: aynı kayıt (artık bayraklı) – not çıkmaz
  const b2 = await ac(b.J('S'));
  ok(b2.ev(`$('#v-baslangic').textContent`).indexOf('Örnek veriden kalan') < 0 && satir(b2, '740.05').C === 98765.5, 'ikinci açılışta not yok, elle giriş duruyor');
  // birebir değilse (yalnız bir satır örnek tutarında) dokunulmaz
  const tek = b0.J(`(() => { const x = clone(SAMPLE); delete x.params.igTemizSurum; x.mizan = []; x.ig.find((r) => r.tip === 'veri' && String(r.kod) === '740.03').c = ORNEK_IG['740.03']; return x; })()`);
  const b3 = await ac(tek);
  ok(satir(b3, '740.03').kaynak === 'elle' && satir(b3, '740.03').C === tek.ig.find((r) => r.kod === '740.03').c, 'tek satır örnek tutarına rastlantıyla eşitse kullanıcının girişi sayılır (temizlenmez)');
  // yedekten yükle yolu da onarır
  const b4 = await ac(); b4.ev(`loadObj(${JSON.stringify(eski)})`);
  ok(satir(b4, '740.03').c === null && satir(b4, '740.05').C === 98765.5 && b4.ev(`$('#v-baslangic').textContent`).indexOf('Örnek veriden kalan deneme tutarları') >= 0, 'yedekten yüklemede de onarım + not');
  ok([b, b2, b3, b4].every((t) => t.errors.length === 0), 'hata yok ' + JSON.stringify(b.errors.concat(b4.errors).slice(0, 3)));

  console.log('C) Okulist Analiz verisi aktarımı: yer tutucular ve örnek mizan satırları temizlenir');
  const c = await ac();
  // onarım bayrağı yazılmış ama yer tutucular kalmış kayıt (ör. örnek veriyle birlikte elle aktarılmış eski dosya) + aktarım
  c.ev(`(() => { const x = clone(SAMPLE); x.ig.forEach((r) => { if (r.tip === 'veri' && ORNEK_IG[String(r.kod)] !== undefined) r.c = ORNEK_IG[String(r.kod)]; }); loadObj(x); })()`);
  ok(satir(c, '740.03').kaynak === 'elle', 'aktarımdan önce yer tutucu satır elle sayılıyor (hata durumu)');
  c.ev(`faturaDosyasi(${JSON.stringify(F)})`);
  const c03 = satir(c, '740.03');
  ok(c03.kaynak === 'fatura' && c03.C === 3000000 && c03.E === 900000, 'aktarımdan sonra C faturadan (geçen dönem 3.000.000): ' + JSON.stringify([c03.kaynak, c03.C]));
  ok(c.ev(`S.mizan.filter((m) => !m.orj && !E.blank(m.c)).length`) === 0 && c.ev('E.mizanKip(S)') === 'program', 'örnek mizan satırları kalktı; mizan kipi program (kendi mizanı sayılmadı)');
  ok(c.ev(`$('#faturaMsg').textContent`).indexOf('deneme tutarı temizlendi') >= 0, 'aktarım iletisinde temizlik yazar');
  ok(c.errors.length === 0, 'hata yok ' + JSON.stringify(c.errors.slice(0, 3)));

  console.log('D) “Örnek veri yüklü” şeridi');
  const d = await ac();
  const serit = () => d.ev(`$('#ornekSerit').style.display !== 'none'`);
  ok(!serit(), 'boş çalışmada şerit yok');
  d.ev('ACT.sample()');
  ok(serit() && d.ev('S.ui.ornekVeri') === true && d.ev(`$('#ornekSerit').textContent`).indexOf('Örnek veri yüklü') >= 0, 'örnek veride şerit görünür');
  const yedek = d.J('S');
  d.ev("S.meta.okul = 'Hayali Koleji'; touch();");
  ok(serit(), 'okul adı değişse de şerit kalır (bayrak, ada bakılmaz)');
  d.ev(`faturaDosyasi(${JSON.stringify(F)})`);
  ok(!serit() && !d.ev('S.ui.ornekVeri'), 'gerçek veri aktarılınca şerit kalkar');
  d.ev(`loadObj(${JSON.stringify(yedek)})`);
  ok(serit(), 'örnek veriyle alınmış yedek yüklenince şerit yine görünür');
  d.ev('ACT.reset()');
  ok(!serit(), 'Sıfırla (yeni çalışma) şeridi kaldırır');
  ok(d.errors.length === 0, 'hata yok ' + JSON.stringify(d.errors.slice(0, 3)));

  console.log(fail ? `\n${fail} test BAŞARISIZ` : '\nHepsi geçti');
  process.exit(fail ? 1 : 0);
})();
