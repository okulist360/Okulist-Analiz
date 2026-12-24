// Haftalık saat düzeni (kararlar 09.12.2026): Personel listesinde tek “Branş Ders Saati (Ek Ders Dahil Toplam)” yerine
// Maaşa dahil – Ek ders – Nöbet – Takviye (Haftalık); sağda Toplam ders saati ve ödenen Ek ders saati (nöbet dahil).
//  • Ücretli öğretmende maaşa dahil saat = derse girdiği saat (saat ücretiyle); ek dersi kadrolu gibi ek ders ücretiyle (“kadrolular ile aynı”).
//  • Nöbet ek ders ücretiyle ödenir; 45 saat sınırına (ve 40 / ek ders sınırına) sayılır; norm kadroya sayılmaz.
//  • Kayıtlı çalışma taşınır, rakamlar değişmez: kadroluda maaşa dahil = min(maaşa dahil, branş) (karar),
//    ek ders = branş − maaşa dahil; ücretlide branşın tamamı maaşa dahil saate, gizli eski maaşa dahil değeri bir kez temizlenir.
//  • Takviye ücreti varsayılanı 650 TL yalnız yeni çalışma ve örnek veride (kayıtlı çalışma değişmez).
// Elle hesap (ek ders katsayısı ve ücretli katsayısı 1, ayda 4 hafta, maaş eki 0, kişiye özel ek ders 200 TL):
//  ücretli 350 TL/saat (eski sabit kural), 10 saat + 2 ek ders + 1 nöbet → aylık 350 × 10 × 4 + 3 × 200 × 4 = 14.000 + 2.400 = 16.400;
//  kadroluda 2 saat nöbet aylık ödenecek neti 2 × 200 × 4 = 1.600 artırır.
const { JSDOM, VirtualConsole } = require('jsdom');
const fs = require('fs');
const path = require('path');
const html = fs.readFileSync(path.join(__dirname, '..', 'web', 'Kayit_Ucreti_Planlama.html'), 'utf8');
const eski = JSON.parse(fs.readFileSync(path.join(__dirname, 'fixtures', 'eski_durum.json'), 'utf8')).state;
const errors = [];
const vc = new VirtualConsole(); vc.on('jsdomError', (e) => errors.push('jsdomError: ' + (e.detail || e.message || e)));
const dom = new JSDOM(html, { runScripts: 'dangerously', pretendToBeVisual: true, url: 'http://localhost/', virtualConsole: vc });
const w = dom.window; w.confirm = () => true; w.alert = () => {};
const ev = (c) => w.eval(c), J = (c) => JSON.parse(w.eval(`JSON.stringify(${c})`));
let fail = 0; const ok = (c, m) => { if (!c) { fail++; console.log('  ✗', m); } else console.log('  ✓', m); };
const q = (s) => w.document.querySelector(s);
const near = (a, b) => Math.abs(a - b) < 0.01;
setTimeout(() => {
  ok(errors.length === 0, 'açılışta hata yok ' + JSON.stringify(errors.slice(0, 3)));

  console.log('A) kayıtlı çalışmanın taşınması: rakamlar değişmez');
  const s0 = JSON.parse(JSON.stringify(eski));
  s0.params.ucretliZam = 'sabit'; s0.params.gorevSurum = 2; s0.params.igTemizSurum = 1; s0.params.giderSurum = 1; s0.params.giderYontem = 'eski';   // görev varsayılanları geçişi (11.12.2026), ig yer tutucu onarımı ve gider endeksi geçişi (17.12.2026) ayrı sınanır
  // kadrolu: branş maaşa dahil saatten az (20 / 15); ücretli: gizli eski maaşa dahil 20; kadrolu: branş boş
  s0.personel[3].bransSaat = 15;
  s0.personel[7].maasaDahil = 20;
  s0.personel[4].ad = 'Deneme Boş'; s0.personel[4].sinif = s0.personel[0].sinif; s0.personel[4].gorev = s0.personel[0].gorev; s0.personel[4].mevcutNet = 30000; s0.personel[4].maasaDahil = 20; s0.personel[4].bransSaat = null;
  const R0 = J(`E.compute(${JSON.stringify(s0)})`);
  ev(`loadObj(${JSON.stringify(s0)})`);
  // ek ders ücreti takvimi (09.12.2026) ayrı sınanır (test_ek_takvim_ui.js); burada saat düzeni taşınması eski ücret kuralıyla karşılaştırılır
  ok(ev('S.params.ekTakvim') === 'enflasyon', 'kayıtlı çalışma ek ders ücreti takvimine de geçti'); ev(`Object.assign(S.params, { ekTakvim: null, ekArtis: ${JSON.stringify(s0.params.ekArtis)} }); touch();`);
  const P = J('S.personel.slice(0, 8).map((p) => [p.maasaDahil, p.ekDers, p.nobet, "bransSaat" in p])');
  ok(ev('S.params.saatDuzeni') === 'ayri', 'kayıtlı çalışma yeni saat düzenine geçti');
  ok(JSON.stringify(P[0]) === JSON.stringify([20, 6, null, false]) && JSON.stringify(P[1]) === JSON.stringify([20, 2, null, false]), 'kadrolu 20 / 26 → maaşa dahil 20 + ek ders 6; 20 / 22 → 20 + 2; eski alan silindi');
  ok(JSON.stringify(P[3]) === JSON.stringify([15, 0, null, false]), 'kadrolu 20 / 15 → maaşa dahil 15, ek ders 0');
  ok(JSON.stringify(P[7]) === JSON.stringify([10, 0, null, false]), 'ücretli: branş 10 → maaşa dahil 10, ek ders 0; gizli eski 20 temizlendi');
  ok(P[4][0] === null && P[4][1] === null, 'branş saati boş kadrolu: maaşa dahil ve ek ders boş kalır (düğmeyle doldurulur)');
  const R1 = J('R');
  const fark = R0.pers.map((o, i) => (near(o.Y, R1.pers[i].Y) && o.O === R1.pers[i].O && o.P === R1.pers[i].P ? null : i)).filter((x) => x !== null && x !== 4);
  ok(fark.length === 0, 'her personelde yıllık maliyet, toplam ve ek ders saati aynı (fark: ' + JSON.stringify(fark) + ')');
  ok(near(R0.ozet.topGider, R1.ozet.topGider) && JSON.stringify(R0.norm.rows.map((r) => r.G)) === JSON.stringify(R1.norm.rows.map((r) => r.G)), 'toplam gider ve norm kadro saatleri aynı');
  ok(R1.personelToplam.M === R0.personelToplam.M, 'derse girilen saat toplamı aynı: ' + R1.personelToplam.M);
  ok(ev('S.params.takUcret') === null, 'takviye ücreti alanı olmayan eski kayıtta boş kalır (650 TL yalnız yeni çalışmada)');
  ev(`(() => { const s = JSON.parse(JSON.stringify(S)); loadObj(s); })()`);   // yeniden açılınca ek ders takvimine geçer; B / C elle hesabı sabit kişiye özel ücretle (eski kural)
  ev(`Object.assign(S.params, { ekTakvim: null, ekArtis: ${JSON.stringify(s0.params.ekArtis)} }); touch();`);
  ok(JSON.stringify(J('S.personel.slice(0, 8).map((p) => [p.maasaDahil, p.ekDers])')) === JSON.stringify(P.map((x) => [x[0], x[1]])), 'yeni düzendeki çalışma yeniden açılınca bir daha taşınmaz');
  const sc = JSON.parse(fs.readFileSync(path.join(__dirname, '..', 'web', 'sc_normal.json'), 'utf8')).state;
  ok(sc.params.saatDuzeni === undefined, 'dondurulmuş başvuru (sc_normal) parametresiz: motor eski düzende (test_engine 0 fark)');

  console.log('B) ücretli öğretmen: ek ders ve nöbet kadrolu gibi (elle hesap)');
  ev(`S.params.ekKats = S.params.ekKats.map(() => 1); S.params.ucretli = S.params.ucretli.map(() => 1); S.params.maasEk = 0; S.params.ayHafta = 4; touch();`);
  const u = 7;
  ev(`Object.assign(S.personel[${u}], { ucretliSaat: 350, maasaDahil: 10, ekDers: 2, nobet: 1, takviyeSaat: null, digerEk: null, ozelEkDers: 200 }); touch();`);
  const gU = J(`[...new Set(R.bordro[${u}].map((r) => Math.round(r.G * 100) / 100))]`);
  ok(JSON.stringify(gU) === '[16400]', 'aylık ödenecek net 350 × 10 × 4 + (2 + 1) × 200 × 4 = 16.400: ' + JSON.stringify(gU));
  ok(ev(`R.pers[${u}].P`) === 3 && ev(`R.pers[${u}].O`) === 13, 'ücretlide ödenen ek ders 2 + 1 nöbet = 3, toplam 10 + 2 + 1 = 13');

  console.log('C) kadrolu öğretmen: nöbet ek ders ücretiyle (elle hesap)');
  const k = 0;
  ev(`Object.assign(S.personel[${k}], { maasaDahil: 20, ekDers: 4, nobet: 0, takviyeSaat: null, ozelEkDers: 200 }); touch();`);
  const g0 = J(`R.bordro[${k}].map((r) => r.G)`), norm0 = J('R.norm.rows.map((r) => r.G)'), top0 = J(`R.pers[${k}].O`);
  ev(`S.personel[${k}].nobet = 2; touch();`);
  const g1 = J(`R.bordro[${k}].map((r) => r.G)`);
  ok(g1.every((g, b) => near(g - g0[b], 1600)), 'her ay 2 × 200 × 4 = 1.600 TL fazla ödenir');
  ok(ev(`R.pers[${k}].P`) === 6 && ev(`R.pers[${k}].O`) === top0 + 2, 'ödenen ek ders 4 + 2 = 6; toplam saate nöbet eklendi');
  ok(JSON.stringify(J('R.norm.rows.map((r) => r.G)')) === JSON.stringify(norm0), 'nöbet norm kadro ders saatine sayılmaz');
  ok(ev('R.personelToplam.NB') >= 2 && ev('R.personelToplam.ED') >= 4 && ev('R.personelToplam.MD') >= 20, 'toplam satırında maaşa dahil / ek ders / nöbet toplamları');

  console.log('D) saat sınırları nöbet dahil (en fazla 45 saat)');
  const uy = () => ev(`R.pers[${k}].uyari`) || '';
  ev(`Object.assign(S.personel[${k}], { maasaDahil: 20, ekDers: 20, nobet: 4 }); touch();`);
  ok(uy().indexOf('⚠ Toplam ders saati') < 0 && ev(`R.pers[${k}].O`) === 44, '20 + 20 + 4 nöbet = 44: 45 sınırı aşılmadı');
  ev(`S.personel[${k}].nobet = 6; touch();`);
  ok(uy().indexOf('⚠ Toplam ders saati 45') >= 0, '20 + 20 + 6 nöbet = 46: 45 saat uyarısı');
  ok(uy().indexOf('Ek ders saati 25 saatini aşıyor') >= 0, 'ek ders 20 + nöbet 6 = 26: ek ders sınırı (25) bilgisi');

  console.log('E) ekran');
  ev(`go('personel')`);
  // V.1.1.4 (sınama B11): iki ücret sütununun üstündeki “Mevcut tutarlar (program enflasyonla artırır)” ibaresi başlık adından ayrı sayılır
  const thEl = Array.from(w.document.querySelectorAll('#tblpers thead tr:first-child th'));
  const th = thEl.map((x) => { const u = x.querySelector('.thust'); return u ? x.textContent.replace(u.textContent, '') : x.textContent; });
  const iM = th.indexOf('Maaşa dahil ders saati (Haftalık)');
  ok(iM > 0 && th[iM + 1] === 'Ek ders saati (Haftalık)' && th[iM + 2] === 'Nöbet (Haftalık)' && th[iM + 3] === 'Takviye ders saati (Haftalık)' && th[iM + 4] === 'Toplam ders saati (Haftalık)' && th[iM + 5].indexOf('Ek ders saati (Haftalık') === 0,
     'sütunlar: Maaşa dahil – Ek ders – Nöbet – Takviye | Toplam – Ek ders (Haftalık)');
  const iU = th.indexOf('Ücretli: ders saati net ücreti');
  ok(iU > 0 && th[iU + 1] === 'Kişiye özel ek ders ücreti (Merkezi Zümre vb.)' && th[iU + 2] === 'Diğer aylık ek ödeme (Temmuz–Ağustos hariç)' && th[iU + 3] === 'YILLIK İŞVEREN MALİYETİ',
     'ücret sütunları: Ücretli saat ücreti – Kişiye özel ek ders (Merkezi Zümre vb.) – Diğer aylık ek ödeme – Yıllık maliyet');
  const ust = (i) => { const u = thEl[i] && thEl[i].querySelector('.thust'); return u ? u.textContent : ''; };
  ok(ust(iU) === 'Mevcut tutarlar (program enflasyonla artırır)' && ust(iU + 1) === 'Mevcut tutarlar (program enflasyonla artırır)' && ust(iU + 2) === '' && ust(iU + 3) === '',
     'B11: “Mevcut tutarlar (program enflasyonla artırır)” yalnız ücretli saat ücreti ve kişiye özel ek ders sütununda (Diğer aylık ek ödeme artırılmaz)');
  ok(q(`#tblpers tbody tr:first-child td:nth-child(${iU + 1}) [data-path$=".ucretliSaat"]`) && q(`#tblpers tbody tr:first-child td:nth-child(${iU + 2}) [data-path$=".ozelEkDers"]`), 'satır hücreleri başlıkla aynı sırada');
  ok(th.every((x) => !/branş ders saati/i.test(x)) && !/branş ders saati/i.test(q('#v-personel').textContent), 'ekranda “branş ders saati” adı kalmadı');
  const td = Array.from(q('#tblpers tbody tr').children);
  ok(td.length === th.length, 'başlık ve satır hücre sayısı eşit: ' + td.length);
  const cs = Array.from(w.document.querySelectorAll('#tblpers tbody tr:first-child [data-c]')).map((x) => +x.dataset.c);
  ok(new Set(cs).size === cs.length, 'yapıştırma / Enter sütun numaraları tekil');
  ok(q('[data-act="pers-brans-bos"]').textContent === 'Boş ders saatlerini ders planından doldur', 'düğme adı güncellendi');
  // ücretli öğretmene görev seçilince maaşa dahil saat dolmaz (karar)
  const b = ev('S.personel.findIndex((p, i) => i > 10 && E.blank(p.ad))');
  ev(`Object.assign(S.personel[${b}], { ad: 'Deneme Ücretli', tur: 'Ders Saat Ücretli' }); touch(); go('personel');`);
  const sg = q(`#tblpers select[data-path="personel.${b}.gorev"]`);
  sg.value = 'Türkçe Öğretmeni'; sg.dispatchEvent(new w.Event('change', { bubbles: true }));
  ok(ev(`S.personel[${b}].gorev`) === 'Türkçe Öğretmeni' && ev(`S.personel[${b}].maasaDahil`) == null, 'ücretliye görev seçilince maaşa dahil saat boş kalır');
  ok(!q(`#tblpers input[data-path="personel.${b}.maasaDahil"]`).disabled && !q(`#tblpers input[data-path="personel.${b}.ozelEkDers"]`).disabled, 'ücretlide maaşa dahil saat ve kişiye özel ek ders açık');

  console.log('F) ders planından dağıtım: kadroluda önce maaşa dahil, kalanı ek ders; ücretlide hepsi maaşa dahil');
  const gi = ev('S.norm.gorevler.findIndex((g) => g.ad === "Türkçe Öğretmeni")');
  const G = ev(`R.norm.rows[${gi}].G`);
  ev(`S.personel.forEach((p) => { if (p.gorev === 'Türkçe Öğretmeni' && p.ad !== 'Deneme Ücretli') p.gorev = null; });
      const kk = S.personel.findIndex((p) => E.blank(p.ad)); Object.assign(S.personel[kk], { ad: 'Deneme Kadrolu', sinif: 'Eğitim personeli', gorev: 'Türkçe Öğretmeni', tur: 'Kadrolu', mevcutNet: 30000, maasaDahil: null, ekDers: null, nobet: null, takviyeSaat: null });
      touch(); bransDagit(true); touch();`);
  const kk = ev(`S.personel.findIndex((p) => p.ad === 'Deneme Kadrolu')`);
  const yari = J(`dagit(${G}, [1, 1])`);
  const m = ev('S.ui.maasaDahilVars');
  ok(ev(`S.personel[${b}].maasaDahil`) === yari[0] && ev(`S.personel[${b}].ekDers`) === 0, `ücretli: plan saatinin yarısı (${yari[0]}) maaşa dahil, ek ders 0`);
  ok(ev(`S.personel[${kk}].maasaDahil`) === Math.min(m, yari[1]) && ev(`S.personel[${kk}].ekDers`) === Math.max(0, yari[1] - m), `kadrolu: ${yari[1]} saat → maaşa dahil ${Math.min(m, yari[1])} + ek ders ${Math.max(0, yari[1] - m)}`);

  console.log('G) varsayılanlar');
  ev('ACT.reset()');
  ok(ev('S.params.takUcret') === 650 && ev('S.params.saatDuzeni') === 'ayri', 'yeni çalışma: takviye ders saat ücreti 650 TL, yeni saat düzeni');
  ev('ACT.sample()');
  ok(ev('S.params.takUcret') === 650 && ev('S.personel.filter((p) => !E.blank(p.ad)).every((p) => !("bransSaat" in p))'), 'örnek veri: takviye 650 TL, eski alan yok');
  ok(errors.length === 0, 'hata yok ' + JSON.stringify(errors.slice(0, 3)));
  console.log(fail ? `\n${fail} test BAŞARISIZ` : '\nSAAT DÜZENİ TESTLERİ GEÇTİ');
  process.exit(fail ? 1 : 0);
}, 300);
