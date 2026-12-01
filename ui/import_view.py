"""Tela 'Nova partida': colar PGN, abrir arquivo, escolher o jogador e analisar."""
import html

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QComboBox, QFileDialog, QFrame, QHBoxLayout, QLabel, QMessageBox,
    QPlainTextEdit, QPushButton, QVBoxLayout, QWidget,
)

from pgncraft import pgn_reader
from . import theme
from .analysis_view import side_of


class ImportView(QWidget):
    analisar = Signal(object, str)   # (GameData, nome do jogador escolhido)

    def __init__(self, config_store, parent=None):
        super().__init__(parent)
        self.config_store = config_store
        self.gd = None
        self.gds = []
        self.ignoradas = []

        outer = QVBoxLayout(self)
        outer.setContentsMargins(40, 32, 40, 28)
        outer.setSpacing(0)

        title = QLabel("Nova partida")
        title.setObjectName("pageTitle")
        subtitle = QLabel(
            "Cole o PGN exportado do Chess.com (com ou sem tempo dos lances) ou abra um "
            "arquivo. Pode conter várias partidas."
        )
        subtitle.setObjectName("pageSub")
        outer.addWidget(title)
        outer.addWidget(subtitle)
        outer.addSpacing(18)

        self.pgn_edit = QPlainTextEdit()
        self.pgn_edit.setPlaceholderText(
            '[Event "Live Chess"]\n[White "..."]\n[Black "..."]\n\n1. e4 e5 2. Nf3 Nc6 ...'
        )
        self.pgn_edit.setMinimumHeight(200)
        outer.addWidget(self.pgn_edit, 1)
        outer.addSpacing(10)

        row = QHBoxLayout()
        open_btn = QPushButton("\U0001F4C2  Abrir arquivo .pgn")
        open_btn.clicked.connect(self._abrir_arquivo)
        paste_btn = QPushButton("Colar")
        paste_btn.clicked.connect(self._colar)
        clear_btn = QPushButton("Limpar")
        clear_btn.clicked.connect(self.pgn_edit.clear)
        row.addWidget(open_btn)
        row.addWidget(paste_btn)
        row.addWidget(clear_btn)
        row.addStretch(1)
        outer.addLayout(row)
        outer.addSpacing(14)

        # cartão com a partida detectada + escolha do jogador
        self.card = QFrame()
        self.card.setObjectName("card")
        cl = QVBoxLayout(self.card)
        cl.setContentsMargins(18, 14, 18, 14)
        cl.setSpacing(8)
        self.lbl_game = QLabel()
        self.lbl_game.setTextFormat(Qt.RichText)
        cl.addWidget(self.lbl_game)
        who = QHBoxLayout()
        who_lbl = QLabel("Quem é você nesta partida?")
        who_lbl.setObjectName("hint")
        self.player_combo = QComboBox()
        self.player_combo.setMinimumWidth(280)
        who.addWidget(who_lbl)
        who.addWidget(self.player_combo)
        who.addStretch(1)
        self.analyze_btn = QPushButton("Analisar partida  \u25b6")
        self.analyze_btn.setObjectName("primaryBtn")
        self.analyze_btn.clicked.connect(self._analisar)
        who.addWidget(self.analyze_btn)
        cl.addLayout(who)
        self.card.hide()
        outer.addWidget(self.card)

        self.error_label = QLabel("")
        self.error_label.setObjectName("errorLabel")
        self.error_label.setWordWrap(True)
        outer.addWidget(self.error_label)

        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(350)
        self._timer.timeout.connect(self._validar)
        self.pgn_edit.textChanged.connect(self._timer.start)

    # ----------------------------------------------------------------- ações

    def reset(self):
        self.pgn_edit.clear()
        self.error_label.setText("")
        self.card.hide()
        self.gd = None
        self.gds = []
        self.ignoradas = []

    def _colar(self):
        from PySide6.QtWidgets import QApplication
        self.pgn_edit.setPlainText(QApplication.clipboard().text())

    def _abrir_arquivo(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Abrir PGN", "", "Arquivos PGN (*.pgn *.txt);;Todos os arquivos (*)"
        )
        if not path:
            return
        try:
            with open(path, "rb") as f:
                bruto = f.read()
        except OSError as e:
            QMessageBox.critical(self, "Erro", f"Não foi possível ler o arquivo:\n{e}")
            return
        # PGNs vindos de sites antigos podem não estar em UTF-8
        if bruto[:2] in (b"\xff\xfe", b"\xfe\xff"):
            codificacoes = ("utf-16",)
        else:
            codificacoes = ("utf-8-sig", "cp1252", "latin-1")
        for codificacao in codificacoes:
            try:
                self.pgn_edit.setPlainText(bruto.decode(codificacao))
                return
            except UnicodeDecodeError:
                continue

    def _validar(self):
        text = self.pgn_edit.toPlainText()
        self.gd = None
        self.gds = []
        self.ignoradas = []
        if not text.strip():
            self.error_label.setText("")
            self.card.hide()
            return
        try:
            gds, ignoradas = pgn_reader.parse_pgn_games_com_erros(text)
        except pgn_reader.PgnError as e:
            self.error_label.setText(str(e))
            self.card.hide()
            return
        self.gds = gds
        self.gd = gds[0]
        self.ignoradas = ignoradas
        if ignoradas:
            detalhe = "; ".join(ignoradas[:3])
            if len(ignoradas) > 3:
                detalhe += f"; e mais {len(ignoradas) - 3}"
            self.error_label.setText(
                f"{len(ignoradas)} partida(s) ignorada(s) por erro: {detalhe}"
            )
        else:
            self.error_label.setText("")

        if len(gds) == 1:
            gd = gds[0]
            h = gd.headers
            brancas = html.escape(gd.white)
            pretas = html.escape(gd.black)
            det = [
                f"<b style='font-size:15px'>{brancas}</b> vs "
                f"<b style='font-size:15px'>{pretas}</b>"
            ]
            extras = [
                html.escape(str(x))
                for x in (h.get("Date"), gd.result, f"{len(gd.moves)} lances")
                if x and x != "?"
            ]
            det.append(f"<span style='color:{theme.MUTED}'>{' · '.join(extras)}</span>")
            self.lbl_game.setText("<br>".join(det))
            self.analyze_btn.setText("Analisar partida  \u25b6")
            self.player_combo.clear()
            self.player_combo.addItem(f"{gd.white}  (Brancas)", gd.white)
            self.player_combo.addItem(f"{gd.black}  (Pretas)", gd.black)
            side = side_of(gd, self.config_store.get("player_name", ""))
            self.player_combo.setCurrentIndex(1 if side == "black" else 0)
        else:
            self.lbl_game.setText(
                f"<b style='font-size:15px'>{len(gds)} partidas detectadas</b><br>"
                f"<span style='color:{theme.MUTED}'>"
                f"{html.escape(gds[0].white)} vs {html.escape(gds[0].black)} … "
                f"{html.escape(gds[-1].white)} vs {html.escape(gds[-1].black)}</span>"
            )
            self.analyze_btn.setText(f"Analisar todas ({len(gds)})  \u25b6")
            self.player_combo.clear()
            nomes = []
            for g in gds:
                for n in (g.white, g.black):
                    if n and n != "?" and n not in nomes:
                        nomes.append(n)
            for n in nomes:
                self.player_combo.addItem(n, n)
            i = self.player_combo.findData(self.config_store.get("player_name", ""))
            self.player_combo.setCurrentIndex(max(0, i))
        self.card.show()

    def _analisar(self):
        if not self.gds:
            self._validar()
        if not self.gds:
            if not self.error_label.text():
                self.error_label.setText("Cole um PGN ou abra um arquivo primeiro.")
            return
        nome = self.player_combo.currentData() or ""
        self.config_store.set("player_name", nome)
        alvo = self.gds if len(self.gds) > 1 else self.gds[0]
        self.analisar.emit(alvo, nome)
