"""Widget que desenha o tabuleiro, peças, setas, selos e barra de vantagem."""
import math
import os
import sys

import chess
from PySide6.QtCore import Qt, QRectF, QPointF, QSize, QTimer
from PySide6.QtGui import (
    QPainter, QPainterPath, QColor, QPen, QBrush, QFont, QPolygonF,
    QPixmap, QRadialGradient,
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
# Peças já renderizadas, por símbolo e tamanho em pixels de dispositivo.
# Sem isso, cada repintura redesenha os 32 SVGs (caro no pulso do cheque).
_pixmaps: dict[tuple[str, int], QPixmap] = {}
_PIXMAPS_MAX = 96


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


def _piece_pixmap(symbol: str, size: float, dpr: float) -> QPixmap | None:
    """Versão rasterizada da peça no tamanho pedido (None se faltar o SVG)."""
    px = max(1, int(round(size * dpr)))
    key = (symbol, px)
    pm = _pixmaps.get(key)
    if pm is not None:
        return pm
    renderer = _piece_renderer(symbol)
    if renderer is None:
        return None
    pm = QPixmap(px, px)
    pm.setDevicePixelRatio(dpr)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.setRenderHint(QPainter.SmoothPixmapTransform)
    renderer.render(p, QRectF(0, 0, px, px))
    p.end()
    if len(_pixmaps) >= _PIXMAPS_MAX:
        _pixmaps.clear()
    _pixmaps[key] = pm
    return pm


LIGHT_SQ = QColor("#e8eef6")
DARK_SQ = QColor("#5584b8")
LAST_HL = QColor(255, 214, 90, 125)
ARROW_COLOR = QColor("#2ecc71")
USER_ARROW = QColor("#f4b32c")      # setas desenhadas pelo usuário
USER_HIGHLIGHT = QColor(212, 90, 78, 210)   # casas destacadas em vermelho
ARROW_SHADOW = QColor(0, 0, 0, 110)
BG = QColor("#121212")


class BoardWidget(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        # Pequeno de propósito: a tela de análise precisa caber em 1366x768
        # (com gráfico, botões e barra de informações). O tabuleiro se adapta
        # ao espaço que sobrar.
        self.setMinimumSize(240, 240)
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
        # anotações do usuário (setas e casas destacadas), por posição (FEN)
        self._user_arrows: dict[str, list[tuple[int, int]]] = {}
        self.user_arrows: list[tuple[int, int]] = []
        self._user_highlights: dict[str, set[int]] = {}
        self.user_highlights: set[int] = set()
        self._drag_from = None      # casa inicial do arrasto
        self._drag_to = None        # casa atual durante o arrasto
        self._dragging = False
        self._undo: list[tuple[str, list, set]] = []   # pilha de Ctrl+Z
        self.setToolTip(
            "Botão direito: arraste para desenhar setas (repita para apagar) "
            "ou clique numa casa para destacá-la em vermelho.\n"
            "Botão esquerdo: limpa as anotações desta posição (Ctrl+Z desfaz)."
        )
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
        self._dragging = False
        self._drag_from = self._drag_to = None
        self.user_arrows = self._user_arrows.setdefault(board.fen(), [])
        self.user_highlights = self._user_highlights.setdefault(board.fen(), set())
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

    # ---------------------------------------------------------- desfazer

    def _snapshot(self, fen: str | None = None):
        """Guarda as anotações de uma posição antes de alterá-las (Ctrl+Z)."""
        fen = fen or self.board.fen()
        self._undo.append((
            fen,
            list(self._user_arrows.get(fen, [])),
            set(self._user_highlights.get(fen, set())),
        ))
        if len(self._undo) > 60:
            del self._undo[0]

    def desfazer(self) -> bool:
        """Desfaz a última alteração de setas/destaques. True se desfez algo."""
        if not self._undo:
            return False
        fen, setas, casas = self._undo.pop()
        self._user_arrows[fen] = setas
        self._user_highlights[fen] = casas
        if self.board.fen() == fen:
            self.user_arrows = setas
            self.user_highlights = casas
        self.update()
        return True

    def clear_current_arrows(self, undo: bool = True):
        """Apaga as setas desenhadas na posição exibida."""
        fen = self.board.fen()
        if not self._user_arrows.get(fen):
            return
        if undo:
            self._snapshot(fen)
        self._user_arrows[fen] = []
        self.user_arrows = self._user_arrows[fen]
        self.update()

    def clear_current_highlights(self, undo: bool = True):
        """Apaga as casas destacadas na posição exibida."""
        fen = self.board.fen()
        if not self._user_highlights.get(fen):
            return
        if undo:
            self._snapshot(fen)
        self._user_highlights[fen] = set()
        self.user_highlights = self._user_highlights[fen]
        self.update()

    def clear_current_annotations(self, undo: bool = True):
        """Apaga setas e destaques apenas da posição exibida."""
        fen = self.board.fen()
        if not self._user_arrows.get(fen) and not self._user_highlights.get(fen):
            return
        if undo:
            self._snapshot(fen)
        self._user_arrows[fen] = []
        self._user_highlights[fen] = set()
        self.user_arrows = self._user_arrows[fen]
        self.user_highlights = self._user_highlights[fen]
        self.update()

    def clear_all_annotations(self):
        """Apaga setas e destaques de todas as posições (ex.: outra partida)."""
        self._user_arrows.clear()
        self._user_highlights.clear()
        self._undo.clear()
        self.user_arrows = self._user_arrows.setdefault(self.board.fen(), [])
        self.user_highlights = self._user_highlights.setdefault(
            self.board.fen(), set())
        self._dragging = False
        self._drag_from = self._drag_to = None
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
        self._draw_user_highlights(p, ox, oy, sq)
        if self.check_square is not None:
            self._draw_check(p, ox, oy, sq)
        if self.best_uci:
            self._draw_arrow(p, ox, oy, sq)
        self._draw_pieces(p, ox, oy, sq)
        self._draw_user_arrows(p, ox, oy, sq)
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

        # texto do valor: dentro da barra (não depende da faixa de coordenadas,
        # que é a primeira coisa a ser cortada quando a janela fica baixa)
        label = self._eval_label()
        f = QFont()
        f.setPixelSize(max(9, min(11, int(bar_w * 0.40))))
        p.setFont(f)
        alvo = QRectF(x, y + 3, bar_w, max(14.0, min(18.0, sq * 0.28)))
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(15, 15, 15, 205))
        p.drawRoundedRect(alvo, 4, 4)
        p.setPen(QColor("#f0f0f0"))
        p.drawText(alvo, Qt.AlignCenter, label)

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

    def _draw_user_highlights(self, p, ox, oy, sq):
        """Casas marcadas em vermelho pelo usuário (abaixo das peças)."""
        p.setPen(Qt.NoPen)
        p.setBrush(USER_HIGHLIGHT)
        for sq_idx in self.user_highlights:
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

    def _square_at(self, pos, ox, oy, sq):
        """Casa sob o cursor (índice chess) ou None fora do tabuleiro."""
        if sq <= 0:
            return None
        if not (ox <= pos.x() < ox + 8 * sq and oy <= pos.y() < oy + 8 * sq):
            return None
        sx = int((pos.x() - ox) // sq)
        sy = int((pos.y() - oy) // sq)
        sx = max(0, min(7, sx))
        sy = max(0, min(7, sy))
        if self.flipped:
            return chess.square(7 - sx, sy)
        return chess.square(sx, 7 - sy)

    # ---------------------------------------------------------- setas do usuário

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            ox, oy, sq = self._geometry()
            # limpa apenas as anotações desta posição (e só se o clique foi
            # numa casa do tabuleiro, não na barra de avaliação)
            if sq > 0 and self._square_at(event.position(), ox, oy, sq) is not None:
                self.clear_current_annotations()
            event.accept()
            return
        if event.button() == Qt.RightButton:
            ox, oy, sq = self._geometry()
            idx = self._square_at(event.position(), ox, oy, sq)
            if idx is not None:
                self._dragging = True
                self._drag_from = idx
                self._drag_to = idx
                event.accept()
                return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._dragging:
            ox, oy, sq = self._geometry()
            idx = self._square_at(event.position(), ox, oy, sq)
            if idx is not None and idx != self._drag_to:
                self._drag_to = idx
                self.update()
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if self._dragging and event.button() == Qt.RightButton:
            ox, oy, sq = self._geometry()
            idx = self._square_at(event.position(), ox, oy, sq)
            frm = self._drag_from
            to = idx if idx is not None else self._drag_to
            self._dragging = False
            self._drag_from = self._drag_to = None
            if frm is not None and to is not None:
                if frm != to:
                    self._toggle_arrow(frm, to)
                else:
                    # clique direito sem arrasto: destaca/desmarca a casa
                    self._toggle_highlight(frm)
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def _toggle_arrow(self, frm, to):
        """Cria a seta; repetir exatamente o mesmo movimento apaga.

        Várias casas de origem podem apontar para a mesma casa de destino.
        """
        arrow = (frm, to)
        self._snapshot()
        if arrow in self.user_arrows:
            self.user_arrows.remove(arrow)
        else:
            self.user_arrows.append(arrow)
        self.update()

    def _toggle_highlight(self, sq_idx):
        """Marca/desmarca uma casa em vermelho."""
        self._snapshot()
        if sq_idx in self.user_highlights:
            self.user_highlights.discard(sq_idx)
        else:
            self.user_highlights.add(sq_idx)
        self.update()

    def _draw_arrow(self, p, ox, oy, sq):
        try:
            mv = chess.Move.from_uci(self.best_uci)
        except Exception:
            return

        # peça "fantasma" na casa de origem (posição anterior ao lance)
        piece = None
        if self.before_fen:
            try:
                before = chess.Board(self.before_fen)
                piece = before.piece_at(mv.from_square)
                if piece is not None:
                    rect = self._square_rect(mv.from_square, ox, oy, sq)
                    self._render_piece(p, rect, piece.symbol(), opacity=0.45)
            except Exception:
                pass

        points = self._arrow_points(mv.from_square, mv.to_square, ox, oy, sq,
                                    piece)
        self._paint_arrow(p, points, sq, ARROW_COLOR,
                          line_scale=0.07, head_scale=0.22)

    def _arrow_points(self, frm, to, ox, oy, sq, piece=None):
        """Pontos da seta: reta, ou em L quando a peça é um cavalo.

        O L percorre primeiro a perna de 2 casas e depois a de 1 casa,
        como o movimento real do cavalo (ex.: g1 -> g3 -> f3). Outras peças
        (rainha, bispo etc.) continuam com seta reta.
        """
        a = self._center(frm, ox, oy, sq)
        b = self._center(to, ox, oy, sq)
        if piece is None or piece.piece_type != chess.KNIGHT:
            return [a, b]
        df = chess.square_file(to) - chess.square_file(frm)
        dr = chess.square_rank(to) - chess.square_rank(frm)
        if abs(dr) == 2 and abs(df) == 1:
            corner = chess.square(chess.square_file(frm), chess.square_rank(to))
        elif abs(df) == 2 and abs(dr) == 1:
            corner = chess.square(chess.square_file(to), chess.square_rank(frm))
        else:
            return [a, b]
        return [a, self._center(corner, ox, oy, sq), b]

    def _paint_arrow(self, p, points, sq, color, opacity=1.0,
                     line_scale=0.085, head_scale=0.26, shadow=True):
        """Desenha a seta pelos `points`, com ponta na última casa."""
        if len(points) < 2:
            return
        a, b = points[-2], points[-1]
        dx = b.x() - a.x()
        dy = b.y() - a.y()
        length = (dx * dx + dy * dy) ** 0.5
        if length < sq * 0.2:
            return
        ux, uy = dx / length, dy / length
        tip = QPointF(b.x() - ux * sq * 0.10, b.y() - uy * sq * 0.10)
        head = sq * head_scale
        left = QPointF(tip.x() - ux * head - uy * head,
                       tip.y() - uy * head + ux * head)
        right = QPointF(tip.x() - ux * head + uy * head,
                        tip.y() - uy * head - ux * head)
        poly = QPolygonF([b, left, right])
        lw = max(3.0, sq * line_scale)

        path = QPainterPath(points[0])
        for pt in points[1:-1]:
            path.lineTo(pt)
        path.lineTo(tip)

        p.save()
        p.setOpacity(opacity)
        if shadow:
            # contorno escuro: mantém a seta legível sobre casas claras
            p.setPen(QPen(ARROW_SHADOW, lw + max(2.0, sq * 0.03),
                          Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            p.setBrush(Qt.NoBrush)
            p.drawPath(path)
            p.setPen(QPen(ARROW_SHADOW, 1.0))
            p.setBrush(ARROW_SHADOW)
            p.drawPolygon(poly)
        p.setPen(QPen(color, lw, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        p.setBrush(Qt.NoBrush)
        p.drawPath(path)
        p.setBrush(color)
        p.drawPolygon(poly)
        p.restore()

    def _draw_user_arrows(self, p, ox, oy, sq):
        """Setas de anotação (várias por posição), por cima das peças."""
        for frm, to in self.user_arrows:
            piece = self.board.piece_at(frm)
            points = self._arrow_points(frm, to, ox, oy, sq, piece)
            self._paint_arrow(p, points, sq, USER_ARROW, opacity=0.88)
        if (self._dragging and self._drag_from is not None
                and self._drag_to is not None and self._drag_from != self._drag_to):
            piece = self.board.piece_at(self._drag_from)
            points = self._arrow_points(self._drag_from, self._drag_to, ox, oy, sq,
                                        piece)
            self._paint_arrow(p, points, sq, USER_ARROW, opacity=0.6)

    def _draw_pieces(self, p, ox, oy, sq):
        for idx in range(64):
            piece = self.board.piece_at(idx)
            if piece is None:
                continue
            rect = self._square_rect(idx, ox, oy, sq)
            self._render_piece(p, rect, piece.symbol())

    def _render_piece(self, p, rect, symbol, opacity=1.0):
        p.save()
        if opacity < 1.0:
            p.setOpacity(opacity)
        inset = rect.width() * 0.04
        r = QRectF(rect.x() + inset, rect.y() + inset,
                   rect.width() - 2 * inset, rect.height() - 2 * inset)
        pm = _piece_pixmap(symbol, r.width(), self.devicePixelRatioF())
        if pm is not None:
            p.drawPixmap(r, pm, QRectF(0, 0, pm.width(), pm.height()))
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
