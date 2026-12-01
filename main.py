"""Ponto de entrada do PgnCraft."""
import logging
import sys

from PySide6.QtWidgets import QApplication, QMessageBox

from pgncraft import __version__, logs
from ui import theme
from ui.main_window import TITULO, MainWindow

_mutex = None   # mantém a trava de instância única viva durante o processo


def _ja_esta_aberto() -> bool:
    """Trava de instância única (dois apps abertos = dois bancos em WAL).

    Usa um mutex nomeado do Windows; não depende de QtNetwork.
    """
    global _mutex
    try:
        import ctypes

        _mutex = ctypes.windll.kernel32.CreateMutexW(None, False, "PgnCraft.InstanciaUnica")
        return ctypes.windll.kernel32.GetLastError() == 183  # ERROR_ALREADY_EXISTS
    except Exception:  # noqa: BLE001 - sem Windows/ctypes, segue sem trava
        return False


def _trazer_para_frente() -> None:
    """Best effort: restaura e foca a janela da instância que já está aberta."""
    try:
        import ctypes

        hwnd = ctypes.windll.user32.FindWindowW(None, TITULO)
        if hwnd:
            ctypes.windll.user32.ShowWindow(hwnd, 9)      # SW_RESTORE
            ctypes.windll.user32.SetForegroundWindow(hwnd)
    except Exception:  # noqa: BLE001
        pass


def main() -> int:
    caminho_log = logs.setup_logging()
    log = logging.getLogger("pgncraft")
    log.info("PgnCraft %s iniciando", __version__)

    app = QApplication(sys.argv)
    app.setApplicationName("PgnCraft")
    app.setStyle("Fusion")
    app.setStyleSheet(theme.QSS)
    app.setWindowIcon(theme.app_icon())

    if _ja_esta_aberto():
        _trazer_para_frente()
        QMessageBox.information(
            None, "PgnCraft",
            "O PgnCraft já está aberto.\n\n"
            "Feche a outra janela antes de abrir uma nova.",
        )
        return 0

    def avisar(_texto: str):
        QMessageBox.critical(
            None, "Erro inesperado",
            "O PgnCraft encontrou um erro inesperado.\n\n"
            f"Os detalhes foram salvos em:\n{caminho_log}\n\n"
            "Se o problema continuar, envie esse arquivo junto com o relato.",
        )

    logs.install_excepthook(avisar)

    win = MainWindow()
    win.show()
    codigo = app.exec()
    log.info("PgnCraft encerrado (código %s)", codigo)
    return codigo


if __name__ == "__main__":
    sys.exit(main())
