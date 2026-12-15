const { JSDOM, VirtualConsole } = require('jsdom');
const fs = require('fs');
const html = fs.readFileSync(require('path').join(__dirname, '..', 'web', 'Kayit_Ucreti_Planlama.html'), 'utf8');
const errors = [];
const vc = new VirtualConsole(); vc.on('jsdomError', (e) => errors.push('jsdomError: ' + (e.detail || e.message || e)));
const dom = new JSDOM(html, { runScripts: 'dangerously', pretendToBeVisual: true, url: 'http://localhost/', virtualConsole: vc });
const w = dom.window; w.confirm = () => true; w.alert = () => {};
const ev = (c) => w.eval(c); let fail = 0; const ok = (c, m) => { if (!c) { fail++; console.log('  ✗', m); } else console.log('  ✓', m); };
const fire = (el, t) => el.dispatchEvent(new w.Event(t, { bubbles: true }));
const q = (s) => w.document.querySelector(s);
const set = (path, val, evn) => { const el = q(`[data-path="${path}"]`); el.value = val; fire(el, evn || 'input'); return el; };
setTimeout(() => {
  ok(errors.length === 0, 'açılışta hata yok ' + JSON.stringify(errors.slice(0, 3)));
  // ---- 1) Öğrenci: boş dosya ayrıntılı girişle açılır; düğme sırası Ayrıntılı → Basit (karar 09.12.2026);
  // Basit'e geçiş çalışır
  ev(`go('ogrenci')`);
  const dg = Array.from(w.document.querySelectorAll('#v-ogrenci [data-act^="ogr-"]')).map((b) => b.dataset.act + (b.classList.contains('pri') ? '*' : ''));
  ok(ev('S.ui.ogrMod') === 'ayrinti' && q('[data-path="ogr.0.yen.0"]') && !q('[data-path="basit.yenTop.0"]') && JSON.stringify(dg) === '["ogr-ayrinti*","ogr-basit"]',
     'boş dosyada Öğrenci ekranı ayrıntılı girişle açılıyor; düğmeler: ' + dg.join(', '));
  ev(`ACT['ogr-basit']()`);
  ok(ev('S.ui.ogrMod') === 'basit' && q('[data-path="basit.yenTop.0"]'), 'Basit girişe geçiş çalışıyor');
  set('basit.yenTop.1', '40'); set('basit.yeniTop.1', '27');
  ok(ev('S.ogr[1].yen.reduce((a,x)=>a+(x||0),0)') === 40 && ev('S.ogr[1].yeni.reduce((a,x)=>a+(x||0),0)') === 27 && ev('R.og[1].R') === 67, 'toplamlar dönemlere dağıtıldı (40 + 27 = 67)');
  ok(ev('JSON.stringify(S.ogr[1].yen)') === '[16,10,6,4,4]', 'varsayılan dağılım %40/25/15/10/10 → ' + ev('JSON.stringify(S.ogr[1].yen)'));
  set('basit.dagYen.0', '100'); set('basit.dagYen.1', '0'); set('basit.dagYen.2', '0'); set('basit.dagYen.3', '0'); set('basit.dagYen.4', '0');
  ok(ev('S.ogr[1].yen[0]') === 40 && ev('R.V.basit.dagYen') === 1, 'dağılım %100 / 0 → tüm yenilemeler 1. dönemde');
  set('basit.dagYen.0', '90');
  ok(q('[data-p="V.basit.dagYen"]').classList.contains('redc') && ev('S.ogr[1].yen.reduce((a,x)=>a+(x||0),0)') === 40, 'toplam %90 → kırmızı uyarı; öğrenci toplamı yine korunuyor');
  set('basit.dagYen.0', '100');
  set('basit.yenTop.5', '60'); set('basit.yeniTop.5', '15'); set('basit.adet.kardes', '14'); set('basit.adet.muaf', '4'); set('basit.bursOran', '25');
  ok(ev('S.ogr.reduce((a,r)=>a+(r.kardes||0),0)') === 14 && ev('S.ogr.reduce((a,r)=>a+(r.muaf||0),0)') === 4 && ev('S.ogr[1].kardes + S.ogr[5].kardes') === 14 && ev('S.ogr[5].bursOran') === 0.25, 'indirim adetleri sınıflara öğrenci sayısıyla orantılı dağıtıldı (' + ev('S.ogr[1].kardes') + ' + ' + ev('S.ogr[5].kardes') + ')');
  // ayrıntılıya geçiş veriyi korur; geri dönüş toplamları korur
  ev(`ACT['ogr-ayrinti']()`);
  ok(q('[data-path="ogr.1.yen.0"]') && q('[data-path="ogr.1.yen.0"]').value === '40', 'ayrıntılı girişte dağıtılmış değerler görünüyor');
  set('ogr.1.yen.0', '30'); set('ogr.1.yen.2', '10');
  ev(`ACT['ogr-basit']()`);
  ok(ev('S.basit.yenTop[1]') === 40 && Math.abs(ev('S.basit.dagYen.reduce((a,x)=>a+x,0)') - 1) < 1e-6 && ev('R.og[1].R') === 67, 'basit girişe dönüş: sınıf toplamları korundu, dağılım veriden türetildi');
  // ---- 2) Personel: görev seçince otomatik doldurma + branş dağıtımı
  ev(`go('personel')`);
  set('personel.0.ad', 'Ayşe Öğretmen'); set('personel.0.gorev', 'Türkçe Öğretmeni', 'change');
  ok(ev('S.personel[0].sinif') === 'Eğitim personeli' && ev('S.personel[0].tur') === 'Kadrolu' && ev('S.personel[0].maasaDahil') === 20 && q('[data-path="personel.0.sinif"]').value === 'Eğitim personeli' && q('[data-path="personel.0.maasaDahil"]').value === '20', 'görev seçilince sınıf, tür ve maaşa dahil saat doldu');
  set('personel.1.ad', 'Mehmet Öğretmen'); set('personel.1.gorev', 'Türkçe Öğretmeni', 'change'); set('personel.1.maasaDahil', '10'); set('personel.1.ekDers', '0');
  set('personel.2.ad', 'Ali Usta'); set('personel.2.gorev', 'Aşçı', 'change');
  ok(ev('S.personel[2].sinif') === 'Destek personeli' && ev('S.personel[2].maasaDahil') == null, 'destek personelinde maaşa dahil saat doldurulmadı');
  ev(`S.ogr[5].sube = 3; touch()`);
  const G = ev('R.norm.rows[S.norm.gorevler.findIndex(g=>g.ad==="Türkçe Öğretmeni")].G');
  q('[data-act="pers-brans-bos"]').dispatchEvent(new w.Event('click', { bubbles: true }));
  ok(G === 18 && ev('S.personel[0].maasaDahil') === 8 && ev('S.personel[0].ekDers') === 0 && ev('S.personel[1].maasaDahil') === 10 && q('#persMsg').textContent.indexOf('1 öğretmen') >= 0, 'boş ders saati dolduruldu: norm ' + G + ' saat − dolu 10 = 8 (maaşa dahil 20 → 8, ek ders 0)');
  q('[data-act="pers-brans-tum"]').dispatchEvent(new w.Event('click', { bubbles: true }));
  ok(ev('S.personel[0].maasaDahil + S.personel[0].ekDers') === 9 && ev('S.personel[1].maasaDahil + S.personel[1].ekDers') === 9 && ev('R.norm.rows[S.norm.gorevler.findIndex(g=>g.ad==="Türkçe Öğretmeni")].G') === 18, 'tümünü yeniden dağıt: 18 saat iki öğretmene 9 + 9 (maaşa dahil + ek ders)');
  // ---- 3) Varsayımlar: yıllık kart ve çift alan eşitlemesi
  ev(`go('varsayim')`);
  const enf = w.document.querySelectorAll('[data-path="params.enflasyon"]');
  ok(enf.length === 1 && !q('details.tumpar [data-path="params.enflasyon"]') && q('details.tumpar') && !q('details.tumpar').open, '“Bu yıl güncellenecekler” kartı var; enflasyon yalnız orada (yinelenen alan yok); tüm parametreler katlanmış');
  enf[0].value = '31'; fire(enf[0], 'input');
  ok(ev('S.params.enflasyon') === 0.31, 'yıllık karttaki değişiklik hesaba geçti');
  // ---- 4) kullanılmayan satırları gizleme
  ev(`go('norm')`);
  const tn = q('#tblnorm');
  ok(tn.classList.contains('gz') && w.document.querySelectorAll('#tblnorm tr.kullanilmaz').length > 5 && !q('#tblnorm tr[data-gi="' + ev('S.norm.gorevler.findIndex(g=>g.ad==="Türkçe Öğretmeni")') + '"]').classList.contains('kullanilmaz'), 'Norm Kadro: kullanılmayan görevler gizli, kullanılan görünür');
  const cb = q('[data-ui="normGizle"]'); cb.checked = false; fire(cb, 'change');
  ok(!tn.classList.contains('gz') && ev('S.ui.normGizle') === false, 'kutu kaldırılınca tüm görevler görünür');
  ev(`go('ig')`); const ci = q('[data-ui="igGizle"]'); ci.checked = true; fire(ci, 'change');
  ok(q('#tblig').classList.contains('gz') && w.document.querySelectorAll('#tblig tr.kullanilmaz').length > 10, 'İşletme Giderleri: boş hesaplar gizlenebiliyor');
  // ---- 5) eksik veri listesi
  ev(`go('baslangic')`);
  const lst = Array.from(w.document.querySelectorAll('ul.eksik li')).map((li) => li.textContent);
  ok(lst.some((x) => x.indexOf('Şube sayısı girilmemiş') >= 0) && lst.some((x) => x.indexOf('Net maaşı girilmemiş') >= 0) && lst.some((x) => x.indexOf('İşletme giderleri girilmemiş') >= 0) && lst.some((x) => x.indexOf('Geçen yıl ilan') >= 0), 'eksik veri listesi: ' + lst.length + ' madde');
  ev(`ACT.sample(); go('baslangic')`);
  ok(ev('S.ui.ogrMod') === 'ayrinti' && w.document.querySelectorAll('ul.eksik li').length === 0 && q('#v-baslangic').textContent.indexOf('zorunlu veriler tamam') >= 0, 'örnek veride eksik yok; dolu veri ayrıntılı girişle açılıyor');
  // ---- 6) takviye ders saat ücreti (ek dersten ayrı)
  ev(`go('personel')`);
  ok(['Maaşa dahil ders saati (Haftalık)', 'Ek ders saati (Haftalık)', 'Nöbet (Haftalık)', 'Takviye ders saati (Haftalık)', 'Toplam ders saati (Haftalık)'].every((h) => q('#tblpers').textContent.indexOf(h) >= 0) && q('#tblpers').textContent.indexOf('Branş Ders Saati') < 0, 'Personel başlıkları: Maaşa dahil – Ek ders – Nöbet – Takviye (Haftalık)');
  ev('S.params.takUcret = null; touch()');   // örnek veride 650 TL (09.12.2026); burada boş ücretin davranışı sınanır
  const iT = ev('S.personel.findIndex(p => p.tur === "Kadrolu" && p.takviyeSaat > 0)');
  const y0 = ev(`R.pers[${iT}].Y`), p0 = ev(`R.pers[${iT}].P`), b0 = ev(`(S.personel[${iT}].ekDers || 0) + (S.personel[${iT}].nobet || 0)`);
  ok(iT >= 0 && p0 === b0, 'ödenen ek ders = ek ders + nöbet (takviye hariç): ' + p0);
  ev(`go('varsayim')`);
  const tk = w.document.querySelectorAll('[data-path="params.takUcret"]');
  ok(tk.length === 1 && tk[0].placeholder !== '' && ev('R.derived.takUcret[1]') === ev('R.derived.ekUcret[1]'), 'takviye ücreti boş: tek alan (yinelenen yok), silik değer ek ders ücreti (' + tk[0].placeholder + ')');
  tk[0].value = '400'; fire(tk[0], 'input');
  ok(ev('S.params.takUcret') === 400 && tk[0].value === '400' && ev('R.derived.takUcret[0]') === 400 && ev('R.derived.takUcret[2]') === Math.round(Math.round(400 * (1 + ev('S.params.enflasyon') / 2)) * (1 + (ev('S.params.enflasyon2') == null ? ev('S.params.enflasyon') : ev('S.params.enflasyon2')) / 2)), 'takviye ücreti 400: Aralık 400 → Ocak × (1 + enf / 2) → Temmuz × (1 + enf2 / 2), ek ders takvimiyle (09.12.2026) (' + ev('JSON.stringify(R.derived.takUcret)') + ')');
  ok(ev(`R.pers[${iT}].Y`) > y0 && ev(`R.pers[${iT}].P`) === p0 && ev(`R.pers[${iT}].takPay`) > 0, 'takviyeli öğretmenin maliyeti arttı, ek ders saati değişmedi (' + Math.round(y0) + ' → ' + Math.round(ev(`R.pers[${iT}].Y`)) + ')');
  ok(ev('yearRollover(S, R).params.takUcret') === ev('R.derived.takUcret[2]') && ev('(() => { const s = clone(S); delete s.params.takUcret; delete s.params.takArtis; const n = normalize(s); return n.params.takUcret === null && n.params.takArtis === null; })()'), 'yıl devri takviye ücretini devrediyor; eski kayıt normalize ile boş takviye alanı alıyor');
  ev(`go('bordro')`);
  ok(q('#r-bordro-kisi') && q('#r-bordro-kisi').textContent.indexOf('Takviye maliyeti') >= 0, 'Bordro ekranında takviye maliyeti sütunu');
  // ---- yıl devri basit girişle
  ev(`ACT['ogr-basit'](); ACT['roll-apply']()`);
  ok(ev('S.basit.yenTop.every(x => x === null)') && ev('S.ui.ogrMod') === 'ayrinti' && Math.abs(ev('S.basit.dagYen.reduce((a,x)=>a+x,0)') - 1) < 1e-6 && ev('S.ogr[1].mevcut') > 0, 'yıl devrinde basit toplamlar sıfırlandı, dönem dağılımı korundu; yeni yıl ayrıntılı girişle açılır');
  // basit kipte kaydedilmiş çalışma: ayrıntılı açılır, sayılar ve hesap aynen
  const kayit = ev('JSON.stringify(S)'), r0 = ev('JSON.stringify([R.og.map((o) => o.R), S.ogr.map((o) => [o.yen, o.yeni, o.kardes, o.muaf]), R.ozet.topGelir, R.ozet.topGider])');
  ev(`loadObj(JSON.parse(${JSON.stringify(kayit)})); go('ogrenci')`);
  ok(ev('S.ui.ogrMod') === 'ayrinti' && q('[data-path="ogr.1.yen.0"]') && ev('JSON.stringify([R.og.map((o) => o.R), S.ogr.map((o) => [o.yen, o.yeni, o.kardes, o.muaf]), R.ozet.topGelir, R.ozet.topGider])') === r0,
     'basit kipte kaydedilmiş çalışma ayrıntılı açılır; sınıf adetleri ve gelir / gider birebir');
  ev(`ACT.sample(); go('ogrenci')`);
  ok(ev('S.ui.ogrMod') === 'ayrinti', 'örnek veri ayrıntılı açılır');
  // Ayrıntılı → Basit → Ayrıntılı adetleri değiştirmez (karar 09.12.2026)
  const AD = 'JSON.stringify([S.ogr.map((o) => [o.yen, o.yeni, o.kardes, o.muaf, o.personel, o.bursOran]), R.ozet.topGelir, R.ozet.topGider])';
  [['örnek veri', ''], ['rastgele ayrıntı', `S.ogr.forEach((o, i) => { o.yen = [0, 1, 2, 3, 4].map((p) => (i * 7 + p * 3) % 11); o.yeni = [0, 1, 2, 3, 4].map((p) => (i * 5 + p) % 4); }); touch();`]].forEach(([ad, kur]) => {
    if (kur) ev(kur);
    const a0 = ev(AD);
    ev(`ACT['ogr-basit']()`);
    const a1 = ev(AD), bas = ev('S.ui.ogrMod');
    const dg = JSON.parse(ev('JSON.stringify([S.basit.yenTop[1], S.ogr[1].yen.reduce((a, x) => a + (x || 0), 0)])'));
    ev(`ACT['ogr-ayrinti']()`);
    ok(bas === 'basit' && a1 === a0 && ev(AD) === a0 && dg[0] === dg[1], `${ad}: Basit'e geçiş ve dönüş adetleri ve gelir / gideri değiştirmez; basit toplamlar ayrıntıdan (${dg[0]})`);
  });
  ['ogrenci', 'personel', 'varsayim', 'norm', 'ig', 'baslangic'].forEach((id) => ev(`go('${id}')`));
  ok(errors.length === 0, 'tüm testlerde hata yok ' + JSON.stringify(errors.slice(0, 3)));
  console.log(fail ? 'BAŞARISIZ: ' + fail : 'VERİ GİRİŞİ TESTLERİ GEÇTİ'); process.exit(fail ? 1 : 0);
}, 500);
