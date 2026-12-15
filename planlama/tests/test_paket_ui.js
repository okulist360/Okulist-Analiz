// Fiyat politikası – tek paket fiyat. Elle hesaplanmış örnekler ve değişmezlikler.
//  A) tavanlar bağlayıcı: ara sınıfta eğitim ve etüt tavandan, 1. ve 5. sınıfta etüt ortak tutara tamamlar → yemek her sınıfta aynı
//  B) giriş sınıfının eğitim tavanı ortak tutarı aşarsa: eğitim yükselir, yemek düşer (yemek tabanının altına inmez)
//  C) otomatik paket = maliyet + kârı karşılayan en düşük tutar; ortaokul ayrı grup; Karar önce gelir
//  D) varsayılanlar: kayıtlı çalışma önceki yöntemde, yeni çalışma tek paket; önceki yönteme dönünce sonuçlar aynı
//  E) ekran: fiyat politikası tablosu
const { JSDOM, VirtualConsole } = require('jsdom');
const fs = require('fs'), path = require('path');
const html = fs.readFileSync(path.join(__dirname, '..', 'web', 'Kayit_Ucreti_Planlama.html'), 'utf8');
let fail = 0; const ok = (c, m) => { if (!c) { fail++; console.log('  ✗', m); } else console.log('  ✓', m); };
const KEY = 'kucret_planlama_v1';

async function ac(depo) {
  const errors = [];
  const vc = new VirtualConsole(); vc.on('jsdomError', (e) => errors.push('jsdomError: ' + (e.detail || e.message || e))); vc.on('error', (e) => errors.push('console.error: ' + e));
  const dom = new JSDOM(html, { runScripts: 'dangerously', pretendToBeVisual: true, url: 'http://localhost/', virtualConsole: vc,
    beforeParse(win) { if (depo) win.localStorage.setItem(KEY, depo); } });
  const w = dom.window; w.confirm = () => true; w.alert = (m) => errors.push('alert: ' + m);
  w.URL.createObjectURL = () => 'blob:x'; w.URL.revokeObjectURL = () => {};
  await new Promise((r) => setTimeout(r, 250));
  return { w, errors, ev: (c) => w.eval(c), J: (c) => JSON.parse(w.eval(`JSON.stringify(${c})`)) };
}
const rd = (x) => Math.floor(Number(x.toPrecision(15)));

(async () => {
  const t = await ac();
  ok(t.ev('S.params.etutKurali') === 'tavan' && t.ev('S.params.ortaokulAyri') === 0 && t.ev('S.params.ekUcret') === 186 && t.ev('S.params.takUcret') === 650, 'açılış (yeni çalışma): Tek paket, Ortaokul aynı, etüt “her sınıfta kendi MEB tavanından” (fiyat politikası 2, 09.12.2026); ek ders 186 TL, takviye 650 TL (09.12.2026) (07.12.2026)');
  t.ev(`ACT.sample();`);
  ok(t.ev('S.params.fiyatKurali') === 'mebbis' && t.ev('S.params.ortaokulAyri') === 0 && t.ev('S.params.etutKurali') === 'tavan' && t.ev('S.params.ekUcret') === 186 && t.ev('S.params.takUcret') === 650, 'örnek veri Ücret Esaslı (12.12.2026); öbür seçimler aynı; ek ders 186 TL, takviye 650 TL');
  // A–G ortak tutar kuralıyla elle hesaplandı
  t.ev(`ACT.sample(); S.params.fiyatKurali = 'paket'; S.params.etutKurali = 'doldur'; S.ucret.ilan.forEach((r) => { r[0] = 130000; r[1] = 15000; }); S.ucret.karar.forEach((r) => r.fill(null)); S.params.paketElle.IO = 203000; touch(); go('ucret');`);
  ok(t.errors.length === 0, 'açılışta hata yok ' + JSON.stringify(t.errors.slice(0, 3)));
  const P = t.J('{ tefe: S.params.tefeTufe, giris: S.params.mebGiris, devam: S.params.mebDevam, diger: S.params.mebDiger, yuv: S.params.yuvarlama }');
  const Kd = rd(130000 * (1 + P.tefe * P.devam)), Kg = rd(130000 * (1 + P.tefe * P.giris)), U = rd(15000 * (1 + P.tefe * P.diger));
  const T = Kd + U, M = t.J('R.motor.map((o) => ({ A: o.A, K: o.K, U: o.U, R: o.R, Y: o.Y, AO: o.AO, E: o.E, D: o.D, g: o.paketGrup }))');
  const g = t.J('R.paket.g.IO'), ytA = g.yemekTaban, ust = 203000 - ytA;   // etüt kuralı (09.12.2026): etüt = paket − eğitim − yemek tabanı, kendi tavanına kadar
  console.log('A) tavanlar bağlayıcı (geçen yıl eğitim 130.000, etüt 15.000; İlkokul + Ortaokul paketi elle 203.000)');
  ok(g.paket === 203000 && g.elle === true && g.ortak === T, `ortak eğitim + etüt = ara sınıf eğitim tavanı ${Kd} + etüt tavanı ${U} = ${T}`);
  const ara = M.find((o) => o.A === '3. Sınıf'), bir = M.find((o) => o.A === '1. Sınıf'), bes = M.find((o) => o.A === '5. Sınıf');
  ok(ara.K === Kd && ara.R === Kd && ara.Y === U && ara.AO === 203000 - T, `3. sınıf: eğitim ${ara.R} (tavan), etüt ${ara.Y} (tavan), yemek ${ara.AO} = 203.000 − ${T}`);
  ok(bir.K === Kg && bir.R === Kg && bir.Y === Math.min(U, ust - Kg) && bir.AO === 203000 - Kg - bir.Y && bir.AO === ytA, `1. sınıf: eğitim ${bir.R} (giriş tavanı), etüt ${bir.Y} = ${ust} − ${Kg} (paket − yemek tabanı − eğitim), yemek tabanda ${bir.AO}`);
  const io = M.filter((o) => o.g === 'IO' && o.D > 0);
  ok(io.every((o) => o.R + o.Y + o.AO === 203000 && o.AO >= ytA && (o.Y >= o.U || o.AO === ytA)), 'İlkokul ve Ortaokul’da her sınıf aynı paketi öder; yemek tabanda, yalnız etüt tavanı yetmeyen sınıfta üstünde');
  ok(M.every((o) => (o.K === 0 || o.R <= o.K) && (o.U === 0 || o.Y <= o.U)), 'hiçbir sınıfta eğitim ve etüt MEB tavanını aşmaz');

  console.log('B) giriş sınıfının tavanı ortak tutarı aşarsa');
  t.ev(`S.ucret.ilan[5][0] = 140000; touch();`);
  const yt = t.ev('R.paket.g.IO.yemekTaban'), K5 = rd(140000 * (1 + P.tefe * P.giris));
  const b5 = t.J('R.motor[5]'), b3 = t.J('R.motor[3]');
  const beklenenEg = Math.min(K5, 203000 - yt);
  ok(K5 > T && b5.R === beklenenEg && b5.Y === Math.min(Math.max(0, 203000 - yt - b5.R), U) && b5.R + b5.Y + b5.AO === 203000, `5. sınıf: eğitim ${b5.R} (tavan ${K5}, paket − yemek tabanı ${203000 - yt}), yemek ${b5.AO}`);
  ok(b5.AO < b3.AO && b5.AO >= yt && b3.AO === 203000 - T, `fark yemeğe kalır: 5. sınıf yemek ${b5.AO} < 3. sınıf ${b3.AO}; yemek tabanı ${yt} korunur`);
  const yh = t.J('{ g: R.havuz["Yemek"].gerekli, e: R.havuz["Yemek"].esd, k: S.params.kdvYemek }');
  ok(yt === Math.ceil(((yh.g[1] + yh.g[2]) * (1 + yh.k) / (yh.e[1] + yh.e[2])) / P.yuv) * P.yuv, 'yemek tabanı = (İlkokul + Ortaokul yemek maliyeti + kâr) × (1 + KDV) ÷ tahsil eşdeğeri, yuvarlanmış');
  const etki = t.ev('R.motor[5].gelecekEtki');
  ok(Math.abs(etki - (K5 - b5.R) * (1 + P.tefe * P.devam) * b5.D) < 1e-6, `kullanılmayan tavanın gelecek yıla etkisi gösterilir (${Math.round(etki)} TL)`);

  console.log('C) otomatik paket, ortaokul ayrı, Karar');
  t.ev(`S.params.paketElle.IO = null; touch();`);
  const oto = t.J('R.paket.g.IO');
  const gelirAlt = t.ev(`(function(){ const s = clone(S); s.params.paketElle.IO = R.paket.g.IO.paket - E.N(S.params.yuvarlama); return E.compute(s).paket.g.IO.gelir; })()`);
  ok(!oto.elle && oto.paket === oto.otomatik && oto.gelir >= oto.gerekli && gelirAlt < oto.gerekli, `otomatik paket ${oto.paket}: gerekli ${Math.round(oto.gerekli)} karşılanır, bir yuvarlama adımı aşağısı karşılamaz`);
  ok(oto.paket % P.yuv === 0, 'otomatik paket yuvarlama adımının katı');
  t.ev(`S.params.ortaokulAyri = 1; touch();`);
  const ayri = t.J('R.paket.gruplar.map((g) => g.id)');
  ok(JSON.stringify(ayri) === '["A","I","O"]' && t.J('R.motor.filter((o) => o.kIdx === 2).every((o) => o.paketGrup === "O")'), 'ortaokul ayrı seçilince üç grup: Anaokulu, İlkokul, Ortaokul');
  t.ev(`S.params.ortaokulAyri = 0; S.params.paketElle.IO = 203000; S.ucret.ilan[5][0] = 130000; S.ucret.karar[3][0] = 160000; touch();`);
  const k3 = t.J('R.motor[3]');
  ok(k3.R === 160000 && k3.Y === Math.min(T - 160000, U) && k3.AO === 203000 - 160000 - k3.Y && k3.P.indexOf('karar') >= 0, `Karar’a yazılan eğitim 160.000 önce gelir; etüt ${k3.Y} tamamlar, yemek ${k3.AO}`);
  ok(t.errors.length === 0, 'hata yok ' + JSON.stringify(t.errors.slice(0, 3)));

  console.log('D) varsayılanlar ve önceki yöntem');
  const kayitli = t.J('S'); delete kayitli.params.fiyatKurali; kayitli.ucret.karar.forEach((r) => r.fill(null));
  const d = await ac(JSON.stringify(kayitli));
  ok(d.ev('S.params.fiyatKurali') === 'kademe' && d.ev('R.paket.aktif') === false, 'kural seçilmemiş kayıtlı çalışma önceki yöntemde açılır (rakamlar kendiliğinden değişmez)');
  const bos = await ac();
  ok(bos.ev('S.params.fiyatKurali') === 'mebbis', 'yeni (boş) çalışmada varsayılan Ücret Esaslı (karar 12.12.2026; önce tek paket)');
  const eski = d.J('R.motor.map((o) => [o.R, o.Y, o.AO])');
  d.ev(`S.params.fiyatKurali = 'paket'; touch(); S.params.fiyatKurali = 'kademe'; touch();`);
  ok(JSON.stringify(d.J('R.motor.map((o) => [o.R, o.Y, o.AO])')) === JSON.stringify(eski), 'önceki yönteme dönünce ücretler aynı');

  console.log('E) ekran');
  t.ev(`buildAll(); go('ucret')`);
  ok(t.ev(`$('#fiyatPolitikasi .paket-alan').style.display`) === '' && t.ev(`$('#tblPaket tr[data-pg="IO"]').style.display`) === '' && t.ev(`$('#tblPaket tr[data-pg="I"]').style.display`) === 'none', 'tek paket seçiliyken grup tablosu görünür (ortaokul ayrı değilse İlkokul / Ortaokul satırları gizli)');
  ok(t.ev(`$('#tblPaket [data-path="params.paketElle.IO"]').value`).replace(/\D/g, '') === '203000', 'elle yazılan paket tabloda');
  ok(t.ev(`$('#r-paket-maliyet').textContent`).indexOf('Ortaokul') >= 0, 'kademelerin maliyet konumu tablosu dolu');
  t.ev(`S.params.fiyatKurali = 'kademe'; touch(); go('ucret');`);
  ok(t.ev(`$('#fiyatPolitikasi .paket-alan').style.display`) === 'none', 'önceki yöntemde grup tablosu gizli');
  // istek 07.12.2026: seçenek adında “(önceki yöntem)” yazmaz, yalnız yöntemin adı
  ok(t.ev(`[...document.querySelectorAll('[data-path="params.fiyatKurali"] option')].find((o) => o.value === 'kademe').textContent`).indexOf('kademe bazında') >= 0
     && t.ev(`(() => { const b = document.body.cloneNode(true); b.querySelectorAll('script, style').forEach((s) => s.remove()); return b.textContent; })()`).toLowerCase().indexOf('önceki yöntem') < 0, 'fiyat kuralı adı “Kademe bazında” – “(önceki yöntem)” yazmıyor');
  ok(t.errors.length === 0, 'işlemlerde hata yok ' + JSON.stringify(t.errors.slice(0, 3)));

  console.log('F) kademe başı farkı (02.12.2026)');
  t.ev(`S.params.fiyatKurali = 'paket'; S.params.ortaokulAyri = 0; S.ucret.ilan.forEach((r) => { r[0] = 130000; r[1] = 15000; }); S.ucret.karar.forEach((r) => r.fill(null)); S.params.paketElle.IO = 203000; S.params.kademeFark.IO = null; touch(); go('ucret');`);
  const once = t.J('R.motor.map((o) => ({ A: o.A, R: o.R, Y: o.Y, AO: o.AO }))');
  const s1 = (m, a) => m.find((o) => o.A === a), top = (o) => o.R + o.Y + o.AO;
  t.ev(`S.params.kademeFark.IO = 10000; touch();`);
  const f1 = t.J('R.motor.map((o) => ({ A: o.A, R: o.R, Y: o.Y, AO: o.AO, kf: o.kademeFark }))');
  ok(top(s1(f1, '1. Sınıf')) === 213000 && top(s1(f1, '5. Sınıf')) === 213000 && s1(f1, '5. Sınıf').kf === 10000 && s1(f1, '1. Sınıf').AO === s1(once, '1. Sınıf').AO,
     `fark 10.000: 1. ve 5. sınıfın paketi 213.000, yemek aynı (${s1(f1, '1. Sınıf').AO}); eğitim ${s1(f1, '1. Sınıf').R} (giriş tavanı ${Kg}), etüt ${s1(f1, '1. Sınıf').Y} ≤ ${U}`);
  ok(['2. Sınıf', '3. Sınıf', '6. Sınıf'].every((a) => top(s1(f1, a)) === 203000), 'ara sınıflar 203.000’de kalır');
  t.ev(`S.params.kademeFark.IO = 20000; touch();`);
  const f2 = t.J('R.motor.map((o) => ({ A: o.A, R: o.R, Y: o.Y, AO: o.AO, kf: o.kademeFark, K: o.K, U: o.U }))'), u2 = t.J('R.paket.g.IO.uyari');
  const b1 = s1(f2, '1. Sınıf'), tavanFark = Kg + U - ust;
  ok(b1.R <= b1.K && b1.Y <= b1.U && b1.kf === tavanFark && b1.AO === s1(once, '1. Sınıf').AO && u2.some((x) => x.indexOf('kademe başı farkı MEB tavanı') >= 0),
     `fark 20.000 istenince tavanlar (eğitim ${Kg} + etüt ${U}) aşılmaz: uygulanan fark ${tavanFark}, yemek yine aynı, uyarı yazar`);
  t.ev(`S.params.paketElle.IO = null; S.params.kademeFark.IO = null; touch();`);
  const pOto0 = t.ev('R.paket.g.IO.paket');
  t.ev(`S.params.kademeFark.IO = 10000; touch();`);
  const g2 = t.J('R.paket.g.IO');
  ok(g2.paket <= pOto0 && g2.gelir >= g2.gerekli, `otomatik paket farkı hesaba katar: ${pOto0} → ${g2.paket} (hedef kâr yine karşılanır)`);
  ok(t.ev(`$('#tblPaket').innerHTML.indexOf('params.kademeFark.IO') >= 0 && $('#tblPaket').innerHTML.indexOf('params.kademeFark.A') < 0`), 'alan Anaokulu dışındaki gruplarda; Anaokulunda yok');
  t.ev(`S.params.kademeFark.IO = null; touch();`);
  ok(t.J('R.motor.filter((o) => o.kademeFark).length') === 0 && top(t.J('R.motor[1]')) === top(t.J('R.motor[3]')), 'boş bırakılınca fark yok (bugünkü hesap)');
  ok(t.ev(`(function () { const x = clone(S); x.norm.cizelge[15].ders = 'D. Eğitimi (Değerler Eğitimi)'; return kayittanYukle(x).norm.cizelge[15].ders; })()`) === 'D. Eğitimi'
     && t.ev(`PLAN_LIB_DATA.courses.indexOf('D. Eğitimi') >= 0 && PLAN_LIB_DATA.courses.join('|').indexOf('(Değerler Eğitimi)') < 0`), 'ders adı “D. Eğitimi”; eski kayıttaki uzun ad çevrilir');
  ok(t.errors.length === 0, 'F’de hata yok ' + JSON.stringify(t.errors.slice(0, 3)));

  console.log('G) etüt ortak tutarı kademe bazında (07.12.2026: ortaokulun düşük etüdü ilkokulu etkilemez)');
  // İlkokul + Ortaokul tek grup, paket elle 203.000. Bütün sınıflarda geçen yıl eğitim 130.000, etüt 15.000; sonra yalnız ortaokulda etüt 8.000.
  // Elle: ilkokul ara sınıf eğitim Kd, etüt U (kendi tavanı), yemek 203.000 − Kd − U; ortaokul ara sınıf eğitim Kd, etüt U8, yemek 203.000 − Kd − U8.
  t.ev(`S.params.fiyatKurali = 'paket'; S.params.ortaokulAyri = 0; S.params.kademeFark.IO = null; S.ucret.ilan.forEach((r) => { r[0] = 130000; r[1] = 15000; }); S.ucret.karar.forEach((r) => r.fill(null)); S.params.paketElle.IO = 203000; touch();`);
  const ilkOnce = t.J('R.motor.filter((o) => o.kIdx === 1).map((o) => [o.A, o.R, o.Y, o.AO])');
  t.ev(`R.motor.forEach((o, i) => { if (o.kIdx === 2) S.ucret.ilan[i][1] = 8000; }); touch();`);
  const U8 = rd(8000 * (1 + P.tefe * P.diger));
  const G = t.J('R.motor.map((o) => ({ A: o.A, k: o.kIdx, R: o.R, Y: o.Y, AO: o.AO, N: o.N }))'), gG = t.J('R.paket.g.IO');
  const g3 = s1(G, '3. Sınıf'), g1 = s1(G, '1. Sınıf'), g6 = s1(G, '6. Sınıf'), g5 = s1(G, '5. Sınıf');
  ok(g3.R === Kd && g3.Y === U && g3.AO === 203000 - Kd - U && g3.N === T,
     `3. sınıf: eğitim ${g3.R}, etüt ${g3.Y} = kendi tavanı ${U} (ortaokulun ${U8} tavanı etkilemez), yemek ${g3.AO} = 203.000 − ${Kd} − ${U}`);
  ok(g1.R === Kg && g1.Y === ust - Kg && g1.AO === ytA, `1. sınıf: eğitim ${g1.R}, etüt ${g1.Y} = ${ust} − ${Kg} (paket − yemek tabanı), yemek tabanda ${g1.AO}`);
  ok(JSON.stringify(t.J('R.motor.filter((o) => o.kIdx === 1).map((o) => [o.A, o.R, o.Y, o.AO])')) === JSON.stringify(ilkOnce), 'ilkokulun bütün sınıflarında eğitim, etüt ve yemek ortaokuldaki değişiklikten önceki ile aynı');
  ok(g6.R === Kd && g6.Y === U8 && g6.AO === 203000 - Kd - U8 && g6.N === Kd + U8, `6. sınıf: eğitim ${g6.R}, etüt ${g6.Y} = ortaokul etüt tavanı ${U8}, yemek ${g6.AO} = 203.000 − ${Kd} − ${U8}`);
  ok(g5.R === Kg && g5.Y === Math.min(U8, ust - Kg) && g5.AO === 203000 - Kg - g5.Y, `5. sınıf: eğitim ${g5.R}, etüt ${g5.Y} = en çok ${U8} (kendi tavanı; ortaokulun öbür sınıflarına bağlı değil), yemek ${g5.AO}`);
  ok(G.filter((o) => o.k >= 1 && o.k <= 2).every((o) => o.R + o.Y + o.AO === 203000), 'paket her sınıfta 203.000 (fark yemeğe yansır)');
  ok(JSON.stringify(gG.ortakKademe) === JSON.stringify([{ kademe: 'İlkokul', ortak: T }, { kademe: 'Ortaokul', ortak: Kd + U8 }]) && gG.ortak === Kd + U8, `grupta kademe başına ortak tutar: İlkokul ${T}, Ortaokul ${Kd + U8}`);
  t.ev(`go('ucret')`);
  const pgo = t.ev(`$('#tblPaket td[data-pgo="IO"]').textContent`);
  ok(pgo.replace(/\D/g, '') === String(ust), `fiyat politikası tablosunda eğitim + etüt = paket − yemek tabanı: “${pgo}”`);
  t.ev(`S.ucret.ilan.forEach((r) => { r[1] = 15000; }); touch(); go('ucret');`);
  ok(t.ev(`$('#tblPaket td[data-pgo="IO"]').textContent`).indexOf('İlkokul') < 0, 'kademeler aynıysa tek tutar yazılır');
  ok(t.errors.length === 0, 'G’de hata yok ' + JSON.stringify(t.errors.slice(0, 3)));

  console.log('H) önce etüt dolsun (karar 09.12.2026)');
  // Örnek: 5. ve 6. sınıfta etüt tavanı yok (bir alt sınıfın geçen yıl etüdü boş), 8. sınıfta tavan küçük.
  // Beklenen: tavanı olmayan sınıfta etüt = paket − eğitim − yemek tabanı, yemek tabanda; tavanı yetmeyen sınıfta paket aynı, fark yemeğe.
  t.ev(`S.ucret.ilan.forEach((r) => { r[0] = 130000; r[1] = 15000; }); R.motor.forEach((o, i) => { if (o.A === '4. Sınıf' || o.A === '5. Sınıf') S.ucret.ilan[i][1] = null; if (o.A === '7. Sınıf') S.ucret.ilan[i][1] = 2000; }); touch();`);
  const ytH = t.ev('R.paket.g.IO.yemekTaban'), ustH = 203000 - ytH;
  const H = t.J('R.motor.map((o) => ({ A: o.A, k: o.kIdx, R: o.R, Y: o.Y, AO: o.AO, W: o.W, U: o.U, K: o.K }))');
  const h5 = s1(H, '5. Sınıf'), h6 = s1(H, '6. Sınıf'), h8 = s1(H, '8. Sınıf'), h7 = s1(H, '7. Sınıf');
  ok(h5.U === 0 && h6.U === 0 && h5.Y === ustH - h5.R && h6.Y === ustH - h6.R && h5.AO === ytH && h6.AO === ytH && h6.W.indexOf('tavan yok') >= 0,
     `5. ve 6. sınıf (etüt tavanı yok): etüt ${h5.Y} / ${h6.Y} = paket − eğitim − yemek tabanı, yemek tabanda ${ytH} – ${h6.W}`);
  const U8H = rd(2000 * (1 + P.tefe * P.diger));
  ok(h8.U === U8H && h8.Y === U8H && h8.AO === 203000 - h8.R - U8H && h8.AO > ytH && h8.W === 'Tavan yetmiyor, fark yemeğe',
     `8. sınıf (etüt tavanı ${U8H}): etüt tavanda, paket aynı, fark yemeğe (yemek ${h8.AO}) – ${h8.W}`);
  ok(h7.Y === Math.min(h7.U, ustH - h7.R) && (h7.Y < h7.U ? h7.AO === ytH : true), `7. sınıf: etüt ${h7.Y}, yemek ${h7.AO}`);
  ok(H.filter((o) => o.k >= 1 && o.k <= 2).every((o) => o.R + o.Y + o.AO === 203000 && (o.U === 0 || o.Y <= o.U) && o.AO >= ytH), 'paket her sınıfta 203.000; etüt tavanı ve yemek tabanı aşılmaz');
  t.ev(`buildAll(); go('ucret')`);
  ok(t.ev(`[...document.querySelectorAll('[data-path="params.etutKurali"] option')].filter((o) => o.value).length`) === 3, 'etüt ücreti seçimi geri geldi (üç seçenek; 09.12.2026)');
  t.ev(`S.params.etutKurali = 'tavan'; touch();`); const HT = t.J('R.motor.map((o) => [o.R, o.Y, o.AO])'); t.ev(`S.params.etutKurali = 'doldur'; touch();`);
  // kayıtlı çalışmalar (fiyat politikası 2'den önce kaydedilmiş): seçim ne olursa olsun “her sınıfta kendi MEB tavanından”a geçer, Başlangıç'ta bir kez not
  for (const eskiK of ['ortak', 'doldur', undefined]) {
    const k = t.J('S'); delete k.params.fiyatSurum; if (eskiK) k.params.etutKurali = eskiK; else delete k.params.etutKurali;
    const dk = await ac(JSON.stringify(k));
    dk.ev(`go('baslangic')`);
    ok(dk.ev('S.params.etutKurali') === 'tavan' && JSON.stringify(dk.J('R.motor.map((o) => [o.R, o.Y, o.AO])')) === JSON.stringify(HT)
       && dk.ev(`!!document.querySelector('#etutMsg')`), `kayıtlı çalışma (etüt seçimi: ${eskiK || 'yok'}) yeni kuralla açılır; Başlangıç'ta not`);
    const tekrar = await ac(JSON.stringify(dk.J('S')));
    tekrar.ev(`go('baslangic')`);
    ok(!tekrar.ev(`!!document.querySelector('#etutMsg')`), 'yeni kuralla kaydedilmiş çalışmada not bir daha çıkmaz');
  }
  const kd = t.J('S'); kd.params.fiyatKurali = 'kademe'; kd.params.etutKurali = 'ortak';
  const dkd = await ac(JSON.stringify(kd)); dkd.ev(`go('baslangic')`);
  ok(!dkd.ev(`!!document.querySelector('#etutMsg')`), 'kademe bazında çalışmada not çıkmaz (hesap değişmez)');
  t.ev(`S.ucret.ilan.forEach((r) => { r[1] = 15000; }); touch();`);
  ok(t.errors.length === 0, 'H’de hata yok ' + JSON.stringify(t.errors.slice(0, 3)));

  console.log(fail ? `\n${fail} test BAŞARISIZ` : '\nFİYAT POLİTİKASI TESTLERİ GEÇTİ');
  process.exit(fail ? 1 : 0);
})();
