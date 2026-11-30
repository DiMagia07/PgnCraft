"""Log em arquivo e captura de erros inesperados (apoio ao usuário)."""
import logging
import logging.handlers
import os
import sys
import traceback

from . import config

MAX_BYTES = 512 * 1024
BACKUPS = 2


def log_path() -> str:
    return os.path.join(config.get_data_dir(), "pgncraft.log")


def setup_logging(level: int = logging.INFO) -> str:
    """Liga o log em arquivo (rotativo) e devolve o caminho do arquivo."""
    caminho = log_path()
    raiz = logging.getLogger()
    raiz.setLevel(level)
    tem_arquivo = any(
        isinstance(h, logging.handlers.RotatingFileHandler) for h in raiz.handlers
    )
    if not tem_arquivo:
        try:
            handler = logging.handlers.RotatingFileHandler(
                caminho, maxBytes=MAX_BYTES, backupCount=BACKUPS, encoding="utf-8"
            )
        except OSError:
            return caminho
        handler.setFormatter(
            logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s")
        )
        raiz.addHandler(handler)
    return caminho


def install_excepthook(on_crash=None) -> None:
    """Registra erros não tratados no log e avisa o usuário (se `on_crash`)."""

    def hook(tipo, valor, tb):
        texto = "".join(traceback.format_exception(tipo, valor, tb))
        logging.getLogger("pgncraft.crash").critical("Erro inesperado:\n%s", texto)
        if on_crash is None:
            sys.__excepthook__(tipo, valor, tb)
            return
        try:
            on_crash(texto)
        except Exception:  # noqa: BLE001 - o aviso nunca pode esconder o erro
            sys.__excepthook__(tipo, valor, tb)

    sys.excepthook = hook
