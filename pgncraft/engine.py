"""Interface com o motor Stockfish (UCI)."""
import os
import subprocess
import threading

import chess
import chess.engine

from . import config


def _sem_console() -> dict:
    """Argumentos de Popen para o motor não abrir uma janela de console.

    O PgnCraft é um app GUI (pythonw / PyInstaller sem console). Nesse caso o
    processo-filho do Stockfish não tem console para herdar e o Windows cria
    um novo — a janela preta que pisca ao iniciar a análise. CREATE_NO_WINDOW
    diz ao Windows para rodar o motor sem console nenhum.
    """
    if os.name != "nt":
        return {}
    return {"creationflags": subprocess.CREATE_NO_WINDOW}


class Engine:
    """Encapsula o Stockfish via python-chess.

    A análise é limitada por **profundidade** (e não por tempo) e usa uma única
    thread, para que a mesma partida gere sempre o mesmo resultado.
    """

    def __init__(self, path: str, depth: int | None = None):
        self.path = path
        self.depth = int(depth) if depth else config.DEFAULT_ANALYSIS_DEPTH
        self._engine = None
        self._lock = threading.Lock()

    def start(self) -> None:
        if self._engine is not None:
            return
        self._engine = chess.engine.SimpleEngine.popen_uci(
            self.path, **_sem_console()
        )
        try:
            self._engine.configure({"Threads": 1, "Hash": 64})
        except chess.engine.EngineError:
            pass

    @property
    def name(self) -> str | None:
        """Nome/versão informados pelo próprio motor (ex.: 'Stockfish 17')."""
        if self._engine is None:
            return None
        try:
            return self._engine.id.get("name")
        except Exception:  # noqa: BLE001 - motor encerrado/corrompido
            return None

    def close(self) -> None:
        if self._engine is not None:
            try:
                self._engine.quit()
            except Exception:  # noqa: BLE001
                try:
                    self._engine.close()
                except Exception:  # noqa: BLE001
                    pass
            self._engine = None

    def __enter__(self):
        self.start()
        return self

    def __exit__(self, *args):
        self.close()

    def _cp_white(self, score) -> int:
        """Converte um PovScore para centipawns do ponto de vista das brancas."""
        return score.white().score(mate_score=config.MATE_SCORE)

    def analyze_position(self, board: chess.Board, multipv: int = 2, root_moves=None):
        """Avalia a posição. Retorna dicts {cp_brancas, pv}, do melhor ao pior."""
        with self._lock:
            info = self._engine.analyse(
                board,
                chess.engine.Limit(depth=self.depth),
                multipv=multipv,
                root_moves=root_moves,
            )
        results = []
        infos = info if isinstance(info, list) else [info]
        for i in infos:
            score = i.get("score")
            if score is None:
                continue
            results.append({"cp_brancas": self._cp_white(score), "pv": i.get("pv", [])})
        return results
