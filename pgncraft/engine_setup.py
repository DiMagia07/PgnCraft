"""Download do Stockfish (Windows) para a pasta engine/ ao lado do programa."""
import ctypes
import hashlib
import io
import os
import sys
import urllib.request
import zipfile

from . import config

BASE_URL = "https://github.com/official-stockfish/Stockfish/releases/download/sf_17/"
# O primeiro exige AVX2 (CPUs de 2013 em diante). O segundo é o build genérico,
# para processadores antigos — sem ele o motor abria e morria na hora.
# O SHA-256 é conferido depois do download: se o arquivo no servidor mudar,
# o app avisa em vez de executar um binário diferente.
ARQUIVOS = [
    ("stockfish-windows-x86-64-avx2.zip",
     "918ef7568b23d5f1a22ec188eefe7a2b19aa2fc81f132bafc60c58669c1b7d12"),
    ("stockfish-windows-x86-64.zip",
     "641719d7b00ceb3b3a8927cb31a251bcd0688ab0f57d2c1df5a18b4b61442024"),
]

# Constante de winnt.h (IsProcessorFeaturePresent)
_PF_AVX2 = 40


class DownloadCancelled(Exception):
    """Levantada quando o usuário cancela o download."""


def _cpu_has_avx2() -> bool:
    try:
        return bool(ctypes.windll.kernel32.IsProcessorFeaturePresent(_PF_AVX2))
    except (AttributeError, OSError):
        return False


def engine_dir() -> str:
    """Pasta onde o Stockfish é instalado (ao lado do .exe, ou na raiz do projeto)."""
    if getattr(sys, "frozen", False):
        root = os.path.dirname(sys.executable)
    else:
        root = config.PROJECT_DIR
    return os.path.join(root, "engine")


def download_stockfish(progress_cb=None, should_cancel=None) -> str:
    """Baixa e instala o Stockfish. Retorna o caminho do .exe. Levanta exceção se falhar.

    progress_cb(baixado_bytes, total_bytes) é chamado durante o download e
    should_cancel() é consultado antes de cada pedaço.
    """
    dest_dir = engine_dir()
    dest = os.path.join(dest_dir, "stockfish.exe")
    if os.path.isfile(dest):
        return dest
    os.makedirs(dest_dir, exist_ok=True)

    nomes = list(ARQUIVOS)
    if not _cpu_has_avx2():
        nomes.reverse()

    erros = []
    for nome, esperado in nomes:
        try:
            return _baixar(nome, esperado, dest, progress_cb, should_cancel)
        except DownloadCancelled:
            raise
        except Exception as exc:  # noqa: BLE001
            erros.append(f"{nome}: {exc}")

    detalhe = "\n".join(erros)
    raise RuntimeError(
        "Não foi possível baixar o Stockfish automaticamente.\n"
        f"{detalhe}\n\n"
        "Baixe manualmente em https://stockfishchess.org/download/ e salve o "
        "arquivo como engine\\stockfish.exe, na pasta do programa."
    )


def _baixar(nome: str, esperado: str, dest: str, progress_cb, should_cancel) -> str:
    url = BASE_URL + nome
    buf = io.BytesIO()
    with urllib.request.urlopen(url, timeout=30) as r:
        total = int(r.headers.get("Content-Length") or 0)
        while True:
            if should_cancel is not None and should_cancel():
                raise DownloadCancelled()
            chunk = r.read(256 * 1024)
            if not chunk:
                break
            buf.write(chunk)
            if progress_cb:
                progress_cb(buf.tell(), total)

    dados = buf.getvalue()
    if esperado:
        obtido = hashlib.sha256(dados).hexdigest()
        if obtido != esperado:
            raise RuntimeError(
                "o arquivo baixado não confere com o esperado (SHA-256). "
                "Pode ter havido alteração no servidor ou corrupção no download."
            )

    with zipfile.ZipFile(io.BytesIO(dados)) as z:
        for info in z.infolist():
            base = os.path.basename(info.filename).lower()
            if base.startswith("stockfish") and base.endswith(".exe"):
                tmp = dest + ".part"
                with open(tmp, "wb") as f:
                    f.write(z.read(info))
                os.replace(tmp, dest)
                return dest
    raise RuntimeError("stockfish.exe não encontrado dentro do arquivo baixado.")
