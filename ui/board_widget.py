"""Widget que desenha o tabuleiro, peças, setas, selos e barra de vantagem."""
import math
import os
import sys

import chess
from PySide6.QtCore import Qt, QRectF, QPointF, QSize, QTimer
from PySide6.QtGui import (
    QPainter, QColor, QPen, QBrush, QFont, QPolygonF, QRadialGradient,
)
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QWidget, QSizePolicy

from pgncraft import config

# glifos (fallback) caso algum SVG não exista
GLYPH = {
    "K": "\u265A", "Q": "\u265B", "R": "\u265C",
    "B": "\u265D", "N": "\u265E", "P": "\u265F",
}

if getattr(sys, "frozen", False):
    _BASE = getattr(sys, "_MEIPASS", os.path.dirname(sys.executable))
else:
    _BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

PIECE_DIR = os.path.join(_BASE, "assets", "pieces")

_renderers: dict[str, QSvgRenderer] = {}


def _piece_renderer(symbol: str) -> QSvgRenderer | None:
    """Renderizador SVG da peça (cache). Retorna None se não houver arquivo."""
    key = symbol
    if key in _renderers:
        return _renderers[key]
    prefix = "w" if symbol.isupper() else "b"
    path = os.path.join(PIECE_DIR, f"{prefix}{symbol.upper()}.svg")
    if not os.path.exists(path):
        return None
    r = QSvgRenderer(path)
    _renderers[key] = r
    return r


LIGHT_SQ = QColor("#e8eef6")
DARK_SQ = QColor("#5584b8")
LAST_HL = QColor(255, 214, 90, 125)
ARROW_COLOR = QColor("#2ecc71")
BG = QColor("#121212")


class BoardWidget(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(430, 470)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.board = chess.Board()
        self.flipped = False
        self.last_move = None       # chess.Move
        self.best_uci = None        # melhor lance (para seta)
        self.before_fen = None      # posição anterior ao lance (para a seta)
        self.categoria = None       # chave da categoria (selo sobre a peça)
        self.eval_white_cp = 0
        self.check_square = None    # casa do rei em cheque (None = sem cheque)
        self.checkmate = False
        self._eb = 44               # largura da barra de vantagem + rótulo
        self._cs = 18               # faixa de coordenadas
        self._phase = 0.0
        # pulso do brilho vermelho enquanto o rei estiver em cheque
        self._pulse = QTimer(self)
        self._pulse.setInterval(40)
        self._pulse.timeout.connect(self._tick)

    def sizeHint(self) -> QSize:
        return QSize(700, 640)

    # ------------------------------------------------------------------ API

    def set_position(self, board: chess.Board, last_move=None, best_uci=None,
                     categoria=None, eval_white_cp=0, before_fen=None):
        self.board = board
        self.last_move = last_move
        self.best_uci = best_uci
        self.before_fen = before_fen
        self.categoria = categoria
        self.eval_white_cp = eval_white_cp
        self.check_square = None
        self.checkmate = False
        if board.is_check():
            self.check_square = board.king(board.turn)
            self.checkmate = board.is_checkmate()
        self._update_pulse()
        self.update()

    def set_flipped(self, flipped: bool):
        self.flipped = flipped
        self.update()

    # ------------------------------------------------------------------ pulso

    def _tick(self):
        self._phase = (self._phase + 0.16) % (2 * math.pi)
        self.update()

    def _update_pulse(self):
        """O brilho pulsa no cheque e fica fixo no mate."""
        ativo = self.check_square is not None and not self.checkmate and self.isVisible()
        if ativo and not self._pulse.isActive():
            self._phase = 0.0
            self._pulse.start()
        elif not ativo and self._pulse.isActive():
            self._pulse.stop()

    def hideEvent(self, event):
        self._pulse.stop()
        super().hideEvent(event)

    def showEvent(self, event):
        super().showEvent(event)
        self._update_pulse()

    # ---------------------------------------------------------------- pintura

    def _geometry(self):
        w = self.width()
        h = self.height()
        board_px = min(w - self._eb - self._cs, h - self._cs - 4)
        board_px = max(0, board_px)
        sq = board_px / 8.0
        # centraliza o conjunto (barra + coordenadas + tabuleiro) no widget
        total_w = self._eb + self._cs + 8 * sq
        total_h = 8 * sq + self._cs
        x0 = (w - total_w) / 2.0
        oy = max(0.0, (h - total_h) / 2.0)
        ox = x0 + self._eb + self._cs
        return ox, oy, sq

    def _square_rect(self, sq_idx, ox, oy, sq):
        f = chess.square_file(sq_idx)
        r = chess.square_rank(sq_idx)
        if self.flipped:
            sx = 7 - f
            sy = r
        else:
            sx = f
            sy = 7 - r
        return QRectF(ox + sx * sq, oy + sy * sq, sq, sq)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        p.fillRect(self.rect(), BG)
        ox, oy, sq = self._geometry()
        if sq <= 0:
            return

        self._draw_eval_bar(p, ox, oy, sq)
        self._draw_squares(p, ox, oy, sq)
        if self.check_square is not None:
            self._draw_check(p, ox, oy, sq)
        if self.best_uci:
            self._draw_arrow(p, ox, oy, sq)
        self._draw_pieces(p, ox, oy, sq)
        if self.categoria and self.last_move:
            self._draw_badge(p, ox, oy, sq)
        self._draw_coordinates(p, ox, oy, sq)

    def _draw_eval_bar(self, p, ox, oy, sq):
        bar_w = self._eb - 14
        bar_h = sq * 8
        x = ox - self._cs - self._eb + 6
        y = oy
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#262626"))
        p.drawRoundedRect(QRectF(x, y, bar_w, bar_h), 4, 4)

        white_share = config.win_chance(self.eval_white_cp) / 100.0
        # A barra acompanha a orientação do tabuleiro: quem está embaixo
        # preenche a partir de baixo (convenção Lichess/Chess.com).
        if self.flipped:
            # pretas embaixo: as brancas (em cima) preenchem o topo
            top_share = white_share
            top_color = QColor("#f2f2f2")
            bottom_color = QColor("#1a1a1a")
        else:
            # brancas embaixo: as pretas ocupam o topo
            top_share = 1.0 - white_share
            top_color = QColor("#1a1a1a")
            bottom_color = QColor("#f2f2f2")

        top_h = bar_h * top_share
        p.setBrush(top_color)
        p.drawRoundedRect(QRectF(x, y, bar_w, top_h), 2, 2)
        p.setBrush(bottom_color)
        p.drawRoundedRect(QRectF(x, y + top_h, bar_w, bar_h - top_h), 2, 2)

        # linha do meio
        p.setPen(QPen(QColor("#555555"), 1))
        p.drawLine(QPointF(x, y + bar_h / 2), QPointF(x + bar_w, y + bar_h / 2))

        # texto do valor (compacto, cabe na faixa inferior)
        label = self._eval_label()
        p.setPen(QColor("#dddddd"))
        f = QFont()
        f.setPixelSize(11)
        p.setFont(f)
        p.drawText(QRectF(x - 7, y + bar_h + 2, self._eb, self._cs - 2),
                   Qt.AlignCenter, label)

    def _eval_label(self) -> str:
        cp = self.eval_white_cp if not self.flipped else -self.eval_white_cp
        if abs(cp) >= config.MATE_SCORE - 100:
            # score(mate_score=...) já vem em LANCES, não em plies
            n = max(1, config.MATE_SCORE - abs(cp))
            return ("M" if cp > 0 else "-M") + str(n)
        return f"{cp/100.0:+.1f}"

    def _draw_squares(self, p, ox, oy, sq):
        p.setPen(Qt.NoPen)
        for idx in range(64):
            f = chess.square_file(idx)
            r = chess.square_rank(idx)
            color = LIGHT_SQ if (f + r) % 2 == 0 else DARK_SQ
            rect = self._square_rect(idx, ox, oy, sq)
            p.setBrush(color)
            p.drawRect(rect)

        if self.last_move:
            p.setBrush(LAST_HL)
            for sq_idx in (self.last_move.from_square, self.last_move.to_square):
                p.drawRect(self._square_rect(sq_idx, ox, oy, sq))

    def _draw_check(self, p, ox, oy, sq):
        """Halo vermelho em volta do rei: pulsando no cheque, fixo no mate."""
        rect = self._square_rect(self.check_square, ox, oy, sq)
        centro = rect.center()

        if self.checkmate:
            intensidade = 1.0
        else:
            intensidade = 0.55 + 0.45 * (0.5 + 0.5 * math.sin(self._phase))

        raio = sq * (1.05 if self.checkmate else 0.95)
        grad = QRadialGradient(centro, raio)
        grad.setColorAt(0.0, QColor(255, 64, 64, int(215 * intensidade)))
        grad.setColorAt(0.45, QColor(225, 30, 30, int(130 * intensidade)))
        grad.setColorAt(1.0, QColor(180, 0, 0, 0))
        p.setPen(Qt.NoPen)
        p.setBrush(QBrush(grad))
        p.drawEllipse(centro, raio, raio)

        # contorno vermelho na casa do rei
        p.setPen(QPen(QColor(255, 70, 70, int(235 * intensidade)), max(2.0, sq * 0.055)))
        p.setBrush(Qt.NoBrush)
        p.drawRoundedRect(rect.adjusted(1.5, 1.5, -1.5, -1.5), sq * 0.12, sq * 0.12)

    def _center(self, sq_idx, ox, oy, sq) -> QPointF:
        return self._square_rect(sq_idx, ox, oy, sq).center()

    def _draw_arrow(self, p, ox, oy, sq):
        try:
            mv = chess.Move.from_uci(self.best_uci)
        except Exception:
            return

        # peça "fantasma" na casa de origem (posição anterior ao lance)
        if self.before_fen:
            try:
                before = chess.Board(self.before_fen)
                ghost = before.piece_at(mv.from_square)
                if ghost is not None:
                    rect = self._square_rect(mv.from_square, ox, oy, sq)
                    self._render_piece(p, rect, ghost.symbol(), opacity=0.45)
            except Exception:
                pass

        a = self._center(mv.from_square, ox, oy, sq)
        b = self._center(mv.to_square, ox, oy, sq)
        lw = max(3.0, sq * 0.07)
        p.setPen(QPen(ARROW_COLOR, lw, Qt.SolidLine, Qt.RoundCap))
        p.setBrush(Qt.NoBrush)
        dx = b.x() - a.x()
        dy = b.y() - a.y()
        length = (dx * dx + dy * dy) ** 0.5
        if length == 0:
            return
        ux, uy = dx / length, dy / length
        tip = QPointF(b.x() - ux * sq * 0.12, b.y() - uy * sq * 0.12)
        p.drawLine(a, tip)
        head = sq * 0.22
        left = QPointF(tip.x() - ux * head - uy * head, tip.y() - uy * head + ux * head)
        right = QPointF(tip.x() - ux * head + uy * head, tip.y() - uy * head - ux * head)
        poly = QPolygonF([b, left, right])
        p.setPen(Qt.NoPen)
        p.setBrush(ARROW_COLOR)
        p.drawPolygon(poly)

    def _draw_pieces(self, p, ox, oy, sq):
        for idx in range(64):
            piece = self.board.piece_at(idx)
            if piece is None:
                continue
            rect = self._square_rect(idx, ox, oy, sq)
            self._render_piece(p, rect, piece.symbol())

    def _render_piece(self, p, rect, symbol, opacity=1.0):
        renderer = _piece_renderer(symbol)
        p.save()
        if opacity < 1.0:
            p.setOpacity(opacity)
        if renderer is not None:
            inset = rect.width() * 0.04
            r = QRectF(rect.x() + inset, rect.y() + inset,
                       rect.width() - 2 * inset, rect.height() - 2 * inset)
            renderer.render(p, r)
        else:
            self._render_glyph(p, rect, symbol)
        p.restore()

    def _render_glyph(self, p, rect, symbol):
        f = QFont("Segoe UI Symbol")
        f.setPixelSize(int(rect.width() * 0.8))
        path = self._text_path(rect, GLYPH[symbol.upper()], f)
        is_white = symbol.isupper()
        fill = QColor("#f5f5f5") if is_white else QColor("#1a1a1a")
        outline = QColor("#333333") if is_white else QColor("#0a0a0a")
        p.setPen(QPen(outline, 2.0))
        p.setBrush(QBrush(fill))
        p.drawPath(path)

    def _text_path(self, rect, text, font):
        from PySide6.QtGui import QPainterPath, QFontMetricsF
        fm = QFontMetricsF(font)
        path = QPainterPath()
        path.addText(
            rect.x() + (rect.width() - fm.horizontalAdvance(text)) / 2,
            rect.y() + (rect.height() + fm.ascent() - fm.descent()) / 2,
            font, text,
        )
        return path

    def _draw_badge(self, p, ox, oy, sq):
        info = config.CATEGORIES.get(self.categoria)
        if not info:
            return
        to = self.last_move.to_square
        rect = self._square_rect(to, ox, oy, sq)
        d = sq * 0.34
        cx = rect.right() - d * 0.55
        cy = rect.top() + d * 0.55
        p.setPen(QPen(QColor("#000000"), 1))
        p.setBrush(QColor(info["cor"]))
        p.drawEllipse(QRectF(cx - d / 2, cy - d / 2, d, d))
        selo = info["selo"]
        f = QFont()
        f.setBold(True)
        f.setPixelSize(int(d * 0.9 if len(selo) == 1 else d * 0.55))
        p.setFont(f)
        p.setPen(QColor("#ffffff") if info["cor"] not in ("#f44336", "#ff9800") else QColor("#1a1a1a"))
        p.drawText(QRectF(cx - d, cy - d, d * 2, d * 2), Qt.AlignCenter, selo)

    def _draw_coordinates(self, p, ox, oy, sq):
        f = QFont()
        f.setPixelSize(int(self._cs * 0.7))
        p.setFont(f)
        p.setPen(QColor("#8a8a9a"))
        files = "abcdefgh"
        for i in range(8):
            # arquivos na base
            file_ch = files[7 - i] if self.flipped else files[i]
            x = ox + i * sq
            p.drawText(QRectF(x, oy + 8 * sq + 2, sq, self._cs), Qt.AlignCenter, file_ch)
            # colunas à esquerda (ranks)
            rank_ch = str(i + 1) if self.flipped else str(8 - i)
            y = oy + i * sq
            p.drawText(QRectF(ox - self._cs, y, self._cs, sq), Qt.AlignCenter, rank_ch)
