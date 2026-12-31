// ---------------------------------------------------------------- Fiyatlar ve Özet
// Akış: Varsayımlar → Öğrenci → Norm Kadro → Personel → Fiyatlar → Özet. Fiyat, geçen yıl MEBBİS'e bildirilen ücretin MEB tavanından
// gelir (fiyat kuralı 'mebbis'); kâr / zarar sonuçtur. Eski ekranlar (Fiyat Politikası, Sonuç) Ayrıntılar'da durur.
const QA = (s, r) => Array.from((r || document).querySelectorAll(s));
const EVET = (v, vars) => (E.blank(v) ? vars : E.N(v) === 1);
// Adlar: 'mebbis' = Ücret Esaslı Kayıt Belirleme Çalışması; 'paket' / 'kademe' = Maliyet Esaslı Kayıt Belirleme Çalışması
const KIP_AD = { mebbis: 'Ücret Esaslı Kayıt Belirleme Çalışması', paket: 'Maliyet Esaslı Kayıt Belirleme Çalışması (tek paket fiyat)', kademe: 'Maliyet Esaslı Kayıt Belirleme Çalışması (kademe bazında, eski yöntem)' };
function viewFiyat() {
  const CL = ['Eğitim', 'Etüt', 'Takviye ders', 'Yemek', 'Kitap-kırtasiye'];
  const ilan = `<div class="tw"><table><thead><tr><th>Sınıf</th><th>Kademe</th>${CL.map((c) => th(c, 'inh')).join('')}</tr></thead><tbody>${S.ogr.map((o, i) => `<tr><td class="l">${esc(o.ad)}</td><td>${esc(o.kademe)}</td>${[0, 1, 2, 3, 4].map((j) => `<td class="inc">${inp(`ucret.ilan.${i}.${j}`, 'num', { g: 'fil', r: i, c: j })}</td>`).join('')}</tr>`).join('')}</tbody></table></div>`;
  const kr = (i, c, k) => `<td class="inc">${inp(`ucret.karar.${i}.${c}`, 'num', { g: 'fkr', r: i, c: k })}</td>`;
  const fiyat = `<div class="tw st sbt s1"><table id="tblFiyat"><thead><tr><th rowspan="2">Sınıf</th><th rowspan="2">Öğrenci</th><th colspan="2">Eğitim</th><th colspan="2">Etüt</th><th colspan="2">Takviye ders</th><th>Yemek</th><th colspan="2">Kitap-kırtasiye</th><th rowspan="2">Eğitim + Etüt + Yemek</th><th rowspan="2">Geçen yıla göre artış</th><th rowspan="2">Durum</th></tr>
<tr><th>MEB tavanı</th><th class="inh">Fiyat</th><th>MEB tavanı</th><th class="inh">Fiyat</th><th>MEB tavanı</th><th class="inh">Fiyat</th><th class="inh">Fiyat</th><th class="inh">İlan fiyatı</th><th class="inh">Uygulama fiyatı</th></tr></thead><tbody>
${S.ogr.map((o, i) => `<tr><td class="l">${esc(o.ad)}</td><td class="n o">${outc(`motor.${i}.D`)}</td><td class="n o">${outc(`motor.${i}.K`, 'z')}</td>${kr(i, 0, 0)}<td class="n o">${outc(`motor.${i}.U`, 'z')}</td>${kr(i, 1, 1)}<td class="n o">${outc(`motor.${i}.AB`, 'z')}</td>${kr(i, 2, 2)}${kr(i, 3, 3)}${kr(i, 4, 4)}<td class="inc">${inp(`ucret.kitapUyg.${i}`, 'num', { g: 'fkr', r: i, c: 5 })}</td><td class="n" data-fp="${i}"></td><td class="n o" data-fa="${i}"></td><td class="l" data-fd="${i}" style="font-size:12px;white-space:normal"></td></tr>`).join('')}
</tbody></table></div>`;
  const en = [[1, 'Evet'], [0, 'Hayır']];
  return `<div class="card" id="fiyatKip"><h2>Çalışma türü – fiyatlar nasıl belirlenir?</h2>
<div class="fld"><label>Çalışma türü</label>${sel('params.fiyatKurali', [['mebbis', 'Ücret Esaslı – geçen yıl MEBBİS fiyatı + resmî artış (MEB tavanı)'], ['paket', 'Maliyet Esaslı – tek paket fiyat (maliyet + hedef kâr)'], ['kademe', 'Maliyet Esaslı – kademe bazında (eski yöntem)']])}<span class="unit"></span></div>
<div class="mebbis-ayar"><div class="fld"><label>Kademe içinde aynı fiyat</label>${sel('params.kademeAyni', [[0, 'Hayır – her sınıf kendi MEB tavanından'], [1, 'Evet – kademede eğitim + etüt aynı (en düşük tavana göre)']], { t: 'sel-n' })}<span class="unit"></span></div>
<div class="fld"><label>Kitap-kırtasiye uygulama oranı</label>${inp('params.kitapUygulamaOran', 'pct', { min: 0, max: 1 })}<span class="unit" title="İlan fiyatı MEB tavanıdır (listede ve sözleşmede bu). Gelir, ilan × bu oran üzerinden hesaplanır; boşsa maliyet + kâr. Sınıf bazında tutar yazmak için tablodaki Kitap uygulama fiyatı sütununu kullanın.">?</span><div class="sub kitapBosNot"></div></div></div>
<div id="fiyatKipNot"></div></div>
<div class="card"><h2>1. Geçen yıl MEBBİS'e bildirilen ücretler (giriş)</h2>
<p class="sub">MEB tavanının dayanağıdır. Giriş sınıflarında (Ana sınıfı, 1., 5.) kendi geçen yıl ücreti, devam sınıflarında bir alt sınıfın geçen yıl ücreti esas alınır. Geçen yıl bildirilmeyen (boş / 0) kalemde tavan yoktur.</p>${ilan}</div>
<div class="card"><h2>2. Bu yılın fiyatları (KDV dahil, yıllık)</h2>
<p class="sub" id="fiyatOran"></p>${fiyat}<div id="fiyatBilgi"></div>
<p class="sub">Yeşil kutu boşsa program gri yazan fiyatı uygular. Kendi fiyatınızı yazabilirsiniz; <b>MEB tavanının üstüne yazılan fiyat tavana indirilir</b>. Yemeğin MEB tavanı yoktur. Kitap-kırtasiyede ilan fiyatı listede ve sözleşmede görünen fiyattır.</p>
<div class="row noprint"><button class="btn" data-act="fiyat-temizle">Yazdığım fiyatları sil (programın fiyatlarına dön)</button><a class="lnk" data-go="sonuc">Özet – kâr / zarar ▸</a><a class="lnk" data-go="ucret">Ayrıntılı hesap (Fiyat Politikası) ▸</a></div></div>
${indSinifHtml()}<div class="card" id="ucretListe"><h2>3. Ücret listesi – uygulama fiyatları (kayıt dönemlerine göre)</h2>
<div class="grid2"><div>
<div class="fld"><label>Erken kayıt indirimi etüde uygulansın mı?</label>${sel('params.erkenEtut', en, { t: 'sel-n' })}<span class="unit"></span></div>
<div class="fld"><label>Erken kayıt indirimi yemeğe uygulansın mı?</label>${sel('params.erkenYemek', en, { t: 'sel-n' })}<span class="unit"></span></div>
</div><div>
<div class="fld"><label>Etüt listede gösterilsin mi?</label>${sel('params.listeEtut', en, { t: 'sel-n' })}<span class="unit"></span></div>
<div class="fld"><label>Yemek listede gösterilsin mi?</label>${sel('params.listeYemek', en, { t: 'sel-n' })}<span class="unit"></span></div>
<div class="fld"><label>Takviye ders listede gösterilsin mi?</label>${sel('params.listeTakviye', en, { t: 'sel-n' })}<span class="unit"></span></div>
<div class="fld"><label>Kitap-kırtasiye listede gösterilsin mi?</label>${sel('params.listeKitap', en, { t: 'sel-n' })}<span class="unit"></span></div>
</div></div>
<style>.ul-bas{display:none}#r-ucretliste .ul-blok{break-inside:avoid;page-break-inside:avoid}
@page ul{size:A4 landscape;margin:12mm}
@media print{body.print-ul #v-fiyat{display:block!important;page:ul}body.print-ul #v-fiyat>*{display:none!important}body.print-ul #v-fiyat>#ucretListe{display:block!important}
body.print-ul #ucretListe>*{display:none!important}body.print-ul #ucretListe>#r-ucretliste{display:block!important}body.print-ul .ul-bas{display:block;text-align:center;margin:0 0 8px}body.print-ul .ul-bas h1{font-size:18px;margin:0 0 2px;color:#000}
body.print-ul .telif{display:none!important}body.print-ul #r-ucretliste table{width:100%;font-size:12px}body.print-ul #r-ucretliste h3{margin:10px 0 4px}}</style>
<p class="sub">Erken kayıt indirimi eğitim ücretine her zaman uygulanır; etüt ve yemek için seçim sizindir ve <b>bütçeyi değiştirir</b>. “Listede gösterilsin mi” seçimi yalnız aşağıdaki listeyi değiştirir, bütçeyi değiştirmez. Takviye ders (yalnız takviye uygulanan sınıfta) ve kitap-kırtasiye (<b>uygulama fiyatı</b>) listeye indirimsiz eklenir. Sadakat indirimi kayıt yenileyen öğrencinin eğitim ve etüt ücretine uygulanır. Kayıt dönemleri ve oranları <a class="lnk" data-go="varsayim">Varsayımlar</a>’dadır.</p>
<div class="row noprint"><button class="btn pri" data-act="print-ul">Ücret listesini yazdır / PDF</button></div>
<div id="r-ucretliste"></div></div>`;
}
// Aynı öğrenci değişimi plana işlense çıkacak sonuç (Senaryolar'daki not; Hızlı deneme ile aynı hesap)
// Özet'teki hedef satırı: öğrenci artışı kararı verilmemiş kayıtlı çalışmada bu satır da önceki tanımıyla kalır (toplam gider × hedef kâr oranı; V.1.2)
function hedefSonuc() {
  if (hedefYeni(S.params)) return R.hedef;
  const t = R.ozet.topGider * E.N(S.params.hedefMarj);
  return { tutar: t, fark: R.ozet.vok - t, oran: R.ozet.topGider === 0 ? 0 : t / R.ozet.topGider, bilgi: R.hedef.bilgi };
}
function ogrUygulaSonuc(og) {
  const asil = S; let r;
  try { S = E.clone(S); denemeYaz({ u: null, ma: 0, og, R2: R, tik: [], hepsi: true }); r = E.compute(S); } finally { S = asil; }
  return { kar: r.ozet.vok, ogr: r.ogrToplam };
}
// Dönem fiyatı tek işlevden (V.1.2): Fiyatlar sayfasındaki liste ile Veli Ücret Listesi / CSV aynı kuralı kullanır. Eğitime her zaman; etüde ve yemeğe
//  seçimine göre (boş = etüt evet, yemek hayır)
function donemKalemi(eg, et, ye, d) {
  const eE = EVET(S.params.erkenEtut, true), eY = EVET(S.params.erkenYemek, false);
  return { egitim: eg * (1 - d), etut: et * (eE ? 1 - d : 1), yemek: ye * (eY ? 1 - d : 1) };
}
// kayıt dönemine göre uygulama fiyatı (liste, KDV dahil): yeni kayıt / kayıt yenileme
function ucretListesi() {
  const P = S.params;
  const lE = EVET(P.listeEtut, true), lY = EVET(P.listeYemek, true), lT = EVET(P.listeTakviye, false), lK = EVET(P.listeKitap, false);
  return R.motor.map((o, i) => {
    const io = E.indirimOran(S, i), don = io.donem, sd = io.sadakat, eg = o.R, et = lE && o.E > 0 ? o.Y : 0, ye = lY ? o.AO : 0;
    // takviye (yalnız takviye alan öğrencisi olan sınıfta) ve kitap-kırtasiye uygulama fiyatı: erken kayıt / sadakat indirimi uygulanmaz
    const tak = lT && o.F > 0 ? E.N(o.AG) : 0, kit = lK ? E.N(o.AWu) : 0, ek = tak + kit;
    return { ad: o.A, ogr: o.D, liste: eg + et + ye + ek, takviye: tak, kitap: kit,
      yeni: don.map((d) => { const k = donemKalemi(eg, et, ye, d); return k.egitim + k.etut + k.yemek + ek; }),
      yen: don.map((d) => { const k = donemKalemi(eg, et, ye, d); return (k.egitim + k.etut) * (1 - sd) + k.yemek + ek; }) };
  });
}
// Kitap-kırtasiye iki listede iki ayrı tutardır (V.1.2): Veli Ücret Listesi ilan fiyatını (MEB tavanı), Fiyatlar'daki kayıt listesi uygulama fiyatını yazar
const kitapFarkHtml = () => (R.motor.some((o) => o.D > 0 && Math.abs(E.N(o.AWu) - E.N(o.AW)) >= 0.5) ? '<p class="sub noprint kitapFark">Kitap-kırtasiye: Veli Ücret Listesi’nde ve sözleşmede ilan fiyatı yazar; Fiyatlar sayfasındaki kayıt listesine kitap eklenirse uygulama fiyatı yazar. İki tutar bu yüzden farklıdır.</p>' : '');
function ucretListeHtml() {
  const P = S.params, L = ucretListesi(), lE = EVET(P.listeEtut, true), lY = EVET(P.listeYemek, true);
  const lT = EVET(P.listeTakviye, false), lK = EVET(P.listeKitap, false), takVar = lT && L.some((x) => x.takviye > 0);
  const bas = 'Eğitim' + (lE ? ' + Etüt' : '') + (lY ? ' + Yemek' : '') + (takVar ? ' + Takviye ders' : '') + (lK ? ' + Kitap-kırtasiye' : '');
  const tarih = (j) => { try { const b = j === 0 ? P.donem[0].bas : addDays(P.donem[j - 1].bit, 1), t = P.donem[j].bit; return b && t ? `<br><span style="font-weight:400">${fmtDate(b)} – ${fmtDate(t)}</span>` : ''; } catch (e) { return ''; } };
  const ekS = (takVar ? '<th>Takviye ders*</th>' : '') + (lK ? '<th>Kitap-kırtasiye*</th>' : '');
  const ekH = (x) => (takVar ? td(x.takviye > 0 ? F(x.takviye, 'int') : '–') : '') + (lK ? td(x.kitap > 0 ? F(x.kitap, 'int') : '–') : '');
  const dip = takVar || lK ? `<p class="sub" style="margin:2px 0 0">* ${[takVar ? 'Takviye ders yalnız uygulandığı sınıfta' : '', lK ? 'kitap-kırtasiye uygulama fiyatıyla' : ''].filter(Boolean).join(', ')} tutarlara dahildir; bu kalem${takVar && lK ? 'ler' : ''}e erken kayıt ve sadakat indirimi uygulanmaz.</p>` : '';
  const tablo = (id, ad, key, ek) => `<div class="ul-blok"><h3>${ad} – ${bas} ücret listesi${ek}</h3><div class="tw"><table id="${id}"><thead><tr><th>Sınıf</th>${ekS}<th>Liste fiyatı (toplam)</th>${P.donem.map((d, j) => `<th>${j + 1}. Kayıt Dönemi<br>%${F(E.N(d.indirim) * 100, 'd1')}${indBaslik('d' + j)}${tarih(j)}</th>`).join('')}</tr></thead><tbody>${L.map((x, i) => `<tr><td class="l">${esc(x.ad)}${key === 'yen' && indFarkli(i, 'sadakat') ? ` <small class="ozelInd">(sadakat ${indYaz(indOran(i, 'sadakat'))})</small>` : ''}</td>${ekH(x)}${td(`<b>${F(x.liste, 'int')}</b>`)}${x[key].map((v, j) => td(F(v, 'int') + indHucre(i, 'd' + j))).join('')}</tr>`).join('')}</tbody></table></div>${dip}</div>`;
  const yil = E.N(S.meta.butceYili);
  return `<div class="ul-bas"><h1>${esc(S.meta.okul || '')}</h1><div>${yil}-${String(yil + 1).slice(2)} Eğitim-Öğretim Yılı Ücret Listesi (KDV dahil, yıllık, TL)</div></div>${fiyatEksikHtml(true)}${lK ? kitapFarkHtml() : ''}` + tablo('tblListeYeni', 'YENİ KAYIT', 'yeni', '') + tablo('tblListeYen', 'KAYIT YENİLEME', 'yen', ` (sadakat indirimi %${F(E.N(P.sadakat) * 100, 'd1')}${indDegisir('sadakat') ? '; sınıfa göre değişir' : ''})`);
}
RENDER.fiyat = function () {
  $$('.kitapBosNot').forEach((el) => { el.textContent = kitapBosNot(); });
  const m = R.motor, P = S.params, kip = R.fiyatKurali, tf = E.N(P.tefeTufe);
  const not = $('#fiyatKipNot');
  if (not) not.innerHTML = kip === 'mebbis'
    ? `<p class="sub"><b>Ücret Esaslı Kayıt Belirleme Çalışması.</b> Eğitim, etüt, takviye ve kitap-kırtasiye <b>MEB tavanından</b>; yemek <b>geçen yıl fiyatı + enflasyon</b> (%${F(E.N(P.enflasyon) * 100, 'd1')}); geçen yıl fiyatı olmayan kalemde maliyet + hedef kâr. Fiyat kâr hedefinden türemez; kâr / zarar <a class="lnk" data-go="sonuc">Özet</a> sayfasında görünür.</p>`
    : `<div class="msg i">Bu çalışma <b>${KIP_AD[kip]}</b> kuralıyla hesaplanıyor; rakamlar kendiliğinden değişmez. Paket tutarı ve dağıtım ayarları <a class="lnk" data-go="ucret">Fiyat Politikası (ayrıntı)</a> sayfasındadır. Ücret Esaslı çalışmaya geçmek için yukarıdan “Ücret Esaslı”yı seçin.</div>`;
  const or = $('#fiyatOran');
  if (or) or.innerHTML = `MEB artış sınırı ((ÜFE + TÜFE) / 2 = %${F(tf * 100, 'd2')}): ara sınıf eğitim <b>%${F(tf * E.N(P.mebDevam) * 100, 'd2')}</b>, giriş sınıfı eğitim <b>%${F(tf * E.N(P.mebGiris) * 100, 'd2')}</b>, diğer kalemler <b>%${F(tf * E.N(P.mebDiger) * 100, 'd2')}</b>.`;
  QA('#tblFiyat input[data-path]').forEach((el) => {
    const mm = el.dataset.path.match(/^ucret\.karar\.(\d+)\.(\d)$/), o = mm && m[Number(mm[1])]; if (!o) return;
    const v = [o.R, o.E > 0 || o.U > 0 ? o.Y : 0, o.AG, o.AO, o.AW][Number(mm[2])];
    el.placeholder = v > 0 || Number.isNaN(v) ? F(v, 'int') : '';
  });
  QA('#tblFiyat input[data-path^="ucret.kitapUyg."]').forEach((el) => { const o = m[Number(el.dataset.path.split('.')[2])]; el.placeholder = o && kip !== 'kademe' && o.AWu > 0 ? F(o.AWu, 'int') : ''; });
  QA('#fiyatKip .mebbis-ayar').forEach((el) => { el.style.display = kip === 'mebbis' ? '' : 'none'; });
  const fb = $('#fiyatBilgi');
  if (fb) {
    const kayip = m.reduce((a, o) => a + (o.gelecekEtki || 0), 0), kalan = m.reduce((a, o) => a + (o.tavanKalan || 0) * o.D, 0), asan = m.filter((o) => o.D > 0 && o.yemekSinirAsim);
    fb.innerHTML = fiyatEksikHtml(true) + (kayip > 0.5 ? `<div class="msg e" id="tavanKayip">Eğitim ücreti tavanın altında belirlenen sınıflar var. Kullanılmayan tavan sonraki yıla taşınmaz: bu yıl ${F(kalan, 'int')} TL daha az liste geliri; <b>gelecek yılın MEB tavanı toplam ${F(kayip, 'int')} TL düşük</b> hesaplanır (öğrenci sayısıyla çarpılmış).</div>` : '')
      + (asan.length ? `<div class="msg e" id="yemekSinirUyari">Yemek ücreti, geçen yıl fiyatı × (1 + enflasyon ortalaması + 30 puan) sınırının üstünde: ${asan.map((o) => `${esc(o.A)} (${F(o.AO, 'int')} TL, sınır ${F(o.yemekSinir, 'int')} TL)`).join(', ')}.</div>` : '');
  }
  QA('#tblFiyat td[data-fp]').forEach((c) => { const o = m[Number(c.dataset.fp)]; c.innerHTML = `<b>${F(o.R + o.Y + o.AO, 'int')}</b>`; });
  QA('#tblFiyat td[data-fa]').forEach((c) => { const a = uclu(m[Number(c.dataset.fa)], Number(c.dataset.fa)).artis; c.textContent = a === '' ? '–' : F(a, 'pct'); });
  QA('#tblFiyat td[data-fd]').forEach((c) => {
    const i = Number(c.dataset.fd), o = m[i], d = [];
    if ((R.tavanKirpilan || []).some((t) => t.i === i)) d.push('Tavanı aşan fiyat tavana indirildi');
    if (o.ucretYok) d.push('Öğrencisi yok; ücret hesaplanmıyor');
    else if (o.K === 0) d.push(o.R > 0 ? 'Eğitimde tavan yok (geçen yıl fiyatı girilmemiş)' : 'Geçen yıl fiyatı girin');
    else if (Number.isNaN(o.R)) d.push('Ücret hesaplanamıyor: boş kutuyu girin');
    else if (o.R >= o.K) d.push('Eğitim tavanda');
    else d.push(`Eğitim tavanın ${F(o.K - o.R, 'int')} TL altında`);
    if (o.U > 0 && o.Y < o.U) d.push(`etüt tavanın ${F(o.U - o.Y, 'int')} TL altında`);
    if (o.D > 0 && o.AO > 0 && o.AO < (R.yemekMaliyet[o.kIdx] || 0) - 0.5) d.push('yemek maliyetin altında');
    if (o.D > 0 && o.yemekSinirAsim) d.push('yemek sınırın üstünde');
    c.textContent = d.join('; '); c.classList.toggle('amber', d.some((x) => /altında|üstünde|indirildi|girin/.test(x)));
  });
  indSinifYaz();
  const ul = $('#r-ucretliste'); if (ul) ul.innerHTML = ucretListeHtml();
};

// ---------------------------------------------------------------- Özet: kâr / zarar, hızlı deneme
function viewSonuc() {
  return `<div id="sn-ust"></div>
<style>#sn-yan>div{display:flex;flex-direction:column}#sn-yan>div>.card{flex:1 1 auto}#denemeKart .dsatir{margin:3px 0}#denemeKart .tiksatir label{margin-right:12px;white-space:nowrap}#denemeKart .tiksatir input{vertical-align:-2px;margin-right:4px}</style>
<div id="sn-yan" style="display:flex;flex-wrap:wrap;gap:0 14px;align-items:stretch"><div style="flex:1 1 430px;min-width:0">
<div class="card" id="denemeKart"><h2>Hızlı deneme – “şöyle olsaydı?”</h2>
<p class="sub" style="margin:0 0 6px">Sürgüyü kaydırın (−%30 … +%30) ya da kutuya oranı yazın (azaltmak için eksi). Yalnız denemedir, verileriniz değişmez; beğenirseniz <b>Plana uygula</b>.</p>
${[['maas', 'Personel maaşları', -0.5, 1], ['ogr', 'Öğrenci sayısı', -0.9, 1], ['ucret', 'Kayıt ücreti', -0.9, 2]].map(([k, ad, mn, mx]) => `<div class="dsatir" style="display:flex;align-items:center;gap:12px"><label style="flex:0 0 130px">${ad}</label><input type="range" class="dsl" data-den="${k}" min="-30" max="30" step="1" value="${Math.max(-30, Math.min(30, Math.round(E.N((S.ui.deneme || {})[k]) * 100)))}" style="flex:1 1 auto;min-width:120px"><span style="flex:0 0 90px">${inp('ui.deneme.' + k, 'pct', { min: mn, max: mx })}</span><span class="unit">%</span></div>${k === 'maas' ? `<div class="tiksatir sub" style="margin:0 0 2px 142px">Uygulanacak sınıflar: ${S.params.sinif.map((s, i) => `<label><input type="checkbox" class="dsn" data-sn="${i}">${esc(s.ad)}</label>`).join('')}</div><div class="sub" id="maasBilgi" style="margin:0 0 6px 142px"></div>` : ''}`).join('')}
<div id="sn-deneme"></div></div>
</div><div id="sn-kalem" style="flex:1 1 430px;min-width:0"></div></div>
<div id="sn-alt"></div>`;
}
function denemeHesap() {
  const d = S.ui.deneme || {}, ma = E.N(d.maas), og = E.N(d.ogr), uc = E.N(d.ucret);
  if (!ma && !og && !uc) return null;
  if (ma && d.sinif && S.params.sinif.every((s, i) => E.N(d.sinif[i]) !== 1) && !og && !uc) return null;      // hiçbir sınıf seçili değil
  const S2 = E.clone(S), u = uc ? E.ucretDegistir(S, hamR(), uc, E.N(d.yemekAlt) === 1) : null;
  if (u) S2.ucret.karar = u.karar;
  const tik = S.params.sinif.map((s, i) => !d.sinif || E.N(d.sinif[i]) === 1), hepsi = tik.every((t) => t);
  if (ma && hepsi) S2.params.maasEk = E.N(S.params.maasEk) + ma;                                              // hepsi seçili: genel oran (sınıfı olmayan personel dahil)
  else if (ma) S2.params.maasEkSinif = S.params.sinif.map((s, i) => { const v = E.N((S.params.maasEkSinif || [])[i]) + (tik[i] ? ma : 0); return v === 0 ? null : v; });
  const R2 = E.compute(S2), sen = og ? R2.senaryoAt(og) : R2.senaryo.plan, x = { u, R2, sen, og, ma, uc, tik, hepsi };
  // rakamlar “Plana uygula”nın sonucudur (V.1.2): aynı değişiklik kopyaya yazılıp hesaplanır – önce senaryonun kısa hesabı gösteriliyordu,
  // uygulayınca kâr farklı çıkıyordu (öğrenci sınıflara tam sayı dağıtılır, giderler ve ücretler yeniden hesaplanır)
  const asil = S; let r;
  try { S = E.clone(S); denemeYaz(x); r = E.compute(S); } finally { S = asil; }
  const gider = r.ozet.topGider;
  return Object.assign(x, { ogr: r.ogrToplam, sube: r.subeToplam, gelir: r.ozet.topGelir, gider, kar: r.ozet.vok, oran: gider === 0 ? 0 : r.ozet.vok / gider });
}
function denemeHtml() {
  if (gecersizMi()) return '<p class="sub">Yukarıdaki eksikler giderilince deneme yapılabilir.</p>';
  const x = denemeHesap(), oz = R.ozet, p = R.senaryo.plan;
  if (!x) return '<p class="sub">Henüz deneme yok – yukarıya bir oran yazın.</p>';
  const pl = { ogr: p.ogr, sube: p.sube, gelir: p.net + p.diger, gider: p.degisken + p.sabit, kar: p.kar, oran: p.oran };
  const st = (ad, k, f) => `<tr class="${k === 'kar' ? 'tot' : ''}"><td class="l">${ad}</td>${td(F(pl[k], f))}${td(F(x[k], f))}<td class="n ${x[k] - pl[k] < -0.5 && k !== 'gider' ? 'redc' : ''}">${f === 'pct' ? F((x[k] - pl[k]) * 100, 'd1') + ' puan' : F(x[k] - pl[k], f)}</td></tr>`;
  let h = `<div class="tw"><table id="tblDeneme"><thead><tr><th>Kalem</th><th>Plan</th><th>Deneme</th><th>Fark</th></tr></thead><tbody>${st('Öğrenci', 'ogr', 'int')}${st('Şube', 'sube', 'int')}${st('Toplam gelir', 'gelir', 'int')}${st('Toplam gider', 'gider', 'int')}${st('KÂR / ZARAR (vergi öncesi)', 'kar', 'int')}${st('Kâr oranı (kâr ÷ gider)', 'oran', 'pct')}</tbody></table></div><p class="sub" id="denemeNot">Bu tablo, değişiklik plana uygulandığında oluşacak sonucu gösterir.</p>`;
  const not = [];
  if (x.og) not.push('Öğrenci sayısı her sınıfta aynı oranda değişir; şube açma / birleştirme Senaryolar’daki kuralla yapılır. <span id="denemeOgrNot">Bu deneme fiyat kararından önce içindir; plan baştan hesaplanır. Ücret ilanından sonra öğrenci sayısı değişirse <a class="lnk" data-go="senaryo">Senaryolar</a>’a bakın; orada ilan edilen ücretler sabit kalır.</span>');
  if (x.ma) not.push('Maaş oranı bütçe dönemindeki (Eylül–Ağustos) net maaşlara uygulanır; maaş asgari ücretin altına indirilmez.' + (x.hepsi ? '' : ` Yalnız seçili sınıflara uygulandı: ${S.params.sinif.filter((s, i) => x.tik[i]).map((s) => s.ad).join(', ') || 'hiçbiri'}.`));
  if (x.ma && !R.ekDers.bordro && R.ekDers.atolye > 0.5) not.push(`<span id="denemeAtolye">Atölye / kulüp ek ders gideri (${F(R.ekDers.atolye, 'int')} TL) maaş oranıyla değişmez; ek ders saat ücreti Varsayımlar’dadır.</span>`);
  if (x.ma && !x.uc && !x.og && Math.abs(x.gelir - pl.gelir) < 0.5) not.push(R.motor.every((o) => !(o.D > 0) || (o.K > 0 && o.R >= o.K - 0.5)) ? '<b>Ücretler MEB tavanında olduğu için maaş değişikliği geliri değiştirmez; yalnız gider ve kâr değişir.</b>' : '<b>Bu çalışmada ücretler maaşa göre değişmediği için gelir aynı kalır; yalnız gider ve kâr değişir.</b>');
  if (x.uc > 0) not.push('Artış sırası: eğitim (MEB tavanına kadar) → etüt (geçen yıl fiyatı girilmişse, tavanına kadar) → yemek.');
  if (x.uc < 0) not.push('Azaltma sırası: yemek → etüt → eğitim.');
  if (x.u) {
    const sn = x.u.sinif;
    h += `<div class="tw"><table id="tblDenemeFiyat"><thead><tr><th>Sınıf</th><th>Eğitim</th><th>Etüt</th><th>Yemek</th><th>Toplam</th><th>Önceki toplam</th></tr></thead><tbody>${sn.map((s) => `<tr><td class="l">${esc(s.ad)}</td>${td(F(s.egitim, 'int'))}${td(F(s.etut, 'z'))}<td class="n ${s.maliyetAlti ? 'redc' : ''}">${F(s.yemek, 'int')}</td>${td(`<b>${F(s.egitim + s.etut + s.yemek, 'int')}</b>`)}${td(F(s.egitim0 + s.etut0 + s.yemek0, 'int'))}</tr>`).join('')}</tbody></table></div>`;
    if (x.u.soru) h += `<div class="msg e" id="yemekSoru">⚠ Bu indirimle yemek ücreti <b>yemek maliyetinin altına</b> inmesi gerekiyor (${sn.filter((s) => s.tabanda).map((s) => esc(s.ad)).join(', ')}). Şu an yemek maliyette tutuldu, kalan indirim etüt ve eğitimden yapıldı. Hangisini istersiniz? <div class="row"><button class="btn" data-act="deneme-yemek-alt">Yemek maliyetin altına insin</button><button class="btn pri" data-act="deneme-yemek-taban">Yemek maliyette kalsın (böyle kalsın)</button></div></div>`;
    else if (E.N(S.ui.deneme.yemekAlt) === 1 && sn.some((s) => s.maliyetAlti)) h += `<div class="msg e">⚠ Seçiminizle yemek ücreti maliyetin altına indi (kırmızı). <a class="lnk" data-act="deneme-yemek-taban">Yemek maliyette kalsın ▸</a></div>`;
  }
  if (x.R2.fiyatKurali === 'mebbis') { const as = x.R2.motor.filter((o) => o.D > 0 && o.yemekSinirAsim && !(R.motor.find((p) => p.A === o.A) || {}).yemekSinirAsim); if (as.length) h += `<div class="msg e" id="denemeYemekSinir">⚠ Bu artışla yemek ücreti sınırı (geçen yıl × (1 + enflasyon ortalaması + 30 puan)) aşıyor: ${as.map((o) => `${esc(o.A)} (${F(o.AO, 'int')} TL, sınır ${F(o.yemekSinir, 'int')} TL)`).join(', ')}.</div>`; }
  return h + (not.length ? `<p class="sub">${not.join(' ')}</p>` : '') + `<div class="row noprint"><button class="btn pri" data-act="deneme-uygula">Plana uygula</button><button class="btn" data-act="deneme-sifirla">Denemeyi sıfırla</button></div>`;
}
// sürgü: değer S.ui.deneme'ye yazılır, yanındaki kutu güncellenir (kutuya yazılınca sürgü RENDER.sonuc'ta eşitlenir)
document.addEventListener('input', (e) => {
  const el = e.target; if (!el || !el.classList || !el.classList.contains('dsl')) return;
  const k = el.dataset.den, v = Number(el.value) / 100;
  S.ui.deneme[k] = v === 0 ? null : v;
  const kutu = $(`#denemeKart input[data-path="ui.deneme.${k}"]`); if (kutu) { kutu.value = dispBlur(S.ui.deneme[k], 'pct'); kutu.classList.remove('bad'); }
  touch();
});
document.addEventListener('change', (e) => {
  const el = e.target; if (!el || !el.classList || !el.classList.contains('dsn')) return;
  if (!Array.isArray(S.ui.deneme.sinif)) S.ui.deneme.sinif = S.params.sinif.map(() => 1);
  S.ui.deneme.sinif[Number(el.dataset.sn)] = el.checked ? 1 : 0;
  touch();
});
RENDER.sonuc = function () {
  QA('#denemeKart input.dsn').forEach((el) => { el.checked = !S.ui.deneme.sinif || E.N(S.ui.deneme.sinif[Number(el.dataset.sn)]) === 1; });
  const mb = $('#maasBilgi');
  if (mb) {   // plandaki maaş artış oranları (Varsayımlar › Personel maaş artışı) + varsa ek oran + deneme
    const dm = E.N(S.ui.deneme.maas), gen = E.N(S.params.maasEk);
    const yz = (v) => '%' + F(E.N(v) * 100, 'd1');
    mb.innerHTML = 'Plandaki maaş artışı (mevcut → ' + YIL(0) + ' net maaş; varsa ' + YIL(1) + ' Ocak zammı ayrıca): ' + S.params.sinif.map((s, i) => {
      const ek = gen + E.N((S.params.maasEkSinif || [])[i]), secili = !S.ui.deneme.sinif || E.N(S.ui.deneme.sinif[i]) === 1;
      return `${esc(s.ad.replace(/ person.*$/i, ''))} <b>${yz(R.derived.artisOran1[i])}</b>${typeof R.derived.artisOran[i] === 'number' ? ` + ${YIL(1)} Ocak <b>${yz(R.derived.artisOran[i])}</b>` : ''}${ek ? ` (ek oran ${yz(ek)})` : ''}${dm && secili ? ` → deneme <b>${dm > 0 ? '+' : '−'}${yz(Math.abs(dm))}</b>` : ''}`;
    }).join(' · ') + '.';
  }
  QA('#denemeKart input.dsl').forEach((el) => { if (el !== document.activeElement) el.value = String(Math.max(-30, Math.min(30, Math.round(E.N(S.ui.deneme[el.dataset.den]) * 100)))); });
  const oz = R.ozet, m = R.motor, P = S.params, dk = R.indirimDokum, kar = oz.vok;
  const kutu = (ad, v, cls, alt) => `<td style="text-align:center;padding:14px 10px"><div class="sub" style="margin:0">${ad}</div><div class="${cls || ''}" style="font-size:22px;font-weight:700">${v}</div>${alt ? `<div class="sub" style="margin:0;font-size:11.5px">${alt}</div>` : ''}</td>`;
  const ze = (R.gecersiz || []).map((x) => x.neden), hd = hedefSonuc(), tk = tahminiKalemler(), top5 = [...P.donem.map((d) => d.indirim)].map((x) => F(E.N(x) * 100, 'd1')).join(' / ');
  const oran = oz.topGider > 0 ? kar / oz.topGider : 0;
  $('#sn-ust').innerHTML = `<div class="card"><h2>${esc(S.meta.okul || 'Okul')} – kâr / zarar özeti (KDV hariç, yıllık)</h2>
<div class="tw"><table id="tblKpi"><tbody><tr>${kutu('Toplam gelir', ze.length ? '–' : F(oz.topGelir, 'int'), '', ze.length ? '' : `öğrenci ${F(oz.netOgr, 'int')} + diğer ${F(oz.diger, 'int')}`)}${kutu('Toplam gider', ze.length ? '–' : F(oz.topGider, 'int'), '', ze.length ? '' : `personel (bordro${R.ekDers.toplam > 0.5 ? ' + ek ders' : ''}) ${F(oz.personel, 'int')}${oz.normAcik > 0.5 ? ` + kadro açığı ${F(oz.normAcik, 'int')}` : ''} + işletme ${F(oz.isletme, 'int')}`)}${kutu(ze.length ? 'KÂR / ZARAR' : kar < 0 ? 'ZARAR' : 'KÂR', ze.length ? '–' : F(kar, 'int'), ze.length ? '' : kar < 0 ? 'redc' : 'okc', ze.length ? 'hesap tamamlanamıyor' : 'vergi öncesi')}${kutu('Kâr oranı', ze.length ? '–' : F(oran, 'pct'), ze.length ? '' : kar < 0 ? 'redc' : 'okc', 'kâr ÷ toplam gider')}${kutu('Öğrenci / şube', `${F(R.ogrToplam, 'int')} / ${F(R.subeToplam, 'int')}`, '', ze.length ? '' : `öğrenci başı kâr ${F(oz.perOgr(kar), 'int')}`)}</tr></tbody></table></div>${gecersizHtml()}
${tk.length ? `<div class="tw"><table id="tblTahmini"><thead><tr><th>Toplam giderin içindeki tahmini kalemler${R.ekDers.toplam > 0.5 ? ', ek ders' : ''} ve hazırlık ödeneği</th><th>Tutar (TL)</th></tr></thead><tbody>${tk.map(([a, v]) => `<tr><td class="l">${esc(a)}</td>${td(F(v, 'int'))}</tr>`).join('')}</tbody></table></div>` : ''}
${indirimOnaysiz() && oz.indirim < -0.5 ? `<div class="msg i" id="indirimNotu">${basOranKalem().length < IND_KALEM.length ? `${esc(basOranKalem().map((x) => x[1]).join(', '))} indiriminde programın başlangıç oranı kullanılıyor; indirimlerin tamamı geliri` : 'İndirimler programın başlangıç oranlarıyla hesaplanıyor ve geliri'} <b>${F(-oz.indirim, 'int')} TL</b> düşürüyor${basOranKalem().length < IND_KALEM.length ? '' : ` (kayıt dönemleri %${top5}; kayıt yenileme %${F(E.N(P.sadakat) * 100, 'd1')}; peşin %${F(E.N(P.finansalOran) * 100, 'd1')})`}. <a class="lnk" data-go="varsayim">Oranları gözden geçirin ▸</a></div>` : ''}${girisKontrolHtml()}
${oz.normAcik > 0.5 ? `<p class="sub" id="normBilgi">Giderin içinde henüz girilmemiş, planlanan personel var: <b>${[R.norm.top.N > 0.005 ? fmt(R.norm.top.N, 'num') + ' kişi' : '', R.norm.top.M > 0.005 ? fmt(R.norm.top.M, 'num') + ' haftalık ders saati' : ''].filter(Boolean).join(' ve ')}, ${F(oz.normAcik, 'int')} TL</b> (norm kadro açığı). <a class="lnk" data-go="norm">Norm Kadro ▸</a></p>` : ''}<p class="sub" id="hedefBilgi">${ze.length ? '' : `${hd.bilgi ? 'Bilgi: hedef' : 'Hedef'} kâr oranı %${F(hd.oran * 100, 'd1')} (Varsayımlar) – bu orana göre kâr ${F(hd.tutar, 'int')} TL olurdu; fark <b class="${hd.fark < -0.5 && !hd.bilgi ? 'redc' : ''}">${F(hd.fark, 'int')}</b> TL.${hd.bilgi ? ' Ücret Esaslı çalışmada fiyat MEB tavanından gelir; hedef fiyatı belirlemez, yalnız karşılaştırma içindir.' : ' Fark, MEB tavanı ya da elle yazılan fiyatlardan gelir.'}${basabasOgr() > 0 ? ` Başa baş öğrenci sayısı (kâr = 0): <b>${F(basabasOgr(), 'int')}</b>.` : ''}`}${R.fiyatKurali !== 'mebbis' ? ` Fiyat kuralı: ${KIP_AD[R.fiyatKurali]} (<a class="lnk" data-go="fiyat">Fiyatlar</a>).` : ''}</p></div>`;
  $('#sn-deneme').innerHTML = denemeHtml();
  // kalem bazında kâr / zarar
  const k = R.kalemKar || [], dg = R.derived.digerToplam || 0, tg = k.reduce((a, x) => a + x.gider, 0), tl = k.reduce((a, x) => a + x.gelir, 0) + dg;
  const ks = (ad, ge, gi) => `<tr><td class="l">${ad}</td>${td(F(ge, 'int'))}${td(F(gi, 'int'))}<td class="n ${ge - gi < -0.5 ? 'redc' : ''}">${F(ge - gi, 'int')}</td>${td(gi > 0 ? F((ge - gi) / gi, 'pct') : '–')}<td class="c ${ze.length || (Math.abs(ge) < 0.5 && Math.abs(gi) < 0.5) ? '' : ge - gi < -0.5 ? 's-bad' : 's-ok'}"><b>${ze.length || (Math.abs(ge) < 0.5 && Math.abs(gi) < 0.5) ? '–' : ge - gi < -0.5 ? 'ZARARDA' : 'KÂRDA'}</b></td></tr>`;
  const kalem = `<div class="card" id="kalemKarZarar"><h2>Hangi kalemde kârda, hangisinde zarardayız?</h2>
<div class="tw"><table><thead><tr><th>Kalem</th><th>Gelir</th><th>Gider</th><th>Kâr / zarar</th><th>Kâr ÷ gider</th><th>Durum</th></tr></thead><tbody>
${k.map((x) => ks(esc(x.kal === 'Eğitim' ? 'Eğitim ve etüt' : x.kal), x.gelir, x.gider)).join('')}${ks('Diğer gelirler (yaz okulu, kıyafet, servis vb.)', dg, 0)}
<tr class="tot"><td>TOPLAM</td>${td(F(tl, 'int'))}${td(F(tg, 'int'))}<td class="n ${tl - tg < -0.5 ? 'redc' : ''}">${F(tl - tg, 'int')}</td>${td(tg > 0 ? F((tl - tg) / tg, 'pct') : '–')}<td></td></tr></tbody></table></div>
<p class="sub">Gelirler indirimler ve KDV düştükten sonraki net tutardır. Giderler (personel, norm kadro açığı, işletme giderleri) kalemlere programın dağıtım kurallarıyla bölünür.</p></div>`;
  // uygulanan fiyatlar
  const fiy = `<div class="card" id="fiyatOzet"><h2>Uygulanan fiyatlar (KDV dahil, yıllık)</h2>
<div class="tw"><table><thead><tr><th>Sınıf</th><th>Öğrenci</th><th>Eğitim</th><th>Etüt</th><th>Yemek</th><th>Toplam</th><th>Geçen yıl</th><th>Artış</th><th>Eğitimde MEB tavanı</th></tr></thead><tbody>
${m.map((o, i) => { const { t, g, artis } = uclu(o, i); return `<tr><td class="l">${esc(o.A)}</td>${td(F(o.D, 'int'))}${td(F(o.R, 'int'))}${td(F(o.E > 0 ? o.Y : 0, 'z'))}${td(F(o.AO, 'z'))}${td(`<b>${F(t, 'int')}</b>`)}${td(F(g, 'z'))}${td(artis === '' ? '–' : F(artis, 'pct'))}<td class="c ${o.K > 0 && o.R < o.K ? 'amber' : ''}">${o.ucretYok ? 'Öğrencisi yok' : o.K === 0 ? 'Tavan yok' : Number.isNaN(o.R) ? '—' : (o.R >= o.K ? 'Tavanda' : F(o.K - o.R, 'int') + ' TL altında')}</td></tr>`; }).join('')}
</tbody></table></div>
<div class="row noprint"><a class="lnk" data-go="fiyat">Fiyatları değiştir ▸</a><a class="lnk" data-go="fiyat">Kayıt dönemlerine göre ücret listesi ▸</a><a class="lnk" data-go="veli">Veli Ücret Listesi ▸</a></div></div>`;
  // indirimler
  const ir = (ad, a, b, t) => `<tr><td class="l">${ad}</td>${td(a === null ? '' : F(a, 'int'))}${td(b === null ? '' : F(b, 'int'))}${td(F(t, 'int'))}</tr>`;
  const ind = `<div class="card" id="indirimDokum"><h2>İndirimler (KDV dahil, yıllık)</h2>
<div class="tw"><table><thead><tr><th>İndirim</th><th>Kayıt yenileyen (${F(dk.yenOgr, 'int')} öğrenci)</th><th>Yeni kayıt (${F(dk.yeniOgr, 'int')} öğrenci)</th><th>Toplam</th></tr></thead><tbody>
${ir('Erken kayıt (kayıt dönemi) indirimi', dk.donemYen, dk.donemYeni, dk.donemYen + dk.donemYeni)}${ir(`Sadakat indirimi (%${F(E.N(P.sadakat) * 100, 'd1')}${indDegisir('sadakat') ? ', sınıfa göre değişir' : ''}; yalnız kayıt yenileyen, eğitim ve etüt)`, dk.sadakat, null, dk.sadakat)}${ir('Kardeş indirimi', null, null, dk.kardes)}${ir('Burs', null, null, dk.burs)}${ir('Personel çocuğu indirimi', null, null, dk.personel)}${ir('İdari personel çocuğu indirimi', null, null, dk.idari)}${ir('Peşin ödeme indirimi', null, null, dk.pesin)}${ir('Ücretsiz (muaf) öğrenci', null, null, dk.muaf)}
<tr class="tot"><td>TOPLAM İNDİRİM</td><td></td><td></td>${td(F(dk.toplam, 'int'))}</tr>
<tr><td class="l">Liste fiyatıyla brüt gelir / indirim oranı</td><td></td>${td(F(oz.brut, 'int'))}${td(oz.brut > 0 ? F(dk.toplam / oz.brut, 'pct') : '–')}</tr></tbody></table></div>
<p class="sub">Kardeş, burs, personel ve peşin indirimleri yenileyen / yeni kayıt ayrımı yapılmadan girildiği için yalnız toplamı gösterilir.</p></div>`;
  const u = oz.uyariSayisi;
  $('#sn-kalem').innerHTML = ze.length ? '' : kalem;
  $('#sn-alt').innerHTML = fiy + ind + `<div class="card"><div class="msg ${u ? 'e' : 'i'}">${u ? `⚠ ${u} kontrol UYARI veriyor` : '✔ Tüm kontroller TAMAM'} – <a class="lnk" data-go="ozet">Ayrıntılı sonuç, kontroller ve planı aktarma ▸</a></div></div>`;
};
ACT['deneme-sifirla'] = function () { S.ui.deneme = { maas: null, ogr: null, ucret: null, yemekAlt: 0, sinif: S.params.sinif.map(() => 1) }; buildAll(); touch(); go('sonuc'); };
ACT['deneme-yemek-alt'] = function () { S.ui.deneme.yemekAlt = 1; touch(); };
ACT['deneme-yemek-taban'] = function () { S.ui.deneme.yemekAlt = 0; touch(); };
ACT['print-ul'] = () => yazdir('print-ul');
ACT['fiyat-temizle'] = function () {
  if (!confirm('Bu sayfada elle yazdığınız bütün fiyatlar silinecek ve programın fiyatları uygulanacak. Devam edilsin mi?')) return;
  S.ucret.karar = S.ucret.karar.map((r) => r.map(() => null)); buildAll(); touch(); go('fiyat');
};
ACT['deneme-uygula'] = function () {
  const x = denemeHesap(); if (!x) return;
  if (!confirm('Deneme plana uygulanacak: fiyatlar Fiyatlar sayfasına, maaş oranı Varsayımlar’daki maaş tamponuna, öğrenci ve şube sayıları Öğrenci sayfasına yazılır. Önce “Yedek al” ile yedek almanız önerilir. Devam edilsin mi?')) return;
  denemeUygula(x);
};
function denemeYaz(x) {      // denemeyi S'ye yazar (denemeHesap kopyada, denemeUygula planda çağırır)
  if (x.u) S.ucret.karar = x.u.karar;
  if (x.ma && x.hepsi) S.params.maasEk = Math.round((E.N(S.params.maasEk) + x.ma) * 1e6) / 1e6;
  else if (x.ma) S.params.maasEkSinif = S.params.sinif.map((s, i) => { const v = Math.round((E.N((S.params.maasEkSinif || [])[i]) + (x.tik[i] ? x.ma : 0)) * 1e6) / 1e6; return v === 0 ? null : v; });
  if (x.og) {
    const sn = x.R2.senaryoAt(x.og).sinif;
    ogrOranla(Math.round(R.ogrToplam * (1 + x.og)));
    sn.forEach((s, j) => { if (S.ogr[j] && E.N(S.ogr[j].sube) > 0 && s.senSube > 0) S.ogr[j].sube = s.senSube; });
  }
}
function denemeUygula(x) {
  denemeYaz(x);
  S.ui.deneme = { maas: null, ogr: null, ucret: null, yemekAlt: 0, sinif: x.tik.map((t) => (t ? 1 : 0)) };
  buildAll(); touch(); go('sonuc');
}
