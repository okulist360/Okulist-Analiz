'use strict';
/* Kayıt Ücreti Planlama – görünümler, grafikler, eylemler, başlatma */
const KAL4 = ['Eğitim', 'Takviye Ders', 'Yemek', 'Kitap-Kırtasiye'];
const th = (t, c) => `<th class="${c || ''}">${t}</th>`;
const td = (v, c) => `<td class="${c || 'n'}">${v}</td>`;
const F = fmt;

// ---------------------------------------------------------------- grafikler (SVG)
function niceMax(v) { if (v <= 0) return 1; const e = Math.pow(10, Math.floor(Math.log10(v))), f = v / e; return (f <= 1 ? 1 : f <= 2 ? 2 : f <= 2.5 ? 2.5 : f <= 5 ? 5 : 10) * e; }
const axisFmt = (v) => (Math.abs(v) >= 1e7 ? NF2.format(v / 1e6) + ' mn' : NF0.format(v));
function barChart(o) {
  const W = o.w || 640, H = o.h || 330, hz = !!o.horiz;
  const m = { l: hz ? 120 : 76, r: hz ? 44 : 14, t: 12, b: hz ? 26 : 46 };
  const pw = W - m.l - m.r, ph = H - m.t - m.b, n = o.cats.length, ns = o.series.length;
  let mx = 0, mn = 0;
  for (let i = 0; i < n; i++) {
    if (o.stacked) { let p = 0, q = 0; o.series.forEach((s) => { const v = s.vals[i] || 0; if (v >= 0) p += v; else q += v; }); mx = Math.max(mx, p); mn = Math.min(mn, q); }
    else o.series.forEach((s) => { const v = s.vals[i] || 0; mx = Math.max(mx, v); mn = Math.min(mn, v); });
  }
  const ymax = niceMax(mx || 1), ymin = mn < 0 ? -niceMax(-mn) : 0, span = ymax - ymin;
  const sc = (v) => (hz ? m.l + (v - ymin) / span * pw : m.t + (ymax - v) / span * ph);
  let g = '';
  for (let k = 0; k <= 5; k++) {
    const v = ymin + span * k / 5, p = sc(v);
    g += hz ? `<line x1="${p}" y1="${m.t}" x2="${p}" y2="${m.t + ph}" stroke="#e3e8ee"/><text x="${p}" y="${H - 8}" font-size="10" text-anchor="middle" fill="#667">${o.pct ? Math.round(v * 100) + '%' : axisFmt(v)}</text>`
      : `<line x1="${m.l}" y1="${p}" x2="${m.l + pw}" y2="${p}" stroke="#e3e8ee"/><text x="${m.l - 6}" y="${p + 3}" font-size="10" text-anchor="end" fill="#667">${axisFmt(v)}</text>`;
  }
  const band = (hz ? ph : pw) / n, inner = o.stacked ? band * 0.62 : band * 0.8 / ns;
  for (let i = 0; i < n; i++) {
    const c0 = (hz ? m.t : m.l) + band * i;
    const lab = esc(o.cats[i]);
    g += hz ? `<text x="${m.l - 6}" y="${c0 + band / 2 + 3}" font-size="11" text-anchor="end" fill="#333">${lab}</text>` : `<text x="${c0 + band / 2}" y="${H - m.b + 14}" font-size="10" text-anchor="middle" fill="#333">${lab.length > 16 ? lab.slice(0, 15) + '…' : lab}</text>`;
    let pos = 0, neg = 0;
    o.series.forEach((s, j) => {
      const v = s.vals[i] || 0; let a, b;
      if (o.stacked) { if (v >= 0) { a = pos; b = pos + v; pos = b; } else { a = neg; b = neg + v; neg = b; } } else { a = 0; b = v; }
      const x0 = sc(Math.min(a, b)), x1 = sc(Math.max(a, b));
      const off = o.stacked ? (band - inner) / 2 : band * 0.1 + j * inner;
      const len = Math.abs(sc(b) - sc(a));
      if (hz) g += `<rect x="${Math.min(sc(a), sc(b))}" y="${c0 + off}" width="${len}" height="${inner}" fill="${s.color}"><title>${esc(s.name)}: ${esc(o.pct ? F(v, 'pct') : NF0.format(Math.round(v)))}</title></rect>` + (o.labels ? `<text x="${Math.max(sc(a), sc(b)) + 4}" y="${c0 + off + inner / 2 + 4}" font-size="11" fill="#223">${o.pct ? F(v, 'pct0') : NF0.format(Math.round(v))}</text>` : '');
      else g += `<rect x="${c0 + off}" y="${Math.min(sc(a), sc(b))}" width="${inner}" height="${len}" fill="${s.color}"><title>${esc(o.cats[i])} – ${esc(s.name)}: ${NF0.format(Math.round(v))}</title></rect>`;
    });
  }
  if (!hz) g += `<line x1="${m.l}" y1="${sc(0)}" x2="${m.l + pw}" y2="${sc(0)}" stroke="#889"/>`; else g += `<line x1="${sc(0)}" y1="${m.t}" x2="${sc(0)}" y2="${m.t + ph}" stroke="#889"/>`;
  const leg = o.series.length > 1 ? `<div class="leg">${o.series.map((s) => `<span><i style="background:${s.color}"></i>${esc(s.name)}</span>`).join('')}</div>` : '';
  return `<div class="chart"><h4>${esc(o.title)}</h4><svg viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(o.title)}">${g}</svg>${leg}</div>`;
}

// ---------------------------------------------------------------- Başlangıç
// Eksik zorunlu veriler: Başlangıç'taki liste
function eksikVeriler() {
  const eksik = [], ek = (t, go) => eksik.push([t, go]), adlar = (a) => a.slice(0, 5).join(', ') + (a.length > 5 ? ` (+${a.length - 5})` : '');
  if (E.blank(S.meta.okul)) ek('Okul adı girilmemiş', 'varsayim');
  if (!(R.ogrToplam > 0)) ek('Öğrenci sayıları girilmemiş', 'ogrenci');
  else {
    const sb = S.ogr.filter((o, i) => R.og[i].R > 0 && !(R.og[i].sube > 0)).map((o) => o.ad); if (sb.length) ek('Şube sayısı girilmemiş: ' + adlar(sb), 'ogrenci');
    const il = S.ogr.filter((o, i) => R.og[i].R > 0 && E.blank(S.ucret.ilan[i][0])).map((o) => o.ad); if (il.length) ek('Geçen yıl ilan edilen eğitim ücreti girilmemiş: ' + adlar(il), 'fiyat');
    if (S.ui.ogrMod === 'basit' && (Math.abs(R.V.basit.dagYen - 1) > 0.0005 || Math.abs(R.V.basit.dagYeni - 1) > 0.0005)) ek('Kayıt dönemlerine dağılım toplamı %100 değil', 'ogrenci');
    const n24 = S.norm.gorevler.filter((g) => normSaatUyari(g) === 24).map((g) => g.ad), n30 = S.norm.gorevler.filter((g) => normSaatUyari(g) === 30).map((g) => g.ad);
    if (n30.length) ek('Branş öğretmeni haftalık ders saati ölçütü 30 ve üzerinde: ' + adlar(n30), 'norm');
    if (n24.length) ek('Branş öğretmeni haftalık ders saati ölçütü 24’ün üzerinde: ' + adlar(n24), 'norm');
    const kb = (R.cins && R.cins.kizBos) || []; if (kb.length) ek('Kız ve erkek ayrı şube seçili; kız öğrenci sayısını girin: ' + adlar(kb.map((j) => S.ogr[j].ad)), 'ogrenci');
    if ((R.tavanKirpilan || []).length) ek('MEB tavanını aşan karar fiyatı tavana indirildi (hesapta tavan kullanılıyor): ' + adlar(R.tavanKirpilan.map((t) => `${t.sinif} ${t.kalem}`)), 'ucret');
    if ((R.takviyeDisi || []).length) ek('Takviye ders yalnız ortaokulun son sınıfında uygulanır; hesaba katılmayan takviye öğrencisi: ' + adlar(R.takviyeDisi), 'ogrenci');
  }
  const akt = S.personel.map((p, i) => [p, i]).filter(([p]) => !E.blank(p.ad));
  if (!akt.length) ek('Personel listesi boş', 'personel');
  else {
    const say = (f) => akt.filter(([p, i]) => f(p, i)).length, yaz = (n, t) => { if (n) ek(`${t}: ${n} kişi`, 'personel'); };
    yaz(say((p) => E.blank(p.sinif)), 'Personel sınıfı seçilmemiş'); yaz(say((p, i) => R.pers[i].grup === ''), 'Görevi seçilmemiş');
    yaz(say((p) => E.blank(p.tur)), 'Çalışma türü seçilmemiş'); yaz(say((p) => p.tur === 'Kadrolu' && !(E.N(p.mevcutNet) > 0)), 'Net maaşı girilmemiş (kadrolu)');
    yaz(say((p, i) => { const gi = S.norm.gorevler.findIndex((g) => g.ad === p.gorev); return gi >= 0 && R.norm.rows[gi].G > 0 && !(R.pers[i].O > 0); }), 'Ders saati girilmemiş öğretmen');
  }
  if (!R.ig.rows.some((r) => r.tip === 'veri' && r.J > 0)) ek('İşletme giderleri girilmemiş (mizanı yapıştırın ya da tutarları girin)', 'ig');
  const olc = S.norm.gorevler.filter((g, i) => !E.blank(g.ad) && g.yontem === 'Ders saati' && R.norm.rows[i].G > 0 && !(E.N(g.olcut) > 0)).map((g) => g.ad); if (olc.length) ek('Norm ölçütü (öğretmen haftalık ders saati) girilmemiş: ' + adlar(olc), 'norm');
  const kadOgr = [R.og[0].R, R.og.slice(1, 5).reduce((a, o) => a + o.R, 0), R.og.slice(5).reduce((a, o) => a + o.R, 0)];
  const okt = S.norm.cizelge.filter((cz, i) => i < 16 && [[0], [1, 2, 3, 4], [5, 6, 7, 8]].some((js, k) => kadOgr[k] > 0 && js.some((j) => R.norm.cizelge[i].saat[j] > 0) && E.blank(cz['okutan' + (k + 1)]) && !ekKutusu(cz, i, k + 1))).map((cz, i) => PLAN_LIB_DATA.courses[S.norm.cizelge.indexOf(cz)]);
  const nv = S.norm.native, nS = R.plan && R.plan.native;
  if (nv && nS && [[0], [1, 2, 3, 4], [5, 6, 7, 8]].some((js, k) => kadOgr[k] > 0 && js.some((j) => nS[j] > 0) && E.blank(nv['okutan' + (k + 1)]))) okt.push('İngilizce – Native öğretmen');
  if (okt.length) ek('Dersi okutan görev seçilmemiş: ' + adlar(okt), 'norm');
  return eksik;
}
RENDER.baslangic = function () {
  const nIl = S.ucret.ilan.reduce((a, r) => a + r.filter((x) => !E.blank(x)).length, 0), nKr = S.ucret.karar.reduce((a, r) => a + r.filter((x) => !E.blank(x)).length, 0);
  const nIg = R.ig.rows.filter((r) => r.tip === 'veri' && r.C > 0).length, nOg = R.og.filter((o) => o.R > 0).length, u = R.ozet.uyariSayisi;
  const eksik = eksikVeriler();
  const pk = R.paket && R.paket.aktif;
  const paketOzet = pk && R.paket.gruplar.length ? R.paket.gruplar.map((g) => `${g.ad}: ${Number.isNaN(g.paket) ? '—' : NF0.format(g.paket) + ' TL'}`).join(' · ') : '';
  const fg = S.fatura && S.fatura.gider;
  // Ana akış: altı adım. Diğer ekranlar "Ayrıntılar"da; gerektiğinde açılır.
  const st = [
    ['Giriş', 'Program verisi', 'baslangic', S.fatura ? ['ok', `${S.fatura.kurum || 'Kurum'} · ${fmtDate(S.fatura.yuklenme)} tarihinde yüklendi${fg ? ` · gider tahmini ${fg.kalemler.length} hesap kodu` : ''}`] : ['no', 'Okulist Analiz programının verisini yükleyin (yoksa giderleri 5. adımdaki İşletme Giderleri sayfasına girin)'], 'Okulist Analiz programının “Bütçe › Kayıt Ücreti” sayfasından indirilen dosya. Giderler (bu yılın beklenen gideri), aylık dağılım, diğer gelirler ve satış faturalarından öğrenci, ücret, KDV bilgisi tek seferde gelir; elle girdikleriniz korunur. <a class="lnk" data-act="fatura-yukle">Program verisini yükle ▸</a>'],
    ['1', 'Varsayımlar', 'varsayim', S.meta.okul === 'Örnek Okul' || E.blank(S.meta.okul) ? ['no', 'Okul adını girin ve parametreleri gözden geçirin'] : indirimOnaysiz() ? ['no', 'İndirim oranlarını gözden geçirin (programın başlangıç oranları duruyor)'] : ['ok', 'Okul adı girildi (parametreleri yılda bir gözden geçirin)'], 'Ekonomik göstergeler (enflasyon, asgari ücret, (ÜFE + TÜFE) / 2), kayıt dönemleri ve indirim oranları, KDV, SGK ve vergi.'],
    ['2', 'Öğrenci', 'ogrenci', R.ogrToplam > 0 ? ['ok', `${nOg} / 9 sınıfta öğrenci var`] : ['no', 'Sınıf bazında öğrenci sayılarını girin'], 'Mevcut öğrenci, yenileme ve yeni kayıt, şube, indirimli ve muaf öğrenci sayıları.'],
    ['3', 'Norm Kadro', 'norm', R.plan.toplam.every((t) => Math.round(t * 1e6) / 1e6 === 40) ? ['ok', 'Tüm sınıflarda ders planı 40 saat'] : ['bad', 'Bazı sınıflarda ders planı 40 saat değil'], 'Okula özgü ders planı, okutan atamaları ve görev ölçütleri.'],
    ['4', 'Personel', 'personel', R.personelToplam.kisi > 0 ? ['ok', `${R.personelToplam.kisi} personel girildi`] : ['no', 'Personelleri girin'], 'Ad, personel sınıfı, görev, tür, ders saatleri ve mevcut net maaş. Norm kadro ve ders planları <a class="lnk" data-go="norm">Norm Kadro</a> sayfasındadır.'],
    ['5', 'İşletme Giderleri', 'ig', nIg > 0 ? ['ok', fg ? 'Fatura verisinden (tek sütun)' : `${nIg} kalemde tutar var`] : ['no', 'Program verisini yükleyin ya da giderleri girin'], 'Program verisi varsa yalnız kontrol edin; yoksa tutarları girin ya da <a class="lnk" data-go="mizan">Mizan</a> sayfasına mizanı yapıştırın. Personel gideri buraya girilmez (Personel sayfasından gelir).'],
    ['6', 'Fiyatlar', 'fiyat', nIl > 0 ? ['ok', R.fiyatKurali === 'mebbis' ? 'Ücret esaslı (MEB tavanından)' : pk ? `Maliyet esaslı, tek paket – ${paketOzet}` : 'Maliyet esaslı, kademe bazında'] : ['no', 'Geçen yıl ilan edilen ücretleri girin (MEB tavanının dayanağı)'], 'Geçen yıl MEBBİS’e bildirilen ücretler girilir; program MEB tavanını hesaplar ve üst sınırı denetler. Kayıt dönemlerine göre ücret listesi de buradadır.'],
    ['Özet', 'Kâr / zarar', 'sonuc', gecersizMi() ? ['no', R.zorunluEksik.length ? `Eksik veri: ${R.zorunluEksik.join(', ')}` : `Hesap tamamlanamıyor – ${R.gecersiz.map((x) => x.neden).join('; ')}`] : u === 0 ? ['ok', `${R.ozet.vok < 0 ? 'Zarar' : 'Kâr'} ${NF0.format(R.ozet.vok)} TL · kontroller TAMAM`] : ['bad', `${u} uyarı`], 'Gelir, gider, kâr / zarar; kalem bazında kâr; “şöyle olsaydı” denemeleri (maaş, öğrenci, ücret). Pano, Yönetim Özeti, Veli Ücret Listesi ve Nakit Akışı “Çıktılar”dadır.'],
  ];
  const ay = [
    ['Fiyat Politikası (ayrıntı)', 'ucret', ['opt', 'Hesabın ayrıntısı; tek paket / kademe bazında kurallar'], 'Dağıtım anahtarları, maliyet havuzları, önerilen ücretler; eski fiyat kurallarıyla çalışan dosyaların ayarları.'],
    ['Mizan', 'mizan', R.V.mizanSatir > 0 ? [R.mizanEslesmeyen ? 'bad' : 'ok', `${R.V.mizanSatir} satır; eşleşmeyen: ${R.mizanEslesmeyen}`] : ['opt', 'Gerekmez (program verisi yoksa mizan yapıştırılabilir)'], 'Muhasebe mizanı ya da Okulist Analiz programının beş sütunlu tablosu.'],
    ['Aylık Dağılım', 'dagilim', S.dagilim.some((x) => !E.blank(x.kod)) ? ['ok', `${S.dagilim.filter((x) => !E.blank(x.kod)).length} kodun aylık dağılımı var`] : ['opt', 'Fatura verisiyle gelir; yoksa eşit dağılım'], 'Nakit akışı için giderlerin aylara dağılımı.'],
  ];
  const mark = { ok: '✔', no: '◻', bad: '⚠', opt: '—' };
  const diger = digerCalismalar();
  $('#v-baslangic').innerHTML = `${FATURA_MSG ? `<div class="msg ${FATURA_MSG.hata ? 'e' : 'i'}" id="faturaMsg">${FATURA_MSG.metin}</div>` : ''}${depoNotuHtml()}${devirNotuHtml('devirNotu')}${mebKuralHtml()}${ekTakvimHtml()}${etutMsgHtml()}${norm24Html()}${gorevMsgHtml()}${cinsMsgHtml()}${ingMsgHtml()}${nkBaslangicHtml()}${kitapMsgHtml()}${kiraMsgHtml()}${igTemizMsgHtml()}${giderMsgHtml()}${mizanKipMsgHtml()}${asgariHtml()}${birimHtml('birimMsg')}${dilimHtml()}${indirimHtml()}${bursHtml()}${ogrTabanHtml()}${ekDersHtml()}${tahsilHtml()}${ayrilisHtml()}${kiraHtml()}${veliHtml()}${oncesiHtml()}${tahminHtml()}${odenekHtml()}
${diger.length ? `<div class="msg i" id="depoMsg">Bu dosya <b>${esc((S.fatura && S.fatura.kurum) || S.meta.okul || 'bu')}</b> çalışmasını açtı. Bu tarayıcıda kayıtlı diğer çalışmalar: ${diger.map(esc).join(', ')} – her biri kendi kurumunun dosyasıyla açılır, birbirine karışmaz.</div>` : ''}
<div class="card"><h2>${esc(S.meta.okul || 'Okul')} – ${R.V.yil}-${String(R.V.yil + 1).slice(2)} Eğitim-Öğretim Yılı</h2>
<div class="msg ${u ? 'e' : 'i'}" style="font-size:15px;font-weight:600">${R.zorunluEksik.length ? `Eksik veri: ${R.zorunluEksik.length} (${R.zorunluEksik.join(', ')}) – girilince kâr / zarar hesaplanır${u ? `; ${u} kontrol uyarısı var` : ''}` : u ? `⚠ ${u} kontrol UYARI veriyor – <a class="lnk" data-go="ozet">Sonuç (ayrıntı) › Kontroller ▸</a>` : '✔ Tüm kontroller TAMAM'}</div>${girisKontrolHtml()}
<h3>Ana akış</h3>
<div class="tw"><table class="chk"><thead><tr><th>Adım</th><th>Bölüm</th><th>Durum</th><th>Ne girilir / yapılır</th></tr></thead><tbody>
${st.map((s) => `<tr><td class="c"><b>${s[0]}</b></td><td><a class="lnk" data-go="${s[2]}">${s[1]} ▸</a></td><td class="st1 s-${s[3][0]}">${mark[s[3][0]]}  ${esc(s[3][1])}</td><td style="white-space:normal">${s[4]}</td></tr>`).join('')}
</tbody></table></div>
<details class="ayrinti-adim"><summary>Ayrıntılar (gerektiğinde)</summary><div class="tw"><table class="chk"><thead><tr><th>Bölüm</th><th>Durum</th><th>Ne zaman gerekir</th></tr></thead><tbody>
${ay.map((s) => `<tr><td><a class="lnk" data-go="${s[1]}">${s[0]} ▸</a></td><td class="st1 s-${s[2][0]}">${mark[s[2][0]]}  ${esc(s[2][1])}</td><td style="white-space:normal">${s[3]}</td></tr>`).join('')}
</tbody></table></div></details>
<h3>Eksik zorunlu veriler</h3>
${eksik.length ? `<ul class="eksik">${eksik.map((x) => `<li><a class="lnk" data-go="${x[1]}">${esc(x[0])} ▸</a></li>`).join('')}</ul>` : '<div class="msg i">✔ Hesap için zorunlu veriler tamam.</div>'}
<div class="row noprint"><button class="btn pri" data-act="sample">Örnek okul verisiyle dene</button><button class="btn" data-act="restore">Yedekten yükle…</button><button class="btn" data-act="backup">Yedek al (JSON)</button><button class="btn" data-act="fatura-yukle" title="Gider, mizan, aylık dağılım, satış (öğrenci ve ücret) ve personel; açık çalışmayı silmeden güncellemek için çalışmadaki veri yükle düğmesiyle kullanılır">Program verisini yükle…</button></div>
<p class="sub">Veriler yalnızca bu bilgisayarın tarayıcısında saklanır (sunucuya hiçbir şey gönderilmez). Düzenli olarak <b>Yedek al</b> ile dosyaya kaydedin; her yıl <b>Yıl Devri</b> sayfasından yeni yılın başlangıç dosyasını oluşturun.</p></div>`;
};

// ---------------------------------------------------------------- Pano
RENDER.pano = function () {
  if (gecersizMi()) { $('#v-pano').innerHTML = `<div class="card"><h2>Yönetim panosu</h2>${gecersizHtml()}</div>`; return; }
  const oz = R.ozet, g = oz.gosterge, m = R.motor;
  const cards = [['ÖĞRENCİ SAYISI', F(g.ogr, 'int'), ''], ['TOPLAM GELİR (TL)', F(oz.topGelir, 'int'), ''], ['TOPLAM GİDER (TL)', F(oz.topGider, 'int'), ''], ['VERGİ ÖNCESİ KÂR (TL)', F(oz.vok, 'int'), oz.vok < 0 ? 'neg' : ''],
    ['KÂR / MALİYET ORANI', F(g.marjMaliyet, 'pct'), g.marjMaliyet < 0 ? 'neg' : ''], [R.hedef.bilgi ? 'HEDEFE GÖRE FARK (TL, BİLGİ)' : 'HEDEFE GÖRE FARK (TL)', F(R.hedef.fark, 'int'), R.hedef.fark < -0.5 && !R.hedef.bilgi ? 'neg' : ''], ['ORT. PAKET ARTIŞI', oz.tabloTop.paketArtis === '' ? '—' : F(oz.tabloTop.paketArtis, 'pct'), typeof oz.tabloTop.paketArtis === 'number' && oz.tabloTop.paketArtis < 0 ? 'neg' : ''], ['KONTROL DURUMU', oz.uyariSayisi ? `${oz.uyariSayisi} UYARI ⚠` : R.zorunluEksik.length ? 'EKSİK VERİ' : 'TAMAM ✔', oz.uyariSayisi ? 'neg' : R.zorunluEksik.length ? '' : 'good']];
  const cats = m.map((o) => o.A);
  const c1 = barChart({ title: 'Eğitim ücreti: geçen yıl · uygulanan · MEB tavanı', cats, series: [{ name: 'Geçen yıl eğitim ücreti', color: '#9BC2E6', vals: m.map((o) => o.J) }, { name: 'Uygulanan eğitim ücreti', color: '#1F4E79', vals: m.map((o) => o.R) }, { name: 'MEB tavanı', color: '#FFD966', vals: m.map((o) => o.K) }] });
  const c2 = barChart({ title: 'Ücret paketi bileşenleri (KDV dahil, TL)', cats, stacked: true, series: [{ name: 'Eğitim', color: '#1F4E79', vals: m.map((o) => o.R) }, { name: 'Etüt', color: '#9BC2E6', vals: m.map((o) => (o.E === 0 ? 0 : o.Y)) }, { name: 'Yemek', color: '#3A7D44', vals: m.map((o) => o.AO) }, { name: 'Kitap-Kırtasiye', color: '#FFD966', vals: m.map((o) => o.AW) }] });
  const c3 = barChart({ title: 'Maliyet karşılama oranı (kalem bazında)', horiz: true, pct: true, labels: true, cats: R.kademe.satir.map((s) => s.kal), h: 260, series: [{ name: 'Karşılama', color: '#3A7D44', vals: R.kademe.satir.map((s) => { const a = s.gerekli.reduce((x, y) => x + y, 0), b = s.uygulanan.reduce((x, y) => x + y, 0); return a === 0 ? 0 : b / a; }) }] });
  const c4 = barChart({ title: 'Gelir ve gider özeti (TL)', cats: ['Net öğrenci geliri', 'Diğer gelirler', 'Personel gideri', 'Norm açığı', 'İşletme gideri', 'Vergi öncesi kâr'], series: [{ name: 'Tutar', color: '#1F4E79', vals: [oz.netOgr, oz.diger, oz.personel, oz.normAcik, oz.isletme, oz.vok] }], h: 260 });
  $('#v-pano').innerHTML = `<div class="kpis">${cards.map((c) => `<div class="kpi"><div class="l">${c[0]}</div><div class="v ${c[2]}">${c[1]}</div></div>`).join('')}</div><div class="charts">${c1}${c2}${c3}${c4}</div>
<div class="card" style="margin-top:14px"><h2>Öğrenci sayısı senaryosu (${F(R.senaryo.delta, 'pct0')})</h2><p class="sub" style="margin:0">Öğrenci ${F(R.senaryo.ogr, 'int')} olursa vergi öncesi kâr <b class="${R.senaryo.kar < 0 ? 'redc' : ''}">${F(R.senaryo.kar, 'int')} TL</b> (plan ${F(R.senaryo.plan.kar, 'int')} TL), kâr / maliyet ${F(R.senaryo.oran, 'pct')}. Başa baş: <b>${F(basabasOgr(), 'int')} öğrenci</b> (plandan ${F(basabasOgr() - R.senaryo.plan.ogr, 'int')})${basabasSabit()}. <a class="lnk noprint" data-go="senaryo">Senaryolar →</a></p><p class="sub" id="panoOgrNot" style="margin:6px 0 0">${ogrSenaryoNotu()}</p></div>
<div class="row noprint"><button class="btn" data-act="print-pano">Yazdır</button></div>`;
};

// ---------------------------------------------------------------- İndirimlerin gelire maliyeti (yalnız rapor; fiyatlar kilitlenip her indirim tek tek kaldırılarak ölçülür)
function indirimMaliyet() {
  const kilit = clone(S);
  kilit.ucret.karar = hamMotor().map((o) => [o.R, o.Y, o.AG, o.AO, o.AW]);          // uygulanan ücretler sabit
  if (S.params.fiyatKurali !== 'kademe') kilit.ucret.kitapUyg = hamMotor().map((o) => o.AWu);   // kitap: uygulama fiyatı da sabit
  const net = (st) => E.compute(st).ozet.netOgr, base = net(kilit);
  const dene = (ad, f) => { const s = clone(kilit); f(s); return { ad, tutar: net(s) - base }; };
  const rows = [
    dene('Erken kayıt (dönem indirimleri)', (s) => { s.params.donem.forEach((d) => { d.indirim = 0; }); indOzelSil(s, ['d0', 'd1', 'd2', 'd3', 'd4']); }),
    dene('Kayıt yenileme (sadakat)', (s) => { s.params.sadakat = 0; indOzelSil(s, ['sadakat']); }),
    dene('Kardeş', (s) => { s.params.kardesIndirim = 0; indOzelSil(s, ['kardesIndirim']); }),
    dene('Personel çocuğu (okul ve idari)', (s) => { s.params.personelIndirim = 0; s.params.idariIndirim = 0; indOzelSil(s, ['personelIndirim', 'idariIndirim']); }),
    dene('Burs', (s) => s.ogr.forEach((r) => { r.bursOran = 0; })),
    dene('Peşin ödeme', (s) => { s.params.finansalOran = 0; indOzelSil(s, ['finansalOran']); }),
    dene('Muafiyet (%3 kontenjan)', (s) => s.ogr.forEach((r) => { r.muaf = null; })),
  ];
  return { base, rows, toplam: rows.reduce((a, r) => a + r.tutar, 0) };
}

// ---------------------------------------------------------------- Yönetim özeti (tek sayfa, yazdırılabilir)
RENDER.yonetim = function () {
  if (gecersizMi()) { $('#v-yonetim').innerHTML = `<div class="card"><h2>Yönetim özeti</h2>${gecersizHtml()}</div>`; return; }
  const oz = R.ozet, g = oz.gosterge, s = R.senaryo, m = R.motor, okul = S.meta.okul || 'Okul', yil = R.V.yil;
  const now = new Date(), p2 = (x) => String(x).padStart(2, '0'), tarih = `${p2(now.getDate())}.${p2(now.getMonth() + 1)}.${now.getFullYear()}`;
  const kpi = [['Öğrenci / şube', `${F(g.ogr, 'int')} / ${F(g.sube, 'int')}`, ''], ['Toplam gelir', F(oz.topGelir, 'int'), ''], ['Toplam gider', F(oz.topGider, 'int'), ''], ['Vergi öncesi kâr', F(oz.vok, 'int'), oz.vok < 0 ? 'neg' : ''],
    ['Kâr / maliyet (hedef ' + F(R.hedef.oran, 'pct') + ')', F(g.marjMaliyet, 'pct'), R.hedef.bilgi ? '' : g.marjMaliyet < R.hedef.oran - 0.0005 ? 'neg' : 'good'], ['Kontroller', oz.uyariSayisi ? `${oz.uyariSayisi} uyarı` : 'Tamam', oz.uyariSayisi ? 'neg' : 'good']];
  const mv = (i) => { const c = s.sinif[i]; if (!c || !c.sube) return '<td class="n"></td>'; return `<td class="n${c.oneri === 'Şube açılmalı' ? ' redc' : (c.oneri && c.oneri !== 'Uygun' ? ' amber' : '')}">${F(c.subeBasi, 'd1')}</td>`; };
  const dolu = s.sinif.filter((c) => c.sube > 0 && c.ogr > 0), sirali = dolu.slice().sort((a, b) => b.subeBasi - a.subeBasi);
  const degisen = dolu.filter((c) => c.kuralSube !== c.sube && c.kuralSube > 0);
  const mevcutNot = !dolu.length ? '' : `<p class="sub" id="yon-mevcut" style="margin:4px 0 0"><b>Sınıf mevcudu</b> (şube başı öğrenci): ortalama ${F(g.subeBasi, 'd1')}; en kalabalık ${esc(sirali[0].ad)} (${F(sirali[0].subeBasi, 'd1')}), en az ${esc(sirali[sirali.length - 1].ad)} (${F(sirali[sirali.length - 1].subeBasi, 'd1')}).${degisen.length ? ' Öneri uygulanırsa: ' + degisen.map((c) => `${esc(c.ad)} ${c.sube} → ${c.kuralSube} şube, mevcut ${F(c.subeBasi, 'd1')} → ${F(c.kuralBasi, 'd1')}`).join('; ') + '.' : ''}</p>`;
  const ucret = oz.tablo.map((t, i) => `<tr><td class="l">${esc(t.sinif)}</td>${td(F(t.ogr, 'int'))}${td(F(t.sube, 'int'))}${mv(i)}${td('<b>' + F(t.uygulanan, 'z') + '</b>')}${td(F(t.artis, 'pct'))}${td(F(t.etut, 'z'))}${td(F(t.yemek, 'z'))}${td(F(t.kitap, 'z'))}${td('<b>' + F(t.paket, 'z') + '</b>')}${td(F(t.paketArtis, 'pct'))}<td class="c${String(t.durum).indexOf('TAVAN') >= 0 ? ' amber' : ''}">${esc(t.durum)}</td></tr>`).join('');
  const br = (l, v, b) => `<tr${b ? ' class="tot"' : ''}><td>${l}</td>${td(F(v, 'int'))}</tr>`;
  const risk = [];
  oz.kontrol.filter((k) => !k.ok).forEach((k) => risk.push(`<b>Kontrol uyarısı:</b> ${esc(k.ad)} (${F(k.v, 'int')})`));
  if (g.tavanSinirli > 0 && R.fiyatKurali !== 'mebbis') risk.push(`MEB tavanı nedeniyle önerisi sınırlanan sınıf × kalem sayısı: <b>${F(g.tavanSinirli, 'int')}</b>; açık Yemek ücretine yansır.`);
  if (oz.normAcik > 0) risk.push(`Norm kadro açığının yıllık maliyeti <b>${F(oz.normAcik, 'int')} TL</b> (toplam giderin ${F(oz.topGider === 0 ? 0 : oz.normAcik / oz.topGider, 'pct')}); ölçütlere ve okutan atamalarına bağlıdır.`);
  risk.push(`Öğrenci sayısı ${F(s.delta, 'pct0')} değişirse (${F(s.ogr, 'int')} öğrenci): vergi öncesi kâr <b>${F(s.kar, 'int')} TL</b>, kâr / maliyet ${F(s.oran, 'pct')}. <span id="yonOgrNot">${ogrSenaryoNotu()}</span>`);
  risk.push(`Başa baş noktası: <b>${F(basabasOgr(), 'int')} öğrenci</b> (${s.basabasBirlesik ? 'şube birleştirme dahil' : 'şube ve kadro sabitken'}; plana göre ${F(basabasOgr() - s.plan.ogr, 'int')})${basabasSabit()}.`);
  const sb = s.sinif.filter((c) => c.oneri && c.oneri !== 'Uygun');
  if (sb.length) risk.push('Şube planı: ' + sb.map((c) => `${esc(c.ad)} – ${esc(c.oneri)} (şube başı ${F(c.subeBasi, 'd1')})`).join('; ') + '.');
  const tv = R.tavanKontrol.filter((t) => t.donem.some((d) => d !== '' && d !== '—' && d !== 'Tümü uygun'));
  if (tv.length) risk.push(`Devam eden öğrencide sözleşme tavanı: ${tv.length} sınıfta kayıt dönemi kaymasında aşım olabilir (ayrıntı Senaryolar ekranında).`);
  const plan = S.ogr.map((o, j) => (j === 0 && yasEtkinMi() ? YASLAR.map((_, a) => `${esc(yasAd(a))}: ${esc(R.plan.yas[a].ad)}`).join(' · ') : `${esc(o.ad)}: ${esc(R.plan.ad[j])}`)).join(' · ');
  const ind = indirimMaliyet();
  const indTbl = ind.rows.filter((x) => Math.abs(x.tutar) >= 0.5).map((x) => `<tr><td>${esc(x.ad)}</td>${td(F(x.tutar, 'int'))}${td(F(ind.base === 0 ? 0 : x.tutar / ind.base, 'pct'))}</tr>`).join('');
  $('#v-yonetim').innerHTML = `<div class="yon"><div class="yon-h"><div><h1>${esc(okul)} · ${yil}-${String(yil + 1).slice(2)} Kayıt Ücreti Planı</h1><div class="sub" style="margin:0">Yönetim özeti · ${tarih}</div></div><button class="btn pri noprint" data-act="print-yon">Yazdır / PDF olarak kaydet</button></div>
<div class="kpis yon-k">${kpi.map((c) => `<div class="kpi"><div class="l">${c[0]}</div><div class="v ${c[2]}">${c[1]}</div></div>`).join('')}</div>
<h3>Önerilen ücretler (yıllık, KDV dahil, TL)</h3>
<div class="tw"><table><thead><tr><th>Sınıf</th><th>Öğrenci</th><th>Şube</th><th>Sınıf mevcudu</th><th>Eğitim</th><th>Artış</th><th>Etüt</th><th>Yemek</th><th>Kitap-kırtasiye</th><th>Toplam paket</th><th>Paket artışı</th><th>Durum</th></tr></thead><tbody>${ucret}</tbody></table></div>${mevcutNot}
<div class="yon-2"><div><h3>Bütçe sonucu (TL)</h3><div class="tw"><table><tbody>${br('Net öğrenci geliri (indirim ve KDV sonrası)', oz.netOgr)}${br('Diğer gelirler', oz.diger)}${br('TOPLAM GELİR', oz.topGelir, true)}${br('Personel giderleri', oz.personel)}${br('Norm kadro açığı', oz.normAcik)}${br('Genel işletme giderleri', oz.isletme)}${tahminiKalemler().map(([a, v]) => br('&nbsp;&nbsp;bunun içinde: ' + esc(a), v)).join('')}${br('TOPLAM GİDER', oz.topGider, true)}${br('VERGİ ÖNCESİ KÂR / ZARAR', oz.vok, true)}${br(R.hedef.bilgi ? 'Bilgi: hedef kâr oranına göre kâr' : 'Hedeflenen vergi öncesi kâr', R.hedef.tutar)}${br(R.hedef.bilgi ? 'Bilgi: hedefe göre fark' : 'Hedefe göre fark', R.hedef.fark)}</tbody></table></div>
<h3>İndirimlerin gelire maliyeti (KDV hariç, TL)</h3><div class="tw"><table><thead><tr><th>İndirim</th><th>Vazgeçilen gelir</th><th>Net gelire oranı</th></tr></thead><tbody>${indTbl || '<tr><td colspan="3">İndirim girilmemiş</td></tr>'}</tbody></table></div><p class="sub" style="margin:4px 0 0">Her satır, o indirim hiç uygulanmasaydı aynı ücretlerle elde edilecek ek gelirdir. İndirimler birbirini etkilediği için satırların toplamı toplam indirim tutarından farklıdır.</p></div>
<div><h3>Riskler ve dikkat edilecekler</h3><ul class="yon-r">${risk.map((x) => `<li>${x}</li>`).join('')}</ul><h3>Ders planı</h3><p class="sub" style="margin:0">${plan}</p></div></div>
<p class="sub yon-f">Efektif indirim oranı ${F(g.efektifIndirim, 'pct')} · Öğrenci başı toplam maliyet ${F(g.ogrMaliyet, 'int')} TL · Tahmini değerler (sonraki yılın asgari ücreti, vergi dilimleri, ÜFE-TÜFE ortalaması) resmî değerler açıklanınca güncellenmelidir.</p></div>`;
};

// ---------------------------------------------------------------- Özet
function trOz(t, i) { return `<tr><td class="l">${esc(t.sinif)}</td>${td(F(t.ogr, 'int'))}${td(F(t.sube, 'int'))}${td(F(t.gecenYil, 'z'))}${td(F(t.tavan, 'z'))}${td(F(t.gerekli, 'int'))}${td('<b>' + F(t.uygulanan, 'int') + '</b>')}${td(F(t.artis, 'pct'))}<td class="c${String(t.durum).indexOf('TAVAN') >= 0 ? ' amber' : ''}">${esc(t.durum)}</td>${td(F(t.etut, 'z'))}${td(F(t.takviye, 'z'))}${td(F(t.yemek, 'z'))}${td(F(t.kitap, 'z'))}${td('<b>' + F(t.paket, 'int') + '</b>')}${td(F(t.paketArtis, 'pct'))}</tr>`; }
// Tek kâr oranı: tek paket kipinde Varsayımlar'da yalnız okul geneli hedef kâr oranı; kalem oranları ve diğer gelir payı gizli
RENDER.varsayim = function () {
  const on = $('#odenekNot'), od = R.odenek, ek = R.ek, rs = $('#riskSonuc');
  if (on) on.innerHTML = E.N(S.params.odenekNet) > 0 ? ` <b>Hesap:</b> brüt ${F(od.brut0, 'd2')} TL × (1 + ${F(od.artis, 'pct')}) = ${F(od.brut, 'd2')} TL; ${F(od.kisi, 'int')} kişi, yıllık maliyet ${F(od.maliyet, 'int')} TL.${od.vergi > 0.005 ? ` Açıklanan tutarı aşan kısmın gelir vergisi ${F(od.vergi, 'int')} TL; bu vergi yüzünden brüt büyür (kişi başı ortalama ${F(od.brutTop / od.kisi, 'd2')} TL).` : ''}` : '';
  if (rs) rs.innerHTML = Math.abs(ek.toplam) > 0.5 || ek.kayip > 0.5 ? `<div class="msg i">Gidere yazılan: tahsil edilemeyen ${F(ek.tahsil, 'int')} TL, POS komisyonu ${F(ek.pos, 'int')} TL, yıl içi ayrılış ${F(ek.ayrilis, 'int')} TL (alınmayan ücret ${F(ek.kayip, 'int')} − azalan gider ${F(ek.tasarruf, 'int')}). Toplam <b>${F(ek.toplam, 'int')} TL</b>; fiyat maliyetten belirleniyorsa ücrete de girer.</div>` : '';
  $$('.ciftGider').forEach((el) => { el.innerHTML = ciftGiderHtml(); }); kiraDgYaz();
  const vs = $('#vukSinirNot'), fv = S.fatura && S.fatura.vukSinir, y26 = R.ig.top.y26;
  if (vs) vs.textContent = fv ? (Math.abs(E.N(y26.sinir) - fv.sinir) >= 1 ? `Okulist Analiz’deki sınır ${fmt(fv.sinir, 'int')} TL (${fv.yil}); buradaki farklı. İkisi aynı olmalıdır.` : `Okulist Analiz’deki sınır (${fv.yil}). Boş bırakılırsa o kullanılır.`) : 'Boşsa sınır aranmaz. 260 / 264 planlanan alımında kullanılır.';
  const hn = $('#hedefMarjNot'); if (hn) hn.textContent = R.fiyatKurali === 'mebbis' ? 'Bu çalışmada eğitim, etüt ve yemek ücreti MEB tavanından / geçen yıl fiyatından gelir: bu oran onları değiştirmez, yalnız karşılaştırmada ve fiyatı maliyetten bulunan kalemlerde (kitap-kırtasiye) kullanılır.' : '';
  const ko = $('#kucukOran'), kk = [['sadakat', 'Kayıt yenileme'], ['kardesIndirim', 'Kardeş'], ['personelIndirim', 'Personel çocuğu'], ['idariIndirim', 'İdari personel çocuğu'], ['finansalOran', 'Peşin']].map(([k, a]) => [a, S.params[k]]).concat(S.params.donem.map((d, i) => [`${i + 1}. dönem`, d.indirim])).filter(([, v]) => E.N(v) > 0 && E.N(v) < 0.01);
  if (ko) ko.innerHTML = kk.length ? `<div class="msg w">⚠ Binde bir düzeyinde indirim: ${kk.map(([a, v]) => `${a} %${NF2.format(E.N(v) * 100)}`).join(', ')}. Kutuya yüzde yazılır: %35 için 35 (0,35 değil).</div>` : '';
  const pk = S.params.fiyatKurali !== 'kademe';
  $$('#v-varsayim .kalem-marj').forEach((el) => { el.style.display = pk ? 'none' : ''; });
  const et = $('#hedefMarjEt'); if (et) et.textContent = pk ? 'Hedef kâr oranı – okul geneli, bütün kalemler (toplam gider üzerine; diğer gelirlerin tamamı sayılır)' : 'Hedef kâr marjı – eğitim ve takviye ders (toplam maliyet üzerine)';
};
function kalemKarHtml() {
  const k = R.kalemKar || []; if (!k.length) return '';
  const top = k.reduce((a, x) => ({ gider: a.gider + x.gider, gelir: a.gelir + x.gelir }), { gider: 0, gelir: 0 }), dg = R.derived.digerToplam || 0;
  const satir = (l, gi, ge) => `<tr><td class="l">${l}</td>${td(F(gi, 'int'))}${td(F(ge, 'int'))}${td(F(ge - gi, 'int'))}${td(gi > 0 ? F((ge - gi) / gi, 'pct') : '–')}</tr>`;
  return `<div class="card" id="kalemKar"><h2>Kalem bazında kâr (bilgi, KDV hariç, yıllık)</h2>
<p class="sub">${S.params.fiyatKurali === 'mebbis' ? 'Fiyatlar MEB tavanından gelir; kâr sonuçtur. Bu tablo yalnız bilgidir.' : S.params.fiyatKurali === 'paket' ? `Fiyatlar okul geneli tek hedef kâr oranına (%${F(E.N(S.params.hedefMarj) * 100, 'd1')}) göre dağıtılır; kâr hangi kalemden gelirse gelsin hedefe sayılır. Bu tablo yalnız bilgidir.` : 'Kademe bazında kuralda her kalemin kendi hedef kâr oranı vardır; bu tablo yalnız bilgidir.'}${S.params.fiyatKurali !== 'kademe' && !E.blank(S.params.kitapUygulamaOran) ? ` Kitap-kırtasiye geliri <b>uygulama fiyatından</b>: ilan fiyatı (MEB tavanı) × %${F(E.N(S.params.kitapUygulamaOran) * 100, 'd1')}; Veli Ücret Listesi ve sözleşmede ilan fiyatı yer alır.` : ''}</p>
<div class="tw"><table><thead><tr><th>Kalem</th><th>Gider</th><th>Gelir</th><th>Kâr</th><th>Kâr / gider</th></tr></thead><tbody>
${k.map((x) => satir(esc(x.kal === 'Eğitim' ? 'Eğitim + etüt' : x.kal), x.gider, x.gelir)).join('')}${satir('Diğer gelirler', 0, dg)}
<tr class="tot"><td>TOPLAM</td>${td(F(top.gider, 'int'))}${td(F(top.gelir + dg, 'int'))}${td(F(top.gelir + dg - top.gider, 'int'))}${td(top.gider > 0 ? F((top.gelir + dg - top.gider) / top.gider, 'pct') : '–')}</tr></tbody></table></div></div>`;
}
RENDER.ozet = function () {
  const oz = R.ozet, t = oz.tabloTop, g = oz.gosterge, gz = gecersizMi() ? ' style="display:none"' : '';
  const brow = (l, v, o) => `<tr class="${o || ''}"><td>${l}</td>${td(F(v, 'int'))}${td(F(oz.perOgr(v), 'int'))}</tr>`;
  // Kurumlar vergisi hesabı: 25x alımları matraha geri eklenir, yalnız amortisman düşülür (VUK md. 313/315)
  const kvSatirlari = () => {
    const k = oz.kvDetay, omur = k.satir.map((a) => `${esc(a.kod)}: ${F(a.omur, 'int')} yıl`).join(', ');
    return `<tr class="sec" id="kvHesap"><td colspan="3">KURUMLAR VERGİSİ HESABI</td></tr>${brow('Vergi öncesi kâr / zarar', k.vok)}${brow('Eklenen: 253–255 sabit kıymet alımları (vergide gider yazılmaz)', k.alim)}${brow(`Düşülen: bu yılın alımlarının amortismanı (${omur}; Varsayımlar)`, -k.amortYeni)}${brow('Düşülen: önceki yıllarda alınanların bu yılki amortismanı', -k.amortOnceki)}${k.kkeg > 0.5 ? brow('Eklenen: tahsil edilemeyen alacak (kanunen kabul edilmeyen gider)', k.kkeg) : ''}${brow('Kurumlar vergisi matrahı', k.matrah, 'tot')}${R.ek.tahsil > 0.5 && !(k.kkeg > 0.5) ? `<tr id="supheliNot"><td colspan="3" class="l o"><small>Matrahta tahsil edilemeyen alacak (${F(R.ek.tahsil, 'int')} TL) gider sayılmıştır: şüpheli alacak karşılığının gider yazılması koşullara bağlıdır; mali müşavirinizden teyit edin.</small></td></tr>` : ''}`;
  };
  $('#v-ozet').innerHTML = `
<div class="card"><h2>Kayıt ücreti önerisi (KDV dahil, yıllık, katılımcı başı)</h2>
<div class="tw st sbt s1"><table><thead><tr>${['Sınıf', 'Öğrenci', 'Şube', 'Geçen yıl eğitim ücreti', 'MEB tavanı', 'Maliyet esaslı gerekli', 'UYGULANAN EĞİTİM ÜCRETİ', 'Artış', 'Durum', 'Etüt', 'Takviye ders', 'Yemek', 'Kitap-kırtasiye', 'TOPLAM PAKET', 'Paket artışı'].map((h) => th(h)).join('')}</tr></thead><tbody>
${oz.tablo.map(trOz).join('')}
<tr class="tot"><td>TOPLAM / ORTALAMA (katılımcı ağırlıklı)</td>${td(F(t.ogr, 'int'))}${td(F(t.sube, 'int'))}${td(F(t.gecenYil, 'z'))}${td(F(t.tavan, 'z'))}${td(F(t.gerekli, 'int'))}${td(F(t.uygulanan, 'int'))}${td(F(t.artis, 'pct'))}<td></td>${td(F(t.etut, 'z'))}${td(F(t.takviye, 'z'))}${td(F(t.yemek, 'z'))}${td(F(t.kitap, 'z'))}${td(F(t.paket, 'int'))}${td(F(t.paketArtis, 'pct'))}</tr></tbody></table></div>
<p class="sub">Paket = Eğitim + Etüt + Yemek + Kitap-Kırtasiye (Takviye hariç). ${R.paket && R.paket.aktif ? 'Tek paket fiyat: fiyat grubunda Eğitim + Etüt + Yemek aynıdır; Eğitim MEB tavanından, Etüt paketi yemek tabanına kadar doldurur (kendi tavanına kadar), Yemek paketten kalandır.' : R.fiyatKurali === 'mebbis' ? 'Ücret Esaslı: eğitim, etüt, takviye ve kitap-kırtasiye geçen yılın fiyatına uygulanan MEB tavanından, yemek geçen yıl fiyatı + enflasyondan gelir; fiyat maliyetten ya da kâr hedefinden belirlenmez.' : 'Kademe içinde Eğitim + Etüt toplamı aynıdır; Eğitim sınıfın MEB tavanına kadar, kalanı Etüt olarak yazılır. Tavanlar yüzünden kalan açık, okul genelinde tek olan Yemek ücretiyle dengelenir.'}</p>
<div class="row noprint"><button class="btn" data-act="csv-ozet">CSV indir</button><button class="btn" data-act="print-oz">Yazdır</button></div></div>
${gecersizMi() ? '' : kalemKarHtml()}<div class="card"${gz}><h2>Öğrenci sayısına göre sonuç</h2>
<p class="sub">Öğrenci sayısı dönem başında kesinleşir; fiyat kararını üç olasılıkla birlikte verin. <span id="ozetOgrNot">${ogrSenaryoNotu()}</span> Şube açma / birleştirme ve norm kadro ihtiyacı Senaryolar’daki kurallarla hesaplanır. Öğrenci artınca yeni şube ve kadro gerekirse kâr azalabilir.</p>
<div class="row noprint"><div class="fld" style="margin:0"><label>Düşük</label>${sel('params.senDusuk', [[-0.05, '−%5'], [-0.1, '−%10'], [-0.15, '−%15'], [-0.2, '−%20']], { t: 'sel-n' })}<span class="unit"></span></div><div class="fld" style="margin:0"><label>Yüksek</label>${sel('params.senYuksek', [[0.03, '+%3'], [0.05, '+%5'], [0.1, '+%10']], { t: 'sel-n' })}<span class="unit"></span></div></div>
<div class="tw"><table><thead><tr><th>Olasılık</th><th>Öğrenci</th><th>Şube</th><th>Net öğrenci geliri</th><th>Vergi öncesi kâr</th></tr></thead><tbody>${R.senaryo.uc.map((u) => `<tr class="${u.ad === 'Beklenen' ? 'tot' : ''}"><td class="l">${u.ad}${u.oran ? ` (${u.oran > 0 ? '+' : '−'}%${Math.round(Math.abs(u.oran) * 100)})` : ''}</td>${td(F(u.ogr, 'int'))}${td(F(u.sube, 'int'))}${td(F(u.net, 'int'))}<td class="n ${u.kar < 0 ? 'redc' : ''}">${gecersizMi() ? '–' : F(u.kar, 'int')}</td></tr>`).join('')}
<tr><td class="l"><b>Başa baş öğrenci sayısı</b> (kâr = 0)</td>${td(gecersizMi() ? '–' : F(basabasOgr(), 'int'))}<td colspan="3" class="l o">${R.senaryo.basabasBirlesik ? `planın ${fmt(Math.abs(R.senaryo.basabasBirlesik.delta), 'pct')} altı` : ''}</td></tr></tbody></table></div>
${ogrFaturaHtml()}</div>
<div class="card noprint"><h2>Planı Okulist Analiz programına aktar</h2>
<p class="sub">Bu planı dosya olarak indirin ve Okulist Analiz programındaki <b>Bütçe – Gerçekleşen</b> sayfasından yükleyin. Program planı dondurur ve yıl boyunca gelen faturaları ay ay bu planla karşılaştırır.</p><details class="ayr"><summary>Ayrıntılar</summary><ul><li>Gider kalemleri Aylık Dağılım’a göre aylara bölünür; Aylık Dağılım yoksa eşit bölünür.</li><li>Personel gideri bordrodan aylık gelir.</li><li>Aynı yıl için birden çok sürüm yüklenebilir.</li></ul></details>
<div class="row"><div class="fld" style="margin:0"><label>Planın adı</label>${sel('ui.planAdi', ['Kayıt Ücreti Çalışması', 'Yıllık Bütçe', 'Revize plan'])}<span class="unit"></span></div><button class="btn pri" data-act="plan-indir">Planı indir (JSON)</button></div></div>
<div class="grid2"${gz}>
<div class="card"><h2>Bütçe sonucu (uygulanan ücretlerle, KDV hariç)</h2><div class="tw"><table><thead><tr><th>Kalem</th><th>Tutar (TL)</th><th>Öğrenci başı</th></tr></thead><tbody>
${brow('Brüt öğrenci geliri – liste fiyatıyla (KDV dahil)', oz.brut)}${brow('İndirimler (erken kayıt, sadakat, kardeş, burs, personel çocuğu, peşin, muaf)', oz.indirim)}${brow('Hesaplanan KDV (−)', oz.kdv)}${brow('NET ÖĞRENCİ GELİRİ', oz.netOgr, 'tot')}${brow('Diğer gelirler (yaz okulu, kıyafet, servis, vade geliri vb.)', oz.diger)}${brow('TOPLAM GELİR', oz.topGelir, 'tot')}
<tr class="sec"><td colspan="3">GİDERLER</td></tr>${brow(R.ekDers.toplam > 0.5 ? 'Personel giderleri (bordro ve ek ders)' : 'Personel giderleri (bordro, isim bazında)', oz.personel)}${R.odenek.maliyet > 0.5 ? brow('&nbsp;&nbsp;bunun içinde: Hazırlık ödeneği', R.odenek.maliyet) : ''}${ekDersSatirlari().map(([a, t], i) => brow(i ? '&nbsp;&nbsp;&nbsp;&nbsp;' + a : '&nbsp;&nbsp;bunun içinde: ' + a, t, i ? '' : 'ekDersSatir')).join('')}${brow('Norm kadro açığı (planlanan ilave)', oz.normAcik)}${brow(`Genel işletme giderleri (sabit kıymet alımları${R.ig.top.t26 > 0 ? ', 260 / 264 amortismanı' : ''} ve Diğer Giderler dahil)`, oz.isletme)}${EK_GIDER.filter(([, , k]) => Math.abs(R.ek[k]) > 0.5).map(([, ad, k]) => brow('&nbsp;&nbsp;bunun içinde: ' + ad, R.ek[k])).join('')}${brow('TOPLAM GİDER', oz.topGider, 'tot')}
${brow('VERGİ ÖNCESİ KÂR / ZARAR', oz.vok, 'tot')}${brow(R.hedef.bilgi ? 'Bilgi: hedef kâr oranına göre kâr' : R.fiyatKurali === 'kademe' || !hedefYeni(S.params) ? 'Hedeflenen vergi öncesi kâr (marjlar + mahsup edilmeyen diğer gelir)' : 'Hedeflenen vergi öncesi kâr (toplam gider × hedef kâr oranı)', R.hedef.tutar)}<tr><td>${R.hedef.bilgi ? 'Bilgi: hedefe göre fark' : 'Hedefe göre fark (− = MEB tavanı / karar nedeniyle açık)'}</td><td class="n ${R.hedef.fark < -0.5 && !R.hedef.bilgi ? 'redc' : ''}">${F(R.hedef.fark, 'int')}</td>${td(F(oz.perOgr(R.hedef.fark), 'int'))}</tr>${kvSatirlari()}${brow('Kurumlar vergisi (−)', oz.kv)}${brow('VERGİ SONRASI KÂR / ZARAR', oz.vsk, 'tot')}</tbody></table></div></div>
<div class="card"><h2>Göstergeler</h2><div class="tw"><table><tbody>
<tr><td>Öğrenci sayısı</td>${td(F(g.ogr, 'int'))}</tr><tr><td>Şube sayısı / şube başı öğrenci</td>${td(F(g.sube, 'int') + ' / ' + F(g.subeBasi, 'd1'))}</tr><tr><td>Personel sayısı / öğretmen sayısı (Eğitim grubu)</td>${td(F(g.personel, 'int') + ' / ' + F(g.ogretmen, 'int'))}</tr><tr><td>Öğretmen başına öğrenci</td>${td(F(g.ogretmenBasi, 'd1'))}</tr><tr><td>Personel gideri / toplam gelir</td>${td(F(g.personelGelir, 'pct'))}</tr><tr><td>Öğrenci başı toplam maliyet (KDV hariç)</td>${td(F(g.ogrMaliyet, 'int'))}</tr><tr><td>Vergi öncesi kâr marjı: gelire göre / maliyete göre (hedef marjla aynı tanım)</td>${td(gecersizMi() ? '–' : F(g.marj, 'pct') + ' / ' + F(g.marjMaliyet, 'pct'))}</tr><tr><td>Hedeflenen kâr / toplam gider (maliyete göre hedef oranı)</td>${td(F(R.hedef.oran, 'pct'))}</tr><tr><td>Efektif indirim oranı</td>${td(F(g.efektifIndirim, 'pct'))}</tr><tr><td>MEB tavanı nedeniyle sınırlanan sınıf × kalem</td>${td(F(g.tavanSinirli, 'int'))}</tr><tr><td>Etüt alan / takviye ders alan öğrenci</td>${td(F(g.etutAlan, 'int') + ' / ' + F(g.takviyeAlan, 'int'))}</tr><tr><td>Norm kadro – eksik kişi (şube / öğrenci / sabit ölçütlü)</td>${td(F(g.normEksik, 'int'))}</tr><tr><td>Norm kadro – açık / fazla haftalık ders saati (branş)</td>${td(F(g.normAcikSaat, 'int') + ' / ' + F(g.normFazlaSaat, 'int'))}</tr><tr><td>Norm kadro açığının yıllık maliyeti</td>${td(F(oz.normAcik, 'int'))}</tr><tr><td>Eğitim / idari / destek personeli sayısı</td>${td(F(g.egitimPersonel, 'int') + ' / ' + F(g.idariPersonel, 'int') + ' / ' + F(g.destekPersonel, 'int'))}</tr></tbody></table></div></div></div>
<div class="card"><h2>Kontroller – tümü TAMAM olmalıdır</h2>${girisKontrolHtml()}<div class="tw"><table><thead><tr><th>Kontrol</th><th>Değer</th><th>Durum</th></tr></thead><tbody>
${oz.kontrol.map((k) => `<tr><td style="white-space:normal">${esc(k.ad)}</td>${td(F(k.v, 'int'))}<td class="c ${k.bilgi ? '' : k.ok ? 's-ok' : 's-bad'}"><b>${k.bilgi ? 'BİLGİ' : k.ok ? 'TAMAM' : 'UYARI'}</b></td></tr>`).join('')}
<tr><td style="white-space:normal">Nakit açığı: en düşük kümülatif nakit (ay sonu) – bilgi, uyarı sayısına girmez (<a class="lnk" data-go="nakit">Nakit Akışı</a>)</td>${td(gecersizMi() ? '–' : F(R.nakit.bilgi.enDusuk, 'int'))}<td class="c"><b>${gecersizMi() ? 'HESAPLANMADI' : R.nakit.bilgi.enDusuk < 0 ? 'BİLGİ: ' + esc(R.nakit.bilgi.enDusukAy) : 'TAMAM'}</b></td></tr>
<tr class="tot"><td>UYARI sayısı</td>${td(F(oz.uyariSayisi, 'int'))}<td></td></tr></tbody></table></div>${istegeHtml()}</div>`;
};

// ---------------------------------------------------------------- Ücret Hesabı
// 3.3 Karar tablosuna “Kitap uygulama fiyatı” sütunu (yalnız tek paket kipinde görünür)
function kararGrid(h) {
  let n = 0;
  return h.replace('</th></tr></thead>', '</th><th class="inh kitapUygSut">Kitap uygulama fiyatı</th></tr></thead>')
    .replace(/<\/td><\/tr>/g, () => `</td><td class="inc kitapUygSut">${inp(`ucret.kitapUyg.${n++}`, 'num')}</td></tr>`);
}
function viewUcret() {
  const CL = ['Eğitim', 'Etüt', 'Takviye ders', 'Yemek', 'Kitap-kırtasiye'];
  const grid = (key, g) => `<div class="tw"><table><thead><tr><th>Sınıf</th><th>Kademe</th>${CL.map((c) => th(c, 'inh')).join('')}</tr></thead><tbody>${S.ogr.map((o, i) => `<tr><td class="l">${esc(o.ad)}</td><td>${esc(o.kademe)}</td>${[0, 1, 2, 3, 4].map((j) => `<td class="inc">${inp(`ucret.${key}.${i}.${j}`, 'num', { g, r: i, c: j })}</td>`).join('')}</tr>`).join('')}</tbody></table></div>`;
  const PG = [['A', 'Anaokulu'], ['IO', 'İlkokul ve Ortaokul'], ['I', 'İlkokul'], ['O', 'Ortaokul']];
  const politika = `<div class="card" id="fiyatPolitikasi"><h2>Fiyat politikası</h2>
<div class="grid2"><div>
<div class="fld"><label>Fiyatlandırma kuralı</label>${sel('params.fiyatKurali', [['paket', 'Maliyet Esaslı – tek paket fiyat (Eğitim → Etüt → Yemek)'], ['kademe', 'Maliyet Esaslı – kademe bazında'], ['mebbis', 'Ücret Esaslı – geçen yıl MEBBİS fiyatı + resmî artış']])}<span class="unit"></span></div>
<div class="fld paket-alan"><label>Etüt ücreti</label>${sel('params.etutKurali', [['tavan', 'Her sınıfta kendi MEB tavanından'], ['doldur', 'Önce etüt dolsun (paket − eğitim − yemek tabanı)'], ['ortak', 'Kademenin ortak tutarına tamamlar']])}<span class="unit"></span></div>
<div class="fld paket-alan"><label>Hedef aşılırsa yemeğe artış yapılmaz</label>${sel('params.yemekArtisYok', [[0, 'Hayır – fazla kâr kalır'], [1, 'Evet – yemek geçen yıl fiyatında kalır']], { t: 'sel-n' })}<span class="unit"></span></div>
<div class="fld paket-alan"><label>Kitap-kırtasiye uygulama oranı</label>${inp('params.kitapUygulamaOran', 'pct', { min: 0, max: 1 })}<span class="unit" title="İlan fiyatı her sınıfta MEB tavanıdır (Veli Ücret Listesi ve sözleşmede bu; tavanı olmayan sınıfta maliyetten). Boş: gelir maliyet + kârdan çıkan fiyatla. Yazılırsa: gelir ilan × oran üzerinden.">?</span></div>
<div class="fld paket-alan"><label>Ortaokul ayrı fiyat grubu</label>${sel('params.ortaokulAyri', [[0, 'Hayır – İlkokul ve Ortaokul aynı fiyat'], [1, 'Evet – Ortaokul ayrı']], { t: 'sel-n' })}<span class="unit"></span></div>
</div><div><p class="sub paket-alan" style="margin-top:0">Her grupta veli <b>tek paket</b> (Eğitim + Etüt + Yemek) öder. Sınıf bazında sırayla: <b>Eğitim</b> kendi MEB tavanından (kullanılmayan tavan sonraki yıllara taşınmaz); <b>Etüt</b> seçime göre: <i>her sınıfta kendi MEB tavanından</i> (varsayılan; paket aynı kalır, yemek dengeler – tavanı yüksek sınıfta yemek düşer, tabanın altına inebilir), <i>önce etüt dolsun</i> (etüt = paket − eğitim − yemek tabanı, kendi tavanını aşmaz) ya da <i>kademenin ortak tutarına tamamlar</i>; geçen yıl etüdü boş olan sınıfta tavan yoktur; <b>Yemek</b> = paket − eğitim − etüt (yemek ve servis fiyatı serbesttir). <b>Yemek sınırı:</b> yemek, geçen yıl ilan fiyatının enflasyon artışı (ilk 4 ay ${YIL(0)}, sonraki 8 ay ${YIL(1)} enflasyonu) + 30 puan üzerine çıkarsa fazlası geçen yıl etüdü olmayan sınıfta etüde eklenir; böyle bir etüt yoksa sınır aşılır ve uyarı çıkar. MEB tavanının üstüne fiyat yazılamaz. <b>Alt sınır:</b> paket, yemeği geçen yıl ilan fiyatının altına düşürmez; bu sınıra varılırsa hedef kâr aşılır ve fazla kâr kalır (3.3 Karar’dan düşürerek dengelenebilir) – “Hedef aşılırsa yemeğe artış yapılmaz” seçilirse yemek her sınıfta geçen yıl fiyatında kalır, paket sınıftan sınıfa değişebilir. Paket boşsa maliyet + hedef kârı (indirimler düştükten sonra) karşılayan en düşük tutar önerilir; kurum makul gördüğü tutarı yazabilir. Böylece yemek her sınıfta tabanda kalır; yalnız etüt tavanı yetmeyen sınıfta paket aynı kalır, aradaki fark o sınıfın yemeğine eklenir. Takviye ve kitap-kırtasiye paketin dışındadır. 3.3 Karar’a yazılan fiyat her zaman önce gelir. <b>Kademe başı farkı</b> yazılırsa 1. ve 5. sınıfın paketi o kadar yüksek olur: fark eğitime (MEB tavanına kadar), gerekirse etüde eklenir, yemek aynı kalır; öbür sınıfların önerilen paketi hedef kâra göre buna uyar.</p>
<p class="sub kademe-alan">Kademe bazında: kademe içinde ortak Eğitim + Etüt, okul geneli tek Yemek ücreti.</p>
<p class="sub mebbis-alan">Ücret Esaslı Kayıt Belirleme Çalışması: eğitim, etüt, takviye ve kitap-kırtasiye geçen yıl fiyatının MEB tavanından; yemek geçen yıl fiyatı + enflasyon; geçen yıl fiyatı olmayan kalemde maliyet + hedef kâr. Fiyatlar <a class="lnk" data-go="fiyat">Fiyatlar</a> sayfasından girilir; bu sayfa hesabın ayrıntısıdır.</p></div></div>
<div class="paket-alan"><div class="tw"><table id="tblPaket"><thead><tr><th>Fiyat grubu</th><th>Öğrenci</th><th class="inh">Paket (elle; boşsa öneri)</th><th>Uygulanan paket</th><th class="inh" title="Giriş sınıflarının (1. ve 5. sınıf) paketi grubun paketinden bu kadar yüksek olur (yıllık, KDV dahil). Fark eğitim ücretine eklenir (MEB tavanına kadar; giriş sınıfı katsayısı), yemek aynı kalır. Boş: fark yok.">Kademe başı farkı (1. ve 5. sınıf, TL)</th><th title="Paket − yemek tabanı. Etüt tavanı yetmeyen sınıfta eğitim + etüt bundan azdır; fark o sınıfın yemeğine gider.">Eğitim + etüt (paket − yemek tabanı)</th><th>Yemek (en düşük – en yüksek)</th><th>Yemek tabanı (maliyet + kâr)</th><th>Gerçek yemek maliyeti (öğrenci başı)</th><th title="Eğitim tavanın altında belirlenirse gelecek yılın MEB tavanı bu kadar düşük hesaplanır (öğrenci sayısıyla çarpılmış toplam; bu yılın geliri değişmez, fark yemekte dengelenir).">Kullanılmayan eğitim tavanı – gelecek yıl tavanında kaybolan pay (toplam)</th><th>Uyarı</th></tr></thead><tbody>
${PG.map(([id, ad]) => `<tr data-pg="${id}"><td class="l"><b>${ad}</b></td><td class="n o">${outc(`paket.g.${id}.ogr`)}</td><td class="inc">${inp(`params.paketElle.${id}`, 'num', { phf: `paket.g.${id}.otomatik` })}</td><td class="n"><b>${outc(`paket.g.${id}.paket`)}</b></td><td class="inc">${id === 'A' ? '' : inp(`params.kademeFark.${id}`, 'num', { min: 0 })}</td><td class="n o" data-pgo="${id}"></td><td class="n o" data-pgy="${id}"></td><td class="n o">${outc(`paket.g.${id}.yemekTaban`)}</td><td class="n o">${outc(`paket.g.${id}.yemekMaliyet`)}</td><td class="n o">${outc(`paket.g.${id}.gelecekEtki`)}</td><td class="l" data-pgu="${id}" style="font-size:12px"></td></tr>`).join('')}
</tbody></table></div>
<h3>Tek fiyat altında kademelerin maliyet konumu (öğrenci başı, KDV hariç)</h3><div id="r-paket-maliyet"></div></div></div>`;
  return `${politika}
<div class="bar">1. Dağıtım anahtarları</div><div id="r-dag"></div>
<div class="bar">2. Maliyet havuzları (yıllık, KDV hariç)</div><div id="r-havuz"></div>
<div class="bar">3. Sınıf bazında kayıt ücreti (katılımcı başı, yıllık, KDV dahil)</div>
<div class="fatura-bilgi" data-yer="ucret"></div><h3>3.1 Geçen yıl ilan edilen ücretler (giriş)</h3><p class="sub">MEB tavanının dayanağıdır. Giriş sınıflarında (Ana sınıfı, 1., 5.) kendi geçen yıl ücreti, devam sınıflarında bir alt sınıfın geçen yıl ücreti esas alınır. <b>Geçen yıl 0 bildirilen (ya da hiç bildirilmeyen) kalemde MEB tavanı uygulanmaz</b>; istediğiniz ücreti girebilirsiniz.</p>${grid('ilan', 'il')}
<h3>3.2 Önerilen ücretler (otomatik; MEB tavanını aşamaz)</h3><div id="r-oner"></div>
<h3>3.3 Karar (giriş; boş bırakılan kalemde önerilen uygulanır)</h3><p class="sub">Etüt için 0 yazabilirsiniz. Kademe içinde sınıflar arasında fark gerekiyorsa Yemek kararını sınıf bazında yazabilirsiniz.<span class="kitapUygSut"> Kitap-kırtasiye <b>ilan</b> fiyatıdır (MEB tavanı; Veli Ücret Listesi ve sözleşmede bu). <b>Kitap uygulama fiyatı</b> sütununa kurumun gerçekleşecek fiyat tahmini yazılabilir (ilanı aşamaz); boşsa Fiyat politikasındaki uygulama oranı, o da boşsa maliyet + kâr. Gelir ve kâr uygulama fiyatından hesaplanır.</span></p>${kararGrid(grid('karar', 'kr'))}
<h3>3.4 Uygulanan ücretler ve paket (otomatik)</h3><div id="r-uyg"></div>
<details class="card"><summary>3.5 Hesaplama detayı</summary><div id="r-detay"></div></details>
<div class="bar">4. Kademe özeti – uygulanan ücretlerle maliyetin karşılanması (KDV hariç)</div><div id="r-kademe"></div>
<div class="bar">5. Duyarlılık – gerekli eğitim ücretine etkisi (liste, KDV dahil, öğrenci başı)</div><div id="r-duyar"></div>
<p class="sub">Tahsil katsayısı = liste fiyatının ortalama tahsil edilen payı (erken kayıt, sadakat, kardeş, burs, personel çocuğu, peşin ödeme indirimleri sonrası). Takviye, yemek ve kitapta erken kayıt, sadakat, kardeş ve burs indirimi uygulanmaz. Muaf öğrenciler tüm ücretlerden muaftır. Maliyetler kademelere ve ücret kalemlerine dağıtılır.</p>`;
}
RENDER.ucret = function () {
  const m = R.motor;
  const pk = R.paket && R.paket.aktif;
  $$('#fiyatPolitikasi .paket-alan').forEach((el) => { el.style.display = pk ? '' : 'none'; });
  const mb = R.fiyatKurali === 'mebbis';
  $$('#fiyatPolitikasi .kademe-alan').forEach((el) => { el.style.display = pk || mb ? 'none' : ''; });
  $$('#fiyatPolitikasi .mebbis-alan').forEach((el) => { el.style.display = mb ? '' : 'none'; });
  $$('.kitapUygSut').forEach((el) => { el.style.display = pk || mb ? '' : 'none'; });
  $$('[data-path^="ucret.kitapUyg."]').forEach((el) => { const o = m[Number(el.dataset.path.split('.')[2])]; el.placeholder = o && (pk || mb) ? F(o.AWu, 'z') : ''; });
  $$('#tblPaket tr[data-pg]').forEach((tr) => { tr.style.display = R.paket.g[tr.dataset.pg] ? '' : 'none'; });
  $$('#tblPaket td[data-pgo]').forEach((tdc) => { const g = R.paket.g[tdc.dataset.pgo], ok = g && g.ortakKademe ? g.ortakKademe : []; tdc.textContent = !g ? '' : F(g.ustTutar, 'int'); });
  $$('#tblPaket td[data-pgy]').forEach((tdc) => { const g = R.paket.g[tdc.dataset.pgy]; tdc.textContent = !g ? '' : (g.yemekMin === g.yemekMax ? F(g.yemekMin, 'int') : `${F(g.yemekMin, 'int')} – ${F(g.yemekMax, 'int')}`); });
  $$('#tblPaket td[data-pgu]').forEach((tdc) => { const g = R.paket.g[tdc.dataset.pgu]; tdc.textContent = g ? g.uyari.join(' ') : ''; tdc.classList.toggle('amber', !!(g && g.uyari.length)); });
  const pm = $('#r-paket-maliyet');
  if (pm) pm.innerHTML = pk ? `<div class="tw"><table><thead><tr><th>Fiyat grubu</th><th>Kademe</th><th>Öğrenci</th><th>Maliyet (eğitim + yemek)</th><th>Gerekli (maliyet + hedef kâr)</th><th>Uygulanan paket (KDV hariç)</th><th>Paket – gerekli</th></tr></thead><tbody>${R.paket.gruplar.map((g) => g.maliyet.map((k) => { const net = g.paket / (1 + E.N(S.params.kdv)); return `<tr><td class="l">${esc(g.ad)}</td><td class="l">${esc(k.kademe)}</td>${td(F(k.ogr, 'int'))}${td(F(k.maliyetOgr, 'int'))}${td(F(k.gerekliOgr, 'int'))}${td(F(net, 'int'))}${td(F(net - k.gerekliOgr, 'int'), 'n' + (k.ogr > 0 && net < k.gerekliOgr ? ' redc' : ''))}</tr>`; }).join('')).join('')}</tbody></table></div><p class="sub">Paket KDV hariç tutarı, indirimler düşülmeden gösterilir; eksi değer o kademenin tek fiyat altında başka kademelerce desteklendiğini gösterir.</p>` : '';
  const k4 = KADEME.concat(['Toplam']);
  const rowD = (l, k) => `<tr><td class="l">${l}</td>${[0, 1, 2].map((j) => td(F(R.dag[k][j], 'pct'))).join('')}${td(F(R.dag[k].reduce((a, b) => a + b, 0), 'pct'))}</tr>`;
  $('#r-dag').innerHTML = `<div class="tw"><table><thead><tr><th>Anahtar</th>${KADEME.map((x) => th(x)).join('')}<th>Toplam</th></tr></thead><tbody>${['Öğrenci', 'Şube', 'Anaokulu', 'İlkokul', 'Ortaokul'].map((k) => rowD(k, k)).join('')}</tbody></table></div>`;
  const LB = { personel: 'Personel maliyeti (bordro, isim bazında)', norm: 'Norm kadro açığı (planlanan ilave)', genel: 'Genel işletme giderleri', mahsup: 'Diğer gelirlerden mahsup (−)', duzeltme: 'Katılımcı sayısına göre kademe düzeltmesi (±)', toplam: 'TOPLAM MALİYET', kar: 'Hedef kâr', gerekli: 'GEREKLİ NET GELİR (KDV hariç)', kat: 'Katılımcı öğrenci sayısı', basi: 'Katılımcı başı maliyet (KDV hariç)', esd: 'Tahsil eşdeğeri (Σ katılımcı × tahsil katsayısı)' };
  const KEYS = { 'Eğitim': ['personel', 'norm', 'genel', 'mahsup', 'toplam', 'kar', 'gerekli', 'kat', 'basi', 'esd'], 'Takviye Ders': ['personel', 'norm', 'genel', 'duzeltme', 'toplam', 'kar', 'gerekli', 'kat', 'basi', 'esd'], 'Yemek': ['personel', 'norm', 'genel', 'toplam', 'kar', 'gerekli', 'kat', 'basi', 'esd'], 'Kitap-Kırtasiye': ['personel', 'norm', 'genel', 'toplam', 'kar', 'gerekli', 'kat', 'basi', 'esd'] };
  const NAME = { 'Eğitim': 'EĞİTİM ÜCRETİ (etüt giderleri ve etüt geliri Eğitim’de izlenir)', 'Takviye Ders': 'TAKVİYE DERS ÜCRETİ', 'Yemek': 'YEMEK ÜCRETİ', 'Kitap-Kırtasiye': 'KİTAP-KIRTASİYE ÜCRETİ' };
  let hh = '';
  KAL4.forEach((kal) => {
    const h = R.havuz[kal];
    hh += `<div class="tw" style="margin-bottom:10px"><table><thead><tr><th>${NAME[kal]}</th>${k4.map((x) => th(x)).join('')}</tr></thead><tbody>` + KEYS[kal].map((k) => {
      const dec = k === 'esd' ? 'd1' : 'int';
      return `<tr class="${/toplam|gerekli/.test(k) ? 'tot' : ''}"><td>${LB[k]}</td>${[0, 1, 2].map((j) => td(F(h[k][j], dec))).join('')}${td(F(h.tot[k], dec))}</tr>`;
    }).join('') + '</tbody></table></div>';
  });
  hh += `<div class="tw"><table><tbody><tr class="tot"><td>TOPLAM MALİYET – tüm kalemler (mahsup öncesi)</td>${[0, 1, 2].map((j) => td(F(R.havuz.toplamTum[j], 'int'))).join('')}${td(F(R.havuz.toplamTumE, 'int'))}</tr><tr><td>Kontrol: İşletme Giderleri toplamıyla fark (0 olmalı)</td><td colspan="3"></td><td class="n ${Math.abs(R.havuz.kontrol) >= 1 ? 'redc' : 'okc'}">${F(R.havuz.kontrol, 'int')}</td></tr></tbody></table></div>`;
  $('#r-havuz').innerHTML = hh;
  const dcell = (v, durum) => `<td class="c${String(durum).indexOf('TAVAN') >= 0 ? ' amber' : ''}" style="font-size:11.5px">${esc(durum)}</td>`;
  $('#r-oner').innerHTML = `${fiyatEksikHtml()}<div class="tw st sbt s1"><table><thead><tr><th>Sınıf</th><th>Kademe</th><th>Eğitim</th><th>Durum</th><th>Etüt</th><th>Durum</th><th>Takviye ders</th><th>Durum</th><th>Yemek</th><th>Kitap-kırtasiye</th><th>Durum</th></tr></thead><tbody>${m.map((o) => `<tr><td class="l">${esc(o.A)}</td><td>${esc(o.B)}</td>${td(`<b>${F(o.O, 'int')}</b>`, 'n' + (String(o.P).indexOf('TAVAN') >= 0 ? ' amber' : ''))}${dcell(0, o.P)}${td(F(o.V, 'z'), 'n' + (String(o.W).indexOf('TAVAN') >= 0 ? ' amber' : ''))}${dcell(0, o.W)}${td(F(o.AD, 'z'), 'n' + (String(o.AE).indexOf('TAVAN') >= 0 ? ' amber' : ''))}${dcell(0, o.AE)}${td(F(o.AL, 'z'))}${td(F(o.AT, 'z'), 'n' + (String(o.AU).indexOf('TAVAN') >= 0 ? ' amber' : ''))}${dcell(0, o.AU)}</tr>`).join('')}</tbody></table></div>
<p class="sub">${pk ? 'Tek paket fiyat: Eğitim tavandan; Etüt paketi yemek tabanına kadar doldurur (kendi tavanına kadar); Yemek paketten kalan. Durum sütunları paket hesabını açıklar.' : 'Sarı: MEB tavanına takıldı ve gerekli toplam ücrete ulaşılamadı (açık Yemek ücretiyle dengelenir). Etüt: Eğitim tavanını aşan kısımdır; Eğitim yeterliyse 0. Yemek okul genelinde tek ücrettir.'}</p>`;
  $('#r-uyg').innerHTML = `${fiyatEksikHtml()}<div class="tw st sbt s1"><table><thead><tr><th>Sınıf</th><th>Kademe</th><th>Eğitim</th><th>Etüt</th><th>Takviye ders</th><th>Yemek</th><th>Kitap-kırtasiye</th><th>TOPLAM PAKET (takviye hariç)</th><th>Geçen yıl paket</th><th>Paket artışı</th></tr></thead><tbody>${m.map((o) => `<tr><td class="l">${esc(o.A)}</td><td>${esc(o.B)}</td>${td(F(o.R, 'int'), 'n' + (o.K > 0 && o.R > o.K ? ' redc' : ''))}${td(F(o.E === 0 ? 0 : o.Y, 'z'))}${td(F(o.F === 0 ? 0 : o.AG, 'z'))}${td(F(o.AO, 'z'))}${td(F(o.AW, 'z') + (o.AWu !== o.AW && !Number.isNaN(o.AW) ? `<div class="sub" style="font-size:11px">uygulama ${F(o.AWu, 'z')}</div>` : ''))}${td(`<b>${F(o.AX, 'int')}</b>`)}${td(F(o.AY, 'z'))}${td(F(o.AZ, 'pct'))}</tr>`).join('')}</tbody></table></div>`;
  const dk = [['D', 'Öğrenci', 'int'], ['E', 'Etüt alan', 'int'], ['F', 'Takviye alan', 'int'], ['G', 'Tahsil kats. (eğitim/etüt)', 'd4'], ['H', 'Tahsil kats. (diğer)', 'd4'], ['I', 'Tahsil eşdeğeri (eğitim)', 'd1'], ['J', 'Geçen yıl ilan (eğitim)', 'z'], ['K', 'MEB tavanı (eğitim)', 'z'], ['L', 'Gerekli toplam ücret', 'int'], ['N', 'Toplam paket ücreti (kademe)', 'int'], ['U', 'MEB tavanı (etüt)', 'z'], ['AB', 'MEB tavanı (takviye)', 'z'], ['AC', 'Gerekli (takviye)', 'int'], ['AK', 'Gerekli (yemek; okul geneli)', 'int'], ['AR', 'MEB tavanı (kitap)', 'z'], ['AS', 'Gerekli (kitap)', 'int'], ['AWu', 'Uygulama fiyatı (kitap)', 'z'], ['BA', 'Brüt liste geliri', 'int'], ['BB', 'Net gelir – eğitim (etüt dahil)', 'int'], ['BC', 'Net gelir – takviye', 'int'], ['BD', 'Net gelir – yemek', 'int'], ['BE', 'Net gelir – kitap', 'int'], ['BF', 'NET GELİR', 'int'], ['BG', 'İndirimler', 'int'], ['BH', 'KDV', 'int']];
  $('#r-detay').innerHTML = `<div class="tw st sbt s1"><table><thead><tr><th>Sınıf</th>${dk.map((c) => th(c[1])).join('')}</tr></thead><tbody>${m.map((o) => `<tr><td class="l">${esc(o.A)}</td>${dk.map((c) => td(F(o[c[0]], c[2]))).join('')}</tr>`).join('')}<tr class="tot"><td>TOPLAM</td>${dk.map((c) => td(R.motorTop[c[0]] !== undefined ? F(R.motorTop[c[0]], c[2] === 'd4' ? 'd1' : c[2]) : '')).join('')}</tr></tbody></table></div>`;
  // hesap tamamlanamıyorsa hedefe / maliyete göre fark ve oranlar yazılmaz (kâr / zarar kapısıyla aynı koşul)
  const kd = R.kademe, gzF = gecersizMi(), fk = (v, f) => (gzF ? '–' : F(v, f)), sm3 = (a) => a.reduce((x, y) => x + y, 0);
  $('#r-kademe').innerHTML = `${gecersizHtml('hedef kâra göre fark')}<div class="tw"><table><thead><tr><th>Kalem</th>${k4.map((x) => th(x)).join('')}</tr></thead><tbody>${kd.satir.map((s) => `<tr><td>${s.kal} – gerekli net gelir${s.kal === 'Eğitim' ? ' (Etüt geliriyle birlikte karşılanır)' : ''}</td>${s.gerekli.map((v) => td(F(v, 'int'))).join('')}${td(F(sm3(s.gerekli), 'int'))}</tr><tr><td>${s.kal} – uygulanan ücretle net gelir${s.kal === 'Eğitim' ? ' (Etüt dahil)' : ''}</td>${s.uygulanan.map((v) => td(F(v, 'int'))).join('')}${td(F(sm3(s.uygulanan), 'int'))}</tr><tr class="tot"><td>${s.kal} – fark (+ fazla / − açık)</td>${s.fark.map((v) => td(fk(v, 'int'), 'n' + (!gzF && v < -0.5 ? ' redc' : ''))).join('')}${td(fk(sm3(s.fark), 'int'), 'n' + (!gzF && sm3(s.fark) < -0.5 ? ' redc' : ''))}</tr>`).join('')}
<tr class="tot"><td>TOPLAM FARK (hedef kâra göre)</td>${kd.toplamFark.map((v) => td(fk(v, 'int'), 'n' + (!gzF && v < -0.5 ? ' redc' : ''))).join('')}${td(fk(sm3(kd.toplamFark), 'int'))}</tr>
<tr><td>Maliyet karşılama oranı (uygulanan net gelir ÷ toplam maliyet)</td>${kd.karsilama.map((v) => td(fk(v, 'pct'))).join('')}${td(fk(kd.karsilamaE, 'pct'))}</tr>
<tr><td>Ortalama uygulanan eğitim ücreti (liste, KDV dahil)</td>${kd.ortUygulanan.map((v) => td(F(v, 'int'))).join('')}${td(F(kd.ortUygulananE, 'int'))}</tr>
<tr><td>Maliyet esaslı gerekli eğitim ücreti (liste, KDV dahil)</td>${kd.gerekliEgitim.map((v) => td(F(v, 'int'))).join('')}${td(F(kd.gerekliEgitimE, 'int'))}</tr></tbody></table></div>`;
  $('#r-duyar').innerHTML = `<div class="tw"><table><thead><tr><th>Değişken</th>${KADEME.map((x) => th(x)).join('')}</tr></thead><tbody>${kd.duyarlilik.map((d) => `<tr><td>${d.ad}</td>${d.v.map((v) => td(F(v, 'int'))).join('')}</tr>`).join('')}</tbody></table></div>`;
};


// ---------------------------------------------------------------- Bordro (kişi bazında aylık döküm)
let BORDRO_SEL = 0;
function viewBordro() {
  return `<div class="card"><h2>Bordro – kişi bazında 20 aylık net → brüt hesabı</h2>
<p class="sub">Her personelin ödenecek net tutarından (maaş + ek ders + diğer ödeme) brüt tutar, kesintiler ve işveren maliyeti hesaplanır. Bu sayfa salt okunurdur; girdiler Personel ve Varsayımlar sayfalarındadır.</p><details class="ayr"><summary>Ayrıntılar</summary><ul><li>Hesaplananlar: brüt tutar, SGK işçi payı, gelir vergisi (kümülatif matrah, dilimler), damga vergisi (asgari ücret istisnaları düşülerek) ve işveren maliyeti.</li><li>Takvim Ocak ${YIL(0)} – Ağustos ${YIL(1)}; yalnız Eylül–Ağustos ayları bütçeye girer.</li></ul></details>
<div class="row noprint"><label>Personel:</label><select id="bordroSel" class="in" style="width:auto;min-width:240px;text-align:left"></select><span class="o" id="bordroInfo"></span></div>
<div id="r-bordro-kisi"></div>
<h3>Tüm personel özeti</h3><div id="r-bordro-tum"></div></div>`;
}
document.addEventListener('change', (e) => { if (e.target && e.target.id === 'bordroSel') { BORDRO_SEL = Number(e.target.value) || 0; RENDER.bordro(); } });
RENDER.bordro = function () {
  const sel = $('#bordroSel'); if (!sel) return;
  const act = S.personel.map((p, i) => [i, p]).filter(([, p]) => !E.blank(p.ad));
  const key = act.map(([i, p]) => i + ':' + p.ad).join('|');
  if (sel.dataset.key !== key) { sel.innerHTML = act.length ? act.map(([i, p]) => `<option value="${i}">${i + 1}. ${esc(p.ad)}</option>`).join('') : '<option value="0">(personel girilmemiş)</option>'; sel.dataset.key = key; }
  if (!act.some(([i]) => i === BORDRO_SEL)) BORDRO_SEL = act.length ? act[0][0] : 0;
  sel.value = String(BORDRO_SEL);
  const y = R.V.yil, rows = R.bordro[BORDRO_SEL] || [], p = R.pers[BORDRO_SEL], pl = S.personel[BORDRO_SEL];
  if (!act.length) { $('#r-bordro-kisi').innerHTML = '<div class="msg i">Önce Personel sayfasından personel girin.</div>'; $('#r-bordro-tum').innerHTML = ''; $('#bordroInfo').textContent = ''; return; }
  $('#bordroInfo').textContent = `${pl.gorev || '—'} · ${pl.tur || '—'} · zam ayı: ${p.zamAyi || '—'} · ${p.ikinciZam ? 'iki zam' : 'tek zam'}${p.zamSayisiElle ? ' (elle)' : ''}`;
  const per = ['Mevcut', 'Yeni', 'Sonraki'];
  let tm = 0, tf = 0, tt = 0;
  const tr = rows.map((r, i) => {
    if (r.b >= 9) { tm += r.AA; tf += r.AB; tt += r.AF; }
    return `<tr class="${r.b >= 9 ? '' : 'o'}"><td>${AYLAR[i % 12]} ${y + (i >= 12 ? 1 : 0)}${r.odenek > 0 ? ` <small>(brütte ${F(r.odenek, 'd2')} TL hazırlık ödeneği${r.odenekVergi > 0 ? `; vergisi ${F(r.odenekVergi, 'd2')} TL` : ''})</small>` : ''}${r.b >= 9 ? '' : ' <small>(bütçe dışı)</small>'}</td><td class="c">${per[r.AD - 1]}</td>${td(F(r.G, 'z'))}${td(F(r.R, 'z'))}${td(F(r.S, 'z'))}${td(F(r.V, 'z'))}${td(F(r.W, 'z'))}${td(F(r.X, 'z'))}${td(F(r.Y, 'd2'))}${td(F(r.Z, 'z'))}${td(r.b >= 9 ? `<b>${F(r.AA, 'z')}</b>` : '')}${td(r.b >= 9 ? F(r.AF, 'z') : '')}</tr>`;
  }).join('');
  $('#r-bordro-kisi').innerHTML = `<div class="tw st sbt s1"><table><thead><tr><th>Ay</th><th>Maaş dönemi</th><th>Ödenecek net</th><th>Brüt</th><th>SGK işçi</th><th>Gelir vergisi</th><th>Damga vergisi</th><th>Net (hesaplanan)</th><th>Net farkı</th><th>İşveren SGK</th><th>Toplam maliyet (bütçe ayı)</th><th>Takviye maliyeti (Takviye Ders kalemine)</th></tr></thead><tbody>${tr}<tr class="tot"><td>BÜTÇE YILI (Eylül–Ağustos)</td><td></td><td></td><td></td><td></td><td></td><td></td><td></td>${td(F(tf, 'd2'))}<td></td>${td(F(tm, 'int'))}${td(F(tt, 'int'))}</tr></tbody></table></div>`;
  $('#r-bordro-tum').innerHTML = `<div class="tw st sbt s2"><table><thead><tr><th>#</th><th>Ad soyad</th><th>Görev</th><th>Tür</th><th>Mevcut net</th><th>${YIL(0)} net maaş</th><th>${YIL(1)} net maaş</th><th>Yıllık işveren maliyeti</th><th>Aylık ortalama</th><th>Net farkı (0 olmalı)</th></tr></thead><tbody>${act.map(([i, q]) => `<tr><td class="c">${i + 1}</td><td>${esc(q.ad)}</td><td>${esc(q.gorev || '')}</td><td>${esc(q.tur || '')}</td>${[R.pers[i].R, R.pers[i].S, R.pers[i].T].map((v) => td(F(v, 'z') + (R.pers[i].ucretliZam && Math.abs(v) >= 0.5 ? ' /saat' : ''))).join('')}${td(`<b>${F(R.pers[i].Y, 'int')}</b>`)}${td(F(R.pers[i].Z, 'int'))}${td(F(R.pers[i].AA, 'd2'), 'n' + (R.pers[i].AA >= 1 ? ' redc' : ''))}</tr>`).join('')}<tr class="tot"><td></td><td>TOPLAM</td><td></td><td></td><td></td><td></td><td></td>${td(F(R.personelGider, 'int'))}${td(F(R.personelGider / 12, 'int'))}${td(F(R.personelToplam.AA, 'd2'))}</tr></tbody></table></div>`;
};

// ---------------------------------------------------------------- Mizan
const MIZAN_BOS = () => ({ kod: null, ad: null, c: null, d: null, e: null, da: null, ea: null });
function viewMizan() {
  const rows = S.mizan.map((m, i) => `<tr><td class="c">${i + 1}</td>${['kod', 'ad'].map((k, c) => `<td class="inc">${inp(`mizan.${i}.${k}`, 'text', { g: 'mz', r: i, c })}</td>`).join('')}${['c', 'd', 'e', 'da', 'ea'].map((k, c) => `<td class="inc">${inp(`mizan.${i}.${k}`, 'tl', { g: 'mz', r: i, c: c + 2, min: -1e15 })}</td>`).join('')}<td class="c o">${outc(`V.mizanEs.${i}`, 'es')}</td><td class="c noprint"><button class="btn sm" data-act="mizan-geri" data-mi="${i}" style="display:none">${m.orj ? 'Programdan gelen değere dön' : 'Elle eklenen satırı sil'}</button></td></tr>`).join('');
  return `<div class="card"><h2>Mizan / Okulist Analiz programı tablosu yapıştırma alanı</h2>
<p class="sub"><b>Okulist Analiz verisi yüklüyse bu tablo programdan dolar</b>; <a class="lnk" data-go="ig">İşletme Giderleri</a> mizanın özetinden beslenir; rakamları burada düzeltebilirsiniz.</p><p class="sub" id="mizanKip" style="display:none"></p><details class="ayr"><summary>Ayrıntılar</summary><ul><li>Okulist Analiz verisi yoksa <b>Bütçe Tablosu sayfasından kopyalanan tabloyu ilk hücreye yapıştırın</b> (Ctrl+V).</li><li>Bir rakamı düzeltmek ya da satır eklemek için buraya yazın: değişen hücre sarı görünür, o hesap kodunun bütçe tutarı mizandaki farkla yeniden hesaplanır (büyüme oranı faturadan kalır) ve İşletme Giderleri’nin dayanak sütununda “Mizandan (elle düzeltildi)” yazar.</li><li>Satırın sonundaki düğmeyle programdan gelen değere dönebilirsiniz. Bir hücreyi boşaltmak da o hücreyi programın değerine döndürür (programın değeri kutuda silik görünür; sıfır isteyen 0 yazar).</li><li>Program verisi yeniden yüklenince yalnız düzelttiğiniz hücreler ve eklediğiniz satırlar korunur, öbürleri yeni veriden gelir.</li><li><b>Kendi mizanınızı kullanmak için</b> “Tabloyu temizle” deyip mizanınızı yapıştırın: tablo bundan sonra sizin mizanınızdır. Satır yazdığınız hesap kodlarında tutar mizanınızdan (programın değerinin yerine), öbür kodlarda faturadan gelir; program verisi yeniden yüklenince tabloya dokunulmaz. Programın tablosuna sayfanın üstündeki “Programın mizanına dön” düğmesiyle dönersiniz.</li><li>Fatura verili kalemde Ağustos sütunları kullanılmaz (büyüme faturadan); bu sütunlardaki değişiklik bütçeyi etkilemez ve düzeltme sayılmaz.</li><li>Sütun sırası: Hesap kodu · Hesap adı · Geçen yıl tam dönem (Eylül–Ağustos) · Geçen yıl Eylül–Kasım · Bu yıl Eylül–Kasım · Geçen yıl Ağustos · Bu yıl Ağustos.</li><li>Muhasebe mizanından da yapıştırabilirsiniz. O zaman Ağustos sütunları boş kalabilir; büyüme yalnız Eylül–Kasım’dan hesaplanır.</li><li>Alt hesaplar (740.03.001, 255.01) üst koda kendiliğinden toplanır.</li><li>Yalnızca en alt <u>ya da</u> yalnızca üst hesapları yapıştırın; ikisi birden çift sayılır.</li><li>İade (eksi) tutarlar düşülür.</li><li>İşletme Giderleri’ndeki hücrelere elle yazarsanız o geçerlidir.</li></ul></details>
<p class="sub">Mizan kullanan kurumlar için: 253–255 (sabit kıymet) hesaplarında mizan bakiyesi birikimlidir; bu hesaplara <b>dönem içi alım tutarı</b> (borç hareketi) yazılmalıdır.</p>
<div class="row noprint"><button class="btn warn sm" data-act="mizan-clear">Tabloyu temizle</button><span class="o" id="mizanSum"></span></div>
<div class="tw st sbt s3" style="max-height:68vh"><table id="tblmizan"><thead><tr><th>#</th><th class="inh">Hesap kodu</th><th class="inh">Hesap adı</th><th class="inh">Geçen yıl tam dönem (Eylül–Ağustos)</th><th class="inh">Geçen yıl Eylül–Kasım (3 ay)</th><th class="inh">Bu yıl Eylül–Kasım (3 ay)</th><th class="inh">Geçen yıl Ağustos</th><th class="inh">Bu yıl Ağustos</th><th>Eşleşme</th><th class="noprint">Düzeltme</th></tr></thead><tbody>${rows}</tbody></table></div></div>`;
}
// Fatura verisinin gider kalemi kodları; mizan satırının ait olduğu kalem (alt hesap dahil). Fatura verili kalemde Ağustos sütunları
// kullanılmadığından düzeltme yalnız c / d / e'de aranır (İşletme Giderleri ile aynı kural).
const faturaKodlari = (fg) => ((fg && Array.isArray(fg.kalemler)) ? fg.kalemler : []).map((k) => (!k || typeof k !== 'object' || E.blank(k.kod) ? '' : String(k.kod))).filter(Boolean);   // bozuk kalem atlanır
const mizanEfKod = (m) => { const k = E.blank(m.kod) && m.orj ? m.orj.kod : m.kod; return E.blank(k) ? '' : String(k); };
const kodaAit = (kod, kodlar) => !!kod && kodlar.some((f) => String(kod).indexOf(f) === 0);
const mizanSutunlari = (m, kodlar) => (kodaAit(mizanEfKod(m), kodlar) ? ['c', 'd', 'e'] : ['c', 'd', 'e', 'da', 'ea']);
RENDER.mizan = function () {
  const kodlar = faturaKodlari(S.fatura && S.fatura.gider);
  // işaret yalnız fatura verisi varken anlamlı (yıl devrinden sonra ya da verisiz elle girilen mizan sarı görünmez)
  const elleVar = E.mizanElleVar(S) && kodlar.length > 0; let n = 0;
  // elle düzeltilen hücreler sarı (programdan gelen değerden farklı; orj'suz satır elle eklenmiştir), satırın sonunda geri dönüş düğmesi;
  // boşaltılan hücrede programın değeri silik (placeholder)
  $$('[data-act="mizan-geri"]').forEach((b) => {
    const i = Number(b.dataset.mi), m = S.mizan[i], o = m && m.orj, sut = m ? mizanSutunlari(m, kodlar) : [], d = !!m && elleVar && E.mizanSatirDegisti(m, sut);
    if (d) n++;
    b.style.display = d ? '' : 'none';
    b.textContent = o ? 'Programdan gelen değere dön' : 'Elle eklenen satırı sil';
    const tr = b.closest('tr'); if (!tr) return;
    $$('td.inc', tr).forEach((td, c) => {
      const k = MIZAN_SUT[c];
      td.classList.toggle('mzElle', d && (k === 'kod' || k === 'ad' || sut.indexOf(k) >= 0) && (!o || E.mizanHucreDegisti(m, k)));
      const el = td.querySelector('[data-g="mz"]');
      if (el) el.placeholder = o && E.blank(m[k]) && !E.blank(o[k]) ? dispBlur(o[k], c < 2 ? 'text' : 'tl') : '';
    });
  });
  $('#mizanSum').textContent = (R.V.mizanSatir ? `${R.V.mizanSatir} satır · eşleşmeyen: ${R.mizanEslesmeyen}` : 'Henüz satır yok') + (n ? ` · elle düzeltilen satır: ${n}` : '');
  const el = $('#mizanKip');
  if (el) {
    const fat = (R.ig && R.ig.rows || []).filter((r) => r.kaynak === 'fatura'), kendi = E.mizanKip(S) === 'kendi', prog = mizanProgramSatirlari();
    const dugme = prog ? ' <button class="btn sm noprint" data-act="mizan-programa-don">Programın mizanına dön</button>' : '';
    // 'kendi' kipinde şerit program verisi yokken de görünür; programın mizanında olup sizinkinde olmayan faturasız kodlar sayılır
    const eksik = kendi ? mizanEksikFaturasiz() : [];
    const eksikMetin = eksik.length ? ` <b>${eksik.length} kod mizanınızda yok, sayılmıyor:</b> ${eksik.slice(0, 6).map(esc).join(', ')}${eksik.length > 6 ? ' …' : ''}.` : '';
    const metin = kendi
      ? (S.fatura
        ? `<b>Kendi mizanınız kullanılıyor:</b> ${fat.filter((r) => r.mizanYerine).length} hesap kodu mizanınızdan, ${fat.filter((r) => !r.mizanYerine).length} kod faturadan geliyor. Program verisi yeniden yüklenince bu tabloya dokunulmaz.${eksikMetin}${dugme || ' Programın mizanına dönmek için Okulist Analiz (fatura) verisini yeniden yükleyin.'}`
        : (R.V.mizanSatir ? '<b>Kendi mizanınız kullanılıyor:</b> bu çalışmada program verisi yok; tutarlar bu tablodan gelir. Programın mizanına dönmek için Okulist Analiz (fatura) verisini yükleyin.' : ''))
      : (S.fatura ? `<b>Tablo programın mizanı:</b> düzelttiğiniz hücreler farkıyla, eklediğiniz satırlar ilave olarak İşletme Giderleri’ne yansır.${n ? dugme : ''}` : '');
    el.style.display = metin ? '' : 'none';
    el.innerHTML = metin;
  }
};
// Programın son mizan verisi (S.fatura.mizan; faturaUygula saklar). Eski kayıtta yoktur: dönüş için program verisi yeniden yüklenir.
const mizanProgramSatirlari = () => (S.fatura && Array.isArray(S.fatura.mizan) ? S.fatura.mizan : null);
// 'kendi' kipinde programın mizanında tutarı olan ama kurumun mizanında (alt ya da üst hesabıyla) hiç bulunmayan faturasız kodlar:
// davranış doğru (o kod sayılmaz), yalnız görünür olsun.
function mizanEksikFaturasiz(prog) {
  const p = prog || mizanProgramSatirlari();
  if (!p) return [];
  const fk = faturaKodlari(S.fatura && S.fatura.gider);
  const bizim = (S.mizan || []).filter((m) => m && E.mizanDolu(m)).map((m) => String(m.kod));
  const sonuc = [];
  p.forEach((m) => {
    const K = E.blank(m && m.kod) ? '' : String(m.kod);
    if (!K || kodaAit(K, fk) || !['c', 'd', 'e'].some((k) => E.N(m[k]))) return;
    if (bizim.some((b) => b.indexOf(K) === 0 || K.indexOf(b) === 0) || sonuc.indexOf(K) >= 0) return;
    sonuc.push(K + (E.blank(m.ad) ? '' : ' ' + String(m.ad)));
  });
  return sonuc;
}
const MIZAN_SUT = ['kod', 'ad', 'c', 'd', 'e', 'da', 'ea'];
function mizanGeri(a) {        // satırı programdan gelen değere döndürür; elle eklenen satırı boşaltır
  const i = a ? Number(a.dataset.mi) : -1, m = S.mizan[i]; if (!m) return;
  const yeni = m.orj ? Object.assign(MIZAN_BOS(), clone(m.orj), { orj: clone(m.orj) }) : MIZAN_BOS();
  S.mizan[i] = yeni;
  MIZAN_SUT.forEach((k, c) => { const el = document.querySelector(`[data-g="mz"][data-r="${i}"][data-c="${c}"]`); if (el) el.value = dispBlur(yeni[k], c < 2 ? 'text' : 'tl'); });
  touch();
}
// “Programın mizanına dön”: bütün tablo programın son verisiyle yeniden kurulur, kip 'program'. Tek onay.
const MIZAN_SATIR = 500;
const mizanBosMu = (m) => !m || (!m.orj && MIZAN_SUT.every((k) => E.blank(m[k])));
function mizanProgramaDon(sor) {
  const p = mizanProgramSatirlari();
  if (!p) { alert('Programın mizan verisi bu çalışmada yok. Okulist Analiz verisini yeniden yükleyin.'); return false; }
  if (sor !== false && !confirm('Mizan tablosu programın son verisiyle yeniden kurulacak; bu tabloya yazdıklarınız silinir. Devam edilsin mi?')) return false;
  S.mizan = p.map((m) => Object.assign(MIZAN_BOS(), clone(m), { orj: clone(m) }));
  if (S.mizan.length > MIZAN_SATIR) alert(`Programın mizanı ${S.mizan.length} satır; tabloya ilk ${MIZAN_SATIR} satır alındı.`);
  S.ui = S.ui || {}; S.ui.mizanKip = 'program';
  S = normalize(S); buildAll(); touch(); go('mizan');
  return true;
}

// ---------------------------------------------------------------- Kesinleşen kadro: muhtasar beyannamesiyle karşılaştırma
// Okulist Analiz programının fatura verisindeki "personel" bölümü: son beyanname ayındaki kişiler, kısaltılmış adla (her kelimenin ilk
// üç harfi + ".."; kimlik numarası yok). Planlamadaki adlar aynı kuralla kısaltılıp eşleştirilir; hiçbir veri kendiliğinden değişmez.
function kisalt(ad) {
  return String(ad || '').trim().split(/\s+/).filter(Boolean).map((k) => {
    const l = k.replace(/I/g, 'ı').replace(/İ/g, 'i').toLocaleLowerCase('tr-TR'), u = l.slice(0, 3);
    return u.charAt(0).toLocaleUpperCase('tr-TR') + u.slice(1) + (l.length > 3 ? '..' : '');
  }).join(' ');
}
function kadroKarsilastir() {
  const kp = S.fatura && S.fatura.personel; if (!kp || !Array.isArray(kp.kisiler)) return null;
  // Adı boş beyanname kaydı eşleştirilemez ve listeye eklenmez.
  const kisiler = kp.kisiler.filter((b) => b && typeof b === 'object' && !E.blank(b.ad) && String(b.ad).trim() !== '');
  // bagli: beyannameden eklenmiş (mavi) satır – adı hâlâ beyannamedeki kısaltma
  const plan = S.personel.map((p, i) => ({ i, ad: p.ad, k: kisalt(p.ad), grup: p.sinif, bagli: !!(p.belge && p.belge.ad === p.ad), brut: p.belge ? E.N(p.belge.brut) : null })).filter((p) => !E.blank(p.ad));
  const pk = {}, bk = {};
  plan.forEach((p) => { (pk[p.k] = pk[p.k] || []).push(p); }); kisiler.forEach((b) => { (bk[b.ad] = bk[b.ad] || []).push(b); });
  const eslesen = [], planda = [], beyanda = [], belirsiz = new Set();
  Object.keys(pk).forEach((k) => { if (!bk[k]) pk[k].forEach((p) => planda.push(p)); });
  Object.keys(bk).forEach((k) => {
    const B = bk[k].slice(), P = (pk[k] || []).slice();
    if (!P.length) { B.forEach((b) => beyanda.push(b)); return; }
    if (B.length === 1 && P.length === 1) { eslesen.push({ plan: P[0], b: B[0] }); return; }
    // Aynı kısaltmaya düşen birden çok kişi: planda elle yazılmış (beyannameye bağlı olmayan) satır varsa kimin kim olduğu
    // bilinemez – eşleştirilmez, “elle kontrol” denir. Hepsi beyannameden eklenmiş satırsa brüt ücretle (aynı olan önce) eşleşir;
    // eşleşmeyen beyanname kişisi “planda yok”, eşleşmeyen satır “beyannamede yok” sayılır.
    if (P.some((p) => !p.bagli)) { belirsiz.add(k); return; }
    P.slice().forEach((p) => { const j = B.findIndex((b) => E.N(b.brut) === p.brut); if (j >= 0) { eslesen.push({ plan: p, b: B.splice(j, 1)[0] }); P.splice(P.indexOf(p), 1); } });
    while (P.length && B.length) eslesen.push({ plan: P.shift(), b: B.shift() });
    B.forEach((b) => beyanda.push(b)); P.forEach((p) => planda.push(p));
  });
  return { ay: kp.ay, toplam: kisiler.length, plan: plan.length, eslesen, planda, beyanda, belirsiz: [...belirsiz] };
}
// Beyannameden kişi eklenebilecek satır: hiçbir alanı dolu değil (ad, sınıf, görev, tür, saatler, net, dağıtım, elle alanlar).
function bosPersonelSatiri(p) {
  return !!p && Object.keys(p).every((k) => k === 'id' ? true : k === 'belge' ? !p.belge : (Array.isArray(p[k]) ? p[k].every((x) => E.blank(x)) : k === 'gorevSaat' && p[k] ? Object.values(p[k]).every((x) => E.blank(x)) : E.blank(p[k])));
}
// Meslek kodundan gelen görev / branş (Okulist Analiz programı: Personel › Ayarlar › Meslek kodu → görev). Ad, bu çalışmanın görev
// listesinde (Norm Kadro) birebir varsa ve satırın personel sınıfıyla çelişmiyorsa döner; yoksa null (alan boş kalır).
function belgeGorevi(b, satir) {
  const ad = deGorevAdi(String((b && b.gorev) || '').trim()); if (!ad) return null;
  const g = S.norm.gorevler.find((x) => !E.blank(x.ad) && String(x.ad).trim() === ad); if (!g) return null;
  if (!E.blank(satir.sinif) && SINIF_GRUP[satir.sinif] && SINIF_GRUP[satir.sinif] !== g.grup) return null;
  return g.ad;
}
// Beyannameden gelen görevi satıra yazar: yalnız Görev / branş BOŞSA (elle seçilen görev değişmez). Yazılan öneri satırın belge
// kaydında tutulur; kullanıcı görevi sonradan silerse aynı öneri yeniden yazılmaz. Görev yazılınca boş olan personel sınıfı, tür
// ve maaşa dahil saat görevin kuralıyla dolar (gorevVarsayilan – elle görev seçildiğinde çalışan kural).
function belgeGoreviUygula(i, b) {
  const p = S.personel[i]; if (!p || !p.belge || !E.blank(p.gorev)) return false;
  const ad = belgeGorevi(b, p); if (!ad || p.belge.gorev === ad) return false;
  p.gorev = ad; p.belge.gorev = ad; gorevVarsayilan(i);
  return true;
}
RENDER.personel = function () {
  const gn = $('#gorevDisiNot'); if (gn) gn.innerHTML = gorevDisiNotHtml();
  persFiltreKur();
  // sabit iki sütun: ikinci sütunun left değeri = birinci sütunun gerçek genişliği (yazı boyutu / yakınlaştırma değişse de bitişik kalır)
  const tp = $('#tblpers'), ilk = tp && tp.querySelector('thead th:first-child');
  if (ilk) { const w = ilk.getBoundingClientRect().width; if (w > 0) tp.style.setProperty('--pc1', w + 'px'); }
  const ust = tp && tp.querySelector('thead tr:first-child');            // filtre satırı başlığın altında yapışık durur
  if (ust) { const h = ust.getBoundingClientRect().height; if (h > 0) tp.style.setProperty('--ph1', h + 'px'); }
  const el = $('#kadroKarsi'); if (!el) return;
  const k = kadroKarsilastir();
  if (!k) { el.innerHTML = ''; return; }
  const ayAd = (s) => { const m = String(s || '').match(/^(\d{4})-(\d{2})/); return m ? AYLAR[+m[2] - 1] + ' ' + m[1] : ''; };
  const liste = (a, f) => a.length ? `<ul class="eksik">${a.map(f).join('')}</ul>` : '<p class="sub">Yok.</p>';
  el.innerHTML = `<div class="card"><h2>Kesinleşen kadro – muhtasar beyannamesi (${esc(ayAd(k.ay))})</h2>
<p class="sub">Beyannamede ${NF0.format(k.toplam)} kişi, planda ${NF0.format(k.plan)} kişi; <b>${NF0.format(k.eslesen.length)}</b> kişi eşleşti. Eşleştirme adların kısaltmasıyla yapılır (her kelimenin ilk üç harfi); kimlik numarası kullanılmaz.</p><details class="ayr"><summary>Ayrıntılar</summary><ul><li>Beyannamede olup planda olmayan kişiler veri yüklenince listeye kendiliğinden eklenir (mavi).</li><li>Ekleme bir kez yapılır; sildiğiniz kişi yeniden eklenmez.</li><li>Planda olup beyannamede olmayanlar silinmez; kişi ayrıldıysa satırını silin.</li></ul></details>
<div class="grid2"><div><h3>Planda var, beyannamede yok (${k.planda.length})</h3>${liste(k.planda, (p) => `<li>${esc(p.ad)} <span class="o">(${esc(p.k)})</span></li>`)}</div>
<div><h3>Beyannamede var, planda yok (${k.beyanda.length})</h3>${liste(k.beyanda, (b) => `<li>${esc(b.ad)} · ${esc(b.grup || '')} · brüt ${NF0.format(E.N(b.brut))} TL${b.giris ? ` · işe giriş ${esc(b.giris)}` : ''}</li>`)}</div></div>
${k.belirsiz.length ? `<p class="sub">Aynı kısaltmaya düşen ve eşleştirilemeyen: ${k.belirsiz.map(esc).join(', ')} – elle kontrol edin.</p>` : ''}</div>`;
};

// ---------------------------------------------------------------- Eylül kesinleşmesi: öğrenci sayısı satış faturasından
function ogrFaturaHtml() {
  const f = S.fatura && S.fatura.satis; const n = f ? E.N(f.ogrenci) : 0;
  if (!(n > 0)) return '<p class="sub">Eylül’de Okulist Analiz verisi yüklendiğinde, satış faturalarından gelen gerçek öğrenci sayısı burada görünür ve plan ona göre güncellenebilir (“Yıllık Bütçe” sürümü).</p>';
  const p = R.ogrToplam, fark = p > 0 ? n / p - 1 : 0;
  return `<div class="msg i">Satış faturalarına göre öğrenci: <b>${NF0.format(n)}</b>${f.ogrenciAy ? ` (${esc(f.ogrenciAy)} eğitim faturası adedi)` : ''} – plan ${NF0.format(p)} (${fark >= 0 ? '+' : '−'}%${(Math.abs(fark) * 100).toFixed(1).replace('.', ',')}). <button class="btn sm noprint" data-act="ogr-fatura">Sınıf sayılarını bu toplama göre oranla</button></div><p class="sub">Düğme her sınıfın yenileme ve yeni kayıt sayılarını aynı oranda değiştirir (faturada sınıf bilgisi yok); sınıf listeleri belliyse Öğrenci ekranında düzeltin. Sonra planı “Yıllık Bütçe” adıyla aktarın.</p>`;
}
function ogrOranla(hedef) {     // en büyük kalan yöntemiyle: toplam tam olarak hedefe eşit olur
  const hucre = [];
  S.ogr.forEach((o, i) => ['yen', 'yeni'].forEach((k) => (o[k] || []).forEach((v, j) => { if (E.N(v) > 0) hucre.push({ i, k, j, v: E.N(v) }); })));
  const top = hucre.reduce((a, h) => a + h.v, 0); if (!(top > 0) || !(hedef >= 0)) return false;
  const f = hedef / top; hucre.forEach((h) => { h.x = h.v * f; h.n = Math.floor(h.x); h.r = h.x - h.n; });
  let kalan = Math.round(hedef) - hucre.reduce((a, h) => a + h.n, 0);
  hucre.slice().sort((a, b) => b.r - a.r).forEach((h) => { if (kalan > 0) { h.n++; kalan--; } });
  hucre.forEach((h) => { S.ogr[h.i][h.k][h.j] = h.n; });
  if (S.basit) { const b = basitFromDetail(S); b.dagYen = S.basit.dagYen; b.dagYeni = S.basit.dagYeni; S.basit = b; }
  return true;
}

// ---------------------------------------------------------------- Plan dosyası: planlama → Okulist Analiz programı
//  Tutarlar KDV hariç TL; aylar Eylül ${YIL(0)} … Ağustos ${YIL(1)}.
const PLAN_TUR = 'kayit-ucreti/plan';
function planVerisi(S0, R0) {
  const Y = E.N(S0.meta.butceYili), n = R0.nakit, ay = [...Array(12).keys()];
  const r2 = (x) => Math.round(E.N(x) * 100) / 100;
  const aylar = ay.map((m) => { const t = (Y * 12 + 8 + m); return `${Math.floor(t / 12)}-${String(t % 12 + 1).padStart(2, '0')}`; });
  const olusturma = new Date().toISOString().slice(0, 19);
  const gider = n.kod.filter((c) => Math.abs(c.J) > 0.005).map((c) => {
    const ig = S0.ig.find((r) => r.tip === 'veri' && String(r.kod) === c.kod);
    return { kod: c.kod, ad: ig ? ig.ad : c.kod, tutar: r2(c.J), aylik: c.gider.map(r2), payKaynak: c.satir > 0 ? 'Aylık Dağılım' : 'eşit',
      ...(R0.ig.rows.some((o) => String(o.kod) === c.kod && o.kiraNetJ) ? { stopajOran: R0.kiraStopajV } : {}) };      // tahakkuk ayı, brüt (nakitteki ödeme ayı değil)
  });
  // Gelirle orantılı giderler (V.1.2): gider toplamına girdiği için ayrı kalemdir; aylara satış faturasının dağılımıyla (ayrılış: ayrıldıktan sonraki
  // aylara) bölünür. POS komisyonu her zaman gerçekleşeninin düştüğü 780.01'dedir;
  // o hesapta bütçe varsa üstüne eklenir. nakitsiz: ödenmez; faturasiz: faturadan gerçekleşeni gelmez (Bütçe – Gerçekleşen ve nakit akışı bu adlarla okur).
  const ek = R0.ek, ekKalem = (kod, ad, tutar, pay, ekAlan) => { if (Math.abs(tutar) > 0.005) gider.push({ kod, ad, tutar: r2(tutar), aylik: pay.map((x) => r2(tutar * x)), payKaynak: 'satış faturası', ...ekAlan }); };
  const TAHMINI = { nakitsiz: true, faturasiz: true, aciklama: 'Tahmini kalem – faturadan gelmez' }, banka = gider.find((g) => g.kod === '780.01'), posNot = { aciklama: `içinde POS komisyonu: ${NF0.format(ek.pos)} TL` };
  if (banka && ek.pos > 0.005) Object.assign(banka, { tutar: r2(banka.tutar + ek.pos), aylik: banka.aylik.map((x, m) => r2(x + ek.pos * n.kdvPay[m])) }, posNot);
  else ekKalem('780.01', 'POS komisyonu / taksit maliyeti', ek.pos, n.kdvPay, posNot);
  ekKalem('654.01', S.params.tahsilKurali === 'kkeg' ? 'Tahsil edilemeyen alacak (kanunen kabul edilmeyen gider)' : 'Tahsil edilemeyen (şüpheli) alacak – hesap için mali müşavir teyidi gerekir', ek.tahsil, n.kdvPay, TAHMINI);
  // Yıl içi ayrılış: faturalar aylık kesildiği için ayrılan öğrencinin kalan aylarında gelir kaydı oluşmaz, 610 kullanılmaz.
  // Kalem planın toplamında durur ama hesap kodu taşımaz (params.ayrilisKurali 'faturasiz'; boş / 'kalsin' = önceki 610.01 satırı).
  if (S.params.ayrilisKurali === 'faturasiz') ekKalem('AYRILIS', 'Yıl içi ayrılış: kesilmeyecek faturalar − azalan gider', ek.ayrilis, n.ayrPay, TAHMINI);
  else ekKalem('610.01', 'Yıl içi ayrılış (alınmayan ücret − azalan gider) – hesap için mali müşavir teyidi gerekir', ek.ayrilis, n.ayrPay, TAHMINI);
  const bs = (b) => R0.bordro.reduce((s, rows) => s + (rows[b - 1] ? E.N(rows[b - 1].AA) : 0), 0);
  const M = hamMotor(R0);
  const ogr = M.reduce((s, o) => s + o.D, 0);
  return {
    tur: PLAN_TUR, surum: 2, sahiplik: TELIF,
    kimlik: `${S0.meta.okul || 'Okul'}|${Y}|${S0.ui.planAdi || 'Plan'}|${olusturma}`, olusturma, ad: S0.ui.planAdi || 'Plan',
    okul: S0.meta.okul || null, faturaKurum: (S0.fatura && S0.fatura.kurum) || null,
    butceYili: Y, donem: `${Y}-${String(Y + 1).slice(2)}`, aylar,
    fiyatKurali: S0.params.fiyatKurali || 'kademe', enflasyon: E.N(S0.params.enflasyon),
    gider,
    // ek ders (atölye / kulüp, ders dışı görev) personel giderinin içindedir; ekDers yalnız bilgidir ve yalnız varsa yazılır
    personel: { tutar: r2(R0.personelGider + R0.ekDers.atolye), aylik: ay.map((m) => r2(bs(m + 9) + R0.ekDers.aylik[m])), kisi: R0.personelToplam.kisi, ...(R0.ekDers.toplam > 0 ? { ekDers: { atolye: r2(R0.ekDers.atolye), gorev: r2(R0.ekDers.gorev) } } : {}) },
    // kurumun görev / branş adları: Okulist Analiz programı meslek kodu → görev eşlemesinde bu listeyi de seçenek olarak sunar
    gorevler: S0.norm.gorevler.filter((g) => !E.blank(g.ad)).map((g) => String(g.ad).trim()),
    normAcik: r2(R0.ozet.normAcik), digerGider: r2(R0.ig.top.diger), ...(R0.ig.top.t26 > 0 ? { amortisman26: r2(R0.ig.top.t26) } : {}),
    // norm kadro açığı kişi ve haftalık saat olarak (ders programı modülünde ders programıyla karşılaştırılır)
    norm: { eksik: r2((R0.ozet.gosterge || {}).normEksik || 0), acikSaat: r2((R0.ozet.gosterge || {}).normAcikSaat || 0),
      fazlaSaat: r2((R0.ozet.gosterge || {}).normFazlaSaat || 0) },
    gelir: {
      egitimPaketi: r2(R0.motorTop.BB + R0.motorTop.BD), takviye: r2(R0.motorTop.BC), kitap: r2(R0.motorTop.BE),
      diger: r2(R0.derived.digerToplam), ogrenciNet: r2(R0.ozet.netOgr), toplam: r2(R0.ozet.topGelir), brut: r2(R0.ozet.brut),
      ogrenci: ogr,
      sinif: M.map((o) => ({ ad: o.A, kademe: o.B, ogrenci: o.D, egitim: o.R, etut: o.E === 0 ? 0 : o.Y, yemek: o.AO, kitap: o.AW, paket: o.AX })),
    },
    sonuc: { topGelir: r2(R0.ozet.topGelir), topGider: r2(R0.ozet.topGider), vok: r2(R0.ozet.vok), isletme: r2(R0.ozet.isletme) },
    // öğrenci olasılıkları ve kayıt dönemleri (kayıt takibinde beklenen birikimli kayıt eğrisi)
    ogrenciSenaryo: { uc: R0.senaryo.uc.map((u) => ({ ad: u.ad, oran: u.oran, ogrenci: r2(u.ogr), kar: r2(u.kar) })),
      basabas: r2(R0.senaryo.basabasBirlesik ? R0.senaryo.basabasBirlesik.ogr : R0.senaryo.basabas) },
    kayitDonemleri: S0.params.donem.map((d, j) => ({ bas: j === 0 ? d.bas : (R0.V.donemBas || [])[j] || null, bit: d.bit,
      beklenen: S0.ogr.reduce((s, o) => s + E.N((o.yen || [])[j]) + E.N((o.yeni || [])[j]), 0) })),
  };
}

// Üretilen plan dosyasının denetimi (V.1.2) – Okulist Analiz'in yükleme kuralıyla aynı (butce_takip.plan_oku): sayı olmayan ya da eksi tutar ve
// ayların toplamını tutmayan yıllık tutar varken dosya verilmez. Tahmini kalem (yıl içi ayrılış) ve Aylık Dağılım'dan gelen iadeli ay eksi olabilir.
function planHatalari(p) {
  const h = [], sayi = (x) => typeof x === 'number' && isFinite(x), yz = (x) => fmt(x, 'd2') + ' TL';
  p.gider.forEach((g) => {
    const ad = `${g.kod} ${g.ad}`, ay = g.aylik || [];
    if (ay.length !== 12) h.push(`${ad}: aylık dağılım 12 ay değil`);
    if (!sayi(g.tutar) || !ay.every(sayi)) { h.push(`${ad}: sayı olmayan tutar var`); return; }
    if (!(g.nakitsiz && g.faturasiz)) {
      if (g.tutar < -0.005) h.push(`${ad}: yıllık tutar eksi (${yz(g.tutar)})`);
      else if (g.payKaynak !== 'Aylık Dağılım' && ay.some((x) => x < -0.005)) h.push(`${ad}: eksi tutarlı ay var`);
    }
    const t = ay.reduce((a, x) => a + x, 0); if (Math.abs(t - g.tutar) > 1) h.push(`${ad}: ayların toplamı (${yz(t)}) yıllık tutarı (${yz(g.tutar)}) tutmuyor`);
  });
  const gez = (o, ad) => Object.keys(o || {}).forEach((k) => { const v = o[k]; if (typeof v === 'number' && !isFinite(v)) h.push(`${ad} ${k}: sayı olmayan değer`); else if (Array.isArray(v)) v.forEach((x) => { if (typeof x === 'number' ? !isFinite(x) : false) h.push(`${ad} ${k}: sayı olmayan değer`); }); });
  gez(p.personel, 'Personel'); gez(p.gelir, 'Gelir'); gez(p.sonuc, 'Sonuç');
  (p.personel.aylik || []).forEach((x) => { if (x < -0.005) h.push('Personel gideri: eksi tutarlı ay var'); });
  if (p.personel.aylik.length !== 12) h.push('Personel gideri: aylık dağılım 12 ay değil');
  return h;
}

// ---------------------------------------------------------------- Okulist Analiz verisi (satış + gider)
const FATURA_TUR = 'fatura-okuyucu/kayit-ucreti';
let FATURA_MSG = null;
const trk = (s) => String(s === null || s === undefined ? '' : s).toLocaleLowerCase('tr-TR');
let PROGRAM_MIZAN = null;
function faturaUygula(F) {      // yalnız faturadan gelen alanlar değişir: mizan, dağılım, diğer gelirin son gerçekleşen sütunları, S.fatura
  if (!F || F.tur !== FATURA_TUR) throw new Error('Bu dosya Okulist Analiz programının Kayıt Ücreti verisi değil.');
  const sy = (x) => { if (x === null || x === undefined || x === '') return null; const n = Number(x); return isFinite(n) ? n : null; };
  const ms = [];
  // gerçek veri aktarımı: örnek veriden kalan İşletme Giderleri deneme tutarları temizlenir (birebir eşleşme), şerit kalkar
  const nOi = ornekIgTemizle(S);
  if (nOi) ms.push(`örnek veriden kalan ${nOi} gider satırının deneme tutarı temizlendi (satırlar fatura / mizan verisini kullanıyor)`);
  const nOm = ornekMizanTemizle(S);       // örnek verinin mizan satırları kendi mizanınız sayılmasın (programın mizanını engellemesin)
  if (nOm) {      // örnek veri mizan kipini 'kendi' yapmıştı: kalan satır yoksa programın mizanı tabloya gelebilsin
    ms.push(`örnek veriden kalan ${nOm} mizan satırı kaldırıldı`);
    S.ui = S.ui || {}; S.ui.mizanKip = (S.mizan || []).some((m) => !mizanBosMu(m)) ? 'kendi' : 'program';
  }
  if (S.ui) delete S.ui.ornekVeri;
  if (Array.isArray(F.mizan)) {
    // 'program' kipinde program değeri m.orj'da saklanır (mizanda elle düzeltme işletme giderlerine yansır). Yeniden yüklemede HÜCRE
    // bazında: yalnız eski program değerinden farklı hücre (ve elle değiştirilen hesap adı) korunur, öbür hücreler ve orj yeni veriden gelir;
    // korunan hücrede programın değeri de değiştiyse iletide yazılır. Kodu yeni veride olmayan düzeltilmiş satır ve elle eklenen satır sona eklenir.
    const deger = (m) => ({ kod: E.blank(m.kod) ? null : String(m.kod), ad: E.blank(m.ad) ? null : String(m.ad), c: sy(m.c), d: sy(m.d), e: sy(m.e), da: sy(m.da), ea: sy(m.ea) });
    // Tablo kipi (engine.js mizanKip): fatura verisi yokken tabloya yazılmışsa 'kendi', boşsa 'program'; fatura verisi
    // varken kayıtlı kip korunur – yeniden yükleme kipi DEĞİŞTİRMEZ. 'kendi' kipinde tabloya hiç dokunulmaz.
    const kalemKod = faturaKodlari(F.gider), pre = kodaAit;
    const eskiSatir = (S.mizan || []).filter((m) => !mizanBosMu(m));
    S.ui = S.ui || {}; delete S.ui.mizanProgram; delete S.ui.mizanYerine; delete S.ui.mizanTemiz;
    S.ui.mizanKip = !S.fatura ? (eskiSatir.length ? 'kendi' : 'program') : E.mizanKip(S);
    PROGRAM_MIZAN = F.mizan.map(deger);
    if (S.ui.mizanKip === 'kendi') {
      const n = kalemKod.filter((K) => eskiSatir.some((m) => pre(mizanEfKod(m), [K]) && (m.orj || ['c', 'd', 'e'].some((k) => !E.blank(m[k]))))).length;
      const eksikF = mizanEksikFaturasiz(PROGRAM_MIZAN);
      ms.push(`${F.mizan.length} satır gider (Mizan) – kendi mizanınız kullanılıyor; ${n} hesap kodu mizanınızdan, ${kalemKod.length - n} kod faturadan geliyor${eksikF.length ? `; ${eksikF.length} kod mizanınızda yok, sayılmıyor: ${eksikF.slice(0, 6).join(', ')}${eksikF.length > 6 ? ' …' : ''}` : ''} (mizan tablosuna dokunulmadı; programın tablosuna Mizan sayfasındaki “Programın mizanına dön” ile geçebilirsiniz)`);
    } else {
    const yeni = F.mizan.map((m) => { const r = deger(m); r.orj = clone(r); return r; });
    const eski = eskiSatir.filter((m) => E.mizanSatirDegisti(m) || (m.orj && !E.blank(m.ad) && m.ad !== m.orj.ad));
    S.mizan = yeni;
    const dolu = new Set(), TL = new Intl.NumberFormat('tr-TR', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
    const SUTAD = { c: 'geçen yıl tam dönem', d: 'geçen yıl Eylül–Kasım', e: 'bu yıl Eylül–Kasım', da: 'geçen yıl Ağustos', ea: 'bu yıl Ağustos' };
    let korunan = 0, elleSatir = 0; const notlar = [], kodYok = [];
    eski.forEach((m) => {
      // yalnız adı değişen satır korunur ama “düzeltilen” sayılmaz; fatura verili kalemde Ağustos sütunu da sayılmaz
      const sayilir = E.mizanSatirDegisti(m, mizanSutunlari(m, kalemKod));
      const ok = m.orj ? m.orj.kod : null, j = ok === null ? -1 : S.mizan.findIndex((x, xi) => x.orj && x.orj.kod === ok && !dolu.has(xi));
      if (j < 0) {                                                              // kodu yeni veride yok ya da elle eklenmiş: elle satır olarak kalır
        S.mizan.push(deger(m));
        // düzeltilmiş program satırının kodu yeni veride yok → bütün tutarıyla elle satır (ilave) olur; iletide adıyla söylenir
        if (m.orj) { if (sayilir) kodYok.push(`${ok}${E.blank(m.ad) ? '' : ' ' + m.ad}`); } else if (sayilir) elleSatir++;
        return;
      }
      const y = S.mizan[j]; dolu.add(j); if (sayilir) korunan++;
      if (E.mizanHucreDegisti(m, 'kod')) y.kod = String(m.kod);
      if (!E.blank(m.ad) && m.ad !== m.orj.ad) y.ad = String(m.ad);
      ['c', 'd', 'e', 'da', 'ea'].forEach((k) => {
        if (!E.mizanHucreDegisti(m, k)) return;
        const yeniProg = E.N(y.orj[k]), eskiProg = E.N(m.orj[k]);
        y[k] = sy(m[k]);
        if (yeniProg !== eskiProg) notlar.push(`${ok} ${SUTAD[k]}: programın yeni değeri ${TL.format(yeniProg)}, sizin düzeltmeniz ${TL.format(E.N(m[k]))} korundu`);
      });
    });
    const ek = [];
    if (korunan) ek.push(`elle düzeltilen ${korunan} satır korundu`);
    if (elleSatir) ek.push(`elle eklenen ${elleSatir} satır korundu`);
    const geri = ek.length ? ` (Mizan sayfasında tek tıkla programdan gelen değere dönebilirsiniz)` : '';
    if (kodYok.length) ek.push(`${kodYok.length} düzeltilmiş satırın hesabı yeni veride yok; elle satır olarak korundu: ${kodYok.slice(0, 6).join(', ')}${kodYok.length > 6 ? ' …' : ''}`);
    const asim = S.mizan.length > MIZAN_SATIR ? `; ⚠ mizan ${MIZAN_SATIR} satırı aştı, son ${S.mizan.length - MIZAN_SATIR} satır alınmadı` : '';
    ms.push(`${F.mizan.length} satır gider (Mizan)${ek.length ? ` – ${ek.join(', ')}${geri}` : ''}${asim}${notlar.length ? '; ' + notlar.join('; ') : ''}`);
    }
  }
  if (Array.isArray(F.dagilim)) {
    S.dagilim = F.dagilim.map((x) => ({ kod: E.blank(x.kod) ? null : String(x.kod), ad: E.blank(x.ad) ? null : String(x.ad), a: Array.from({ length: 12 }, (_, m) => sy((x.a || [])[m])), kdv: sy(x.kdv) }));
    ms.push(`${F.dagilim.length} satır aylık dağılım${F.dagilim.some((x) => String(x.kod) === '391') ? ' (satış KDV’si dahil)' : ''}`);
  }
  const es = [], yok = [];
  (F.digerGelir || []).forEach((g) => {
    const k = trk(g.ad), an = k.indexOf('yaz') >= 0 ? 'yaz' : (/k[ıi]yafet|forma/.test(k) ? 'kıyafet' : (k.indexOf('servis') >= 0 ? 'servis' : null));
    const i = an ? S.params.digerGelir.findIndex((d) => trk(d.ad).indexOf(an) >= 0) : -1;
    if (i < 0) { if (sy(g.adet) || sy(g.fiyat)) yok.push(g.ad); return; }
    const d = S.params.digerGelir[i]; d.gAdet = sy(g.adet) || null; d.gFiyat = sy(g.fiyat) || null; d.gDonem = g.donem || null; d.gYilFarki = sy(g.yilFarki);
    if (d.gAdet) es.push(`${d.ad}: ${NF0.format(d.gAdet)} × ${NF0.format(d.gFiyat || 0)} TL${E.N(d.gYilFarki) > 1 ? ` (${E.N(d.gYilFarki)} yıl enflasyonla)` : ''}`);
  });
  if (es.length) ms.push('diğer gelirler (' + es.join('; ') + ')');
  // bozuk (null / nesne olmayan) kalem satırı açılışı durdurmasın: ayıklanır
  const gider = (F.gider && Array.isArray(F.gider.kalemler)) ? Object.assign({}, F.gider, { kalemler: F.gider.kalemler.filter((x) => x && typeof x === 'object') }) : null;
  if (gider) ms.push(`gider tahmini (${gider.kalemler.length} hesap kodu; gerçekleşen: ${gider.gercekDonem || 'henüz yok'})${gider.gecenEksik && gider.gecenEksik.metin ? ' – ' + gider.gecenEksik.metin : ''}`);
  const kisiTemiz = (F.personel && Array.isArray(F.personel.kisiler)) ? F.personel.kisiler.filter((b) => b && typeof b === 'object' && !E.blank(b.ad) && String(b.ad).trim() !== '')
    .map((b) => (typeof b.gorev === 'string' && deGorevAdi(b.gorev) !== b.gorev ? Object.assign({}, b, { gorev: deGorevAdi(b.gorev) }) : b)) : [];   // eski görev adı (D. Eğitimi)
  const personel = kisiTemiz.length ? Object.assign({}, F.personel, { kisiler: kisiTemiz }) : null;   // adı boş kayıtlar alınmaz
  if (personel) ms.push(`kesinleşen kadro (${personel.kisiler.length} kişi)`);
  const mizanProg = PROGRAM_MIZAN || (S.fatura && Array.isArray(S.fatura.mizan) ? S.fatura.mizan : null); PROGRAM_MIZAN = null;
  S.fatura = { kimlik: F.kimlik || null, kurum: F.kurum || null, butceYili: F.butceYili || null, olusturma: F.olusturma || null, yuklenme: new Date().toISOString().slice(0, 10), satis: F.satis || null, gider, personel,
    mizan: mizanProg,     // programın son mizanı (“Programın mizanına dön” için)
    vukSinir: F.vukSinir && E.N(F.vukSinir.sinir) > 0 ? { yil: E.N(F.vukSinir.yil), sinir: E.N(F.vukSinir.sinir) } : null,   // demirbaş sınırı (Okulist Analiz'in tablosu)
    ufeTufe: ufeTufeGecerli(F.ufeTufe) ? F.ufeTufe : null };   // son açıklanan ÜFE / TÜFE on iki aylık ortalamaları (BTSO; yalnız öneri)
  if (personel) {    // beyannamede olup planda olmayan kişiler boş satırlara eklenir (bir kez; silinen yeniden eklenmez)
    // Aynı kısaltmaya düşen kişiler AYRI satırlar olarak eklenir (brüt ücretleri bellidir); adı boş kayıt eklenmez; satır yetmezse
    // liste büyür (100 satır sınırı yok). S.ui.belgeEklenen her eklenen satır için adı bir kez tutar (aynı ad birden çok olabilir):
    // bir adın beyannamedeki kişi sayısı, o adla daha önce eklenen satır sayısını aşarsa aradaki fark kadar kişi eklenir.
    const k = kadroKarsilastir(), ekl = ((S.ui && S.ui.belgeEklenen) || []).slice(), eklSay = {}, beySay = {}; let n = 0, ng = 0;
    ekl.forEach((a) => { eklSay[a] = (eklSay[a] || 0) + 1; });
    personel.kisiler.forEach((b) => { if (b && !E.blank(b.ad)) beySay[b.ad] = (beySay[b.ad] || 0) + 1; });
    // önceden eklenmiş (mavi) satırların beyanname bilgisi yeni veriyle tazelenir (brüt, gün, kısmi süreli –
    // eski kayıtlara da yansısın); elle yazılan alanlar değişmez
    (k ? k.eslesen : []).forEach((e) => { const p = S.personel[e.plan.i]; if (e.plan.bagli && p && p.belge) Object.assign(p.belge, { ay: personel.ay || p.belge.ay || null, brut: E.N(e.b.brut), gun: E.N(e.b.gun), grup: e.b.grup || null, kismi: !!e.b.kismi, net: E.blank(e.b.net) ? null : E.N(e.b.net), nobet: E.N(e.b.nobet) > 0 ? E.N(e.b.nobet) : null }); });
    (k ? k.eslesen : []).forEach((e) => { if (e.plan.bagli && belgeGoreviUygula(e.plan.i, e.b)) ng++; });   // önceden eklenmiş, görevi boş satırlar
    (k ? k.beyanda : []).forEach((b) => {
      if ((eklSay[b.ad] || 0) >= beySay[b.ad]) return;
      // yalnız BÜTÜNÜYLE boş satır kullanılır: adı silinmiş ama sınıfı / görevi / saati kalmış satıra eklenen kişi o satırın
      // eski seçimlerini alıyordu (hizmetli “Eğitim personeli / D. Eğitimi” göründü); yoksa yeni satır açılır.
      let i = S.personel.findIndex(bosPersonelSatiri);
      if (i < 0) { S.personel.push(clone(DEFAULTS.personel[0])); i = S.personel.length - 1; }
      Object.assign(S.personel[i], { ad: b.ad, id: persYeniId(), tur: E.blank(S.personel[i].tur) ? 'Kadrolu' : S.personel[i].tur,
        belge: { ad: b.ad, ay: personel.ay || null, brut: E.N(b.brut), gun: E.N(b.gun), grup: b.grup || null, kismi: !!b.kismi, net: E.blank(b.net) ? null : E.N(b.net), nobet: E.N(b.nobet) > 0 ? E.N(b.nobet) : null } });
      belgeGoreviUygula(i, b);
      ekl.push(b.ad); eklSay[b.ad] = (eklSay[b.ad] || 0) + 1; n++;
    });
    S.ui = S.ui || {}; S.ui.belgeEklenen = ekl;
    if (n) ms.push(`${n} kişi beyannameden personel listesine eklendi (mavi; net maaş önerisi brütten; görev / branş meslek kodundan)`);
    if (ng) ms.push(`${ng} kişinin boş olan görev / branş alanı meslek kodundan dolduruldu`);
    if (beyanOcakSonrasi(personel.ay)) ms.push(`<b>Dikkat:</b> beyanname ayı ${esc(personel.ay)} – netler Ocak ${yilSay(0)} zammını içeriyor olabilir. Mevcut net maaş zamdan ÖNCEKİ (Aralık) maaş olmalı; Ocak zamlı personelde Aralık netini mavi sayının üzerine yazın, yoksa zam iki kez hesaplanır`);
    if (k && k.belirsiz.length) ms.push(`aynı kısaltmaya düşen ${k.belirsiz.length} ad elle kontrol edilmeli (Personel ekranı)`);
  }
  if ((E.blank(S.meta.okul) || S.meta.okul === 'Örnek Okul') && F.kurum) S.meta.okul = F.kurum;
  let uy = '';
  if (F.butceYili && E.N(F.butceYili) !== E.N(S.meta.butceYili)) uy += ` ⚠ Veri ${F.butceYili} bütçe yılı için hazırlanmış; bu çalışmanın bütçe yılı ${E.N(S.meta.butceYili)}.`;
  if (yok.length) uy += ` Eşleşmeyen diğer gelir: ${yok.join(', ')} (Varsayımlar’da elle girin).`;
  return { hata: !!uy && uy.indexOf('⚠') >= 0, metin: `✔ Okulist Analiz verisi yüklendi${F.kurum ? ' – ' + esc(F.kurum) : ''}: ${esc(ms.join(', ') || 'bilgi')}.${esc(uy)} Elle girilen veriler değişmedi.` };
}
function faturaDosyasi(F) { FATURA_MSG = faturaUygula(F); S = normalize(S); buildAll(); touch(); go('baslangic'); }
function faturaBilgiHtml(yer) {   // bilgi paneli (hesaba girmez): satış faturalarından öğrenci, fiili ücret ve gerçekleşen indirim
  const f = S.fatura && S.fatura.satis; if (!f) return '';
  const aylar = (f.aylar || []).filter((a) => a.ogrenci > 0 || a.yazOkulu > 0);
  const ayAd = (s) => { const m = String(s || '').match(/^(\d{4})-(\d{2})/); return m ? AYLAR[+m[2] - 1].slice(0, 3) + ' ' + m[1] : String(s || ''); };
  const kdvE = E.N(S.params.kdv), yd = !!E.N(S.params.faturaYemekDahil);
  const ag = R.og.map((o) => o.R), agT = ag.reduce((a, x) => a + x, 0);
  const ort = (j) => { let s = 0, w = 0; S.ucret.ilan.forEach((r, i) => { const v = E.N(r[j]); if (v > 0) { const k = agT > 0 ? ag[i] : 1; s += v * k; w += k; } }); return w > 0 ? s / w : 0; };
  const ilan = ort(0) + ort(1) + (yd ? ort(3) : 0), fiili = E.N(f.yillikUcret && f.yillikUcret.ortalama) * (1 + kdvE);
  const ind = ilan > 0 && fiili > 0 ? 1 - fiili / ilan : null;
  const ogrT = `<div class="tw"><table><thead><tr><th>Ay</th><th>Eğitim faturası (öğrenci)</th><th>Eğitim (KDV hariç)</th><th>Yaz okulu</th><th>Kitap + kırtasiye</th><th>Satış KDV’si</th></tr></thead><tbody>${aylar.map((a) => `<tr><td class="l">${esc(ayAd(a.ay))}</td>${td(F(a.ogrenci, 'int'))}${td(F(a.egitim, 'int'))}${td(F(a.yazOkulu, 'z'))}${td(F(E.N(a.kitap) + E.N(a.kirtasiye), 'z'))}${td(F(a.kdv, 'int'))}</tr>`).join('')}</tbody></table></div>`;
  const ust = `<div class="card fbilgi"><h2>Faturadan gelen bilgi – ${esc(S.fatura.kurum || '')} <span class="sub0">(${esc(f.donem || '')}; Okulist Analiz programı, ${fmtDate(S.fatura.yuklenme)})</span></h2>
<p class="sub">Satış faturaları öğrenci adına ve her ay kesildiği için <b>bir aydaki eğitim faturası adedi o ayın öğrenci sayısıdır</b>. Bu bilgiler geçmişi gösterir, hesaba girmez; öğrenci planı ve ücretler sizin girdiklerinizdir.</p>`;
  if (yer === 'ogrenci') {
    return ust + `<div class="msg i">Faturalara göre son tam ayda (${esc(ayAd(f.ogrenciAy))}) <b>${F(f.ogrenci, 'int')} öğrenci</b> eğitim faturası almış. Bu planda toplam öğrenci: <b>${F(R.ogrToplam, 'int')}</b>.</div>${ogrT}</div>`;
  }
  const au = f.aylikUcret || {};
  return ust + `<div class="tw"><table><tbody>
<tr><td>Öğrenci başına fiili aylık eğitim tutarı (KDV hariç): ortalama · en sık · en yüksek</td>${td(`${F(au.ortalama, 'int')} · ${F(au.enSik, 'int')} · ${F(au.enYuksek, 'int')}`)}</tr>
<tr><td>Fiili yıllık eğitim ücreti, öğrenci başına ortalama (× 10 ay, KDV dahil %${F(kdvE * 100, 'int')})</td>${td(F(fiili, 'int'))}</tr>
<tr><td>3.1 geçen yıl ilan ücreti, öğrenci ağırlıklı ortalama (eğitim + etüt${yd ? ' + yemek' : ''}, KDV dahil)</td>${td(ilan > 0 ? F(ilan, 'int') : '3.1 tablosu boş')}</tr>
<tr><td><b>Gerçekleşen ortalama indirim oranı</b> (1 − fiili ÷ ilan; erken kayıt, kardeş, burs, peşin vb. toplamı)</td>${td(ind === null ? '—' : '<b>' + F(ind, 'pct') + '</b>')}</tr>
<tr><td>0 TL eğitim faturası (tam burslu / muaf olabilir)</td>${td(F(au.sifir, 'int'))}</tr>
<tr><td>Kitap ve kırtasiye, öğrenci başına (KDV hariç)</td>${td(`${F(f.kitapOgrBasi, 'int')} + ${F(f.kirtasiyeOgrBasi, 'int')}`)}</tr></tbody></table></div>
<div class="fld"><label>Yemek bedeli eğitim faturasına dahil (ayrı faturalanmıyor)</label>${sel('params.faturaYemekDahil', [[1, 'Evet'], [0, 'Hayır']], { t: 'sel-n' })}<span class="unit"></span><div class="hint">Evet ise fiili ücret, ilan edilen eğitim + etüt + yemek toplamıyla karşılaştırılır. Yalnız bu karşılaştırmayı etkiler.</div></div></div>`;
}

// ---------------------------------------------------------------- Aylık Dağılım (Okulist Analiz programı → nakit akışı)
const AY_KISA = ['Eyl', 'Eki', 'Kas', 'Ara', 'Oca', 'Şub', 'Mar', 'Nis', 'May', 'Haz', 'Tem', 'Ağu'];
const DAGILIM_BOS = () => ({ kod: null, ad: null, a: Array(12).fill(null), kdv: null });
function dagilimDurum(i) {
  const x = S.dagilim[i]; if (!x || E.blank(x.kod)) return ['', ''];
  const t = x.a.reduce((s, v) => s + E.N(v), 0), es = R.nakit.kod.some((c) => c.kod === String(x.kod));
  if (String(x.kod).trim() === '391') return [tutarYazi(t), 'Satış KDV’si'];
  if (/^26[04]/.test(String(x.kod).trim())) return [tutarYazi(t), 'Yatırım (260 / 264)'];
  return [tutarYazi(t), es ? 'Eşleşti' : 'Eşleşmedi'];
}
function viewDagilim() {
  const rows = S.dagilim.map((m, i) => `<tr><td class="c">${i + 1}</td>${['kod', 'ad'].map((k, c) => `<td class="inc">${inp(`dagilim.${i}.${k}`, 'text', { g: 'ad', r: i, c })}</td>`).join('')}${m.a.map((_, k) => `<td class="inc">${inp(`dagilim.${i}.a.${k}`, 'tl', { g: 'ad', r: i, c: k + 2 })}</td>`).join('')}<td class="inc">${inp(`dagilim.${i}.kdv`, 'num', { g: 'ad', r: i, c: 14 })}</td><td class="n o" data-adt="${i}"></td><td class="c o" data-ade="${i}"></td></tr>`).join('');
  return `<div class="card"><h2>Aylık Dağılım – Okulist Analiz programı tablosu yapıştırma alanı</h2>
<p class="sub"><b>Okulist Analiz programındaki Bütçe Tablosu sayfasının “Aylık dağılım (nakit akışı için)” bölümünden kopyalanan tabloyu ilk hücreye yapıştırın</b> (Ctrl+V).</p><details class="ayr"><summary>Ayrıntılar</summary><ul><li>15 sütun: hesap kodu (üst kod: 740.03, 255) · hesap adı · Eylül … Ağustos ay payları (%, toplam 100) · ortalama alış KDV oranı (%).</li><li>Tabloda olmayan kodun giderleri <a class="lnk" data-go="nakit">Nakit Akışı</a>’nda aylara eşit dağıtılır ve Varsayımlar’daki varsayılan alış KDV oranı kullanılır.</li><li>Payların toplamı 100 değilse 100’e ölçeklenir.</li><li>Aynı kod iki kez yazılırsa ilk satır geçerlidir.</li></ul></details>
<div class="row noprint"><button class="btn warn sm" data-act="dagilim-clear">Tabloyu temizle</button><span class="o" id="dagilimSum"></span></div>
<div class="tw st sbt s3" style="max-height:68vh"><table id="tbldag"><thead><tr><th>#</th><th class="inh">Hesap kodu</th><th class="inh">Hesap adı</th>${AY_KISA.map((a) => `<th class="inh">${a} %</th>`).join('')}<th class="inh">Alış KDV %</th><th>Toplam %</th><th>Eşleşme</th></tr></thead><tbody>${rows}</tbody></table></div></div>`;
}
RENDER.dagilim = function () {
  let n = 0, es = 0;
  $$('[data-adt]').forEach((td) => { const i = Number(td.dataset.adt), [t, e] = dagilimDurum(i); td.textContent = t; const te = $(`[data-ade="${i}"]`); te.textContent = e; te.classList.toggle('redc', e === 'Eşleşmedi'); te.classList.toggle('okc', e === 'Eşleşti'); if (e) n++; if (e === 'Eşleşmedi') es++; });
  $('#dagilimSum').textContent = n ? `${n} satır · eşleşmeyen: ${es}` : 'Henüz satır yok (bütün giderler aylara eşit dağıtılır)';
};

// ---------------------------------------------------------------- Nakit Akışı
const NAKIT_SATIR = [['b', 'GİRİŞLER'], ['pesin', 'Peşin tahsilat (KDV hariç)'], ['taksit', 'Taksit tahsilatı (KDV hariç)'], ['satisKdv', 'Tahsil edilen satış KDV’si'], ['digerGelir', 'Diğer gelirler (yıllık ÷ 12)'], ['ayrilis', 'Yıl içi ayrılış: alınmayan / iade edilen ücret (KDV dahil)'], ['tahsilKayip', 'Tahsil edilemeyen alacak'], ['giris', 'TOPLAM GİRİŞ', 'tot'],
  ['b', 'ÇIKIŞLAR'], ['net', 'Personel net ödemeleri'], ['sgk', 'SGK primleri (işçi + işveren; önceki ay)'], ['muhtasar', 'Muhtasar (gelir vergisi + damga; önceki ay)'], ['norm', 'Norm kadro açığı'], ['g740', '740 Hizmet üretim giderleri'], ['g760', '760 Pazarlama, satış ve dağıtım'], ['g770', '770 Genel yönetim'], ['g780', '780 Finansman'], ['g25', '253–255 Sabit kıymet alımları'], ['g26', '260 / 264 Yatırım (planlanan alım)'], ['digerGider', 'Diğer Giderler (faturasız)'], ['pos', 'POS komisyonu'], ['tasarruf', 'Ayrılan öğrenciyle azalan gider'], ['alisKdv', 'Alış KDV’si'], ['kdvOdeme', 'KDV ödemesi (önceki ayın ödenecek KDV’si)'], ['cikis', 'TOPLAM ÇIKIŞ', 'tot'],
  ['netAkis', 'NET NAKİT AKIŞI', 'tot'], ['donemBasi', 'Ay başı nakit'], ['kumulatif', 'KÜMÜLATİF NAKİT (ay sonu)', 'tot kum'],
  ['b', 'KDV DURUMU'], ['kdvSatis', 'Hesaplanan satış KDV’si (fatura ayında)'], ['kdvAlis', 'Alış KDV’si'], ['kdvDevIn', 'Önceki aydan devreden KDV'], ['kdvOdenecek', 'Ay sonu: ödenecek KDV'], ['kdvDevOut', 'Ay sonu: devreden KDV']];
// ek ders satırı yalnız tutarı varken, norm açığının üstünde görünür
const nakitSatirlari = () => NAKIT_SATIR.flatMap((x) => (x[0] === 'norm' && R.nakit.toplam.ekDers > 0.5 ? [['ekDers', 'Ek ders: atölye / kulüp'], x] : [x])).filter(([k]) => !['g26', 'ayrilis', 'tahsilKayip', 'pos', 'tasarruf'].includes(k) || Math.abs(R.nakit.toplam[k]) > 0.5);
// Eylül öncesi tahsilat (V.1.2)
function oncekiTablo(n) {
  const o = n.onceki, ekli = S.params.nakitOncesi === 'ekle'; if (!o.aylar.length) return '';
  const st = [['pesin', 'Peşin tahsilat (KDV hariç)'], ['taksit', 'Taksit tahsilatı (KDV hariç)'], ['kdv', 'Tahsil edilen satış KDV’si'], ['kesinti', 'Tahsil edilemeyen alacak ve POS komisyonu'], ['toplam', 'EYLÜL ÖNCESİ TAHSİLAT', 'tot']].filter(([k]) => k !== 'kesinti' || Math.abs(o.kesinti) > 0.5);
  const cift = ekli && E.N(S.params.nakitBaslangic) > 0 && S.ui.nakitCiftOnay !== E.N(S.params.nakitBaslangic);
  return `<h3>Eylül öncesi tahsilat (erken kayıt dönemleri)</h3><div class="tw"><table id="tblOnceki"><thead><tr><th>Kalem</th>${o.aylar.map((a) => th(a.ay)).join('')}<th>Toplam</th></tr></thead><tbody>${st.map(([k, ad, c]) => `<tr class="${c || ''}"><td>${ad}</td>${o.aylar.map((a) => td(F(a[k], 'neg'))).join('')}<td class="n"><b>${F(o[k], 'neg')}</b></td></tr>`).join('')}</tbody></table></div>
<p class="sub" id="oncekiNot">${ekli ? `Bu tutar 1 Eylül nakit mevcuduna eklendi: ${F(E.N(S.params.nakitBaslangic), 'neg')} + ${F(o.toplam, 'int')} = <b>${F(n.satir.donemBasi[0], 'neg')} TL</b>.` : `Bu tutar aşağıdaki kümülatif nakde <b>eklenmedi</b>. <button class="btn sm noprint" data-act="oncesi-uygula">1 Eylül nakit mevcuduna ekle</button>`} Yaz aylarında bu tahsilattan yapılan ödemeler hesaba katılmaz; 1 Eylül nakdi olduğundan yüksek görünebilir.</p>${cift ? `<div class="msg e" id="ciftNakit">⚠ 1 Eylül nakit mevcudu kutusunda ${F(E.N(S.params.nakitBaslangic), 'int')} TL yazılı. Bu tutar Eylül öncesi tahsilatı içeriyorsa aynı para iki kez sayılıyor. <button class="btn sm noprint" data-act="oncesi-kalsin">İçeriyor – ayrıca ekleme</button> <button class="btn sm noprint" data-act="nakit-cift-onay">İçermiyor</button></div>` : ''}`;
}
RENDER.nakit = function () {
  if (gecersizMi()) { $('#v-nakit').innerHTML = `<div class="card"><h2>Aylık nakit akışı</h2>${gecersizHtml('nakit akışı')}</div>`; return; }
  const n = R.nakit, b = n.bilgi, Z = (v) => (v === null || v === undefined ? '' : F(v, 'neg'));
  const rows = nakitSatirlari().map(([k, lab, cls]) => (k === 'b' ? `<tr class="sec"><td>${lab}</td><td colspan="13"></td></tr>`
    : `<tr class="${cls || ''}"><td>${lab}</td>${n.satir[k].map((v) => `<td class="n${(k === 'kumulatif' && v < -0.5) ? ' redc' : ''}">${Z(v)}</td>`).join('')}<td class="n"><b>${Z(n.toplam[k])}</b></td></tr>`)).join('');
  const ch = barChart({ title: 'Aylık net nakit akışı ve kümülatif nakit (TL)', cats: n.aylar.map((a) => a.slice(0, 3) + a.slice(-2)), series: [{ name: 'Net nakit akışı', color: '#9BC2E6', vals: n.satir.netAkis }, { name: 'Kümülatif nakit', color: '#1F4E79', vals: n.satir.kumulatif }], h: 280 });
  $('#v-nakit').innerHTML = `<div class="card"><h2>Aylık nakit akışı – ${R.V.yil}-${String(R.V.yil + 1).slice(2)} (Eylül–Ağustos)</h2>
<p class="sub">Tutarlar KDV dahildir; satış ve alış KDV’si ayrı satırlardadır. Parametreler: <a class="lnk" data-go="varsayim">Varsayımlar</a> → Nakit akışı.</p><details class="ayr"><summary>Ayrıntılar</summary><ul><li>Tedarikçi ödemeleri fatura ayındadır.</li><li>Peşin ödeme kayıttan ${F(E.N(S.params.nakitGun), 'int')} gün sonra gelir.</li><li>Diğer öğrenciler ${n.taksitSayisi} taksit öder; ilk taksit kayıt ayındadır.</li><li>Kayıt tarihi = kayıt döneminin orta tarihi.</li><li>Gider kodlarının aylara dağılımı <a class="lnk" data-go="dagilim">Aylık Dağılım</a>’dan gelir; yoksa eşit dağıtılır.</li></ul></details>
<div class="msg ${b.enDusuk < 0 ? 'e' : 'i'}">${b.enDusuk < 0 ? `⚠ Nakit açığı: en düşük kümülatif nakit ${F(b.enDusuk, 'int')} TL (${esc(b.enDusukAy)} sonu)` : `✔ Nakit açığı yok: en düşük kümülatif nakit ${F(b.enDusuk, 'int')} TL (${esc(b.enDusukAy)} sonu)`}</div>
${oncekiTablo(n)}<div class="tw st sbt s1"><table class="nakit"><thead><tr><th>Kalem</th>${n.aylar.map((a) => th(a)).join('')}<th>Toplam</th></tr></thead><tbody>${rows}</tbody></table></div>
<h3>Bilgi ve kontrol</h3><div class="tw"><table><tbody>
<tr><td>Eylül’den önce tahsil edilen (KDV hariç; üstteki tabloda)</td>${td(F(b.oncesi, 'int'))}</tr>
<tr><td>Ağustos’tan sonraya kalan taksitler (KDV hariç; ${DONEM(0)} dönemi dışında)</td>${td(F(b.sonrasi, 'int'))}</tr>
<tr id="saglama"><td>Sağlama: Eylül öncesi ${F(b.oncesi, 'int')} + 12 ay ${F(n.toplam.pesin + n.toplam.taksit, 'int')} + Ağustos sonrası ${F(b.sonrasi, 'int')} = dönemin net öğrenci geliri</td>${td(F(b.oncesi + n.toplam.pesin + n.toplam.taksit + b.sonrasi, 'int'))}</tr>
<tr><td>Kontrol: tahsilat toplamı (Eylül öncesi + 12 ay + Ağustos sonrası) − net öğrenci geliri (0 olmalı)</td>${td(F(b.kontrolTahsilat, 'd2'))}</tr>
<tr><td>Kontrol: 12 ayın işletme gideri − kullanılan bütçe toplamı (0 olmalı)</td>${td(F(b.kontrolGider, 'd2'))}</tr>
<tr><td>Bilgi: personel çıkışları − bordro bütçe maliyeti (Eylül’de ödenen önceki dönem SGK / muhtasarı − ertesi yıla kalan Ağustos SGK / muhtasarı)</td>${td(F(b.farkPersonel, 'int'))}</tr></tbody></table></div>
<div class="chart">${ch}</div>
<p class="sub"><b>Varsayımlar:</b> tahsil edilen satış KDV’si tahsilatla gelir; hesaplanan KDV (KDV durumu) fatura ayında doğar.</p><details class="ayr"><summary>Ayrıntılar</summary><ul><li>Eğitim faturaları Eylül–Haziran kesildiği için yıllık satış KDV’si bu 10 aya eşit dağılır.${R.nakit.kdv391 ? ' Bu çalışmada Aylık Dağılım’daki <b>391</b> satırının (satış faturalarının gerçek dağılımı) payları kullanıldı.' : ''}</li><li>Diğer gelirler ve Diğer Giderler KDV’sizdir; aylara eşit dağılır.</li><li>Personel net ücreti o ay, SGK ve muhtasar ertesi ay ödenir.</li><li>Net yazılan bina kirasında net tutar o ay, stopaj izleyen ay ödenir.</li><li>Eylül başında devreden KDV 0 alınır.</li><li>Eylül’de ödenen önceki Ağustos KDV’si yerine bu yılın Ağustos sonucu kullanılır.</li><li>Sınıfın yıllık net ücreti kayıt dönemlerine, o dönemde kaydolan öğrenci sayısıyla bölünür.</li><li>Peşin / taksitli ayrımı “Peşin ödeyen” sayısıyla yapılır.</li></ul></details>
<div class="row noprint"><button class="btn pri" data-act="print">Yazdır / PDF olarak kaydet</button><button class="btn" data-act="csv-nakit">CSV indir</button></div></div>`;
};

// ---------------------------------------------------------------- Veli ücret listesi
// Dönem fiyatları (erken kayıt dönemlerindeki veli fiyatları):
// erken kayıt indirimi motordaki gibi eğitime, seçime göre etüde ve yemeğe uygulanır (app_ozet.js donemKalemi – Fiyatlar sayfasıyla tek hesap);
// kitap-kırtasiye indirimsiz eklenir, takviye pakete dahil değildir. Kişiye bağlı indirimler (sadakat, kardeş, personel çocuğu, burs,
// peşin) tabloya girmez. Motor yuvarlamaz; tutar kuruşlu çıkarsa kuruşuyla yazılır. Yalnız gösterim – hesap değişmez.
// Kayıtlı çalışmada “Uygula” denene kadar önceki hesap: indirim eğitim + etüde, yemeğe değil (params.veliKurali, V.1.2)
function donemFiyatlari(yeni = veliYeni()) {
  return R.ozet.tablo.map((t, i) => {
    const diger = t.paket - t.uygulanan - t.etut - t.yemek;
    return { sinif: t.sinif, donem: E.indirimOran(S, i).donem.map((d) => { const k = yeni ? donemKalemi(t.uygulanan, t.etut, t.yemek, d) : { egitim: t.uygulanan * (1 - d), etut: t.etut * (1 - d), yemek: t.yemek }; return { egEt: k.egitim + k.etut, yemek: k.yemek, paket: k.egitim + k.etut + k.yemek + diger }; }) };
  });
}
// listede indirim hangi kaleme uygulanıyor (yazı ve CSV başlığı rakamla aynı kuralı söyler)
const veliIndirim = (k) => (k === 'etut' ? !veliYeni() || EVET(S.params.erkenEtut, true) : veliYeni() && EVET(S.params.erkenYemek, false));
const tutarYaz = (v) => { if (Number.isNaN(v)) return '—'; const r = Math.round(v * 100) / 100; return Math.abs(r) < 0.005 ? '<span class="dash">—</span>' : r.toLocaleString('tr-TR', { minimumFractionDigits: r % 1 ? 2 : 0, maximumFractionDigits: 2 }); };
const donemAralik = (i) => { const V = R.V, b = fmtDate(V.donemBas[i]), s = fmtDate(S.params.donem[i].bit); return b || s ? `${b} – ${s}` : ''; };
RENDER.veli = function () {
  const oz = R.ozet, V = R.V;
  const dash = (v) => (Math.abs(v) < 0.5 ? '<span class="dash">—</span>' : F(v, 'int'));
  $('#v-veli').innerHTML = `<div class="card lp"><h1>${esc(S.meta.okul || 'Okul')}</h1><h2>${V.yil}-${String(V.yil + 1).slice(2)} EĞİTİM-ÖĞRETİM YILI KAYIT ÜCRETLERİ</h2><p class="c">Yıllık, KDV dahil (TL)</p>${fiyatEksikHtml(true)}
<div class="tw"><table><thead><tr>${['Sınıf', 'Eğitim', 'Etüt', 'Eğitim + Etüt', 'Yemek', 'Kitap-Kırtasiye', 'Takviye Ders*', 'Toplam Paket (Takviye hariç)'].map((h) => th(h)).join('')}</tr></thead><tbody>
${oz.tablo.map((t) => `<tr><td class="l">${esc(t.sinif)}</td>${td(dash(t.uygulanan))}${td(dash(t.etut))}${td(dash(t.uygulanan + t.etut))}${td(dash(t.yemek))}${td(dash(t.kitap))}${td(dash(t.takviye))}${td('<b>' + dash(t.paket) + '</b>')}</tr>`).join('')}</tbody></table></div>
<p class="sub">* Takviye ders isteğe bağlıdır; paket toplamına dahil değildir. Ücretler yıllıktır ve KDV dahildir.</p>${kitapFarkHtml()}
<div class="bar">KAYIT DÖNEMLERİ VE ERKEN KAYIT İNDİRİMLERİ</div>
<div class="tw"><table><thead><tr><th>Dönem</th><th>Başlangıç</th><th>Bitiş</th><th>Erken kayıt indirimi</th></tr></thead><tbody>${S.params.donem.map((d, i) => `<tr><td class="l">${i + 1}. kayıt dönemi</td><td class="c">${fmtDate(V.donemBas[i])}</td><td class="c">${fmtDate(d.bit)}</td><td class="c">${F(E.N(d.indirim), 'pct0')}${indBaslik('d' + i)}</td></tr>`).join('')}</tbody></table></div>
<p class="sub noprint">Bu bölüm okulun kayıt takvimini gösterir; paylaşmak istemiyorsanız yazdırmadan önce Yazdır penceresinde bu sayfayı kısaltın.</p>
<div class="bar">KAYIT DÖNEMLERİNE GÖRE UYGULANACAK ÜCRETLER</div>
<div class="tw"><table id="tblDonemFiyat"><thead><tr><th rowspan="2">Sınıf</th>${S.params.donem.map((d, i) => `<th colspan="2">${i + 1}. dönem<br><span style="font-weight:normal">${donemAralik(i)}</span><br>indirim ${F(E.N(d.indirim), 'pct')}${indBaslik('d' + i)}</th>`).join('')}</tr>
<tr>${S.params.donem.map(() => '<th>Eğitim + Etüt</th><th>Paket</th>').join('')}</tr></thead><tbody>
${donemFiyatlari().map((r, i) => `<tr><td class="l">${esc(r.sinif)}</td>${r.donem.map((x, j) => `${td(tutarYaz(x.egEt) + indHucre(i, 'd' + j))}${td('<b>' + tutarYaz(x.paket) + '</b>')}`).join('')}</tr>`).join('')}</tbody></table></div>
<p class="sub">Yıllık, KDV dahil (TL). ${(() => { const k = ['eğitim'].concat(veliIndirim('etut') ? ['etüt'] : [], veliIndirim('yemek') ? ['yemek'] : []); return 'Erken kayıt indirimi ' + (k.length > 1 ? k.slice(0, -1).join(', ') + ' ve ' + k[k.length - 1] : k[0]) + ' ücretine uygulanır. '; })()}Kişiye bağlı indirimler bu tabloda yoktur; sözleşmede ayrıca uygulanır.</p><details class="ayr noprint"><summary>Ayrıntılar</summary><ul><li>Eğitim + Etüt = eğitim × (1 − dönem indirimi) + etüt${veliIndirim('etut') ? ' × (1 − dönem indirimi)' : ' (indirimsiz)'}.</li><li>Paket = bu tutar + yemek${veliIndirim('yemek') ? ' × (1 − dönem indirimi)' : ' (indirimsiz)'} + kitap-kırtasiye (indirimsiz; takviye ders dahil değil).</li><li>Kişiye bağlı indirimler: kayıt yenileyende sadakat, kardeş, personel çocuğu, burs, peşin ödeme.</li>${S.params.bursKurali === 'toplam' ? '<li>Burs oranı liste fiyatı üzerinden toplam indirimdir: burslu öğrenciye bu tablodaki erken kayıt indirimi ve sadakat ayrıca uygulanmaz, büyük olan uygulanır.</li>' : ''}<li>Tutarlar yuvarlanmadan, planın gelir hesabındaki gibi yazılır.</li></ul></details>
<div class="row noprint"><button class="btn pri" data-act="print-lp">Yazdır / PDF olarak kaydet</button><button class="btn" data-act="csv-veli">CSV indir</button></div></div>`;
};

// ---------------------------------------------------------------- Yıl devri
// Öğrencisi ve dayanağı olmadığı için öbür sayfalarda “—” görünen sınıfın tutarı da taşınır (kayıtlı çalışma değişmesin); hangi sınıf olduğu devir
// ekranında ve devirden sonra yazılır: n.ui.devirDayanaksiz [{ i, v }]. Taşınan satır değiştirilince ya da “Gözden geçirdim” denince not kalkar (V.1.2).
const dayanaksizDevir = (n, R0) => n.ucret.ilan.map((v, i) => ({ i, v: v.slice() })).filter((x) => R0.motor[x.i].ucretYok && x.v.some((t) => E.N(t) > 0));
function devirNotuHtml(id) {
  const l = ((S.ui && Array.isArray(S.ui.devirDayanaksiz)) ? S.ui.devirDayanaksiz : []).filter((x) => x && S.ogr[x.i] && JSON.stringify(S.ucret.ilan[x.i]) === JSON.stringify(x.v));
  return l.length ? `<div class="msg e" id="${id}"><b>Yıl devrinde dayanağı olmayan ${l.length} sınıfın tutarı taşındı, gözden geçirin:</b> ${l.map((x) => esc(S.ogr[x.i].ad)).join(', ')}. Geçen yıl öğrenci yoktu; tutar ilan edilmiş bir ücret değil, hesaptan gelen rakamdır ve bu yılın MEB tavanına dayanak olur. <a class="lnk" data-go="fiyat">Fiyatlar ▸</a> <button class="btn sm noprint" data-act="devir-gozden">Gözden geçirdim</button></div>` : '';
}
function yearRollover(S0, R0) {
  const n = clone(S0), P = n.params, d = R0.derived;
  n.meta.butceYili = E.N(S0.meta.butceYili) + 1;
  P.asgOcak0 = S0.params.asgOcak1; P.asgOcak1 = S0.params.asgOcak2;
  if (!E.blank(S0.params.enflasyon2)) { P.enflasyon = S0.params.enflasyon2; P.enflasyon2 = null; }   // sonraki yılın tahmini
  P.asgOcak2 = E.N(S0.params.asgOcak2) && E.N(S0.params.asgOcak1) ? Math.round(E.N(S0.params.asgOcak2) * E.N(S0.params.asgOcak2) / E.N(S0.params.asgOcak1)) : S0.params.asgOcak2;
  P.gvLimit1 = d.lim2.slice(0, 4);
  P.mezunOgr = E.N(R0.og[R0.og.length - 1].R);      // sınıf atlayanlar “mevcut”a geçer, bu yılın son sınıfı mezun olur (öğrenci artışının tabanı)
  P.donem = P.donem.map((x) => ({ bas: yilEkle(x.bas), bit: yilEkle(x.bit), indirim: x.indirim }));
  P.ekUcret = d.ekUcret[2]; P.ekUcretYeni = null; P.ekUcretSonraki = null;
  P.takUcret = E.blank(S0.params.takUcret) ? null : d.takUcret[2];   // takviye ücreti ek ders gibi devreder (boşsa boş kalır: ek ders ücreti kullanılır)
  // takvim kuralında ekUcret[2] / takUcret[2] bütçe yılının Aralık ücretidir (Temmuz basamağı) → yeni yılın “mevcut”u
  const enfA = E.N(S0.params.enflasyon), enfB = E.blank(S0.params.enflasyon2) ? enfA : E.N(S0.params.enflasyon2);
  const ozelAralik = (u) => E.xround(E.xround(u * (1 + enfA / 2), 0) * (1 + enfB / 2), 0);
  n.ucret.ilan = hamMotor(R0).map((o) => [o.R, o.E === 0 ? 0 : o.Y, o.F === 0 ? 0 : o.AG, o.AO, o.AW]);
  n.ucret.karar = n.ucret.karar.map(() => [null, null, null, null, null]);
  n.ucret.kitapUyg = (n.ucret.kitapUyg || []).map(() => null);
  n.ogr = n.ogr.map((o, i) => ({ ad: o.ad, kademe: o.kademe, giris: o.giris, mevcut: i === 0 ? 0 : R0.og[i - 1].R, yen: [null, null, null, null, null], yeni: [null, null, null, null, null], sube: o.sube, kardes: null, personelCocuk: null, idariCocuk: null, pesin: null, burslu: null, bursOran: o.bursOran, muaf: null, etutAlan: null, takviyeAlan: null }));
  // Motorun “mevcut net”i bütçe yılından önceki Aralık'ın maaşıdır: devreden değer bu yılın Aralık maaşıdır (bordronun 12. ayı). Eylül–
  // Aralık zamlıda Ağustos maaşıyla aynıdır; Ocak–Ağustos zamlıda Ağustos maaşı sonraki yılın zammını içerir, yeni yılda ikinci kez uygulanırdı. Elle
  // yazılmış “bir sonraki net” bu bütçe dönemine düşüyorsa yeni yılın “net maaş (elle)” alanına geçer. Ücretlide saat ücreti aynı kuralla.
  n.personel = n.personel.map((p, i) => {
    if (E.blank(p.ad)) return p;
    const o = R0.pers[i], mat = [o.R, o.S, o.T][R0.bordro[i][11].AD - 1];
    const elle = { yeniNetOverride: R0.bordro[i][19].AD === 3 && !E.blank(p.sonrakiNetOverride) ? p.sonrakiNetOverride : null, sonrakiNetOverride: null };
    if (o.ucretliZam) return Object.assign({}, p, { ucretliSaat: mat || null }, elle);
    // brüte dahil kira: yazılan net kira dahil sayılır ve hesapta düşülür; Aralık kirası eklenerek yazılır
    const kira = mat > 0 && o.kiraAy && o.kiraBrut ? o.kiraAy[11] : 0;
    return Object.assign({}, p, { mevcutNet: mat ? mat + kira : null }, elle);
  });
  n.personel.forEach((p, i) => { const k = R0.pers[i] && R0.pers[i].kiraAy; if (!E.blank(p.ad) && k) p.kira = k[11]; });   // kira
  if (S0.params.ekTakvim === 'enflasyon') n.personel.forEach((p) => { if (!E.blank(p.ad) && E.N(p.ozelEkDers) > 0) p.ozelEkDers = ozelAralik(E.N(p.ozelEkDers)); });
  // hazırlık ödeneği: bütçe yılının tutarı yeni yılın “bu yıl ödenen”i olur; başladığı ay ve yıl içi oranı yeni yılda boş başlar (V.1.2)
  const od = (v) => (E.blank(v) ? v : Math.round(E.N(v) * (1 + R0.odenek.artis) * 100) / 100);
  if (!E.blank(P.odenekNet)) P.odenekNet = od(P.odenekNet);
  if (!E.blank(P.odenekIstisna)) P.odenekIstisna = od(P.odenekIstisna);
  P.odenekArtis = null;
  n.personel.forEach((p) => { ['basAy', 'odenekOran'].forEach((k) => { if (!E.blank(p[k])) p[k] = null; }); if (!E.blank(p.odenekTutar)) p.odenekTutar = od(p.odenekTutar); });
  // gider tutarları taşınmaz: yeni yılın giderleri Okulist Analiz verisinden (ya da mizandan) gelir; dağıtım anahtarı, ücret kalemi ve değişken pay kalır
  n.ig = n.ig.map((r) => (r.tip === 'veri' ? Object.assign({}, r, { c: null, d: null, e: null, da: null, ea: null, enf: null, karar: null }) : r));
  // 260 / 264: süren alımların amortismanı önceki yıllara, planlanan alım yeni yılın “bu yılki alım”ına geçer
  const y26 = R0.ig.top.y26;
  P.amort26Onceki = Math.round((y26.onceki + y26.satir.reduce((t, x) => t + (x.omur > 2 ? x.amortAlim : 0), 0)) * 100) / 100 || null;
  y26.satir.forEach((x) => { P['alim' + x.kod] = x.plan > 0 && !x.altinda ? x.plan : null; P['plan' + x.kod] = null; });
  if (!E.blank(S0.params.omur264) || !E.blank(S0.params.kalanKira264)) P.omur264 = y26.satir[1].omurPlan;
  P.kalanKira264 = null; P.planAy26 = null; P.vukSinir = null;
  P.digerGider = (S0.params.digerGider || []).map((d) => ({ ad: d.ad, tutar: null, ...(d.kiraTip ? { kiraTip: d.kiraTip } : {}) }));   // her yıl yeniden girilir (adlar kalır)
  P.digerGelir = (S0.params.digerGelir || []).map((d) => ({ ad: d.ad, adet: null, fiyat: null, gAdet: null, gFiyat: null, gDonem: null, gYilFarki: null }));   // diğer gelir de her yıl yeniden (faturadan) girilir
  n.fatura = null;
  if (yasAcik()) n.norm.yas.gozden = 1;                 // taşınan yaş grubu ve sınıfa özel oran için bir kez not (app_ozel.js)
  if (indAcik() && ozelDolu(n.ucret.indSinif.oran)) n.ucret.indSinif.gozden = 1;
  n.mizan = n.mizan.map(MIZAN_BOS);
  n.dagilim = (n.dagilim || []).map(DAGILIM_BOS); P.nakitBaslangic = null;    // nakit: dağılım ve 1 Eylül nakit her yıl yeniden girilir
  if (S0.basit) { const b = basitFromDetail(n); b.dagYen = S0.basit.dagYen.slice(); b.dagYeni = S0.basit.dagYeni.slice(); n.basit = b; n.ui = clone(S0.ui); }
  if (n.ui) { delete n.ui.mizanProgram; delete n.ui.mizanYerine; delete n.ui.mizanTemiz; delete n.ui.kuralGeri; delete n.ui.ikEzilen; }      // kuralGeri: “uygulandı – Geri al” satırı önceki yılın kararıdır (V.1.2)
  n.ui = n.ui || {}; delete n.ui.devirDayanaksiz; const dy = dayanaksizDevir(n, R0); if (dy.length) n.ui.devirDayanaksiz = dy;
  n.ui.mizanKip = 'program';      // tablo boş, fatura verisi yok: ilk yüklemede tabloya yazılmışsa 'kendi' olur (faturaUygula)
  return n;
}
RENDER.yildevri = function () {
  const n = yearRollover(S, R), y1 = R.V.yil, y2 = n.meta.butceYili, engel = yilDevriEngeli(), dy = engel ? [] : (n.ui.devirDayanaksiz || []), dyi = new Set(dy.map((x) => x.i));
  $('#v-yildevri').innerHTML = `<div class="card"><h2>Yıl devri – ${y1}-${String(y1 + 1).slice(2)} → ${y2}-${String(y2 + 1).slice(2)}</h2>
${engel ? `<div class="msg e" id="devirEngel">⚠ Yıl devri şimdi yapılamaz: ${esc(engel)}</div>` : ''}${devirNotuHtml('devirNotuYil')}
<p class="sub">Yeni yılın başlangıç değerlerini bu yılın sonuçlarından hazırlar. Ücretler, personel ve oranlar taşınır; <b>gider tutarları taşınmaz</b>.</p><details class="ayr"><summary>Ayrıntılar</summary><ul><li><b>Yeni yıl dosyasını indir</b> düğmesi şu anki verileri değiştirmeden yeni yıl için bir yedek dosyası üretir; <b>Yedekten yükle</b> ile açarsınız.</li><li>Bu yıl uygulanan ücretler yeni yılın geçen yıl ilan fiyatı olur.</li><li>Yeni yılın giderleri için Okulist Analiz programından yeni program verisini yükleyin ya da mizanı yapıştırın.</li><li>Resmî asgari ücret / vergi değerlerini sonra güncelleyin.</li><li>Boş şablon dosyanızı değiştirmeyin.</li></ul></details>
<div class="row noprint"><button class="btn pri" data-act="roll-download">Yeni yıl dosyasını indir (JSON)</button><button class="btn warn" data-act="roll-apply">Bu tarayıcıda yeni yıla geç</button></div>
<h3>Geçen yıl ilan edilen ücretler (yeni yılın 3.1 tablosu = bu yılın uygulanan ücretleri)</h3>
${dy.length ? `<div class="msg e" id="devirDayanaksiz"><b>Dayanağı olmayan ${dy.length} sınıfın tutarı taşınacak, gözden geçirin:</b> ${dy.map((x) => esc(S.ogr[x.i].ad)).join(', ')}. Bu yıl öğrencisi olmadığı için öbür sayfalarda ücreti “—” görünür; aşağıdaki tutar ilan edilmiş bir ücret değil, hesaptan gelen rakamdır. Devirden sonra Fiyatlar sayfasında düzeltebilirsiniz.</div>` : ''}
<div class="tw"><table><thead><tr><th>Sınıf</th><th>Eğitim</th><th>Etüt</th><th>Takviye ders</th><th>Yemek</th><th>Kitap-kırtasiye</th></tr></thead><tbody>${n.ucret.ilan.map((r, i) => `<tr${dyi.has(i) ? ' data-dayanaksiz="1"' : ''}><td class="l${dyi.has(i) ? ' amber' : ''}">${esc(S.ogr[i].ad)}${dyi.has(i) ? ' <small>⚠ dayanağı yok, gözden geçirin</small>' : ''}</td>${r.map((v) => td(F(v, 'z'))).join('')}</tr>`).join('')}</tbody></table></div>
<h3>Bu sınıfa geçecek mevcut öğrenci (öneri = bir alt sınıfın toplam öğrencisi; zayiatı kendiniz düşün)</h3>
<div class="tw"><table><thead><tr><th>Sınıf</th><th>Öneri (kişi)</th></tr></thead><tbody>${n.ogr.map((o, i) => `<tr><td class="l">${esc(o.ad)}</td>${i === 0 ? '<td class="c o" data-ilk="1">– <small>(alt sınıfı yok; yalnız yeni kayıt)</small></td>' : td(F(o.mevcut, 'int'))}</tr>`).join('')}</tbody></table></div>
<h3>Varsayımlar</h3>
<div class="tw"><table><thead><tr><th>Parametre</th><th>Bu yıl</th><th>Yeni yıl önerisi</th></tr></thead><tbody>
<tr><td>Bütçe yılı</td>${td(y1, 'n')}${td(y2, 'n')}</tr><tr><td>Asgari ücret net – Ocak (şu an geçerli: ${y1 - 1} / ${y2 - 1})</td>${td(F(S.params.asgOcak0, 'd2'))}${td(F(n.params.asgOcak0, 'd2'))}</tr><tr><td>Asgari ücret net – Ocak (${y1} / ${y2})</td>${td(F(S.params.asgOcak1, 'd2'))}${td(F(n.params.asgOcak1, 'd2'))}</tr><tr><td>Asgari ücret net – Ocak (${y1 + 1} / ${y2 + 1})</td>${td(F(S.params.asgOcak2, 'd2'))}${td(F(n.params.asgOcak2, 'd2') + ' (tahmin; güncelleyin)')}</tr><tr><td>Mevcut ek ders saat ücreti</td>${td(F(S.params.ekUcret, 'int'))}${td(F(n.params.ekUcret, 'int'))}</tr><tr><td>Mevcut takviye ders saat ücreti (boşsa ek ders ücreti)</td>${td(E.blank(S.params.takUcret) ? '(boş)' : F(S.params.takUcret, 'int'))}${td(E.blank(n.params.takUcret) ? '(boş)' : F(n.params.takUcret, 'int'))}</tr></tbody></table></div>
<p class="sub">Yıl devrinde verilerin bir bölümü yeni yıla taşınır, bir bölümü temizlenir. Bu yılın öğrenci sayısı ya da hesaplanan ücreti yoksa devir yapılmaz.</p><details class="ayr"><summary>Ayrıntılar</summary><ul><li><b>Taşınır – personel listesi:</b> mevcut net maaş (ücretlide saat ücreti), <b>Aralık ${y1} maaşına</b> – yeni yılın ilk zammından önceki maaşa – eşitlenir; Ocak ${y1 + 1} zammı yeni yılda bir kez uygulanır. Elle yazılmış ${y1 + 1} net maaşı yeni yılın “net maaş (elle)” alanına geçer; ${y1} için elle yazılan silinir.</li><li><b>Taşınır – ücretler:</b> bu yıl uygulanan ücretler yeni yılın “geçen yıl ilan edilen ücretleri” olur.</li><li><b>Taşınır – asgari ücret ve ek ders ücreti:</b> bir yıl kaydırılır. ${y1 + 1} enflasyon tahmini girilmişse yeni çalışmanın ilk enflasyon kutusuna geçer.</li><li><b>Taşınır – diğerleri:</b> kayıt dönemi tarihleri (bir yıl ileri), oranlar, norm kadro ve ders planı, gider kalemlerinin adı, dağıtım anahtarı ve değişken payı.</li><li><b>Temizlenir</b> (her yıl yeniden girilir ya da Okulist Analiz verisinden gelir): işletme giderlerinin bütün tutar sütunları (geçen yıl tam dönem, Eylül–Kasım, Ağustos), kaleme özel enflasyon ve karar, yapıştırma (mizan) alanı.</li><li><b>Temizlenir:</b> Diğer Giderler tutarları; Diğer Gelirler’in adet / fiyat / son gerçekleşen değerleri (satır adları kalır); fatura bilgisi; Aylık Dağılım tablosu; 1 Eylül nakit mevcudu (diğer nakit parametreleri kalır).</li><li><b>Temizlenir:</b> ücret kararları ve öğrenci sayıları (yenileme, yeni kayıt, indirimler). “Bu sınıfa geçecek mevcut öğrenci” bir alt sınıfın toplamından önerilir.</li></ul></details></div>`;
};

// ---------------------------------------------------------------- eylemler
function download(name, text, type) {
  const b = new Blob([text], { type: type || 'application/json' }), a = document.createElement('a');
  a.href = URL.createObjectURL(b); a.download = name; document.body.appendChild(a); a.click(); setTimeout(() => { URL.revokeObjectURL(a.href); a.remove(); }, 500);
}
function stamp() { const d = new Date(); return d.toISOString().slice(0, 10); }
const fiyatEksikCsv = (son) => { if (son) return veliEksikMi() ? [[VELI_KESIN_DEGIL], []] : []; const l = [], e = R.fiyatEksik; if (e.length) l.push(['Hesaplanamayan ücretler “—” yazıldı. Boş kutu: ' + e.join(', ')]); if (R.fiyatNot.length) l.push(['Boş kutu var; ücretler parantezdeki kabulle hesaplandı: ' + R.fiyatNot.join(', ')]); return l.length ? l.concat([[]]) : l; };
function csv(rows) { return '\ufeff' + rows.map((r) => r.map((c) => { c = Number.isNaN(c) ? '—' : c === null || c === undefined ? '' : String(c); return /[;"\n]/.test(c) ? '"' + c.replace(/"/g, '""') + '"' : c; }).join(';')).join('\r\n'); }
function loadObj(obj) {
  if (!obj || typeof obj !== 'object' || !obj.params || !obj.ogr || !obj.personel) throw new Error('Bu dosya bir Kayıt Ücreti Planlama yedeği gibi görünmüyor.');
  // Yedek önce GEÇİCİ bir durumda açılır, onarılır ve hesaplanır; ancak hatasız hesaplanırsa çalışmanın yerine geçer. Bozuk dosya
  // açık çalışmayı ve tarayıcı kaydını bozmaz (yarım yüklenen dosya uygulamayı kilitliyordu).
  let yeni;
  try {
    yeni = kayittanYukle(clone(obj));
    const r = E.compute(yeni);
    if (!r || !r.ozet || !Array.isArray(r.motor)) throw new Error('hesap sonucu eksik');
  } catch (x) {
    throw new Error('Dosyanın içeriği bozuk ya da eksik; yüklenmedi, açık çalışmanız olduğu gibi duruyor. Başka bir yedek dosyası deneyin.');
  }
  S = yeni; GST_GERI = null; NORM_GERI = null; PERS_GERI = null; PERS_SEC.clear(); buildAll(); touch(); go('baslangic');      // başka çalışma açılınca göstergenin “Geri al”ı geçersiz
}
// Yıl devri yapılabilir mi? Bu yılın öğrencisi ya da hesaplanan ücreti yoksa devir, yeni yılın “geçen yıl ücretleri”ni ve mevcut
// öğrencilerini sıfır yazar (ikinci kez basılan devir bütün ücretleri siliyordu): devir yapılmaz, nedeni söylenir.
function yilDevriEngeli() {
  if (!(E.N(R.ogrToplam) > 0)) return 'Bu bütçe yılında öğrenci sayısı girilmemiş (toplam 0). Yıl devri, yeni yılın başlangıcını bu yılın öğrenci sayılarından ve uygulanan ücretlerinden hazırlar; önce Öğrenci ekranını doldurun.';
  if (R.fiyatEksikSon.length) return `Bu yılın ücretleri hesaplanamıyor: ${R.fiyatEksikSon.join(', ')} boş. Yıl devri bu ücretleri yeni yılın “geçen yıl ilan edilen ücretleri” yapar; önce Fiyatlar sayfasında doldurun.`;
  if (!R.motor.some((o) => E.N(o.R) > 0)) return 'Bu bütçe yılı için hesaplanmış eğitim ücreti yok (hepsi 0). Yıl devri bu ücretleri yeni yılın “geçen yıl ilan edilen ücretleri” yapar; önce bu yılın planını tamamlayın.';
  return null;
}
function yilEkle(t) {      // 'YYYY-AA-GG' → bir yıl sonrası; 29 Şubat, artık olmayan yılda 28 Şubat olur
  if (!t) return null;
  const m = String(t).match(/^(\d{4})-(\d{2})-(\d{2})(.*)$/); if (!m) return t;
  const y = Number(m[1]) + 1, artik = (y % 4 === 0 && y % 100 !== 0) || y % 400 === 0;
  return `${y}-${m[2]}-${m[2] === '02' && m[3] === '29' && !artik ? '28' : m[3]}${m[4]}`;
}
const gorevDisiCiz = () => { recalc(); persYenidenCiz(); touch(); };      // Personel tablosunun görev sütunları da yeniden kurulur
const ACT = {
  backup() { download(`Kayit_Ucreti_${R.V.yil}-${String(R.V.yil + 1).slice(2)}_${stamp()}.json`, JSON.stringify(S)); },
  restore() { const f = $('#file'); f.value = ''; f.click(); },
  'gorevdisi-ekle'() {
    const L = S.params.gorevDisi; L.push({ id: gorevDisiYeniKimlik(), ad: null, katsayi: null }); gorevDisiCiz();
    const k = $(`input[data-path="params.gorevDisi.${L.length - 1}.ad"]`); if (k) k.focus();
  },
  'gorevdisi-sil'(el) {
    const L = S.params.gorevDisi, i = L.findIndex((x) => x.id === el.dataset.id); if (i < 0) return;
    const g = L[i], ad = g.ad || (i + 1) + '. satır', ks = gorevSaatYazilan(g.id);
    if (ks.length) {
      if (!confirm(`“${ad}” görevinde ${ks.length} kişiye saat yazılmış (${ks.slice(0, 5).map((p) => p.ad || 'adsız satır').join(', ')}${ks.length > 5 ? ` ve ${ks.length - 5} kişi daha` : ''}).\n\nGörev silinirse bu kişilerdeki saatler de silinir. Silinsin mi?`)) return;
      ks.forEach((p) => { delete p.gorevSaat[g.id]; if (!Object.keys(p.gorevSaat).length) delete p.gorevSaat; });
    } else if (GOREV_DISI_ALAN.some((k) => !E.blank(g[k])) && !confirm(`“${ad}” görevi silinsin mi?`)) return;
    L.splice(i, 1);
    if (S.ui && S.ui.okunamadi) Object.keys(S.ui.okunamadi).forEach((k) => { if (/^params\.gorevDisi\./.test(k) || k.endsWith('.gorevSaat.' + g.id)) delete S.ui.okunamadi[k]; });      // satırlar kaydı
    gorevDisiCiz();
  },
  'gorevtoplu-sil'() {
    if (!confirm('Ders dışı görevlerde toplu yazılmış öğretmen ve saat değerleri silinsin mi? Hesaba girmedikleri için sonuç değişmez.')) return;
    S.params.gorevDisi.forEach((g) => { delete g.ogretmen; delete g.saat; }); gorevDisiCiz();
  },
  'fatura-yukle'() { const f = $('#file'); f.value = ''; f.click(); },
  'ogr-fatura'() {
    const n = E.N(S.fatura && S.fatura.satis && S.fatura.satis.ogrenci);
    if (!(n > 0) || !confirm(`Her sınıfın öğrenci sayıları toplam ${n} olacak biçimde aynı oranda değiştirilecek. Önce yedek almanız önerilir. Devam edilsin mi?`)) return;
    if (ogrOranla(n)) { S.ui.planAdi = 'Yıllık Bütçe'; buildAll(); touch(); go('ozet'); }
  },
  'plan-indir'() {
    if (gecersizUyar('Plan dosyası')) return;
    const p = planVerisi(S, R), h = planHatalari(p);
    if (h.length) { alert(`Plan dosyası hazırlanmadı – Okulist Analiz bu dosyayı kabul etmez:\n\n${h.slice(0, 8).map((x) => '• ' + x).join('\n')}${h.length > 8 ? `\n… ve ${h.length - 8} sorun daha` : ''}\n\nİşletme Giderleri ve Aylık Dağılım sayfalarında düzeltip yeniden deneyin.`); return; }
    download(`Plan_${String(p.okul || 'Okul').replace(/[^0-9A-Za-zÇĞİÖŞÜçğıöşü]+/g, '_')}_${p.donem}_${stamp()}.json`, JSON.stringify(p, null, 1)); },
  'ig-ayrinti'() { S.ui.igAyrinti = !S.ui.igAyrinti; buildAll(); touch(); go('ig'); },
  'depo-geri'() {        // ayrılan çalışma bu kurumundu: geri konur, ad farkına bir daha bakılmaz, sayfa yeniden açılır
    if (!DEPO_NOTU || !DEPO_NOTU.hedef) return;
    const x = okuDepo(DEPO_NOTU.hedef); if (!x) return;
    x.ui = x.ui || {}; x.ui.kurumOnay = kurumAdiAnahtar(DEPO_NOTU.kurum);
    DEPO_KAPALI = true; clearTimeout(SAVE_T);              // açık olan yeni (boş) çalışma geri konanın üzerine yazılmasın
    try { localStorage.setItem(STORE_KEY, JSON.stringify(x)); localStorage.removeItem(DEPO_NOTU.hedef); } catch (e) { return; }
    location.reload();
  },
  'tahmin-uygula'() { tahminFarklari().forEach(([k]) => { S.params[k] = DEFAULTS.params[k]; }); buildAll(); touch(); },
  'asgari-uygula'() { const k = asgariAlan(); if (k) S.params[k] = acikAsgari().net; buildAll(); touch(); },
  'dilim-uygula'() { dilimUygula(S, dilimEskiMi()); buildAll(); touch(); },
  'dilim-enflasyon'() { dilimUygula(S, false); buildAll(); touch(); },
  'dilim-kapat'() { S.params.dilimKurali = 'asgari'; buildAll(); touch(); },
  'devir-gozden'() { delete S.ui.devirDayanaksiz; buildAll(); touch(); },
  'birim-uygula'() { birimUygula(S); buildAll(); touch(); },
  'birim-kalsin'() { S.params.birimKurali = 'kalsin'; buildAll(); touch(); },
  'indirim-uygula'() { sinirUygula(S); kuralKaydet('indirim'); buildAll(); touch(); },
  'indirim-kalsin'() { S.params.indirimKurali = 'kalsin'; buildAll(); touch(); },
  'burs-uygula'() { bursUygula(S); kuralKaydet('burs'); buildAll(); touch(); },
  'ogrtaban-uygula'() { ogrTabanUygula(S); kuralKaydet('ogrtaban'); buildAll(); touch(); },
  'ogrtaban-kalsin'() { S.params.ogrTabanKurali = 'kalsin'; buildAll(); touch(); },
  'tahsil-uygula'() { tahsilUygula(S); kuralKaydet('tahsil'); buildAll(); touch(); },
  'ekders-uygula'() { ekDersUygula(S); kuralKaydet('ekders'); buildAll(); touch(); },
  'mahsup-uygula'() { mahsupUygula(S); kuralKaydet('mahsup'); buildAll(); touch(); },
  'mahsup-kalsin'() { S.params.ekDersMahsup = 'kalsin'; buildAll(); touch(); },
  'ekders-kalsin'() { S.params.ekDersKurali = 'kalsin'; buildAll(); touch(); },
  'ayrilis-uygula'() { ayrilisUygula(S); kuralKaydet('ayrilis'); buildAll(); touch(); },
  'ayrilis-kalsin'() { S.params.ayrilisKurali = 'kalsin'; buildAll(); touch(); },
  'tahsil-kalsin'() { S.params.tahsilKurali = 'kalsin'; buildAll(); touch(); },
  'veli-uygula'() { veliUygula(S); kuralKaydet('veli'); buildAll(); touch(); },
  'veli-kalsin'() { S.params.veliKurali = 'kalsin'; buildAll(); touch(); },
  'kural-geri'(el) { const id = el.dataset.kural; if (!KURAL_ALAN[id]) return; S.params[KURAL_ALAN[id][0]] = null; delete S.ui.kuralGeri[id]; buildAll(); touch(); },
  'kural-tamam'(el) { if (S.ui.kuralGeri) delete S.ui.kuralGeri[el.dataset.kural]; buildAll(); touch(); },
  'oran-duzelt'(el) { const x = (R.kucukOran || []).find((a) => a.path === el.dataset.yol); if (!x) return; sp(S, x.path, x.oneri); buildAll(); touch(); },
  'oncesi-uygula'() { oncesiUygula(S); buildAll(); touch(); },
  'oncesi-kalsin'() { S.params.nakitOncesi = 'kalsin'; buildAll(); touch(); },
  'nakit-cift-onay'() { S.ui.nakitCiftOnay = E.N(S.params.nakitBaslangic); touch(); },
  'odenek-kapat'() { S.ui = S.ui || {}; S.ui.odenekKapat = true; buildAll(); touch(); },
  'burs-kalsin'() { S.params.bursKurali = 'kalsin'; buildAll(); touch(); },
  'net-onay'(el) { const i = Number(el.dataset.i); if (S.personel[i] && R.pers[i]) { S.personel[i].netOnay = E.N(R.pers[i].R); touch(); } },
  'asgari-kapat'() { S.ui = S.ui || {}; S.ui.asgariKapat = true; buildAll(); touch(); },
  'tahmin-kapat'() { S.ui = S.ui || {}; S.ui.tahminKapat = true; buildAll(); touch(); },
  'ufe-uygula'() { const u = S.fatura && S.fatura.ufeTufe; if (!ufeTufeGecerli(u)) return; S.params.tefeTufe = Math.round(E.N(u.ortalama) * 100) / 10000; buildAll(); touch(); },
  'kat-26'() { ['260', '264'].forEach((k) => { if (ONERI26(k) > 0) S.params['alim' + k] = ONERI26(k); }); buildAll(); touch(); },
  'enf-oneri'() { const fg = S.fatura && S.fatura.gider; if (!fg || fg.kurumBuyume === null || fg.kurumBuyume === undefined) return; S.params.enflasyon = Math.round(E.N(fg.kurumBuyume) * 10000) / 10000; buildAll(); touch(); },
  sample() { if (confirm('Örnek okul verisi şu anki verilerinizin YERİNE yüklenecek; bu geri alınamaz. Önce “Yedek al” ile yedek almanız önerilir. Yine de yüklensin mi?')) { loadObj(clone(SAMPLE)); } },
  'depo-oku'() { DEPO_KAPALI = true; clearTimeout(SAVE_T); location.reload(); },
  'depo-yaz'() {
    if (!confirm('Öbür sekmede yapılan değişikliklerin yerine bu sekmedeki çalışma kaydedilecek. Emin misiniz?')) return;
    if (IK_KIP) IK_DEPO_SON = ikDepoHam(); else DEPO_SON = depoHam();
    ustNot('depoCakisma', ''); saveSoon();
  },
  'yapis-kapat'() { ustNot('yapisNot', ''); },
  reset() { if (depoBaskaSekme()) { depoUyari(); return; } if (confirm('Tüm girdiler silinip boş şablona dönülecek. Emin misiniz? (Önce Yedek al’ı kullanmanız önerilir.)')) { try { localStorage.removeItem(STORE_KEY); DEPO_SON = null; } catch (e) { /* yok */ } loadObj(clone(DEFAULTS)); } },
  print() { yazdir('print-cur'); },
  'print-lp'() { yazdir('print-lp'); },
  'print-oz'() { yazdir('print-oz'); },
  'print-pano'() { yazdir('print-pano'); },
  'csv-ozet'() { const t = R.ozet.tablo; download(`Ucret_Onerisi_${stamp()}.csv`, csv(fiyatEksikCsv().concat([['Sınıf', 'Öğrenci', 'Şube', 'Geçen yıl eğitim', 'MEB tavanı', 'Gerekli', 'Uygulanan eğitim', 'Artış', 'Durum', 'Etüt', 'Takviye', 'Yemek', 'Kitap-kırtasiye', 'Toplam paket', 'Paket artışı']].concat(t.map((r) => [r.sinif, r.ogr, r.sube, r.gecenYil, r.tavan, Math.round(r.gerekli), r.uygulanan, r.artis === '' ? '' : fix(r.artis, 4), r.durum, r.etut, r.takviye, r.yemek, r.kitap, r.paket, r.paketArtis === '' ? '' : fix(r.paketArtis, 4)])))), 'text/csv'); },
  'csv-veli'() { download(`Veli_Ucret_Listesi_${stamp()}.csv`, csv(fiyatEksikCsv(true).concat([['Sınıf', 'Eğitim', 'Etüt', 'Eğitim + Etüt', 'Yemek', 'Kitap-Kırtasiye', 'Takviye Ders', 'Toplam Paket (Takviye hariç)']].concat(R.ozet.tablo.map((r) => [r.sinif, r.uygulanan, r.etut, r.uygulanan + r.etut, r.yemek, r.kitap, r.takviye, r.paket]))
    // dönem fiyatları: boş satırdan sonra dönem başına eğitim + etüt ve paket
    .concat([[], ['Kayıt dönemlerine göre uygulanacak ücretler (erken kayıt indirimi: eğitim' + (veliIndirim('etut') ? ', etüt' : '') + (veliIndirim('yemek') ? ', yemek' : '') + '; kişiye bağlı indirimler hariç)'],
      ['Sınıf'].concat(...S.params.donem.map((d, i) => [`${i + 1}. dönem (${donemAralik(i)}; indirim %${(E.N(d.indirim) * 100).toLocaleString('tr-TR')}${indDegisir('d' + i) ? ', sınıfa göre değişir' : ''}) Eğitim + Etüt`, `${i + 1}. dönem Paket`]))])
    .concat(donemFiyatlari().map((r) => [r.sinif].concat(...r.donem.map((x) => [Math.round(x.egEt * 100) / 100, Math.round(x.paket * 100) / 100])))).concat(indCsv()))), 'text/csv'); },
  'dagilim-clear'() { if (confirm('Aylık Dağılım tablosundaki tüm satırlar silinecek.')) { S.dagilim = S.dagilim.map(DAGILIM_BOS); $$('[data-g="ad"]').forEach((el) => { el.value = ''; }); touch(); } },
  'csv-nakit'() { if (gecersizUyar('Nakit akışı dosyası')) return; const n = R.nakit; download(`Nakit_Akisi_${stamp()}.csv`, csv([['Kalem'].concat(n.aylar, ['Toplam'])].concat(nakitSatirlari().filter((x) => x[0] !== 'b').map(([k, lab]) => [lab].concat(n.satir[k].map((v) => Math.round(v)), [n.toplam[k] === null ? '' : Math.round(n.toplam[k])])))), 'text/csv'); },
  'mizan-geri': mizanGeri,
  'mizan-programa-don'() { mizanProgramaDon(); },
  'mizan-clear'() {
    // “Tabloyu temizle” → kendi mizanınız (fatura verisi varken). Programın tablosuna “Programın mizanına dön” ile dönülür.
    if (!confirm('Yapıştırma alanındaki tüm satırlar silinecek.' + (S.fatura ? ' Tablo bundan sonra sizin mizanınız sayılır: satır yazdığınız hesap kodlarında tutar mizanınızdan (programın değerinin yerine), öbür kodlarda faturadan gelir; program verisi yeniden yüklenince tabloya dokunulmaz. Programın tablosuna Mizan sayfasındaki “Programın mizanına dön” düğmesiyle dönebilirsiniz.' : ''))) return;
    S.ui = S.ui || {}; S.ui.mizanKip = S.fatura ? 'kendi' : 'program';
    S.mizan = S.mizan.map(MIZAN_BOS); $$('[data-g="mz"]').forEach((el) => { el.value = ''; }); touch(); },
  'roll-download'() { const eng = yilDevriEngeli(); if (eng) { alert('Yıl devri yapılamadı: ' + eng); return; } const n = yearRollover(S, R); download(`Kayit_Ucreti_${n.meta.butceYili}-${String(n.meta.butceYili + 1).slice(2)}_baslangic.json`, JSON.stringify(n)); },
  'roll-apply'() { const eng = yilDevriEngeli(); if (eng) { alert('Yıl devri yapılamadı: ' + eng); return; } if (confirm('Veriler yeni yıl başlangıç değerleriyle değiştirilecek. Önce bu yılın yedeğini indirmeniz önerilir. Devam edilsin mi?')) { const n = yearRollover(S, R); loadObj(n); } },
};
// ---------------------------------------------------------------- Norm Kadro paylaşım dosyası (salt okunur, tek başına HTML)
const TELIF = "Tüm hakları Dijital Eğitim'e aittir.";
// paylaşım dosyasında da Eğitim Birimi ortak saatlerinden farklı hücreler listelenir
function ortakFarkShare() {
  const l = ortakFarklar().map(ortakFarkYaz);
  return l.length ? `<div class="card" style="background:#fff4c2;border:1px solid #e0b400"><b>⚠ Eğitim Birimi ortak saatlerinden farklı bir uygulama yapıldı; Eğitim Birimi ile görüşülmesi gerekir.</b><ul>${l.map((x) => `<li>${x}</li>`).join('')}</ul></div>` : '';
}
function normShareHtml(withCost) {
  const PLB = PLAN_LIB_DATA, NCRS = PLB.courses.length, n = R.norm, pl = R.plan, e = esc;
  const z = (x) => (E.N(x) === 0 ? '–' : NF0.format(E.N(x)));
  const d1 = (x) => (E.N(x) === 0 ? '' : fmt(x, 'd1')), d2 = (x) => (E.N(x) === 0 ? '' : fmt(x, 'd2'));
  const okul = S.meta.okul || 'Okul', yil = E.N(S.meta.butceYili), donem = yil + '-' + String(yil + 1).slice(-2);
  const now = new Date(), pad2 = (x) => String(x).padStart(2, '0');
  const tarih = `${pad2(now.getDate())}.${pad2(now.getMonth() + 1)}.${now.getFullYear()} ${pad2(now.getHours())}:${pad2(now.getMinutes())}`;
  const bad40 = (t) => Math.round(E.N(t) * 1e6) / 1e6 !== 40;
  const KOL = yasEtkinMi() ? dersKol() : S.ogr.map((_, j) => j), saatler = (s, i) => (KOL.length > 9 ? pl.yas.map((x) => x.saat[i]).concat(s.slice(1)) : s);
  const planRows = KOL.map((k) => [S.ogr[kolSinif(k)], kolSonuc(k), k]).map(([o, x, k]) => `<tr><td class="l b">${e(kolAd(k))}</td><td class="l">${e(o.kademe)}</td><td class="l">${e(x.ad)}</td><td class="${bad40(x.toplam) ? 'bad' : ''}">${NF0.format(x.toplam)}</td><td class="l ${String(x.durum).charAt(0) === '⚠' ? 'bad' : 'ok'}">${e(x.durum)}</td></tr>`).join('');
  const prog = S.norm.cizelge.map((c, i) => {
    const saat = n.cizelge[i].saat, plan = i < NCRS, ad = plan ? PLB.courses[i] : c.ders;
    if (!plan && E.blank(ad) && saat.every((x) => !x)) return '';
    const nv = S.norm.native, nr = n.cizelge[S.norm.cizelge.length];
    const natTr = (i === 6 && nv && nr && nr.M > 0) ? `<tr><td class="l">İngilizce – Native öğretmen</td><td class="l">${e(nv.okutan1 || '')}</td><td class="l">${e(nv.okutan2 || '')}</td><td class="l">${e(nv.okutan3 || '')}</td>${saatler(nr.saat, S.norm.cizelge.length).map((x) => `<td>${z(x)}</td>`).join('')}<td class="r">${NF0.format(nr.M)}</td></tr>` : '';
    return `<tr><td class="l">${e(natTr ? 'İngilizce – Türk öğretmen' : (ad || ''))}</td>${[1, 2, 3].map((k) => `<td class="l">${e(ekKutusu(c, i, k) ? EK_YAZI : c['okutan' + k] || '')}</td>`).join('')}${saatler(saat, i).map((x) => `<td>${z(x)}</td>`).join('')}<td class="r">${NF0.format(n.cizelge[i].M)}</td></tr>` + natTr;
  }).join('');
  const gor = S.norm.gorevler.map((g, i) => {
    if (E.blank(g.ad)) return '';
    const r = n.rows[i], dur = r.L;
    const cost = withCost ? `<td class="r">${z(r.W)}</td><td class="l">${e(r.X)}</td><td class="r">${z(r.P)}</td>` : '';
    return `<tr><td class="l">${e(g.ad)}</td><td class="l">${e(g.grup || '')}</td><td class="l">${e(g.yontem || '')}</td><td>${fmt(g.olcut, 'num')}</td><td>${d1(r.G)}</td><td class="b">${d2(r.H)}</td><td>${z(r.I)}</td><td>${d1(r.J)}</td><td>${E.N(r.K) === 0 ? '' : fmt(r.K, 'd2')}</td><td class="${dur === 'EKSİK' ? 'bad' : (dur === 'FAZLA' ? 'warn' : '')}">${e(dur)}</td><td>${z(r.M)}</td><td>${z(r.N)}</td>${cost}</tr>`;
  }).join('');
  const costH = withCost ? '<th>Uygulanan birim maliyet</th><th>Birim maliyet kaynağı</th><th>Açık maliyeti (TL)</th>' : '';
  const costT = withCost ? `<td></td><td></td><td class="r">${NF0.format(n.top.P)}</td>` : '';
  const cls = KOL.map((j) => `<th>${e(kolAd(j))}</th>`).join('');
  return `<!DOCTYPE html><html lang="tr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>Norm Kadro – ${e(okul)} ${donem}</title>
<style>
*{box-sizing:border-box}body{font-family:"Segoe UI",system-ui,-apple-system,Roboto,Arial,sans-serif;font-size:13px;color:#1b2a3a;background:#f4f6f9;margin:0;padding:18px}
h1{font-size:20px;color:#1F4E79;margin:0 0 2px}h2{font-size:15px;color:#1F4E79;margin:0 0 8px}.meta{color:#5d6b7a;font-size:12px;margin-bottom:14px}
.card{background:#fff;border:1px solid #d5dbe3;border-radius:8px;padding:14px 16px;margin-bottom:14px}.tw{overflow-x:auto}
table{border-collapse:collapse;width:100%;font-size:12px}th{background:#1F4E79;color:#fff;font-weight:600;padding:6px 7px;border:1px solid #17405f;text-align:center;vertical-align:middle}
td{padding:4px 7px;border:1px solid #d5dbe3;text-align:center;white-space:nowrap}td.l{text-align:left;white-space:normal}td.r{text-align:right}td.b{font-weight:700}
tr.tot td{background:#EAF1F8;font-weight:700}tr.g th{background:#2f5f8a;font-weight:400}
td.bad{background:#FFC7CE;color:#9C0006;font-weight:700}td.warn{background:#FFEB9C;color:#7F6000;font-weight:700}td.ok{color:#006100}
.note{color:#5d6b7a;font-size:11.5px;margin:8px 0 0}.foot{color:#5d6b7a;font-size:11px;margin-top:6px}
tr{break-inside:avoid}h2{break-after:avoid}thead{display:table-header-group}
@media print{body{background:#fff;padding:0}.card{border:none;padding:0;margin-bottom:10px}@page{size:A4 landscape;margin:10mm}table{font-size:10px}td,th{padding:3px 5px}}
</style></head><body>
<h1>Norm Kadro · ${e(okul)} · ${donem}</h1>
<div class="meta">Salt okunur paylaşım dosyası · Oluşturma: ${tarih} · Kayıt Ücreti Planlama uygulamasından üretilmiştir${withCost ? '' : ' · Ücret, maaş ve bütçe bilgisi içermez'}</div>
<div class="card"><h2>1. Ders planı (her sınıfta haftalık toplam 40 saat)</h2>
<div class="tw"><table><thead><tr><th>Sınıf</th><th>Kademe</th><th>Seçilen plan</th><th>Alt toplam</th><th>Durum</th></tr></thead><tbody>${planRows}</tbody></table></div></div>
${ortakFarkShare()}<div class="card"><h2>2. Etkin haftalık program ve okutan atamaları (şube başına haftalık ders saati)</h2>
<div class="tw"><table><thead><tr><th>Ders</th><th>Okutan (Anaokulu)</th><th>Okutan (İlkokul 1–4)</th><th>Okutan (Ortaokul 5–8)</th>${cls}<th>Haftalık toplam (tüm şubeler)</th></tr>
<tr class="g"><th colspan="4">Şube sayısı</th>${KOL.map((k) => `<th>${NF0.format(yasNo(k) >= 0 ? pl.yas[yasNo(k)].sube : R.og[k].sube)}</th>`).join('')}<th></th></tr></thead>
<tbody>${prog}<tr class="tot"><td class="l" colspan="4">ALT TOPLAM (şube başı haftalık ders saati)</td>${KOL.map((k) => kolSonuc(k)).map((x) => `<td class="${bad40(x.toplam) ? 'bad' : ''}">${NF0.format(x.toplam)}</td>`).join('')}<td class="r">${NF0.format(n.czToplamHaftalik)}</td></tr></tbody></table></div></div>
<div class="card"><h2>3. Norm kadro (görev bazında)</h2>
<div class="tw"><table><thead><tr><th>Görev / branş</th><th>Grup</th><th>Norm yöntemi</th><th>Ölçüt</th><th>Norm haftalık ders saati</th><th>NORM KİŞİ</th><th>Mevcut kişi</th><th>Mevcut haftalık ders saati</th><th>Fark (kişi)</th><th>Durum</th><th>Açık ders saati</th><th>Açık kişi</th>${costH}</tr></thead>
<tbody>${gor}<tr class="tot"><td class="l">TOPLAM</td><td></td><td></td><td></td><td>${fmt(n.top.G, 'd1')}</td><td>${fmt(n.top.H, 'd2')}</td><td>${NF0.format(n.top.I)}</td><td>${fmt(n.top.J, 'd1')}</td><td></td><td></td><td>${NF0.format(n.top.M)}</td><td>${NF0.format(n.top.N)}</td>${costT}</tr></tbody></table></div>
<p class="note">Norm yöntemi: <b>Ders saati</b> → norm kişi = göreve yazılan haftalık ders saati ÷ ölçüt (bir öğretmenin haftalık toplam ders saati). <b>Şube</b> → her ölçüt kadar şubeye 1 kişi. <b>Öğrenci</b> → her ölçüt kadar öğrenciye 1 kişi. <b>Sabit</b> → ölçüt kadar kişi. Fark = mevcut − norm; EKSİK = norm kadronun altında, FAZLA = üstünde.</p></div>
<div class="foot">Bu dosya yalnız görüntüleme içindir; değişiklik ana uygulamada yapılır ve dosya yeniden oluşturulur.</div>
</body></html>`;
}
function normShareSave(withCost) {
  if (withCost && gecersizUyar('Maliyetli norm kadro dosyası')) return;
  const ad = String(S.meta.okul || 'Okul').replace(/[^0-9A-Za-zÇĞİÖŞÜçğıöşü]+/g, '_').replace(/^_+|_+$/g, '') || 'Okul';
  download(`Norm_Kadro_${ad}_${E.N(S.meta.butceYili)}${withCost ? '_maliyetli' : ''}.html`, normShareHtml(withCost), 'text/html');
}
ACT['takviye-temizle'] = () => {               // 8. sınıf dışına yazılmış takviye adetleri (takviye yalnız 8. sınıfta)
  if (!confirm('Ortaokulun son sınıfı dışındaki sınıflara yazılmış takviye ders alan öğrenci adetleri silinsin mi? (Hesaba zaten katılmıyorlar.)')) return;
  const t = E.takviyeSinifi(S.ogr); S.ogr.forEach((r, i) => { if (i !== t) r.takviyeAlan = null; });
  touch(); buildAll();
};
ACT['gst-sifirla'] = () => { gstSifirla(); GST.hesaplanan = null; GST.ulasilamaz = false; gstCiz(); };   // gösterge ekranı: plana dön
ACT['gst-uygula'] = () => {                     // gösterge ekranı: plana uygula (onaylı, geri alınabilir)
  if (GST.ulasilamaz) { alert('Göstergede hesaplanamayan bir değer var (“ulaşılamaz”); önce değerleri düzeltin.'); return; }
  const h = gstUygulaHesap();
  if (!h) { alert('Gösterge plandakiyle aynı; plana uygulanacak değişiklik yok.'); return; }
  if (h.hata) { alert(h.hata); return; }
  if (!confirm(h.metin)) return;
  GST_GERI = { s: clone(S), ozet: h.ozet, asan: h.asan };
  S = h.s; buildAll(); touch();
};
ACT['gst-geri'] = () => {
  if (!GST_GERI || !confirm('Göstergeden uygulamadan önceki plana dönülsün mü? Uygulamadan sonra yaptığınız değişiklikler de geri alınır.')) return;
  S = GST_GERI.s; GST_GERI = null; buildAll(); touch();
};
[-0.15, -0.10, -0.05, 0, 0.05, 0.10].forEach((d) => { ACT['sen:' + d] = () => { S.params.senDelta = d; const el = $('[data-path="params.senDelta"]'); if (el) el.value = dispBlur(d, 'pct'); touch(); }; });
// Basit girişe geçmek ayrıntılı adetleri DEĞİŞTİRMEZ
// (önceden geçişte dönem ve indirim adetleri okul geneli oranlarla yeniden dağıtılıyordu). Basit ekranın toplamları ve yüzdeleri
// ayrıntıdan türetilir; sınıflara dağıtım ancak basit ekranda bir değer değiştirilince yapılır.
ACT['ogr-basit'] = () => {
  if (S.ui.ogrMod === 'basit') return;
  S.basit = basitFromDetail(S); S.ui.ogrMod = 'basit'; $('#v-ogrenci').innerHTML = viewOgr(); touch();
};
ACT['uc-onay'] = (el) => { const y = el.dataset.yol; S.ui.ucOnay = Object.assign({}, S.ui.ucOnay, { [y]: gp(S, y) }); touch(); };   // “Doğru”: değer değişmedikçe yeniden sorulmaz
ACT['ogr-ayrinti'] = () => { if (S.ui.ogrMod === 'ayrinti') return; S.ui.ogrMod = 'ayrinti'; $('#v-ogrenci').innerHTML = viewOgr(); touch(); };
const persDagit = (tum) => {
  if (tum && !confirm('Tüm öğretmenlerin ders saatleri (maaşa dahil + ek ders) ders planına göre yeniden dağıtılacak ve mevcut değerlerin üzerine yazılacak. Devam edilsin mi?')) return;
  const n = bransDagit(tum); $('#v-personel').innerHTML = viewPers(); fillAllGorev(); touch();
  const m = $('#persMsg'); if (m) m.textContent = n ? `✔ ${n} öğretmenin ders saati (maaşa dahil + ek ders) dolduruldu` : 'Doldurulacak satır bulunamadı (görevi ve adı girilmiş, ders planında saati olan öğretmen yok)';
};
ACT['pers-brans-bos'] = () => persDagit(false);
ACT['pers-brans-tum'] = () => persDagit(true);
// ---------------------------------------------------------------- “Personel tablosunu temizle” (V.1.1.7): bütün liste / seçilen satırlar / elle yazılanlar
// Seçim satır kimliğiyle bellekte durur (çalışmaya yazılmaz). Silinen satırın yeri boş kalır (satır numaraları kaymaz). Yalnız personel satırları,
// onların okunamayan hücre kayıtları ve (bütün listede) beyannameden bir kez ekleme kaydı değişir; öbür sayfalara dokunulmaz.
const PERS_SEC = new Set();
let PERS_GERI = null;
// Elle yazılan alanlar: boş bırakılınca program değeri kendisi bulur (sınıfın zam ayı, görevin dağıtımı …) ya da kişiye özel istisnadır.
// 'belge' alanları yalnız beyannameden gelen (mavi) kişide elle sayılır: boşalınca beyannamenin değeri geri gelir.
const PERS_ELLE = { hep: ['dagitim', 'pay.0', 'pay.1', 'pay.2', 'ozelEkDers', 'digerEk', 'zamAyiOverride', 'zamSayisiOverride', 'yeniNetOverride', 'sonrakiNetOverride', 'kira', 'kiraAy', 'kiraBrut', 'basAy', 'calismaOran', 'odenek', 'odenekTutar', 'odenekOran'],
  belge: ['mevcutNet', 'nobet'] };
// alanın onay penceresindeki adı (kademe yüzdeleri tek ad)
const persElleAd = (k) => ({ dagitim: 'maliyet dağıtımı', pay: 'kademe yüzdeleri', ozelEkDers: 'kişiye özel ek ders ücreti', digerEk: 'diğer aylık ek ödeme', zamAyiOverride: 'zam ayı (elle)',
  zamSayisiOverride: 'zam sayısı (elle)', yeniNetOverride: `${yilSay(0)} net maaş (elle)`, sonrakiNetOverride: `${yilSay(1)} net maaş (elle)`, kira: 'aylık kira', kiraAy: 'kira artış ayı', kiraBrut: 'kira brüte dahil mi',
  basAy: 'başladığı ay', calismaOran: 'çalışma oranı', odenek: 'hazırlık ödeneği', odenekTutar: 'hazırlık ödeneği tutarı', odenekOran: 'hazırlık ödeneği oranı',
  mevcutNet: 'beyannameden gelen kişide mevcut net maaş', nobet: 'beyannameden gelen kişide nöbet' })[k.split('.')[0]];
const persElleAdlar = (alan) => [...new Set(alan.map((a) => persElleAd(a[1])))].join(', ');
const persElleAlanlar = (p) => PERS_ELLE.hep.concat(p.belge ? PERS_ELLE.belge : []).filter((k) => !E.blank(gp(p, k)));
function persTemizlePlan(kip) {       // neyin gideceği: { satir: [sıra], alan: [[sıra, alan]], beyan: beyannameden gelen kişi }
  const dolu = S.personel.map((p, i) => i).filter((i) => !bosPersonelSatiri(S.personel[i]));
  if (kip === 'elle') { const alan = []; dolu.forEach((i) => persElleAlanlar(S.personel[i]).forEach((k) => alan.push([i, k]))); return { satir: [...new Set(alan.map((a) => a[0]))], alan, beyan: 0 }; }
  const satir = kip === 'hepsi' ? dolu : dolu.filter((i) => PERS_SEC.has(S.personel[i].id));
  return { satir, alan: [], beyan: satir.filter((i) => S.personel[i].belge && !E.blank(S.personel[i].ad)).length };
}
function persTemizle(kip) {
  const p = persTemizlePlan(kip); if (!p.satir.length) return false;
  const n = NF0.format(p.satir.length), GERI = '\n\nTemizledikten sonra “Geri al” ile önceki hâline dönebilirsiniz.';
  const soru = kip === 'elle'
    ? `${n} kişide elle yazılmış ${NF0.format(p.alan.length)} alan boşaltılacak.\n\nBoşalacaklar: ${persElleAdlar(p.alan)}.\n\nKalanlar: ad, görev, sınıf, tür, mevcut maaş, ders saatleri.${p.alan.some((a) => a[1] === 'mevcutNet' || a[1] === 'nobet') ? ' Beyannameden gelen kişide mevcut maaş ve nöbet beyannamedeki değere döner.' : ''}`
    : (kip === 'hepsi' ? `Personel tablosundaki ${n} satırın hepsi silinecek.` + (p.beyan ? ` Beyannameden gelen ${NF0.format(p.beyan)} kişi yeniden yüklenebilir: Okulist Analiz verisi yeniden yüklenince listeye gelir, elle yazdıklarınız gelmez.` : '')
      : `Seçtiğiniz ${n} satır silinecek.` + (p.beyan ? ` Beyannameden gelen ${NF0.format(p.beyan)} kişi, veri yeniden yüklense de listeye kendiliğinden eklenmez.` : ''));
  if (!confirm(soru + GERI)) return false;
  PERS_GERI = { s: clone(S), ozet: kip === 'elle' ? `${n} kişide elle yazılmış ${NF0.format(p.alan.length)} alan boşaltıldı.` : `${n} satır silindi.` };
  const ok = S.ui && S.ui.okunamadi, okSil = (bas) => { if (ok) Object.keys(ok).forEach((k) => { if (k.indexOf(bas) === 0) delete ok[k]; }); };
  if (kip === 'elle') p.alan.forEach(([i, k]) => { sp(S.personel[i], k, null); okSil(`personel.${i}.${k}`); });
  else {
    const ekl = ((S.ui && S.ui.belgeEklenen) || []).slice();
    p.satir.forEach((i) => {
      const b = S.personel[i].belge;
      if (kip === 'hepsi' && b) { const j = ekl.indexOf(b.ad); if (j >= 0) ekl.splice(j, 1); }
      S.personel[i] = Object.assign(clone(DEFAULTS.personel[0]), { id: persYeniId() }); okSil(`personel.${i}.`);
    });
    if (kip === 'hepsi' && S.ui && S.ui.belgeEklenen) S.ui.belgeEklenen = ekl;
  }
  PERS_SEC.clear(); PERS_FILTRE = {};
  S = normalize(S); buildAll(); touch(); go('personel');
  return true;
}
function persGeriHtml() {
  return PERS_GERI ? `<div class="msg i noprint" id="persGeriMsg"><b>Personel tablosu temizlendi.</b> ${esc(PERS_GERI.ozet)} <button class="btn sm" data-act="pers-geri">Geri al (önceki hâline dön)</button></div>` : '';
}
ACT['pers-geri'] = () => {
  if (!PERS_GERI || !confirm('Temizlemeden önceki çalışmaya dönülsün mü? Temizledikten sonra yaptığınız değişiklikler de geri alınır.')) return;
  S = PERS_GERI.s; PERS_GERI = null; buildAll(); touch(); go('personel');
};
ACT['pers-temizle'] = () => {        // neyin silineceğini sorar (üç seçenek); seçimden sonra sayılı onay (persTemizle)
  const eski = document.getElementById('persPerde'); if (eski) eski.remove();
  const say = { hepsi: persTemizlePlan('hepsi'), secili: persTemizlePlan('secili'), elle: persTemizlePlan('elle') };
  const sat = (kip, ad, alt) => `<div><button class="btn${kip === 'hepsi' ? ' warn' : ''}" data-ptem="${kip}"${say[kip].satir.length ? '' : ' disabled'}>${ad}</button><p class="sub" style="margin:4px 0 0">${alt}</p></div>`;
  const d = document.createElement('div'); d.id = 'persPerde'; d.className = 'noprint';
  d.setAttribute('style', 'position:fixed;inset:0;background:rgba(15,25,35,.6);z-index:9999;display:flex;align-items:center;justify-content:center');
  d.innerHTML = `<div class="card" role="dialog" aria-modal="true" aria-labelledby="persPerdeB" style="max-width:560px;width:92%;max-height:90vh;overflow:auto"><h2 id="persPerdeB">Neyi temizleyelim?</h2>
<div style="display:flex;flex-direction:column;gap:14px;margin:10px 0 16px">
${sat('hepsi', 'Bütün personel listesi', say.hepsi.satir.length ? `${NF0.format(say.hepsi.satir.length)} satır silinir, tablo boş kalır.` : 'Tablo zaten boş.')}
${sat('secili', 'Yalnız seçtiğim satırlar', say.secili.satir.length ? `Seçili ${NF0.format(say.secili.satir.length)} satır silinir.` : 'Seçili satır yok. Satır numarasının yanındaki kutucuklarla seçin.')}
${sat('elle', 'Yalnız elle yazdıklarım', say.elle.satir.length ? `${NF0.format(say.elle.satir.length)} kişide ${NF0.format(say.elle.alan.length)} alan boşalır: ${esc(persElleAdlar(say.elle.alan))}.` : 'Elle yazılmış alan yok.')}
</div><div class="row"><button class="btn" data-ptem="">Vazgeç</button></div></div>`;
  const kapat = () => { d.remove(); const b = $('[data-act="pers-temizle"]'); if (b) b.focus(); };
  d.addEventListener('click', (e) => { const b = e.target.closest('[data-ptem]'); if (!b) return; const kip = b.dataset.ptem; if (!kip) { kapat(); return; } if (persTemizle(kip)) d.remove(); });
  d.addEventListener('keydown', (e) => { if (e.key === 'Escape') kapat(); });
  document.body.appendChild(d); d.querySelector('[data-ptem=""]').focus();
};
document.addEventListener('change', (e) => { const el = e.target; if (el && el.classList && el.classList.contains('persSec')) { if (el.checked) PERS_SEC.add(el.dataset.pid); else PERS_SEC.delete(el.dataset.pid); } });
ACT['pers-10'] = () => { persBuyut(10); persYenidenCiz(); touch(); };
ACT['print-yon'] = () => yazdir('print-yon');
ACT['share-norm'] = () => normShareSave(false);
ACT['share-norm-cost'] = () => normShareSave(true);

document.addEventListener('click', (e) => {
  const a = e.target.closest('[data-act]'); if (a) { e.preventDefault(); if (ACT[a.dataset.act]) ACT[a.dataset.act](a); return; }
  const g = e.target.closest('[data-go]'); if (g) { e.preventDefault(); go(g.dataset.go); }
});

// ---------------------------------------------------------------- gezinme ve başlatma
const NAV = [['g', 'Ana akış'], ['baslangic', 'Başlangıç / Fatura', '🏁'], ['varsayim', '1 · Varsayımlar', '⚙️'], ['ogrenci', '2 · Öğrenci', '🎓'], ['norm', '3 · Norm Kadro', '📋'], ['personel', '4 · Personel', '👥'], ['ig', '5 · İşletme Giderleri', '🏢'], ['fiyat', '6 · Fiyatlar', '💰'], ['sonuc', 'Özet · Kâr / Zarar', '🧾'], ['g', 'Çıktılar'], ['pano', 'Pano', '📊'], ['yonetim', 'Yönetim Özeti', '📄'], ['veli', 'Veli Ücret Listesi', '🖨️'], ['nakit', 'Nakit Akışı', '💵'], ['g', 'Ayrıntılar'], ['ucret', 'Fiyat Politikası (ayrıntı)', '🧷'], ['ozet', 'Sonuç (ayrıntı)', '🗒️'], ['bordro', 'Bordro', '🧮'], ['senaryo', 'Senaryolar', '🔀'], ['mizan', 'Mizan', '📥'], ['dagilim', 'Aylık Dağılım', '📆'], ['yildevri', 'Yıl Devri', '🔄'], ['g', 'Yardım'], ['yardim', 'Yardım', '❓']];
const TITLES = { fiyat: 'Fiyatlar', sonuc: 'Özet – kâr / zarar', baslangic: 'Başlangıç', pano: 'Yönetim panosu', ozet: 'Sonuç (ayrıntı)', varsayim: 'Varsayımlar', ogrenci: 'Öğrenci ve şube planı', personel: 'Personel', norm: 'Norm kadro', ig: 'İşletme giderleri', mizan: 'Mizan', ucret: 'Fiyat politikası ve ücretler', bordro: 'Bordro', veli: 'Veli ücret listesi', yildevri: 'Yıl devri', yardim: 'Yardım', senaryo: 'Senaryolar', yonetim: 'Yönetim özeti', dagilim: 'Aylık dağılım', nakit: 'Aylık nakit akışı' };
function go(id) {
  CUR = id;
  $$('.view').forEach((v) => v.classList.toggle('act', v.id === 'v-' + id));
  $$('#nav a').forEach((a) => a.classList.toggle('act', a.dataset.v === id));
  document.documentElement.dataset.ekran = id;                 // giriş ekranlarında üstteki Yazdır görünmez (style.css, V.1.1.7)
  if (id === 'personel' || id === 'norm') fillAllGorev();
  updateView(id); updateChrome();
  $('#vt').textContent = TITLES[id] || id;
  $('#views').scrollTop = 0;
  try { history.replaceState(null, '', '#' + id); } catch (e) { /* yok */ }
}
function buildAll() {
  $('#v-varsayim').innerHTML = viewVars();
  $('#v-ogrenci').innerHTML = viewOgr();
  $('#v-personel').innerHTML = viewPers();
  $('#v-norm').innerHTML = viewNorm();
  $('#v-ig').innerHTML = viewIg();
  $('#v-mizan').innerHTML = viewMizan();
  $('#v-dagilim').innerHTML = viewDagilim();
  $('#v-ucret').innerHTML = viewUcret();
  $('#v-bordro').innerHTML = viewBordro();
  $('#v-senaryo').innerHTML = viewSenaryo();
  $('#v-fiyat').innerHTML = viewFiyat();
  $('#v-sonuc').innerHTML = viewSonuc();
  fillAllGorev();
}
function init() {
  nkSablonAl();                                               // düzenleme dosyasının şablonu: sayfa çizilmeden önceki hâli (app_norm.js)
  const IKV = ikGomuluOku();                                  // İK için parolalı personel düzenleme dosyası mı (app_norm.js)
  if (IKV) IK_KIP = true;
  const NV = IKV ? null : nkGomuluOku();                      // müdür yardımcılarının norm kadro düzenleme dosyası mı
  const fv = IKV || (NV && !NV.hata) ? null : document.getElementById('fatura-verisi');      // Okulist Analiz programının ürettiği HTML: gömülü veri (her yeni veride bir kez uygulanır)
  let FV = null;
  if (fv) { try { FV = JSON.parse(fv.textContent); } catch (x) { FATURA_MSG = { hata: true, metin: 'Gömülü program verisi okunamadı: ' + esc(x.message) }; } }
  if (IKV) S = normalize(clone(DEFAULTS));                    // parola girilene kadar boş çalışma (kişi verisi yok; tarayıcıya kayıt yapılmaz)
  else if (NV && !NV.hata) nkDuzenlemeAc(NV);
  else {
  depoSec(FV);                                                // bu dosyanın kurumunun tarayıcı kaydı (başka kurumun çalışması açılmaz)
  S = loadState() || normalize(clone(DEFAULTS));
  if (NV && NV.hata) setTimeout(() => alert('Norm kadro düzenleme dosyası okunamadı: ' + NV.hata), 0);
  }
  if (FV) {
    try { if (!S.fatura || S.fatura.kimlik !== FV.kimlik) { FATURA_MSG = faturaUygula(FV); S = normalize(S); } }
    catch (x) { FATURA_MSG = { hata: true, metin: 'Gömülü program verisi okunamadı: ' + esc(x.message) }; }
  }
  $('#nav').innerHTML = `<div class="brand">Kayıt Ücreti Planlama<small id="ttl"></small></div>` + NAV.map((n) => (n[0] === 'g' ? `<div class="grp">${n[1]}</div>` : `<a href="#${n[0]}" data-v="${n[0]}"><span class="ic">${n[2]}</span>${n[1]}<span class="bd" style="display:none"></span></a>`)).join('') + `<div class="foot"><span id="savest">Henüz kaydedilmedi</span><br>Verileriniz yalnızca bu tarayıcıda saklanır.</div>`;
  $$('#nav a').forEach((a) => a.addEventListener('click', (e) => { e.preventDefault(); go(a.dataset.v); }));
  nkNavSadelestir();
  // yardım metnindeki yıl yer tutucuları çalışmanın bütçe yılıyla yazılır (açık yıl etiketleri)
  $('#v-yardim').innerHTML = HELP_HTML.replace(/\{([YD])([+-]\d)?\}/g, (m, t, k) => (t === 'Y' ? YIL(Number(k || 0)) : DONEM(Number(k || 0))));
  recalc(); buildAll();
  $('#file').addEventListener('change', (e) => {
    const f = e.target.files[0]; if (!f) return;
    const r = new FileReader();
    r.onload = () => {
      let o; try { o = JSON.parse(r.result); } catch (x) { alert('Dosya okunamadı: ' + x.message); return; }
      if (o && o.tur === FATURA_TUR) { try { faturaDosyasi(o); } catch (x) { alert('Program verisi yüklenemedi: ' + x.message); } return; }
      try { FATURA_MSG = null; loadObj(o); } catch (x) { alert('Yedek yüklenemedi: ' + x.message); }
    };
    r.readAsText(f);
  });
  const h = (location.hash || '').replace('#', '');
  go(NAV.some((n) => n[0] === h) ? h : 'baslangic');
  touch();
  if (IKV) ikKilitAc(IKV);
}
function oz_mizanEs() { return null; }
window.addEventListener('DOMContentLoaded', init);

// ---------------------------------------------------------------- Personel listesi filtresi.
// Başlığın altında bir satır: Ad soyad araması; Personel sınıfı, Görev / branş,
// Grup, Çalışma türü seçimi; “Kontrol ve uyarılar”da yalnız uyarısı olanlar. Filtre yalnız satırları gizler – hesap, toplam satırı ve veri
// değişmez; seçim çalışma dosyasına yazılmaz (PERS_FILTRE bellekte). Satırlar yalnız filtre değişince ya da ekran yeniden kurulunca
// süzülür: veri girerken satır gözden kaybolmaz.
let PERS_FILTRE = {};
const PF_SUTUN = { 'Ad soyad': 'ad', 'Personel sınıfı': 'sinif', 'Görev / branş': 'gorev', 'Grup': 'grup', 'Çalışma türü': 'tur', 'Kontrol ve uyarılar': 'uyari' };
const pfKucuk = (s) => String(s || '').toLocaleLowerCase('tr-TR');
function pfDeger(k, i) {
  const p = S.personel[i], o = (R.pers || [])[i] || {};
  if (k === 'grup') return o.grup || '';
  if (k === 'uyari') return o.uyari ? 'Uyarısı olanlar' : '';
  return p[k] || '';
}
function persFiltreUygula() {
  const tp = $('#tblpers'); if (!tp) return;
  let gor = 0, top = 0;
  $$('tbody tr[data-rc^="pers."]', tp).forEach((tr) => {
    const i = Number(tr.dataset.rc.split('.')[1]); top++;
    const uy = Object.keys(PERS_FILTRE).every((k) => {
      const f = PERS_FILTRE[k]; if (f === '' || f === undefined || f === null) return true;
      return k === 'ad' ? pfKucuk(S.personel[i].ad).indexOf(pfKucuk(f)) >= 0 : pfDeger(k, i) === f;
    });
    tr.style.display = uy ? '' : 'none'; if (uy) gor++;
  });
  const say = tp.querySelector('.pf-say'); if (say) say.textContent = gor === top ? '' : `${gor} / ${top}`;
  const tem = tp.querySelector('[data-pf-temizle]'); if (tem) tem.style.visibility = gor === top ? 'hidden' : 'visible';
}
// Personel satırının yeri (V.1.2): sıra S.personel'in kendi sırasıdır (kaydedilir). Satıra bağlı kayıtlar (elle net, belge verisi, uyarı kararı,
// okunamayan hücre) satırla taşınır; hesap sıraya bağlı değildir.
function persDiz(sira) {
  const yer = {}; sira.forEach((eski, yeni) => { yer[eski] = yeni; });
  S.personel = sira.map((i) => S.personel[i]);
  ['ucOnay', 'okunamadi'].forEach((k) => {
    const d = S.ui && S.ui[k]; if (!d) return; const n = {};
    Object.keys(d).forEach((p) => { const m = /^personel\.(\d+)\.(.+)$/.exec(p); n[m && yer[m[1]] !== undefined ? `personel.${yer[m[1]]}.${m[2]}` : p] = d[p]; });
    S.ui[k] = n;
  });
  if (yer[BORDRO_SEL] !== undefined) BORDRO_SEL = yer[BORDRO_SEL];
}
const persGorunen = () => $$('#tblpers tbody tr[data-rc^="pers."]').filter((tr) => tr.style.display !== 'none').map((tr) => Number(tr.dataset.rc.split('.')[1]));
function persYenile() { const t = $('#tblpers'), k = t && t.closest('.tw'), y = k ? k.scrollTop : 0, x = k ? k.scrollLeft : 0; buildAll(); touch(); go('personel'); persFiltreUygula(); const n = $('#tblpers'), m = n && n.closest('.tw'); if (m) { m.scrollTop = y; m.scrollLeft = x; } }
function persTasi(i, yon) {      // görünen bir üst / alt satırla yer değiştirir
  const g = persGorunen(), a = g.indexOf(i), j = g[a + yon]; if (a < 0 || j === undefined || bosPersonelSatiri(S.personel[i])) return;
  const s = S.personel.map((_, k) => k); s[i] = j; s[j] = i; persDiz(s); persYenile();
}
let PERS_SIRA = { k: '', yon: 1 };
function persSirala(k) {         // aynı başlığa ikinci tıklama ters çevirir; yalnız görünen dolu satırlar, kendi yerleri arasında dizilir
  PERS_SIRA = { k, yon: PERS_SIRA.k === k ? -PERS_SIRA.yon : 1 };
  const yer = persGorunen().filter((i) => !bosPersonelSatiri(S.personel[i])), d = (i) => (k === 'net' ? E.N((R.pers[i] || {}).R) : pfDeger(k, i));
  const bosMu = (x) => (k === 'net' ? !(x > 0) : x === '');
  const dizi = yer.slice().sort((a, b) => { const x = d(a), y = d(b), bx = bosMu(x), by = bosMu(y); if (bx || by) return bx - by || a - b; return PERS_SIRA.yon * (k === 'net' ? x - y : x.localeCompare(y, 'tr')) || a - b; });
  const s = S.personel.map((_, i) => i); yer.forEach((p, n) => { s[p] = dizi[n]; }); persDiz(s); persYenile();
}
const persSiraDugme = (k) => `<button type="button" class="pf-s" data-ps="${k}" title="Bu sütuna göre sırala; ikinci tıklama ters çevirir. Süzgeç açıkken yalnız görünen satırlar sıralanır.">${PERS_SIRA.k === k ? (PERS_SIRA.yon > 0 ? '▲' : '▼') : '⇅'}</button>`;
document.addEventListener('click', (e) => { const b = e.target && e.target.closest && e.target.closest('[data-ps],[data-pt]'); if (!b) return; if (b.dataset.ps) persSirala(b.dataset.ps); else persTasi(Number(b.dataset.i), Number(b.dataset.pt)); });
function persFiltreKur() {
  const tp = $('#tblpers'); if (!tp) return;
  const ths = [...tp.querySelectorAll('thead tr:first-child th')];
  let tr = tp.querySelector('thead tr.filtre'), yeni = false;
  if (!tr) {
    yeni = true; tr = document.createElement('tr'); tr.className = 'filtre noprint';
    tr.innerHTML = ths.map((th, c) => {
      const k = PF_SUTUN[th.textContent.trim()], cls = th.classList.contains('adv') ? ' class="adv"' : '';
      if (c === 0) return `<th${cls}><button type="button" class="pf-x" data-pf-temizle title="Filtreyi temizle">✕</button><div class="pf-say"></div></th>`;
      if (k === 'ad') return `<th${cls}><input class="pf" data-pf="ad" type="search" placeholder="Ara…" value="${esc(PERS_FILTRE.ad || '')}">${persSiraDugme('ad')}</th>`;
      if (th.textContent.trim() === 'MEVCUT NET MAAŞ') return `<th${cls}>${persSiraDugme('net')}</th>`;
      if (k) return `<th${cls}><select class="pf" data-pf="${k}"></select>${['sinif', 'gorev', 'grup'].includes(k) ? persSiraDugme(k) : ''}</th>`;
      return `<th${cls}></th>`;
    }).join('');
    tp.querySelector('thead').appendChild(tr);
  }
  // seçenekler her çizimde tazelenir (yeni görev / grup); seçili değer korunur
  $$('select.pf', tr).forEach((s) => {
    const k = s.dataset.pf, n = S.personel.length;
    const v = [...new Set(Array.from({ length: n }, (_, i) => (E.blank(S.personel[i].ad) ? '' : pfDeger(k, i))).filter((x) => x !== ''))]
      .sort((a, b) => a.localeCompare(b, 'tr'));
    const cur = PERS_FILTRE[k] || '';
    if (cur && v.indexOf(cur) < 0) v.push(cur);
    const html = `<option value="">(tümü)</option>` + v.map((x) => `<option${x === cur ? ' selected' : ''}>${esc(x)}</option>`).join('');
    if (s.dataset.h !== html) { s.innerHTML = html; s.dataset.h = html; s.value = cur; }
  });
  if (yeni) persFiltreUygula();
}
document.addEventListener('input', (e) => { const el = e.target; if (el && el.classList && el.classList.contains('pf') && el.tagName === 'INPUT') { PERS_FILTRE.ad = el.value; persFiltreUygula(); } });
document.addEventListener('change', (e) => { const el = e.target; if (el && el.classList && el.classList.contains('pf') && el.tagName === 'SELECT') { PERS_FILTRE[el.dataset.pf] = el.value; persFiltreUygula(); } });
document.addEventListener('click', (e) => {
  const b = e.target && e.target.closest && e.target.closest('[data-pf-temizle]'); if (!b) return;
  PERS_FILTRE = {}; const tp = $('#tblpers'); if (!tp) return;
  $$('.pf', tp).forEach((el) => { el.value = ''; }); persFiltreUygula();
});
