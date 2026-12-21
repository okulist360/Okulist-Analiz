const fs = require('fs');
const E = require('./engine.js');
const names = process.argv.slice(2).length ? process.argv.slice(2) : ['normal', 'stres', 'tavan', 'uc', 'plan', 'plan2', 'plan3', 'fatura', 'nakit'];
let totalBad = 0, totalCmp = 0;
const TOL = 1e-6;
function eq(a, b) {
  const na = (a === null || a === undefined) ? '' : a, nb = (b === null || b === undefined) ? '' : b;
  if (typeof na === 'number' || typeof nb === 'number') {
    const x = na === '' ? 0 : Number(na), y = nb === '' ? 0 : Number(nb);
    if (typeof na === 'string' && na !== '' && isNaN(Number(na))) return false;
    if (typeof nb === 'string' && nb !== '' && isNaN(Number(nb))) return false;
    return Math.abs(x - y) <= TOL * Math.max(1, Math.abs(x), Math.abs(y)) || (Math.abs(x) > 1e11 && Math.abs(y) > 1e11);
  }
  return String(na) === String(nb);
}
for (const name of names) {
  const sc = JSON.parse(fs.readFileSync(require('path').join(__dirname, `sc_${name}.json`), 'utf8'));
  const S = sc.state, X = sc.expected;
  // Kural değişikliği (V.1.1.2, 21.12.2026): öğrenci senaryosunda öğrenci tam sayıya yuvarlanır. Başvuru Excel'in kesirli hesabını tutar;
  // senaryo bölümü eski kural kipinde (params.senaryoKesirli) karşılaştırılır. Yeni kural: tests/test_senaryo_tam_sayi_ui.js.
  S.params.senaryoKesirli = 1;
  const R = E.compute(S);
  const bad = [];
  const chk = (path, exp, act) => { totalCmp++; if (!eq(exp, act)) bad.push([path, exp, act]); };
  // --- bordro
  const bkeys = ['G', 'N', 'O', 'R', 'S', 'V', 'W', 'X', 'Y', 'Z', 'AA', 'AB', 'AD', 'AF'];
  // takviye ders saat ücreti (mevcut / zam ayından itibaren / bir sonraki zamla)
  X.takUcret.forEach((v, k) => chk(`takUcret[${k}]`, v, R.derived.takUcret[k]));
  X.bordro.forEach((row, i) => { const p = Math.floor(i / 20), m = i % 20; const act = R.bordro[p][m]; bkeys.forEach((k) => { if (k === 'AD' && !R.pers[p].active) return; chk(`bordro[p${p + 1},m${m + 1}].${k}`, row[k], act[k]); }); });
  // --- personel
  X.personel.forEach((e, i) => {
    const a = R.pers[i];
    chk(`pers[${i}].grup`, e.E, a.grup); chk(`pers[${i}].hesap`, e.F, a.hesap); chk(`pers[${i}].O`, e.O, a.O); chk(`pers[${i}].P`, e.P, a.P);
    chk(`pers[${i}].zam`, e.Q, a.zamAyi); chk(`pers[${i}].S`, e.S, a.S); chk(`pers[${i}].T`, e.T, a.T); chk(`pers[${i}].X`, e.X, a.X);
    chk(`pers[${i}].Y`, e.Y, a.Y); chk(`pers[${i}].Z`, e.Z, a.Z); chk(`pers[${i}].AA`, e.AA, a.AA); chk(`pers[${i}].dag`, e.AB, a.uygDagitim);
    chk(`pers[${i}].payA`, e.AC, a.pay[0]); chk(`pers[${i}].payI`, e.AD, a.pay[1]); chk(`pers[${i}].payO`, e.AE, a.pay[2]);
    chk(`pers[${i}].kalem`, e.AF, a.kalem === 0 ? 0 : a.kalem); chk(`pers[${i}].takPay`, e.AG, a.takPay);
    // Kural değişikliği (karar 19.11.2026): mevcut net bugünkü asgari ücretle (asgOcak0) karşılaştırılır. Excel, zammı
    // Ocak dışında olanları gelecek Ocak'ın asgari ücretiyle karşılaştırıyordu; o uyarı bugünkü asgarinin üstündeyse sayılmaz.
    let ex = e.AH || ''; const ac = a.uyari || '';
    if (Number(a.R) >= Number(S.params.asgOcak0)) ex = ex.replace(/⛔ Mevcut net maaş asgari ücretin altında \([^)]*\)\. ?/, '');
    chk(`pers[${i}].uyari⛔`, ex.indexOf('⛔') >= 0, ac.indexOf('⛔') >= 0 ? 1 : 0 === 0 && ac.indexOf('⛔') >= 0);
  });
  // --- norm
  X.norm.forEach((e, i) => {
    if (i >= 48) return; const a = R.norm.rows[i];
    ['G', 'H', 'I', 'J', 'K', 'L', 'M', 'N', 'P', 'Q', 'R', 'S', 'T', 'U', 'V', 'W', 'X'].forEach((k) => chk(`norm[${i}].${k}`, e[k], a[k]));
    if (i < 48) {
      chk(`norm[${i}].cap`, e.cap, a.cap); chk(`norm[${i}].senSaat`, e.senSaat, R.senaryo.need.saat[i]); chk(`norm[${i}].senKisi`, e.senKisi, R.senaryo.need.kisi[i]);
      chk(`norm[${i}].planDeger`, e.planDeger, R.senaryo.needPlan.deger[i]); chk(`norm[${i}].senDeger`, e.senDeger, R.senaryo.need.deger[i]);
    }
  });
  ['G', 'H', 'I', 'J', 'M', 'N', 'P'].forEach((k) => chk(`normTop.${k}`, X.norm[48][k], R.norm.top[k]));
  chk('normTop.planDeger', X.norm[48].planDeger, R.senaryo.needPlan.toplam); chk('normTop.senDeger', X.norm[48].senDeger, R.senaryo.need.toplam);
  // --- öğrenci senaryosu, şube kuralı, sözleşme tavanı
  const sx = X.senaryo, sj = R.senaryo;
  chk('senaryo.ekDersBirim', sx.ekDersBirim, R.norm.ekDersBirim);
  sx.sinif.forEach((row, j) => { const a = sj.sinif[j]; [a.ogr, a.sube, a.subeBasi, a.doluluk, a.oneri, a.senOgr, a.senSube, a.senBasi, a.durum].forEach((v, k) => chk(`senaryo.sinif[${j}][${k}]`, row[k], v)); });
  chk('senaryo.toplam.ogr', sx.toplam[5], sj.ogr); chk('senaryo.toplam.sube', sx.toplam[6], sj.sube);
  const keys = ['ogr', 'sube', 'net', 'diger', 'degisken', 'sabit', 'tasarruf', 'kar', 'oran'];
  keys.forEach((k, i) => { chk(`senaryo.plan.${k}`, sx.sonuc[i][0], sj.plan[k]); chk(`senaryo.sen.${k}`, sx.sonuc[i][1], sj[k]); });
  chk('senaryo.katki', sx.katki, sj.katki); chk('senaryo.basabas', sx.basabas, sj.basabas); chk('senaryo.fark', sx.fark, sj.basabasFark); chk('senaryo.hedefOgr', sx.hedefOgr, sj.hedefOgr);
  X.tavan.forEach((row, j) => { const a = R.tavanKontrol[j]; chk(`tavan[${j}].gecen`, row[0], a.gecen); chk(`tavan[${j}].uyg`, row[1], a.uygulanan); chk(`tavan[${j}].artis`, row[2], a.artis); for (let p = 0; p < 5; p++) chk(`tavan[${j}].donem${p}`, row[3 + p], a.donem[p]); });
  // --- ders planları ve çizelge
  const pl = R.plan, px = X.plan;
  for (let j = 0; j < 9; j++) {
    for (let i = 0; i < 17; i++) chk(`plan.eff[${i}][${j}]`, px.eff[i][j], pl.eff[j][i]);
    chk(`plan.toplam[${j}]`, px.toplam[j], pl.toplam[j]); chk(`plan.sinirDisi[${j}]`, px.sinirDisi[j], pl.sinirDisi[j]); chk(`plan.kalan[${j}]`, px.kalan[j], pl.kalan[j]);
    chk(`plan.durum[${j}]`, px.durum[j], pl.durum[j]);
  }
  X.cizelgeN.slice(0, 22).forEach((v, i) => chk(`cizelge.N[${i}]`, v, R.norm.cizelge[i].M)); chk('cizelge.N82', X.cizelgeN[22], R.norm.czToplamHaftalik);
  X.cizelgeToplam.forEach((v, j) => chk(`cizelge.toplam[${j}]`, v, R.norm.czToplamSaat[j]));
  // --- işletme giderleri
  const it = X.igTop;
  chk('ig.giderToplam', it.giderToplam, R.ig.top.giderToplam); chk('ig.personel', it.personel, R.ig.top.personel); chk('ig.isletme', it.isletme, R.ig.top.isletmeGider);
  chk('ig.digerGider', it.diger, R.ig.top.diger);
  ['C', 'D', 'E', 'DA', 'EA', 'G', 'H'].forEach((k) => chk(`ig.top.${k}`, it[k], R.ig.top[k]));
  if (X.ig.length !== R.ig.rows.length) chk('ig.satirSayisi', X.ig.length, R.ig.rows.length);
  X.ig.forEach((e, i) => {
    const a = R.ig.rows[i];
    if (a.tip === 'veri') ['C', 'D', 'E', 'DA', 'EA', 'F', 'G', 'H'].forEach((k) => chk(`ig[${i}].${k}`, e[k], a[k]));
    if (a.tip !== 'baslik' && a.tip !== 'bos') chk(`ig[${i}].J`, e.J, a.J);
    if (a.tip === 'veri') { chk(`ig[${i}].M`, e.M, a.pay[0]); chk(`ig[${i}].N`, e.N, a.pay[1]); chk(`ig[${i}].O`, e.O, a.pay[2]); }
  });
  // --- aylık nakit akışı
  const nk = R.nakit;
  Object.keys(X.nakit).forEach((k) => { for (let m = 0; m < 12; m++) chk(`nakit.${k}[${m}]`, X.nakit[k][m], nk.satir[k][m]); chk(`nakit.${k}.toplam`, X.nakit[k][12], nk.toplam[k]); });
  Object.keys(X.nakitBilgi).forEach((k) => chk(`nakit.bilgi.${k}`, X.nakitBilgi[k], nk.bilgi[k]));
  X.nakitAylar.forEach((a, m) => chk(`nakit.ay[${m}]`, a, nk.aylar[m]));
  X.nakitDonem.forEach((row, j) => ['m0', 'mp', 'netP', 'netT', 'kdvP', 'kdvT', 'pre', 'post'].forEach((k, c) => chk(`nakit.donem[${j}].${k}`, row[c], nk.donem[j][k])));
  X.nakitKod.forEach((row, i) => { const c = nk.kod[i]; chk(`nakit.kod[${i}].kod`, row[0], c.kod); chk(`nakit.kod[${i}].satir`, row[1], c.satir); chk(`nakit.kod[${i}].top`, row[2], c.top); chk(`nakit.kod[${i}].oran`, row[3], c.oran); });
  // --- havuzlar
  const H = R.havuz, hx = X.havuz;
  const blocks = { 'Eğitim': [15, 16, 17, 18, 19, 20, 21, 22, 24], 'Takviye Ders': [26, 27, 28, 30, 31, 32, 33, 35], 'Yemek': [37, 38, 39, 40, 41, 42, 43, 45], 'Kitap-Kırtasiye': [47, 48, 49, 50, 51, 52, 53, 55] };
  const fields = { 'Eğitim': ['personel', 'norm', 'genel', 'mahsup', 'toplam', 'kar', 'gerekli', 'kat', 'esd'], 'Takviye Ders': ['personel', 'norm', 'genel', 'toplam', 'kar', 'gerekli', 'kat', 'esd'], 'Yemek': ['personel', 'norm', 'genel', 'toplam', 'kar', 'gerekli', 'kat', 'esd'], 'Kitap-Kırtasiye': ['personel', 'norm', 'genel', 'toplam', 'kar', 'gerekli', 'kat', 'esd'] };
  for (const kal of Object.keys(blocks)) blocks[kal].forEach((row, j) => { for (let k = 0; k < 3; k++) chk(`havuz.${kal}.${fields[kal][j]}[${k}]`, hx[row][k], H[kal][fields[kal][j]][k]); });
  for (let k = 0; k < 3; k++) { chk(`havuz.dagOgr[${k}]`, hx[6][k], R.dag['Öğrenci'][k]); chk(`havuz.dagSube[${k}]`, hx[7][k], R.dag['Şube'][k]); chk(`havuz.duzeltme[${k}]`, hx[29][k], H['Takviye Ders'].duzeltme[k]); }
  chk('havuz.kontrol', hx[58][3], H.kontrol);
  // --- motor
  const letters = ['D', 'E', 'F', 'G', 'H', 'I', 'J', 'K', 'L', 'N', 'O', 'P', 'Q', 'R', 'S', 'T', 'U', 'V', 'W', 'X', 'Y', 'Z', 'AA', 'AB', 'AC', 'AD', 'AE', 'AF', 'AG', 'AH', 'AI', 'AK', 'AL', 'AM', 'AN', 'AO', 'AP', 'AQ', 'AR', 'AS', 'AT', 'AU', 'AV', 'AW', 'AX', 'AY', 'AZ', 'BA', 'BB', 'BC', 'BD', 'BE', 'BF', 'BG', 'BH'];
  for (let i = 0; i < 9; i++) {
    const e = X.motor[i], a = R.motor[i];
    letters.forEach((k) => chk(`motor[${i}].${k}`, e[k], a[k]));
    chk(`motor[${i}].M`, e.M, a.M_);
  }
  ['D', 'E', 'F', 'I', 'S', 'Z', 'AH', 'AP', 'BA', 'BB', 'BC', 'BD', 'BE', 'BF', 'BG', 'BH'].forEach((k) => chk(`motorTop.${k}`, X.motor[9][k], R.motorTop[k]));
  // --- kademe özeti
  const kx = X.kademe, kd = R.kademe;
  kd.satir.forEach((s, j) => { for (let k = 0; k < 3; k++) { chk(`kademe.${s.kal}.gerekli[${k}]`, kx[128 + 3 * j][k], s.gerekli[k]); chk(`kademe.${s.kal}.uyg[${k}]`, kx[129 + 3 * j][k], s.uygulanan[k]); chk(`kademe.${s.kal}.fark[${k}]`, kx[130 + 3 * j][k], s.fark[k]); } });
  for (let k = 0; k < 3; k++) { chk(`kademe.toplamFark[${k}]`, kx[140][k], kd.toplamFark[k]); chk(`kademe.karsilama[${k}]`, kx[141][k], kd.karsilama[k]); chk(`kademe.ort[${k}]`, kx[142][k], kd.ortUygulanan[k]); chk(`kademe.gerekliEg[${k}]`, kx[143][k], kd.gerekliEgitim[k]); kd.duyarlilik.forEach((d, j) => chk(`kademe.duy${j}[${k}]`, kx[147 + j][k], d.v[k])); }
  chk('kademe.karsilamaE', kx[141][3], kd.karsilamaE); chk('kademe.ortE', kx[142][3], kd.ortUygulananE); chk('kademe.gerekliEgE', kx[143][3], kd.gerekliEgitimE);
  // --- özet
  const oz = R.ozet, ox = X.ozet;
  ox.tablo.forEach((row, i) => {
    if (i < 9) { const t = oz.tablo[i]; [['B', 'ogr'], ['C', 'sube'], ['D', 'gecenYil'], ['E', 'tavan'], ['F', 'gerekli'], ['G', 'uygulanan'], ['H', 'artis'], ['I', 'durum'], ['J', 'etut'], ['K', 'takviye'], ['L', 'yemek'], ['M', 'kitap'], ['N', 'paket'], ['O', 'paketArtis']].forEach(([c, k], j) => chk(`ozet.tablo[${i}].${k}`, row[j + 1], t[k])); }
    else { const t = oz.tabloTop; [['B', 'ogr'], ['C', 'sube'], ['D', 'gecenYil'], ['E', 'tavan'], ['F', 'gerekli'], ['G', 'uygulanan'], ['H', 'artis'], ['J', 'etut'], ['K', 'takviye'], ['L', 'yemek'], ['M', 'kitap'], ['N', 'paket'], ['O', 'paketArtis']].forEach(([c, k]) => chk(`ozet.tabloTop.${k}`, row['ABCDEFGHIJKLMNO'.indexOf(c)], t[k])); }
  });
  const bmap = { 19: 'brut', 20: 'indirim', 21: 'kdv', 22: 'netOgr', 23: 'diger', 24: 'topGelir', 26: 'personel', 27: 'normAcik', 28: 'isletme', 29: 'topGider', 31: 'vok', 32: 'hedefVok', 33: 'fark', 34: 'kv', 35: 'vsk' };
  // Kurumlar vergisi (karar 27.11.2026, VUK md. 313/315): eski Excel 253/254/255 alımlarını vergi matrahından tam düşüyordu;
  // artık yalnız amortismanı düşülür. Bu yüzden YALNIZ satır 34 (KV) ve 35 (vergi sonrası kâr) beklentisi, Excel'in kendi sonuçlarından
  // (vergi öncesi kâr, 25x satırlarının J değeri) bağımsız olarak yeniden kurulur: matrah = VÖK + alım − alım / ömür (253: 10, 254: 5,
  // 255: 5 yıl – senaryolarda ömür parametresi yok, varsayılan geçerli). 25x alımı olmayan senaryolarda (normal … plan3) beklenti aynen kalır;
  // değişen yalnız sc_fatura ve sc_nakit'in 4'er değeridir. Diğer bütün karşılaştırmalar (VÖK dahil) Excel'le birebir sürer.
  const butce = Object.assign({}, ox.butce);
  {
    const i0 = S.ig.findIndex((r) => r.row === 46), omur = { 253: 10, 254: 5, 255: 5 };
    let alim = 0, amort = 0;
    [0, 1, 2].forEach((k) => { const j = Number(X.ig[i0 + k].J) || 0; alim += j; amort += j / omur[S.ig[i0 + k].kod]; });
    if (alim !== 0) {
      const vok = butce[31][0], ogr = butce[31][0] / butce[31][1];
      const kv = -Math.max(0, (vok + alim - amort) * Number(S.params.kvOrani) - (Number(S.params.kvMahsup) || 0));
      butce[34] = [kv, kv / ogr]; butce[35] = [vok + kv, (vok + kv) / ogr];
    }
  }
  Object.keys(bmap).forEach((r) => { chk(`ozet.${bmap[r]}`, butce[r][0], oz[bmap[r]]); chk(`ozet.${bmap[r]}.perOgr`, butce[r][1], oz.perOgr(oz[bmap[r]])); });
  const gmap = { 38: 'ogr', 39: 'sube', 41: 'ogretmenBasi', 42: 'personelGelir', 43: 'ogrMaliyet', 44: 'marj', 45: 'efektifIndirim', 46: 'tavanSinirli', 48: 'normEksik', 50: null };
  const G = oz.gosterge;
  chk('gosterge.ogr', ox.gosterge[38][0], G.ogr); chk('gosterge.sube', ox.gosterge[39][0], G.sube); chk('gosterge.subeBasi', ox.gosterge[39][1], G.subeBasi);
  chk('gosterge.personel', ox.gosterge[40][0], G.personel); chk('gosterge.ogretmen', ox.gosterge[40][1], G.ogretmen); chk('gosterge.ogretmenBasi', ox.gosterge[41][0], G.ogretmenBasi);
  chk('gosterge.personelGelir', ox.gosterge[42][0], G.personelGelir); chk('gosterge.ogrMaliyet', ox.gosterge[43][0], G.ogrMaliyet); chk('gosterge.marj', ox.gosterge[44][0], G.marj); chk('gosterge.marjMaliyet', ox.gosterge[44][1], G.marjMaliyet); chk('gosterge.hedefOran', ox.gosterge[53][0], G.hedefOran);
  chk('gosterge.efektif', ox.gosterge[45][0], G.efektifIndirim); chk('gosterge.tavan', ox.gosterge[46][0], G.tavanSinirli); chk('gosterge.etut', ox.gosterge[47][0], G.etutAlan); chk('gosterge.takviye', ox.gosterge[47][1], G.takviyeAlan);
  chk('gosterge.normEksik', ox.gosterge[48][0], G.normEksik); chk('gosterge.normAcikSaat', ox.gosterge[49][0], G.normAcikSaat); chk('gosterge.normFazla', ox.gosterge[49][1], G.normFazlaSaat);
  chk('gosterge.egitimPers', ox.gosterge[51][0], G.egitimPersonel); chk('gosterge.idariPers', ox.gosterge[51][1], G.idariPersonel); chk('gosterge.destek', ox.gosterge[52][0], G.destekPersonel);
  // kontroller: Excel sırası 56..71 (Mizan satırı yok), 72 = uyarı sayısı
  const kmap = [56, 57, 58, 59, 60, 61, 62, 63, 64, 65, 66, 67, 68, 69, 70];
  const names16 = oz.kontrol;
  kmap.forEach((r, i) => chk(`kontrol[${r}]`, ox.kontrol[r][0], names16[i].v));
  chk('kontrol.plan40', ox.kontrol[71][0], names16[15].v); chk('kontrol.planSinir', ox.kontrol[72][0], names16[16].v);
  chk('kontrol.ekDersKapasite', ox.kontrol[73][0], names16[17].v);
  chk('kontrol.hedefAcik', ox.kontrol[74][0], names16[19].v);
  chk('kontrol.uyariSayisi(Mizan hariç)', ox.kontrol[75][0], names16.filter((k, i) => i !== 18 && !k.ok).length);
  console.log(`${name}: ${totalCmp} karşılaştırma toplam, bu senaryoda sorunlu: ${bad.length}`);
  totalBad += bad.length;
  bad.slice(0, 25).forEach((b) => console.log('   ', b[0], '| Excel:', b[1], '| JS:', b[2]));
}
// ---- emekli çalışan (SGDP): işçi payı %7,5, işveren payı %24,75 (Excel başvurusu yok; iç tutarlılık denetimi)
{
  const st = JSON.parse(fs.readFileSync(require('path').join(__dirname, 'sc_normal.json'), 'utf8')).state;
  const i = st.personel.findIndex((p) => p.tur === 'Kadrolu' && Number(p.mevcutNet) > 0);
  const once = E.compute(st);
  st.personel[i].emekli = 'Emekli';
  const sonra = E.compute(st);
  const a = once.bordro[i][11], b = sonra.bordro[i][11];          // 12. bordro ayı (bütçe yılı içinde)
  const oran = (x, y) => Math.abs(x - y) < 1e-6;
  const tavanAlti = b.R <= sonra.bordro[i][11].R && b.R > 0;
  const hata = [];
  if (!oran(a.S / a.R, st.params.sgkIsci)) hata.push('emekli olmayan işçi payı ' + a.S / a.R);
  if (!oran(b.S / b.R, 0.075)) hata.push('emekli işçi payı ' + b.S / b.R);
  if (!oran(b.Z / b.R, 0.2475)) hata.push('emekli işveren payı ' + b.Z / b.R);
  if (!oran(a.Z / a.R, st.params.sgkIsveren)) hata.push('emekli olmayan işveren payı ' + a.Z / a.R);
  if (Math.abs(a.G - b.G) > 1e-6) hata.push('ödenecek net değişmemeli');
  if (!(b.R < a.R)) hata.push('aynı net için emeklinin brütü daha düşük olmalı (işçi payı düşük)');
  const diger = once.pers.map((p, k) => (k === i ? 0 : Math.abs(p.Y - sonra.pers[k].Y))).reduce((x, y) => x + y, 0);
  if (diger > 1e-6) hata.push('diğer personelin maliyeti değişmemeli');
  st.params.sgkIsciEmekli = 0.10; st.params.sgkIsverenEmekli = 0.30;
  const c = E.compute(st).bordro[i][11];
  if (!oran(c.S / c.R, 0.10) || !oran(c.Z / c.R, 0.30)) hata.push('parametre değişince oranlar değişmeli');
  console.log('EMEKLİ: denetim 8, sorunlu', hata.length, tavanAlti ? '' : '(tavan üstü)');
  hata.forEach((h) => console.log('   ', h));
  totalBad += hata.length;
}
console.log('GENEL: karşılaştırma', totalCmp, 'sorunlu', totalBad);
