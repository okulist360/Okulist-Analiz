// Norm kadro görev varsayılanları ve 25–29 sarı / 30+ kırmızı (karar 11.12.2026)
// renk kararı “25–29 sarı, 30+ kırmızı” (24 boyanmaz);
// kapsam “Kayıtlılar da”: görevin değişen alanlarının hepsi eski varsayılandaysa bir kez yeni değere çekilir, kurumun değiştirdiği göreve dokunulmaz.
// Elle: Rehber Öğretmen 628 öğrenci ÷ 250 = 2,51 → 3 kişi (yukarı yuvarlama); Hizmetli 36 şube ÷ 6 = 6 kişi (örnek veri; sayılar aşağıda hesaplanır).
const { JSDOM, VirtualConsole } = require('jsdom');
const fs = require('fs'), path = require('path');
const html = fs.readFileSync(path.join(__dirname, '..', 'web', 'Kayit_Ucreti_Planlama.html'), 'utf8');
const errors = [];
const vc = new VirtualConsole(); vc.on('jsdomError', (e) => errors.push('jsdomError: ' + (e.detail || e.message || e)));
const dom = new JSDOM(html, { runScripts: 'dangerously', pretendToBeVisual: true, url: 'http://localhost/', virtualConsole: vc });
const w = dom.window; w.confirm = () => true; w.alert = () => {};
const ev = (c) => w.eval(c), J = (c) => JSON.parse(ev(`JSON.stringify(${c})`));
let fail = 0; const ok = (c, m) => { if (!c) { fail++; console.log('  ✗', m); } else console.log('  ✓', m); };
const q = (s) => w.document.querySelector(s);
const YENI = {
  'Kurumsal İletişim Sorumlusu': ['Sabit', 1], 'Destek Hizmetleri Sorumlusu': ['Sabit', 1], 'Rehber Öğretmen': ['Öğrenci', 250],
  'Mali İşler Personeli': ['Öğrenci', 300], 'Kurumsal İletişim Personeli': ['Öğrenci', 400], 'Danışma Personeli / Sekreter': ['Öğrenci', 250],
  'Öğrenci İşleri / Memur': ['Sabit', 1], 'Hizmetli / Temizlik Personeli': ['Şube', 6], 'Güvenlik (Gece) Personeli': ['Sabit', 0],
  'Çay Ocağı Personeli': ['Sabit', 1], 'Bulaşık Personeli': ['Sabit', 1],
  'D. Eğitimi Öğretmeni Erkek': ['Öğrenci', 25], 'D. Eğitimi Öğretmeni Hanım': ['Öğrenci', 25],
};
const ESKI = {
  'Kurumsal İletişim Sorumlusu': ['Sabit', 0], 'Destek Hizmetleri Sorumlusu': ['Sabit', 0], 'Rehber Öğretmen': ['Öğrenci', 300],
  'Mali İşler Personeli': ['Sabit', 0], 'Kurumsal İletişim Personeli': ['Sabit', 0], 'Danışma Personeli / Sekreter': ['Sabit', 0],
  'Öğrenci İşleri / Memur': ['Sabit', 2], 'Hizmetli / Temizlik Personeli': ['Şube', 5], 'Güvenlik (Gece) Personeli': ['Sabit', 1],
  'Çay Ocağı Personeli': ['Sabit', 0], 'Bulaşık Personeli': ['Sabit', 0],
  'D. Eğitimi Öğretmeni Erkek': ['Ders saati', 20], 'D. Eğitimi Öğretmeni Hanım': ['Ders saati', 20],
};
const uyar = (G, T) => Object.keys(T).every((ad) => { const g = G.find((x) => x.ad === ad); return g && g.yontem === T[ad][0] && g.olcut === T[ad][1]; });
setTimeout(() => {
  ok(errors.length === 0, 'açılışta hata yok ' + JSON.stringify(errors.slice(0, 3)));
  const dg = (G) => G.filter((g) => /D\. Eğitimi Öğretmeni/.test(g.ad)).map((g) => g.dagitim).join(' / ');
  ok(uyar(J('DEFAULTS.norm.gorevler'), YENI) && ev('DEFAULTS.params.gorevSurum') === 2 && dg(J('DEFAULTS.norm.gorevler')) === 'Ortaokul erkek / Ortaokul erkek dışı',
    'yeni çalışma: 13 görev yeni varsayılanda (D. Eğitimi Öğrenci 25, dağıtım Ortaokul erkek / Ortaokul erkek dışı), gorevSurum 2');
  ev(`ACT.sample();`);
  ok(uyar(J('S.norm.gorevler'), YENI) && !q('#gorevMsg'), 'örnek veri: yeni varsayılanlar, not yok');
  // elle hesap: Öğrenci yöntemi = yukarı yuvarla(öğrenci ÷ ölçüt); Şube yöntemi = şube ÷ ölçüt
  const G = J('S.norm.gorevler'), i = (ad) => G.findIndex((g) => g.ad === ad);
  const ogr = ev('S.ogr.reduce((s, o, j) => s + R.og[j].R, 0)'), sube = ev(`R.norm.rows[${i('Hizmetli / Temizlik Personeli')}].H`) * 6;
  ok(ogr > 0 && ev(`R.norm.rows[${i('Rehber Öğretmen')}].H`) === Math.ceil(ogr / 250), `Rehber Öğretmen: ${ogr} öğrenci ÷ 250 → ${Math.ceil(ogr / 250)} kişi`);
  ok(ev(`R.norm.rows[${i('Mali İşler Personeli')}].H`) === Math.ceil(ogr / 300) && ev(`R.norm.rows[${i('Kurumsal İletişim Personeli')}].H`) === Math.ceil(ogr / 400),
    `Mali İşler Personeli ÷ 300 = ${Math.ceil(ogr / 300)}, Kurumsal İletişim Personeli ÷ 400 = ${Math.ceil(ogr / 400)}`);
  // D. Eğitimi “Öğrenciyi paylaştır” – elle: örnek veri anasınıfı 60, 1.–4. 4 × 67 = 268, 5.–8. 4 × 75 (kız 36, erkek 39)
  // Erkek = 4 × 39 = 156 ÷ 25 = 6,24 → 7; Hanım = 60 + 268 + 4 × 36 = 472 ÷ 25 = 18,88 → 19; toplam 26
  ok(ev(`R.norm.rows[${i('D. Eğitimi Öğretmeni Erkek')}].H`) === 7 && ev(`R.norm.rows[${i('D. Eğitimi Öğretmeni Hanım')}].H`) === 19,
    'D. Eğitimi: Erkek 156 ÷ 25 → 7, Hanım 472 ÷ 25 → 19 (toplam 26)');
  ok(J(`R.norm.rows[${i('D. Eğitimi Öğretmeni Erkek')}].pay`).join() === '0,0,1', 'Erkek öğretmen maliyeti yalnız ortaokula');
  ev(`S.ogr[6].kiz = null; touch();`);
  ok(ev(`R.norm.rows[${i('D. Eğitimi Öğretmeni Erkek')}].H`) === Math.ceil(117 / 25) && ev(`R.norm.rows[${i('D. Eğitimi Öğretmeni Hanım')}].H`) === Math.ceil(511 / 25),
    'kız sayısı boş sınıf (6.) bütünüyle Hanım satırına: Erkek 117 ÷ 25 → 5, Hanım 511 ÷ 25 → 21');
  ev(`S.params.cinsiyetAyri = 0; touch();`);
  ok(ev(`R.norm.rows[${i('D. Eğitimi Öğretmeni Erkek')}].H`) === 0 && ev(`R.norm.rows[${i('D. Eğitimi Öğretmeni Hanım')}].H`) === 26,
    'ayrım kapalıyken bütün öğrenciler Hanım satırına: 628 ÷ 25 → 26, Erkek 0');
  ev(`S.ogr[6].kiz = 36; S.params.cinsiyetAyri = 1; touch();`);
  ok(sube > 0 && Math.abs(ev(`R.norm.rows[${i('Hizmetli / Temizlik Personeli')}].H`) - sube / 6) < 1e-9, `Hizmetli: ${sube} şube ÷ 6`);
  // kayıtlı çalışma (gorevSurum yok): eski varsayılandaki görevler yeni değere; kurumun değiştirdiği (Rehber 280, Hizmetli 7) aynen
  const eski = J('S'); delete eski.params.gorevSurum;
  eski.norm.gorevler.forEach((g) => { if (ESKI[g.ad]) { g.yontem = ESKI[g.ad][0]; g.olcut = ESKI[g.ad][1]; if (/D\. Eğitimi Öğretmeni/.test(g.ad)) g.dagitim = 'Branş saatleri'; } });
  eski.norm.gorevler[i('Rehber Öğretmen')].olcut = 280; eski.norm.gorevler[i('Hizmetli / Temizlik Personeli')].olcut = 7;
  ev(`loadObj(${JSON.stringify(eski)}); go('baslangic')`);
  const S2 = J('S.norm.gorevler'), beklenen = Object.assign({}, YENI, { 'Rehber Öğretmen': ['Öğrenci', 280], 'Hizmetli / Temizlik Personeli': ['Şube', 7] });
  ok(uyar(S2, beklenen), 'kayıtlı: eski varsayılandaki 11 görev yeni değerde (D. Eğitimi dağıtımıyla); kurumun yazdığı Rehber 280 ve Hizmetli 7 değişmedi');
  ok(dg(J('S.norm.gorevler')) === 'Ortaokul erkek / Ortaokul erkek dışı', 'kayıtlı: D. Eğitimi dağıtımı Ortaokul erkek / Ortaokul erkek dışı');
  const msg = q('#gorevMsg') ? q('#gorevMsg').textContent : '';
  ok(ev('S.params.gorevSurum') === 2 && msg.indexOf('Mali İşler Personeli') >= 0 && msg.indexOf('Rehber') < 0 && msg.indexOf('Hizmetli') < 0,
    'Başlangıç’ta değişen görevlerin adıyla not (değişmeyenler yok); gorevSurum 2');
  // bir kez: kurum sonradan eski değeri bilerek yazarsa yeniden çekilmez
  ev(`S.norm.gorevler[${i('Çay Ocağı Personeli')}].olcut = 0; touch();`);
  ev(`loadObj(${JSON.stringify(J('S'))}); go('baslangic')`);
  ok(ev(`S.norm.gorevler[${i('Çay Ocağı Personeli')}].olcut`) === 0 && !q('#gorevMsg'), 'sonradan yazılan 0 korunur, not çıkmaz');
  // renk: 24 boyanmaz, 25 ve 29 sarı, 30 ve 31 kırmızı
  const ds = G.map((g, k) => [k, g]).filter(([, g]) => g.yontem === 'Ders saati' && !/D\. Eğitimi Öğretmeni/.test(g.ad)).map(([k]) => k);
  const deger = [24, 25, 29, 30, 31];
  ev(`${JSON.stringify(deger)}.forEach((v, k) => { S.norm.gorevler[${JSON.stringify(ds)}[k]].olcut = v; }); touch(); go('norm')`);
  const td = (k) => q(`[data-path="norm.gorevler.${ds[k]}.olcut"]`).closest('td');
  const renk = deger.map((v, k) => (td(k).classList.contains('nk-30') ? 'kırmızı' : (td(k).classList.contains('nk-24') ? 'sarı' : 'yok')));
  ok(JSON.stringify(renk) === JSON.stringify(['yok', 'sarı', 'sarı', 'kırmızı', 'kırmızı']), `24 / 25 / 29 / 30 / 31 → ${renk.join(', ')}`);
  ok(td(3).title === 'Haftalık 30 saat ve üzeri' && td(1).title === 'Haftalık 24 saatin üzerinde' && td(0).title === '', 'ipucu metinleri');
  ev(`go('baslangic')`);
  const bas = q('#view') ? q('#view').textContent : w.document.body.textContent;
  ok(bas.indexOf('ölçütü 30 ve üzerinde: ') >= 0, 'Başlangıç: “30 ve üzerinde” satırı (30 dahil)');
  ok(errors.length === 0, 'hata yok ' + JSON.stringify(errors.slice(0, 3)));
  console.log(fail ? `\n${fail} HATA` : '\nGÖREV VARSAYILANLARI TESTLERİ GEÇTİ');
  process.exit(fail ? 1 : 0);
}, 300);
