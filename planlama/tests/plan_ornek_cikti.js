// Örnek veriyle planlamanın gerçek “Planı indir” çıktısını (planVerisi) yazdırır – program testleri bu çıktıyı
// Bütçe – Gerçekleşen'in plan_oku / plan_kaydet işlevlerinde sınar (11.12.2026: gelir.sinif sınıf satırları V.1.0'dan beri reddediliyordu).
// Kullanım: node plan_ornek_cikti.js [planlama HTML yolu] [örnek veriye uygulanacak kod]
const { JSDOM, VirtualConsole } = require('jsdom');
const fs = require('fs'), path = require('path');
const dosya = process.argv[2] || path.join(__dirname, '..', 'web', 'Kayit_Ucreti_Planlama.html');
const dom = new JSDOM(fs.readFileSync(dosya, 'utf8'), { runScripts: 'dangerously', pretendToBeVisual: true, url: 'http://localhost/', virtualConsole: new VirtualConsole() });
setTimeout(() => {
  const w = dom.window; w.confirm = () => true; w.alert = () => {};
  w.eval('ACT.sample()'); if (process.argv[3]) w.eval(process.argv[3] + ';touch()');
  process.stdout.write(w.eval('JSON.stringify(planVerisi(S, R))'));
  process.exit(0);
}, 300);
