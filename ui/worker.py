"""Threads de trabalho para não travar a interface."""
import threading

from PySide6.QtCore import QObject, QThread, Signal

from pgncraft import analyzer, engine, pgn_reader, updates


class AnalysisWorker(QThread):
    progress = Signal(int, int)
    done = Signal(object, object)   # (GameAnalysis, GameData)
    failed = Signal(str)
    cancelled = Signal()

    def __init__(self, gd: pgn_reader.GameData, stockfish_path: str,
                 depth: int, parent=None):
        super().__init__(parent)
        self.gd = gd
        self.stockfish_path = stockfish_path
        self.depth = depth
        self.engine_name = None
        self.engine = None          # engine.Engine em uso (para cancelar/fechar)
        self._cancel = False

    def cancel(self):
        """Pede o cancelamento e interrompe a busca do motor imediatamente."""
        self._cancel = True
        eng = self.engine
        if eng is not None:
            eng.stop()

    def force_stop(self):
        """Último recurso: encerra o processo do motor (usado ao fechar o app)."""
        self._cancel = True
        eng = self.engine
        if eng is not None:
            try:
                eng.close()
            except Exception:  # noqa: BLE001
                pass

    def run(self):
        eng = engine.Engine(self.stockfish_path, self.depth)
        self.engine = eng
        try:
            eng.start()
            self.engine_name = eng.name
            ga = analyzer.analyze_game(
                self.gd, eng,
                progress_cb=lambda a, b: self.progress.emit(a, b),
                should_cancel=lambda: self._cancel,
            )
            self.done.emit(ga, self.gd)
        except analyzer.AnalysisCancelled:
            self.cancelled.emit()
        except Exception as exc:  # noqa: BLE001
            # se o motor foi fechado porque o usuário cancelou/fechou o app,
            # não é um erro para mostrar numa caixa de diálogo
            if self._cancel:
                self.cancelled.emit()
            else:
                self.failed.emit(str(exc))
        finally:
            eng.close()
            self.engine = None


class DownloadWorker(QThread):
    """Baixa o Stockfish em segundo plano."""
    progress = Signal(int, int)
    done = Signal(str)
    failed = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._cancel = False

    def cancel(self):
        self._cancel = True

    def run(self):
        from pgncraft import engine_setup
        try:
            path = engine_setup.download_stockfish(
                lambda a, b: self.progress.emit(a, b),
                should_cancel=lambda: self._cancel,
            )
            self.done.emit(path)
        except engine_setup.DownloadCancelled:
            pass
        except Exception as exc:  # noqa: BLE001
            self.failed.emit(str(exc))


class UpdateChecker(QObject):
    """Consulta a última release em segundo plano (thread daemon: não segura o app).

    Sinais são emitidos de uma thread Python; o Qt entrega na thread da
    interface, então conectar direto na MainWindow é seguro.
    """

    found = Signal(str, str)   # (tag_name, html_url)
    failed = Signal(str)

    def start(self):
        threading.Thread(target=self._run, daemon=True).start()

    def _run(self):
        try:
            dados = updates.latest_release()
            self.found.emit(
                str(dados.get("tag_name") or ""),
                str(dados.get("html_url") or updates.RELEASES_URL),
            )
        except Exception as exc:  # noqa: BLE001
            self.failed.emit(str(exc))
