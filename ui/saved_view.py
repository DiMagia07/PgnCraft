"""Histórico: análises salvas, com busca, ordenação e estatísticas."""
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QComboBox, QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem,
    QMessageBox, QPushButton, QVBoxLayout, QWidget,
)


class SavedView(QWidget):
    abrir = Signal(int)          # game_id
    excluir = Signal(int)        # game_id
    nova_analise = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._games = []
        layout = QVBoxLayout(self)
        layout.setContentsMargins(40, 32, 40, 28)
        layout.setSpacing(10)

        title = QLabel("Histórico")
        title.setObjectName("pageTitle")
        self.hint = QLabel("Clique duas vezes em uma partida para reabrir a análise (sem recalcular).")
        self.hint.setObjectName("pageSub")
        layout.addWidget(title)
        layout.addWidget(self.hint)
        layout.addSpacing(8)

        row = QHBoxLayout()
        row.setSpacing(8)
        self.search = QLineEdit()
        self.search.setPlaceholderText("Buscar por jogador, data, resultado ou abertura...")
        self.search.textChanged.connect(self._apply)
        self.sort = QComboBox()
        self.sort.setFocusPolicy(Qt.NoFocus)
        self.sort.setToolTip("Ordenar o histórico")
        for rotulo, chave in (
            ("Mais recentes", "recentes"),
            ("Mais antigas", "antigas"),
            ("Maior precisão", "precisao"),
            ("Jogador (A-Z)", "jogador"),
        ):
            self.sort.addItem(rotulo, chave)
        self.sort.currentIndexChanged.connect(self._apply)
        row.addWidget(self.search, 1)
        row.addWidget(self.sort)
        layout.addLayout(row)

        self.stats = QLabel()
        self.stats.setObjectName("hint")
        layout.addWidget(self.stats)

        self.list = QListWidget()
        self.list.setObjectName("historyList")
        self.list.itemDoubleClicked.connect(self._on_double_click)
        layout.addWidget(self.list, 1)

        self.empty = QLabel("Nenhuma partida analisada ainda.\nClique em “Nova partida” para começar.")
        self.empty.setObjectName("hint")
        self.empty.setAlignment(Qt.AlignCenter)
        layout.addWidget(self.empty)

        buttons = QHBoxLayout()
        open_btn = QPushButton("Abrir selecionada")
        open_btn.setObjectName("primaryBtn")
        open_btn.clicked.connect(self._open_selected)
        del_btn = QPushButton("Excluir")
        del_btn.setObjectName("dangerBtn")
        del_btn.clicked.connect(self._delete)
        buttons.addWidget(open_btn)
        buttons.addWidget(del_btn)
        buttons.addStretch(1)
        layout.addLayout(buttons)

    # ------------------------------------------------------------------ carga

    def load(self, games):
        self._games = [dict(g) for g in games]
        self.search.blockSignals(True)
        self.search.clear()
        self.search.blockSignals(False)
        self._apply()

    def _apply(self, *_):
        jogos = list(self._games)
        termo = self.search.text().strip().casefold()
        if termo:
            jogos = [g for g in jogos if termo in self._texto(g)]

        modo = self.sort.currentData()
        if modo == "antigas":
            jogos.sort(key=lambda g: (g.get("created_at") or "", g["id"]))
        elif modo == "precisao":
            jogos.sort(
                key=lambda g: max(
                    g.get("precisao_brancas") or 0.0, g.get("precisao_pretas") or 0.0
                ),
                reverse=True,
            )
        elif modo == "jogador":
            jogos.sort(
                key=lambda g: (
                    str(g.get("white") or "").casefold(),
                    str(g.get("black") or "").casefold(),
                )
            )
        else:  # recentes
            jogos.sort(key=lambda g: (g.get("created_at") or "", g["id"]), reverse=True)

        self._atualizar_stats(jogos)
        self._fill(jogos)

    @staticmethod
    def _texto(g) -> str:
        return " ".join(
            str(g.get(k) or "") for k in ("white", "black", "date", "result", "eco")
        ).casefold()

    def _atualizar_stats(self, jogos):
        if not jogos:
            self.stats.setText("")
            return
        valores = []
        for g in jogos:
            for k in ("precisao_brancas", "precisao_pretas"):
                v = g.get(k)
                if v is not None:
                    valores.append(float(v))
        media = f" · precisão média {sum(valores) / len(valores):.1f}%" if valores else ""
        n = len(jogos)
        self.stats.setText(f"{n} partida{'s' if n != 1 else ''}{media}")

    # ------------------------------------------------------------------ lista

    def _fill(self, games):
        self.list.clear()
        for g in games:
            elo_w = f" ({g['white_elo']})" if g.get("white_elo") else ""
            elo_b = f" ({g['black_elo']})" if g.get("black_elo") else ""
            pb = g.get("precisao_brancas")
            pp = g.get("precisao_pretas")
            acertos = (
                f"acertos {pb:.0f}% × {pp:.0f}%" if pb is not None and pp is not None else None
            )
            line2 = " · ".join(
                x for x in (g.get("date"), g.get("result"), acertos) if x and x != "?"
            )
            item = QListWidgetItem(f"{g['white']}{elo_w}  vs  {g['black']}{elo_b}\n{line2}")
            item.setData(Qt.UserRole, g["id"])
            self.list.addItem(item)

        tem = self.list.count() > 0
        if tem:
            self.empty.hide()
        else:
            if self.search.text().strip() and self._games:
                self.empty.setText("Nenhuma partida encontrada para essa busca.")
            else:
                self.empty.setText(
                    "Nenhuma partida analisada ainda.\n"
                    "Clique em “Nova partida” para começar."
                )
            self.empty.show()
        if tem:
            self.list.setCurrentRow(0)

    # ----------------------------------------------------------------- ações

    def _on_double_click(self, item):
        self.abrir.emit(item.data(Qt.UserRole))

    def _open_selected(self):
        item = self.list.currentItem()
        if item:
            self.abrir.emit(item.data(Qt.UserRole))

    def _delete(self):
        item = self.list.currentItem()
        if not item:
            return
        ans = QMessageBox.question(
            self, "Excluir", "Excluir esta análise salva?",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No,
        )
        if ans == QMessageBox.Yes:
            self.excluir.emit(item.data(Qt.UserRole))
