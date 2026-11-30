"""Thread de análise para não travar a interface."""
from PySide6.QtCore import QThread, Signal

from pgncraft import analyzer, engine, pgn_reader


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
        self._cancel = False

    def cancel(self):
        self._cancel = True

    def run(self):
        eng = engine.Engine(self.stockfish_path, self.depth)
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
            self.failed.emit(str(exc))
        finally:
            eng.close()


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
