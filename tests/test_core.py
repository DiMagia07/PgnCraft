"""Testes do núcleo do PgnCraft.

Rodar na raiz do projeto:

    python -m unittest discover -s tests -v

Não precisa de pytest nem de Stockfish: a parte de classificação e a
persistência são verificadas com dados montados em memória.
"""
import os
import sqlite3
import tempfile
import unittest

import chess

from pgncraft import analyzer, config, database, pgn_reader, updates

try:
    from ui import sounds
except ImportError:  # PySide6 não instalado
    sounds = None

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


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
        )
        for i, mv in enumerate(gd.moves)
    ]
    ga = analyzer.GameAnalysis(game=gd, moves=moves)
    ga.precisao_brancas = 81.5
    ga.precisao_pretas = 73.2
    return ga


class TestPgnReader(unittest.TestCase):
    def test_partida_do_chesscom(self):
        gd = pgn_reader.parse_pgn(_pgn("game3.pgn"))
        self.assertEqual(gd.moves[0].uci, "d2d4")
        self.assertEqual(gd.moves[0].clock, 297.0)
        self.assertEqual(gd.moves[0].timestamp, 30)
        self.assertEqual(gd.result, "0-1")
        self.assertTrue(gd.final_fen)

    def test_rejeita_multiplas_partidas(self):
        with self.assertRaises(pgn_reader.PgnError):
            pgn_reader.parse_pgn(_pgn("game3.pgn") + "\n\n" + _pgn("game1.pgn"))

    def test_rejeita_texto_vazio(self):
        with self.assertRaises(pgn_reader.PgnError):
            pgn_reader.parse_pgn("   \n  ")

    def test_le_varias_partidas_de_uma_vez(self):
        texto = _pgn("game3.pgn") + "\n\n" + _pgn("game1.pgn")
        with self.assertRaises(pgn_reader.PgnError):
            pgn_reader.parse_pgn(texto)          # uma por vez continua exigido
        gds = pgn_reader.parse_pgn_games(texto)
        self.assertEqual(len(gds), 2)
        self.assertTrue(all(g.moves for g in gds))
        self.assertNotEqual(gds[0].white, gds[1].white)

    def test_avisa_quais_partidas_do_lote_falharam(self):
        ruim = (
            '[Event "Teste"]\n[White "Ana"]\n[Black "Bia"]\n[Result "*"]\n\n'
            "1. e4 e5 2. Bh6 Nc6 *\n"
        )
        gds, erros = pgn_reader.parse_pgn_games_com_erros(_pgn("game1.pgn") + "\n\n" + ruim)
        self.assertEqual(len(gds), 1)
        self.assertEqual(len(erros), 1)
        self.assertIn("Ana vs Bia", erros[0])
        self.assertIn("Bh6", erros[0])

    def test_assinatura_ignora_relogio(self):
        original = pgn_reader.parse_pgn(_pgn("game3.pgn"))
        outro = pgn_reader.parse_pgn(
            _pgn("game3.pgn").replace("[%clk 0:04:57]", "[%clk 0:01:00]")
        )
        self.assertEqual(
            pgn_reader.game_signature(original),
            pgn_reader.game_signature(outro),
        )


class TestScoring(unittest.TestCase):
    def test_win_chance(self):
        self.assertAlmostEqual(config.win_chance(0), 50.0)
        self.assertGreater(config.win_chance(600), config.win_chance(100))

    def test_accuracy(self):
        self.assertAlmostEqual(config.accuracy_from_loss(0), 100.0, places=2)
        self.assertLess(config.accuracy_from_loss(50), 30)

    def test_rotulo_de_mate_usa_lances(self):
        # score(mate_score=...) devolve mate_score - n, com n em LANCES
        for n in (1, 2, 3, 7):
            cp = chess.engine.Mate(n).score(mate_score=config.MATE_SCORE)
            self.assertEqual(cp, config.MATE_SCORE - n)
            self.assertEqual(max(1, config.MATE_SCORE - abs(cp)), n)


class TestClassificacao(unittest.TestCase):
    def _classificar(self, **kw):
        base = dict(
            e_mate=False, e_forcado=False, e_recaptura=False, jogou_o_melhor=False,
            perda=0.0, eval_depois=0, eval_antes=0, chance_antes=50.0,
            segundo_cp=0, saldo_entregue=0.0,
        )
        base.update(kw)
        return analyzer._classificar(**base)

    def test_faixas_de_perda(self):
        self.assertEqual(self._classificar(perda=5), "bom")
        self.assertEqual(self._classificar(perda=15), "erro")
        self.assertEqual(self._classificar(perda=25), "capivarada")

    def test_melhor_lance(self):
        self.assertEqual(self._classificar(jogou_o_melhor=True), "melhor")

    def test_brilhante_exige_sacrificio_e_nao_estar_ganho(self):
        self.assertEqual(
            self._classificar(saldo_entregue=3.0, perda=0.5, chance_antes=50),
            "brilhante",
        )
        self.assertNotEqual(
            self._classificar(saldo_entregue=3.0, perda=0.5, chance_antes=97),
            "brilhante",
        )

    def test_excelente_ignora_lance_forcado(self):
        kwargs = dict(jogou_o_melhor=True, eval_antes=50, segundo_cp=-100)
        self.assertEqual(self._classificar(**kwargs), "excelente")
        self.assertEqual(self._classificar(e_forcado=True, **kwargs), "melhor")


class TestBanco(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.caminho = os.path.join(self._tmp.name, "pgncraft.db")
        self.gd = pgn_reader.parse_pgn(_pgn("game3.pgn"))

    def test_salva_lista_e_reanalisa(self):
        db = database.Database(self.caminho)
        self.addCleanup(db.close)
        self.assertEqual(db.conn.execute("PRAGMA foreign_keys").fetchone()[0], 1)

        ga = _analise(self.gd)
        gid = db.save_game(self.gd, ga, depth=14, engine_name="Stockfish 17")
        self.assertEqual(len(db.get_moves(gid)), len(self.gd.moves))

        linha = db.list_games()[0]
        self.assertEqual(linha["analysis_depth"], 14)
        self.assertNotIn("pgn", linha.keys())  # histórico não carrega o PGN

        # reanalisar substitui a análise, sem duplicar a partida
        ga.precisao_brancas = 90.0
        gid2 = db.save_game(self.gd, ga, depth=20, engine_name="Stockfish 17", replace=True)
        self.assertEqual(gid2, gid)
        self.assertEqual(len(db.list_games()), 1)
        self.assertEqual(db.find_game(pgn_reader.game_signature(self.gd))["analysis_depth"], 20)
        self.assertEqual(len(db.get_moves(gid)), len(self.gd.moves))

        db.delete_game(gid)
        self.assertEqual(db.conn.execute("SELECT COUNT(*) FROM moves").fetchone()[0], 0)

    def test_anotacao_do_lance_sobrevive_a_reanalise(self):
        db = database.Database(self.caminho)
        self.addCleanup(db.close)
        ga = _analise(self.gd)
        gid = db.save_game(self.gd, ga, depth=14, engine_name="Stockfish 17")

        primeiro = ga.moves[0]
        db.set_move_note(gid, primeiro.numero, primeiro.cor, "saída sólida")
        self.assertEqual(db.load_analysis(gid).moves[0].nota, "saída sólida")

        # reanalisar troca os lances, mas a anotação do usuário fica
        db.save_game(self.gd, ga, depth=20, replace=True)
        self.assertEqual(db.load_analysis(gid).moves[0].nota, "saída sólida")

    def test_migra_banco_da_versao_antiga(self):
        c = sqlite3.connect(self.caminho)
        c.executescript(
            """
            CREATE TABLE games (id INTEGER PRIMARY KEY AUTOINCREMENT,
              signature TEXT UNIQUE NOT NULL, pgn TEXT NOT NULL, white TEXT, black TEXT,
              white_elo INTEGER, black_elo INTEGER, date TEXT, result TEXT,
              termination TEXT, eco TEXT, time_control TEXT, round TEXT, event TEXT,
              site TEXT, final_fen TEXT, precisao_brancas REAL, precisao_pretas REAL,
              created_at TEXT);
            CREATE TABLE moves (id INTEGER PRIMARY KEY AUTOINCREMENT,
              game_id INTEGER NOT NULL REFERENCES games(id) ON DELETE CASCADE,
              numero INTEGER, cor TEXT, san TEXT, uci TEXT, fen_antes TEXT, clock TEXT,
              timestamp INTEGER, categoria TEXT, perda REAL, precisao REAL,
              eval_antes INTEGER, eval_depois INTEGER, melhor_uci TEXT, melhor_san TEXT,
              segundo_cp INTEGER, e_mate INTEGER, e_forcado INTEGER, e_recaptura INTEGER);
            INSERT INTO games (signature, pgn) VALUES ('x', 'y');
            INSERT INTO moves (game_id) VALUES (999);
            """
        )
        c.commit()
        c.close()

        db = database.Database(self.caminho)
        self.addCleanup(db.close)
        colunas = {r["name"] for r in db.conn.execute("PRAGMA table_info(games)")}
        self.assertIn("analysis_depth", colunas)
        self.assertIn("engine_name", colunas)
        self.assertEqual(db.conn.execute("PRAGMA user_version").fetchone()[0], 3)
        # o lance órfão (partida 999) é removido na migração
        self.assertEqual(db.conn.execute("SELECT COUNT(*) FROM moves").fetchone()[0], 0)


class TestAtualizacoes(unittest.TestCase):
    def test_versao_aceita_prefixo_e_sufixo(self):
        self.assertEqual(updates.parse_version("v1.2.0"), (1, 2, 0))
        self.assertEqual(updates.parse_version("1.2"), (1, 2))
        self.assertEqual(updates.parse_version("v1.2.0-beta"), (1, 2, 0))

    def test_compara_versoes(self):
        self.assertTrue(updates.is_newer("v1.2.0", "1.1.0"))
        self.assertTrue(updates.is_newer("v1.1.1", "1.1.0"))
        self.assertFalse(updates.is_newer("v1.1.0", "1.1.0"))
        self.assertFalse(updates.is_newer("v1.0.9", "1.1.0"))
        self.assertFalse(updates.is_newer("", "1.1.0"))


@unittest.skipIf(sounds is None, "PySide6 não instalado")
class TestSons(unittest.TestCase):
    def test_classifica_lance(self):
        board = chess.Board()
        mv = chess.Move.from_uci("e2e4")
        depois = board.copy()
        depois.push(mv)
        self.assertEqual(sounds.classify(board, mv, depois), "move")

    def test_classifica_captura(self):
        board = chess.Board("rnbqkbnr/ppp1pppp/8/3p4/4P3/8/PPPP1PPP/RNBQKBNR w - - 0 2")
        mv = chess.Move.from_uci("e4d5")
        depois = board.copy()
        depois.push(mv)
        self.assertEqual(sounds.classify(board, mv, depois), "capture")

    def test_classifica_mate(self):
        board = chess.Board("rnb1kbnr/pppp1ppp/8/4p3/6Pq/5P2/PPPPP2P/RNBQKBNR w - - 1 3")
        self.assertTrue(board.is_checkmate())
        # o lance que deu mate: Qh4# a partir da posição anterior
        antes = chess.Board("rnb1kbnr/pppp1ppp/8/4p3/6P1/5P2/PPPPP2P/RNBQKBNR b - - 0 2")
        mv = chess.Move.from_uci("d8h4")
        self.assertEqual(sounds.classify(antes, mv, board), "checkmate")


class TestMotor(unittest.TestCase):
    def test_motor_nao_abre_console(self):
        """No Windows o Stockfish deve rodar sem janela de console."""
        import subprocess

        from pgncraft import engine

        kwargs = engine._sem_console()
        if os.name == "nt":
            self.assertEqual(kwargs["creationflags"], subprocess.CREATE_NO_WINDOW)
        else:
            self.assertEqual(kwargs, {})


if __name__ == "__main__":
    unittest.main()
