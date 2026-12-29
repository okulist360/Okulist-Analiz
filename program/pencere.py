"""Okulist programını kendi penceresinde açar.

Program bir "yerel web uygulaması"dır: hesapları bu bilgisayarda çalışan küçük bir
sunucu yapar, ekranı ise bir tarayıcı motoru çizer. Bu başlatıcı sunucuyu arka planda
(konsol penceresi olmadan) çalıştırır ve ekranı adres çubuğu, sekme ve yer imi olmayan
ayrı bir uygulama penceresinde gösterir. Pencere kapatılınca sunucu da kapanır.

Pencere için bilgisayarda kurulu Microsoft Edge (ya da Chrome) kullanılır; ikisi de
yoksa program varsayılan tarayıcıda açılır.
"""

import os
import re
import subprocess
import sys
import time
import urllib.request
import webbrowser
from pathlib import Path

KLASOR = Path(__file__).resolve().parent
PORT = 8765
ADRES = f"http://localhost:{PORT}"
PENCERE_PROFILI = KLASOR / "veri" / "pencere"   # pencerenin kendi ayar klasörü
GUNLUK = KLASOR / "veri" / "program.log"


def gunluk_dondur(en_cok=5 * 1024 * 1024, adet=3):
    """program.log 5 MB'ı aşınca program.log.1 … .3 olarak döndürülür (22.11.2026: sınırsız büyümesin)."""
    try:
        if GUNLUK.exists() and GUNLUK.stat().st_size > en_cok:
            for i in range(adet, 0, -1):
                eski = GUNLUK.with_name(f"program.log.{i}")
                onceki = GUNLUK.with_name(f"program.log.{i - 1}") if i > 1 else GUNLUK
                if onceki.exists():
                    if eski.exists():
                        eski.unlink()
                    onceki.rename(eski)
    except OSError:
        pass
GIZLI = 0x08000000 if os.name == "nt" else 0     # CREATE_NO_WINDOW
# Paketle gelen Python yalıtılmış çalışır (28.11.2026): -E → PYTHONPATH / PYTHONHOME gibi ortam değişkenleri,
# -s → kullanıcının kendi site-packages klasörü yok sayılır. Bilgisayarda başka bir Python kuruluysa onun paketleri programa karışmaz.
PY_YALITIM = ["-E", "-s"]
KILIT_ADI = "baslatici.kilit"
KILIT_BEKLEME = 300          # sn: başka bir başlatıcı açılış / güncelleme yaparken en çok bu kadar beklenir
ACILIS_BEKLEME = 60          # sn: başlatılan sunucunun yanıt vermesi en çok bu kadar beklenir
KIMLIK_DOSYASI = "kurulum_kimligi.txt"
HATA_BASLIGI = "Okulist"
YAZILAMAZ = ("Program bu klasörde çalışamıyor, çünkü klasöre yazılamıyor.\n\nKlasör: {klasor}\n\n"
             "Program kayıtlarını kendi klasörünün içinde (program\\veri) tutar. Program klasörünü yazabildiğiniz bir yere taşıyın – "
             "örneğin Belgeler klasörüne ya da D:\\ sürücüsüne – ve oradan yeniden açın. “Program Files”, salt okunur klasörler ve "
             "yazma izniniz olmayan ağ klasörleri uygun değildir.\n\nAyrıntı: {ayrinti}")
YABANCI_SUNUCU = ("Bu bilgisayarda programın BAŞKA bir klasöre kurulmuş kopyası şu anda açık.\n\n"
                  "İki kopya aynı anda çalışamaz; açılsaydı girdiğiniz bilgiler öbür kopyanın verisine yazılırdı. Bu yüzden program "
                  "açılmadı.\n\nÖnce açık olan programı (ya da sunucu penceresini) kapatın, sonra bunu yeniden açın.\n\nBu kopyanın klasörü: {klasor}")


def hata_kutusu(baslik, metin):
    """Konsol olmadan (pythonw) çalışırken kullanıcıya ileti: önce Windows'un kendi ileti kutusu, olmazsa tkinter."""
    if os.name == "nt":
        try:
            import ctypes
            ctypes.windll.user32.MessageBoxW(None, str(metin), str(baslik), 0x10 | 0x10000)     # hata simgesi, öne getir
            return
        except Exception:
            pass
    try:
        import tkinter.messagebox as mb
        mb.showerror(baslik, metin)
    except Exception:
        pass


def klasor_yazilabilir(klasor=None):
    """Program klasörüne (veri alt klasörüne) yazılabiliyor mu? Dönen: (True, None) ya da (False, açıklama)."""
    veri = Path(klasor or KLASOR) / "veri"
    try:
        veri.mkdir(exist_ok=True)
        deneme = veri / f"yazma_denemesi_{os.getpid()}.tmp"
        deneme.write_bytes(b"1")
        deneme.unlink()
        return True, None
    except OSError as e:
        return False, e.strerror or str(e)


def calistir(islev):
    """main / sunucu_kipi'yi sarar (28.11.2026): klasöre yazılamıyorsa ya da beklenmeyen bir hata olursa program
    konsolsuz çalıştığı için sessizce kapanıyordu; artık sade bir ileti kutusu gösterilir."""
    try:
        tamam, ayrinti = klasor_yazilabilir()
        if not tamam:
            hata_kutusu(HATA_BASLIGI, YAZILAMAZ.format(klasor=KOK, ayrinti=ayrinti))
            return 1
        return islev()
    except PermissionError as e:
        hata_kutusu(HATA_BASLIGI, YAZILAMAZ.format(klasor=KOK, ayrinti=f"{e.strerror or e} ({e.filename})" if e.filename else str(e)))
        return 1
    except Exception as e:
        try:
            with open(GUNLUK, "a", encoding="utf-8") as g:
                g.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} Başlatıcı hatası: {type(e).__name__}: {e}\n")
        except OSError:
            pass
        hata_kutusu(HATA_BASLIGI, f"Program başlatılamadı.\n\n{type(e).__name__}: {e}\n\nAyrıntı: {GUNLUK}")
        return 1


class BaslaticiKilidi:
    """Başlatıcılar arası kilit (28.11.2026). Kısayola iki kez hızlı tıklanınca iki başlatıcı aynı anda bekleyen
    güncellemeyi kurmaya ve sunucuyu başlatmaya kalkıyor, güncelleme yarıda kalabiliyordu. Güncelleme denetimi ve sunucunun
    başlatılması bu kilit altında yapılır; ikinci başlatıcı birincinin bitmesini bekler, sonra yalnız pencereyi açar.
    Kilit dosyanın VARLIĞI değil, işletim sisteminin dosya kilididir: kilidi tutan süreç çökerse / kapatılırsa Windows kilidi
    kendiliğinden bırakır – eski bir kilit dosyası hiçbir zaman engel olmaz."""

    def __init__(self, yol):
        self.yol = Path(yol)
        self._dosya = None

    def _dene(self):
        try:
            dosya = open(self.yol, "a+b")
        except OSError:
            return False
        try:
            dosya.seek(0)
            if os.name == "nt":
                import msvcrt
                msvcrt.locking(dosya.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(dosya.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            dosya.close()
            return False
        self._dosya = dosya
        return True

    def al(self, bekle=0, adim=0.25, ara=None):
        """Kilidi alır; alınamazsa en çok `bekle` saniye dener (`ara`: beklerken çağrılır – bilgi penceresini canlı tutar)."""
        if self._dosya is not None:
            return True
        son = time.time() + bekle
        while not self._dene():
            if time.time() >= son:
                return False
            if ara:
                try:
                    ara()
                except Exception:
                    pass
            time.sleep(adim)
        return True

    def birak(self):
        dosya, self._dosya = self._dosya, None
        if dosya is None:
            return
        try:
            dosya.seek(0)
            if os.name == "nt":
                import msvcrt
                msvcrt.locking(dosya.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                import fcntl
                fcntl.flock(dosya.fileno(), fcntl.LOCK_UN)
        except OSError:
            pass
        finally:
            dosya.close()


def kurulum_kimligi():
    """Bu kurulumun kimliği: kurulum klasörünün yolundan türetilir (yolun kendisi değil, özeti)."""
    import hashlib
    return hashlib.sha256(("mab-kurulum|" + os.path.normcase(str(KLASOR))).encode("utf-8")).hexdigest()[:32]


def kimlik_yaz():
    """Kimliği program\\static altına yazar; çalışan sunucu bu dosyayı /app/static/ adresinden sunar. Başlatıcı, yanıt veren sunucunun
    BU kurulumun sunucusu olduğunu bununla anlar (aynı bilgisayardaki başka bir kurulumun sunucusuna sessizce bağlanılmasın)."""
    try:
        hedef = KLASOR / "static" / KIMLIK_DOSYASI
        hedef.parent.mkdir(exist_ok=True)
        if not hedef.is_file() or hedef.read_text(encoding="ascii", errors="replace") != kurulum_kimligi():
            hedef.write_text(kurulum_kimligi(), encoding="ascii")
    except OSError:
        pass


_VEKILSIZ = urllib.request.ProxyHandler({})       # sistem / ortam vekil sunucusu (proxy) ayarı yerel denetimde KULLANILMAZ


def _iste(yol, tls=False, sure=2):
    """Bu bilgisayardaki sunucudan (127.0.0.1) bir adres ister. 28.11.2026: denetim önceden sistemin vekil
    sunucusundan (HTTP_PROXY / Windows proxy ayarı) geçiyordu; vekil “localhost”u tanımadığında program çalıştığı hâlde
    “başlatılamadı” deniyordu. Dönen: (durum kodu, gövdenin başı) ya da None (yanıt yok / hata)."""
    isleyiciler = [_VEKILSIZ]
    if tls:
        import ssl
        baglam = ssl.create_default_context()        # kendinden imzalı sertifika burada doğrulanmaz (yerel denetim)
        baglam.check_hostname, baglam.verify_mode = False, ssl.CERT_NONE
        isleyiciler.append(urllib.request.HTTPSHandler(context=baglam))
    try:
        with urllib.request.build_opener(*isleyiciler).open(
                f"{'https' if tls else 'http'}://127.0.0.1:{PORT}{yol}", timeout=sure) as yanit:
            return yanit.status, yanit.read(4096)
    except Exception:
        return None


def dinleniyor(sure=0.4):
    """Bağlantı noktasını (port) bu bilgisayarda dinleyen bir program var mı? Dinleyen varsa bağlantı anında kurulur; yoksa Windows
    yanıtı 2 sn bekletir – kısa süre sınırı, program kapalıyken açılışın boşuna beklememesi içindir."""
    import socket
    try:
        with socket.create_connection(("127.0.0.1", PORT), timeout=sure):
            return True
    except OSError:
        return False


def sunucu_durumu(tls=False):
    """'yok' (yanıt veren sunucu yok) | 'bizim' (bu kurulumun sunucusu) | 'yabanci' (başka bir kurulumun ya da başka bir programın)."""
    if not dinleniyor():
        return "yok"
    saglik = _iste("/_stcore/health", tls)
    if not saglik or saglik[0] != 200:
        return "yok"
    for _ in range(2):                               # kimlik dosyası bir an okunamazsa bir kez daha denenir
        kimlik = _iste(f"/app/static/{KIMLIK_DOSYASI}", tls)
        if kimlik and kimlik[0] == 200 and kimlik[1].decode("ascii", "replace").strip() == kurulum_kimligi():
            return "bizim"
    return "yabanci"


def calisiyor():
    """Bu kurulumun sunucusu (yerel kip, http) yanıt veriyor mu?"""
    return sunucu_durumu() == "bizim"


def yabanci_sunucu():
    """Bağlantı noktasında yanıt veren ama BU kuruluma ait olmayan bir program sunucusu var mı?"""
    duz = sunucu_durumu()
    return duz == "yabanci" or (duz == "yok" and sunucu_durumu(tls=True) == "yabanci")


def port_dolu():
    """Bağlantı noktasını (port) dinleyen bir program var mı? (sunucumuz başlayamadıysa nedenini söylemek için)"""
    if dinleniyor(1):
        return True
    try:
        with open(GUNLUK, "rb") as g:
            g.seek(max(0, GUNLUK.stat().st_size - 2000))
            return f"Port {PORT} is".encode("ascii") in g.read()
    except OSError:
        return False


def baslatma_hatasi(sunucu_adi="Program"):
    """Sunucu başlamadıysa kullanıcıya söylenecek ileti: nedeni biliniyorsa (başka kopya, bağlantı noktası dolu) açıkça yazılır."""
    if yabanci_sunucu():
        return YABANCI_SUNUCU.format(klasor=KOK)
    if port_dolu():
        return (f"{sunucu_adi} başlatılamadı: {PORT} numaralı bağlantı noktasını (port) bu bilgisayarda başka bir program kullanıyor.\n\n"
                "O programı kapatıp yeniden deneyin; hangi program olduğunu bilmiyorsanız bilgisayarı yeniden başlatın.\n\n"
                f"Ayrıntı: {GUNLUK}")
    return f"{sunucu_adi} başlatılamadı.\nAyrıntı: {GUNLUK}"


def sureci_durdur(surec):
    """Başlattığımız sunucu sürecini kapatır (açılış başarısız olduysa arka planda yarım bir sunucu kalmasın)."""
    if surec is None or surec.poll() is not None:
        return
    try:
        surec.terminate()
        try:
            surec.wait(timeout=10)
        except subprocess.TimeoutExpired:
            surec.kill()
    except OSError:
        pass


def tarayici_bul():
    adaylar = []
    for kok in (os.environ.get("ProgramFiles(x86)"), os.environ.get("ProgramFiles"),
                os.environ.get("LOCALAPPDATA")):
        if kok:
            adaylar.append(Path(kok) / "Microsoft" / "Edge" / "Application" / "msedge.exe")
            adaylar.append(Path(kok) / "Google" / "Chrome" / "Application" / "chrome.exe")
    return next((a for a in adaylar if a.exists()), None)


def program_adi():
    """Okulist (14.12.2026): modüller açıkken anahtarın ürün adı (Okulist Kayıt / Kampüs / Tam), kapalıyken “Okulist Analiz”.
    app.py PROGRAM_ADI ile aynı kaynak (kv.acik_mi: kayit_modulu = 1 VE geçerli anahtar düzeyi ≥ 1); etkin kullanıcı ŞART DEĞİL
    ilk yönetici açılmadan da kısayol / pencere ürünün adını ve simgesini taşır (14.12.2026)."""
    return kayit_modulu_acik(ad=True) or "Okulist Analiz"


def simge(uzanti="ico"):
    """Ürünün simgesi (onay 14.12.2026): halkanın dolu parça sayısı ürünü gösterir (modul.simge_yolu). modul.py okunamazsa
    eski simge.ico / simge.png; hata programı durdurmaz."""
    try:
        import modul
        return modul.simge_yolu(program_adi(), uzanti)
    except Exception:
        return KLASOR / f"simge.{uzanti}"


def _simge_ad(ad, uzanti):
    try:
        import modul
        return modul.simge_yolu(ad, uzanti)
    except Exception:
        return KLASOR / f"simge.{uzanti}"


def ceviri_betigini_koy(metin):
    """V.1.1.5: açılış sayfasının <head>'ine Türkçe çeviri betiği (ceviri.INDEX_JS) – İngilizce yazılar ilk çizimde Türkçe gelir.
    Önceki betik (işaretler arası) yenisiyle değişir; <head> bulunamazsa metin aynen döner."""
    import ceviri
    temiz = re.sub(re.escape(ceviri.ISARET_BAS) + ".*?" + re.escape(ceviri.ISARET_SON), "", metin, flags=re.S)
    if "</head>" not in temiz:
        return metin
    return temiz.replace("</head>", ceviri.INDEX_JS + "</head>", 1)


def acilis_basligi(python, ad=None):
    """Program yüklenirken pencere başlığında altyapının adı (“Streamlit”) ve simgesi görünmesin (istek 26.11.2026):
    Streamlit'in açılış sayfasındaki (index.html) başlık programın adıyla, sekme simgesi (favicon.png) programın simgesiyle değiştirilir.
    Her açılışta denetlenir; kitaplık güncellenir ya da Okulist modülleri açılıp kapanırsa yeniden yazılır. Hata programı durdurmaz."""
    import html
    import re
    py = Path(python).resolve().parent
    for kok in (py, py.parent):                          # paketle gelen python\ ya da .venv\Scripts\
        statik = kok / "Lib" / "site-packages" / "streamlit" / "static"
        if (statik / "index.html").exists():
            break
    else:
        return False
    try:
        ad = ad or program_adi()          # ad: çalışan programın bildiği ad (app.py)
        sayfa = statik / "index.html"
        eski = sayfa.read_text(encoding="utf-8")
        yeni = re.sub(r"<title>.*?</title>", f"<title>{html.escape(ad)}</title>", eski, count=1, flags=re.S)
        yeni = ceviri_betigini_koy(yeni)
        if yeni != eski:
            sayfa.write_text(yeni, encoding="utf-8")
        png = _simge_ad(ad, "png")
        hedef = statik / "favicon.png"
        if png.exists() and (not hedef.exists() or hedef.read_bytes() != png.read_bytes()):
            hedef.write_bytes(png.read_bytes())
        return True
    except OSError:
        return False


def acilis_penceresi():
    """Sunucu hazırlanırken küçük bir bilgi penceresi gösterir (tkinter varsa)."""
    try:
        import tkinter as tk
        kok = tk.Tk()
        kok.title(program_adi())
        kok.resizable(False, False)
        try:
            kok.iconbitmap(str(simge("ico")))
        except Exception:
            pass
        gen, yuk = 360, 110
        kok.geometry(f"{gen}x{yuk}+{(kok.winfo_screenwidth() - gen) // 2}+{(kok.winfo_screenheight() - yuk) // 2}")
        tk.Label(kok, text=f"{program_adi()} açılıyor…", font=("Segoe UI", 13)).pack(pady=(26, 4))
        tk.Label(kok, text="Birkaç saniye sürebilir.", font=("Segoe UI", 9), fg="#666").pack()
        kok.update()
        return kok
    except Exception:
        return None


def ceviri_kapat():
    """Pencere profilinde "Sayfa çevrilsin mi?" önerisini kapatır (Streamlit sayfası kendini İngilizce bildirir).
    Yalnız programın kendi profilindeki tercih dosyasına yazar; kullanıcının Edge'ine dokunmaz."""
    import json
    yol = Path(PENCERE_PROFILI) / "Default" / "Preferences"
    try:
        tercih = json.loads(yol.read_text(encoding="utf-8")) if yol.exists() else {}
        ceviri = tercih.setdefault("translate", {})
        if ceviri.get("enabled") is False and tercih.get("intl", {}).get("accept_languages") == "tr-TR,tr":
            return
        ceviri["enabled"] = False
        tercih.setdefault("intl", {})["accept_languages"] = "tr-TR,tr"
        yol.parent.mkdir(parents=True, exist_ok=True)
        yol.write_text(json.dumps(tercih, ensure_ascii=False), encoding="utf-8")
    except (OSError, ValueError):
        pass        # tercih dosyası okunamazsa pencere yine açılır (yalnız öneri görünebilir)


KISAYOL_ADI = "Okulist.lnk"
SUNUCU_KISAYOL_ADI = "Sunucu Başlat (ağdan kullanım).lnk"
ESKI_KISAYOL_ADLARI = ("Mali Analiz ve Bütçe.lnk", "Gider Analizi ve Bütçe.lnk")   # önceki adlarla oluşturulan kısayollar (23.11, 14.12.2026)
KISAYOL_ISARETI = KLASOR / "veri" / "kisayol_olusturuldu"
# Klasör düzeni (istek 27.11.2026): program dosyaları "Sistem" alt klasöründe; dış klasörde yalnız kullanıcının tıklayacağı
# kısayollar, okuma metinleri, anlatım videoları ve istemci kurulum klasörü durur.
KOK = KLASOR.parent if KLASOR.name.lower() == "sistem" else KLASOR
KOK_METINLERI = ("OKUBENİ.txt", "LISANSLAR.txt")
# ZIP paketinin dış klasöründeki ilk açılış dosyası: kısayol oluşunca kaldırılır (yalnız içeriği birebir bu ise)
MASAUSTU = "[Environment]::GetFolderPath('Desktop')"      # testler geçici klasörle değiştirir
ILK_BASLATICI = "Başlat.bat"
ILK_BASLATICI_ICERIK = b'@echo off\r\ncall "%~dp0Sistem\\Baslat.bat"\r\n'
# ZIP'in dış klasöründe Başlat'ın yanında ağdan kullanım için ilk açılış dosyası (istek 27.11.2026); kısayolu oluşunca kalkar
ILK_SUNUCU_BASLATICI = "Sunucu Başlat.bat"
ILK_SUNUCU_BASLATICI_ICERIK = b'@echo off\r\ncall "%~dp0Sistem\\Sunucu_Baslat.bat"\r\n'


def eski_kisayollari_adlandir():
    """Eski adla oluşturulmuş kısayolları (masaüstü ve program klasörü) yeni ada çevirir; yalnız dosya adı değişir, simge ve hedef
    aynı kalır. Yeni adlı kısayol zaten varsa eskisine dokunulmaz."""
    if os.name != "nt":
        return
    try:
        masaustu = Path(os.environ.get("USERPROFILE", "")) / "Desktop"
        for yer in (masaustu, KOK, Path(os.environ.get("OneDrive", "")) / "Desktop"):
            for eski in ESKI_KISAYOL_ADLARI:
                e, y = yer / eski, yer / KISAYOL_ADI
                if e.is_file() and not y.exists():
                    e.rename(y)
    except OSError:
        pass        # adlandırılamasa da program açılır


def kok_metinlerini_esitle():
    """OKUBENİ ve LISANSLAR'ın güncel hâli Sistem klasöründedir (güncelleme paketi yalnız oraya yazar); dış klasördeki kopyası
    farklıysa yenilenir. Hata başlatmayı durdurmaz."""
    if KOK == KLASOR:
        return
    for ad in KOK_METINLERI:
        try:
            kaynak, hedef = KLASOR / ad, KOK / ad
            if kaynak.is_file() and (not hedef.is_file() or hedef.read_bytes() != kaynak.read_bytes()):
                hedef.write_bytes(kaynak.read_bytes())
        except OSError:
            pass


def kisayol_olustur():
    """Kısayollar (istek 27.11.2026):
    - dış klasörde "Okulist" (her açılışta denetlenir; yoksa ya da klasör taşınıp hedefi bozulduysa yeniden yazılır)
      ve "Sunucu Başlat (ağdan kullanım)";
    - masaüstünde bir kez (kullanıcı silerse yeniden oluşturulmaz); varsa ve hedefi bozuksa düzeltilir.
    Kısayol konsol penceresi açmadan doğrudan bu başlatıcıyı çalıştırır."""
    if os.name != "nt":
        return
    pythonw = next((p for p in (KLASOR / "python" / "pythonw.exe", KLASOR / ".venv" / "Scripts" / "pythonw.exe",
                                Path(sys.executable).with_name("pythonw.exe")) if p.exists()), None)
    if pythonw is None:
        return
    t = lambda s: "'" + str(s).replace("'", "''") + "'"
    # Kısayol Python'u yalıtılmış başlatır (PY_YALITIM). Eski kurulumlarda bağımsız değişkeni “-E -s” içermeyen kısayol, aşağıdaki
    # hedef / bağımsız değişken karşılaştırması tutmadığı için ilk açılışta kendiliğinden yeniden yazılır.
    pencere = " ".join(PY_YALITIM) + " " + chr(34) + str(KLASOR / "pencere.py") + chr(34)
    masaustu_ilk = not KISAYOL_ISARETI.exists()
    urun_simgesi = simge("ico")       # ürüne göre (14.12.2026); simge değişince (ürün yükseldi) kısayol yeniden yazılır
    # $zorla: kısayol yoksa oluştur; varsa yalnız hedefi bu kuruluma uymuyorsa yeniden yaz
    betik = (
        "$k = New-Object -ComObject WScript.Shell\n"
        "function Yaz($y, $hedef, $arg, $simge, $acik, $zorla) {\n"
        "  if (Test-Path -LiteralPath $y) { $m = $k.CreateShortcut($y); if ($m.TargetPath -eq $hedef -and $m.Arguments -eq $arg -and $m.IconLocation -eq $simge) { return } }\n"
        "  elseif (-not $zorla) { return }\n"
        "  $s = $k.CreateShortcut($y); $s.TargetPath = $hedef; $s.Arguments = $arg; "
        f"$s.WorkingDirectory = {t(KLASOR)}; $s.IconLocation = $simge; $s.Description = $acik; $s.Save() }}\n"
        f"$py = {t(pythonw)}; $pen = {t(pencere)}; $simge = {t(str(urun_simgesi) + ',0')}\n"
        f"Yaz (Join-Path {t(KOK)} {t(KISAYOL_ADI)}) $py $pen $simge 'Okulist' $true\n"
        f"Yaz (Join-Path ({MASAUSTU}) {t(KISAYOL_ADI)}) $py $pen $simge 'Okulist' "
        f"{'$true' if masaustu_ilk else '$false'}\n")
    if KOK != KLASOR and (KLASOR / "Sunucu_Baslat.bat").exists():      # ağdan kullanım yalnız Okulist Kayıt ve üstü (Analiz paketinde yok)
        betik += (f"Yaz (Join-Path {t(KOK)} {t(SUNUCU_KISAYOL_ADI)}) $py ({t(pencere)} + ' --sunucu') $simge "
                  "'Okulist – ağdan kullanım için sunucu' $true\n")
    elif KOK != KLASOR:
        # V.1.1.5: bölümler kaldırılınca (Analiz'e dönüş) hedefi kalmayan sunucu kısayolu silinir – yalnız bu kurulumun
        # yazdığı kısayol (çalışma klasörü ve bağımsız değişkeni bu kurulumunki); kullanıcının başka kısayoluna dokunulmaz.
        betik += (f"$y = Join-Path {t(KOK)} {t(SUNUCU_KISAYOL_ADI)}\n"
                  f"if (Test-Path -LiteralPath $y) {{ $m = $k.CreateShortcut($y); if ($m.WorkingDirectory -eq {t(KLASOR)} -and "
                  f"$m.Arguments -eq ({t(pencere)} + ' --sunucu')) {{ Remove-Item -LiteralPath $y }} }}\n")
    try:
        sonuc = subprocess.run(["powershell", "-NoProfile", "-Command", betik], capture_output=True, timeout=60,
                               creationflags=GIZLI)
        if sonuc.returncode == 0:
            KISAYOL_ISARETI.write_text("1", encoding="utf-8")
            for ad, icerik, kisayol in ((ILK_BASLATICI, ILK_BASLATICI_ICERIK, KISAYOL_ADI),
                                        (ILK_SUNUCU_BASLATICI, ILK_SUNUCU_BASLATICI_ICERIK, SUNUCU_KISAYOL_ADI)):
                ilk = KOK / ad
                if KOK != KLASOR and (KOK / kisayol).exists() and ilk.is_file() and ilk.read_bytes() == icerik:
                    ilk.unlink()            # dış klasörde yalnız kısayol kalsın
    except Exception:
        pass        # kısayol oluşturulamasa da program açılır


def _kisayol_izi():
    """Kısayolları etkileyen kurulum bilgisi: ürün simgesi ve sunucu başlatıcısının varlığı."""
    try:
        return str(simge("ico")), (KLASOR / "Sunucu_Baslat.bat").exists()
    except Exception:
        return None


def guncelleme_denetle():
    """Sunucu başlamadan: bekleyen güncelleme / önceki sürüme dönüş kurulur, sürüm değiştiyse önce veri yedeği alınır
    (guncelleme.py; istek 26.11.2026). Hata başlatmayı durdurmaz; yalnız program dosyaları iki sürümden karışık kaldıysa
    (yarıda kalmış dönüş, V.1.2) gösterilecek ileti döner ve program açılmaz.
    V.1.1.5: güncelleme bölüm ekleyip kaldırdıysa kısayollar güncelleme UYGULANDIKTAN SONRA yeniden yazılır (ağ kısayolu
    bölüm eklendikten sonraki ilk açılışta oluşur, bölümler kaldırılınca silinir)."""
    once, ileti = _kisayol_izi(), None
    def yaz(metin):
        try:
            with open(GUNLUK, "a", encoding="utf-8") as g:
                g.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} {metin}\n")
        except OSError:
            pass
    try:
        sys.path.insert(0, str(KLASOR))
        import guncelleme
        ileti = guncelleme.baslangicta_calistir(KLASOR, gunluk=yaz)
    except Exception as e:
        yaz(f"Güncelleme denetimi yapılamadı: {type(e).__name__}: {e}")
    if _kisayol_izi() != once:
        kisayol_olustur()
    return ileti


def kilit_al(bilgi_penceresi=True):
    """Başlatıcı kilidini alır. Başka bir başlatıcı şu anda açılış / güncelleme yapıyorsa bitmesini bekler.
    Dönen: (kilit ya da None, bilgi penceresi ya da None). None: süre doldu (ileti gösterildi)."""
    kilit = BaslaticiKilidi(KLASOR / "veri" / KILIT_ADI)
    bilgi = None
    if not kilit.al():
        bilgi = acilis_penceresi() if bilgi_penceresi else None
        if not kilit.al(bekle=KILIT_BEKLEME, ara=bilgi.update if bilgi else None):
            if bilgi:
                bilgi.destroy()
            hata_kutusu(HATA_BASLIGI, "Program şu anda başka bir pencerede açılıyor ya da güncelleniyor ve henüz bitmedi.\n\n"
                                      "Birkaç dakika bekleyip yeniden deneyin. Sorun sürerse bilgisayarı yeniden başlatın.")
            return None, None
    return kilit, bilgi


def main():
    (KLASOR / "veri").mkdir(exist_ok=True)
    kimlik_yaz()
    eski_kisayollari_adlandir()
    kisayol_olustur()
    kok_metinlerini_esitle()
    sunucu = None
    # Güncelleme denetimi ve sunucunun başlatılması kilit altında: aynı anda açılan ikinci başlatıcı burada bekler, kilidi aldığında
    # sunucuyu çalışır bulur ve yalnız pencereyi açar (birinci başlatıcı açamadan kapandıysa işi o üstlenir).
    kilit, bilgi = kilit_al()
    if kilit is None:
        return 1
    try:
        if not calisiyor() and calisiyor_tls():
            # 27.11.2026: bu bilgisayarda ağ sunucusu (--sunucu, HTTPS) çalışıyor. Güncelleme kurulmaz, günlük
            # döndürülmez, ikinci sunucu başlatılmaz (çalışan sunucunun dosyaları altından değişmesin); yalnız program açılır.
            webbrowser.open(f"https://localhost:{PORT}")
            return 0
        if not calisiyor():
            if yabanci_sunucu():
                # Bağlantı noktasında BAŞKA bir kurulumun sunucusu yanıt veriyor: ona sessizce bağlanılmaz, güncelleme de kurulmaz
                kilit.birak()                         # ileti kutusu açıkken kilit tutulmaz
                hata_kutusu(HATA_BASLIGI, YABANCI_SUNUCU.format(klasor=KOK))
                return 1
            bilgi = bilgi or acilis_penceresi()
            # Önce paketle gelen Python, sonra bu bilgisayarda kurulmuş ortam
            python = next((p for p in (KLASOR / "python" / "python.exe",
                                       KLASOR / ".venv" / "Scripts" / "python.exe") if p.exists()),
                          Path(sys.executable))
            gunluk_dondur()
            ileti = guncelleme_denetle()
            if ileti:
                if bilgi:
                    bilgi.destroy()
                    bilgi = None
                kilit.birak()
                hata_kutusu(HATA_BASLIGI, ileti)
                return 1
            kimlik_yaz()                              # güncelleme static klasörünü değiştirmiş olabilir
            acilis_basligi(python)
            with open(GUNLUK, "ab") as gunluk:
                sunucu = subprocess.Popen(
                    [str(python), *PY_YALITIM, "-m", "streamlit", "run", "app.py", "--server.enableStaticServing", "true",
                     "--client.showErrorDetails", "none", "--client.showErrorLinks", "false"],          # hata dökümü / dosya yolu ekranda görünmez (V.1.1.4)
                    cwd=str(KLASOR), stdout=gunluk, stderr=subprocess.STDOUT, creationflags=GIZLI)
            son = time.time() + ACILIS_BEKLEME
            while time.time() < son:
                if calisiyor() or sunucu.poll() is not None:
                    break
                if bilgi:
                    bilgi.update()
                time.sleep(0.5)
            if not calisiyor():
                sureci_durdur(sunucu)                 # yarım kalan sunucu arka planda kalmasın
                if bilgi:
                    bilgi.destroy()
                    bilgi = None
                ileti = baslatma_hatasi()
                kilit.birak()
                hata_kutusu(program_adi(), ileti)
                return 1
    finally:
        kilit.birak()
        if bilgi:
            try:
                bilgi.destroy()
            except Exception:
                pass

    tarayici = tarayici_bul()
    if tarayici is None:
        webbrowser.open(ADRES)
        if sunucu:
            sunucu.wait()
        return 0

    ceviri_kapat()
    basla = time.time()
    pencere = subprocess.Popen([
        str(tarayici), f"--app={ADRES}", f"--user-data-dir={PENCERE_PROFILI}",
        "--no-first-run", "--no-default-browser-check", "--window-size=1500,950",
        "--lang=tr-TR", "--disable-features=Translate,msTranslate,msEdgeTranslate",
    ])
    if sunucu is None:
        # 24.11.2026: sunucu zaten çalışıyordu (program açıkken kısayola yeniden tıklandı). Pencere açıldı;
        # bu başlatıcının bekleyeceği bir şey yok – önceden pencere kapanana dek arka planda kalıp her 2 sn PowerShell
        # çalıştırıyordu, her tıklamada bir tane birikiyordu.
        return 0
    pencere.wait()
    # Bazı sürümlerde ilk süreç pencereyi başka bir sürece devredip hemen çıkar; o zaman
    # pencerenin açık olup olmadığı, profil klasörünü kullanan süreçlere bakılarak izlenir.
    if time.time() - basla < 5:
        pencere_kapanana_dek_bekle()
    gunluge_yaz("pencere kapandı, sunucu durduruluyor")
    sureci_durdur(sunucu)
    return 0


def gunluge_yaz(metin):
    """Başlatıcının olaylarını programın günlüğüne bir satır olarak yazar (yazılamazsa sessizce geçer)."""
    try:
        with open(GUNLUK, "a", encoding="utf-8") as g:
            g.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} Başlatıcı: {metin}\n")
    except OSError:
        pass


KAPATMA_ICIN_OLUMSUZ = 3


def pencere_kapanana_dek_bekle(denetle=None, uyu=time.sleep, gerekli=KAPATMA_ICIN_OLUMSUZ, aralik=2):
    """Pencere kapanana dek bekler. (14.12.2026): yoğun yükte denetim sorgusu hata verince ya da zaman aşımına
    uğrayınca pencere açıkken sunucu kapanıyordu. Artık yalnız üst üste `gerekli` kez açıkça “pencere yok” sonucu kapatır; hata / zaman
    aşımı (None) “bilinmiyor” sayılır ve sayacı sıfırlar."""
    denetle = denetle or pencere_acik
    olumsuz = 0
    while True:
        durum = denetle()
        olumsuz = olumsuz + 1 if durum is False else 0
        if olumsuz >= gerekli:
            return
        uyu(aralik)


def pencere_acik_komutu(profil=None):
    """pencere_acik'in PowerShell komutu. Yol düz metin olarak aranır (IndexOf): önceden -like kullanılıyordu ve klasör adındaki
    köşeli ayraç [ ] “şu harflerden biri” anlamına geldiği için pencere bulunamıyor, program pencere açıkken kapanıyordu (28.11.2026)."""
    yol = str(profil or PENCERE_PROFILI).replace("'", "''")
    return ("(Get-CimInstance Win32_Process | Where-Object { $_.Name -match 'msedge|chrome' -and $_.CommandLine -and "
            f"$_.CommandLine.IndexOf('{yol}', [StringComparison]::OrdinalIgnoreCase) -ge 0 }} | Measure-Object).Count")


def pencere_acik():
    """Pencerenin profil klasörünü kullanan bir tarayıcı süreci var mı? True / False; sorgu hata verir ya da zaman aşımına uğrarsa
    None (bilinmiyor – kapatma nedeni sayılmaz)."""
    komut = pencere_acik_komutu()
    try:
        r = subprocess.run(["powershell", "-NoProfile", "-Command", komut], capture_output=True,
                           text=True, timeout=30, creationflags=GIZLI)
        if r.returncode != 0:
            return None
        return int(r.stdout.strip()) > 0
    except Exception:
        return None


def kayit_modulu_acik(ad=False):
    """Okulist modülleri açık (geçerli anahtar) ve en az bir kullanıcı var mı? (ağ sunucusu yalnız o zaman başlar)
    ad=True: açıksa ürün adı (Okulist Kayıt / Kampüs / Tam), değilse None."""
    try:
        import sqlite3
        ana = sqlite3.connect(KLASOR / "veri" / "faturalar.db")
        acik = ana.execute("SELECT deger FROM ayar WHERE anahtar = 'kayit_modulu'").fetchone()
        anahtar = ana.execute("SELECT deger FROM ayar WHERE anahtar = 'modul_anahtari'").fetchone()
        ana.close()
        if not acik or acik[0] != "1":
            return None if ad else False
        import datetime
        import modul          # Okulist (14.12.2026): geçerli modül anahtarı yoksa (düzey 0) ağa açılmaz, ad “Okulist Analiz”
        md = modul.pakete_gore(modul.durum_hesapla(anahtar[0] if anahtar else "", datetime.date.today()))
        if md["duzey"] < 1:
            return None if ad else False
        if ad:
            return md["urun"]          # ad: app.py ile aynı kural, kullanıcı aranmaz; ağ sunucusu (ad=False) yine kullanıcı ister
        import bolumler
        kvm = bolumler.yukle("kayit_vt")          # kullanıcı tablosu kayıt bölümünde
        return bool(kvm and kvm.aktif_kullanici_var(KLASOR / "veri" / "kayit.db"))
    except Exception:
        return None if ad else False


def calisiyor_tls():
    """Sunucu kipinde (HTTPS) BU kurulumun sunucusu yanıt veriyor mu? Kendinden imzalı sertifika burada doğrulanmaz (yerel denetim)."""
    return sunucu_durumu(tls=True) == "bizim"


def izinli_adlar():
    """Ağ kipinde programa bağlanılabilecek adlar (bilgisayar adı, tam adı, ağ adresleri): --server.allowedHosts bağımsız değişkenleri.
    26.11.2026 – başka adla gelen bağlantı (DNS rebinding) kabul edilmez."""
    import socket
    adlar = {"localhost", "127.0.0.1"}
    try:
        ad = socket.gethostname()
        adlar |= {ad, ad.lower(), socket.getfqdn(), socket.getfqdn().lower()}
        adlar |= {a[4][0] for a in socket.getaddrinfo(ad, None, socket.AF_INET)}
    except OSError:
        pass
    sonuc = []
    for a in sorted(x for x in adlar if x):
        sonuc += ["--server.allowedHosts", a]
    return sonuc


def sunucu_kipi():
    """Programı ofis ağındaki diğer bilgisayarların da bağlanabileceği biçimde başlatır.
    Yalnız Kayıt ve Muhasebe modülü açıkken çalışır: o zaman her bağlanan kullanıcı adı ve şifreyle girer.
    Sunucu, bu küçük pencere kapatılana kadar çalışır."""
    import socket
    import tkinter as tk
    import tkinter.messagebox as mb
    (KLASOR / "veri").mkdir(exist_ok=True)
    if not kayit_modulu_acik():
        mb.showerror("Okulist – Sunucu",
                     "Ağdan kullanım için önce geçerli modül anahtarıyla Okulist modülleri açılmalı ve bir yönetici hesabı oluşturulmalıdır.\n\n"
                     "Programı “Okulist” kısayoluyla açın; Ayarlar › Şifre ve yedek › Okulist modülleri bölümünden anahtarı girip modülleri açın. "
                     "Sonra bu dosyayı yeniden çalıştırın.\n\n"
                     "(Okulist Analiz kişiye özel kullanıcı hesabı kullanmaz; bu yüzden ağa açılmaz.)")
        return 1
    kimlik_yaz()
    # Güncelleme denetimi ve sunucunun başlatılması başlatıcı kilidi altında (bkz. BaslaticiKilidi): aynı anda açılan ikinci bir
    # başlatıcı (kısayola çift tıklama, “Okulist” kısayolu) güncellemeyi yarıda bırakamaz.
    kilit, _ = kilit_al(bilgi_penceresi=False)
    if kilit is None:
        return 1
    try:
        if calisiyor() or calisiyor_tls():
            kilit.birak()                             # ileti kutusu açıkken kilit tutulmaz
            mb.showerror("Okulist – Sunucu", "Program bu bilgisayarda zaten açık. Önce onu kapatın, sonra sunucuyu başlatın.")
            return 1
        if yabanci_sunucu():
            kilit.birak()
            mb.showerror("Okulist – Sunucu", YABANCI_SUNUCU.format(klasor=KOK))
            return 1
        gunluk_dondur()
        ileti = guncelleme_denetle()
        if ileti:
            kilit.birak()
            mb.showerror("Okulist – Sunucu", ileti)
            return 1
        kimlik_yaz()
        sys.path.insert(0, str(KLASOR))
        import bolumler
        ag = bolumler.yukle("ag")          # kayıt bölümü (ağdan kullanım); bölüm yoksa sunucu kipi yok
        if ag is None:
            kilit.birak()
            mb.showerror("Okulist – Sunucu", "Bu kurulumda ağdan kullanım bölümü yok.")
            return 1
        try:
            # şifreli bağlantı (HTTPS) için. Sertifika yalnız zorunluysa yenilenir (ad değişti, süre doluyor, dosya bozuk); ağ adresinin
            # değişmesi sertifikayı değiştirmez – yenilenince bütün istemcilerin yeniden kurulması gerekir (28.11.2026)
            bilgi, sertifika_yeni = ag.sertifika_hazirla()
        except Exception as e:
            kilit.birak()
            mb.showerror("Okulist – Sunucu", f"Şifreli bağlantı sertifikası hazırlanamadı.\n\n{e}")
            return 1
        sd = ag.dosyalar()
        python = next((x for x in (KLASOR / "python" / "python.exe", KLASOR / ".venv" / "Scripts" / "python.exe") if x.exists()),
                      Path(sys.executable))
        gunluk_dondur()
        acilis_basligi(python)

        def baslat():
            with open(GUNLUK, "ab") as gunluk:
                # ağ kipinde hata ayrıntısı (dosya yolları, kod) kullanıcıya gösterilmez; ayrıntı program.log'a yazılır
                return subprocess.Popen([str(python), *PY_YALITIM, "-m", "streamlit", "run", "app.py", "--server.address", "0.0.0.0",
                                         "--server.enableStaticServing", "true",
                                         "--server.sslCertFile", str(sd["crt"]), "--server.sslKeyFile", str(sd["key"]), *izinli_adlar(),
                                         "--client.showErrorDetails", "none", "--client.showErrorLinks", "false"],
                                        cwd=str(KLASOR), stdout=gunluk, stderr=subprocess.STDOUT, creationflags=GIZLI)
        sunucu = baslat()
        son = time.time() + ACILIS_BEKLEME
        while time.time() < son:
            if calisiyor_tls() or sunucu.poll() is not None:
                break
            time.sleep(0.5)
        if not calisiyor_tls():
            sureci_durdur(sunucu)                     # yarım kalan sunucu arka planda kalmasın
            ileti = baslatma_hatasi("Sunucu")
            kilit.birak()
            mb.showerror("Okulist – Sunucu", ileti)
            return 1
    finally:
        kilit.birak()
    adresler = ag.adresler_metni(bilgi)
    yerel = f"https://localhost:{PORT}"
    istemci_klasoru = KOK / "Istemci_Kurulum"
    # Sertifika yenilendiyse (ilk kurulum dışında) istemcilerin elindeki kurulum klasörü eskimiştir: klasör kendiliğinden yenilenir ve
    # açıkça haber verilir. Klasör zaten varsa her açılışta güncel tutulur (adresler değişmiş olabilir).
    sertifika_yenilendi = bool(sertifika_yeni and bilgi.get("neden") != "ilk")
    if sertifika_yenilendi or istemci_klasoru.is_dir():
        try:
            ag.istemci_paketi(istemci_klasoru)
        except Exception:
            pass
    degisen_adresler = ag.kapsanmayan_adresler(bilgi)

    def istemci_hazirla():
        hedef = istemci_klasoru                # kullanıcının kopyalayacağı klasör dış klasörde (27.11.2026)
        try:
            ag.istemci_paketi(hedef)
        except Exception as e:
            mb.showerror("İstemci kurulumu", str(e)); return
        mb.showinfo("İstemci kurulumu", f"Kurulum dosyaları hazır:\n{hedef}\n\nKlasörü öğrenci kaydı yapılacak bilgisayara kopyalayın ve "
                                        f"“{ag.ISTEMCI_KUR_BAT}” dosyasına çift tıklayın.")
        os.startfile(str(hedef)) if hasattr(os, "startfile") else None

    def guven():
        if not mb.askyesno("Sertifika", "Bu bilgisayarda tarayıcının “güvenli değil” uyarısı vermemesi için sunucu sertifikası yalnız bu Windows "
                                        "kullanıcısının güvenilen sertifikalarına eklensin mi?\n\nWindows ayrıca bir güvenlik uyarısıyla onay isteyecek. "
                                        f"Parmak izi: {bilgi['parmak_izi']}"):
            return
        ok, ileti = ag.guven_ekle()
        (mb.showinfo if ok else mb.showwarning)("Sertifika", "Eklendi." if ok else f"Eklenmedi. {ileti}")

    kok = tk.Tk()
    kok.title("Okulist – Sunucu")
    try:
        kok.iconbitmap(str(simge("ico")))
    except Exception:
        pass
    durum_yazisi = tk.Label(kok, text="Sunucu çalışıyor", font=("Segoe UI", 14, "bold"))
    durum_yazisi.pack(padx=24, pady=(18, 6))
    surec = {"p": sunucu, "yeniden": 0}

    def saglik():
        """30 sn'de bir: sunucu süreci kapandıysa yeniden başlatılır (22.11.2026)."""
        if surec["p"].poll() is not None:
            surec["yeniden"] += 1
            gunluk_dondur()
            surec["p"] = baslat()
            durum_yazisi.config(text=f"Sunucu yeniden başlatıldı ({time.strftime('%H:%M')}, {surec['yeniden']}. kez)", fg="#b45309")
        elif surec["yeniden"]:
            durum_yazisi.config(text="Sunucu çalışıyor", fg="black")
        kok.after(30000, saglik)
    kok.after(30000, saglik)
    tk.Label(kok, justify="left", font=("Segoe UI", 10),
             text="Bağlantı şifrelidir (https). Ofis ağındaki diğer bilgisayarlar şu adresle bağlanır:\n\n"
                  + "\n".join("      " + a for a in adresler)
                  + f"\n\nSertifika parmak izi: {bilgi['parmak_izi']}\n"
                    "Diğer bilgisayarlara kolay kurulum için “İstemci kurulumunu hazırla” düğmesini kullanın.\n"
                    "Herkes kendi kullanıcı adı ve şifresiyle girer; kullanıcılar ve açık oturumlar Ayarlar › Kullanıcılar ve roller'dedir.\n"
                    "Windows ilk seferde güvenlik duvarı izni sorarsa yalnız “Özel ağlar” için izin verin.\n"
                    "Bu pencere açık kaldıkça sunucu çalışır; kapatırsanız herkesin bağlantısı kesilir.").pack(padx=24, pady=6)
    if degisen_adresler:
        tk.Label(kok, justify="left", font=("Segoe UI", 10), fg="#b45309", wraplength=760,
                 text="Not: bu bilgisayarın ağ adresi değişmiş (" + ", ".join(degisen_adresler) + "). Bilgisayar adıyla bağlananlar "
                      "etkilenmez. Rakamlı adresle bağlananlar (ör. telefonlar) yukarıdaki yeni adresi kullanmalıdır; tarayıcı bu adreste "
                      "“güvenli değil” uyarısı verebilir. Adresin bir daha değişmemesi için ağ cihazında (modem / yönlendirici) bu "
                      "bilgisayara sabit adres ayırın.").pack(padx=24, pady=(0, 6))
    if sertifika_yenilendi:
        neden = ag.YENILEME_NEDENLERI.get(bilgi.get("neden"), "gerekli görüldü")
        yenileme_metni = (f"Sunucunun güvenlik sertifikası yenilendi ({neden}).\n\n"
                          "Diğer bilgisayarlar programı açarken tarayıcıda “bağlantı güvenli değil” uyarısı görecek. Uyarının kalkması için "
                          "HER istemci bilgisayarda kurulum bir kez yeniden yapılmalıdır:\n\n"
                          f"  1. Şu klasörü o bilgisayara kopyalayın:\n      {istemci_klasoru}\n"
                          f"  2. İçindeki “{ag.ISTEMCI_KUR_BAT}” dosyasına çift tıklayın.\n\n"
                          "Klasör yeni sertifikayla kendiliğinden yenilendi. Yeni parmak izi bu pencerede yazıyor.")
        tk.Label(kok, justify="left", font=("Segoe UI", 10, "bold"), fg="#b91c1c", wraplength=760,
                 text="Sertifika yenilendi: her istemci bilgisayarda “Istemci_Kurulum” klasöründeki kurulum yeniden yapılmalı.").pack(padx=24, pady=(0, 6))
        kok.after(600, lambda: mb.showwarning("Sertifika yenilendi", yenileme_metni))
    cerceve = tk.Frame(kok); cerceve.pack(pady=(8, 6))
    tk.Button(cerceve, text="Bu bilgisayarda aç", width=24, command=lambda: webbrowser.open(yerel)).pack(side="left", padx=6)
    tk.Button(cerceve, text="İstemci kurulumunu hazırla", width=24, command=istemci_hazirla).pack(side="left", padx=6)
    cerceve2 = tk.Frame(kok); cerceve2.pack(pady=(0, 18))
    tk.Button(cerceve2, text="Bu bilgisayarda sertifikaya güven", width=24, command=guven).pack(side="left", padx=6)
    tk.Button(cerceve2, text="Sunucuyu durdur", width=24, command=kok.destroy).pack(side="left", padx=6)
    kok.protocol("WM_DELETE_WINDOW", kok.destroy)
    kok.mainloop()
    sureci_durdur(surec["p"])
    return 0


if __name__ == "__main__":
    sys.exit(calistir(sunucu_kipi if "--sunucu" in sys.argv else main))
