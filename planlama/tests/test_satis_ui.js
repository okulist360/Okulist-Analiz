// Satış faturaları bağlantısı arayüz testleri (Satış Faturası, Bölüm 3–5):
//  A) eski kayıt: Diğer Gelirler tek tutar → adet 1 × fiyat, sonuç aynı
//  B) adet × birim fiyat, son gerçekleşen (faturadan) varsayılanları
//  C) Fatura verisi (JSON) yükleme: yalnız faturadan gelen alanlar değişir; 391 satırı KDV durumunu fatura ayına dağıtır
//  D) fatura programının ürettiği HTML (gömülü veri): bir kez uygulanır, düzeltme korunur
//  E) 391 yoksa hesaplanan KDV Eylül–Haziran eşit; yıl devri; bilgi paneli
const { JSDOM, VirtualConsole } = require('jsdom');
const fs = require('fs'), path = require('path');
const html = fs.readFileSync(path.join(__dirname, '..', 'web', 'Kayit_Ucreti_Planlama.html'), 'utf8');
let fail = 0; const ok = (c, m) => { if (!c) { fail++; console.log('  ✗', m); } else console.log('  ✓', m); };
const near = (a, b, t) => Math.abs(a - b) <= (t === undefined ? 0.005 : t);
const KEY = 'kucret_planlama_v1';

async function ac(src, depo) {
  const errors = [];
  const vc = new VirtualConsole(); vc.on('jsdomError', (e) => errors.push('jsdomError: ' + (e.detail || e.message || e))); vc.on('error', (e) => errors.push('console.error: ' + e));
  const dom = new JSDOM(src, { runScripts: 'dangerously', pretendToBeVisual: true, url: 'http://localhost/', virtualConsole: vc,
    beforeParse(win) { if (depo) win.localStorage.setItem(KEY, depo); } });
  const w = dom.window; w.confirm = () => true; w.alert = (m) => errors.push('alert: ' + m);
  w.URL.createObjectURL = () => 'blob:x'; w.URL.revokeObjectURL = () => {};
  await new Promise((r) => setTimeout(r, 250));
  return { w, errors, ev: (c) => w.eval(c), J: (c) => JSON.parse(w.eval(`JSON.stringify(${c})`)) };
}

const F = {
  tur: 'fatura-okuyucu/kayit-ucreti', surum: 1, kimlik: 'Deneme Koleji|2027|2026-11-17T15:00:00', olusturma: '2026-11-17T15:00:00', kurum: 'Deneme Koleji', butceYili: 2027,
  sahiplik: "Tüm hakları Dijital Eğitim'e aittir.",
  mizan: [{ kod: '740.03.001', ad: 'Elektrik', c: 1200000.5, d: 300000, e: 360000, da: 90000, ea: 100000 }, { kod: '255', ad: 'Demirbaş', c: 500000, d: 0, e: 120000, da: 0, ea: 60000 }],
  dagilim: [{ kod: '740.03', ad: 'Enerji', a: [9, 9, 9, 9, 9, 9, 8, 8, 8, 8, 8, 6], kdv: 20 }, { kod: '391', ad: 'Hesaplanan KDV (satış faturaları)', a: [31.5, 8.4, 8.4, 7.35, 7.35, 7.35, 7.35, 7.35, 7.35, 7.35, 3.15, 2.1], kdv: null }],
  digerGelir: [{ ad: 'Yaz okulu', adet: 19, fiyat: 34338.74, donem: 'Temmuz–Ağustos 2026' }, { ad: 'Kıyafet satışı', adet: 131, fiyat: 4161.76, donem: 'Eylül–Kasım 2026' }, { ad: 'Servis geliri', adet: 0, fiyat: 0, donem: '' }, { ad: 'Etkinlik geliri', adet: 10, fiyat: 500, donem: 'Eylül 2026' }],
  satis: { donem: 'Eylül 2026 – Ekim 2026', aylar: [{ ay: '2026-09', ogrenci: 198, egitim: 4868480, yemek: 0, kitap: 6309545.93, kirtasiye: 1022511.25, diger: 474000, yazOkulu: 0, kdv: 742145, toplam: 12674537 }, { ay: '2026-10', ogrenci: 197, egitim: 4838221, yemek: 0, kitap: 0, kirtasiye: 0, diger: 54000, yazOkulu: 0, kdv: 485614, toplam: 4892221 }],
    ogrenci: 197, ogrenciAy: '2026-10', aylikUcret: { ortalama: 24559, medyan: 25926, enSik: 25926, enYuksek: 35914, sifir: 0, adet: 197 }, yillikUcret: { ortalama: 245590, enYuksek: 359140 },
    kitapOgrBasi: 29347, kirtasiyeOgrBasi: 5414, yemekAyri: false, kalemler: [], notlar: [] },
};

(async () => {
  // ---- A) eski kayıt
  console.log('A) eski kayıt: Diğer Gelirler tek tutar');
  const t0 = await ac(html);
  const eski = t0.J('S'); eski.params.digerGelir = eski.params.digerGelir.map((d, i) => ({ ad: d.ad, tutar: i === 0 ? 250000 : (i === 3 ? 12345.5 : null) }));
  delete eski.fatura;
  const a = await ac(html, JSON.stringify(eski));
  ok(a.errors.length === 0, 'açılışta hata yok ' + JSON.stringify(a.errors.slice(0, 3)));
  const dg = a.J('S.params.digerGelir');
  ok(dg[0].adet === 1 && dg[0].fiyat === 250000 && dg[3].adet === 1 && dg[3].fiyat === 12345.5 && dg[1].adet === null && dg[1].fiyat === null && dg.every((d) => !('tutar' in d)), 'tutar → adet 1 × birim fiyat (boşlar boş): ' + JSON.stringify(dg.map((d) => [d.adet, d.fiyat])));
  ok(near(a.ev('R.derived.digerToplam'), 262345.5), 'toplam diğer gelir aynı (262.345,5): ' + a.ev('R.derived.digerToplam'));
  ok(a.ev('S.fatura') === null && a.ev('S.params.faturaYemekDahil') === 0, 'S.fatura = null, yemek dahil ayarı 0');

  // ---- B) adet × fiyat ve son gerçekleşen
  console.log('B) adet × birim fiyat, son gerçekleşen varsayılanları');
  const b = await ac(html);
  b.ev(`go('varsayim')`);
  const enf = b.ev('E.N(S.params.enflasyon)');
  b.ev(`S.params.digerGelir[0].gAdet = 19; S.params.digerGelir[0].gFiyat = 34338.74; S.params.digerGelir[1].adet = 150; S.params.digerGelir[1].gAdet = 131; S.params.digerGelir[1].gFiyat = 4161.76; S.params.digerGelir[1].fiyat = 5000; S.params.digerGelir[2].adet = 0; S.params.digerGelir[2].gAdet = 40; S.params.digerGelir[2].gFiyat = 1000; touch();`);
  const d = b.J('R.derived.digerGelir');
  const f0 = Math.round(34338.74 * (1 + enf));
  ok(d[0].adet === 19 && d[0].fiyat === f0 && near(d[0].tutar, 19 * f0), `adet/fiyat boş → son gerçekleşen (19 × ${f0})`);
  ok(d[1].adet === 150 && d[1].fiyat === 5000 && d[1].tutar === 750000, 'elle adet ve fiyat son gerçekleşenin önüne geçer (150 × 5.000)');
  ok(d[2].adet === 0 && d[2].tutar === 0, 'adet 0 yazılırsa 0 (son gerçekleşen kullanılmaz)');
  ok(near(b.ev('R.derived.digerToplam'), 19 * f0 + 750000), 'toplam = satırlar toplamı');
  ok(near(b.ev('R.ozet.diger'), b.ev('R.derived.digerToplam')), 'Özet diğer gelir = tablo toplamı');
  const ph = b.ev(`$('[data-path="params.digerGelir.0.adet"]').placeholder`);
  ok(ph === '19', 'boş adet hücresinde kullanılan değer ipucu olarak görünür: ' + ph);
  b.ev(`(function(){ const el = $('[data-path="params.digerGelir.4.fiyat"]'); el.value = '1.500,25'; el.dispatchEvent(new window.Event('input', { bubbles: true })); })()`);
  ok(b.ev('S.params.digerGelir[4].fiyat') === 1500.25, 'hücreye yazılan fiyat kaydedildi');

  // ---- C) Fatura verisi yükleme
  console.log('C) Fatura verisi (JSON) yükleme');
  const c = await ac(html);
  c.ev(`ACT.sample(); S.meta.okul = 'Test Okulu';`);
  const once = c.J('{ ogr: S.ogr, personel: S.personel, ilan: S.ucret.ilan, ig: S.ig.map((r) => [r.karar, r.enf]), dg: S.params.digerGelir.map((x) => [x.adet, x.fiyat]), okul: S.meta.okul }');
  c.ev(`S.params.digerGelir[1].adet = 140; S.params.digerGelir[1].fiyat = 4500;`);
  c.ev(`faturaDosyasi(${JSON.stringify(F)})`);
  const S = c.J('S');
  ok(c.errors.length === 0, 'yüklemede hata yok ' + JSON.stringify(c.errors.slice(0, 3)));
  ok(S.mizan.length === 500 && S.mizan[0].kod === '740.03.001' && S.mizan[0].c === 1200000.5 && S.mizan[1].kod === '255' && S.mizan[2].kod === null, 'Mizan fatura satırlarıyla değişti (500 satıra tamamlandı)');
  ok(S.dagilim.length === 500 && S.dagilim[1].kod === '391' && S.dagilim[1].a[0] === 31.5 && S.dagilim[1].kdv === null, 'Aylık Dağılım değişti (391 dahil)');
  ok(S.params.digerGelir[0].gAdet === 19 && S.params.digerGelir[0].gFiyat === 34338.74 && S.params.digerGelir[0].gDonem === 'Temmuz–Ağustos 2026', 'yaz okulu son gerçekleşen yazıldı');
  ok(S.params.digerGelir[1].gAdet === 131 && S.params.digerGelir[1].adet === 140 && S.params.digerGelir[1].fiyat === 4500, 'kıyafet: son gerçekleşen yazıldı, kurumun adet / fiyatı korundu');
  ok(S.params.digerGelir[2].gAdet === null && S.params.digerGelir[2].gFiyat === null, 'veri olmayan servis boş kaldı');
  ok(JSON.stringify(S.ogr) === JSON.stringify(once.ogr) && JSON.stringify(S.personel) === JSON.stringify(once.personel) && JSON.stringify(S.ucret.ilan) === JSON.stringify(once.ilan) && JSON.stringify(S.ig.map((r) => [r.karar, r.enf])) === JSON.stringify(once.ig), 'öğrenci, personel, ilan ücretleri, gider kararları değişmedi');
  ok(S.meta.okul === once.okul, 'okul adı dolu olduğu için değişmedi');
  ok(S.fatura && S.fatura.kimlik === F.kimlik && S.fatura.satis.ogrenci === 197 && S.fatura.kurum === 'Deneme Koleji', 'S.fatura saklandı');
  const msg = c.ev(`$('#faturaMsg') ? $('#faturaMsg').textContent : ''`);
  ok(/Okulist Analiz verisi yüklendi/.test(msg) && /Etkinlik geliri/.test(msg) && /Elle girilen veriler değişmedi/.test(msg), 'Başlangıç’ta bilgi mesajı (eşleşmeyen gelir adı dahil): ' + msg.slice(0, 120));
  
  const n = c.J('{ pay: R.nakit.kdvPay, kdv: R.nakit.satir.kdvSatis, top: R.nakit.toplam.kdvSatis, sinif: R.nakit.sinif.reduce((s, x) => s + x.kdv, 0), es: R.nakit.dagilimEslesmeyen, k391: R.nakit.kdv391 }');
  ok(n.k391 === 2 && near(n.pay[0], 0.30, 1e-12) && near(n.pay[11], 0.02, 1e-12), '391 payları kullanıldı (Eylül %30, Ağustos %2)');
  ok(near(n.top, n.sinif, 0.01) && near(n.kdv[0], n.sinif * 0.30, 0.01), 'hesaplanan KDV toplamı = yıllık satış KDV’si; Eylül = %30');
  ok(n.es === 0, '391 satırı “eşleşmeyen” sayılmadı');
  c.ev(`go('dagilim')`);
  ok(c.ev(`$('[data-ade="1"]').textContent`) === 'Satış KDV’si', 'Aylık Dağılım ekranında 391 “Satış KDV’si” olarak işaretli');
  c.ev(`go('ucret')`);
  const kart = c.ev(`$('#v-ucret .fatura-bilgi').textContent`);
  ok(/Gerçekleşen ortalama indirim oranı/.test(kart) && /Deneme Koleji/.test(kart), 'Ücret Hesabı’nda faturadan gelen bilgi kartı');
  const kdvE = c.ev('E.N(S.params.kdv)'), ilan1 = c.J(`(function(){ const ag = R.og.map((o) => o.R), t = ag.reduce((a, x) => a + x, 0); const ort = (j) => { let s = 0, w = 0; S.ucret.ilan.forEach((r, i) => { const v = E.N(r[j]); if (v > 0) { const k = t > 0 ? ag[i] : 1; s += v * k; w += k; } }); return w ? s / w : 0; }; return [ort(0) + ort(1), ort(0) + ort(1) + ort(3)]; })()`);
  const beklenen = (1 - 245590 * (1 + kdvE) / ilan1[0]) * 100;
  ok(kart.indexOf(beklenen.toLocaleString('tr-TR', { minimumFractionDigits: 1, maximumFractionDigits: 1 }) + '%') >= 0, 'indirim oranı = 1 − fiili ÷ ilan (eğitim + etüt): %' + beklenen.toFixed(1));
  c.ev(`(function(){ const el = $('#v-ucret [data-path="params.faturaYemekDahil"]'); el.value = '1'; el.dispatchEvent(new window.Event('change', { bubbles: true })); })()`);
  const kart2 = c.ev(`$('#v-ucret .fatura-bilgi').textContent`), b2 = (1 - 245590 * (1 + kdvE) / ilan1[1]) * 100;
  ok(c.ev('S.params.faturaYemekDahil') === 1 && kart2.indexOf(b2.toLocaleString('tr-TR', { minimumFractionDigits: 1, maximumFractionDigits: 1 }) + '%') >= 0 && /\+ yemek/.test(kart2), 'yemek dahil → ilan eğitim + etüt + yemek: %' + b2.toFixed(1));
  c.ev(`go('ogrenci')`);
  ok(/197 öğrenci/.test(c.ev(`$('#v-ogrenci .fatura-bilgi').textContent`)), 'Öğrenci ekranında son ay öğrenci sayısı (197)');
  const sonuc1 = c.ev('R.ozet.vok');
  ok(c.ev(`(S.params.faturaYemekDahil = 0, recalc(), R.ozet.vok)`) === sonuc1, 'bilgi paneli ayarı hesabı etkilemez');
  // yıl devri
  const yd = c.J('yearRollover(S, R)');
  ok(yd.fatura === null && yd.params.digerGelir.every((x) => x.adet === null && x.fiyat === null && x.gAdet === null && x.gFiyat === null) && yd.params.digerGelir[0].ad === 'Yaz okulu', 'Yıl devri: diğer gelir değerleri ve fatura bilgisi temizlenir, adlar kalır');
  // yanlış dosya
  let hata = ''; try { c.ev(`faturaUygula({ tur: 'baska' })`); } catch (e) { hata = String(e.message || e); }
  ok(/Okulist Analiz/.test(hata), 'başka bir JSON reddedilir');

  // ---- D) gömülü veri
  console.log('D) Fatura Okuyucu’nun ürettiği HTML (gömülü veri)');
  ok(html.split('<!--FATURA_VERISI-->').length === 2, 'şablonda tek yer tutucu var');
  const gom = html.replace('<!--FATURA_VERISI-->', '<script id="fatura-verisi" type="application/json">' + JSON.stringify(F).replace(/<\//g, '<\\/') + '</script>');
  const g1 = await ac(gom);
  ok(g1.errors.length === 0, 'açılışta hata yok ' + JSON.stringify(g1.errors.slice(0, 3)));
  ok(g1.ev('S.fatura && S.fatura.kimlik') === F.kimlik && g1.ev('S.mizan[0].kod') === '740.03.001' && g1.ev('S.meta.okul') === 'Deneme Koleji', 'boş tarayıcıda veri uygulandı; okul adı kurum adından');
  ok(g1.ev(`R.ig.rows.find((r) => r.kod === '740.03').C`) === 1200000.5 && g1.ev(`R.ig.rows.find((r) => r.kod === '255').E`) === 120000, 'mizan İşletme Giderleri’ne geçti (740.03 c = 1.200.000,5; 255 e = 120.000)');
  ok(/Okulist Analiz verisi yüklendi/.test(g1.ev(`$('#faturaMsg') ? $('#faturaMsg').textContent : ''`)), 'açılışta bilgi mesajı');
  g1.ev(`S.mizan[0].c = 999; S.params.digerGelir[0].gAdet = 25;`);
  const kayit = g1.J('S');
  const g2 = await ac(gom, JSON.stringify(kayit));
  ok(g2.ev('S.mizan[0].c') === 999 && g2.ev('S.params.digerGelir[0].gAdet') === 25 && !g2.ev(`$('#faturaMsg')`), 'aynı veriyle yeniden açılınca tekrar uygulanmaz (düzeltmeler korunur)');
  const F2 = Object.assign({}, F, { kimlik: F.kimlik + '-yeni', butceYili: 2028 });
  const g3 = await ac(html.replace('<!--FATURA_VERISI-->', '<script id="fatura-verisi" type="application/json">' + JSON.stringify(F2) + '</script>'), JSON.stringify(kayit));
  // 14.12.2026 (karar: mizandaki elle değişiklik korunur): yeni veride elle düzeltilen mizan hücresi kalır, program değeri (orj) yenilenir
  ok(g3.ev('S.fatura.kimlik') === F2.kimlik && g3.ev('S.mizan[0].c') === 999 && g3.ev('S.mizan[0].orj.c') === 1200000.5, 'yeni veri (farklı kimlik) uygulanır; mizandaki elle düzeltme korunur');
  ok(/2028 bütçe yılı için hazırlanmış/.test(g3.ev(`$('#faturaMsg').textContent`)) && g3.ev(`$('#faturaMsg').className`).indexOf(' e') >= 0, 'bütçe yılı farklıysa uyarı');

  // ---- E) 391 yoksa Eylül–Haziran eşit
  console.log('E) hesaplanan KDV: 391 yoksa Eylül–Haziran eşit');
  const e = await ac(html);
  e.ev(`ACT.sample()`);
  const ne = e.J('{ pay: R.nakit.kdvPay, kdv: R.nakit.satir.kdvSatis, sinif: R.nakit.sinif.reduce((s, x) => s + x.kdv, 0), tah: R.nakit.toplam.satisKdv }');
  ok(ne.pay.slice(0, 10).every((x) => x === 0.1) && ne.pay[10] === 0 && ne.pay[11] === 0, 'paylar: Eylül–Haziran %10, Temmuz–Ağustos 0');
  ok(ne.sinif > 0 && near(ne.kdv[3], ne.sinif / 10, 0.01) && ne.kdv[10] === 0, 'Aralık = yıllık KDV ÷ 10, Temmuz 0');
  ok(ne.tah > 0 && Math.abs(ne.tah - ne.sinif) > 1, 'tahsil edilen KDV (nakit girişi) ayrı satırda, tahsilat takvimine göre kalır');
  const sab = html.indexOf("Tüm hakları Dijital Eğitim'e aittir.") >= 0 || html.indexOf('Tüm hakları Dijital Eğitim&#x27;e aittir.') >= 0;
  ok(sab, 'sahiplik ibaresi sayfada');

  console.log(fail ? `\n✗ ${fail} test BAŞARISIZ` : '\nSatış faturası arayüz testleri GEÇTİ');
  process.exit(fail ? 1 : 0);
})();
