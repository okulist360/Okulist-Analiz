// İK dosyası içeri alınırken üç yönlü karşılaştırma: dosya oluşturulduktan sonra ana çalışmada değişmiş, İK'nın dokunmadığı değer ana çalışmadaki
// hâliyle kalır; yalnız İK değiştirdiyse İK'nınki yazılır; iki taraf da değiştirdiyse sorulur; İK'nın boş bıraktığı kutu ana değeri silmez. Adlar ve tutarlar hayalidir.
const { JSDOM, VirtualConsole } = require('jsdom');
const fs = require('fs'), path = require('path');
const html = fs.readFileSync(path.join(__dirname, '..', 'web', 'Kayit_Ucreti_Planlama.html'), 'utf8');
let fail = 0; const ok = (c, m) => { if (!c) fail++; console.log(c ? '  ✓' : '  ✗', m); };
const errors = [], vc = new VirtualConsole(); vc.on('jsdomError', (e) => errors.push(String(e.detail || e.message || e)));
const w = new JSDOM(html, { runScripts: 'dangerously', pretendToBeVisual: true, url: 'http://localhost/', virtualConsole: vc }).window;
w.confirm = () => true; w.alert = () => {};
const ev = (c) => w.eval(c), J = (c) => JSON.parse(ev(`JSON.stringify(${c})`));
setTimeout(() => {
  try {
    ev(`loadObj(clone(DEFAULTS)); ACT.sample(); S.params.gorevDisi = [{ id: 'g1', ad: 'Gezi', katsayi: 1 }, { id: 'g2', ad: 'Belleten', katsayi: 1 }];
      Object.assign(S.personel[0], { ad: 'Hayali Ayşe', tur: 'Kadrolu', mevcutNet: 50000, maasaDahil: 20, ekDers: 4, nobet: 1, takviyeSaat: 2, gorevSaat: { g1: 2 } }); S.personel.forEach((p, i) => { if (i > 1) S.personel[i] = Object.assign(clone(DEFAULTS.personel[0]), { id: p.id }); }); S = normalize(S); window.ILK = clone(S);`);
    const kur = `S = clone(ILK); window.TABAN = ikTaban(S.personel); window.IKP = clone(S.personel.filter((p) => !E.blank(p.ad)));`;
    // bir(ana, ik) → içeri alınmış ilk kişi + çakışmalar
    const bir = (ana, ik, secim) => { ev(kur); ev(`Object.assign(S.personel[0], ${JSON.stringify(ana)}); Object.assign(IKP[0], ${JSON.stringify(ik)});`);
      const f = J(`(() => { const f = ikFark({ personel: IKP, taban: TABAN }, ${JSON.stringify(secim || {})}); return { p: f.yeni.personel[0], cak: f.cak, maas: f.maas, adDuz: f.adDuz, korunan: f.korunan, bos: f.bos, bosalan: f.bosalan }; })()`); return f; };
    for (const k of ['maasaDahil', 'ekDers', 'nobet', 'takviyeSaat']) {
      let f = bir({ [k]: 7 }, {});
      ok(f.p[k] === 7 && !f.cak.length, `${k}: yalnız ana çalışma yazdı → 7 kalır (görülen ${f.p[k]})`);
      f = bir({}, { [k]: 9 });
      ok(f.p[k] === 9 && !f.cak.length, `${k}: yalnız İK yazdı → 9`);
      f = bir({ [k]: 7 }, { [k]: 9 });
      ok(f.cak.length === 1 && f.cak[0].ana === 7 && f.cak[0].ik === 9 && f.p[k] === 9, `${k}: iki taraf da yazdı → sorulur`);
      f = bir({ [k]: null }, {});
      ok(f.p[k] === null, `${k}: ana çalışma boşalttı, İK dokunmadı → boş kalır (görülen ${f.p[k]})`);
      f = bir({}, { [k]: null });
      ok(f.p[k] === J('ILK.personel[0]')[k] && f.bosalan.length === 1 && !f.cak.length, `${k}: İK boşalttı → ana değer kalır ve listede yazar (görülen ${f.p[k]})`);
      f = bir({}, { [k]: 0 });
      ok(f.p[k] === 0 && !f.bosalan.length, `${k}: İK 0 yazdı → 0`);
    }
    let f = bir({ gorevSaat: { g1: 2, g2: 5 } }, {});
    ok(f.p.gorevSaat && f.p.gorevSaat.g2 === 5 && f.p.gorevSaat.g1 === 2 && !f.cak.length, 'ders dışı görev: ana çalışmanın sonradan yazdığı 5 saat kalır: ' + JSON.stringify(f.p.gorevSaat));
    f = bir({ gorevSaat: { g1: 2, g2: 5 } }, { gorevSaat: { g1: 3 } });
    ok(f.p.gorevSaat.g1 === 3 && f.p.gorevSaat.g2 === 5 && !f.cak.length, 'ders dışı görev: İK birinciyi, ana çalışma ikinciyi yazdı → ikisi de durur: ' + JSON.stringify(f.p.gorevSaat));
    f = bir({ gorevSaat: { g1: 6 } }, { gorevSaat: { g1: 3 } });
    ok(f.cak.length === 1 && f.cak[0].alan === 'gorevSaat.g1' && f.p.gorevSaat.g1 === 3, 'ders dışı görev: ikisi de değiştirdi → sorulur');
    f = bir({ gorevSaat: { g1: 6 } }, { gorevSaat: { g1: 3 } }, { [f.cak[0].id + '|gorevSaat.g1']: 'ana' });
    ok(f.p.gorevSaat.g1 === 6, 'ders dışı görev: “Ana çalışma” seçilince 6');
    ev(kur); ev(`S.personel[0].gorevSaat = { g1: 2, g2: 5 }; delete IKP[0].gorevSaat;`);
    f = J(`(() => { const f = ikFark({ personel: IKP, taban: TABAN }, {}); return { p: f.yeni.personel[0], cak: f.cak, bosalan: f.bosalan }; })()`);
    ok(!f.cak.length && E0(f.p.gorevSaat, 'g1') === 2 && E0(f.p.gorevSaat, 'g2') === 5 && f.bosalan.length === 1 && f.bosalan[0][1] === 'Gezi', 'ders dışı görev: İK saatleri boşalttı → ikisi de kalır, İK’nın gördüğü görev adıyla listede: ' + JSON.stringify(f.p.gorevSaat));
    f = bir({ mevcutNet: 60000 }, {});
    ok(f.p.mevcutNet === 60000 && !f.maas.length, `maaş: yalnız ana çalışma değiştirdi → 60.000 kalır, “maaşı değişen” sayılmaz (görülen ${f.p.mevcutNet})`);
    f = bir({}, { mevcutNet: 65000 });
    ok(f.p.mevcutNet === 65000 && f.maas.length === 1, 'maaş: İK değiştirdi → 65.000 ve listede');
    f = bir({ mevcutNet: 60000 }, { mevcutNet: 65000 });
    ok(f.p.mevcutNet === 65000 && f.maas.length === 1 && f.maas[0][1] === 60000, 'maaş: iki taraf da değiştirdi → İK (60.000 → 65.000 listede)');
    const ez = (a, b) => { bir(a, b); return J('ikFark({ personel: IKP, taban: TABAN }, {}).ezilen'); };
    ok(JSON.stringify(ez({ mevcutNet: 60000 }, { mevcutNet: 65000 }).map((x) => x.slice(1))) === JSON.stringify([['mevcut net maaş', '60.000', '65.000']]), 'ezilen değer: mevcut net maaş 60.000 → 65.000');
    ok(!ez({ mevcutNet: 60000 }, {}).length && !ez({}, { mevcutNet: 65000 }).length && !ez({ mevcutNet: 65000 }, { mevcutNet: 65000 }).length && !ez({ ekDers: 7 }, { ekDers: 9 }).length, 'tek taraf, aynı değer ve sorulan ders saati ezilen sayılmaz');
    ez({ mevcutNet: 60000 }, { mevcutNet: 65000 });
    ev(`IK_BEKLEYEN = { o: { okul: S.meta.okul, butceYili: S.meta.butceYili }, veri: { personel: IKP, taban: TABAN }, uy: [], secim: {} }; IK_BEKLEYEN.f = ikFark(IK_BEKLEYEN.veri, {});`);
    ok(/60\.000 → <b>65\.000/.test(ev('ikBekleyenHtml()')), 'onaydan önce özet kartında yazar');
    ev(`ACT['ik-uygula']()`); const liste = () => ev(`$('#ikEzilen') ? $('#ikEzilen').textContent : ''`);
    ok(/mevcut net maaş: 60\.000 → 65\.000/.test(liste()), 'aldıktan sonra Personel sayfasında durur');
    ev(`S = kayittanYukle(JSON.parse(JSON.stringify(S))); buildAll(); go('sonuc'); go('personel')`); ok(/65\.000/.test(liste()), 'çalışma kaydedilip yeniden açılınca da durur');
    ev(`$('#ikEzilen [data-act="ik-ezilen-tamam"]').click()`); ok(!liste() && !ev('S.ui.ikEzilen'), 'kullanıcı kapatınca kalkar');
    f = bir({ ad: 'Hayali Ayşe Düzeltilmiş' }, {});
    ok(f.p.ad === 'Hayali Ayşe Düzeltilmiş' && !f.adDuz.length, 'ad: ana çalışmanın düzeltmesi kalır');
    f = bir({ ekDers: 7, mevcutNet: 60000 }, {});
    ok(f.korunan === 2 && f.bos === true, 'özet: iki değer olduğu gibi kaldı, değişecek bir şey yok');
    ev(`IK_BEKLEYEN = { o: { okul: S.meta.okul, butceYili: S.meta.butceYili }, veri: { personel: IKP, taban: TABAN }, uy: [], secim: {} }; IK_BEKLEYEN.f = ikFark(IK_BEKLEYEN.veri, {});`);
    ok(/2 değer ana çalışmadaki hâliyle kalır/.test(ev('ikBekleyenHtml()')), 'özet kartında kaç değerin ana çalışmadaki hâliyle kaldığı yazar');
    ok(!errors.length, 'sayfa hatası yok ' + errors.slice(0, 2).join(' | '));
  } catch (x) { fail++; console.log('  ✗ hata', x.stack); }
  console.log(fail ? `\nBAŞARISIZ (${fail})` : '\nİK SAAT TESTİ GEÇTİ'); process.exit(fail ? 1 : 0);
}, 50);
function E0(g, k) { return !g || g[k] === undefined || g[k] === null || g[k] === '' ? null : g[k]; }
