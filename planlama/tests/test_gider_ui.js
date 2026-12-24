// Gider tahmini tek rakam: fatura programı "gider" bölümü (veri sözleşmesi 2)
//  A) bu yıl tahmini = gerçekleşen + geçen dönemin kalan ayları × (1 + büyüme); büyüme yoksa genel enflasyon; yeni kalem yıla oranlanır
//  B) ayrıntılı girişte elle yazılan satır eski yöntemle hesaplanır; gider bölümü olmayan (sürüm 1) veri eski yolu kullanır
//  C) tek sütunlu görünüm, ayrıntılı giriş düğmesi, büyümenin dayanağı, enflasyon önerisi
const { JSDOM, VirtualConsole } = require('jsdom');
const fs = require('fs'), path = require('path');
const html = fs.readFileSync(path.join(__dirname, '..', 'web', 'Kayit_Ucreti_Planlama.html'), 'utf8');
let fail = 0; const ok = (c, m) => { if (!c) { fail++; console.log('  ✗', m); } else console.log('  ✓', m); };
const near = (a, b, t) => Math.abs(a - b) <= (t === undefined ? 0.5 : t);

async function ac() {
  const errors = [];
  const vc = new VirtualConsole(); vc.on('jsdomError', (e) => errors.push('jsdomError: ' + (e.detail || e.message || e))); vc.on('error', (e) => errors.push('console.error: ' + e));
  const dom = new JSDOM(html, { runScripts: 'dangerously', pretendToBeVisual: true, url: 'http://localhost/', virtualConsole: vc });
  const w = dom.window; w.confirm = () => true; w.alert = (m) => errors.push('alert: ' + m);
  w.URL.createObjectURL = () => 'blob:x'; w.URL.revokeObjectURL = () => {};
  await new Promise((r) => setTimeout(r, 250));
  // bu dosya eski yöntemi (kalem büyümesi, B yöntemi) sınar; enflasyon + öğrenci endeksi (17.12.2026) test_gider_endeks.js'te
  w.eval(`DEFAULTS.params.giderYontem = 'eski'; SAMPLE.params.giderYontem = 'eski'; S.params.giderYontem = 'eski'; touch();`);
  return { w, errors, ev: (c) => w.eval(c), J: (c) => JSON.parse(w.eval(`JSON.stringify(${c})`)) };
}

const GIDER = {
  calismaYili: 2026, kesim: '2026-10', gercekAy: 2, gercekDonem: 'Eylül–Ekim 2026', tahminDonem: 'Kasım 2026 – Ağustos 2027',
  kurumBuyume: 0.228585, kurumKalemSayisi: 9, buyumeDonemi: 'Kasım 2025 – Ekim 2026, önceki 12 aya göre',
  kalemler: [
    { kod: '740.03', ad: 'İaşe ve yemek giderleri', gecenDonem: 5338194.33, gecenAyni: 990117.64, gercek: 1237874.24, gecenKalan: 4348076.69, buyume: 0.244473, kalemBuyume: 0.244473, buyumeKaynak: 'kalem', beklenen: 6648939.19, satir: 280 },
    { kod: '740.08', ad: 'Bakım ve onarım', gecenDonem: 2645756.03, gecenAyni: 2133010.36, gercek: 28611.21, gecenKalan: 512745.67, buyume: 0.228585, kalemBuyume: -0.790567, buyumeKaynak: 'olagandisi', beklenen: 658562.68, satir: 25 },
    { kod: '740.06', ad: 'Elektrik, su, doğalgaz', gecenDonem: 891229.82, gecenAyni: 59297.70, gercek: 75767.73, gecenKalan: 831932.12, buyume: null, kalemBuyume: null, buyumeKaynak: 'yok', beklenen: 907699.85, satir: 36, eylulAralikPay: 0.25 },
    { kod: '760.03', ad: 'Dijital pazarlama ve web', gecenDonem: 0, gecenAyni: 0, gercek: 40000, gecenKalan: 0, buyume: null, kalemBuyume: null, buyumeKaynak: 'yeni', beklenen: 240000, satir: 3 },
    { kod: '740.11', ad: 'Etkinlik, gezi ve yarışma giderleri', gecenDonem: 0, gecenAyni: 0, gercek: 120000, gecenKalan: 0, buyume: null, kalemBuyume: null, buyumeKaynak: 'tek_seferlik', beklenen: 120000, satir: 1 },
  ],
};
const F = {
  tur: 'fatura-okuyucu/kayit-ucreti', surum: 2, kimlik: 'Deneme Koleji|2027|2026-11-18T10:00:00', olusturma: '2026-11-18T10:00:00', kurum: 'Deneme Koleji', butceYili: 2027,
  mizan: [{ kod: '740.03.001', ad: 'Yemek', c: 5338194.33, d: 990117.64, e: 1237874.24, da: 0, ea: 0 }, { kod: '740.06.001', ad: 'Enerji', c: 891229.82, d: 59297.70, e: 75767.73, da: 20000, ea: 25000 }],
  gider: GIDER, dagilim: [], digerGelir: [], satis: null,
};

(async () => {
  console.log('A) tek rakamlı gider tahmini');
  const a = await ac();
  a.ev(`faturaDosyasi(${JSON.stringify(F)}); go('ig');`);
  ok(a.errors.length === 0, 'yüklemede hata yok ' + JSON.stringify(a.errors.slice(0, 3)));
  const idx = (kod) => a.ev(`S.ig.findIndex((r) => r.tip === 'veri' && String(r.kod) === '${kod}')`);
  const row = (kod) => a.J(`R.ig.rows[${idx(kod)}]`);
  const enf = a.ev('E.N(S.params.enflasyon)');
  const y = row('740.03');
  ok(y.kaynak === 'fatura' && y.G === Math.round(1237874.24 + 4348076.69 * 1.244473) && near(y.F, 0.244473, 1e-9), `kalem büyümesi: 1.237.874 + 4.348.077 × 1,244473 = ${y.G}`);
  const enf2 = a.ev('E.N(S.params.enflasyon2)');
  ok(enf2 === 0.4 && y.H === Math.round(y.G * (1 + (4 / 12) * enf + (8 / 12) * enf2)),
     'B yöntemi: bütçe yılı = bu yıl tahmini × (Eylül–Aralık 4/12 × 1,27 + Ocak–Ağustos 8/12 × 1,40) – aylık dağılım bilinmiyorsa eşit');
  // enflasyon varsayılanı %27 (karar 12.12.2026; 09.12'de %29,5): büyümesi olmayan kalemin tahmini de genel enflasyonla → G 1.132.322
  const GG = 1132322;
  ok(row('740.06').G === GG && row('740.06').H === Math.round(GG * (0.25 * 1.27 + 0.75 * 1.4)),
     'B yöntemi, aylık dağılımla (elle hesap): elektrik-su-doğalgaz Eylül–Aralık payı %25 → ' + GG + ' × (0,25 × 1,27 + 0,75 × 1,40): ' + row('740.06').H);
  a.ev(`S.ig[${idx('740.06')}].enf = 0.5; touch();`);
  ok(row('740.06').H === Math.round(GG * 1.5), 'kaleme özel oran girilirse bütün yıla yalnız o uygulanır');
  a.ev(`S.ig[${idx('740.06')}].enf = null; touch();`);
  const t = row('740.08');
  ok(t.G === Math.round(28611.21 + 512745.67 * 1.228585) && t.buyumeKaynak === 'olagandisi', 'olağan dışı kalemde kurum geneli büyüme: ' + t.G);
  const e = row('740.06');
  ok(e.G === Math.round(75767.73 + 831932.12 * (1 + enf)) && near(e.F, enf, 1e-12), 'büyüme ölçülemezse genel enflasyon: ' + e.G);
  const n = row('760.03');
  ok(n.G === 240000, 'yeni kalem: 40.000 × 12 ÷ 2 ay = 240.000');
  const ts = row('740.11');
  ok(ts.kaynak === 'fatura' && ts.G === 120000 && ts.buyumeKaynak === 'tek_seferlik',
     'karar 28.11: yalnız bir ayda görülen yeni kalem yıla oranlanmaz – 120.000 (önce 120.000 × 12 ÷ 2 = 720.000): ' + ts.G);
  ok(a.ev(`R.ig.rows[${idx('740.06')}].C`) === 891229.82, 'geçen dönem tutarı gider bölümünden (mizandaki Ağustos sütunları kullanılmaz)');
  const s0 = row('770.03');
  ok(s0.kaynak !== 'fatura', 'gider bölümünde olmayan kod faturadan tahmin almaz (' + s0.kaynak + ')');

  console.log('B) ayrıntılı giriş ve eski veri');
  a.ev(`S.ig[${idx('740.03')}].c = 6000000; S.ig[${idx('740.03')}].d = 1000000; S.ig[${idx('740.03')}].e = 1200000; touch();`);
  const y2 = row('740.03');
  ok(y2.kaynak === 'elle' && y2.G === Math.round(1200000 + 5000000 * (1 + y2.F)) && near(y2.F, 1200000 / 1000000 - 1, 1e-9), 'elle yazılan satır eski yöntemle (Eylül–Kasım büyümesi): ' + y2.G);
  a.ev(`S.ig[${idx('740.03')}].c = null; S.ig[${idx('740.03')}].d = null; S.ig[${idx('740.03')}].e = null; touch();`);
  ok(row('740.03').kaynak === 'fatura', 'elle değerler silinince faturadan tahmine döner');
  const b = await ac();
  const F1 = Object.assign({}, F, { surum: 1 }); delete F1.gider;
  b.ev(`faturaDosyasi(${JSON.stringify(F1)});`);
  const bi = b.ev(`S.ig.findIndex((r) => r.tip === 'veri' && String(r.kod) === '740.06')`);
  const be = b.J(`R.ig.rows[${bi}]`);
  ok(b.errors.length === 0 && be.kaynak === 'mizan' && near(be.F, (75767.73 + 25000) / (59297.70 + 20000) - 1, 1e-9), 'gider bölümü yoksa (sürüm 1) mizanla eski yöntem');
  ok(b.ev(`$('#tblig thead th').parentElement.children.length`) === 16 && !b.ev(`!!$('[data-act="ig-ayrinti"]')`), 'gider bölümü yoksa beş sütunlu tablo, ayrıntı düğmesi yok');

  console.log('C) görünüm');
  ok(a.ev(`$('#tblig thead tr').children.length`) === 15, 'tek sütunlu görünümde 15 sütun (beş giriş sütunu yok)');
  ok(a.ev(`$$('#tblig [data-path$=".c"], #tblig [data-path$=".ea"]').length`) === 0, 'tek sütunlu görünümde geçen yıl / Ağustos giriş hücresi yok');
  const dy = a.ev(`$('td[data-bk="${idx('740.08')}"]').textContent`);
  ok(dy.indexOf('Kurum geneli') === 0 && dy.indexOf('−%79,1') > 0, 'büyümenin dayanağı yazılı: ' + dy);
  const dts = a.ev(`$('td[data-bk="${idx('740.11')}"]').textContent`);
  ok(dts.indexOf('tek seferlik olabilir') >= 0, 'tek seferlik olabilecek kalemin notu dayanak sütununda: ' + dts);
  ok(a.ev(`$('#v-ig').textContent`).indexOf('Eylül–Ekim 2026') >= 0, 'gerçekleşen dönem başlıkta');
  a.ev(`ACT['ig-ayrinti']()`);
  ok(a.ev(`$('#tblig thead tr').children.length`) === 16 && a.ev('S.ui.igAyrinti') === true, 'ayrıntılı giriş düğmesi beş sütunlu tabloyu açar');
  a.ev(`ACT['ig-ayrinti']()`);
  ok(a.ev(`$('#tblig thead tr').children.length`) === 15, 'tekrar basınca tek sütuna döner');
  a.ev(`go('varsayim')`);
  ok(a.ev(`$('#v-varsayim').textContent`).indexOf('%22,9') >= 0, 'Varsayımlar’da enflasyon önerisi görünür (%22,9)');
  a.ev(`ACT['enf-oneri']()`);
  ok(a.ev('S.params.enflasyon') === 0.2286, 'öneriyi uygula genel enflasyonu %22,86 yapar');
  ok(row('740.03').H === Math.round(row('740.03').G * (1 + (4 / 12) * 0.2286 + (8 / 12) * 0.4)), 'yeni enflasyon bütçe yılının Eylül–Aralık payına yansır');
  ok(a.errors.length === 0, 'işlemlerde hata yok ' + JSON.stringify(a.errors.slice(0, 3)));
  const c = await ac();
  // örnek veriden sonra aktarım (kullanıcı hata bildirimi 17.12.2026): örnek verinin tutarları satırı elle yapmaz; kurumun kendi yazdığı tutar korunur
  c.ev(`ACT.sample(); S.ig.find((r) => r.tip === 'veri' && String(r.kod) === '740.03').c = 123456; touch(); faturaDosyasi(${JSON.stringify(F)}); go('ig');`);
  const ci = c.ev(`S.ig.findIndex((r) => r.tip === 'veri' && String(r.kod) === '740.03')`);
  ok(c.ev(`R.ig.rows[${ci}].kaynak`) === 'elle' && c.ev(`$('td[data-bk="${ci}"]').textContent`) === 'Ayrıntılı girişte elle yazıldı', 'önceden elle girilmiş satır korunur ve tabloda belirtilir');
  const cj = c.ev(`S.ig.findIndex((r) => r.tip === 'veri' && String(r.kod) === '740.08')`);
  ok(c.ev(`R.ig.rows[${cj}].kaynak`) === 'fatura' && c.ev(`S.mizan.filter((m) => !m.orj && !E.blank(m.c)).length`) === 0 && !c.ev('S.ui.ornekVeri'),
     'örnek verinin tutarları (mizan satırları) aktarımda kalkar, satır faturadan gelir, örnek veri şeridi kalkar');

  console.log('D) yaz okulu: son yazdan bütçe yılının yazına kadar geçen yıl kadar enflasyon');
  const d = await ac();
  const FY = Object.assign({}, F, { digerGelir: [{ ad: 'Yaz okulu', adet: 19, fiyat: 34338.74, donem: 'Temmuz–Ağustos 2026', yilFarki: 2 }, { ad: 'Kıyafet satışı', adet: 131, fiyat: 4161.76, donem: 'Eylül–Ekim 2026', yilFarki: 1 }] });
  d.ev(`faturaDosyasi(${JSON.stringify(FY)})`);
  const de = d.ev('E.N(S.params.enflasyon)'), de2 = d.ev('E.N(S.params.enflasyon2)'), dd = d.J('R.derived.digerGelir');
  ok(de === 0.27 && de2 === 0.4 && d.ev('S.params.asgOcak1') === 36521.1 && d.ev('S.params.asgOcak2') === 53000,
     'yeni çalışmanın tahminleri (12.12.2026): enflasyon %27 / sonraki yıl %40, asgari ücret 28.075,5 / 36.521,10 / 53.000');
  ok(d.ev('S.params.digerGelir[0].gYilFarki') === 2 && dd[0].fiyat === Math.round(34338.74 * (1 + de) * (1 + de2)),
     `yaz okulu fiyatı 2 yıl: bütçe yılı %27 × sonraki yıl %40: ${dd[0].fiyat}`);
  d.ev('S.params.enflasyon2 = null; touch();');
  ok(d.J('R.derived.digerGelir')[0].fiyat === Math.round(34338.74 * Math.pow(1 + de, 2)), 'sonraki yıl tahmini boşsa iki yıl da genel enflasyon');
  const yd2 = d.J('(function(){ S.params.enflasyon2 = 0.4; const n = yearRollover(S, R); return [n.params.enflasyon, n.params.enflasyon2, n.params.asgOcak0, n.params.asgOcak1]; })()');
  ok(yd2[0] === 0.4 && yd2[1] === null && yd2[2] === 36521.1 && yd2[3] === 53000,
     'yıl devri: sonraki yılın enflasyonu (%40) bütçe yılının enflasyonu olur, sonraki yıl kutusu boşalır; asgari ücretler bir yıl kayar: ' + JSON.stringify(yd2));
  d.ev('touch();');
  ok(dd[1].fiyat === Math.round(4161.76 * (1 + de)), 'kıyafet 1 yıl enflasyonla');
  d.ev('S.params.digerGelir[0].gYilFarki = null; touch();');
  ok(d.J('R.derived.digerGelir')[0].fiyat === Math.round(34338.74 * (1 + de)), 'yıl farkı yoksa (eski veri) 1 yıl');
  ok(d.errors.length === 0, 'hata yok');

  console.log('E) ÜFE / TÜFE önerisi (BTSO, on iki aylık ortalamalar)');
  const u = await ac();
  u.ev(`faturaDosyasi(${JSON.stringify(Object.assign({}, F, { ufeTufe: { ay: '2026-10', ad: 'Ekim 2026', ufe: 27.83, tufe: 31.23, ortalama: 29.53, kaynak: 'BTSO', alindi: '2026-11-26T19:00' } }))}); go('varsayim');`);
  const vt0 = u.ev(`$('#v-varsayim').textContent`);
  ok(u.ev('S.params.tefeTufe') === 0.295 && vt0.indexOf('Ekim 2026') >= 0 && vt0.indexOf('%29,53') >= 0, 'varsayılan %29,5; son açıklanan ay ve ortalama (%29,53) öneri olarak görünür');
  u.ev(`ACT['ufe-uygula']()`);
  ok(u.ev('S.params.tefeTufe') === 0.2953 && u.ev(`$('#v-varsayim').textContent`).indexOf('uygulandı') >= 0, 'düğmeyle MEB artış dayanağı %29,53 olur');
  u.ev(`faturaDosyasi(${JSON.stringify(Object.assign({}, F, { ufeTufe: { ay: 'x', ufe: 'a' } }))})`);
  ok(u.ev('S.fatura.ufeTufe') === null, 'bozuk ÜFE / TÜFE verisi kabul edilmez');
  ok(u.errors.length === 0, 'hata yok');

  console.log('F) geçen dönemin eksik ayları (V.1.1.7, R-8)');
  const g8 = await ac(), METIN = 'Geçen dönemin 7 ayı eksik (Eylül 2025 – Mart 2026); tutar eldeki 5 ayın ortalamasıyla tamamlandı';
  g8.ev(`faturaDosyasi(${JSON.stringify(Object.assign({}, F, { gider: Object.assign({}, GIDER, { gecenEksik: { ay: 7, eldeki: 5, metin: METIN } }) }))}); go('ig');`);
  const k8 = g8.ev(`$('#eksikGecmis')`);
  ok(k8 && k8.textContent.indexOf(METIN) === 0 && k8.className === 'msg w', 'İşletme giderleri ekranında uyarı görünür');
  g8.ev(`faturaDosyasi(${JSON.stringify(F)}); go('ig');`);
  ok(!g8.ev(`$('#eksikGecmis')`), 'geçmişi tam olan veride uyarı yok');
  ok(g8.errors.length === 0, 'hata yok ' + JSON.stringify(g8.errors.slice(0, 2)));

  console.log(fail ? `\n${fail} test BAŞARISIZ` : '\nGİDER TAHMİNİ ARAYÜZ TESTLERİ GEÇTİ');
  process.exit(fail ? 1 : 0);
})();
