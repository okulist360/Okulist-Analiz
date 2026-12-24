"""Faturanın görüntüsü: e-Fatura XML'ine gömülü görünüm şablonu (XSLT) uygulanarak e-Fatura portalındaki
biçimiyle gösterilir.

Program XML'in kopyasını tutmaz; faturalar tablosundaki `dosya_adi` (klasörden okunduysa tam yol, ZIP içiyse
"zip yolu › içteki ad") ile dosya her seferinde yerinden okunur. Dosya taşınmışsa Ayarlar'daki "fatura klasörü"
içinde aynı adla aranır. Dosya yoksa ya da şablon uygulanamazsa çağıran taraf sade görünümü gösterir.

Güvenlik: şablon dışarıdan gelir ve güvenilmez sayılır. Üç kat koruma: (1) lxml'in XSLT erişim denetimi her şeyi
kapatır (dosya okuma / yazma, ağ); (2) çıktı temizlenir (betik, olay, javascript:, dış kaynaklar); (3) görüntü betik
çalıştırmayan, dış adreslere kapalı, yalıtılmış bir çerçevede gösterilir. Sade görünüm de aynı sarmaldan geçer.
"""
import base64
import functools
import html
import io
import re
import subprocess
import sys
import zipfile
from pathlib import Path

from lxml import etree
from lxml import html as lhtml

if __name__ != "__main__":          # şablon süreci (en altta) yalnız lxml kullanır: hızlı açılsın, veritabanı katmanını yüklemesin
    import fatura_parser
    import veritabani as vt

AYIRAC = " › "
NS = {"cac": "urn:oasis:names:specification:ubl:schema:xsd:CommonAggregateComponents-2",
      "cbc": "urn:oasis:names:specification:ubl:schema:xsd:CommonBasicComponents-2"}
INV = "{urn:oasis:names:specification:ubl:schema:xsd:Invoice-2}Invoice"
_PARSER = etree.XMLParser(recover=True, huge_tree=True, resolve_entities=False, no_network=True)
_ERISIM = etree.XSLTAccessControl.DENY_ALL


class GorunumYok(Exception):
    """Fatura görüntüsü üretilemedi; ileti kullanıcıya gösterilir."""


@functools.lru_cache(maxsize=8)
def _klasor_dizini(klasor):
    """Fatura klasöründeki XML / UBL / ZIP dosyaları: {küçük harfli ad: yol}."""
    dizin = {}
    for p in Path(klasor).rglob("*"):
        if p.is_file() and fatura_parser.okunur_dosya_mi(p.name):
            dizin.setdefault(p.name.lower(), p)
    return dizin


def dosya_bul(con, dosya_adi):
    """(dış dosyanın yolu, ZIP içindeki adlar) ya da GorunumYok."""
    if not vt.tam_yol_mu(dosya_adi):
        raise GorunumYok("Bu fatura dosya sürüklenerek yüklendiği için dosyanın yeri bilinmiyor. Faturanın "
                         "bulunduğu klasörü “Fatura yükle › Klasörden oku” ile bir kez okutun.")
    parcalar = dosya_adi.split(AYIRAC)
    dis = Path(parcalar[0])
    if not dis.is_file():
        klasor = vt.ayar_oku(con, "fatura_klasoru")
        bulunan = None
        if klasor and Path(klasor).is_dir():
            bulunan = _klasor_dizini(klasor).get(dis.name.lower())
            if bulunan is None:          # klasör sonradan değişmiş olabilir: bir kez yeniden tara
                _klasor_dizini.cache_clear()
                bulunan = _klasor_dizini(klasor).get(dis.name.lower())
        if bulunan is None:
            raise GorunumYok(f"XML dosyası bulunamadı (taşınmış ya da silinmiş olabilir): {dis.name}. Dosyalar "
                             "başka bir klasöre taşındıysa Ayarlar › Fatura klasörü’nden yeni yeri gösterin.")
        dis = bulunan
    return dis, parcalar[1:]


def xml_oku(dis, ic_adlar):
    veri = dis.read_bytes()
    for ad in ic_adlar:
        try:
            with zipfile.ZipFile(io.BytesIO(veri)) as z:
                veri = z.read(ad)
        except (zipfile.BadZipFile, KeyError):
            raise GorunumYok(f"ZIP dosyasının içinde fatura bulunamadı: {dis.name} › {ad}")
    return veri


def _fatura_elemani(veri, uuid):
    kok = etree.fromstring(veri, parser=_PARSER)
    if kok is None:
        raise GorunumYok("XML dosyası okunamadı.")
    faturalar = list(kok.iter(INV))
    for f in faturalar:
        u = f.find("cbc:UUID", NS)
        if u is not None and (u.text or "").strip() == uuid:
            return f
    if len(faturalar) == 1:
        return faturalar[0]
    raise GorunumYok("Dosyadaki faturalar arasında bu fatura bulunamadı.")


def _sablon(fatura):
    """Faturaya gömülü XSLT (base64) ya da None."""
    for nesne in fatura.iterfind("cac:AdditionalDocumentReference/cac:Attachment/cbc:EmbeddedDocumentBinaryObject",
                                 NS):
        ad = (nesne.get("filename") or "").lower()
        tur = (nesne.get("mimeCode") or "").lower()
        if not (ad.endswith((".xsl", ".xslt")) or "xsl" in tur or (not ad and not tur)):
            continue
        try:
            icerik = base64.b64decode("".join((nesne.text or "").split()))
        except (ValueError, TypeError):
            continue
        if b"stylesheet" in icerik[:2000] or b"transform" in icerik[:2000]:
            return icerik
    return None


_ATILAN = ("script", "iframe", "frame", "frameset", "object", "embed", "applet", "link", "meta", "base", "noscript")
_ZARARLI = ("javascript:", "vbscript:", "data:text/html", "data:application")
_DIS = ("http:", "https:", "//", "ftp:")
_ADRES_OZ = ("href", "src", "action", "formaction", "background", "poster", "data", "srcset", "ping", "longdesc")
_STIL_DIS = re.compile(r"url\(\s*['\"]?(?!data:)[^)]*\)|@import[^;]*;?|expression\s*\(", re.I)
CSP = "default-src 'none'; img-src data:; style-src 'unsafe-inline'; font-src data:"


def _belgeleri_birlestir(cikti):
    """Bazı firma şablonları art arda birden çok <html>…</html> üretir (ör. üst bilgi bir belgede, kalemler ve toplamlar
    ötekinde); tarayıcı hepsini gösterir ama ayrıştırıcı ilk </html>'de durur. Belgelerin gövdeleri tek gövdede, stilleri tek
    başlıkta birleştirilir."""
    parcalar = [p for p in re.split(r"(?i)</html\s*>", cikti) if p.strip()]
    belge = lhtml.document_fromstring(parcalar[0] if parcalar else cikti)
    if len(parcalar) < 2:
        return belge
    govde, bas = belge.body, belge.find("head")
    for p in parcalar[1:]:
        if not re.search(r"(?i)<(html|body|table|div|p|span)\b", p):
            continue
        ek = lhtml.document_fromstring(p)
        ek_bas = ek.find("head")
        if ek_bas is not None and bas is not None:
            for el in list(ek_bas):
                if isinstance(el.tag, str) and el.tag.lower() in ("style", "link"):
                    bas.append(el)
        ek_govde = ek.find("body")
        if ek_govde is not None:
            if ek_govde.text and ek_govde.text.strip():
                d = lhtml.Element("div")
                d.text = ek_govde.text
                govde.append(d)
            for el in list(ek_govde):
                govde.append(el)
    return belge


def _temizle(cikti):
    """Şablon çıktısını zararsızlaştırır (savunmanın birinci katı; ikincisi betiksiz, yalıtılmış çerçevedir):
    betik taşıyabilen etiketler, olay öznitelikleri, javascript: / vbscript: adresleri (araya boşluk / sekme konmuş
    olsa da), dış adresten yüklenen resim ve stiller silinir; sayfaya dış adreslere kapalı bir içerik kuralı eklenir.
    Tıklanınca gidilen dış bağlantılar (<a href="https://…">) kalır."""
    belge = _belgeleri_birlestir(cikti)
    for el in list(belge.iter()):
        if isinstance(el.tag, str) and el.tag.split("}")[-1].lower() in _ATILAN:
            el.drop_tree()
    for el in belge.iter():
        if not isinstance(el.tag, str):
            continue
        etiket = el.tag.split("}")[-1].lower()
        for ad in list(el.attrib):
            kisa = ad.split("}")[-1].split(":")[-1].lower()
            deger = "".join(k for k in el.attrib[ad] if ord(k) > 32).lower()       # boşluk, sekme, satır sonu atılır
            if kisa.startswith("on") or deger.startswith(_ZARARLI):
                del el.attrib[ad]
            elif kisa in _ADRES_OZ and deger.startswith(_DIS) and not (etiket == "a" and kisa == "href"):
                del el.attrib[ad]                                                  # dış adresten yüklenen kaynak
            elif kisa == "style":
                el.attrib[ad] = _STIL_DIS.sub("none", el.attrib[ad])
        if etiket == "style" and el.text:
            el.text = _STIL_DIS.sub("", el.text)
    bas = belge.find("head")
    if bas is None:
        bas = etree.SubElement(belge, "head")
        belge.insert(0, bas)
    kural = etree.Element("meta")
    kural.set("http-equiv", "Content-Security-Policy")
    kural.set("content", CSP)
    bas.insert(0, kural)
    return lhtml.tostring(belge, encoding="unicode", doctype="<!DOCTYPE html>")


SABLON_SURESI = 15          # saniye


def _donustur(sablon, fatura):
    return str(etree.XSLT(etree.fromstring(sablon, parser=_PARSER), access_control=_ERISIM)(etree.ElementTree(etree.fromstring(fatura))))


def _sablonu_uygula(sablon, fatura):
    """Şablon faturayla dışarıdan gelir; sonsuz döngüye giren şablon programı (herkesin oturumunu) kilitlemesin diye ayrı süreçte ve süre
    sınırıyla uygulanır (S6). Ayrı süreç yalnız bu dosyayı çalıştırır, veritabanına dokunmaz."""
    sablon = sablon if isinstance(sablon, bytes) else str(sablon).encode("utf-8")
    try:
        s = subprocess.run([sys.executable, "-E", "-s", str(Path(__file__).resolve()), "--donustur"], timeout=SABLON_SURESI, capture_output=True,
                           input=len(sablon).to_bytes(8, "big") + sablon + fatura, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except subprocess.TimeoutExpired:
        raise GorunumYok(f"Faturanın görünüm şablonu {SABLON_SURESI} saniyede tamamlanmadı; şablon bozuk olabilir.")
    except OSError as e:
        raise GorunumYok(f"Faturanın görünüm şablonu çalıştırılamadı ({str(e)[:120]}).")
    if s.returncode:
        raise GorunumYok(f"Faturanın görünüm şablonu uygulanamadı ({s.stderr.decode('utf-8', 'replace').strip()[:120]}).")
    return s.stdout.decode("utf-8")


def gorunum(con, uuid):
    """Faturanın kendi şablonuyla HTML görüntüsü. Olmuyorsa GorunumYok."""
    satir = con.execute("SELECT dosya_adi FROM faturalar WHERE uuid = ?", [uuid]).fetchone()
    if satir is None:
        raise GorunumYok("Fatura bulunamadı.")
    dis, ic = dosya_bul(con, satir[0])
    fatura = _fatura_elemani(xml_oku(dis, ic), uuid)
    sablon = _sablon(fatura)
    if sablon is None:
        raise GorunumYok("Bu faturanın XML dosyasında görünüm şablonu yok.")
    cikti = _sablonu_uygula(sablon, etree.tostring(fatura))
    if len(cikti.strip()) < 50:
        raise GorunumYok("Faturanın görünüm şablonu boş bir sayfa üretti.")
    return _temizle(cikti)


# Görüntü, programın kendi küçük sayfasının içinde YALITILMIŞ bir çerçevede gösterilir: çerçevede betik çalışmaz
# (sandbox'ta allow-scripts yok), form gönderilemez, üst pencereye dokunulamaz; dış adresten kaynak yüklenemez (CSP).
# Yazdırma düğmesi ve pencereyi faturanın genişliğine sığdırma, dıştaki (programa ait) betikle yapılır.
_SARMAL = """<!DOCTYPE html><html><head><meta charset="utf-8"><style>
html,body{margin:0;padding:0;background:#fff}
.mab-yazdir{position:sticky;top:0;text-align:right;padding:6px;background:#fff;z-index:9;font-family:sans-serif;box-sizing:border-box}
.mab-yazdir button{padding:6px 14px;border:1px solid #888;border-radius:6px;background:#f4f6f8;cursor:pointer}
iframe{border:0;width:100%;display:block}
</style></head><body>
<div class="mab-yazdir"><button id="mab-yazdir-dugme">Yazdır / PDF olarak kaydet</button></div>
<iframe id="mab-fatura" sandbox="allow-same-origin allow-modals" srcdoc="__FATURA__"></iframe>
<script>
(function () {
  var SIGDIR = __SIGDIR__, cerceve = document.getElementById('mab-fatura'), bar = document.querySelector('.mab-yazdir');
  document.getElementById('mab-yazdir-dugme').addEventListener('click', function () {
    try { cerceve.contentWindow.focus(); cerceve.contentWindow.print(); } catch (e) { window.print(); }
  });
  // Faturanın gerçek sol ve sağ kenarı: yazıların, resimlerin ve sayfayı boydan boya kaplamayan tablo / kutuların
  // kenarları; görünmeyen ögeler (ör. karekod verisi) ve tam genişlikli kaplar ölçüme girmez.
  window.__faturaKenarlari = function () {
    var d = cerceve.contentDocument, w = cerceve.contentWindow;
    if (!d || !d.body) return null;
    var sol = Infinity, sag = 0, tam = d.documentElement.clientWidth * 0.97;
    function al(r) { if (r.width > 0) { if (r.right > sag) sag = r.right; if (r.left < sol) sol = r.left; } }
    function gizli(el) { var c = el && w.getComputedStyle(el);
      return !c || c.visibility === 'hidden' || c.display === 'none' || parseFloat(c.opacity) === 0; }
    var y = d.createTreeWalker(d.body, NodeFilter.SHOW_TEXT), n, r, q, i;
    while ((n = y.nextNode())) {
      if (!n.textContent.trim() || gizli(n.parentElement)) continue;
      r = d.createRange(); r.selectNodeContents(n); q = r.getClientRects();
      for (i = 0; i < q.length; i++) al(q[i]);
    }
    Array.prototype.forEach.call(d.body.querySelectorAll('img,svg,canvas,table,div,p,hr'), function (el) {
      if (gizli(el)) return;
      var b = el.getBoundingClientRect();
      if (b.width > 0 && b.height > 0 && b.width < tam && b.right < tam) al(b);
    });
    return sag > 0 ? [Math.max(0, Math.floor(sol)), Math.ceil(sag)] : null;
  };
  // Ölçüm pencerenin o anki genişliğine bağlı olmasın diye çerçeve ölçüm sırasında sabit genişliğe alınır;
  // sonra faturanın kendi genişliğinden dar olamayacak biçimde serbest bırakılır.
  var OLCUM_GENISLIGI = 1000, olcu = null, ekDuzeltme = false;
  function olc() {
    cerceve.style.minWidth = '0'; cerceve.style.width = OLCUM_GENISLIGI + 'px';
    var k = window.__faturaKenarlari();
    cerceve.style.width = '100%';
    if (!k || k[1] - k[0] < 120) { olcu = null; return null; }
    var ic = (k[1] - k[0]) + 2 * Math.min(k[0], 24);
    cerceve.style.minWidth = ic + 'px';
    olcu = { ic: ic, gen: ic + 16 };
    return olcu;
  }
  window.__faturaGenisligi = function () { var o = olc(); return o ? o.gen : 0; };
  function yerlestir() {
    var d = cerceve.contentDocument; if (!d || !d.documentElement) return;
    cerceve.style.height = Math.max(d.documentElement.scrollHeight, d.body ? d.body.scrollHeight : 0) + 'px';
    if (olcu) bar.style.width = Math.min(olcu.ic, Math.max(document.documentElement.clientWidth, 200)) + 'px';
  }
  // Pencerenin iç genişliği hedefe gelene kadar adım adım ayarlanır (tarayıcı yakınlaştırması ya da ekran
  // ölçeği yüzünden tek seferde tutmayabilir); her adımda bir öncekinin gerçek etkisine bakılır.
  function ayarla(hedef, deneme, onceki) {
    var ust = window.top, simdi = ust.innerWidth, fark = hedef - simdi;
    if (Math.abs(fark) <= 12 || deneme >= 5) {
      // Pencere hedefe geldi ama fatura yine sığmıyorsa (kenar boşlukları beklenenden genişse) eksiği kadar genişlet.
      var eksik = olcu ? olcu.ic - document.documentElement.clientWidth : 0;
      if (eksik > 4 && !ekDuzeltme && hedef + eksik + 6 <= screen.availWidth) {
        ekDuzeltme = true; ayarla(hedef + eksik + 6, 0, null); return;
      }
      try { ust.moveTo(Math.max(0, Math.round((screen.availWidth - ust.outerWidth) / 2)), ust.screenY); } catch (e) {}
      setTimeout(yerlestir, 300); return;
    }
    var oran = 1;
    if (onceki) {
      var degisim = simdi - onceki.ic;
      if (!degisim) { setTimeout(yerlestir, 300); return; }          // pencere boyutlandırılamıyor
      oran = Math.max(0.25, Math.min(4, onceki.oran * onceki.uygulanan / degisim));
    }
    var d = Math.round(fark * oran);
    try { ust.resizeBy(d, 0); } catch (e) { return; }
    setTimeout(function () { ayarla(hedef, deneme + 1, { ic: simdi, uygulanan: fark, oran: oran }); }, 250);
  }
  var olcumDenemesi = 0, bitti = false;
  function sigdir() {
    if (bitti) return;
    var o = olc();
    if (!o) { if (olcumDenemesi++ < 12) setTimeout(sigdir, 300); return; }   // sayfa henüz görünür değil
    bitti = true;
    yerlestir();
    if (!SIGDIR) return;
    try {
      var hedef = Math.max(420, Math.min(o.gen + 46, screen.availWidth - 20));
      ayarla(hedef, 0, null);
    } catch (e) { /* boyutlandırılamazsa görüntü yine açılır */ }
  }
  window.addEventListener('resize', function () { setTimeout(yerlestir, 100); });
  cerceve.addEventListener('load', function () { setTimeout(sigdir, 60); });
  if (cerceve.contentDocument && cerceve.contentDocument.readyState === 'complete') setTimeout(sigdir, 60);
})();
</script></body></html>"""


def yazdirma_dugmesi_ekle(sayfa, sigdir=False):
    """Temizlenmiş fatura sayfasını, yazdırma düğmeli ve yalıtılmış çerçeveli sarmalın içine koyar.
    sigdir: sağ tıkla açılan pencereyi faturanın genişliğine göre daralt."""
    return _SARMAL.replace("__SIGDIR__", "true" if sigdir else "false").replace("__FATURA__", html.escape(sayfa, quote=True))


_TIPLER = {"SATIS": "Satış", "IADE": "İade", "TEVKIFAT": "Tevkifat", "ISTISNA": "İstisna", "OZELMATRAH": "Özel matrah", "IHRACKAYITLI": "İhraç kayıtlı"}
_SENARYOLAR = {"TEMELFATURA": "Temel fatura", "TICARIFATURA": "Ticari fatura", "EARSIVFATURA": "e-Arşiv fatura", "KAMU": "Kamu"}
_PARALAR = {"TRY": "TL", "TRL": "TL"}


def sade_gorunum(con, uuid):
    """Şablon yoksa ya da açılmıyorsa veri tabanındaki bilgilerle basit fatura görünümü."""
    b = con.execute(
        "SELECT f.fatura_no, f.tarih, COALESCE(sa.unvan, f.satici_unvan), f.satici_vkn, f.alici_unvan, f.tip, "
        "f.senaryo, f.para_birimi, f.kdv_haric, f.kdv, f.kdv_dahil, f.odenecek FROM faturalar f "
        "LEFT JOIN saticilar sa ON sa.vkn = f.satici_vkn WHERE f.uuid = ?", [uuid]).fetchone()
    if b is None:
        return "<p>Fatura bulunamadı.</p>"
    no, tarih, firma, vkn, alici, tip, senaryo, para, kh, kdv, kd, od = b
    tip, senaryo, para = _TIPLER.get(tip, tip), _SENARYOLAR.get(senaryo, senaryo), _PARALAR.get(para, para)          # R-57: ham kod yerine okunur ad
    tarih = f"{tarih[8:10]}.{tarih[5:7]}.{tarih[:4]}" if tarih and re.match(r"\d{4}-\d\d-\d\d", tarih) else tarih
    e = lambda x: html.escape(str(x if x is not None else ""))
    s = lambda v: "" if v is None else f"{v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    satirlar = con.execute("SELECT sira, mal_adi, miktar, birim_adi, birim_fiyat, kdv_orani, satir_tutari "
                           "FROM satirlar WHERE fatura_uuid = ? ORDER BY sira", [uuid]).fetchall()
    govde = "".join(f"<tr><td>{r[0]}</td><td>{e(r[1])}</td><td class=s>{s(r[2])} {e(r[3])}</td>"
                    f"<td class=s>{s(r[4])}</td><td class=s>{'' if r[5] is None else '%' + e(f'{r[5]:g}')}</td>"
                    f"<td class=s>{s(r[6])}</td></tr>" for r in satirlar)
    return (f"<!DOCTYPE html><html><head><meta charset='utf-8'><style>body{{font-family:Arial,sans-serif;"
            f"font-size:13px;margin:24px;max-width:800px}}table{{border-collapse:collapse;width:100%}}td,th{{border:1px solid #bbb;"
            f"padding:4px 6px}}.s{{text-align:right}}h2{{margin:0 0 4px}}</style></head><body>"
            f"<h2>{e(firma)}</h2><div>VKN/TCKN: {e(vkn)}</div><hr>"
            f"<div><b>Fatura no:</b> {e(no)} &nbsp; <b>Tarih:</b> {e(tarih)} &nbsp; <b>Tip:</b> {e(tip)} &nbsp; "
            f"<b>Senaryo:</b> {e(senaryo)}</div><div><b>Alıcı:</b> {e(alici)}</div><br>"
            f"<table><tr><th>Sıra</th><th>Mal / Hizmet</th><th>Miktar</th><th>Birim fiyat</th><th>KDV</th>"
            f"<th>Tutar</th></tr>{govde}</table><br><table style='width:auto;margin-left:auto'>"
            f"<tr><td>KDV hariç</td><td class=s>{s(kh)} {e(para)}</td></tr><tr><td>KDV</td><td class=s>{s(kdv)} "
            f"{e(para)}</td></tr><tr><td>KDV dahil</td><td class=s>{s(kd)} {e(para)}</td></tr><tr><td><b>Ödenecek"
            f"</b></td><td class=s><b>{s(od)} {e(para)}</b></td></tr></table>"
            f"<p style='color:#777;font-size:11px'>Programın sade görünümü (faturanın kendi şablonu "
            f"kullanılamadı).</p></body></html>")

if __name__ == "__main__" and "--donustur" in sys.argv:
    _g = sys.stdin.buffer.read()
    _n = int.from_bytes(_g[:8], "big")
    try:
        sys.stdout.buffer.write(_donustur(_g[8:8 + _n], _g[8 + _n:]).encode("utf-8"))
    except Exception as _e:  # noqa: BLE001 – ileti ana sürece hata çıkışından gider
        sys.stderr.buffer.write(str(_e).encode("utf-8", "replace"))
        sys.exit(2)
