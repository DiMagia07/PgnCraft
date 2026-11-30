"""Sons de navegação da partida.

Os WAVs em assets/sounds são sintetizados (domínio público), então não há
dependência de biblioteca de áudio nem de licença de terceiros: usamos o
winsound, que já vem no Python do Windows.
"""
import os
import threading
import time

import chess

try:
    import winsound
except ImportError:  # fora do Windows: app continua funcionando, só sem som
    winsound = None

from . import theme

# Evita metralhadora quando o usuário segura a seta.
_MIN_INTERVALO = 0.045


class SoundPlayer:
    def __init__(self, enabled: bool = True):
        self.enabled = enabled
        self._ultimo = 0.0
        self._lock = threading.Lock()

    def play(self, nome: str) -> None:
        if not self.enabled or winsound is None:
            return
        agora = time.monotonic()
        with self._lock:
            if agora - self._ultimo < _MIN_INTERVALO:
                return
            self._ultimo = agora
        caminho = theme.asset("sounds", f"{nome}.wav")
        if not os.path.isfile(caminho):
            return
        try:
            winsound.PlaySound(
                caminho,
                winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT,
            )
        except RuntimeError:
            pass


def classify(antes: chess.Board, mv: chess.Move, depois: chess.Board) -> str:
    """Escolhe o som mais adequado para o lance."""
    if depois.is_checkmate():
        return "checkmate"
    if depois.is_check():
        return "check"
    if mv.promotion:
        return "promote"
    if antes.is_castling(mv):
        return "castle"
    if antes.is_capture(mv):
        return "capture"
    return "move"
