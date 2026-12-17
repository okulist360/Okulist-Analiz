// fatura programı – bütçe bağlantısı arayüz testleri:
//  A) eski şemalı kayıt (40 satırlı ig, 5 sütunlu mizan, digerGider yok) tarayıcı deposundan yüklenir → veri kaybı yok, sonuç aynı
//  B) 3.2 biçiminde 7 sütunlu, 100+ satırlık blok Mizan alanına gerçek "paste" olayıyla yapıştırılır
//  C) Ağustos sütunları, kaleme özel enflasyon, 253–255, Diğer Giderler, kitap notu, yıl devri, sahiplik ibaresi
const { JSDOM, VirtualConsole } = require('jsdom');
const fs = require('fs'), path = require('path');
const html = fs.readFileSync(path.join(__dirname, '..', 'web', 'Kayit_Ucreti_Planlama.html'), 'utf8');
const errors = [];
let fail = 0; const ok = (c, m) => { if (!c) { fail++; console.log('  ✗', m); } else console.log('  ✓', m); };
const near = (a, b, t) => Math.abs(a - b) <= (t === undefined ? 0.005 : t);

// ---- A) eski şemalı kayıt: önceki sürümün (40 satır ig) durumu; fixtures/eski_durum.json
const eski = JSON.parse(fs.readFileSync(path.join(__dirname, 'fixtures', 'eski_durum.json'), 'utf8'));
const eskiS = eski.state, eskiX = eski.expected;
const vc = new VirtualConsole(); vc.on('jsdomError', (e) => errors.push('jsdomError: ' + (e.detail || e.message || e))); vc.on('error', (e) => errors.push('console.error: ' + e));
const dom = new JSDOM(html, { runScripts: 'dangerously', pretendToBeVisual: true, url: 'http://localhost/', virtualConsole: vc,
  beforeParse(win) { win.localStorage.setItem('kucret_planlama_v1', JSON.stringify(Object.assign({}, eskiS, { params: Object.assign({}, eskiS.params, { gorevSurum: 2, igTemizSurum: 1, giderSurum: 1, giderYontem: 'eski' }) }))); } });   // giderSurum 1: eski kalem büyümesi yöntemiyle kalır (yeni yöntem test_gider_endeks.js)   // görev varsayılanları geçişi (11.12.2026) ve örnek verinin ig yer tutucu onarımı (17.12.2026; fikstürün C tutarları Excel'in deneme dizisi) ayrı sınanır; Excel eski görev değerleriyle
const w = dom.window; w.confirm = () => true; w.alert = (m) => errors.push('alert: ' + m);
w.URL.createObjectURL = () => 'blob:x'; w.URL.revokeObjectURL = () => {};
const ev = (c) => w.eval(c);
const J = (c) => JSON.parse(ev(`JSON.stringify(${c})`));

setTimeout(() => {
  console.log('A) eski şemalı kayıt');
  ok(errors.length === 0, 'açılışta hata yok ' + JSON.stringify(errors.slice(0, 3)));
  ok(eskiS.ig.length === 40 && !eskiS.params.digerGider && eskiS.mizan.length && !('da' in eskiS.mizan[0]), 'fikstür gerçekten eski şemada (ig 40 satır, digerGider yok, mizan 5 alan)');
  const S = J('S');
  ok(S.ig.length === 45, 'ig satır sayısı 40 → 45: ' + S.ig.length);
  let kayip = 0;
  eskiS.ig.forEach((r, i) => ['row', 'kod', 'tip', 'c', 'd', 'e', 'karar', 'dagitim', 'kalem', 'degisken'].forEach((k) => { if (JSON.stringify(r[k]) !== JSON.stringify(S.ig[i][k])) kayip++; }));
  ok(kayip === 0, 'mevcut 40 satırın verisi korundu (kod, tip, c, d, e, karar, dağıtım, kalem, değişken): fark ' + kayip);
  ok(S.ig.slice(40).map((r) => r.kod).join(',') === '253–255,253,254,255,' && S.ig.slice(40).map((r) => r.tip).join(',') === 'baslik,veri,veri,veri,toplam', 'yeni satırlar varsayılanlarıyla eklendi: ' + S.ig.slice(40).map((r) => r.kod + ':' + r.tip).join(' '));
  ok(S.ig.filter((r) => r.tip === 'veri').every((r) => r.da === null && r.ea === null && r.enf === null), 'veri satırlarında da / ea / enf = null');
  ok(S.ig.find((r) => r.kod === '740.14').ad === 'Küçük Demirbaş Alım Giderleri', '740.14 adı güncellendi');
  ok(Array.isArray(S.params.digerGider) && S.params.digerGider.length === 6 && S.params.digerGider[0].ad === 'Bina kirası (faturasız)' && S.params.digerGider.every((d) => d.tutar === null), 'params.digerGider 6 boş satırla eklendi');
  ok(S.mizan.length === 500 && S.mizan[0].kod === eskiS.mizan[0].kod && S.mizan[0].c === eskiS.mizan[0].c && S.mizan[0].da === null && S.mizan[0].ea === null, 'eski mizan satırı korundu, da / ea = null');
  ok(!('tutar' in S.params.digerGelir[0]) && S.params.digerGelir[0].fiyat === eskiS.params.digerGelir[0].tutar && S.params.digerGelir[0].adet === null && S.ogr[3].mevcut === eskiS.ogr[3].mevcut && S.personel[2].mevcutNet === eskiS.personel[2].mevcutNet, 'diğer alanlar (diğer gelir, öğrenci, personel) korundu');
  // ders saat ücretli zammı (07.12.2026): eski kayıt yeni kurala geçer (karar); Excel karşılaştırması eski kuralla (sabit saat ücreti)
  ok(S.params.ucretliZam === 'zam', 'eski kayıt ders saat ücretli zammı kuralına geçti'); ev(`S.params.ucretliZam = 'sabit'; touch();`);
  ok(S.params.ekTakvim === 'enflasyon' && S.params.ekArtis === null, 'eski kayıt ek ders ücreti takvimine geçti'); ev(`Object.assign(S.params, { ekTakvim: null, ekArtis: ${JSON.stringify(eskiS.params.ekArtis)}, takArtis: null, ekUcretYeni: ${JSON.stringify(eskiS.params.ekUcretYeni === undefined ? null : eskiS.params.ekUcretYeni)}, ekUcretSonraki: ${JSON.stringify(eskiS.params.ekUcretSonraki === undefined ? null : eskiS.params.ekUcretSonraki)} }); touch();`);   // ek ders takvimi (09.12.2026): Excel karşılaştırması eski kuralla (artış oranı)
  const oz = J('[R.ozet.topGelir, R.ozet.topGider, R.ozet.vok, R.ig.top.giderToplam, R.ig.top.isletmeGider]');
  const ex = [eskiX.ozet.butce[24][0], eskiX.ozet.butce[29][0], eskiX.ozet.butce[31][0], eskiX.ig[41].J, eskiX.ig[43].J];
  ok(oz.every((v, i) => near(v, ex[i], 1e-6 * Math.max(1, Math.abs(ex[i])))), 'sonuçlar önceki sürümün Excel sonuçlarıyla aynı (gelir, gider, kâr, gider toplamı): ' + JSON.stringify(oz.map(Math.round)));
  ev(`S.params.ucretliZam = 'zam'; touch();`);
  ok(ev('R.mizanEslesmeyen') === 1, 'eski mizandaki eşleşmeyen satır (999.01) yine işaretli');

  // ---- B) 7 sütunlu yapıştırma
  console.log('B) 7 sütunlu Fatura Okuyucu bloğu');
  ev(`DEFAULTS.params.giderYontem = 'eski'; ACT.reset()`); ev(`go('mizan')`);   // eski yöntem (Ağustos büyümesi) sınanır; yeni yöntem test_gider_endeks.js
  const kodlar = J(`S.ig.filter((r) => r.tip === 'veri').map((r) => r.kod)`);
  ok(kodlar.length === 31 && kodlar.indexOf('255') >= 0 && kodlar.indexOf('253') >= 0, 'veri kodları 31 (253–255 dahil)');
  const tr = (x) => x.toFixed(2).replace('.', ',');           // 3.2: binlik ayırıcısız, virgüllü ondalık
  const lines = [], beklenen = {}, top = [0, 0, 0, 0, 0];
  let n = 0;
  kodlar.forEach((kod, ki) => {
    const alt = kod === '255' ? 1 : (ki % 3) + 3;               // 3–5 alt grup; 255 için ayrıca üst kod satırı
    for (let j = 0; j < alt; j++) {
      const kodS = kod === '255' ? '255' : `${kod}.${String(j + 1).padStart(3, '0')}`;
      const v = [123456.78 + ki * 1000 + j * 17.31, 23456.5 + ki * 100 + j, 34567.25 + ki * 120 + j * 2, 4567.89 + ki * 10, 5678.9 + ki * 11];
      if (ki === 0 && j === 0) v[0] = 1234567.89;
      if (j === 1) v[2] = -1500.25;                              // iade faturası: eksi tutar
      if (ki % 5 === 0 && j === 0) { v[3] = 0; }
      lines.push([kodS, `Alt grup ${ki}-${j} (örnek)`].concat(v.map(tr)).join('\t'));
      beklenen[kod] = beklenen[kod] || [0, 0, 0, 0, 0];
      v.forEach((x, k) => { beklenen[kod][k] += Number(x.toFixed(2)); top[k] += Number(x.toFixed(2)); }); n++;
    }
  });
  ok(n >= 100, '3.2 biçiminde üretilen blok: ' + n + ' satır, 7 sütun, başlıksız, satır sonu \\n');
  const txt = lines.join('\n') + '\n';
  const hedef = w.document.querySelector('[data-g="mz"][data-r="0"][data-c="0"]');
  const pe = new w.Event('paste', { bubbles: true, cancelable: true }); pe.clipboardData = { getData: () => txt };
  hedef.dispatchEvent(pe);
  ok(pe.defaultPrevented, 'yapıştırma olayı uygulama tarafından karşılandı');
  const M = J('S.mizan.filter((m) => m.kod !== null)');
  ok(M.length === n, `yapışan satır sayısı ${M.length} = ${n}`);
  ok(M[0].kod === '740.03.001' && typeof M[0].kod === 'string' && M[0].c === 1234567.89, 'kod metin, 1234567,89 → 1234567.89: ' + JSON.stringify(M[0]).slice(0, 120));
  ok(M.some((m) => m.kod === '255') && M.filter((m) => m.e === -1500.25).length > 20, 'eksi tutar (-1500,25) ve 255 kodu yapıştı');
  const sum = (k) => M.reduce((a, m) => a + (m[k] || 0), 0);
  const cols = ['c', 'd', 'e', 'da', 'ea'];
  ok(cols.every((k, i) => near(sum(k), top[i], 0.005)), 'yapıştırılan sütun toplamları kaynakla aynı (kuruş): ' + cols.map((k) => sum(k).toFixed(2)).join(' / '));
  ok(ev('R.mizanEslesmeyen') === 0 && J('R.V.mizanEs').filter((x) => x === 'Eşleşmedi').length === 0, 'eşleşmeyen satır 0');
  ok(ev(`document.querySelectorAll('#v-mizan input.bad').length`) === 0, 'eksi tutar hücresi hatalı (kırmızı) işaretlenmedi');
  const igT = J('R.ig.top');
  ok(near(igT.C, top[0], 0.01) && near(igT.D, top[1], 0.01) && near(igT.E, top[2], 0.01) && near(igT.DA, top[3], 0.01) && near(igT.EA, top[4], 0.01), 'İşletme Giderleri sütun toplamları = yapıştırılan toplamlar (c, d, e, da, ea)');
  const r03 = J(`R.ig.rows[S.ig.findIndex((r) => r.kod === '740.03')]`), b03 = beklenen['740.03'];
  ok(near(r03.C, b03[0], 0.01) && near(r03.EA, b03[4], 0.01), '740.03.001… alt grupları 740.03 kalemine toplandı');
  ok(near(r03.F, (b03[2] + b03[4]) / (b03[1] + b03[3]) - 1, 1e-9), 'büyüme = (e + ea) ÷ (d + da) − 1: ' + r03.F.toFixed(6));
  const r255 = J(`R.ig.rows[S.ig.findIndex((r) => r.kod === '255')]`);
  ok(near(r255.C, beklenen['255'][0], 0.01) && r255.J > 0, '255 satırı doldu, kullanılan bütçe > 0: ' + Math.round(r255.J));
  ok(near(J('R.ig.rows[S.ig.findIndex((r) => r.kod === "253–255")+4].J'), ['253', '254', '255'].reduce((a, k) => a + J(`R.ig.rows[S.ig.findIndex((r) => r.kod === '${k}')].J`), 0), 0.5), '253–255 TOPLAM = üç satırın toplamı');
  ev(`go('ig')`);
  ok(w.document.querySelector(`[data-path="ig.${ev("S.ig.findIndex((r) => r.kod === '740.03')")}.da"]`).placeholder !== '', 'İşletme Giderleri’nde Ağustos hücresi yapıştırılan tutarı silik gösteriyor');

  // ---- C) kaleme özel enflasyon, Diğer Giderler, kitap notu
  console.log('C) yeni alanlar');
  const i03 = ev("S.ig.findIndex((r) => r.kod === '740.03')");
  let enfEl = w.document.querySelector(`[data-path="ig.${i03}.enf"]`);
  ok(Math.abs(Number(enfEl.placeholder.replace(',', '.')) - 100 * ((4 / 12) * 0.27 + (8 / 12) * 0.4)) < 0.006 && enfEl.placeholder === '35,67',
     'kaleme özel enflasyon boşken etkin genel oran silik görünüyor, en çok 2 ondalık (Eylül–Aralık %27, Ocak–Ağustos %40 → 35,67): ' + enfEl.placeholder);
  ev('S.params.enflasyon2 = null; touch();');
  enfEl = w.document.querySelector(`[data-path="ig.${i03}.enf"]`);
  ok(enfEl.placeholder === '27', 'sonraki yıl tahmini boşsa genel oran: ' + enfEl.placeholder);
  const G03 = ev(`R.ig.rows[${i03}].G`);
  enfEl.value = '40'; enfEl.dispatchEvent(new w.Event('input', { bubbles: true }));
  ok(ev(`S.ig[${i03}].enf`) === 0.4 && ev(`R.ig.rows[${i03}].H`) === Math.round(G03 * 1.4), 'özel oran %40 → bütçe = tahmin × 1,40');
  ok(/1 kalemde/.test(w.document.querySelector('#igEnfOzet').textContent), 'üst satır: kaç kalemde özel oran → ' + w.document.querySelector('#igEnfOzet').textContent);
  ev(`S.params.enflasyon2 = 0.4; touch();`);
  ok(w.document.querySelector('#igEnfOzet').textContent.indexOf('<span') < 0 && /Eylül–Aralık \d{4} /.test(w.document.querySelector('#igEnfOzet').textContent) && /Ocak–Ağustos \d{4} /.test(w.document.querySelector('#igEnfOzet').textContent), 'sonraki yıl tahmini doluyken enflasyon özeti yılları yazıyla gösterir (HTML kodu düz metin görünmez): ' + w.document.querySelector('#igEnfOzet').textContent);
  const F03 = ev(`R.ig.rows[${i03}].F`); ok(near(F03, r03.F, 1e-12), 'büyümenin yedeği / değeri özel orandan etkilenmedi');
  const gt0 = ev('R.ig.top.giderToplam'), eg0 = J('R.havuz["Eğitim"].genel');
  ev(`go('varsayim')`);
  const adEl = w.document.querySelector('[data-path="params.digerGider.0.ad"]'), tuEl = w.document.querySelector('[data-path="params.digerGider.0.tutar"]');
  ok(adEl && tuEl, 'Varsayımlar’da Diğer Giderler tablosu var (ad + tutar)');
  adEl.value = 'Stopajlı kira'; adEl.dispatchEvent(new w.Event('input', { bubbles: true }));
  tuEl.value = '1.200.000'; tuEl.dispatchEvent(new w.Event('input', { bubbles: true }));
  ok(ev('S.params.digerGider[0].ad') === 'Stopajlı kira' && ev('S.params.digerGider[0].tutar') === 1200000, 'ad değiştirilebilir, tutar 1.200.000 okundu');
  ok(near(ev('R.ig.top.giderToplam') - gt0, 1200000, 1e-6) && ev('R.ig.top.diger') === 1200000, 'gider toplamı tam 1.200.000 arttı (büyüme / enflasyon uygulanmadı)');
  const eg1 = J('R.havuz["Eğitim"].genel'), dagO = J('R.dag["Öğrenci"]');
  ok([0, 1, 2].every((k) => near(eg1[k] - eg0[k], 1200000 * dagO[k], 1e-4)), 'Eğitim havuzuna Öğrenci anahtarıyla eklendi');
  ok(/Aynı gider hem burada hem İşletme Giderleri’nde yazılmamalı/.test(w.document.querySelector('#v-varsayim').innerHTML), 'çift sayım uyarısı görünüyor');
  ev(`go('ig')`);
  ok(w.document.querySelector('#v-ig').textContent.indexOf('Diğer Giderler (Varsayımlar’dan)') >= 0, 'İşletme Giderleri’nin altında Diğer Giderler satırı');
  const ik = ev("S.ig.findIndex((r) => r.kod === '740.04')");
  ev(`S.ig[${ik}].d = 100000; S.ig[${ik}].da = 0; S.ig[${ik}].e = 250000; S.ig[${ik}].ea = 0; touch()`);
  ok(ev(`R.ig.rows[${ik}].kitapNot`) === true && w.document.querySelector(`tr[data-kn="${ik}"]`).style.display === '', 'kitap büyümesi %150 → bilgi notu görünür');
  const tut = ev(`R.ig.rows[${ik}].J`); ok(tut === ev(`R.ig.rows[${ik}].H`), 'kitap tutarı kendiliğinden değişmedi (öneri yalnız not)');
  ev(`S.ig[${ik}].e = 128000; touch()`);
  ok(ev(`R.ig.rows[${ik}].kitapNot`) === false && w.document.querySelector(`tr[data-kn="${ik}"]`).style.display === 'none', 'büyüme %28 → not gizlendi');
  ok(ev('R.ozet.uyariSayisi') === ev('R.ozet.kontrol.filter((k) => !k.ok).length'), 'kitap notu uyarı sayısına girmiyor');
  // yıl devri: gider tutarları taşınmaz – yeni yılın giderleri fatura verisinden / mizandan gelir
  const yd = J(`(function(){ const n = yearRollover(S, R); const i = ${i03}; return [n.ig[i].c, n.ig[i].d, n.ig[i].e, n.ig[i].da, n.ig[i].ea, n.ig[i].enf, n.mizan[0].kod, n.params.digerGider[0].tutar, n.ig[i].dagitim === S.ig[i].dagitim && n.ig[i].kalem === S.ig[i].kalem]; })()`);
  ok(yd.slice(0, 5).every((v) => v === null) && yd[6] === null && yd[8] === true, 'yıl devri: beş gider sütunu boş, yapıştırma alanı temiz, dağıtım anahtarı ve ücret kalemi kaldı: ' + JSON.stringify(yd));
  ok(yd[5] === null && yd[7] === null && J('yearRollover(S, R).params.digerGider[0].ad') === 'Stopajlı kira' && J('yearRollover(S, R).ig.filter((r) => r.tip === "veri" && r.enf !== null).length') === 0, 'yıl devri: kaleme özel enflasyon ve Diğer Giderler tutarları temizlendi, satır adları kaldı');
  // sahiplik ibaresi
  const ib = "Tüm hakları Dijital Eğitim'e aittir.";
  ok(w.document.querySelector('#telif').textContent.indexOf(ib) >= 0, 'web sayfa altında sahiplik ibaresi');
  // (karar 27.11.2026, uygulama 15.12.2026): üçüncü kişiye giden çıktıda (yazdırma, paylaşım dosyası) ibare yok
  ok(/@media print\{\.telif\{display:none!important\}\}/.test(html), 'yazdırma çıktısında ibare yok');
  ok(ev('normShareHtml(false)').indexOf(ib) < 0 && ev('normShareHtml(true)').indexOf(ib) < 0, 'Norm Kadro paylaşım dosyasında ibare yok');
  // yedek / geri yükleme yeni alanları taşır
  const b = ev('JSON.stringify(S)'); ev(`loadObj(JSON.parse(${JSON.stringify(b)}))`);
  ok(ev('S.params.digerGider[0].tutar') === 1200000 && ev(`S.ig[${i03}].enf`) === 0.4 && ev('S.mizan[0].da') !== null, 'yedekten yükleme yeni alanları koruyor');
  ok(errors.length === 0, 'tüm testlerde hata yok ' + JSON.stringify(errors.slice(0, 4)));
  console.log(fail ? 'BAŞARISIZ: ' + fail : 'FATURA BAĞLANTISI TESTLERİ GEÇTİ');
  process.exit(fail ? 1 : 0);
}, 400);
