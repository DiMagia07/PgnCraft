"""Tela de análise: tabuleiro centralizado, navegação, lista de lances e jogador."""
import html

import chess
from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QShortcut, QKeySequence
from PySide6.QtWidgets import (
    QApplication, QComboBox, QFileDialog, QFrame, QHBoxLayout, QLabel,
    QLineEdit, QListWidget, QListWidgetItem, QMenu, QPlainTextEdit,
    QPushButton, QVBoxLayout, QWidget,
)

from pgncraft import config
from . import sounds, theme
from .board_widget import BoardWidget
from .eval_graph import EvalGraph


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


DICA_INICIAL = (
    "Use \u2190 \u2192 ou clique num lance.  ·  Botão direito: setas e "
    "casas vermelhas; esquerdo limpa (Ctrl+Z desfaz)."
)
# Texto "do pior caso" de um lance (cabe mais que qualquer combinação real):
# serve para a barra de informações ter altura estável ao navegar.
TEXTO_LONGO = (
    "Melhor opção: Nf3+ · perdeu 99.9 pts de chance · "
    "gastou 999.9 s · relógio 120:00"
)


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
    reanalisar = Signal()
    nota_alterada = Signal(int, str)      # (índice do lance, texto)
    profundidade_mudou = Signal(int)

    def __init__(self, config_store, parent=None):
        super().__init__(parent)
        self.config_store = config_store
        self.sounds = sounds.SoundPlayer(bool(config_store.get("sound_enabled", True)))
        self.ga = None
        self.idx = -1
        self.positions = []     # FEN após cada lance; positions[0] = início
        self.eval_white = []    # avaliação (brancas) alinhada com positions
        self._nota_idx = None   # lance a que o texto da caixa de nota se refere
        self._info_cache = (0, "", 0)   # (largura, fonte, altura do texto mais longo)

        root = QVBoxLayout(self)
        root.setContentsMargins(16, 12, 16, 12)
        root.setSpacing(8)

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

        # ------------------------------- aviso de análise vinda do histórico
        self.cache_bar = QFrame()
        self.cache_bar.setObjectName("cacheBar")
        cbl = QHBoxLayout(self.cache_bar)
        cbl.setContentsMargins(12, 6, 12, 6)
        cbl.setSpacing(10)
        self.cache_lbl = QLabel()
        self.cache_lbl.setObjectName("hint")
        self.cache_lbl.setWordWrap(True)
        self.reanalisar_btn = QPushButton("Reanalisar")
        self.reanalisar_btn.setObjectName("smallBtn")
        self.reanalisar_btn.setFocusPolicy(Qt.NoFocus)
        self.reanalisar_btn.setToolTip("Refaz a análise desta partida com a profundidade atual")
        self.reanalisar_btn.clicked.connect(self.reanalisar.emit)
        cbl.addWidget(self.cache_lbl, 1)
        cbl.addWidget(self.reanalisar_btn)
        self.cache_bar.hide()
        root.addWidget(self.cache_bar)

        body = QHBoxLayout()
        body.setSpacing(12)

        # ------------------------------------------------ centro: tabuleiro
        center = QVBoxLayout()
        center.setSpacing(8)
        self.board = BoardWidget()
        center.addWidget(self.board, 1)

        self.graph = EvalGraph()
        self.graph.clicado.connect(lambda i: self._go(i - 1))
        center.addWidget(self.graph)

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

        self.export_btn = QPushButton("Exportar")
        self.export_btn.setObjectName("smallBtn")
        self.export_btn.setFocusPolicy(Qt.NoFocus)
        menu = QMenu(self.export_btn)
        menu.addAction("Copiar PGN", self._copiar_pgn)
        menu.addAction("Copiar FEN da posição", self._copiar_fen)
        menu.addAction("Salvar tabuleiro (PNG)", self._salvar_tabuleiro)
        menu.addAction("Limpar setas desta posição", self.board.clear_current_arrows)
        menu.addAction("Limpar casas destacadas desta posição",
                       self.board.clear_current_highlights)
        self.export_btn.setMenu(menu)
        nav.addWidget(self.export_btn)

        self.sound_btn = QPushButton("Som")
        self.sound_btn.setObjectName("smallBtn")
        self.sound_btn.setCheckable(True)
        self.sound_btn.setChecked(self.sounds.enabled)
        self.sound_btn.setFocusPolicy(Qt.NoFocus)
        self.sound_btn.setFixedWidth(52)
        self.sound_btn.setToolTip("Sons ao navegar pelos lances")
        self.sound_btn.toggled.connect(self._toggle_sound)
        nav.addWidget(self.sound_btn)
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
        # a altura é ajustada em _ajustar_info() (o texto pode ter 1–4 linhas)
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

        lbl_prof = QLabel("PROFUNDIDADE")
        lbl_prof.setObjectName("sectionTitle")
        sl.addSpacing(6)
        sl.addWidget(lbl_prof)
        self.depth_combo = QComboBox()
        self.depth_combo.setFocusPolicy(Qt.NoFocus)
        self.depth_combo.setToolTip(
            "Profundidade da análise. Mais alto = mais preciso (e mais lento)."
        )
        for d in (10, 12, 14, 16, 18, 20):
            rotulo = f"{d}" + ("  (padrão)" if d == config.DEFAULT_ANALYSIS_DEPTH else "")
            self.depth_combo.addItem(rotulo, d)
        try:
            atual = int(self.config_store.get("analysis_depth", config.DEFAULT_ANALYSIS_DEPTH))
        except (TypeError, ValueError):
            atual = config.DEFAULT_ANALYSIS_DEPTH
        pos = self.depth_combo.findData(atual)
        if pos < 0:
            pos = self.depth_combo.findData(config.DEFAULT_ANALYSIS_DEPTH)
        self.depth_combo.setCurrentIndex(max(0, pos))
        self.depth_combo.currentIndexChanged.connect(self._on_depth)
        sl.addWidget(self.depth_combo)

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

        lbl_nota = QLabel("NOTA DESTE LANCE")
        lbl_nota.setObjectName("sectionTitle")
        sl.addWidget(lbl_nota)
        self.nota_edit = QPlainTextEdit()
        self.nota_edit.setFixedHeight(62)
        self.nota_edit.setPlaceholderText("Anote algo sobre este lance...")
        self.nota_edit.setEnabled(False)
        self._nota_timer = QTimer(self)
        self._nota_timer.setSingleShot(True)
        self._nota_timer.setInterval(600)
        self._nota_timer.timeout.connect(self._salvar_nota)
        self.nota_edit.textChanged.connect(self._nota_timer.start)
        sl.addWidget(self.nota_edit)

        self.flip_btn = QPushButton("\u21c5  Virar tabuleiro")
        self.flip_btn.setFocusPolicy(Qt.NoFocus)
        self.flip_btn.clicked.connect(self._flip)
        sl.addWidget(self.flip_btn)
        self.summary_btn = QPushButton("Ver resumo da partida")
        self.summary_btn.setObjectName("primaryBtn")
        self.summary_btn.setFocusPolicy(Qt.NoFocus)
        self.summary_btn.clicked.connect(self._ir_resumo)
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

        # Ctrl+Z: desfaz as anotações do tabuleiro; na caixa de nota, o texto
        self._undo_shortcut = QShortcut(QKeySequence.Undo, self)
        self._undo_shortcut.setContext(Qt.WindowShortcut)
        self._undo_shortcut.activated.connect(self._desfazer)

    @staticmethod
    def _icon_size():
        from PySide6.QtCore import QSize
        return QSize(20, 20)

    # ------------------------------------------------------------------ carga

    def load(self, ga, player_name: str = ""):
        # grava uma anotação que ainda estava sendo digitada, antes de trocar de partida
        self.flush_note()
        self._nota_idx = None
        self.ga = ga
        self.board.clear_all_annotations()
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

        self.graph.set_data(self.eval_white, 0)

        # jogadores (cabeçalho e seletor)
        def elo(key):
            v = str(gd.headers.get(key, "")).strip()
            return (f" <span style='color:{theme.MUTED}'>({html.escape(v)})</span>"
                    if v.isdigit() else "")

        brancas = html.escape(gd.white)
        pretas = html.escape(gd.black)
        self.lbl_white.setText(
            f"<span style='font-size:20px'>\u2654</span> <b style='font-size:15px'>{brancas}</b>{elo('WhiteElo')}"
            f"<br><span style='font-size:20px;font-weight:700'>{ga.precisao_brancas:.1f}%</span>"
            f" <span style='color:{theme.MUTED}'>de acertos</span>"
        )
        self.lbl_black.setText(
            f"<b style='font-size:15px'>{pretas}</b>{elo('BlackElo')} <span style='font-size:20px'>\u265a</span>"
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

    # ---------------------------------------------- aviso de análise salva

    def set_cache_info(self, depth, engine_name, current_depth=None):
        partes = ["Análise salva"]
        if depth:
            partes.append(f"profundidade {int(depth)}")
        if engine_name:
            partes.append(str(engine_name))
        texto = " · ".join(partes)
        if depth and current_depth and int(depth) != int(current_depth):
            texto += (
                f" — a configuração atual é profundidade {int(current_depth)}. "
                "Use Reanalisar para refazer com esse valor."
            )
        self.cache_lbl.setText(texto)
        self.cache_bar.show()

    def clear_cache_info(self):
        self.cache_bar.hide()

    # ------------------------------------------------------------------ som

    def _toggle_sound(self, ligado: bool):
        self.sounds.enabled = bool(ligado)
        self.config_store.set("sound_enabled", bool(ligado))

    def _tocar_som(self, idx: int):
        if idx < 0 or idx >= len(self.ga.moves):
            return
        try:
            m = self.ga.moves[idx]
            antes = chess.Board(m.fen_antes)
            mv = chess.Move.from_uci(m.uci)
            depois = antes.copy()
            depois.push(mv)
            self.sounds.play(sounds.classify(antes, mv, depois))
        except (ValueError, KeyError):
            pass

    # ------------------------------------------------------------ controles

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
        novo = max(-1, min(len(self.ga.moves) - 1, idx))
        if novo == self.idx:
            self._refresh()
            return
        self.idx = novo
        self._refresh()
        self._tocar_som(novo)

    def _on_item_clicked(self, item):
        self._go(item.data(Qt.UserRole))

    def _flip(self):
        self.board.set_flipped(not self.board.flipped)
        self.player_combo.blockSignals(True)
        self.player_combo.setCurrentIndex(1 if self.board.flipped else 0)
        self.player_combo.blockSignals(False)

    def _desfazer(self):
        """Ctrl+Z: desfaz anotações do tabuleiro (ou o texto, se ele tem foco)."""
        foco = QApplication.focusWidget()
        if isinstance(foco, (QPlainTextEdit, QLineEdit)):
            foco.undo()
            return
        self.board.desfazer()

    def _altura_texto(self, texto: str, largura: int) -> int:
        """Altura que um texto com quebra de linha ocupa na largura dada."""
        lbl = QLabel(texto, self)
        lbl.setWordWrap(True)
        lbl.setFont(self.info_detail.font())
        lbl.setFixedWidth(largura)
        lbl.hide()          # é só para medir: nunca pode aparecer na tela
        lbl.ensurePolished()
        altura = lbl.heightForWidth(largura)
        lbl.deleteLater()
        return altura

    def _ajustar_info(self):
        """Dá à barra de informações a altura que o texto realmente precisa.

        QLabel com quebra de linha devolve um sizeHint de uma linha só, então
        a barra ficava com 54px e o texto (2–4 linhas em telas estreitas) era
        cortado. O tamanho acompanha o heightForWidth — e nunca fica menor que
        o texto mais longo possível (dica da posição inicial e um lance com
        todas as informações), para a barra e o tabuleiro não mudarem de
        tamanho ao navegar.
        """
        d = self.info_detail
        largura = d.width()
        if largura <= 0:
            return
        atual = self._altura_texto(d.text(), largura) if d.text().strip() else 0
        chave = (largura, d.font().key())
        if self._info_cache[:2] != chave:
            base = max(self._altura_texto(DICA_INICIAL, largura),
                       self._altura_texto(TEXTO_LONGO, largura))
            self._info_cache = (largura, d.font().key(), base)
        preciso = max(16, atual, self._info_cache[2])
        d.setFixedHeight(preciso)
        # a altura do cartão é calculada explicitamente: o sizeHint do QLabel
        # com quebra de linha continua "grande" e inflaria a barra
        lay = self.info.layout()
        m = lay.contentsMargins()
        altura = (m.top() + m.bottom() + lay.spacing()
                  + self.info_title.sizeHint().height() + preciso
                  + 2 * self.info.frameWidth())
        if self.info.height() != altura:
            self.info.setFixedHeight(altura)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._ajustar_info()

    def showEvent(self, event):
        super().showEvent(event)
        # na primeira exibição a fonte do tema ainda pode não estar aplicada;
        # mede de novo para a altura da barra já sair certa
        self._info_cache = (0, "", 0)
        self._ajustar_info()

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
                f"<b style='font-size:15px'>{num} {html.escape(m.san)}</b> &nbsp;"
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
            self.info_detail.setText(DICA_INICIAL)
        self._ajustar_info()

        self.board.set_position(
            board, last_move=last_move, best_uci=best_uci, categoria=categoria,
            eval_white_cp=self.eval_white[self.idx + 1], before_fen=before_fen,
        )
        self.move_list.blockSignals(True)
        self.move_list.setCurrentRow(self.idx if self.idx >= 0 else -1)
        if self.idx >= 0:
            self.move_list.scrollToItem(self.move_list.item(self.idx))
        self.move_list.blockSignals(False)

        # anotação e marcador do gráfico
        self._nota_timer.stop()
        if self._nota_idx is not None and self._nota_idx != self.idx:
            self._salvar_nota(self._nota_idx)   # não perde o que estava digitado
        self.nota_edit.blockSignals(True)
        self.nota_edit.setPlainText(self.ga.moves[self.idx].nota if self.idx >= 0 else "")
        self.nota_edit.blockSignals(False)
        self.nota_edit.setEnabled(self.idx >= 0)
        self._nota_idx = self.idx if self.idx >= 0 else None
        self.graph.set_idx(self.idx + 1)

    # ------------------------------------------------------- anotações/extras

    def flush_note(self):
        """Grava agora a anotação pendente (troca de partida, resumo, fechar app)."""
        if not self.ga:
            return
        self._nota_timer.stop()
        self._salvar_nota()

    def _salvar_nota(self, idx=None):
        if not self.ga:
            return
        if idx is None:
            idx = self._nota_idx if self._nota_idx is not None else self.idx
        if not (0 <= idx < len(self.ga.moves)):
            return
        texto = self.nota_edit.toPlainText().strip()
        m = self.ga.moves[idx]
        if texto != m.nota:
            m.nota = texto
            self.nota_alterada.emit(idx, texto)

    def _on_depth(self, index: int):
        valor = self.depth_combo.itemData(index)
        if valor:
            self.config_store.set("analysis_depth", int(valor))
            self.profundidade_mudou.emit(int(valor))

    def _ir_resumo(self):
        self.flush_note()
        self.ver_resumo.emit()

    # --------------------------------------------------------------- exportar

    def _copiar_pgn(self):
        if not self.ga:
            return
        QApplication.clipboard().setText(self.ga.game.pgn)
        self._piscar("PGN copiado")

    def _copiar_fen(self):
        if not self.ga:
            return
        QApplication.clipboard().setText(self.positions[self.idx + 1])
        self._piscar("FEN copiado")

    def _salvar_tabuleiro(self):
        if not self.ga:
            return
        base = f"{self.ga.game.white}_vs_{self.ga.game.black}".replace(" ", "_")
        path, _ = QFileDialog.getSaveFileName(
            self, "Salvar tabuleiro", f"{base}.png", "Imagem PNG (*.png)"
        )
        if not path:
            return
        if not path.lower().endswith(".png"):
            path += ".png"
        if self.board.grab().save(path):
            self._piscar("Imagem salva")
        else:
            self._piscar("Falhou ao salvar")

    def _piscar(self, texto: str):
        self.export_btn.setText(texto)
        QTimer.singleShot(1600, lambda: self.export_btn.setText("Exportar"))
