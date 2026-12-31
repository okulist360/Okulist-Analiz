// Atölye / kulüp ekranı: okutan kutusunda ek ders seçimi, önceki kaydın kutulara çevrilmesi, mahsup notu ve kartı, Personel sütun sırası. Veriler HAYALİDİR.
const { JSDOM, VirtualConsole } = require('jsdom'), fs = require('fs'), path = require('path');
let fail = 0; const ok = (c, m) => { if (!c) { fail++; console.log('  ✗', m); } else console.log('  ✓', m); };
const hata = [], vc = new VirtualConsole(); vc.on('jsdomError', (e) => hata.push(String(e.detail || e.message || e)));
const w = new JSDOM(fs.readFileSync(path.join(__dirname, '..', 'web', 'Kayit_Ucreti_Planlama.html'), 'utf8'), { runScripts: 'dangerously', pretendToBeVisual: true, url: 'http://localhost/', virtualConsole: vc }).window;
w.confirm = () => true; w.alert = () => {}; w.scrollTo = () => {};
const ev = (c) => w.eval(c), J = (c) => JSON.parse(ev(`JSON.stringify(${c})`)), q = (s) => w.document.querySelector(s), bekle = (ms) => new Promise((r) => setTimeout(r, ms));
const yaz = (p, v) => { const el = q(`[data-path="${p}"]`); el.value = v; el.dispatchEvent(new w.Event(el.tagName === 'SELECT' ? 'change' : 'input', { bubbles: true })); };
const bas = (s) => q(s).dispatchEvent(new w.MouseEvent('click', { bubbles: true, cancelable: true })), metin = (s) => (q(s) ? q(s).textContent.replace(/\s+/g, ' ') : '');
const KULUP = 'Diğer Kulüp ve Atölye Öğretmeni', AT = [7, 8, 13], ac = (s) => { w.__j = JSON.stringify(s); ev(`loadObj(JSON.parse(window.__j)); go('norm')`); };
(async () => {
  await bekle(250);
  ev(`ACT.sample(); S.params.kulupGrup = 10; buildAll(); touch(); go('norm')`);
  const oz0 = ev('JSON.stringify(R.ozet)');
  console.log('Okutan kutusu');
  yaz('norm.cizelge.13.okutan2', '__ek'); await bekle(20);
  const k = () => q('[data-path="norm.cizelge.13.okutan2"]');
  ok(ev('S.norm.cizelge[13].ek2') === 1 && ev('S.norm.cizelge[13].okutan2') === KULUP && k().value === '__ek' && k().selectedOptions[0].textContent === 'Mevcut öğretmenler (ek ders)', 'ek ders seçilir; öğretmen veride durur');
  ok(k().options[0].textContent === 'Önceki öğretmen: ' + KULUP && ev('R.ekDers.saatK[1]') > 0 && ev('R.ekDers.saatK[0] + R.ekDers.saatK[2]') === 0, 'önceki öğretmen listede yazar; ek ders yalnız ilkokulda');
  yaz('norm.cizelge.13.okutan2', ''); await bekle(20);
  ok(k().value === KULUP && ev(`'ek2' in S.norm.cizelge[13]`) === false && ev('JSON.stringify(R.ozet)') === oz0, 'önceki öğretmene dönülünce seçim ve sonuç kuruşu kuruşuna aynı');
  yaz('norm.cizelge.13.okutan2', '__ek'); yaz('norm.cizelge.13.okutan2', 'Görsel Sanatlar Öğretmeni'); await bekle(20);
  ok(ev(`'ek2' in S.norm.cizelge[13]`) === false && ev('S.norm.cizelge[13].okutan2') === 'Görsel Sanatlar Öğretmeni', 'ek dersten başka öğretmene de geçilir'); yaz('norm.cizelge.13.okutan2', KULUP);
  yaz('norm.cizelge.13.okutan3', '__ek'); await bekle(20); const er = q('[data-path="norm.cizelge.13.okutan3E"]');
  ok(er.disabled && er.selectedOptions[0].textContent === 'Mevcut öğretmenler (ek ders)', 'ortaokul ek dersteyken erkek şube kutusu kapalı'); yaz('norm.cizelge.13.okutan3', ''); await bekle(20); ok(!q('[data-path="norm.cizelge.13.okutan3E"]').disabled, 'öğretmene dönünce açılır');
  yaz('norm.cizelge.17.ders', 'Satranç Kulübü'); await bekle(20); const sec = (i) => [...q(`[data-path="norm.cizelge.${i}.okutan2"]`).options].some((o) => o.value === '__ek');
  ok(sec(17) && !sec(18), 'adına kulüp yazılan yedek satırda da seçenek çıkar'); yaz('norm.cizelge.17.ders', ''); await bekle(20); ok(!sec(17), 'ad silinince kalkar');
  const html = (() => { AT.forEach((i) => ev(`S.norm.cizelge[${i}].ek3 = 1`)); ev('touch()'); return ev('normShareHtml ? normShareHtml(false) : ""'); })();
  ok((html.match(/Mevcut öğretmenler \(ek ders\)/g) || []).length === 3, 'paylaşım dosyasında da yazar'); AT.forEach((i) => ev(`delete S.norm.cizelge[${i}].ek3`)); ev('touch()');

  console.log('Önceki kaydın açılması');
  for (const o of ['ekders', 'ogretmen']) {
    const s = J('S'); s.params.atolyeOkutan = o; delete s.params.ekDersMahsup; s.norm.gorevler.forEach((g) => delete g.atolye); s.norm.cizelge.forEach((c) => [1, 2, 3].forEach((x) => delete c['ek' + x])); const once = ev(`JSON.stringify(E.compute(${JSON.stringify(s)}).ozet)`);
    ac(s); ok(ev('JSON.stringify(E.compute(S).ozet)') === once && ev(`'atolyeOkutan' in S.params`) === false && AT.every((i) => [1, 2, 3].every((x) => (ev(`S.norm.cizelge[${i}].ek${x}`) === 1) === (o === 'ekders'))) && ev('S.norm.cizelge[13].okutan2') === KULUP, `“${o}”: kutulara çevrilir, sonuç aynı, öğretmenler durur`);
    ok(ev(`S.norm.gorevler.filter((g) => g.atolye === 1).map((g) => g.ad).join()`) === KULUP, 'yalnız atölye / kulüp öğretmeni işaretlenir');
    ac(J('S')); ok(ev('JSON.stringify(E.compute(S).ozet)') === once, 'yeniden kaydedip açınca da aynı');
  }

  console.log('Mahsup notu ve kartı');
  const s = J('S'); s.params.atolyeOkutan = 'ekders'; const bos = s.personel.findIndex((p) => !p.ad); s.personel.forEach((p) => { if (p.gorev === KULUP) p.gorev = 'Görsel Sanatlar Öğretmeni'; });
  Object.assign(s.personel[bos], { ad: 'Hay.. Usta..', sinif: 'Eğitim personeli', gorev: KULUP, tur: 'Ders Saat Ücretli', ucretliSaat: 500, maasaDahil: 12, dagitim: 'İlkokul' });
  ac(s); const g0 = ev('R.ozet.topGider'), top = ev('R.ekDers.saat'), at0 = ev('R.ekDers.atolye');
  ok(ev('S.params.ekDersMahsup') === null && !!q('#mahsupMsg') && !q('#tblmahsup') && metin('#mahsupMsg').includes(ev(`fmt(${top}, 'num')`)) && metin('#mahsupMsg').includes(ev(`fmt(${top - 12}, 'num')`)) && /siz seçmeden değişmez/.test(metin('#mahsupMsg')), 'kayıtlı çalışmada düşülmez, etkisiyle sorulur: ' + metin('#mahsupMsg').slice(0, 330));
  bas('[data-act="mahsup-kalsin"]'); ok(!q('#mahsupMsg') && ev('R.ozet.topGider') === g0 && /12 saati ek dersten düşülmüyor/.test(metin('#mahsupKalsin')), '“kalsın”: rakam aynı, not kapanır, tek satır kalır');
  bas('#mahsupKalsin [data-act="mahsup-uygula"]'); ok(Math.abs(ev('R.ekDers.saat') - (top - 12)) < 1e-6 && ev('R.ekDers.atolye') < at0 && ev('R.ozet.topGider') < g0, 'uygulanınca ek ders 12 saat azalır, gider düşer');
  ok(/İlkokul/.test(metin('#tblmahsup')) && metin('#tblmahsup .tot') === `TOPLAM${ev(`fmt(${top}, 'num')`)}12${ev(`fmt(${top - 12}, 'num')`)}` && !!q('#mahsupGeriMsg'), 'kart: gereken / dışarıdan gelen / ek ders ayrı; geri al düğmesi var');
  ok(metin('#mahsupGorev').includes(KULUP + ' (1 kişi, 12 saat)') && /“Atölye \/ kulüp” kutusu işaretli görevlerdeki/.test(metin('#mahsupGorev')), 'kart sayılan görevi, kişi ve saati yazar');
  const s2 = J('S'); ac(s2); ok(Math.abs(ev('R.ekDers.saat') - (top - 12)) < 1e-6, 'kaydedip açınca mahsup açık kalır');
  bas('#mahsupGeriMsg [data-act="kural-geri"]'); ok(ev('R.ozet.topGider') === g0 && !!q('#mahsupMsg'), '“Geri al”: açılıştaki gider, soru geri gelir');
  ev(`S.params.ekDersMahsup = 'dus'; S.personel[${bos}].maasaDahil = 200; buildAll(); touch(); go('norm')`); ok(/İlkokul: .* saat fazla; ek ders 0/.test(metin('#mahsupFazla')), 'fazla saat: ' + metin('#mahsupFazla'));
  ev(`S.personel[${bos}].maasaDahil = 40; S.personel[${bos}].dagitim = 'Ortaokul'; ${JSON.stringify(AT)}.forEach((i) => { delete S.norm.cizelge[i].ek1; delete S.norm.cizelge[i].ek2; }); buildAll(); touch(); go('norm')`);
  ok(/yazılı 40 saatin .* saati öğretmenle okutulan kademelerde sayıldı; ek dersten .* saat düşü/.test(metin('.mahsupSinir')), 'sınır kartta: ' + metin('.mahsupSinir'));
  ev(`(() => { const t = R.norm.rows.find((r) => r.ad === ${JSON.stringify(KULUP)}); S.personel[${bos}].maasaDahil = t.G + 10; S.params.kulupGrup = 10; touch(); go('norm'); })()`);
  ok(ev('R.ekDers.mahsup.sinir.length') === 1 && ev('R.ekDers.mahsup.fazla[2]') > 0 && ev('R.ekDers.saat') > 0 && !q('#mahsupFazla'), 'sınır yüzünden ek ders kalıyorsa kart “fazla; ek ders 0” yazmaz');
  ev(`S.personel[${bos}].gorev = 'Görsel Sanatlar Öğretmeni'; buildAll(); touch(); go('norm')`); ok(/\(0 kişi, 0 saat\)/.test(metin('#mahsupGorev')) && !q('#tblmahsup'), 'kimse sayılmıyorsa kart nedenini yazar');
  const gi = ev(`S.norm.gorevler.findIndex((g) => g.ad === ${JSON.stringify(KULUP)})`); yaz(`norm.gorevler.${gi}.ad`, 'Hayali Usta Öğretici'); ok(ev(`S.norm.gorevler[${gi}].atolye`) === 1, 'görev adı değişse de işaret kalır');
  yaz(`norm.gorevler.45.ad`, 'Robotik Atölyesi Öğretmeni'); ok(ev('S.norm.gorevler[45].atolye') === 1, 'adında atölye geçen eklenen görev işaretlenir'); 
  const gor = (i) => J(`S.norm.gorevler[${i}]`), harf = (i, a) => { const el = q(`[data-path="norm.gorevler.${i}.ad"]`); while (el.value) { el.value = el.value.slice(0, -1); el.dispatchEvent(new w.Event('input', { bubbles: true })); } for (const x of a) { el.value += x; el.dispatchEvent(new w.Event('input', { bubbles: true })); } el.dispatchEvent(new w.Event('change', { bubbles: true })); };
  const kt = (i) => q(`[data-atgorev="${i}"]`), tik = (i, v) => { if (kt(i).checked !== v) kt(i).click(); }, cik = (i) => q(`[data-path="norm.gorevler.${i}.ad"]`).dispatchEvent(new w.Event('change', { bubbles: true }));
  harf(gi, 'Usta Öğretici'); ok(gor(gi).ad === 'Usta Öğretici' && gor(gi).atolye === 1, 'ad harf harf silinip yeniden yazılınca işaret kalır');
  yaz(`norm.gorevler.${gi}.ad`, ''); cik(gi); ac(J('S')); ok(gor(gi).atolye === 1 && kt(gi).checked, 'ad boş bırakılıp kaydedilip açılsa da işaret kalır');
  yaz(`norm.gorevler.${gi}.ad`, KULUP); cik(gi);
  // görünür kutu: bir an “atölye” yazılıp geri alınan branş görevi
  const br = ev("S.norm.gorevler.findIndex((g) => g.ad === 'Görsel Sanatlar Öğretmeni')"), BR = 'Görsel Sanatlar Öğretmeni';
  ok(w.document.querySelectorAll('#tblnorm [data-atgorev]').length === ev('S.norm.gorevler.length') && !kt(br).checked && kt(gi).checked, 'görev tablosunda her satırda kutu var; yalnız kulüp görevi işaretli');
  ev(`S.params.ekDersMahsup = 'dus'; ${JSON.stringify(AT)}.forEach((i) => { [1, 2, 3].forEach((k) => { S.norm.cizelge[i]['ek' + k] = 1; }); }); Object.assign(S.personel[${bos}], { gorev: ${JSON.stringify(BR)}, maasaDahil: 60, dagitim: 'İlkokul' }); touch()`); const e0 = ev('R.ekDers.saat');
  yaz(`norm.gorevler.${br}.ad`, BR + ' atölye'); yaz(`norm.gorevler.${br}.ad`, BR); ok(kt(br).checked && gor(br).atolye === 1 && ev('R.ekDers.saat') < e0 && metin('#mahsupGorev').includes(BR + ' (') && !/branş görevlerindeki kişiler sayılmaz/.test(metin('#mahsupGorev')), 'ad geri yazılınca kutu işaretli ve görünür; kart sayılan branşı yazar, kendisiyle çelişmez');
  tik(br, false); ok(gor(br).atolye === 0 && ev('R.ekDers.saat') === e0 && !metin('#mahsupGorev').includes(BR + ' ('), 'kullanıcı kaldırınca mahsup durur, ek ders eski saatine döner');
  tik(br, true); ok(gor(br).atolye === 1 && ev('R.ekDers.saat') < e0, 'elle işaretlenen görev sayılır'); tik(br, false);
  tik(gi, false); harf(gi, 'x'); yaz(`norm.gorevler.${gi}.ad`, KULUP); ok(gor(gi).atolye === 1, 'kulüp içermeyen hâlden içeren hâle geçince yeniden işaretlenir');
  tik(gi, false); yaz(`norm.gorevler.${gi}.ad`, KULUP + ' 2'); yaz(`norm.gorevler.${gi}.ad`, KULUP); ok(gor(gi).atolye === 0 && !kt(gi).checked, 'zaten kulüp içerirken yapılan düzenleme elle kaldırılanı geri getirmez');
  ac(J('S')); ok(!kt(gi).checked && gor(gi).atolye === 0 && !kt(br).checked, 'kaydedip açınca elle kaldırılan kaldırılmış kalır'); tik(gi, true); tik(br, true); ac(J('S')); ok(kt(gi).checked && kt(br).checked, 'elle konan da kalır'); tik(br, false);
  harf(45, 'Usta Öğretici'); ok(gor(45).atolye === 1 && kt(45).checked, 'başka satırda da ad harf harf değişince kalır'); tik(45, false); harf(45, 'Usta'); ok(gor(45).atolye !== 1, 'elle kaldırılınca kalkar, kulüp içermeyen ad geri getirmez');
  harf(46, 'Kulübe Bekçisi'); ok(gor(46).atolye !== 1 && !kt(46).checked, '“Kulübe Bekçisi” harf harf yazılınca işaretlenmez'); harf(46, 'Klüp Sorumlusu'); ok(kt(46).checked, '“Klüp” yazımı işaretlenir'); harf(46, ''); harf(45, '');
  // eksik giriş: soru çıkmaz, kart nedenini yazar
  Object.assign(w, { __s0: JSON.stringify(J('S')) }); ev(`S.params.ekDersMahsup = null; Object.assign(S.personel[${bos}], { gorev: ${JSON.stringify(KULUP)} }); S.params.ekUcret = null; S.ogr[2].sube = null; buildAll(); touch(); go('norm')`);
  ok(ev('gecersizMi()') ? !q('#mahsupMsg') && /Bu saatler ek dersten düşülmüyor: zorunlu girişler eksik/.test(metin('#mahsupBekler')) : false, 'eksik giriş varken: ' + metin('#mahsupBekler')); ac(JSON.parse(w.__s0));
  // iki işaretli görev: kart görev başına düşülen saati yazar
  const s3 = J('S'); s3.norm.gorevler[45] = Object.assign({}, s3.norm.gorevler[gi], { ad: 'Robotik Atölyesi' }); s3.params.kulupGrup = null; s3.params.ekDersMahsup = 'dus'; s3.ogr.forEach((x, j) => { const n = j === 2 || j === 6 ? 100 : 0; x.yeni = [n, null, null, null, null]; x.yen = [0, 0, 0, 0, 0]; x.sube = n ? 5 : null; }); s3.norm.cizelge.forEach((x) => [1, 2, 3].forEach((k) => delete x['ek' + k])); AT.forEach((i) => { s3.norm.cizelge[i].ek3 = 1; });
  s3.norm.cizelge.forEach((x) => { if (x.saat) x.saat = x.saat.slice(); }); const b2 = s3.personel.findIndex((p, i) => i !== bos && !p.ad); Object.assign(s3.personel[bos], { gorev: KULUP, maasaDahil: 0.5, dagitim: 'Ortaokul' }); Object.assign(s3.personel[b2], s3.personel[bos], { id: undefined, ad: 'Hay.. Rob..', gorev: 'Robotik Atölyesi', maasaDahil: 2 });
  ac(s3); const km = metin('#mahsupGorev'); ok(ev('R.ekDers.mahsup.gorevler.length') === 2 && km.includes(KULUP + ' (1 kişi, 0,5 saat) – ek dersten 0 saat düşüldü') && km.includes('Robotik Atölyesi (1 kişi, 2 saat) – ek dersten 2 saat düşüldü') && metin('.mahsupSinir').includes(KULUP + ': yazılı 0,5'), 'kart: ' + km.slice(0, 220) + ' | ' + metin('.mahsupSinir'));
  // görev adı değişince kişiler eski adda kalır (bütün görevlerde böyledir); kart sayılan kişiyi 0 yazar
  yaz(`norm.gorevler.${gi}.ad`, 'Usta Öğretici'); await bekle(500); ok(metin('#mahsupGorev').includes('Usta Öğretici (0 kişi, 0 saat)') && ev(`S.personel[${bos}].gorev`) === KULUP, 'ad değişip kişi yeniden seçilmediyse kart 0 kişi yazar');

  console.log('Personel sütun sırası');
  ev(`ACT.sample(); go('personel')`); const bas0 = [...w.document.querySelectorAll('#tblpers thead tr:first-child th')].map((x) => x.textContent.trim());
  const c0 = [...w.document.querySelectorAll('#tblpers tbody tr:first-child [data-c]')].map((x) => x.dataset.path + '|' + x.dataset.c).join(), oz1 = ev('R.ozet.topGider');
  ev(`S.params.gorevDisi = [{ id: 'g1', ad: 'Hayali görev', katsayi: 1 }, { id: 'g2', ad: 'İkinci', katsayi: 2 }]; buildAll(); touch(); go('personel')`);
  const th = [...w.document.querySelectorAll('#tblpers thead tr:first-child th')], tk = th.findIndex((x) => x.textContent.trim() === 'Takviye ders saati (Haftalık)');
  ok(th.length === bas0.length + 2 && /Hayali görev/.test(th[tk + 1].textContent) && /İkinci/.test(th[tk + 2].textContent) && th[tk + 3].textContent.trim() === 'Toplam ders saati (Haftalık)' && ev('R.ozet.topGider') === oz1, 'görev sütunları takviyenin sağında, toplamdan önce; hesap aynı');
  const tr = q('#tblpers tbody tr'), tot = q('#tblpers tbody tr.tot'), yol = (n) => (tr.children[n].querySelector('[data-path]') || {}).dataset.path;
  ok(yol(tk) === 'personel.0.takviyeSaat' && yol(tk + 1) === 'personel.0.gorevSaat.g1' && yol(tk + 2) === 'personel.0.gorevSaat.g2' && tr.children[tk + 3].querySelector('[data-p]').dataset.p === 'pers.0.O' && tr.children.length === th.length, 'satır hücreleri başlıkla aynı hizada');
  ok(tot.children.length === th.length && tot.children[tk + 1].querySelector('[data-p]').dataset.p === 'ekDers.gorevler.0.saat' && tot.children[tk + 3].querySelector('[data-p]').dataset.p === 'personelToplam.O' && tot.children[th.findIndex((x) => x.textContent.trim() === 'YILLIK İŞVEREN MALİYETİ')].querySelector('[data-p]').dataset.p === 'personelToplam.Y', 'toplam satırı da hizada');
  const c = [...tr.querySelectorAll('[data-c]')].map((x) => Number(x.dataset.c)); ok(new Set(c).size === c.length && c.every((x) => Number.isInteger(x)), 'yapıştırma sırası tekil');
  ev(`pasteGrid('pers', 1, 13, '2\\t1\\t3')`); ok(ev('S.personel[1].takviyeSaat') === 2 && ev('S.personel[1].gorevSaat.g1') === 1 && ev('S.personel[1].gorevSaat.g2') === 3, 'takviye ve görev saatleri yan yana yapıştırılır');
  ev(`S.params.gorevDisi = []; S.personel.forEach((p) => { delete p.gorevSaat; }); buildAll(); touch(); go('personel')`); ok([...w.document.querySelectorAll('#tblpers tbody tr:first-child [data-c]')].map((x) => x.dataset.path + '|' + x.dataset.c).join() === c0, 'görev yokken tablo eskisi gibi');
  ok(!hata.length, 'sayfa hatası yok ' + hata.slice(0, 2).join(' '));
  if (fail) { console.log('KALDI:', fail); process.exit(1); }
  console.log('KULÜP EK DERS VE MAHSUP (EKRAN) TESTLERİ GEÇTİ'); process.exit(0);
})();
