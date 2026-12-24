// Aylık nakit akışı arayüz testleri (Nakit Akışı, Bölüm 5.4):
//  A) eski şemalı kayıt (dağılım ve nakit parametreleri yok) → normalize, eşit dağılımla çalışır, denetimler 0
//  B) 15 sütunlu Aylık Dağılım bloğu gerçek "paste" olayıyla yapıştırılır (Talimat 3. bölüm biçimi)
//     Gerçek fatura programı metniyle denemek için: set NAKIT_METIN=C:\yol\aylik_dagilim.txt && node tests/test_nakit_ui.js
//  C) parametreler, D) Excel ile birebir (sc_nakit), E) yıl devri, F) ekran / ibare
const { JSDOM, VirtualConsole } = require('jsdom');
const fs = require('fs'), path = require('path');
const html = fs.readFileSync(path.join(__dirname, '..', 'web', 'Kayit_Ucreti_Planlama.html'), 'utf8');
const eski = JSON.parse(fs.readFileSync(path.join(__dirname, 'fixtures', 'eski_durum.json'), 'utf8')).state;
const scN = JSON.parse(fs.readFileSync(path.join(__dirname, '..', 'web', 'sc_nakit.json'), 'utf8'));
const errors = [];
let fail = 0; const ok = (c, m) => { if (!c) { fail++; console.log('  ✗', m); } else console.log('  ✓', m); };
const near = (a, b, t) => Math.abs(a - b) <= (t === undefined ? 0.005 : t);
const vc = new VirtualConsole(); vc.on('jsdomError', (e) => errors.push('jsdomError: ' + (e.detail || e.message || e))); vc.on('error', (e) => errors.push('console.error: ' + e));
const dom = new JSDOM(html, { runScripts: 'dangerously', pretendToBeVisual: true, url: 'http://localhost/', virtualConsole: vc,
  beforeParse(win) { win.localStorage.setItem('kucret_planlama_v1', JSON.stringify(eski)); } });
const w = dom.window; w.confirm = () => true; w.alert = (m) => errors.push('alert: ' + m);
w.URL.createObjectURL = () => 'blob:x'; w.URL.revokeObjectURL = () => {};
const ev = (c) => w.eval(c);
const J = (c) => JSON.parse(ev(`JSON.stringify(${c})`));
const paste = (el, txt) => { const pe = new w.Event('paste', { bubbles: true, cancelable: true }); pe.clipboardData = { getData: () => txt }; el.dispatchEvent(pe); return pe.defaultPrevented; };

setTimeout(() => {
  console.log('A) eski şemalı kayıt');
  ok(errors.length === 0, 'açılışta hata yok ' + JSON.stringify(errors.slice(0, 3)));
  ok(!('dagilim' in eski) && !('nakitTaksit' in eski.params), 'fikstür gerçekten eski şemada (dağılım ve nakit parametresi yok)');
  const P = J('S.params');
  ok(ev('S.dagilim.length') === 500 && J('S.dagilim[0]').a.length === 12, 'dağılım alanı 500 boş satırla eklendi');
  ok(P.nakitGun === 45 && P.nakitTaksit === 12 && P.nakitAlisKdv === 0.2 && (P.nakitBaslangic === null || P.nakitBaslangic === undefined), 'nakit parametreleri varsayılanlarla eklendi (45 gün, 12 taksit, %20)');
  ok(J('R.nakit.kod').every((c) => c.pay.every((x) => x === 1 / 12) && c.oran === 0.2), 'dağılım boşken tüm kodlar eşit dağılım ve varsayılan KDV');
  ok(ev('R.nakit.bilgi.kontrolTahsilat') === 0 && ev('R.nakit.bilgi.kontrolGider') === 0, 'denetimler 0: tahsilat ve gider toplamları');
  ok(near(ev('R.nakit.toplam.g740+R.nakit.toplam.g760+R.nakit.toplam.g770+R.nakit.toplam.g780+R.nakit.toplam.g25'), ev("R.ig.rows.filter(r=>r.tip==='veri').reduce((s,r)=>s+r.J,0)"), 0.01), '12 ayın işletme gideri = İşletme Giderleri kullanılan bütçe toplamı');

  // ---- B) 15 sütunlu yapıştırma
  console.log('B) 15 sütunlu Aylık Dağılım bloğu');
  ev(`go('dagilim')`);
  const kodlar = J(`S.ig.filter((r) => r.tip === 'veri').map((r) => r.kod)`);
  let txt, beklenen = {};
  if (process.env.NAKIT_METIN) {
    txt = fs.readFileSync(process.env.NAKIT_METIN, 'utf8'); console.log('   gerçek metin:', process.env.NAKIT_METIN);
  } else {
    const tr = (x, d) => x.toFixed(d).replace('.', ',');
    const lines = kodlar.map((kod, i) => {
      const ham = Array.from({ length: 12 }, (_, m) => 1 + ((i * 7 + m * 5) % 11) + (m === 0 ? i % 5 : 0));
      const t = ham.reduce((a, b) => a + b, 0); const pay = ham.map((x) => Number((x / t * 100).toFixed(4)));
      const fark = Number((100 - pay.reduce((a, b) => a + b, 0)).toFixed(4)); const en = pay.indexOf(Math.max.apply(null, pay)); pay[en] = Number((pay[en] + fark).toFixed(4));   // yuvarlama farkı en büyük aya
      const kdv = [0, 1, 10, 18, 20][i % 5];
      beklenen[kod] = { pay, kdv };
      return [kod, 'Grup ' + kod].concat(pay.map((x) => tr(x, 4)), [tr(kdv, 2)]).join('\t');
    });
    lines.push(['999.01', 'Eşleşmeyen kod'].concat(Array(11).fill('0,0000'), ['100,0000', '20,00']).join('\t'));
    txt = lines.join('\n') + '\n';
  }
  const satir = txt.replace(/\r/g, '').replace(/\n+$/, '').split('\n');
  ok(satir.every((l) => l.split('\t').length === 15), `blok: ${satir.length} satır, hepsi 15 sütun`);
  ok(paste(w.document.querySelector('[data-g="ad"][data-r="0"][data-c="0"]'), txt), 'yapıştırma olayı uygulama tarafından karşılandı');
  const D = J('S.dagilim.filter((x) => x.kod !== null)');
  ok(D.length === satir.length, `yapışan satır sayısı ${D.length} = ${satir.length}`);
  ok(D.every((x) => near(x.a.reduce((s, v) => s + (v || 0), 0), 100, 0.01) || x.kod === '999.01'), 'her satırın ay payları toplamı 100 (virgüllü 4 ondalık okundu)');
  const es = J('R.nakit.dagilimEslesmeyen');
  if (!process.env.NAKIT_METIN) {
    ok(es === 1, 'eşleşmeyen satır 1 (999.01)');
    const k03 = J(`R.nakit.kod.find((c) => c.kod === '740.03')`), b03 = beklenen['740.03'], top = b03.pay.reduce((a, b) => a + b, 0);
    ok(k03.pay.every((x, m) => near(x, b03.pay[m] / top, 1e-12)) && near(k03.oran, b03.kdv / 100, 1e-12), '740.03: ay payları ve KDV oranı tablodan alındı');
    const k255 = J(`R.nakit.kod.find((c) => c.kod === '255')`);
    ok(k255.satir > 0 && near(k255.tutar.reduce((a, b) => a + b, 0), k255.J, 0.01), '255 (2’li kod) eşleşti; aylık tutarlar toplamı = kullanılan bütçe');
  } else ok(es === 0, 'gerçek metinde eşleşmeyen kod 0: ' + es);
  ok(ev('R.nakit.bilgi.kontrolGider') === 0, 'yapıştırma sonrası gider denetimi 0');
  ok(ev(`document.querySelector('#dagilimSum').textContent`).indexOf('satır') >= 0, 'özet satırı: ' + ev(`document.querySelector('#dagilimSum').textContent`));
  const alis = J('R.nakit.toplam.alisKdv'), bek = J('R.nakit.kod.reduce((s,c)=>s+c.J*c.oran,0)');
  ok(near(alis, bek, 0.01), 'alış KDV’si toplamı = Σ kullanılan bütçe × KDV oranı');

  // ---- C) parametreler
  console.log('C) Varsayımlar → Nakit akışı');
  ev(`go('varsayim')`);
  const tk = w.document.querySelector('[data-path="params.nakitTaksit"]'); tk.value = '10'; tk.dispatchEvent(new w.Event('input', { bubbles: true }));
  ok(ev('R.nakit.taksitSayisi') === 10, 'taksit sayısı 10 uygulandı');
  const n0 = w.document.querySelector('[data-path="params.nakitBaslangic"]'); n0.value = '-1.000.000'; n0.dispatchEvent(new w.Event('input', { bubbles: true }));
  ok(ev('S.params.nakitBaslangic') === -1000000 && !n0.classList.contains('bad') && ev('R.nakit.satir.donemBasi[0]') === -1000000, '1 Eylül nakit mevcudu (eksi de olabilir) kümülatifin başlangıcı');
  ok(ev('R.nakit.bilgi.kontrolTahsilat') === 0, 'taksit değişince tahsilat denetimi yine 0');

  // ---- D) Excel ile birebir (sc_nakit)
  console.log('D) örnek senaryo (Excel ile hesaplanmış sc_nakit)');
  ev(`loadObj(${JSON.stringify(Object.assign({}, scN.state, { params: Object.assign({}, scN.state.params, { ucretliZam: 'sabit', gorevSurum: 2, igTemizSurum: 1, giderSurum: 1, giderYontem: 'eski' }) }))})`);   // Excel: sabit saat ücreti (eski kural); ig yer tutucu onarımı (17.12.2026) ayrı sınanır; giderSurum 1: eski gider yöntemi (yeni yöntem test_gider_endeks.js)
  ev(`Object.assign(S.params, { ekTakvim: null, ekArtis: ${JSON.stringify(scN.state.params.ekArtis)}, takArtis: null, ekUcretYeni: ${JSON.stringify(scN.state.params.ekUcretYeni === undefined ? null : scN.state.params.ekUcretYeni)}, ekUcretSonraki: ${JSON.stringify(scN.state.params.ekUcretSonraki === undefined ? null : scN.state.params.ekUcretSonraki)} }); touch();`);   // ek ders takvimi (09.12.2026): Excel karşılaştırması eski kuralla (artış oranı)
  const X = scN.expected.nakit, Rn = J('R.nakit');
  let fark = 0, say = 0;
  Object.keys(X).forEach((k) => X[k].slice(0, 12).forEach((v, m) => { say++; if (!near(v || 0, Rn.satir[k][m], 1e-6 * Math.max(1, Math.abs(v || 0)))) fark++; }));
  ok(fark === 0, `arayüzdeki nakit tablosu Excel’le aynı: ${say} hücre, fark ${fark}`);
  ok(Rn.bilgi.enDusukAy === scN.expected.nakitBilgi.enDusukAy, 'en düşük ay Excel’le aynı: ' + Rn.bilgi.enDusukAy);
  ev(`go('nakit')`);
  const ekran = w.document.querySelector('#v-nakit');
  ok(ekran.querySelectorAll('table.nakit tbody tr').length === ev('nakitSatirlari().length') && ekran.querySelectorAll('svg').length === 1, 'Nakit Akışı ekranı: tablo (' + ev('nakitSatirlari().length') + ' satır, 26 akış + 3 bölüm) ve grafik');
  ok(ekran.querySelectorAll('td.redc').length === Rn.satir.kumulatif.filter((v) => v < -0.5).length, 'eksi kümülatif aylar kırmızı: ' + ekran.querySelectorAll('td.redc').length);
  ok(ekran.textContent.indexOf('Nakit açığı') >= 0, 'nakit açığı bilgi satırı');
  ev(`go('ozet')`); ok(w.document.querySelector('#v-ozet').textContent.indexOf('Nakit açığı') >= 0, 'Özet’te nakit açığı bilgi satırı');

  // ---- E) yıl devri
  const yd = J(`(function(){ const n = yearRollover(S, R); return [n.dagilim.filter((x) => x.kod !== null).length, n.params.nakitBaslangic, n.params.nakitGun, n.params.nakitTaksit, n.params.nakitAlisKdv]; })()`);
  ok(yd[0] === 0 && yd[1] === null && yd[2] === 30 && yd[3] === 10 && yd[4] === 0.18, 'yıl devri: dağılım ve 1 Eylül nakit temizlendi, diğer nakit parametreleri kaldı: ' + JSON.stringify(yd));

  // ---- F) ibare, CSV, hatasızlık
  ok(w.document.querySelector('#telif').textContent.indexOf("Tüm hakları Dijital Eğitim'e aittir.") >= 0, 'sahiplik ibaresi sayfa altında');
  let csvTxt = ''; w.eval('download = function(n, t){ window.__csv = t; }'); ev(`ACT['csv-nakit']()`); csvTxt = ev('window.__csv || ""');
  ok(csvTxt.split('\r\n').length === 27, 'Nakit CSV: başlık + 26 satır');
  ok(errors.length === 0, 'tüm testlerde hata yok ' + JSON.stringify(errors.slice(0, 4)));
  console.log(fail ? 'BAŞARISIZ: ' + fail : 'NAKİT AKIŞI TESTLERİ GEÇTİ');
  process.exit(fail ? 1 : 0);
}, 400);
