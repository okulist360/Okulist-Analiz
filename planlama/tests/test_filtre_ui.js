// Norm kadro satır boyama + Personel listesi filtresi (karar 09.12.2026): eksik / fazla olan satır
// boyanır, personel listesinin başlığına filtre gelir.
// Filtre yalnız satır gizler: hesap, toplam satırı ve çalışma verisi değişmez; temizleyince bütün satırlar geri gelir.
const { JSDOM, VirtualConsole } = require('jsdom');
const fs = require('fs'), path = require('path');
const html = fs.readFileSync(path.join(__dirname, '..', 'web', 'Kayit_Ucreti_Planlama.html'), 'utf8');
const errors = [];
const vc = new VirtualConsole(); vc.on('jsdomError', (e) => errors.push('jsdomError: ' + (e.detail || e.message || e)));
const dom = new JSDOM(html, { runScripts: 'dangerously', pretendToBeVisual: true, url: 'http://localhost/', virtualConsole: vc });
const w = dom.window; w.confirm = () => true; w.alert = () => {};
const ev = (c) => w.eval(c), J = (c) => JSON.parse(ev(`JSON.stringify(${c})`));
let fail = 0; const ok = (c, m) => { if (!c) { fail++; console.log('  ✗', m); } else console.log('  ✓', m); };
const q = (s) => w.document.querySelector(s), qa = (s) => [...w.document.querySelectorAll(s)];
const fire = (el, t) => el.dispatchEvent(new w.Event(t, { bubbles: true }));
const cs = (el, p) => w.getComputedStyle(el).getPropertyValue(p).trim();
setTimeout(() => {
  ev(`ACT.sample();`);
  // 1) Norm kadro: satır Durum'a göre
  // örnek veride FAZLA yok: kişisi olan sabit olmayan bir görevi “Sabit, 0 kişi” yaparak bir FAZLA satır oluştur (yalnız bu testte)
  const fi = ev(`R.norm.rows.findIndex((r, i) => r.I > 0 && r.L === 'Uygun' && S.norm.gorevler[i].yontem !== 'Ders saati')`);
  if (fi >= 0) ev(`S.norm.gorevler[${fi}].yontem = 'Sabit'; S.norm.gorevler[${fi}].olcut = 0; touch();`);
  ev(`go('norm')`);
  const L = J('R.norm.rows.map((r) => r.L)');
  const trs = qa('#tblnorm tr[data-gi]');
  ok(trs.length > 0 && trs.every((tr) => { const l = L[Number(tr.dataset.gi)]; return tr.classList.contains('nk-eksik') === (l === 'EKSİK') && tr.classList.contains('nk-fazla') === (l === 'FAZLA'); }),
    `norm kadro: EKSİK satır nk-eksik, FAZLA satır nk-fazla, Uygun boyasız (${L.filter((x) => x === 'EKSİK').length} eksik, ${L.filter((x) => x === 'FAZLA').length} fazla)`);
  const ek = trs.find((tr) => tr.classList.contains('nk-eksik')), fz = trs.find((tr) => tr.classList.contains('nk-fazla')), uy = trs.find((tr) => L[Number(tr.dataset.gi)] === 'Uygun');
  ok(!!ek && !!fz, 'örnek veride hem EKSİK hem FAZLA satır var');
  ok(ek && cs(ek.children[0], 'background-color') === 'rgb(255, 225, 228)' && fz && cs(fz.children[0], 'background-color') === 'rgb(255, 244, 199)', 'EKSİK açık kırmızı, FAZLA açık sarı (ilk hücre dahil)');
  ok(!uy || ['rgb(255, 225, 228)', 'rgb(255, 244, 199)'].indexOf(cs(uy.children[0], 'background-color')) < 0, 'Uygun satır boyanmaz');
  if (fi >= 0) { ev(`S.norm.gorevler[${fi}].olcut = 99; touch();`); ok(!q(`#tblnorm tr[data-gi="${fi}"]`).classList.contains('nk-fazla'), 'durum değişince boya da değişir (FAZLA → değil)'); }
  ev(`ACT.sample();`);
  // 2) Personel filtresi (uyarı seçeneği olsun diye bir kişinin maaşı asgari ücretin altına çekilir; yalnız bu testte)
  ev(`S.personel[S.personel.findIndex((p) => p.tur === 'Kadrolu' && !E.blank(p.ad))].mevcutNet = 20000; touch();`);
  ev(`go('personel')`);
  const once = ev('JSON.stringify([S, R.ozet, R.personelToplam])');
  const bas = qa('#tblpers thead tr:first-child th'), fr = q('#tblpers thead tr.filtre');
  ok(!!fr && fr.children.length === bas.length, 'filtre satırı başlığın altında, sütun sayısı aynı');
  ok(['ad', 'sinif', 'gorev', 'grup', 'tur', 'uyari'].every((k) => fr.querySelector(`[data-pf="${k}"]`)), 'Ad soyad araması; sınıf, görev, grup, tür ve uyarı seçimi');
  // sütun yeri ekranda ölçülür (sbtSabitle: data-sk, --c2, --st); jsdom ölçemediği için işaretler burada elle konur
  fr.children[0].dataset.sk = '1'; fr.children[1].dataset.sk = '2'; q('#tblpers').style.setProperty('--c2', '40px'); fr.children[3].style.setProperty('--st', '58px');
  ok(cs(fr.children[0], 'position') === 'sticky' && cs(fr.children[1], 'position') === 'sticky' && /^0/.test(cs(fr.children[0], 'left')) && /40px|--c2/.test(cs(fr.children[1], 'left')), 'filtre satırının ilk iki hücresi de solda sabit');
  ok(cs(fr.children[3], 'position') === 'sticky' && /58px|--st/.test(cs(fr.children[3], 'top')), 'filtre satırı dikey kaydırmada başlığın altında yapışık (top = ilk başlık satırı yüksekliği)');
  const gorunen = () => qa('#tblpers tbody tr[data-rc^="pers."]').filter((tr) => tr.style.display !== 'none').map((tr) => Number(tr.dataset.rc.split('.')[1]));
  const n = ev('S.personel.length');
  ok(gorunen().length === n, 'filtresiz bütün satırlar görünür: ' + n);
  const deger = (k, i) => ev(`pfDeger(${JSON.stringify(k)}, ${i})`);
  const adli = J('S.personel.map((p, i) => E.blank(p.ad) ? -1 : i).filter((i) => i >= 0)');
  ['sinif', 'gorev', 'grup', 'tur', 'uyari'].forEach((k) => {
    const s = fr.querySelector(`[data-pf="${k}"]`), opts = [...s.options].map((o) => o.value).filter((v) => v);
    let dogru = opts.length > 0;
    opts.forEach((v) => {
      s.value = v; fire(s, 'change');
      const bek = adli.filter((i) => deger(k, i) === v);
      if (JSON.stringify(gorunen()) !== JSON.stringify(bek)) { dogru = false; console.log('    ', k, v, gorunen().length, bek.length); }
    });
    s.value = ''; fire(s, 'change');
    ok(dogru && gorunen().length === n, `${k}: ${opts.length} seçeneğin her biri görünen satırları doğru daraltır; (tümü) hepsini geri getirir`);
  });
  // ad araması (Türkçe küçük harf) + birleşik filtre
  const adIn = fr.querySelector('[data-pf="ad"]'), ilkAd = ev(`S.personel[${adli[0]}].ad`), parca = ilkAd.slice(0, 3).toLocaleUpperCase('tr-TR');
  adIn.value = parca; fire(adIn, 'input');
  const bekAd = adli.filter((i) => ev(`S.personel[${i}].ad`).toLocaleLowerCase('tr-TR').indexOf(parca.toLocaleLowerCase('tr-TR')) >= 0);
  ok(JSON.stringify(gorunen()) === JSON.stringify(bekAd) && bekAd.indexOf(adli[0]) >= 0, `ad araması “${parca}” (büyük / küçük harf fark etmez): ${bekAd.length} satır`);
  const tur = fr.querySelector('[data-pf="tur"]'); tur.value = 'Kadrolu'; fire(tur, 'change');
  const bekIki = bekAd.filter((i) => deger('tur', i) === 'Kadrolu');
  ok(JSON.stringify(gorunen()) === JSON.stringify(bekIki), `ad + çalışma türü birlikte: ${bekIki.length} satır`);
  ok(q('#tblpers .pf-say').textContent === `${bekIki.length} / ${n}`, 'görünen / toplam sayısı yazılır: ' + q('#tblpers .pf-say').textContent);
  // filtre açıkken veri girişi: görünen satıra yazılır, satır kaybolmaz, filtre seçimi çalışmaya yazılmaz
  const v = gorunen()[0];
  if (v !== undefined) {
    const inp = q(`[data-path="personel.${v}.digerEk"]`); inp.value = '1.234'; fire(inp, 'input');
    ok(ev(`S.personel[${v}].digerEk`) === 1234 && gorunen().indexOf(v) >= 0, 'filtre açıkken veri girişi çalışır, satır görünür kalır');
    inp.value = ''; fire(inp, 'input');
  }
  ok(ev('JSON.stringify(S)').indexOf('Kadrolu"}') < 0 && ev('JSON.stringify(S.ui)').indexOf('pf') < 0 && ev('typeof PERS_FILTRE') === 'object' && !('PERS_FILTRE' in J('S')), 'filtre seçimi çalışma dosyasına yazılmaz');
  ok(q('#tblpers tr.tot').style.display !== 'none', 'toplam satırı her zaman görünür');
  // temizle
  q('#tblpers [data-pf-temizle]').click();
  ok(gorunen().length === n && !adIn.value && !tur.value && q('#tblpers .pf-say').textContent === '', 'Filtreyi temizle: bütün satırlar geri gelir, kutular boşalır');
  ok(ev('JSON.stringify([S, R.ozet, R.personelToplam])') === once, 'hesap, toplam ve çalışma verisi birebir aynı');
  // ekran yeniden kurulunca seçili filtre uygulanır
  tur.value = 'Kadrolu'; fire(tur, 'change'); const k1 = gorunen().length;
  ev(`go('ozet'); go('personel')`);
  ok(gorunen().length === k1 && q('#tblpers thead tr.filtre [data-pf="tur"]').value === 'Kadrolu', 'sayfa değişip dönünce filtre korunur');
  q('#tblpers [data-pf-temizle]').click();
  ok(errors.length === 0, 'hata yok ' + JSON.stringify(errors.slice(0, 3)));
  console.log(fail ? `\n${fail} test BAŞARISIZ` : '\nNORM BOYAMA VE PERSONEL FİLTRE TESTLERİ GEÇTİ');
  process.exit(fail ? 1 : 0);
}, 300);
