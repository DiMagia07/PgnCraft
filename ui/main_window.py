"""Janela principal: barra lateral + telas (nova partida, histórico, análise, resumo)."""
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QButtonGroup, QFrame, QHBoxLayout, QLabel, QMainWindow, QMessageBox,
    QProgressDialog, QPushButton, QStackedWidget, QVBoxLayout, QWidget,
)

from pgncraft import config, database, pgn_reader
from . import theme
from .analysis_view import AnalysisView
from .import_view import ImportView
from .saved_view import SavedView
from .summary_view import SummaryView
from .worker import AnalysisWorker, DownloadWorker

PAGE_IMPORT, PAGE_SAVED, PAGE_ANALYSIS, PAGE_SUMMARY = range(4)


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("PgnCraft — Análise de partidas de xadrez")
        self.setWindowIcon(theme.app_icon())
        self.resize(1360, 860)
        self.setMinimumSize(1020, 680)

        self.config_store = config.ConfigStore()
        self.db = database.Database()
        self.stockfish_path = config.find_stockfish()
        self.worker = None
        self.progress = None
        self.current_ga = None

        central = QWidget()
        root = QHBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        root.addWidget(self._build_sidebar())

        self.stack = QStackedWidget()
        root.addWidget(self.stack, 1)
        self.setCentralWidget(central)

        self.import_view = ImportView(self.config_store)
        self.saved_view = SavedView()
        self.analysis_view = AnalysisView()
        self.summary_view = SummaryView()
        for w in (self.import_view, self.saved_view, self.analysis_view, self.summary_view):
            self.stack.addWidget(w)

        self.import_view.analisar.connect(self._start_analysis)
        self.saved_view.abrir.connect(self._open_saved)
        self.saved_view.excluir.connect(self._delete_saved)
        self.analysis_view.ver_resumo.connect(lambda: self._goto(PAGE_SUMMARY))
        self.analysis_view.jogador_escolhido.connect(
            lambda n: self.config_store.set("player_name", n)
        )
        self.summary_view.voltar.connect(lambda: self._goto(PAGE_ANALYSIS))

        self._goto(PAGE_IMPORT)
        self.dl_worker = None
        if not self.stockfish_path:
            QTimer.singleShot(500, self._offer_download)

    # ------------------------------------------------------------ barra lateral

    def _build_sidebar(self) -> QFrame:
        bar = QFrame()
        bar.setObjectName("sidebar")
        bar.setFixedWidth(230)
        lay = QVBoxLayout(bar)
        lay.setContentsMargins(0, 22, 0, 16)
        lay.setSpacing(0)

        brand = QHBoxLayout()
        brand.setContentsMargins(18, 0, 18, 0)
        brand.setSpacing(12)
        logo = QLabel()
        pm = QPixmap(theme.asset("icon.png"))
        if not pm.isNull():
            logo.setPixmap(pm.scaled(46, 46, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        names = QVBoxLayout()
        names.setSpacing(0)
        n1 = QLabel("PgnCraft")
        n1.setObjectName("brandName")
        n2 = QLabel("análise de partidas")
        n2.setObjectName("brandTag")
        names.addWidget(n1)
        names.addWidget(n2)
        brand.addWidget(logo)
        brand.addLayout(names)
        brand.addStretch(1)
        lay.addLayout(brand)
        lay.addSpacing(26)

        self.nav_group = QButtonGroup(self)
        self.nav_group.setExclusive(True)
        self.nav_buttons = {}
        for page, text in (
            (PAGE_IMPORT, "\uff0b   Nova partida"),
            (PAGE_SAVED, "\U0001F552   Histórico"),
            (PAGE_ANALYSIS, "\u265f   Partida atual"),
            (PAGE_SUMMARY, "\u2630   Resumo"),
        ):
            b = QPushButton(text)
            b.setObjectName("navBtn")
            b.setCheckable(True)
            b.setCursor(Qt.PointingHandCursor)
            b.setFocusPolicy(Qt.NoFocus)
            b.clicked.connect(lambda _=False, p=page: self._goto(p))
            self.nav_group.addButton(b)
            self.nav_buttons[page] = b
            lay.addWidget(b)
        self.nav_buttons[PAGE_ANALYSIS].setEnabled(False)
        self.nav_buttons[PAGE_SUMMARY].setEnabled(False)

        lay.addStretch(1)
        self.engine_label = QLabel()
        self.engine_label.setObjectName("sidebarFoot")
        self.engine_label.setContentsMargins(18, 0, 18, 0)
        self.engine_label.setWordWrap(True)
        if self.stockfish_path:
            self.engine_label.setText("\u25cf Motor Stockfish pronto")
            self.engine_label.setStyleSheet("color:#5fbf7a;")
        else:
            self.engine_label.setText("\u25cf Stockfish não encontrado.\nSerá oferecido o download.")
            self.engine_label.setStyleSheet(f"color:{theme.ERROR};")
        lay.addWidget(self.engine_label)
        return bar

    # ------------------------------------------------- download do Stockfish

    def _offer_download(self, then=None):
        if self.stockfish_path or (self.dl_worker and self.dl_worker.isRunning()):
            return
        ans = QMessageBox.question(
            self, "Motor de análise (Stockfish)",
            "O PgnCraft precisa do Stockfish para analisar as partidas e ele ainda "
            "não foi encontrado.\n\nBaixar agora automaticamente (~65 MB, só uma vez)?",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.Yes,
        )
        if ans != QMessageBox.Yes:
            return
        dlg = QProgressDialog("Baixando o Stockfish...", None, 0, 100, self)
        dlg.setWindowTitle("Baixando")
        dlg.setWindowModality(Qt.WindowModal)
        dlg.setMinimumDuration(0)
        dlg.setAutoClose(False)
        dlg.setAutoReset(False)
        dlg.setMinimumWidth(360)
        dlg.show()
        self.dl_worker = DownloadWorker()
        self.dl_worker.progress.connect(
            lambda a, b: dlg.setValue(a * 100 // b if b else 0)
        )

        def ok(path):
            dlg.close()
            self.stockfish_path = path
            self.engine_label.setText("\u25cf Motor Stockfish pronto")
            self.engine_label.setStyleSheet("color:#5fbf7a;")
            if then:
                then()

        def fail(msg):
            dlg.close()
            QMessageBox.critical(
                self, "Não foi possível baixar",
                f"{msg}\n\nBaixe o Stockfish em https://stockfishchess.org/download/ e salve "
                "o arquivo como engine\\stockfish.exe, na pasta do programa.",
            )

        self.dl_worker.done.connect(ok)
        self.dl_worker.failed.connect(fail)
        self.dl_worker.start()

    def _goto(self, page: int):
        if page == PAGE_SAVED:
            self.saved_view.load(self.db.list_games())
        elif page == PAGE_SUMMARY and self.current_ga:
            self.summary_view.load(self.current_ga)
        elif page == PAGE_IMPORT and self.stack.currentIndex() != PAGE_IMPORT:
            self.import_view.reset()
        self.stack.setCurrentIndex(page)
        self.nav_buttons[page].setChecked(True)

    def _show_analysis(self, ga):
        self.current_ga = ga
        nome = self.config_store.get("player_name", "")
        self.analysis_view.load(ga, nome)
        self.nav_buttons[PAGE_ANALYSIS].setEnabled(True)
        self.nav_buttons[PAGE_SUMMARY].setEnabled(True)
        self._goto(PAGE_ANALYSIS)

    # ------------------------------------------------------------------- fluxo

    def _depth(self) -> int:
        try:
            return int(self.config_store.get("analysis_depth", config.DEFAULT_ANALYSIS_DEPTH))
        except (TypeError, ValueError):
            return config.DEFAULT_ANALYSIS_DEPTH

    def _start_analysis(self, gd: pgn_reader.GameData, player: str):
        if self.worker is not None and self.worker.isRunning():
            return
        existing = self.db.find_by_signature(pgn_reader.game_signature(gd))
        if existing is not None:   # já analisada: abre direto, sem recalcular
            self._open_saved(existing)
            return

        if not self.stockfish_path:
            self._offer_download(lambda: self._start_analysis(gd, player))
            return

        self.progress = QProgressDialog("Preparando análise...", "Cancelar", 0, 0, self)
        self.progress.setWindowTitle("Analisando partida")
        self.progress.setWindowModality(Qt.WindowModal)
        self.progress.setMinimumDuration(0)
        self.progress.setAutoClose(False)
        self.progress.setAutoReset(False)
        self.progress.setMinimumWidth(380)

        self.worker = AnalysisWorker(gd, self.stockfish_path, self._depth())
        self.worker.progress.connect(self._on_progress)
        self.worker.done.connect(self._on_done)
        self.worker.failed.connect(self._on_failed)
        self.worker.cancelled.connect(self._on_cancelled)
        self.progress.canceled.connect(self.worker.cancel)
        self.progress.show()
        self.worker.start()

    def _on_progress(self, done: int, total: int):
        dlg = self.progress
        if dlg is None:
            return
        # setValue processa eventos; a análise pode terminar durante a chamada
        dlg.setLabelText(f"Analisando lance {done} de {total}...")
        dlg.setMaximum(total)
        dlg.setValue(done)

    def _close_progress(self):
        if self.progress is not None:
            try:
                self.progress.canceled.disconnect()
            except (RuntimeError, TypeError):
                pass
            self.progress.close()
            self.progress = None

    def _on_done(self, ga, gd):
        self._close_progress()
        try:
            self.db.save_game(gd, ga)
        except Exception as exc:  # noqa: BLE001
            QMessageBox.warning(self, "Aviso", f"Não foi possível salvar no banco:\n{exc}")
        self._show_analysis(ga)

    def _on_failed(self, msg: str):
        self._close_progress()
        QMessageBox.critical(self, "Erro na análise", msg)

    def _on_cancelled(self):
        self._close_progress()

    def _open_saved(self, game_id: int):
        try:
            ga = self.db.load_analysis(game_id)
        except Exception as exc:  # noqa: BLE001
            QMessageBox.critical(self, "Erro", f"Não foi possível abrir a análise:\n{exc}")
            return
        self._show_analysis(ga)

    def _delete_saved(self, game_id: int):
        self.db.delete_game(game_id)
        self.saved_view.load(self.db.list_games())

    def closeEvent(self, event):
        if self.worker is not None and self.worker.isRunning():
            self.worker.cancel()
            self.worker.wait(5000)
        try:
            self.db.close()
        except Exception:  # noqa: BLE001
            pass
        super().closeEvent(event)
