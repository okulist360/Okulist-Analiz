// ================================================================ İsteğe bağlı iki kutu (istek 26.12.2026, V.1.2)
// 1) Fiyatlar › “Sınıfa özel indirim oranı gir”: S.ucret.indSinif = { acik, oran[9]: { d0…d4, sadakat, kardesIndirim, personelIndirim, idariIndirim, finansalOran } }
// 2) Norm Kadro › “Anasınıfını yaş gruplarına ayır (4 – 5 – 6 yaş)”: S.norm.yas = { acik, sube[3], duz[3], ozel[3], native[3], yedek[3] }
// karar İkisi de kapalı gelir;
// kapalıyken ekranda yalnız kutunun kendisi görünür ve hesap bu alanları okumaz (engine.js indirimOran, plan.yas). Kapatınca yazılan değerler saklanır.
const YASLAR = ['4 yaş', '5 yaş', '6 yaş'];
const ozelSurumNotu = '<p class="sub noprint ozelSurum">Bu değerler Okulist’in önceki sürümünde (V.1.1.9 ve öncesi) hesaba girmez.</p>';
const ozelDolu = (x) => (x && typeof x === 'object' ? Object.keys(x).some((k) => ozelDolu(x[k])) : !E.blank(x));
const OZEL_KAPAT = 'Girdiğiniz sınıfa özel değerler hesaptan çıkar, rakamlar değişir. Değerler silinmez; kutuyu yeniden işaretlerseniz geri gelir. Kapatılsın mı?';
// Kapanan bölümün kutuları ekranda yoktur: sınır ve okunamayan değer kaydı da kalmaz (görünmeyen kutu hesabı durdurmasın)
function ozelIzSil(re) { Object.keys(SINIR).forEach((p) => { if (re.test(p)) delete SINIR[p]; }); const d = S.ui && S.ui.okunamadi; if (d) Object.keys(d).forEach((p) => { if (re.test(p)) delete d[p]; }); }
function ozelNormalize(s) {        // kayıttan gelen alanların biçimi; alan yoksa eklenmez
  const nesne = (x) => (x && typeof x === 'object' && !Array.isArray(x) ? x : {}), dizi = (x, n, f) => Array.from({ length: n }, (_, i) => f((Array.isArray(x) ? x : [])[i]));
  const u = s.ucret && s.ucret.indSinif, y = s.norm && s.norm.yas, sayi = (v) => (typeof v === 'number' && isFinite(v) ? v : null);
  if (u !== undefined && s.ucret) s.ucret.indSinif = Object.assign({}, nesne(u), { acik: E.N(nesne(u).acik) === 1 ? 1 : 0, oran: dizi(nesne(u).oran, 9, nesne) });
  if (y !== undefined && s.norm) { const n = nesne(y); s.norm.yas = Object.assign({}, n, { acik: E.N(n.acik) === 1 ? 1 : 0, sube: dizi(n.sube, 3, sayi), duz: dizi(n.duz, 3, nesne), ozel: dizi(n.ozel, 3, nesne), native: dizi(n.native, 3, sayi), yedek: dizi(n.yedek, 3, nesne) }); }
  return s;
}
const ozelGozdenHtml = (o, ne, act) => (o && E.N(o.gozden) === 1 ? `<div class="msg i">${ne} önceki yıldan taşındı; gözden geçirin. <button class="btn sm noprint" data-act="${act}">Gözden geçirdim</button></div>` : '');

// ---------------------------------------------------------------- 1) sınıfa özel indirim oranı
const IND_KALEM = [0, 1, 2, 3, 4].map((d) => ['d' + d, `${d + 1}. kayıt dönemi`, `params.donem.${d}.indirim`]).concat([['sadakat', 'Sadakat', 'params.sadakat'], ['kardesIndirim', 'Kardeş', 'params.kardesIndirim'],
  ['personelIndirim', 'Okul personeli çocuğu', 'params.personelIndirim'], ['idariIndirim', 'İdari personel çocuğu', 'params.idariIndirim'], ['finansalOran', 'Peşin', 'params.finansalOran']]);
const indAcik = () => !!(S.ucret.indSinif && E.N(S.ucret.indSinif.acik) === 1);
const indOran = (i, k) => { const o = E.indirimOran(S, i); return /^d\d$/.test(k) ? o.donem[Number(k.slice(1))] : o[k]; };
const indGenel = (k) => E.N(gp(S, IND_KALEM.find((x) => x[0] === k)[2]));
// sınıfın oranı Varsayımlar'dakinden farklı mı (aynı oran yazılmışsa liste bugünkü gibi görünür)
const indFarkli = (i, k) => indAcik() && Math.abs(indOran(i, k) - indGenel(k)) > 1e-9;
const indDegisir = (k) => indAcik() && S.ogr.some((_, i) => indFarkli(i, k));
// öğrencisi olan her sınıfta bu kalem için sınıfa özel oran yazılı mı (Varsayımlar'daki oran kullanılmıyor)
const indHepsiOzel = (k) => indAcik() && R.og.some((o) => o.R > 0) && S.ogr.every((_, i) => !(R.og[i].R > 0) || !E.blank(((S.ucret.indSinif.oran || [])[i] || {})[k]));
const indYaz = (v) => '%' + (E.N(v) * 100).toLocaleString('tr-TR', { maximumFractionDigits: 2 });
const indBaslik = (k) => (indDegisir(k) ? ' (sınıfa göre değişir)' : '');
const indHucre = (i, k) => (indFarkli(i, k) ? `<br><small class="ozelInd">${indYaz(indOran(i, k))}</small>` : '');
function indSinifHtml() {
  const kutu = `<label style="font-size:13.5px"><input type="checkbox" id="indSinifKutu"${indAcik() ? ' checked' : ''}> Sınıfa özel indirim oranı gir</label>`;
  if (!indAcik()) return `<div class="card noprint" id="indSinifKart">${kutu}</div>`;
  return `<div class="card" id="indSinifKart">${kutu}<div id="indSinifNot"></div>
<p class="sub">Boş kutu Varsayımlar’daki oranı kullanır (silik sayı). Yazılan oran yalnız o sınıfta Varsayımlar’ın yerine geçer; 0 yazarsanız o sınıfta bu indirim uygulanmaz. Kutuyu boşaltınca Varsayımlar’daki orana döner. Burs ve ücretsiz okuyan öğrenci bu tabloda yoktur.</p>
<div class="tw st sbt s1"><table id="tblIndSinif"><thead><tr><th>Sınıf</th>${IND_KALEM.map((x) => `<th class="inh">${x[1]}<br><small data-indgenel="${x[0]}"></small></th>`).join('')}</tr></thead><tbody>
${S.ogr.map((o, i) => `<tr><td class="l">${esc(o.ad)}</td>${IND_KALEM.map((x, c) => `<td class="inc">${inp(`ucret.indSinif.oran.${i}.${x[0]}`, 'pct', { g: 'isn', r: i, c, min: 0, max: 1 })}</td>`).join('')}</tr>`).join('')}</tbody></table></div>
${ozelSurumNotu}<p class="sub">Paket fiyatı program buluyorsa indirim oranı liste fiyatını da değiştirir; fiyatı ya da paket tutarını kendiniz yazdıysanız liste fiyatı aynı kalır, yalnız gelir değişir.</p>
<p class="sub">Okulist Kayıt kullanıyorsanız: bu oranı sözleşmede kullanmak için Kayıt ayarları › İndirimler’de aynı oranla ayrı bir kalem tanımlayın.</p>
<div class="row noprint"><button class="btn" data-act="ind-sinif-don">Hepsini varsayıma döndür</button></div></div>`;
}
function indSinifYaz() {
  if (!indAcik()) return;
  $$('[data-indgenel]').forEach((el) => { el.textContent = 'varsayım ' + indYaz(indGenel(el.dataset.indgenel)); });
  $$('#tblIndSinif input[data-path]').forEach((el) => {
    const m = el.dataset.path.match(/^ucret\.indSinif\.oran\.(\d+)\.(\w+)$/), i = Number(m[1]), g = indGenel(m[2]);
    el.placeholder = String(E.xround(g * 100, 2)).replace('.', ',');
    const ozel = !E.blank(gp(S, el.dataset.path)); el.classList.toggle('ozelOran', ozel);
    if (!el.classList.contains('bad')) el.title = ozel ? `${S.ogr[i].ad}: Varsayımlar’daki oran ${indYaz(g)}. Boşaltınca o orana döner.` : '';
  });
  const n = $('#indSinifNot'); if (n) n.innerHTML = ozelGozdenHtml(S.ucret.indSinif, 'Sınıfa özel indirim oranları', 'ind-sinif-gozden');
}
function indSinifAc(ac) {
  const x = S.ucret.indSinif || {}, y = window.scrollY;
  if (!ac && ozelDolu(x.oran) && !confirm(OZEL_KAPAT)) { const el = $('#indSinifKutu'); if (el) el.checked = true; return; }
  S.ucret.indSinif = Object.assign({}, x, { acik: ac ? 1 : 0 }); ozelNormalize(S);
  if (!ac) ozelIzSil(/^ucret\.indSinif\./);
  $('#v-fiyat').innerHTML = viewFiyat(); touch(); try { window.scrollTo(0, y); } catch (e) { /* yok */ }
}
ACT['ind-sinif-don'] = () => {
  if (!ozelDolu(S.ucret.indSinif.oran) && !Object.keys((S.ui && S.ui.okunamadi) || {}).some((p) => /^ucret\.indSinif\./.test(p))) return;
  if (!confirm('Sınıfa özel yazdığınız bütün oranlar silinecek ve Varsayımlar’daki oranlar kullanılacak; rakamlar değişir. Devam edilsin mi?')) return;
  S.ucret.indSinif.oran = S.ogr.map(() => ({})); ozelIzSil(/^ucret\.indSinif\./); $('#v-fiyat').innerHTML = viewFiyat(); touch();
};
ACT['ind-sinif-gozden'] = () => { delete S.ucret.indSinif.gozden; touch(); };
// indirimin maliyeti ölçülürken (Yönetim Özeti) sınıfa özel oranı da kaldırır
function indOzelSil(s, kalem) { const x = s.ucret.indSinif; if (x && Array.isArray(x.oran)) x.oran.forEach((o) => { if (o) kalem.forEach((k) => { delete o[k]; }); }); }
// CSV: sınıfa göre değişen oranlar listenin altında
function indCsv() {
  if (!IND_KALEM.slice(0, 5).some((x) => indDegisir(x[0]))) return [];
  return [[], ['Sınıfa göre değişen erken kayıt indirimi'], ['Sınıf'].concat(IND_KALEM.slice(0, 5).map((x, d) => `${d + 1}. dönem`))]
    .concat(S.ogr.map((o, i) => [o.ad].concat(IND_KALEM.slice(0, 5).map((x) => indYaz(indOran(i, x[0]))))));
}
const tavanOzelNotu = () => (indAcik() && S.ogr.some((_, i) => i > 0 && ['d0', 'd1', 'd2', 'd3', 'd4', 'sadakat'].some((k) => indFarkli(i, k))) ? 'Sınıfa özel indirim oranı yazılan sınıfta bu yılki fiyata sınıfın oranı, geçen yılki sözleşme ücretine Varsayımlar’daki oran uygulanır.' : '');

// ---------------------------------------------------------------- 2) Anasınıfı yaş grupları
const yasAcik = () => !!(S.norm.yas && E.N(S.norm.yas.acik) === 1);
const yasEtkinMi = () => !!(R.plan && R.plan.yasEtkin);
const yasAd = (a) => `${S.ogr[0] ? S.ogr[0].ad : 'Anasınıfı'} ${YASLAR[a]}`;
// ders tablosunun sınıf sütunları: ayrım kapalıyken 0–8, açıkken 0 yerine üç yaş (y0, y1, y2)
const dersKol = () => (yasAcik() ? ['y0', 'y1', 'y2', 1, 2, 3, 4, 5, 6, 7, 8] : S.ogr.map((_, j) => j));
const yasNo = (k) => (typeof k === 'string' && k.charAt(0) === 'y' ? Number(k.slice(1)) : -1);
const kolSinif = (k) => (yasNo(k) >= 0 ? 0 : Number(k));
const kolPlan = (k) => (yasNo(k) >= 0 ? `plan.yas.${yasNo(k)}` : null);
const kolYol = (alan, k) => (yasNo(k) >= 0 ? `norm.yas.${alan}.${yasNo(k)}` : `norm.plan.${alan}.${k}`);
const kolAd = (k) => (yasNo(k) >= 0 ? yasAd(yasNo(k)) : (S.ogr[k] ? S.ogr[k].ad : k + '. sınıf'));
// sütunun plan sonucu (eff, fark, sinir, toplam, durum, nativeFazla, saat)
const kolSonuc = (k) => { const a = yasNo(k), p = R.plan; if (!p) return null; if (a >= 0) return p.yas ? p.yas[a] : null; return { eff: p.eff[k], fark: p.fark[k], sinir: p.sinir[k], toplam: p.toplam[k], durum: p.durum[k], ad: p.ad[k], nativeFazla: p.nativeFazla && p.nativeFazla[k] }; };
// kutunun yolundan sütun (norm.plan.duz.<j>.<r> / norm.yas.duz.<a>.<r>, norm.native.saat.<j> / norm.yas.native.<a>)
const yolKol = (p) => { const x = p.split('.'); return x[1] === 'yas' ? 'y' + x[3] : Number(x[3]); };
const yasKutusu = () => `<label class="noprint" style="font-size:13px"><input type="checkbox" id="yasKutu"${yasAcik() ? ' checked' : ''}> Anasınıfını yaş gruplarına ayır (4 – 5 – 6 yaş)</label>`;
const yasSubeFarki = () => (yasEtkinMi() ? R.plan.yasSube - E.N(R.og[0].sube) : 0);
const yasBosYas = () => (yasEtkinMi() ? YASLAR.filter((_, a) => E.blank(S.norm.yas.sube[a])) : []);
function yasNotHtml() {
  if (!yasAcik()) return '';
  const g = ozelGozdenHtml(S.norm.yas, 'Anasınıfı yaş gruplarının saatleri ve şubeleri', 'yas-gozden');
  if (!yasEtkinMi()) return g + '<p class="sub" id="yasBilgi" style="color:#6b7280">Yaş şubesi girilmedi, hesap Anasınıfı toplamıyla yapılıyor.</p>';
  const f = yasSubeFarki(), b = yasBosYas(), u = [];
  if (b.length) u.push(`${b.join(' ve ')} için şube yazılmadı, 0 şube sayılıyor.`);
  if (Math.abs(f) > 1e-9) u.push(`Yaş şubelerinin toplamı ${fmt(R.plan.yasSube, 'num')}, Öğrenci sayfasındaki ${esc(S.ogr[0].ad)} şubesi ${fmt(E.N(R.og[0].sube), 'num')}. Norm saati yaş şubeleriyle hesaplanıyor.`);
  return g + (u.length ? `<div class="msg w" id="yasUyari">⚠ ${u.join(' ')}</div>` : '');
}
function yasKontrol(add) {
  if (!yasEtkinMi()) return;
  add('Anasınıfı yaş şubelerinin toplamı Öğrenci sayfasındaki Anasınıfı şubesini tutmuyor (Norm Kadro) – norm saati yaş şubeleriyle hesaplanıyor', Math.abs(yasSubeFarki()) > 1e-9 ? 1 : 0);
  add('Anasınıfı yaş ayrımında şubesi yazılmamış yaş grubu – 0 şube sayılıyor (Norm Kadro)', yasBosYas().length);
}
function yasDurumlari() {      // “⚠ Sınır dışı ders var” yerine ders ve aralık (sinirDisiDersler ile aynı yazım)
  if (!R.plan.yas) return;
  R.plan.yas.forEach((x, a) => { if (x.sinirDisi > 0) x.durum = sinirDisiYaz(yasAd(a), x) || x.durum; });
  if (R.plan.yasEtkin) { const x = R.plan.yas.find((y) => y.sube > 0 && y.durum.charAt(0) === '⚠'); if (x) R.plan.durum[0] = x.durum; }
}
// Eğitim Birimi ortak saatlerinden farklı hücreler (ekran, paylaşım dosyası); üç yaşta aynı olan fark bir kez, Anasınıfı adıyla
function ortakFarklar() {
  const L = [], p = R.plan; if (!p) return L;
  const ekle = (ad, fs) => fs.forEach((f) => L.push({ ad, f })), an = (f) => [f.r, f.belge, f.deger].join('|');
  if (p.yas) {
    const ortak = p.yas[0].fark.filter((f) => [1, 2].every((a) => p.yas[a].fark.some((g) => an(g) === an(f))));
    ekle(S.ogr[0].ad, ortak); p.yas.forEach((x, a) => ekle(yasAd(a), x.fark.filter((f) => !ortak.some((g) => an(g) === an(f)))));
  } else ekle(S.ogr[0].ad, p.fark[0]);
  for (let j = 1; j < p.fark.length; j++) ekle(S.ogr[j] ? S.ogr[j].ad : j + '. sınıf', p.fark[j]);
  return L;
}
const ortakFarkYaz = (x) => `${esc(x.ad)} – ${esc(PLAN_LIB_DATA.courses[x.f.r])}: ortak ${esc(x.f.belge)} → ${fmt(x.f.deger, 'd1').replace(/,0$/, '')} saat`;
function yasAc(ac) {
  const x = S.norm.yas || {}, y = window.scrollY, dolu = ['sube', 'duz', 'ozel', 'native', 'yedek'].some((k) => ozelDolu(x[k]));
  if (!ac && dolu && !confirm(OZEL_KAPAT.replace('sınıfa özel değerler', 'yaş gruplarına özel değerler'))) { const el = $('#yasKutu'); if (el) el.checked = true; return; }
  S.norm.yas = Object.assign({}, x, { acik: ac ? 1 : 0 }); ozelNormalize(S);
  if (!ac) ozelIzSil(/^norm\.yas\.|^turk\.y/);
  $('#v-norm').innerHTML = viewNorm(); fillAllGorev(); touch(); try { window.scrollTo(0, y); } catch (e) { /* yok */ }
}
ACT['yas-gozden'] = () => { delete S.norm.yas.gozden; touch(); };
document.addEventListener('change', (e) => { const id = e.target && e.target.id; if (id === 'indSinifKutu') indSinifAc(e.target.checked); else if (id === 'yasKutu') yasAc(e.target.checked); });

// ---- norm kadro dosyası (dışarı / içeri al): ayrım açıksa dosya sürümü 2'dir; yaş gruplarını bilmeyen önceki sürüm dosyayı yarım almaz, reddeder
const yasDosyaVeri = () => (yasAcik() ? { yas: ozelNormalize({ norm: { yas: clone(S.norm.yas) } }).norm.yas } : {});
function yasDosyaDenetle(y, H) {
  if (y === undefined || y === null) return;
  const saat = (v, u) => v === null || v === undefined || (typeof v === 'number' && isFinite(v) && v >= 0 && v <= u), uc = (x) => Array.isArray(x) && x.length === 3;
  if (typeof y !== 'object' || !uc(y.sube) || !y.sube.every((v) => saat(v, 100)) || !uc(y.native) || !y.native.every((v) => saat(v, 40))
    || !['duz', 'ozel', 'yedek'].every((k) => uc(y[k]) && y[k].every((d) => d && typeof d === 'object' && !Array.isArray(d) && Object.keys(d).every((r) => /^\d+$/.test(r) && saat(d[r], 40))))) H('Anasınıfı yaş gruplarının bilgisi okunamadı.');
}
function yasDosyaYaz(s, o) {
  if (o.yas) { s.norm.yas = Object.assign(clone(o.yas), { acik: 1 }); delete s.norm.yas.gozden; } else if (s.norm.yas) s.norm.yas.acik = 0;      // dosyada ayrım yoksa kapanır; yazılı değerler saklanır
}
function yasFarkOzeti(s0, r0, s1, r1) {
  const a0 = r0.plan.yas, a1 = r1.plan.yas, sb = (s) => s.norm.yas.sube.map((v) => (E.blank(v) ? '–' : fmt(v, 'num'))).join(' / ');
  if (!a0 && !a1) return [];
  if (!a0) return [`• Anasınıfı yaş gruplarına ayrılır (4 – 5 – 6 yaş şubesi: ${sb(s1)})`];
  if (!a1) return ['• Anasınıfı yaş ayrımı kapanır (yazılmış değerler saklanır)'];
  const L = []; if (sb(s0) !== sb(s1)) L.push(`• Anasınıfı yaş şubeleri: ${sb(s0)} → ${sb(s1)}`);
  const n = a0.reduce((t, x, a) => t + x.saat.filter((v, i) => v !== a1[a].saat[i]).length, 0); if (n) L.push(`• Anasınıfı yaş gruplarının ders saatleri: ${n} hücre değişir`);
  return L;
}
