"""Testes da interface (tabuleiro, anotações e layout da tela de análise).

Rodam sem tela (QT_QPA_PLATFORM=offscreen). Se o PySide6 não estiver
instalado, são pulados — o job de núcleo do CI não precisa dele.
"""
import os
import sys
import tempfile
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if RAIZ not in sys.path:
    sys.path.insert(0, RAIZ)

try:
    from PySide6.QtCore import QPoint, Qt
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication
    TEM_QT = True
except ImportError:  # pragma: no cover - só quando falta PySide6
    TEM_QT = False

import chess  # noqa: E402

from pgncraft import analyzer, config, pgn_reader  # noqa: E402


def _pgn(nome: str) -> str:
    with open(os.path.join(RAIZ, "test_games", nome), encoding="utf-8") as f:
        return f.read()


def _analise(gd: pgn_reader.GameData) -> analyzer.GameAnalysis:
    moves = [
        analyzer.MoveAnalysis(
            numero=i // 2 + 1,
            cor="white" if i % 2 == 0 else "black",
            san=mv.san,
            uci=mv.uci,
            fen_antes="",
            categoria="bom",
            eval_antes=20 if i % 2 == 0 else -20,
            eval_depois=15 if i % 2 == 0 else -15,
            melhor_san=mv.san,
            melhor_uci=mv.uci,
            perda=1.0,
            precisao=90.0,
        )
        for i, mv in enumerate(gd.moves)
    ]
    ga = analyzer.GameAnalysis(game=gd, moves=moves)
    ga.precisao_brancas = 81.5
    ga.precisao_pretas = 73.2
    return ga


@unittest.skipUnless(TEM_QT, "PySide6 não instalado")
class TestTabuleiro(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        from ui.board_widget import BoardWidget

        self.board = BoardWidget()
        self.board.resize(700, 640)
        self.board.show()
        self.app.processEvents()

    def tearDown(self):
        self.board.close()

    def _centro(self, sq):
        ox, oy, s = self.board._geometry()
        r = self.board._square_rect(sq, ox, oy, s)
        return QPoint(int(r.center().x()), int(r.center().y()))

    def _arrastar(self, origem, destino):
        QTest.mousePress(self.board, Qt.RightButton, Qt.NoModifier, self._centro(origem))
        QTest.mouseMove(self.board, self._centro(destino), 10)
        QTest.mouseRelease(self.board, Qt.RightButton, Qt.NoModifier, self._centro(destino))
        self.app.processEvents()

    def test_seta_por_posicao_e_desfazer(self):
        self.board.set_position(chess.Board())
        self._arrastar(chess.E2, chess.E4)
        self.assertEqual(self.board.user_arrows, [(chess.E2, chess.E4)])

        # navegar para outra posição e voltar mantém as setas
        outro = chess.Board()
        outro.push_uci("e2e4")
        self.board.set_position(outro)
        self.assertEqual(self.board.user_arrows, [])
        self.board.set_position(chess.Board())
        self.assertEqual(self.board.user_arrows, [(chess.E2, chess.E4)])

        # repetir o arrasto apaga; Ctrl+Z devolve
        self._arrastar(chess.E2, chess.E4)
        self.assertEqual(self.board.user_arrows, [])
        self.assertTrue(self.board.desfazer())
        self.assertEqual(self.board.user_arrows, [(chess.E2, chess.E4)])

    def test_clique_esquerdo_limpa_so_a_posicao_atual(self):
        inicial = chess.Board()
        outro = chess.Board()
        outro.push_uci("e2e4")
        self.board.set_position(outro)
        self._arrastar(chess.E7, chess.E5)
        setas_outro = list(self.board._user_arrows[outro.fen()])

        self.board.set_position(inicial)
        self._arrastar(chess.D2, chess.D4)
        self._arrastar(chess.D5, chess.D5)   # destaque
        QTest.mouseClick(self.board, Qt.LeftButton, Qt.NoModifier,
                         self._centro(chess.H8))
        self.app.processEvents()

        self.assertEqual(self.board.user_arrows, [])
        self.assertEqual(self.board.user_highlights, set())
        # a outra posição não foi tocada
        self.assertEqual(self.board._user_arrows[outro.fen()], setas_outro)
        # e dá para desfazer
        self.assertTrue(self.board.desfazer())
        self.assertEqual(self.board.user_highlights, {chess.D5})

    def test_clique_na_barra_de_avaliacao_nao_apaga(self):
        self.board.set_position(chess.Board())
        self._arrastar(chess.E2, chess.E4)
        ox, oy, _s = self.board._geometry()
        fora = QPoint(int(ox - 10), int(oy + 40))
        QTest.mouseClick(self.board, Qt.LeftButton, Qt.NoModifier, fora)
        self.app.processEvents()
        self.assertEqual(self.board.user_arrows, [(chess.E2, chess.E4)])

    def test_cavalo_desenha_seta_em_l(self):
        self.board.set_position(chess.Board())
        ox, oy, s = self.board._geometry()
        pontos = self.board._arrow_points(
            chess.G1, chess.F3, ox, oy, s, chess.Board().piece_at(chess.G1)
        )
        self.assertEqual(len(pontos), 3)   # g1 -> g3 -> f3


@unittest.skipUnless(TEM_QT, "PySide6 não instalado")
class TestLayoutAnalise(unittest.TestCase):
    """A tela de análise precisa caber sem sobrepor o tabuleiro, o gráfico e
    a barra de informações (regressão do bug de 1366x768)."""

    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def _view(self):
        from ui.analysis_view import AnalysisView

        with tempfile.TemporaryDirectory() as tmp:
            store = config.ConfigStore(os.path.join(tmp, "config.json"))
            view = AnalysisView(store)
        ga = _analise(pgn_reader.parse_pgn(_pgn("game1.pgn")))
        view.sounds.enabled = False
        view.load(ga)
        return view, ga

    def _rect(self, view, widget):
        p = widget.mapTo(view, QPoint(0, 0))
        return (p.x(), p.y(), widget.width(), widget.height())

    def _checar(self, largura, altura):
        view, ga = self._view()
        view.resize(largura, altura)
        view.show()
        self.app.processEvents()
        try:
            bx, by, _bw, bh = self._rect(view, view.board)
            gx, gy, _gw, gh = self._rect(view, view.graph)
            nx, ny, _nw, nh = self._rect(view, view.btn_first)
            ix, iy, _iw, ih = self._rect(view, view.info)

            self.assertLessEqual(by + bh, gy, "o gráfico cobre o tabuleiro")
            self.assertLessEqual(gy + gh, ny, "os botões cobrem o gráfico")
            self.assertLessEqual(ny + nh, iy, "a barra de informações cobre os botões")
            self.assertLessEqual(iy + ih, altura, "a barra de informações sai da janela")

            # o texto de cada lance precisa caber na barra
            d = view.info_detail
            for i in range(-1, len(ga.moves)):
                view._go(i)
                self.app.processEvents()
                preciso = d.heightForWidth(d.width())
                self.assertGreaterEqual(
                    d.height() + 1, preciso,
                    f"texto cortado no lance {i} ({d.height()} < {preciso})",
                )
        finally:
            view.close()

    def test_cabe_em_1366x745(self):
        self._checar(1366, 745)

    def test_cabe_na_janela_minima(self):
        self._checar(1024, 680)


if __name__ == "__main__":
    unittest.main()
