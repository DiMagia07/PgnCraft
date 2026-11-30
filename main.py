"""Ponto de entrada do PgnCraft."""
import logging
import sys

from PySide6.QtWidgets import QApplication, QMessageBox

from pgncraft import __version__, logs
from ui import theme
from ui.main_window import MainWindow


def main():
    caminho_log = logs.setup_logging()
    log = logging.getLogger("pgncraft")
    log.info("PgnCraft %s iniciando", __version__)

    app = QApplication(sys.argv)
    app.setApplicationName("PgnCraft")
    app.setStyle("Fusion")
    app.setStyleSheet(theme.QSS)
    app.setWindowIcon(theme.app_icon())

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
    sys.exit(codigo)


if __name__ == "__main__":
    main()
