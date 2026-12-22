// Video listesi videolar.json'dan tazelenir (site yayındayken). Dosya okunamazsa sayfadaki hazır liste kalır.
(function () {
  var liste = document.getElementById('video-listesi');
  if (!liste || location.protocol === 'file:' || !window.fetch) return;
  function guvenli(adres) { return /^https:\/\/(www\.)?(youtube\.com|youtu\.be)\//.test(adres || ''); }
  fetch('videolar.json', { cache: 'no-cache' }).then(function (y) { return y.ok ? y.json() : null; }).then(function (v) {
    if (!Array.isArray(v) || !v.length) return;
    liste.textContent = '';
    var hazir = 0;
    v.forEach(function (k) {
      var li = document.createElement('li'), no = document.createElement('span'), ad, durum = document.createElement('span');
      no.className = 'vno'; no.textContent = k.no;
      if (guvenli(k.youtube)) {
        ad = document.createElement('a'); ad.href = k.youtube; ad.rel = 'noopener'; ad.target = '_blank';
        durum.className = 'vdurum var'; durum.textContent = 'YouTube’da izle'; hazir++;
      } else {
        ad = document.createElement('span');
        durum.className = 'vdurum'; durum.textContent = 'yakında';
      }
      ad.className = 'vad'; ad.textContent = k.baslik;
      li.appendChild(no); li.appendChild(ad); li.appendChild(durum); liste.appendChild(li);
    });
    var not = document.getElementById('video-notu');
    if (not && hazir) not.textContent = hazir === v.length ? 'Videolar YouTube’da açılır.' : 'Hazır olan videolar YouTube’da açılır; kalanlar yakında.';
  }).catch(function () {});
})();
// “Metni kopyala”: yalnız panoya yazar; ağ çağrısı yok. Betik kapalıysa düğme görünmez, metin elle seçilir.
(function () {
  var dugme = document.getElementById('kayit-kopyala'), kutu = document.getElementById('kayit-sablon'), durum = document.getElementById('kayit-kopya-durum');
  if (!dugme || !kutu) return;
  dugme.hidden = false;
  function bildir(tamam) { if (durum) durum.textContent = tamam ? 'Kopyalandı.' : 'Kopyalanamadı; metni seçip kopyalayın.'; }
  function eskiYol() {
    var secim = window.getSelection(), alan = document.createRange(), tamam = false;
    alan.selectNodeContents(kutu); secim.removeAllRanges(); secim.addRange(alan);
    try { tamam = document.execCommand('copy'); } catch (h) {}
    bildir(tamam);
  }
  dugme.addEventListener('click', function () {
    if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(kutu.textContent).then(function () { bildir(true); }, eskiYol);
    else eskiYol();
  });
})();
