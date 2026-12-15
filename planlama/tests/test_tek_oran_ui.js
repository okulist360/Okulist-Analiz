// Fiyat politikası 2 – tek kâr oranı (karar 09.12.2026): fiyatlar kalemden bağımsız (Eğitim,
// Etüt, Yemek, Takviye Ders, Kırtasiye, vb.) tek kâr oranıyla dağıtılır; oran bütün okul için tektir, kalem
// oranları kalktı, diğer gelirlerin tamamı hedefe sayılır (kutu kalktı), kalem kârı Sonuç'ta bilgi. Tek paket kipinde; 'kademe' eskisi gibi.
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
const KAL = ['Eğitim', 'Takviye Ders', 'Yemek', 'Kitap-Kırtasiye'];
setTimeout(() => {
  ev(`ACT.sample(); S.params.fiyatKurali = 'paket'; buildAll(); touch();`);   // örnek veri 12.12.2026: Ücret Esaslı; bu test tek paketten başlar
  // kalem oranları farklı yazılsa da tek paket kipinde her kalemin hedef kârı = okul geneli oran (%20)
  ev(`S.params.hedefMarj = 0.2; S.params.yemekMarj = 0.9; S.params.kitapMarj = 0.7; S.params.digerMahsup = 0; S.params.digerGelir[0].adet = 100; S.params.digerGelir[0].fiyat = 1000; touch();`);
  const H = J('R.havuz');
  ok(KAL.every((k) => H[k].toplam.every((t, j) => yak(H[k].kar[j], t * 0.2))), 'her kalemin hedef kârı = toplam gider × %20 (yemek %90, kitap %70 yazılı olsa da)');
  // diğer gelirlerin tamamı hedefe sayılır (pay %0 yazılı olsa da)
  const dg = ev('R.derived.digerToplam');
  ok(yak(dg, 100000) && yak(H['Eğitim'].tot.mahsup, -dg, 1), `diğer gelirlerin tamamı (${Math.round(dg).toLocaleString('tr-TR')} TL) gerekli gelirden düşer`);
  // hedef VÖK = Σ toplam × %20 (diğer gelir payı 1 → ek terim yok)
  const top = KAL.reduce((a, k) => a + H[k].tot.toplam, 0);
  ok(yak(ev('R.ozet.hedefVok'), top * 0.2, 1), `hedef vergi öncesi kâr = toplam ${Math.round(top).toLocaleString('tr-TR')} × %20`);
  // grubun gerekli geliri: eğitim + yemek gerekli + (takviye gerekli − takviye geliri) + (kitap gerekli − kitap geliri) – fazla da sayılır
  const M = J('R.motor'), g = J('R.paket.g.IO');
  const net = (key, k) => M.filter((o) => o.kIdx === k).reduce((a, o) => a + o[key], 0);
  const ger = [1, 2].reduce((a, k) => a + H['Eğitim'].gerekli[k] + H['Yemek'].gerekli[k] + H['Takviye Ders'].gerekli[k] - net('BC', k) + H['Kitap-Kırtasiye'].gerekli[k] - net('BE', k), 0);
  ok(yak(g.gerekli, ger, 1), 'İlkokul + Ortaokul gerekli geliri: takviye / kitap fazlası da sayılır (kâr nereden gelirse gelsin)');
  ok(g.gelir >= g.gerekli - 1, 'otomatik paket hedefi karşılar');
  // Varsayımlar: yalnız okul geneli oran görünür
  ev(`go('varsayim')`);
  ok(q('#v-varsayim .kalem-marj').style.display === 'none' && q('#hedefMarjEt').textContent.indexOf('okul geneli') >= 0, 'Varsayımlar: kalem oranları ve diğer gelir payı gizli; “Hedef kâr oranı – okul geneli”');
  // Sonuç: kalem bazında kâr bilgi tablosu
  ev(`go('ozet')`);
  const kk = q('#kalemKar');
  ok(!!kk && kk.querySelectorAll('tbody tr').length === 6, 'Sonuç: “Kalem bazında kâr (bilgi)” – 4 kalem + diğer gelirler + toplam');
  const kar = J('R.kalemKar');
  ok(kar.every((x) => yak(x.kar, x.gelir - x.gider)), 'kalem kârı = gelir − gider');
  // eski kural (Excel başvurusu): kalem oranları geçerli
  ev(`S.params.fiyatKurali = 'kademe'; touch(); go('varsayim')`);
  const H2 = J('R.havuz');
  ok(H2['Yemek'].toplam.every((t, j) => yak(H2['Yemek'].kar[j], t * 0.9)) && yak(H2['Eğitim'].tot.mahsup, 0, 1), 'kademe kuralında eskisi gibi: yemek %90, diğer gelir payı %0');
  ok(q('#v-varsayim .kalem-marj').style.display === '', 'kademe kuralında kalem oranları görünür');
  ok(errors.length === 0, 'hata yok ' + JSON.stringify(errors.slice(0, 3)));
  console.log(fail ? `\n${fail} test BAŞARISIZ` : '\nTEK KÂR ORANI TESTLERİ GEÇTİ');
  process.exit(fail ? 1 : 0);
}, 300);
