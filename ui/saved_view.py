"""Histórico: análises salvas, com busca."""
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem,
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

        self.search = QLineEdit()
        self.search.setPlaceholderText("Buscar por jogador, data ou resultado...")
        self.search.textChanged.connect(self._filter)
        layout.addWidget(self.search)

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

    def load(self, games):
        self._games = [dict(g) for g in games]
        self.search.blockSignals(True)
        self.search.clear()
        self.search.blockSignals(False)
        self._fill(self._games)

    def _fill(self, games):
        self.list.clear()
        for g in games:
            elo_w = f" ({g['white_elo']})" if g.get("white_elo") else ""
            elo_b = f" ({g['black_elo']})" if g.get("black_elo") else ""
            line2 = " · ".join(
                x for x in (
                    g.get("date"), g.get("result"),
                    f"acertos {g['precisao_brancas']:.0f}% × {g['precisao_pretas']:.0f}%",
                ) if x and x != "?"
            )
            item = QListWidgetItem(f"{g['white']}{elo_w}  vs  {g['black']}{elo_b}\n{line2}")
            item.setData(Qt.UserRole, g["id"])
            self.list.addItem(item)
        tem = self.list.count() > 0
        if tem:
            self.empty.hide()
        else:
            buscando = bool(self.search.text().strip())
            if buscando and self._games:
                self.empty.setText("Nenhuma partida encontrada para essa busca.")
            else:
                self.empty.setText(
                    "Nenhuma partida analisada ainda.\n"
                    "Clique em “Nova partida” para começar."
                )
            self.empty.show()
        if tem:
            self.list.setCurrentRow(0)

    def _filter(self, text):
        t = text.strip().casefold()
        if not t:
            self._fill(self._games)
            return
        self._fill([
            g for g in self._games
            if t in " ".join(str(g.get(k) or "") for k in ("white", "black", "date", "result", "eco")).casefold()
        ])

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
