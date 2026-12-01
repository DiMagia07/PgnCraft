"""Curva de avaliação da partida (gráfico clicável)."""
from PySide6.QtCore import QRectF, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QWidget

from . import theme

LIMITE_CP = 800.0


class EvalGraph(QWidget):
    """Desenha a vantagem (centipawns, ponto de vista das brancas) lance a lance.

    O índice 0 é a posição inicial; o índice i+1 é a posição depois do lance i.
    Clicar leva ao lance correspondente.
    """

    clicado = Signal(int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.valores: list[int] = []
        self.idx = 0
        self.setFixedHeight(52)
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip("Curva de avaliação — clique para ir a um lance")

    def set_data(self, valores, idx: int = 0):
        self.valores = list(valores or [])
        self.idx = idx
        self.update()

    def set_idx(self, idx: int):
        if idx != self.idx:
            self.idx = idx
            self.update()

    # ------------------------------------------------------------ geometria

    def _x(self, i: int) -> float:
        n = max(1, len(self.valores) - 1)
        return 4 + (self.width() - 8) * i / n

    def _y(self, cp: float) -> float:
        v = max(-LIMITE_CP, min(LIMITE_CP, float(cp)))
        meio = self.height() / 2
        return meio - (v / LIMITE_CP) * (meio - 5)

    # -------------------------------------------------------------- pintura

    def paintEvent(self, event):  # noqa: N802 - API do Qt
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.fillRect(self.rect(), QColor(theme.PANEL))

        meio = self.height() / 2
        p.setPen(QPen(QColor(theme.BORDER), 1))
        p.drawLine(0, int(meio), self.width(), int(meio))

        if len(self.valores) < 2:
            p.end()
            return

        pontos = [(self._x(i), self._y(v)) for i, v in enumerate(self.valores)]

        area = QPainterPath()
        area.moveTo(pontos[0][0], meio)
        for x, y in pontos:
            area.lineTo(x, y)
        area.lineTo(pontos[-1][0], meio)
        area.closeSubpath()
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(230, 230, 230, 38))
        p.drawPath(area)

        p.setPen(QPen(QColor(theme.TEXT), 1.6))
        for (x1, y1), (x2, y2) in zip(pontos, pontos[1:]):
            p.drawLine(int(x1), int(y1), int(x2), int(y2))

        # posição atual
        if 0 <= self.idx < len(pontos):
            x, y = pontos[self.idx]
            p.setPen(QPen(QColor(theme.ACCENT_HI), 1))
            p.drawLine(int(x), 0, int(x), self.height())
            p.setBrush(QColor(theme.ACCENT_HI))
            p.setPen(Qt.NoPen)
            p.drawEllipse(QRectF(x - 3, y - 3, 6, 6))
        p.end()

    # --------------------------------------------------------------- clique

    def mousePressEvent(self, event):  # noqa: N802 - API do Qt
        if len(self.valores) < 2:
            return
        n = len(self.valores) - 1
        frac = (event.position().x() - 4) / max(1, self.width() - 8)
        i = round(max(0.0, min(1.0, frac)) * n)
        self.clicado.emit(int(i))
