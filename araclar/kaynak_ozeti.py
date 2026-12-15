"""Programın kaynak durumunun özeti (derle.py damgası ve dagit.py denetimi için; mimari incelemesi 24.11.2026).
git'in izlediği ve izlemediği (yoksayılmayan) program, planlama ve araç dosyalarının içeriğinden hesaplanır."""
import hashlib
import shutil
import subprocess
from pathlib import Path

PROJE = Path(__file__).resolve().parent.parent
GIT = r"C:\Program Files\Git\cmd\git.exe"
_ATLANAN = {".venv", "__pycache__", "veri", "node_modules", ".git"}


def _dosyalar():
    """git'in izlediği ve izlemediği (yoksayılmayan) dosyalar; git yoksa ya da klasör bir git deposu değilse (ör. açık kopya)
    klasördeki dosyalar (sanal ortam, veri ve önbellek klasörleri hariç) – derleme düşmez."""
    git = GIT if Path(GIT).exists() else shutil.which("git")
    if git:
        r = subprocess.run([git, "-C", str(PROJE), "-c", "core.quotepath=off", "ls-files", "-co", "--exclude-standard", "--", "program", "planlama",
                            "araclar", "derle.py"], capture_output=True)
        if r.returncode == 0:
            return set(r.stdout.decode("utf-8").splitlines())
    sonuc = set()
    for kok in ("program", "planlama", "araclar"):
        for y in (PROJE / kok).rglob("*"):
            if y.is_file() and not _ATLANAN & set(y.relative_to(PROJE).parts) and y.suffix != ".pyc":
                sonuc.add(y.relative_to(PROJE).as_posix())
    if (PROJE / "derle.py").is_file():
        sonuc.add("derle.py")
    return sonuc


def ozet():
    h = hashlib.sha256()
    for ad in sorted(_dosyalar()):
        yol = PROJE / ad
        if ad.endswith("Kayit_Ucreti_Planlama.html") or not yol.is_file():
            continue                    # derleme ürünü (her derlemede yeniden yazılır)
        h.update(ad.encode("utf-8") + b"\0" + yol.read_bytes() + b"\0")
    return h.hexdigest()
