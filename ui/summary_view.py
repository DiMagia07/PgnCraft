"""Revisão da partida: precisão de cada lado e contagem por categoria."""
import html

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QFileDialog, QFrame, QGridLayout, QHBoxLayout, QLabel, QPushButton,
    QVBoxLayout, QWidget,
)

from pgncraft import config
from . import theme


class SummaryView(QWidget):
    voltar = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.ga = None
        outer = QVBoxLayout(self)
        outer.setContentsMargins(40, 32, 40, 28)
        outer.setSpacing(14)

        title = QLabel("Revisão da partida")
        title.setObjectName("pageTitle")
        title.setAlignment(Qt.AlignCenter)
        self.subtitle = QLabel()
        self.subtitle.setObjectName("pageSub")
        self.subtitle.setAlignment(Qt.AlignCenter)
        outer.addWidget(title)
        outer.addWidget(self.subtitle)

        card = QFrame()
        card.setObjectName("card")
        card.setMaximumWidth(620)
        self.card = card
        cl = QVBoxLayout(card)
        cl.setContentsMargins(28, 22, 28, 22)
        cl.setSpacing(14)

        # precisão no topo
        top = QHBoxLayout()
        self.acc_white = self._acc_block(Qt.AlignLeft)
        self.acc_black = self._acc_block(Qt.AlignRight)
        top.addLayout(self.acc_white["layout"], 1)
        top.addLayout(self.acc_black["layout"], 1)
        cl.addLayout(top)

        line = QFrame()
        line.setFixedHeight(1)
        line.setStyleSheet(f"background-color:{theme.BORDER};")
        cl.addWidget(line)

        self.grid = QGridLayout()
        self.grid.setHorizontalSpacing(12)
        self.grid.setVerticalSpacing(10)
        self.grid.setColumnStretch(0, 1)
        self.grid.setColumnStretch(2, 1)
        cl.addLayout(self.grid)

        row = QHBoxLayout()
        row.addStretch(1)
        row.addWidget(card, 1)
        row.addStretch(1)
        outer.addLayout(row)

        back = QPushButton("\u2190  Voltar para a análise")
        back.clicked.connect(self.voltar.emit)
        outer.addWidget(back, 0, Qt.AlignCenter)
        self.save_btn = QPushButton("\U0001F4BE  Salvar imagem do resumo")
        self.save_btn.setObjectName("smallBtn")
        self.save_btn.clicked.connect(self._salvar_imagem)
        outer.addWidget(self.save_btn, 0, Qt.AlignCenter)
        outer.addStretch(1)

    def _acc_block(self, align):
        lay = QVBoxLayout()
        lay.setSpacing(0)
        name = QLabel()
        name.setObjectName("playerName")
        num = QLabel()
        num.setObjectName("bigNumber")
        cap = QLabel("de acertos")
        cap.setObjectName("hint")
        for w in (name, num, cap):
            w.setAlignment(align)
            lay.addWidget(w)
        return {"layout": lay, "name": name, "num": num}

    def load(self, ga):
        self.ga = ga
        gd = ga.game
        brancas = html.escape(gd.white)
        pretas = html.escape(gd.black)
        self.subtitle.setText(f"{html.escape(gd.white)} vs {html.escape(gd.black)}  ·  {gd.result}")
        self.acc_white["name"].setText(f"\u2654  {brancas}")
        self.acc_white["num"].setText(f"{ga.precisao_brancas:.1f}%")
        self.acc_black["name"].setText(f"{pretas}  \u265a")
        self.acc_black["num"].setText(f"{ga.precisao_pretas:.1f}%")

        while self.grid.count():
            item = self.grid.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        contagem = ga.contagem
        for r, key in enumerate(config.CATEGORY_ORDER):
            info = config.CATEGORIES[key]
            self.grid.addWidget(self._count(contagem[key]["white"], info["cor"], Qt.AlignLeft), r, 0)
            icon = QLabel()
            icon.setPixmap(theme.badge_pixmap(key, 26))
            name = QLabel(info["nome"])
            name.setStyleSheet(f"color:{info['cor']};font-weight:600;font-size:14px;")
            cell = QHBoxLayout()
            cell.setSpacing(8)
            cell.addWidget(icon)
            cell.addWidget(name)
            holder = QWidget()
            holder.setLayout(cell)
            holder.setStyleSheet("background: transparent;")
            icon.setStyleSheet("background: transparent;")
            self.grid.addWidget(holder, r, 1, Qt.AlignCenter)
            self.grid.addWidget(self._count(contagem[key]["black"], info["cor"], Qt.AlignRight), r, 2)

    def _salvar_imagem(self):
        if not self.ga:
            return
        base = f"{self.ga.game.white}_vs_{self.ga.game.black}".replace(" ", "_")
        path, _ = QFileDialog.getSaveFileName(
            self, "Salvar resumo", f"resumo_{base}.png", "Imagem PNG (*.png)"
        )
        if not path:
            return
        if not path.lower().endswith(".png"):
            path += ".png"
        ok = self.card.grab().save(path)
        self.save_btn.setText(
            "\U0001F4BE  Imagem salva" if ok else "\U0001F4BE  Falhou ao salvar"
        )
        QTimer.singleShot(
            1600, lambda: self.save_btn.setText("\U0001F4BE  Salvar imagem do resumo")
        )

    @staticmethod
    def _count(n, color, align):
        lbl = QLabel(str(n))
        lbl.setAlignment(align | Qt.AlignVCenter)
        lbl.setStyleSheet(
            f"font-size:18px;font-weight:700;color:{color if n else theme.MUTED};"
        )
        return lbl
