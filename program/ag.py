# Tüm hakları Dijital Eğitim'e aittir.
import base64
import json
import os
import socket
import subprocess
from datetime import datetime, timedelta
from pathlib import Path

PORT = 8765
GECERLILIK_YIL = 5
GIZLI = 0x08000000 if os.name == "nt" else 0


def veri_klasoru():
    return Path(os.environ["FATURA_VERI_KLASORU"]) if os.environ.get("FATURA_VERI_KLASORU") else Path(__file__).resolve().parent / "veri"


def klasor():
    return veri_klasoru() / "sertifika"


def dosyalar():
    k = klasor()
    return {"crt": k / "sunucu.crt", "key": k / "sunucu.key", "cer": k / "sunucu.cer", "bilgi": k / "bilgi.json"}


def bilgisayar_adi():
    return socket.gethostname()


def yerel_adresler():
    adresler = set()
    try:
        for bilgi in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            ip = bilgi[4][0]
            if not ip.startswith("127."):
                adresler.add(ip)
    except OSError:
        pass
    return sorted(adresler)


def _uzunluk(n):
    if n < 0x80:
        return bytes([n])
    b = n.to_bytes((n.bit_length() + 7) // 8, "big")
    return bytes([0x80 | len(b)]) + b


def _tamsayi(b):
    b = b.lstrip(b"\x00") or b"\x00"
    if b[0] & 0x80:
        b = b"\x00" + b
    return b"\x02" + _uzunluk(len(b)) + b


def _pem(etiket, der):
    g = base64.b64encode(der).decode("ascii")
    return f"-----BEGIN {etiket}-----\n" + "\n".join(g[i:i + 64] for i in range(0, len(g), 64)) + f"\n-----END {etiket}-----\n"


def rsa_anahtari_der(p):
    alanlar = [b"\x00"] + [base64.b64decode(p[a]) for a in ("Modulus", "Exponent", "D", "P", "Q", "DP", "DQ", "InverseQ")]
    govde = b"".join(_tamsayi(x) for x in alanlar)
    return b"\x30" + _uzunluk(len(govde)) + govde


def _der_oku(veri, i=0):
    etiket, n = veri[i], veri[i + 1]
    i += 2
    if n & 0x80:
        k = n & 0x7F
        n = int.from_bytes(veri[i:i + k], "big")
        i += k
    if i + n > len(veri):
        raise ValueError("DER kesik")
    return etiket, veri[i:i + n], i + n


def rsa_anahtari_coz(pem):
    govde = base64.b64decode("".join(s for s in pem.splitlines() if s and not s.startswith("-----")))
    etiket, dizi, _ = _der_oku(govde)
    if etiket != 0x30:
        raise ValueError("RSA anahtarı değil")
    sayilar, i = [], 0
    while i < len(dizi):
        etiket, deger, i = _der_oku(dizi, i)
        if etiket != 0x02:
            raise ValueError("RSA anahtarı değil")
        sayilar.append(deger.lstrip(b"\x00") or b"\x00")
    if len(sayilar) != 9 or sayilar[0] != b"\x00":
        raise ValueError("RSA anahtarı değil")
    n = len(sayilar[1])
    boy = {"Modulus": n, "Exponent": len(sayilar[2]), "D": n, **{a: (n + 1) // 2 for a in ("P", "Q", "DP", "DQ", "InverseQ")}}
    return {a: base64.b64encode(s.rjust(boy[a], b"\x00")).decode("ascii")
            for a, s in zip(("Modulus", "Exponent", "D", "P", "Q", "DP", "DQ", "InverseQ"), sayilar[1:])}


_BETIK = r"""
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Security
$ad = $env:SERT_AD
$rsa = New-Object System.Security.Cryptography.RSACryptoServiceProvider(2048)
# Mevcut anahtar verildiyse (standart giristen, JSON) yeni anahtar uretilmez: sertifika ayni anahtar ciftiyle yeniden duzenlenir
$giris = [Console]::In.ReadToEnd()
if ($giris -and $giris.Trim()) {
    $j = $giris | ConvertFrom-Json
    $prm = New-Object System.Security.Cryptography.RSAParameters
    $prm.Modulus = [Convert]::FromBase64String($j.Modulus); $prm.Exponent = [Convert]::FromBase64String($j.Exponent)
    $prm.D = [Convert]::FromBase64String($j.D); $prm.P = [Convert]::FromBase64String($j.P); $prm.Q = [Convert]::FromBase64String($j.Q)
    $prm.DP = [Convert]::FromBase64String($j.DP); $prm.DQ = [Convert]::FromBase64String($j.DQ)
    $prm.InverseQ = [Convert]::FromBase64String($j.InverseQ)
    $rsa.ImportParameters($prm)
}
# Kurum (O) alani yalniz yeni duzenlenen sertifikada guncel addir (28.11.2026; Okulist 14.12.2026); yenileme_nedeni ona bakmaz, eski sertifika bu yuzden yenilenmez
$dn = New-Object System.Security.Cryptography.X509Certificates.X500DistinguishedName("CN=$ad, O=Okulist")
$req = New-Object System.Security.Cryptography.X509Certificates.CertificateRequest($dn, $rsa,
    [System.Security.Cryptography.HashAlgorithmName]::SHA256, [System.Security.Cryptography.RSASignaturePadding]::Pkcs1)
$san = New-Object System.Security.Cryptography.X509Certificates.SubjectAlternativeNameBuilder
foreach ($d in ($env:SERT_DNS -split ',')) { if ($d) { $san.AddDnsName($d) } }
foreach ($i in ($env:SERT_IP -split ',')) { if ($i) { $san.AddIpAddress([System.Net.IPAddress]::Parse($i)) } }
$req.CertificateExtensions.Add($san.Build())
# CA:false (27.11.2026): sunucu sertifikasi baska sertifika imzalayamaz
$req.CertificateExtensions.Add((New-Object System.Security.Cryptography.X509Certificates.X509BasicConstraintsExtension($false, $false, 0, $true)))
$ku =[System.Security.Cryptography.X509Certificates.X509KeyUsageFlags]::DigitalSignature -bor [System.Security.Cryptography.X509Certificates.X509KeyUsageFlags]::KeyEncipherment
$req.CertificateExtensions.Add((New-Object System.Security.Cryptography.X509Certificates.X509KeyUsageExtension($ku, $true)))
$eku = New-Object System.Security.Cryptography.OidCollection
[void]$eku.Add((New-Object System.Security.Cryptography.Oid("1.3.6.1.5.5.7.3.1")))
$req.CertificateExtensions.Add((New-Object System.Security.Cryptography.X509Certificates.X509EnhancedKeyUsageExtension($eku, $false)))
$bas = [DateTimeOffset]::Now.AddDays(-1)
$cert = $req.CreateSelfSigned($bas, $bas.AddYears([int]$env:SERT_YIL))
$p = $rsa.ExportParameters($true)
$c = @{ cert = [Convert]::ToBase64String($cert.RawData); bitis = $cert.NotAfter.ToString('yyyy-MM-dd'); parmak = $cert.Thumbprint }
foreach ($a in 'Modulus','Exponent','D','P','Q','DP','DQ','InverseQ') { $c[$a] = [Convert]::ToBase64String($p.$a) }
$rsa.Clear()
[Console]::Out.Write(($c | ConvertTo-Json -Compress))
"""


def _mevcut_anahtar():
    try:
        return rsa_anahtari_coz(dosyalar()["key"].read_text(encoding="ascii"))
    except (OSError, ValueError):
        return None


def sertifika_uret(ad=None, adresler=None, yil=GECERLILIK_YIL, anahtar_koru=True, neden=None):
    import ssl
    ad = ad or bilgisayar_adi()
    adresler = yerel_adresler() if adresler is None else list(adresler)
    ortam = dict(os.environ, SERT_AD=ad, SERT_DNS=",".join(dict.fromkeys([ad, ad.lower(), "localhost"])),
                 SERT_IP=",".join(["127.0.0.1", *adresler]), SERT_YIL=str(int(yil)))
    onceki = sertifika_bilgisi() or {}
    anahtar = _mevcut_anahtar() if anahtar_koru else None

    def calistir(giris):
        return subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-Command", _BETIK],
                              input=giris, capture_output=True, text=True, timeout=120, env=ortam, creationflags=GIZLI)
    r = calistir(json.dumps(anahtar) if anahtar else "")
    if anahtar and (r.returncode != 0 or not r.stdout.strip().startswith("{")):
        anahtar = None
        r = calistir("")
    if r.returncode != 0 or not r.stdout.strip().startswith("{"):
        raise RuntimeError("Sertifika üretilemedi (Windows .NET 4.7.2 ya da üstü gerekir). Ayrıntı: " + (r.stderr or r.stdout)[-400:])
    c = json.loads(r.stdout)
    d = dosyalar()
    klasor().mkdir(parents=True, exist_ok=True)
    cer = base64.b64decode(c["cert"])
    gecici = {a: Path(str(y) + ".yeni") for a, y in d.items()}
    gecici["crt"].write_text(_pem("CERTIFICATE", cer), encoding="ascii")
    gecici["key"].write_text(_pem("RSA PRIVATE KEY", rsa_anahtari_der(c)), encoding="ascii")
    gecici["cer"].write_bytes(cer)
    bilgi = {"ad": ad, "adresler": adresler, "bitis": c["bitis"], "parmak_izi": c["parmak"], "uretim": datetime.now().isoformat(timespec="seconds"),
             "anahtar_korundu": bool(anahtar), "neden": neden, "onceki_parmak_izi": onceki.get("parmak_izi")}
    gecici["bilgi"].write_text(json.dumps(bilgi, ensure_ascii=False, indent=2), encoding="utf-8")
    baglam = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    baglam.load_cert_chain(str(gecici["crt"]), str(gecici["key"]))
    for a, y in d.items():
        os.replace(gecici[a], y)
    return bilgi


def sertifika_bilgisi():
    d = dosyalar()
    if not all(d[a].exists() for a in ("crt", "key", "cer", "bilgi")):
        return None
    try:
        return json.loads(d["bilgi"].read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


YENILEME_NEDENLERI = {"ilk": "ilk kurulum", "bozuk": "sertifika dosyaları eksik ya da bozuk", "ad": "bilgisayarın adı değişti",
                      "sure": "sertifikanın süresi dolmak üzere"}


def yenileme_nedeni(ad=None):
    import ssl
    d = dosyalar()
    if not any(d[a].exists() for a in ("crt", "key", "cer", "bilgi")):
        return "ilk"
    b = sertifika_bilgisi()
    if not b or not b.get("parmak_izi"):
        return "bozuk"
    try:
        ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER).load_cert_chain(str(d["crt"]), str(d["key"]))
    except (OSError, ValueError):
        return "bozuk"
    if str(b.get("ad") or "").lower() != (ad or bilgisayar_adi()).lower():
        return "ad"
    if b.get("bitis", "") <= (datetime.now() + timedelta(days=30)).strftime("%Y-%m-%d"):
        return "sure"
    return None


def sertifika_hazirla():
    neden = yenileme_nedeni()
    if neden is None:
        return sertifika_bilgisi(), False
    return sertifika_uret(bilgisayar_adi(), yerel_adresler(), neden=neden), True


def kapsanmayan_adresler(bilgi=None):
    b = bilgi or sertifika_bilgisi() or {}
    return [ip for ip in yerel_adresler() if ip not in (b.get("adresler") or [])]


def adresler_metni(bilgi=None):
    b = bilgi or sertifika_bilgisi() or {"ad": bilgisayar_adi(), "adresler": yerel_adresler()}
    guncel = yerel_adresler() if str(b.get("ad") or "").lower() == bilgisayar_adi().lower() else []
    return [f"https://{b['ad']}:{PORT}"] + [f"https://{ip}:{PORT}" for ip in guncel or b.get("adresler") or []]


KUR_PS1 = r'''# __URUN__ – istemci kurulumu. Tüm hakları Dijital Eğitim'e aittir.
# Bu bilgisayara program KURULMAZ ve veri yazılmaz: yalnız masaüstüne, sunucudaki programı açan bir kısayol konur.
param([switch]$Kaldir)
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Windows.Forms
$Urun = '__URUN__'
$Baslik = "$Urun – istemci kurulumu"
$Adresler = @(__ADRESLER__)
$Parmak = '__PARMAK__'
# OKULIST_KUR_TEST: yalnız program testleri (sahte masaüstü; pencere açılmaz, sorulara 'Hayır', iletiler çıktıya yazılır)
$TestKip = [bool]$env:OKULIST_KUR_TEST
$Masaustu = if ($TestKip) { $env:OKULIST_KUR_TEST } else { [Environment]::GetFolderPath('Desktop') }
$Klasor = Join-Path $env:LOCALAPPDATA 'OkulistIstemci'
$Kisayol = Join-Path $Masaustu "$Urun.lnk"
$KisayolAg = Join-Path $Masaustu "$Urun (ağ).lnk"       # aynı adlı başka (kullanıcının) kısayol varsa bizimki bu adla yazılır
$Burasi = Split-Path -Parent $MyInvocation.MyCommand.Path
# test kipinde ileti doğrudan konsola (Write-Output dönüş değerine karışır ve 'evet' sayılırdı)
function Sor($metin) { if ($TestKip) { [Console]::Out.WriteLine("SORU: $metin"); return $false }
                       return [System.Windows.Forms.MessageBox]::Show($metin, $Baslik, 'YesNo', 'Question') -eq 'Yes' }
function Bilgi($metin) { if ($TestKip) { [Console]::Out.WriteLine("BİLGİ: $metin"); return }
                         [void][System.Windows.Forms.MessageBox]::Show($metin, $Baslik, 'OK', 'Information') }
# Kısayol bu kurulumun mu? Yalnız kendi tarayıcı profili klasörünü (OkulistIstemci / eski OkulKayitIstemci) açan kısayol bizimdir;
# başka kısayol silinmez, üzerine yazılmaz (14.12.2026: aynı adlı yabancı kısayol siliniyor / değişiyordu).
function BizimMi($yol) {
    if (-not (Test-Path -LiteralPath $yol)) { return $false }
    try { $a = (New-Object -ComObject WScript.Shell).CreateShortcut($yol).Arguments } catch { return $false }
    return ($a -like '*OkulistIstemci*' -or $a -like '*OkulKayitIstemci*')
}
# Klasörü silmeyi dener; açık pencere dosyayı tutuyorsa betik durmaz (kilitli eski profil kurulumu yarıda kesiyordu).
function KlasorSil($yol) {
    if (-not (Test-Path -LiteralPath $yol)) { return $true }
    try { Remove-Item -LiteralPath $yol -Recurse -Force -ErrorAction Stop; return $true } catch { return $false }
}
# Önceki kurulumların kısayolları: eski adlı istemci kısayolu ve başka düzeyin Okulist adıyla kurulan kısayol. Yalnız bu kurulumun
# oluşturduğu (kendi tarayıcı profili klasörünü açan) kısayol silinir; kullanıcının başka kısayoluna dokunulmaz.
$ESKI_ISTEMCI_KISAYOLLARI = @('Öğrenci Kayıt.lnk', __URUN_KISAYOLLARI__)
$ESKI_ISTEMCI_KLASOR = Join-Path $env:LOCALAPPDATA 'OkulKayitIstemci'
function EskiKisayollariKaldir($haric) {
    foreach ($ad in $ESKI_ISTEMCI_KISAYOLLARI) {
        $yol = Join-Path $Masaustu $ad
        if ($yol -ne $haric -and (BizimMi $yol)) { Remove-Item -LiteralPath $yol -Force }
    }
}

if ($Kaldir) {
    $yabanci = @()
    foreach ($yol in @($Kisayol, $KisayolAg)) {
        if (BizimMi $yol) { Remove-Item -LiteralPath $yol -Force }
        elseif (Test-Path -LiteralPath $yol) { $yabanci += (Split-Path -Leaf $yol) }
    }
    EskiKisayollariKaldir $null
    $c = Get-ChildItem Cert:\CurrentUser\Root | Where-Object { $_.Thumbprint -eq $Parmak }
    if ($c -and (Sor 'Kurulumda eklenen sunucu sertifikası da kaldırılsın mı? (Windows ayrıca onay isteyecek.)')) { $c | Remove-Item }
    $s1 = KlasorSil $Klasor; $s2 = KlasorSil $ESKI_ISTEMCI_KLASOR; $silindi = $s1 -and $s2     # ikisi de denenir (kısa devre yok)
    $not = ''
    if ($yabanci) { $not += "`n`nMasaüstündeki '" + ($yabanci -join "', '") + "' bu kurulumun değil (başka bir programı açıyor); dokunulmadı." }
    # kalan klasör(ler) adıyla söylenir (yalnız eski klasör kilitliyken yeni klasörün adı yazılıyordu)
    if (-not $silindi) { $not += "`n`nŞu klasör açık bir pencerede kullanılıyor; pencere kapanınca silinebilir: " + ((@(@($Klasor, $s1), @($ESKI_ISTEMCI_KLASOR, $s2)) | Where-Object { -not $_[1] } | ForEach-Object { $_[0] }) -join ', ') }
    Bilgi ('Kısayol kaldırıldı.' + $(if ($not) { $not } else { ' Bu bilgisayarda programa ait başka bir şey kalmadı.' }))
    exit 0
}

# 1) Sunucuya ulaşılıyor mu?
$Adres = $null
foreach ($a in $Adresler) {
    $u = [Uri]$a
    try { $t = New-Object Net.Sockets.TcpClient; $iar = $t.BeginConnect($u.Host, $u.Port, $null, $null)
          if ($iar.AsyncWaitHandle.WaitOne(3000) -and $t.Connected) { $Adres = $a }; $t.Close() } catch { }
    if ($Adres) { break }
}
if (-not $Adres) {
    $Adres = $Adresler[0]
    Bilgi ("Sunucuya şu an ulaşılamadı. Sunucu bilgisayarda sunucu penceresi (Sunucu Baslat) açık olmalı ve iki bilgisayar aynı ağda olmalı.`n`n" +
           "Kısayol yine de kurulacak: $Adres")
}

# 2) Tarayıcı (Edge, yoksa Chrome)
$Tarayici = @("${env:ProgramFiles(x86)}\Microsoft\Edge\Application\msedge.exe", "$env:ProgramFiles\Microsoft\Edge\Application\msedge.exe",
              "$env:ProgramFiles\Google\Chrome\Application\chrome.exe", "$env:LOCALAPPDATA\Google\Chrome\Application\chrome.exe") |
            Where-Object { Test-Path -LiteralPath $_ } | Select-Object -First 1
if (-not $Tarayici) { Bilgi 'Microsoft Edge ya da Google Chrome bulunamadı. Programı açmak için bunlardan biri gerekir.'; exit 1 }

# 3) Kısayol (adres çubuğu olmayan ayrı pencere; bu kısayola özel tarayıcı profili). Aynı adla başka bir kısayol varsa üzerine
#    yazılmaz: bizimki "<ürün> (ağ)" adıyla yazılır; o ad da başkasınınsa kurulum durur ve söyler.
$AdNotu = ''
if ((Test-Path -LiteralPath $Kisayol) -and -not (BizimMi $Kisayol)) {
    if ((Test-Path -LiteralPath $KisayolAg) -and -not (BizimMi $KisayolAg)) {
        Bilgi ("Masaüstünde '$Urun' ve '$Urun (ağ)' adlı, başka bir programı açan kısayollar var; onlara dokunulmadı ve kurulum yapılmadı.`n`n" +
               "Bu kısayollardan birinin adını değiştirip kurulumu yeniden çalıştırın.")
        exit 1
    }
    $AdNotu = "`n`nMasaüstündeki '$Urun' kısayolu başka bir programı açtığı için ona dokunulmadı; programın kısayolu '$Urun (ağ)' adıyla kuruldu."
    $Kisayol = $KisayolAg
}
EskiKisayollariKaldir $Kisayol
if ($Kisayol -ne $KisayolAg -and (BizimMi $KisayolAg)) { Remove-Item -LiteralPath $KisayolAg -Force }   # önceki kurulumun (ağ) kısayolu
New-Item -ItemType Directory -Force -Path $Klasor | Out-Null
Copy-Item -LiteralPath (Join-Path $Burasi 'simge.ico') -Destination (Join-Path $Klasor 'simge.ico') -Force
$sh = New-Object -ComObject WScript.Shell
$k = $sh.CreateShortcut($Kisayol)
$k.TargetPath = $Tarayici
$k.Arguments = "--app=$Adres --user-data-dir=`"$Klasor\profil`" --no-first-run --no-default-browser-check"
$k.IconLocation = (Join-Path $Klasor 'simge.ico')
$k.Description = $Urun
$k.Save()
# eski adlı kurulumun profil klasörü, yeni kısayol yazıldıktan SONRA silinir; açık pencere tutuyorsa kurulum yine tamamdır
if (-not (KlasorSil $ESKI_ISTEMCI_KLASOR)) {
    $AdNotu += "`n`nEski kurulumun klasörü şu an açık bir pencerede kullanılıyor; pencere kapanınca silinebilir: $ESKI_ISTEMCI_KLASOR"
}

# 4) Sertifika (isteğe bağlı; Windows güvenlik ayarıdır, yalnız onay verilirse ve yalnız bu kullanıcı için eklenir)
$var = Get-ChildItem Cert:\CurrentUser\Root | Where-Object { $_.Thumbprint -eq $Parmak }
if (-not $var) {
    if (Sor ("Bağlantı şifrelidir. Tarayıcının her açılışta 'güvenli değil' uyarısı vermemesi için bu bilgisayarın okul sunucusunun " +
             "sertifikasına güvenmesi gerekir.`n`nSertifika yalnız bu Windows kullanıcısı için eklensin mi? Windows ayrıca bir güvenlik " +
             "uyarısıyla onay isteyecek; parmak izi: $Parmak")) {
        try { Import-Certificate -FilePath (Join-Path $Burasi 'sunucu.cer') -CertStoreLocation Cert:\CurrentUser\Root | Out-Null }
        catch { Bilgi 'Sertifika eklenmedi. Program yine açılır; tarayıcı uyarısında Gelişmiş > Devam et seçilir.' }
    }
}
Bilgi ("Kurulum tamam. Masaüstündeki '" + [IO.Path]::GetFileNameWithoutExtension($Kisayol) + "' simgesiyle programı açın ve kendi kullanıcı " +
       "adınızla girin.`n`nAdres: $Adres" + $AdNotu)
'''

KUR_BAT = '@echo off\r\nrem Okulist - istemci kurulumu. Kaldirmak icin: Okulist_Istemci_Kur.bat /kaldir\r\nif /i "%~1"=="/kaldir" (\r\n  powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0kur.ps1" -Kaldir\r\n) else (\r\n  powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0kur.ps1"\r\n)\r\nif errorlevel 1 pause\r\n'

ISTEMCI_OKUBENI = """{urun_buyuk} – İSTEMCİ KURULUMU
Tüm hakları Dijital Eğitim'e aittir.

Bu klasör, ofis ağındaki başka bir bilgisayardan okul programına bağlanmak içindir. O bilgisayara program KURULMAZ ve
hiçbir veri yazılmaz; yalnız masaüstüne "{urun}" kısayolu konur. Bütün kayıtlar sunucu bilgisayarda durur.

Kurmak için : klasörü o bilgisayara kopyalayın, "Okulist_Istemci_Kur.bat" dosyasına çift tıklayın.
Kaldırmak için: komut isteminde "Okulist_Istemci_Kur.bat /kaldir" (ya da masaüstündeki kısayolu silin).

Kurulum, bağlantının "güvenli değil" uyarısı vermemesi için sunucunun sertifikasına güvenilmesini önerir. Bu isteğe bağlıdır,
yalnız o Windows kullanıcısı için yapılır ve Windows ayrıca onay ister. Parmak izi aşağıdadır; sunucu penceresindekiyle aynı olmalıdır.

Sunucu: {ad}   Parmak izi: {parmak}
Adresler:
{adresler}

Sunucu bilgisayarda "Sunucu Başlat (ağdan kullanım)" kısayoluyla açılan sunucu penceresi açık olmalıdır. Kullanıcılar, Kayıt ayarları > Kullanıcılar'dan yöneticinin verdiği ad ve
şifreyle girer. Yalnız öğrenci kaydı yapacak kişiye "Ön kayıt" rolü verin: mali bilgileri görmez.
"""


ISTEMCI_KUR_BAT = "Okulist_Istemci_Kur.bat"
ISTEMCI_KLASORU = "Okulist_Istemci"
ESKI_ISTEMCI_DOSYALARI = ("Ogrenci_Kayit_Kur.bat",)


def _istemci_duzeyi():
    import modul
    try:
        d = modul.etkin_durum()["duzey"]
    except Exception:
        d = 1
    return max(1, int(d or 0))


def istemci_urun_adi():
    import modul
    return modul.URUN_ADLARI[_istemci_duzeyi()]


def _urun_simgesi():
    import modul
    return modul.simge_yolu(_istemci_duzeyi())


def istemci_paketi(hedef_klasor=None, simge=None):
    import io
    import zipfile
    b = sertifika_bilgisi()
    if not b:
        raise RuntimeError("Önce sunucu bilgisayarda “Sunucu Başlat (ağdan kullanım)” kısayolu bir kez çalıştırılmalı (sertifika orada üretilir).")
    import modul
    adresler = adresler_metni(b)
    urun = istemci_urun_adi()
    oteki = ", ".join(f"'{u}{ek}.lnk'" for d, u in sorted(modul.URUN_ADLARI.items()) if d >= 1 and u != urun for ek in ("", " (ağ)"))
    dosya = {
        "kur.ps1": ("\ufeff" + KUR_PS1.replace("__ADRESLER__", ", ".join(f"'{a}'" for a in adresler))
                    .replace("__PARMAK__", b["parmak_izi"]).replace("__URUN_KISAYOLLARI__", oteki).replace("__URUN__", urun)).encode("utf-8"),
        ISTEMCI_KUR_BAT: KUR_BAT.encode("ascii"),
        "OKUBENI.txt": ("\ufeff" + ISTEMCI_OKUBENI.format(ad=b["ad"], parmak=b["parmak_izi"], urun=urun, urun_buyuk=urun.replace("i", "İ").upper(),
                                                          adresler="\n".join("  " + a for a in adresler))).encode("utf-8"),
        "sunucu.cer": dosyalar()["cer"].read_bytes(),
        "simge.ico": Path(simge or _urun_simgesi()).read_bytes(),
    }
    if hedef_klasor:
        h = Path(hedef_klasor)
        h.mkdir(parents=True, exist_ok=True)
        for ad, veri in dosya.items():
            (h / ad).write_bytes(veri)
        for ad in ESKI_ISTEMCI_DOSYALARI:
            (h / ad).unlink(missing_ok=True)
    tampon = io.BytesIO()
    with zipfile.ZipFile(tampon, "w", zipfile.ZIP_DEFLATED) as z:
        for ad, veri in dosya.items():
            z.writestr(f"{ISTEMCI_KLASORU}/{ad}", veri)
    return tampon.getvalue()


def guven_ekle():
    yol = str(dosyalar()["cer"]).replace("'", "''")
    r = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command",
                        f"Import-Certificate -FilePath '{yol}' -CertStoreLocation Cert:\\CurrentUser\\Root | Out-Null"],
                       capture_output=True, text=True, timeout=300, creationflags=GIZLI)
    return r.returncode == 0, (r.stderr or "").strip()[-300:]
