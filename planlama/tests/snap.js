const { JSDOM, VirtualConsole } = require('jsdom');
const fs = require('fs');
const html = fs.readFileSync(require('path').join(__dirname, '..', 'web', 'Kayit_Ucreti_Planlama.html'), 'utf8');
const dom = new JSDOM(html, { runScripts: 'dangerously', pretendToBeVisual: true, url: 'http://localhost/', virtualConsole: new VirtualConsole() });
const w = dom.window; w.confirm = () => true;
const ev = (c) => w.eval(c);
setTimeout(() => {
  ev(`ACT.sample()`);
  // örnek: tavanı kısıtlayan bir senaryo da göster (Etüt ve Yemek dengelemesi görünsün)
  const ids = ['ogrenci', 'baslangic'];
  const css = `<style>html,body{height:auto!important;background:#fff} #app{display:block!important;height:auto!important} #nav{width:100%!important;min-width:0!important;flex-direction:row;display:flex;flex-wrap:wrap;height:auto} #nav .foot,#nav .grp{display:none} main{display:block!important} #views{overflow:visible!important;padding:14px} .tw{overflow:visible!important;max-height:none!important} @page{size:1500px 1050px;margin:0}</style>`;
  ids.forEach((id) => {
    ev(`go('${id}')`);
    let out = w.document.documentElement.outerHTML.replace(/<script[\s\S]*?<\/script>/g, '');
    out = out.replace('</head>', css + '</head>');
    fs.mkdirSync(require('path').join(__dirname, 'out'), { recursive: true }); fs.writeFileSync(require('path').join(__dirname, 'out', `snap_${id}.html`), out);
  });
  console.log('snap tamam'); process.exit(0);
}, 400);
