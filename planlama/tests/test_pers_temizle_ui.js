// “Personel tablosunu temizle” (V.1.1.7): bütün liste / seçilen satırlar / elle yazılanlar, onay metni, Geri al, boş tabloyla hesap.
// Kişiler HAYALİDİR.
const { JSDOM, VirtualConsole } = require('jsdom');
const fs = require('fs'), path = require('path');
const html = fs.readFileSync(path.join(__dirname, '..', 'web', 'Kayit_Ucreti_Planlama.html'), 'utf8');
let fail = 0; const ok = (c, m) => { if (!c) { fail++; console.log('  ✗', m); } else console.log('  ✓', m); };

async function ac() {
  const errors = [], sorular = [];
  const vc = new VirtualConsole(); vc.on('jsdomError', (e) => errors.push('jsdomError: ' + (e.detail || e.message || e))); vc.on('error', (e) => errors.push('console.error: ' + e));
  const dom = new JSDOM(html, { runScripts: 'dangerously', pretendToBeVisual: true, url: 'http://localhost/', virtualConsole: vc });
  const w = dom.window; let yanit = true; w.confirm = (m) => { sorular.push(m); return yanit; }; w.alert = (m) => errors.push('alert: ' + m);
  w.URL.createObjectURL = () => 'blob:x'; w.URL.revokeObjectURL = () => {};
  await new Promise((r) => setTimeout(r, 250));
  const ev = (c) => w.eval(c), J = (c) => JSON.parse(w.eval(`JSON.stringify(${c})`));
  const kisi = (ad, brut, net) => ({ ad, grup: 'Eğitim', meslek: '2341.04', gun: 30, brut, net, nobet: 2, giris: null });
  const F = { tur: 'fatura-okuyucu/kayit-ucreti', surum: 2, kimlik: 'Deneme|1', olusturma: '2026-11-26T20:00:00', kurum: 'Deneme', butceYili: 2027, mizan: [], dagilim: [], digerGelir: [],
    personel: { ay: '2026-09', kisiler: [kisi('Hay.. Bir..', 60000, 45000), kisi('Hay.. İki..', 70000, 52000)] } };
  ev(`ACT.sample(); window.F = ${JSON.stringify(F)}; faturaDosyasi(window.F); go('personel');`);
  return { w, errors, sorular, ev, J, hayir: (f) => { yanit = false; f(); yanit = true; },
    bas: (kip) => ev(`document.querySelector('#v-personel [data-act="pers-temizle"]').click(); document.querySelector('#persPerde [data-ptem="${kip}"]').click();`) };
}
// personel dışındaki her şey
const obur = (s) => { const { personel, ui, ...kalan } = s; const { belgeEklenen, okunamadi, ...u } = ui || {}; return JSON.stringify([kalan, u]); };

(async () => {
  console.log('A) seçenekler ve vazgeçme');
  const a = await ac();
  const dolu = a.J(`S.personel.filter((p) => !bosPersonelSatiri(p)).length`), belgeli = a.J(`S.personel.filter((p) => p.belge).length`);
  ok(dolu > 5 && belgeli === 2, `örnek liste ${dolu} dolu satır, 2'si beyannameden`);
  a.ev(`document.querySelector('#v-personel [data-act="pers-temizle"]').click()`);
  ok(a.J(`$$('#persPerde [data-ptem]').map((b) => b.disabled)`)[1] === true, 'seçili satır yokken “Yalnız seçtiğim satırlar” pasif');
  a.ev(`document.querySelector('#persPerde [data-ptem=""]').click()`);
  const once = a.J('S');
  a.hayir(() => a.bas('hepsi'));
  ok(JSON.stringify(a.J('S')) === JSON.stringify(once) && !a.ev(`$('#persGeriMsg')`), 'onay verilmezse hiçbir şey değişmez');
  a.ev(`document.querySelector('#persPerde [data-ptem=""]').click()`);

  console.log('B) bütün liste');
  a.sorular.length = 0; a.bas('hepsi');
  ok(a.sorular.length === 1 && a.sorular[0].includes(`${dolu} satırın hepsi`) && a.sorular[0].includes('Beyannameden gelen 2 kişi yeniden yüklenebilir'), 'onay satır sayısını ve beyannameden gelen kişiyi söyler');
  ok(a.J(`S.personel.every(bosPersonelSatiri)`) && a.J('S.personel.length') === 100, 'tablo boş');
  ok(obur(a.J('S')) === obur(once), 'personel dışındaki her şey aynı (norm, öğrenci, ücret, varsayım, mizan)');
  ok(a.J('R.personelToplam.kisi') === 0 && a.J('R.personelToplam.Y') === 0 && a.J('isFinite(R.ozet.topGider) && isFinite(R.ozet.vok)'), 'boş personelle hesap sonlu');
  const sayfa = a.J(`$$('[id^="v-"]').map((x) => x.id.slice(2))`);
  sayfa.forEach((v) => a.ev(`go('${v}')`));
  ok(sayfa.length > 8 && a.errors.length === 0, `boş personelle ${sayfa.length} sayfa (Sonuç dahil) hatasız ` + JSON.stringify(a.errors.slice(0, 2)));
  await new Promise((r) => setTimeout(r, 600));
  ok(a.ev(`JSON.parse(localStorage.getItem(STORE_KEY)).personel.every(bosPersonelSatiri)`), 'temizlik aynı tarayıcı kaydına yazıldı');
  a.ev(`go('personel'); document.querySelector('#persGeriMsg [data-act="pers-geri"]').click()`);
  ok(JSON.stringify(a.J('S')) === JSON.stringify(once) && !a.ev(`$('#persGeriMsg')`), '“Geri al” çalışmayı birebir eski hâline döndürür');
  a.bas('hepsi'); a.ev(`faturaDosyasi(window.F)`);
  ok(a.J(`S.personel.filter((p) => p.belge).map((p) => p.ad)`).join() === 'Hay.. Bir..,Hay.. İki..', 'veri yeniden yüklenince beyannameden gelenler geri gelir');

  console.log('C) yalnız seçilen satırlar');
  const c = await ac(); const c0 = c.J('S'), i1 = 1, ib = c.J(`S.personel.findIndex((p) => p.belge)`);
  c.ev(`[${i1}, ${ib}].forEach((i) => $$('#v-personel .persSec')[i].click()); persYenidenCiz();`);
  ok(c.J(`$$('#v-personel .persSec').filter((x) => x.checked).length`) === 2, 'seçim tablo yeniden çizilince korunur');
  c.sorular.length = 0; c.bas('secili');
  ok(c.sorular[0].includes('Seçtiğiniz 2 satır'), 'onay seçili satır sayısını söyler');
  ok(c.J('S.personel').every((p, i) => (i === i1 || i === ib) ? c.ev(`bosPersonelSatiri(S.personel[${i}])`) : JSON.stringify(p) === JSON.stringify(c0.personel[i])), 'yalnız seçilen iki satır boşaldı');
  ok(obur(c.J('S')) === obur(c0) && c.J('PERS_SEC.size') === 0, 'öbür sayfalar aynı, seçim temizlendi');
  c.ev(`document.querySelector('#persGeriMsg [data-act="pers-geri"]').click()`);
  ok(JSON.stringify(c.J('S')) === JSON.stringify(c0), '“Geri al” birebir');
  c.ev(`$$('#v-personel .persSec')[${ib}].click()`); c.bas('secili'); c.ev(`faturaDosyasi(window.F)`);
  ok(c.J(`S.personel.filter((p) => p.belge).length`) === 1, 'seçilerek silinen beyanname kişisi yeniden yüklemede eklenmez (mevcut kural)');

  console.log('D) yalnız elle yazılanlar');
  const d = await ac(); const jb = d.J(`S.personel.findIndex((p) => p.belge)`);
  d.ev(`S.personel.forEach((p) => PERS_ELLE.hep.forEach((k) => sp(p, k, null)));
    Object.assign(S.personel[0], { yeniNetOverride: 99000, zamAyiOverride: 'Ocak', zamSayisiOverride: 'Tek zam', ozelEkDers: 500, kira: 10000, kiraAy: 'Ocak', kiraBrut: 'Brüte dahil', pay: [50, 50, null], digerEk: 1500, dagitim: 'Ortaokul', emekli: 'Emekli', maasaDahil: 20, ekDers: 4, nobet: 1, takviyeSaat: 2, ucretliSaat: 300 });
    Object.assign(S.personel[${jb}], { mevcutNet: 61000, nobet: 4 }); touch(); go('personel');`);
  const d0 = d.J('S'); d.sorular.length = 0; d.bas('elle');
  ok(d.sorular[0].includes('2 kişide elle yazılmış 13 alan'), 'onay kişi ve alan sayısını söyler');
  ok(['maliyet dağıtımı', 'kademe yüzdeleri', 'kişiye özel ek ders ücreti', 'diğer aylık ek ödeme', 'zam ayı (elle)', 'zam sayısı (elle)', '2027 net maaş (elle)', 'aylık kira', 'mevcut net maaş', 'Kalanlar: ad, görev, sınıf, tür, mevcut maaş, ders saatleri'].every((x) => d.sorular[0].includes(x))
    && !d.sorular[0].includes('2028'), 'onay yalnız boşalacak alanları adlarıyla sayar, kalanları yazar');
  const d1 = d.J('S'), B = (x) => x === null || x === undefined;
  ok(B(d1.personel[0].yeniNetOverride) && B(d1.personel[0].kira) && B(d1.personel[0].digerEk) && B(d1.personel[0].dagitim) && d1.personel[0].pay.every(B) && B(d1.personel[jb].mevcutNet) && B(d1.personel[jb].nobet), 'elle yazılan alanlar boş');
  const KAL = ['id', 'ad', 'sinif', 'gorev', 'tur', 'belge', 'maasaDahil', 'ekDers', 'takviyeSaat', 'ucretliSaat', 'emekli'];
  ok(d1.personel.every((p, i) => KAL.every((k) => JSON.stringify(p[k]) === JSON.stringify(d0.personel[i][k]))) && d1.personel[0].mevcutNet === d0.personel[0].mevcutNet && d1.personel[0].nobet === 1, 'ad, görev, sınıf, tür, saatler, beyanname bilgisi ve elle eklenen kişinin mevcut neti kaldı');
  ok(d.J(`R.pers[${jb}].netOneri`) > 0 && d.J(`R.pers[${jb}].Y`) > 0, 'beyannameden gelen kişide net maaş beyanname değerine döner');
  d.ev(`document.querySelector('#persGeriMsg [data-act="pers-geri"]').click()`);
  ok(JSON.stringify(d.J('S')) === JSON.stringify(d0), '“Geri al” birebir');
  d.bas('hepsi'); d.ev('ACT.sample()');
  ok(!d.ev('PERS_GERI') && !d.ev(`$('#persGeriMsg')`), 'başka çalışma açılınca “Geri al” kalkar');
  [a, c, d].forEach((x, i) => ok(x.errors.length === 0, `${'ACD'[i]}: konsol hatası yok ` + JSON.stringify(x.errors.slice(0, 2))));
  console.log(fail ? `\n✗ ${fail} HATA` : '\n✓ PERSONEL TABLOSUNU TEMİZLE TESTİ GEÇTİ'); process.exit(fail ? 1 : 0);
})();
