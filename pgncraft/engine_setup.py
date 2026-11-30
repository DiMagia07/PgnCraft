"""Download do Stockfish (Windows) para a pasta engine/ ao lado do programa."""
import io
import os
import sys
import urllib.request
import zipfile

from . import config

BASE_URL = "https://github.com/official-stockfish/Stockfish/releases/download/sf_17/"
ARQUIVOS = ["stockfish-windows-x86-64-avx2.zip", "stockfish-windows-x86-64.zip"]


def engine_dir() -> str:
    """Pasta onde o Stockfish é instalado (ao lado do .exe, ou na raiz do projeto)."""
    if getattr(sys, "frozen", False):
        root = os.path.dirname(sys.executable)
    else:
        root = config.PROJECT_DIR
    return os.path.join(root, "engine")


def download_stockfish(progress_cb=None) -> str:
    """Baixa e instala o Stockfish. Retorna o caminho do .exe. Levanta exceção se falhar.

    progress_cb(baixado_bytes, total_bytes) é chamado durante o download.
    """
    dest_dir = engine_dir()
    dest = os.path.join(dest_dir, "stockfish.exe")
    if os.path.isfile(dest):
        return dest
    os.makedirs(dest_dir, exist_ok=True)

    url = BASE_URL + ARQUIVOS[0]
    buf = io.BytesIO()
    with urllib.request.urlopen(url, timeout=60) as r:
        total = int(r.headers.get("Content-Length") or 0)
        while True:
            chunk = r.read(256 * 1024)
            if not chunk:
                break
            buf.write(chunk)
            if progress_cb:
                progress_cb(buf.tell(), total)

    with zipfile.ZipFile(buf) as z:
        for info in z.infolist():
            base = os.path.basename(info.filename).lower()
            if base.startswith("stockfish") and base.endswith(".exe"):
                tmp = dest + ".part"
                with open(tmp, "wb") as f:
                    f.write(z.read(info))
                os.replace(tmp, dest)
                return dest
    raise RuntimeError("stockfish.exe não encontrado dentro do arquivo baixado.")
