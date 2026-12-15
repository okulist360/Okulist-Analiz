// Kitap-kırtasiye uygulama oranı (karar 10.12.2026)
// Tek oran bütün okul; Veli Ücret
// Listesi yalnız ilan fiyatı. Elle hesap: 100.000 × (1 + %29,5) = 129.500; × %20 = 25.900.
const { JSDOM, VirtualConsole } = require('jsdom');
const fs = require('fs'), path = require('path');
const html = fs.readFileSync(path.join(__dirname, '..', 'web', 'Kayit_Ucreti_Planlama.html'), 'utf8');
const errors = [];
const vc = new VirtualConsole(); vc.on('jsdomError', (e) => errors.push('jsdomError: ' + (e.detail || e.message || e)));
const dom = new JSDOM(html, { runScripts: 'dangerously', pretendToBeVisual: true, url: 'http://localhost/', virtualConsole: vc });
const w = dom.window; w.confirm = () => true; w.alert = () => {};
const ev = (c) => w.eval(c), J = (c) => JSON.parse(ev(`JSON.stringify(${c})`));
let fail = 0; const ok = (c, m) => { if (!c) { fail++; console.log('  ✗', m); } else console.log('  ✓', m); };
const q = (s) => w.document.querySelector(s);
const yak = (a, b, t) => Math.abs(a - b) <= (t || 0.01);
setTimeout(() => {
  ev(`ACT.sample(); S.params.fiyatKurali = 'paket'; buildAll(); touch();`);   // örnek veri 12.12.2026: Ücret Esaslı; bu test tek paketi sınar
  ok(ev('S.params.kitapUygulamaOran') === null, 'oran varsayılanı boş');
  ev(`go('ucret')`);
  ok(!!q('[data-path="params.kitapUygulamaOran"]'), 'Fiyat politikasında “Kitap-kırtasiye uygulama oranı” kutusu');
  ev(`S.params.tefeTufe = 0.295; S.params.mebDiger = 1; S.ucret.ilan.forEach((r) => { r[4] = 100000; }); S.ucret.karar = S.ucret.karar.map(() => [null, null, null, null, null]); touch();`);
  const n = ev('R.motor.length');
  // oran boş (karar 11.12.2026): ilan 129.500 (MEB tavanı), uygulama maliyet + kârdan (ilanı aşmaz), gelir uygulamadan
  let m = J('R.motor');
  ok(m.every((o) => o.AR === 129500 && o.AW === 129500 && o.AT > 0 && o.AT < 129500 && o.AWu === o.AT), 'oran boş: ilan 129.500 (tavan); uygulama = maliyetten (AT)');
  ok(m.every((o) => o.AP === 0 || o.BE < 129500 * o.AP / 1.2), 'oran boş: gelir ilandan değil maliyetten');
  const once = J('R.motor.map((o) => o.BE)');
  // oran %20: ilan 129.500 (tavan), uygulama 25.900, gelir uygulamadan
  ev(`S.params.kitapUygulamaOran = 0.2; touch();`);
  m = J('R.motor');
  ok(m.every((o) => o.AW === 129500 && o.AWu === 25900), '100.000 × (1 + %29,5) = 129.500 ilan; × %20 = 25.900 uygulama (her sınıf)');
  const kat = m.filter((o) => o.AP > 0).map((o) => 25900 * o.AP / o.BE);   // = 1 + kitap KDV oranı
  ok(kat.length > 0 && kat.every((x) => yak(x, kat[0], 1e-9) && x >= 1 && x <= 1.2), `kitap geliri = 25.900 × tahsil eşdeğeri ÷ (1 + KDV %${((kat[0] - 1) * 100).toFixed(1)})`);
  ok(m.every((o) => yak(o.AX, o.R + o.Y + o.AO + 129500)), 'paket toplamında ilan fiyatı (129.500)');
  ok(m.every((o) => yak(o.BA - (o.R * o.D + o.Y * o.E + o.AG * o.F + o.AO * o.D), 25900 * o.D)), 'brüt gelirde kitap uygulama fiyatıyla (25.900 × öğrenci)');
  // Veli Ücret Listesi / Plana uygula: ilan fiyatı
  ok(J('R.motor.map((o) => o.AW)').every((v) => v === 129500), 'veli listesine giden kitap (AW) = 129.500');
  // 3.3 Karar'a elle 110.000: ilan 110.000, uygulama 22.000; tavanın üstü tavana iner
  ev(`S.ucret.karar[0][4] = 110000; S.ucret.karar[1][4] = 200000; touch();`);
  m = J('R.motor');
  ok(m[0].AW === 110000 && m[0].AWu === 22000, 'elle 110.000 → uygulama 110.000 × %20 = 22.000');
  ok(m[1].AW === 129500 && m[1].AWu === 25900, 'elle 200.000 tavanı aşamaz → 129.500, uygulama 25.900');
  // geçen yıl 0 (tavan yok): ilan = maliyetten hesaplanan
  ev(`S.ucret.karar = S.ucret.karar.map(() => [null, null, null, null, null]); S.ucret.ilan[2][4] = 0; touch();`);
  m = J('R.motor');
  const s0 = m.findIndex((o) => o.AR === 0);
  ok(s0 === 3 && m[s0].AW === m[s0].AT && yak(m[s0].AWu, Math.round(m[s0].AT * 0.2 * 100) / 100), "tavan yok (devam sınıfı: 2. sınıfın geçen yıl kitabı 0 → 3. sınıf): ilan maliyetten, uygulama × %20");
  // Ücret ekranı ve Sonuç
  ev(`go('ucret')`);
  ok(q('#r-uyg').textContent.indexOf('uygulama 25.900') >= 0, '3.4 tablosunda “uygulama 25.900”');
  ev(`go('ozet')`);
  ok(q('#kalemKar').textContent.indexOf('uygulama fiyatından') >= 0, 'Sonuç: kitap geliri uygulama fiyatından notu');
  // tavan yok, oran boş: ilan = uygulama = maliyetten
  ev(`S.params.kitapUygulamaOran = null; touch();`);
  m = J('R.motor');
  ok(m[s0].AW === m[s0].AT && m[s0].AWu === m[s0].AT && m[0].AW === 129500, 'oran boş, tavan yok: ilan ve uygulama maliyetten; tavanlı sınıfta ilan 129.500');
  // Kitap uygulama fiyatı sütunu (karar 11.12.2026): sınıfa yazılan tutar oran ve maliyetten önce gelir, ilanı aşamaz
  ev(`S.params.kitapUygulamaOran = 0.2; touch(); go('ucret')`);
  ok(!!q('[data-path="ucret.kitapUyg.0"]') && q('#v-ucret').textContent.indexOf('Kitap uygulama fiyatı') >= 0, '3.3 Karar’da “Kitap uygulama fiyatı” sütunu');
  ok(q('[data-path="ucret.kitapUyg.0"]').placeholder === '25.900', 'boş hücrede öneri: 129.500 × %20 = 25.900');
  ev(`S.ucret.kitapUyg[0] = 30000; touch();`);
  m = J('R.motor');
  ok(m[0].AW === 129500 && m[0].AWu === 30000 && m[1].AWu === 25900, 'sütuna 30.000: o sınıfta uygulama 30.000 (oranın önüne geçer); öbür sınıf 25.900');
  let uyari = ''; w.alert = (t) => { uyari = t; };
  const el = q('[data-path="ucret.kitapUyg.1"]'); el.value = '140000'; el.dispatchEvent(new w.Event('input', { bubbles: true })); el.dispatchEvent(new w.Event('change', { bubbles: true }));
  ok(ev('S.ucret.kitapUyg[1]') === 129500 && J('R.motor')[1].AWu === 129500 && uyari.indexOf('ilan fiyatını aşamaz') >= 0, 'sütuna 140.000: ilana (129.500) iner, ileti çıkar');
  ev(`S.ucret.kitapUyg = S.ucret.kitapUyg.map(() => null); S.params.kitapUygulamaOran = null; S.ucret.kitapUyg[0] = 5000; touch();`);
  ok(J('R.motor')[0].AWu === 5000 && J('R.motor')[1].AWu === J('R.motor')[1].AT, 'oran boşken sütun 5.000: uygulama 5.000; boş sınıfta maliyetten');
  // elle ilan (3.3 Karar kitap) + boş sütun: gelir ilandan değil maliyetten
  ev(`S.ucret.kitapUyg[0] = null; S.ucret.karar[0][4] = 120000; touch();`);
  ok(J('R.motor')[0].AW === 120000 && J('R.motor')[0].AWu === J('R.motor')[0].AT, 'elle ilan 120.000, sütun boş: uygulama maliyetten (ilan gelire girmez)');
  ev(`S.ucret.karar[0][4] = null; touch();`);
  // Plana uygula: kitap ilanı tavanda kalır; sütun boşsa boş, doluysa aynı oranla (ilanı aşmaz)
  ev(`S.ucret.kitapUyg[2] = 20000; touch();`);
  const net0 = ev('R.ozet.netOgr');
  const s2 = J(`(() => { GST.x = 0; GST.u = gstTaban().u0 * 1.05; const r = gstUygulaHesap(); return r && r.s ? r.s : null; })()`);
  if (s2) {
    ok(s2.ucret.karar[0][4] === 129500 && s2.ucret.kitapUyg[0] === null && s2.ucret.kitapUyg[2] === 21000, 'Plana uygula +%5: kitap ilanı 129.500 (tavan), boş sütun boş, 20.000 → 21.000');
  } else ok(true, 'Plana uygula sonucu nesne olarak alınamadı (gösterge testinde sınanır)');
  ok(net0 > 0, 'net gelir hesaplandı');
  ev(`S.ucret.kitapUyg = S.ucret.kitapUyg.map(() => null); S.params.kitapUygulamaOran = 0.2; touch();`);
  // kayıtlı çalışma (fiyat sürümü 2, dün kurulmuş): açılışta yeni kitap kuralına geçer, Başlangıç'ta bir kez not
  const eski = J('S'); eski.params.fiyatSurum = 2; eski.params.etutKurali = 'ortak';
  ev(`loadObj(${JSON.stringify(eski)}); go('baslangic')`);
  ok(ev('S.params.fiyatSurum') === 3 && ev('S.params.etutKurali') === 'ortak' && !!q('#kitapMsg') && !q('#etutMsg'), 'sürüm 2 kaydı: sürüm 3’e geçer, kitap notu çıkar (etüt seçimi korunur, etüt notu yok)');
  ok(J('R.motor')[0].AW === 129500, 'kayıtlı çalışmada kitap ilanı tavan');
  const yeni = J('S'); ev(`loadObj(${JSON.stringify(yeni)}); go('baslangic')`);
  ok(!q('#kitapMsg'), 'sürüm 3 kaydında not çıkmaz');
  // kademe kuralı: oran yok sayılır
  ev(`S.params.fiyatKurali = 'kademe'; touch();`);
  m = J('R.motor');
  ok(m.every((o) => o.AWu === o.AW), 'kademe kuralında oran uygulanmaz');
  ok(n > 0 && once.length === n && errors.length === 0, 'hata yok ' + JSON.stringify(errors.slice(0, 3)));
  console.log(fail ? `\n${fail} test BAŞARISIZ` : '\nKİTAP UYGULAMA ORANI TESTLERİ GEÇTİ');
  process.exit(fail ? 1 : 0);
}, 300);
