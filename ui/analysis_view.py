"""Tela de análise: tabuleiro centralizado, navegação, lista de lances e jogador."""
import chess
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QShortcut, QKeySequence
from PySide6.QtWidgets import (
    QComboBox, QFrame, QHBoxLayout, QLabel, QListWidget, QListWidgetItem,
    QPushButton, QVBoxLayout, QWidget,
)

from pgncraft import config
from . import theme
from .board_widget import BoardWidget


def side_of(game, name: str) -> str | None:
    """Retorna 'white' ou 'black' se `name` é um dos jogadores (sem diferenciar maiúsculas)."""
    n = (name or "").strip().casefold()
    if not n:
        return None
    if game.white.strip().casefold() == n:
        return "white"
    if game.black.strip().casefold() == n:
        return "black"
    return None


def fmt_clock(value) -> str:
    """Segundos (ou texto) -> '4:57' / '4:53.5'."""
    try:
        s = float(value)
    except (TypeError, ValueError):
        return str(value)
    m, sec = divmod(s, 60)
    if abs(sec - round(sec)) < 0.05:
        return f"{int(m)}:{int(round(sec)):02d}"
    return f"{int(m)}:{sec:04.1f}"


class AnalysisView(QWidget):
    ver_resumo = Signal()
    jogador_escolhido = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.ga = None
        self.idx = -1
        self.positions = []     # FEN após cada lance; positions[0] = início
        self.eval_white = []    # avaliação (brancas) alinhada com positions

        root = QVBoxLayout(self)
        root.setContentsMargins(20, 16, 20, 16)
        root.setSpacing(12)

        # ------------------------------------------------ cabeçalho (jogadores)
        self.header = QFrame()
        self.header.setObjectName("card")
        hl = QHBoxLayout(self.header)
        hl.setContentsMargins(18, 10, 18, 10)
        self.lbl_white = QLabel()
        self.lbl_white.setTextFormat(Qt.RichText)
        self.lbl_result = QLabel()
        self.lbl_result.setAlignment(Qt.AlignCenter)
        self.lbl_result.setObjectName("hint")
        self.lbl_black = QLabel()
        self.lbl_black.setTextFormat(Qt.RichText)
        self.lbl_black.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        hl.addWidget(self.lbl_white, 1)
        hl.addWidget(self.lbl_result, 0)
        hl.addWidget(self.lbl_black, 1)
        root.addWidget(self.header)

        body = QHBoxLayout()
        body.setSpacing(16)

        # ------------------------------------------------ centro: tabuleiro
        center = QVBoxLayout()
        center.setSpacing(10)
        self.board = BoardWidget()
        center.addWidget(self.board, 1)

        nav = QHBoxLayout()
        nav.setSpacing(8)
        nav.addStretch(1)
        self.btn_first = QPushButton("\u23ee")
        self.btn_prev = QPushButton("\u25c0")
        self.btn_next = QPushButton("\u25b6")
        self.btn_last = QPushButton("\u23ed")
        for b, slot in (
            (self.btn_first, self._first), (self.btn_prev, self._prev),
            (self.btn_next, self._next), (self.btn_last, self._last),
        ):
            b.setObjectName("navArrow")
            b.setFocusPolicy(Qt.NoFocus)
            b.clicked.connect(slot)
            nav.addWidget(b)
        nav.addStretch(1)
        center.addLayout(nav)

        self.info = QFrame()
        self.info.setObjectName("infoBar")
        il = QVBoxLayout(self.info)
        il.setContentsMargins(14, 8, 14, 8)
        il.setSpacing(2)
        self.info_title = QLabel()
        self.info_title.setTextFormat(Qt.RichText)
        self.info_title.setAlignment(Qt.AlignCenter)
        self.info_detail = QLabel()
        self.info_detail.setObjectName("hint")
        self.info_detail.setAlignment(Qt.AlignCenter)
        self.info_detail.setWordWrap(True)
        il.addWidget(self.info_title)
        il.addWidget(self.info_detail)
        self.info.setFixedHeight(66)
        center.addWidget(self.info)
        body.addLayout(center, 1)

        # ------------------------------------------------ direita: controles
        side = QFrame()
        side.setObjectName("card")
        side.setFixedWidth(310)
        sl = QVBoxLayout(side)
        sl.setContentsMargins(14, 14, 14, 14)
        sl.setSpacing(8)

        lbl = QLabel("VOCÊ JOGOU DE")
        lbl.setObjectName("sectionTitle")
        sl.addWidget(lbl)
        self.player_combo = QComboBox()
        self.player_combo.setFocusPolicy(Qt.NoFocus)
        self.player_combo.activated.connect(self._on_player_chosen)
        sl.addWidget(self.player_combo)

        lbl2 = QLabel("LANCES")
        lbl2.setObjectName("sectionTitle")
        sl.addSpacing(6)
        sl.addWidget(lbl2)
        self.move_list = QListWidget()
        self.move_list.setFocusPolicy(Qt.NoFocus)
        self.move_list.setIconSize(self._icon_size())
        self.move_list.itemClicked.connect(self._on_item_clicked)
        self.move_list.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        sl.addWidget(self.move_list, 1)

        self.flip_btn = QPushButton("\u21c5  Virar tabuleiro")
        self.flip_btn.setFocusPolicy(Qt.NoFocus)
        self.flip_btn.clicked.connect(self._flip)
        sl.addWidget(self.flip_btn)
        self.summary_btn = QPushButton("Ver resumo da partida")
        self.summary_btn.setObjectName("primaryBtn")
        self.summary_btn.setFocusPolicy(Qt.NoFocus)
        self.summary_btn.clicked.connect(self.ver_resumo.emit)
        sl.addWidget(self.summary_btn)
        body.addWidget(side, 0)

        root.addLayout(body, 1)

        # atalhos de teclado (funcionam mesmo com outro widget em foco)
        for keys, slot in (
            (Qt.Key_Left, self._prev), (Qt.Key_Right, self._next),
            (Qt.Key_Up, self._prev), (Qt.Key_Down, self._next),
            (Qt.Key_Home, self._first), (Qt.Key_End, self._last),
            (Qt.Key_F, self._flip),
        ):
            sc = QShortcut(QKeySequence(keys), self)
            sc.setContext(Qt.WindowShortcut)
            sc.activated.connect(slot)

    @staticmethod
    def _icon_size():
        from PySide6.QtCore import QSize
        return QSize(20, 20)

    # ------------------------------------------------------------------ carga

    def load(self, ga, player_name: str = ""):
        self.ga = ga
        gd = ga.game
        board = chess.Board()
        self.positions = [board.fen()]
        first = ga.moves[0] if ga.moves else None
        first_eval = first.eval_antes if first else 0
        self.eval_white = [first_eval if (not first or first.cor == "white") else -first_eval]
        for m in ga.moves:
            board.push_uci(m.uci)
            self.positions.append(board.fen())
            self.eval_white.append(m.eval_depois if m.cor == "white" else -m.eval_depois)

        # jogadores (cabeçalho e seletor)
        def elo(key):
            v = gd.headers.get(key, "")
            return f" <span style='color:{theme.MUTED}'>({v})</span>" if v.strip().isdigit() else ""

        self.lbl_white.setText(
            f"<span style='font-size:20px'>\u2654</span> <b style='font-size:15px'>{gd.white}</b>{elo('WhiteElo')}"
            f"<br><span style='font-size:20px;font-weight:700'>{ga.precisao_brancas:.1f}%</span>"
            f" <span style='color:{theme.MUTED}'>de acertos</span>"
        )
        self.lbl_black.setText(
            f"<b style='font-size:15px'>{gd.black}</b>{elo('BlackElo')} <span style='font-size:20px'>\u265a</span>"
            f"<br><span style='font-size:20px;font-weight:700'>{ga.precisao_pretas:.1f}%</span>"
            f" <span style='color:{theme.MUTED}'>de acertos</span>"
        )
        self.lbl_result.setText(f"{gd.result}")

        self.player_combo.blockSignals(True)
        self.player_combo.clear()
        self.player_combo.addItem(f"{gd.white}  (Brancas)", gd.white)
        self.player_combo.addItem(f"{gd.black}  (Pretas)", gd.black)
        side = side_of(gd, player_name)
        self.player_combo.setCurrentIndex(1 if side == "black" else 0)
        self.player_combo.blockSignals(False)
        # sem jogador reconhecido: sempre abre pelas brancas
        self.board.flipped = side == "black"

        self._build_move_list()
        self.idx = len(ga.moves) - 1
        self._refresh()

    def _on_player_chosen(self, index: int):
        name = self.player_combo.itemData(index)
        self.board.set_flipped(index == 1)
        self.jogador_escolhido.emit(name)

    def _build_move_list(self):
        self.move_list.clear()
        for i, m in enumerate(self.ga.moves):
            num = f"{m.numero}." if m.cor == "white" else f"{m.numero}..."
            item = QListWidgetItem(theme.badge_icon(m.categoria, 20), f"{num}  {m.san}")
            item.setToolTip(config.CATEGORIES[m.categoria]["nome"])
            item.setData(Qt.UserRole, i)
            self.move_list.addItem(item)

    # -------------------------------------------------------------- navegação

    def _first(self):
        self._go(-1)

    def _last(self):
        if self.ga:
            self._go(len(self.ga.moves) - 1)

    def _prev(self):
        self._go(self.idx - 1)

    def _next(self):
        self._go(self.idx + 1)

    def _go(self, idx: int):
        if not self.ga:
            return
        self.idx = max(-1, min(len(self.ga.moves) - 1, idx))
        self._refresh()

    def _on_item_clicked(self, item):
        self._go(item.data(Qt.UserRole))

    def _flip(self):
        self.board.set_flipped(not self.board.flipped)
        self.player_combo.blockSignals(True)
        self.player_combo.setCurrentIndex(1 if self.board.flipped else 0)
        self.player_combo.blockSignals(False)

    def _refresh(self):
        if not self.ga:
            return
        board = chess.Board(self.positions[self.idx + 1])
        last_move = best_uci = before_fen = categoria = None

        if self.idx >= 0:
            m = self.ga.moves[self.idx]
            last_move = chess.Move.from_uci(m.uci)
            categoria = m.categoria
            before_fen = self.positions[self.idx]
            if m.melhor_uci and m.melhor_uci != m.uci:
                best_uci = m.melhor_uci
            cat = config.CATEGORIES[m.categoria]
            num = f"{m.numero}." if m.cor == "white" else f"{m.numero}..."
            self.info_title.setText(
                f"<b style='font-size:15px'>{num} {m.san}</b> &nbsp;"
                f"<b style='color:{cat['cor']}'>{cat['selo']} {cat['nome']}</b>"
            )
            partes = []
            if best_uci:
                partes.append(f"Melhor opção: {m.melhor_san}")
            if m.perda >= 0.5:
                partes.append(f"perdeu {m.perda:.1f} pts de chance")
            if m.timestamp is not None:
                partes.append(f"gastou {m.timestamp / 10:.1f} s")
            if m.clock is not None:
                partes.append(f"relógio {fmt_clock(m.clock)}")
            self.info_detail.setText("  ·  ".join(partes) if partes else " ")
        else:
            self.info_title.setText("<b style='font-size:15px'>Posição inicial</b>")
            self.info_detail.setText("Use as setas \u2190 \u2192 do teclado ou clique em um lance.")

        self.board.set_position(
            board, last_move=last_move, best_uci=best_uci, categoria=categoria,
            eval_white_cp=self.eval_white[self.idx + 1], before_fen=before_fen,
        )
        self.move_list.blockSignals(True)
        self.move_list.setCurrentRow(self.idx if self.idx >= 0 else -1)
        if self.idx >= 0:
            self.move_list.scrollToItem(self.move_list.item(self.idx))
        self.move_list.blockSignals(False)
