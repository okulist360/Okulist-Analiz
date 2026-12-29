// Ek ders gideri (V.1.2, 28.12.2026) – ekran: Norm Kadro “Atölye ve kulüpler”, Personel “Ders dışı görevler”, Sonuç, nakit, plan dosyası, kayıt. Veri hayalidir.
const { JSDOM, VirtualConsole } = require('jsdom');
const fs = require('fs'), path = require('path');
const html = fs.readFileSync(path.join(__dirname, '..', 'web', 'Kayit_Ucreti_Planlama.html'), 'utf8');
let fail = 0; const ok = (c, m) => { if (!c) { fail++; console.log('  ✗', m); } else console.log('  ✓', m); };
(async () => {
  const errors = [], vc = new VirtualConsole(); vc.on('jsdomError', (e) => errors.push('jsdomError: ' + (e.detail || e.message || e))); vc.on('error', (e) => errors.push('console.error: ' + e));
  const dom = new JSDOM(html, { runScripts: 'dangerously', pretendToBeVisual: true, url: 'http://localhost/', virtualConsole: vc });
  const w = dom.window, d = w.document; w.confirm = () => true; w.alert = (m) => errors.push('alert: ' + m); w.scrollTo = () => {};
  w.URL.createObjectURL = () => 'blob:x'; w.URL.revokeObjectURL = () => {};
  await new Promise((r) => setTimeout(r, 250));
  const ev = (c) => w.eval(c), J = (c) => JSON.parse(ev(`JSON.stringify(${c})`)), q = (s) => d.querySelector(s);
  const yaz = (p, v) => { const el = q(`[data-path="${p}"]`); el.value = v; el.dispatchEvent(new w.Event(el.tagName === 'SELECT' ? 'change' : 'input', { bubbles: true })); };
  const bas = (el) => el.dispatchEvent(new w.MouseEvent('click', { bubbles: true, cancelable: true }));
  ok(J('S.params.gorevDisi').length === 0 && ev('S.params.kulupGrup') === null && ev('S.params.atolyeKatsayi') === null && ev('S.params.atolyeOkutan') === 'ogretmen', 'yeni çalışma: Atölye öğretmeni, grup boş, liste boş');
  ev(`ACT.sample(); go('norm');`);
  const oz0 = J('R.ozet'), top0 = oz0.topGider;
  // ---- Norm Kadro
  const kart = q('#atolyeKart');
  ok(kart && q('select[data-path="params.atolyeOkutan"]').value === 'ogretmen' && q('input[data-path="params.kulupGrup"]').value === '' && kart.textContent.includes('ör. 10'), 'Norm Kadro’da kart: seçim, boş grup kutusu ve “ör. 10” ipucu');
  ok(q('input[data-path="params.atolyeKatsayi"]').placeholder === '2', 'katsayı kutusu boş, silik 2 görünür');
  ok(q('#atolyeHesap') === null && q('#kulupGruplar') === null, 'alanlar boşken ek hesap satırı yok');
  yaz('params.kulupGrup', '10');
  ok(ev('S.params.kulupGrup') === 10 && q('#kulupGruplar') && ev('R.ozet.topGider') !== top0, 'grup yazılınca gruplar görünür, norm ve gider değişir');
  yaz('params.kulupGrup', '');
  ok(JSON.stringify(J('R.ozet')) === JSON.stringify(oz0), 'grup silinince sonuç kuruşu kuruşuna geri gelir');
  yaz('params.atolyeKatsayi', '6');
  ok(q('input[data-path="params.atolyeKatsayi"]').classList.contains('bad') , '5’ten büyük katsayı kırmızı'); yaz('params.atolyeKatsayi', '');
  yaz('params.atolyeOkutan', 'ekders'); yaz('params.kulupGrup', '10');
  const at = ev('R.ekDers.atolye');
  ok(at > 0 && q('#atolyeHesap').textContent.includes(ev(`fmt(R.ekDers.atolye, 'int')`)), 'ek dersle seçilince haftalık saat ve yıllık tutar yazar');
  // ---- Ders dışı görevler
  ev(`go('personel')`);
  ok(q('#gorevDisiKart') && !q('#tblgorevdisi') && q('#gorevDisiKart').textContent.includes('ör. ELS çalışması 1, zümre çalışması 3'), 'Personel’de liste boş gelir, örnek yalnız açıklamada');
  bas(q('[data-act="gorevdisi-ekle"]')); yaz('params.gorevDisi.0.ad', 'ELS çalışması'); yaz('params.gorevDisi.0.katsayi', '1');
  bas(q('[data-act="gorevdisi-ekle"]')); yaz('params.gorevDisi.1.ad', 'Zümre çalışması'); yaz('params.gorevDisi.1.katsayi', '3'); const sadeGider = ev('R.ozet.topGider');
  const L = J('S.params.gorevDisi');
  ok(L.length === 2 && L[0].id !== L[1].id && L[1].katsayi === 3 && sadeGider === ev('R.ozet.topGider') && ev('R.ekDers.gorev') === 0, 'iki satır eklendi, kimlikleri ayrı; saat yazılmadan gider değişmez');
  ok(/Personel tablosunda, kişinin satırında/.test(q('#gorevBos').textContent) && /“ELS çalışması”, “Zümre çalışması”/.test(q('#gorevBos').textContent), 'saat yokken kart saatin nereye yazılacağını söyler');
  yaz(`personel.0.gorevSaat.${L[0].id}`, '2'); yaz(`personel.0.gorevSaat.${L[1].id}`, '1'); yaz(`personel.1.gorevSaat.${L[0].id}`, '1');
  ok(!q('#gorevBos') && ev('R.pers[0].gorevBirim') === 5 && ev('R.ekDers.gorev') > 0, 'saatler yazılınca yönlendirme kalkar, 2 × 1 + 1 × 3 = 5 birim');
  ok(q('#tblgorevdisi .tot').textContent.includes(ev(`fmt(R.ekDers.gorev, 'int')`)), 'kartta toplam tutar');
  yaz('params.gorevDisi.1.katsayi', ''); ok(J('R.eksik.uyari').some((x) => /Ders dışı görevler – 1 saat kaç ek ders ücreti: Zümre çalışması/.test(x.ad)), 'yarım satır eksik giriş uyarısında adıyla yazar'); yaz('params.gorevDisi.1.katsayi', '3');
  // ---- Sonuç
  ev(`go('ozet')`);
  const oz = q('#v-ozet').textContent;
  ok(oz.includes('bunun içinde: Ek ders: atölye / kulüp ve ders dışı görev') && oz.includes('– atölye / kulüp') && oz.includes('– ders dışı görev') && oz.includes(ev(`fmt(R.ekDers.toplam, 'int')`)), 'Sonuç (ayrıntı): ayrı satır ve iki alt tutar');
  ok(Math.abs(ev('R.ozet.personel - R.personelGider - R.ekDers.atolye')) < 0.01 && Math.abs(ev('R.ozet.personel + R.ozet.normAcik + R.ozet.isletme - R.ozet.topGider')) < 0.01 && ev('R.havuz.kontrol') === 0, 'personel toplamına bir kez girer, toplamlar tutar');
  ev(`go('sonuc')`); ok(q('#tblTahmini').textContent.includes('Ek ders: atölye / kulüp ve ders dışı görev (personel giderinin içinde)') && q('#v-sonuc').textContent.includes('personel (bordro + ek ders)'), 'Özet sayfasında da görünür');
  ev(`go('yonetim')`); ok(q('#v-yonetim').textContent.includes('Ek ders: atölye / kulüp ve ders dışı görev'), 'Yönetim Özeti’nde görünür');
  ev(`go('nakit')`); ok(q('#v-nakit').textContent.includes('Ek ders: atölye / kulüp') && ev('R.nakit.satir.ekDers[10] + R.nakit.satir.ekDers[11]') === 0, 'Nakit Akışı’nda ayrı satır; Temmuz ve Ağustos 0');
  ev(`go('ig')`); ok(q('#v-ig').textContent.includes('Ek ders (atölye / kulüp) dahildir'), 'İşletme Giderleri 740.01 satırında not');
  // ---- plan dosyası
  const pl = J('planVerisi(S, R)');
  ok(Math.abs(pl.personel.tutar - ev('R.ozet.personel')) < 0.01 && Math.abs(pl.personel.aylik.reduce((a, b) => a + b, 0) - pl.personel.tutar) < 0.2 && pl.personel.ekDers.gorev > 0, 'plan dosyası: personel tutarı ve ayları ek dersi içerir');
  // ---- kayıt gidiş-dönüş ve eski kayıt
  const S1 = J('S'), t1 = ev('R.ozet.topGider');
  ev(`S = normalize(kayittanYukle(${JSON.stringify(S1)})); buildAll(); touch();`);
  ok(JSON.stringify(J('S.params.gorevDisi')) === JSON.stringify(L) && ev('S.params.atolyeOkutan') === 'ekders' && ev('S.params.kulupGrup') === 10 && ev('R.ozet.topGider') === t1, 'kaydet → aç: alanlar ve sonuç korunur');
  const yd = J('yearRollover(S, R).params'); ok(JSON.stringify(yd.gorevDisi) === JSON.stringify(L) && yd.atolyeOkutan === 'ekders', 'yıl devrinde görev tanımları taşınır');
  // norm kadro dosyası
  const nd = J('normDisariVeri()'); ok(nd.atolyeOkutan === 'ekders' && nd.kulupGrup === 10 && !('gorevDisi' in nd) && !('atolyeKatsayi' in nd), 'norm kadro dosyası seçimi ve grubu taşır, ücretle ilgili alan taşımaz');
  ok(ev(`(() => { const s = normDosyaYaz(clone(S), normDosyaDenetle(${JSON.stringify({ ...nd, atolyeOkutan: undefined, kulupGrup: undefined })})); return s.params.atolyeOkutan === 'ekders' && s.params.kulupGrup === 10; })()`), 'alanı olmayan önceki dosya seçimi değiştirmez');
  // ---- satır silme
  ev(`go('personel')`); bas(q(`[data-act="gorevdisi-sil"][data-id="${L[0].id}"]`));
  ok(J('S.params.gorevDisi').length === 1 && ev('S.params.gorevDisi[0].ad') === 'Zümre çalışması' && ev('R.pers[0].gorevBirim') === 3 && ev('R.pers[1].gorevBirim') === 0, 'satır silinir, gider güncellenir');
  bas(q('[data-act="gorevdisi-ekle"]')); ok(new Set(J('S.params.gorevDisi').map((x) => x.id)).size === 2, 'silinen satırdan sonra eklenen satırın kimliği çakışmaz');
  ev('S.params.gorevDisi.slice().forEach((x) => { const b = document.querySelector(`[data-act="gorevdisi-sil"][data-id="${x.id}"]`); b.click(); })');
  // ---- kişi bazında görev saati
  const uy = []; let cevap = true; w.confirm = (m) => { uy.push(m); return cevap; };
  ok(q('#tblpers [data-path*="gorevSaat"]') === null, 'görev tanımı yokken Personel tablosunda görev sütunu yok');
  const once = ev('R.ozet.topGider');
  ev(`go('personel')`); bas(q('[data-act="gorevdisi-ekle"]')); yaz('params.gorevDisi.0.ad', 'ELS çalışması'); yaz('params.gorevDisi.0.katsayi', '1');
  const gid = ev('S.params.gorevDisi[0].id'), hucre = (i) => `personel.${i}.gorevSaat.${gid}`, bas0 = () => [...d.querySelectorAll('#tblpers thead tr:first-child th')].pop().textContent;
  ok(q(`[data-path="${hucre(0)}"]`).closest('td').className === 'inc' && !q('#tblpers').classList.contains('showadv') && /ELS çalışması \(haftalık saat; 1 saat = 1 ek ders ücreti\)/.test(bas0()), 'tanımlanınca sütun gelişmiş sütunlar işaretlenmeden görünür, başlığı görevin adı');
  ok(!q('#gorevDisiKart [data-path$=".ogretmen"]') && !q('#gorevDisiKart [data-path$=".saat"]'), 'kişi sayısı ve toplam saat hiçbir zaman yazılmaz');
  yaz(hucre(0), '2'); yaz(hucre(1), '1');
  const hc = [...q('#tblgorevdisi tbody tr').querySelectorAll('td.n.o')].map((x) => x.textContent);
  ok(hc[0] === '2' && hc[1] === '3' && hc[2] === ev(`fmt(R.ekDers.gorev, 'int')`) && Math.abs(ev('R.ozet.topGider') - (once + ev('R.ekDers.gorev'))) < 0.05, 'kartta 2 kişi, 3 saat ve yıllık tutar; gider bir kez artar');
  const n0 = ev('S.personel[1].mevcutNet'), u0 = ev('S.personel[1].tur'); ev(`S.personel[1].mevcutNet = null; S.personel[1].tur = 'Kadrolu'; touch()`);
  ok(/1 kişinin net maaşı boş; bu satırların görev gideri 0/.test(q('#gorevSorun').textContent), 'net maaşı boş kişi kartta söylenir');
  ev(`S.personel[1].mevcutNet = ${n0}; S.personel[1].tur = null; touch()`); ok(/1 kişinin çalışma türü boş/.test(q('#gorevSorun').textContent), 'çalışma türü boş kişi kartta söylenir');
  ev(`S.personel[1].tur = '${u0}'; touch()`); ok(!q('#gorevSorun'), 'doldurulunca uyarı kalkar');
  const adlar = J('S.personel.slice(0, 2).map((p) => p.ad)'); ev('S.personel[0].ad = null; S.personel[1].ad = null; touch()');
  ok(/2 satırın adı boş/.test(q('#gorevSorun').textContent) && !q('#gorevBos'), 'adı boş satırdaki saat söylenir; “saati yazılmamış” denmez');
  ev(`[0, 1].forEach((i) => { S.personel[i].ad = ${JSON.stringify(adlar)}[i]; }); touch()`);
  yaz('params.gorevDisi.0.ad', 'ELS'); yaz('params.gorevDisi.0.katsayi', '2');
  ok(/ELS \(haftalık saat; 1 saat = 2 ek/.test(bas0()) && ev(`S.personel[0].gorevSaat['${gid}']`) === 2 && ev('R.pers[0].gorevBirim') === 4, 'görev adı ve katsayısı değişince başlık ve hesap güncellenir, kişideki saat kalır');
  // İK personel dosyası: görev tanımı ve saatler gider; iki tarafta ayrı değişen saat çakışma olarak sorulur, İK'nın boşalttığı saat boşalır
  ok(ev(`IK_PARAM_KALIR.includes('gorevDisi')`), 'İK dosyası görev tanımlarını taşır');
  const ikf = (degis) => JSON.parse(ev(`(() => { const taban = ikTaban(S.personel), p = clone(S.personel); (${degis})(taban, p); const f = ikFark({ taban, personel: p }, {}); return JSON.stringify({ cak: f.cak, g: f.yeni.personel[0].gorevSaat || null }); })()`));
  const f1 = ikf(`(t, p) => { t[p[0].id].gorevSaat['${gid}'] = 5; p[0].gorevSaat['${gid}'] = 7; }`), f2 = ikf(`(t, p) => { delete p[0].gorevSaat; }`), f3 = ikf(`(t, p) => { delete p[0].gorevSaat; delete t[p[0].id].gorevSaat; }`);
  ok(f1.cak.length === 1 && f1.cak[0].ana === 2 && f1.cak[0].ik === 7 && f2.g === null && f3.g[gid] === 2, 'İK içeri alma: çakışma bildirilir, boşaltılan boşalır, saati hiç bilmeyen önceki dosya ana çalışmadakini silmez');
  const S2 = J('S'), t2 = ev('R.ozet.topGider'); ev(`S = normalize(kayittanYukle(${JSON.stringify(S2)})); buildAll(); touch(); go('personel');`);
  ok(JSON.stringify(J('S.personel[0].gorevSaat')) === JSON.stringify(S2.personel[0].gorevSaat) && ev('R.ozet.topGider') === t2, 'kaydet → aç: kişideki saatler ve sonuç korunur');
  ok(JSON.stringify(J('yearRollover(S, R).personel[0].gorevSaat')) === JSON.stringify(S2.personel[0].gorevSaat), 'yıl devrinde kişideki görev saati (ek ders saati gibi) taşınır');
  ev(`PERS_SEC.add(S.personel[1].id); persTemizle('secili')`); ok(ev('S.personel[1].gorevSaat') === undefined && ev('R.ekDers.gorevler[0].kisi') === 1 && ev('bosPersonelSatiri(S.personel[1])') === true, 'personel satırı silinince görev saati de gider');
  uy.length = 0; cevap = false; ev(`go('personel')`); bas(q(`[data-act="gorevdisi-sil"]`));
  ok(uy.length === 1 && /1 kişiye saat yazılmış/.test(uy[0]) && J('S.params.gorevDisi').length === 1 && ev(`S.personel[0].gorevSaat['${gid}']`) === 2, 'saati yazılmış görev silinirken uyarı; vazgeçince hiçbir şey değişmez');
  yaz(hucre(0), ''); ok(ev('R.ekDers.gorev') === 0 && ev('R.pers.every((p) => p.gorevMal === 0)') && !!q('#gorevBos'), 'son saat de silinince görev gideri 0 olur, yönlendirme karta döner'); yaz(hucre(0), '2');
  cevap = true; bas(q(`[data-act="gorevdisi-sil"]`)); ok(J('S.params.gorevDisi').length === 0 && ev('S.personel[0].gorevSaat') === undefined && !q('#tblpers [data-path*="gorevSaat"]'), 'onaylanınca görev, kişilerdeki saatler ve sütun gider');
  ev(`ACT['pers-geri']()`); ev(`S.params.gorevDisi = []; S.personel.forEach((p) => { delete p.gorevSaat; }); buildAll(); touch();`);
  ev(`go('norm')`); yaz('params.atolyeOkutan', 'ogretmen'); yaz('params.kulupGrup', '');
  ok(JSON.stringify(J('R.ozet')) === JSON.stringify(oz0), 'her şey boşalınca ilk sonuç kuruşu kuruşuna geri gelir');
  // önceki deneme dosyası: toplu yazılmış değer hesaba girmez, sessizce kaybolmaz
  const top_ = J('S'); top_.params.gorevDisi = [{ id: 'gd1', ad: 'ELS çalışması', katsayi: 1, ogretmen: 10, saat: 2 }, { id: 'gd2', ad: 'Zümre', katsayi: 3, ogretmen: null, saat: null }];
  ev(`S = normalize(kayittanYukle(${JSON.stringify(top_)})); buildAll(); touch(); go('personel');`);
  const tn = q('#gorevToplu') ? q('#gorevToplu').textContent : '';
  ok(/“ELS çalışması” görevinde toplu yazılmış 10 öğretmen × 2 saat hesaba girmiyor/.test(tn) && !/Zümre/.test(tn) && JSON.stringify(Object.assign(J('R.ozet'), { kontrol: 0 })) === JSON.stringify(Object.assign({}, oz0, { kontrol: 0 })), 'toplu değerli kayıt: sonuç değişmez, kart bildirir');
  const sk = J('normalize(kayittanYukle(clone(S))).params.gorevDisi'); ok(sk[0].ogretmen === 10 && sk[0].saat === 2 && !('ogretmen' in sk[1]), 'toplu değer yeniden kaydedilince de durur; boş olan yazılmaz');
  yaz('personel.0.gorevSaat.gd1', '1'); ok(!q('#gorevToplu') && ev('R.ekDers.gorevler[0].saat') === 1, 'saat kişiye yazılınca bilgi satırı kalkar');
  yaz('personel.0.gorevSaat.gd1', ''); ev(`S.params.gorevDisi = []; S = normalize(S); buildAll(); touch();`);
  // alanları hiç bilmeyen kayıt
  const eski = J('S'); ['atolyeOkutan', 'kulupGrup', 'atolyeKatsayi', 'gorevDisi'].forEach((k) => delete eski.params[k]);
  ev(`S = normalize(kayittanYukle(${JSON.stringify(eski)})); buildAll(); touch();`);
  ok(J('S.params.gorevDisi').length === 0 && ev('S.params.atolyeOkutan') === 'ogretmen' && ev('S.params.kulupGrup') === null && JSON.stringify(J('R.ozet')) === JSON.stringify(oz0), 'eski kayıt varsayılanla açılır, sonuç aynı');
  ok(!('ekDers' in J('planVerisi(S, R)').personel), 'ek ders yokken plan dosyası eskisiyle aynı');
  ok(errors.length === 0, 'hata yok: ' + errors.slice(0, 3).join(' | '));
  if (fail) { console.log('KALDI:', fail); process.exit(1); }
  console.log('EK DERS GİDERİ (EKRAN) TESTLERİ GEÇTİ'); process.exit(0);
})();
