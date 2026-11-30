"""Banco de dados SQLite para armazenar partidas e análises."""
import sqlite3
from datetime import datetime

from . import analyzer, config, pgn_reader

# Versão da estrutura do banco. Ao mudar colunas/tabelas, suba o número em
# Database._migrate(): o banco do usuário é atualizado no lugar, sem perder
# o histórico.

_SCHEMA = """
CREATE TABLE IF NOT EXISTS games (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    signature TEXT UNIQUE NOT NULL,
    pgn TEXT NOT NULL,
    white TEXT,
    black TEXT,
    white_elo INTEGER,
    black_elo INTEGER,
    date TEXT,
    result TEXT,
    termination TEXT,
    eco TEXT,
    time_control TEXT,
    round TEXT,
    event TEXT,
    site TEXT,
    final_fen TEXT,
    precisao_brancas REAL,
    precisao_pretas REAL,
    analysis_depth INTEGER,
    engine_name TEXT,
    created_at TEXT
);

CREATE TABLE IF NOT EXISTS moves (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    game_id INTEGER NOT NULL REFERENCES games(id) ON DELETE CASCADE,
    numero INTEGER,
    cor TEXT,
    san TEXT,
    uci TEXT,
    fen_antes TEXT,
    clock TEXT,
    timestamp INTEGER,
    categoria TEXT,
    perda REAL,
    precisao REAL,
    eval_antes INTEGER,
    eval_depois INTEGER,
    melhor_uci TEXT,
    melhor_san TEXT,
    segundo_cp INTEGER,
    e_mate INTEGER,
    e_forcado INTEGER,
    e_recaptura INTEGER,
    nota TEXT
);

CREATE INDEX IF NOT EXISTS idx_moves_game ON moves(game_id, id);
"""

_MOVE_INSERT = """
    INSERT INTO moves (
        game_id, numero, cor, san, uci, fen_antes, clock, timestamp,
        categoria, perda, precisao, eval_antes, eval_depois,
        melhor_uci, melhor_san, segundo_cp, e_mate, e_forcado, e_recaptura, nota
    ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
"""


class Database:
    def __init__(self, path: str | None = None):
        self.path = path or config.get_db_path()
        # timeout: se outra instância estiver gravando, espera em vez de falhar
        self.conn = sqlite3.connect(self.path, timeout=10)
        self.conn.row_factory = sqlite3.Row
        # sem isso o ON DELETE CASCADE da tabela moves nunca era aplicado
        self.conn.execute("PRAGMA foreign_keys = ON")
        # WAL deixa leitura e escrita conviverem sem "database is locked"
        self.conn.execute("PRAGMA journal_mode = WAL")
        self.conn.execute("PRAGMA synchronous = NORMAL")
        self.conn.executescript(_SCHEMA)
        self._migrate()
        self.conn.commit()

    def _migrate(self) -> None:
        version = self.conn.execute("PRAGMA user_version").fetchone()[0]

        if version < 1:
            # Bancos da 1.0.1: o FK nunca esteve ligado, então pode haver lances
            # apontando para partidas já excluídas.
            self.conn.execute(
                "DELETE FROM moves WHERE game_id NOT IN (SELECT id FROM games)"
            )
            self.conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_moves_game ON moves(game_id, id)"
            )
            self.conn.execute("PRAGMA user_version = 1")
            version = 1

        if version < 2:
            colunas = {r["name"] for r in self.conn.execute("PRAGMA table_info(games)")}
            if "analysis_depth" not in colunas:
                self.conn.execute("ALTER TABLE games ADD COLUMN analysis_depth INTEGER")
            if "engine_name" not in colunas:
                self.conn.execute("ALTER TABLE games ADD COLUMN engine_name TEXT")
            self.conn.execute("PRAGMA user_version = 2")
            version = 2

        if version < 3:
            # anotações do usuário por lance
            colunas = {r["name"] for r in self.conn.execute("PRAGMA table_info(moves)")}
            if "nota" not in colunas:
                self.conn.execute("ALTER TABLE moves ADD COLUMN nota TEXT")
            self.conn.execute("PRAGMA user_version = 3")

        self.conn.commit()

    def close(self) -> None:
        self.conn.close()

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()

    # ------------------------------------------------------------------ jogos

    def find_game(self, signature: str) -> sqlite3.Row | None:
        return self.conn.execute(
            "SELECT * FROM games WHERE signature = ?", (signature,)
        ).fetchone()

    def find_by_signature(self, signature: str) -> int | None:
        row = self.conn.execute(
            "SELECT id FROM games WHERE signature = ?", (signature,)
        ).fetchone()
        return row["id"] if row else None

    def save_game(
        self,
        gd: pgn_reader.GameData,
        ga: analyzer.GameAnalysis,
        depth: int | None = None,
        engine_name: str | None = None,
        replace: bool = False,
    ) -> int:
        """Grava a partida. Com replace=True, sobrescreve a análise existente."""
        signature = pgn_reader.game_signature(gd)
        existing = self.find_by_signature(signature)
        if existing is not None and not replace:
            return existing

        h = gd.headers
        valores = (
            gd.pgn,
            gd.white,
            gd.black,
            _int_or_none(h.get("WhiteElo")),
            _int_or_none(h.get("BlackElo")),
            h.get("Date"),
            gd.result,
            h.get("Termination"),
            h.get("ECO"),
            h.get("TimeControl"),
            h.get("Round"),
            h.get("Event"),
            h.get("Site"),
            gd.final_fen,
            ga.precisao_brancas,
            ga.precisao_pretas,
            int(depth) if depth else None,
            engine_name,
            datetime.now().isoformat(timespec="seconds"),
        )

        with self.conn:  # transação: ou grava tudo, ou nada
            notas = {}
            if existing is not None:
                # reanalisar não pode apagar as anotações do usuário
                for r in self.conn.execute(
                    "SELECT numero, cor, nota FROM moves WHERE game_id = ?", (existing,)
                ):
                    if r["nota"]:
                        notas[(r["numero"], r["cor"])] = r["nota"]
                self.conn.execute("DELETE FROM moves WHERE game_id = ?", (existing,))
                self.conn.execute(
                    """
                    UPDATE games SET
                        pgn = ?, white = ?, black = ?, white_elo = ?, black_elo = ?,
                        date = ?, result = ?, termination = ?, eco = ?,
                        time_control = ?, round = ?, event = ?, site = ?,
                        final_fen = ?, precisao_brancas = ?, precisao_pretas = ?,
                        analysis_depth = ?, engine_name = ?, created_at = ?
                    WHERE id = ?
                    """,
                    (*valores, existing),
                )
                game_id = existing
            else:
                cur = self.conn.execute(
                    """
                    INSERT INTO games (
                        signature, pgn, white, black, white_elo, black_elo,
                        date, result, termination, eco, time_control, round,
                        event, site, final_fen, precisao_brancas, precisao_pretas,
                        analysis_depth, engine_name, created_at
                    ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
                    """,
                    (signature, *valores),
                )
                game_id = cur.lastrowid

            self.conn.executemany(
                _MOVE_INSERT,
                [
                    (
                        game_id,
                        m.numero,
                        m.cor,
                        m.san,
                        m.uci,
                        m.fen_antes,
                        m.clock,
                        m.timestamp,
                        m.categoria,
                        m.perda,
                        m.precisao,
                        m.eval_antes,
                        m.eval_depois,
                        m.melhor_uci,
                        m.melhor_san,
                        m.segundo_cp,
                        int(m.e_mate),
                        int(m.e_forcado),
                        int(m.e_recaptura),
                        m.nota or notas.get((m.numero, m.cor), ""),
                    )
                    for m in ga.moves
                ],
            )
        return game_id

    def list_games(self) -> list[sqlite3.Row]:
        # Sem o PGN: a lista do histórico não precisa do texto completo
        return self.conn.execute(
            """
            SELECT id, white, black, white_elo, black_elo, date, result, eco,
                   precisao_brancas, precisao_pretas, analysis_depth, engine_name,
                   created_at
            FROM games
            ORDER BY created_at DESC, id DESC
            """
        ).fetchall()

    def get_game(self, game_id: int) -> sqlite3.Row | None:
        return self.conn.execute(
            "SELECT * FROM games WHERE id = ?", (game_id,)
        ).fetchone()

    def get_moves(self, game_id: int) -> list[sqlite3.Row]:
        return self.conn.execute(
            "SELECT * FROM moves WHERE game_id = ? ORDER BY id", (game_id,)
        ).fetchall()

    def set_move_note(self, game_id: int, numero: int, cor: str, nota: str) -> None:
        """Grava a anotação do usuário em um lance (chave: partida+número+cor)."""
        with self.conn:
            self.conn.execute(
                "UPDATE moves SET nota = ? WHERE game_id = ? AND numero = ? AND cor = ?",
                (nota or "", game_id, numero, cor),
            )

    def delete_game(self, game_id: int) -> None:
        with self.conn:
            self.conn.execute("DELETE FROM games WHERE id = ?", (game_id,))

    def load_analysis(self, game_id: int) -> analyzer.GameAnalysis:
        game = self.get_game(game_id)
        if game is None:
            raise ValueError(f"Partida {game_id} não encontrada.")
        gd = pgn_reader.parse_pgn(game["pgn"])
        moves = []
        for r in self.get_moves(game_id):
            moves.append(
                analyzer.MoveAnalysis(
                    numero=r["numero"],
                    cor=r["cor"],
                    san=r["san"],
                    uci=r["uci"],
                    fen_antes=r["fen_antes"],
                    clock=r["clock"],
                    timestamp=r["timestamp"],
                    categoria=r["categoria"],
                    perda=r["perda"],
                    precisao=r["precisao"],
                    eval_antes=r["eval_antes"],
                    eval_depois=r["eval_depois"],
                    melhor_uci=r["melhor_uci"],
                    melhor_san=r["melhor_san"],
                    segundo_cp=r["segundo_cp"],
                    e_mate=bool(r["e_mate"]),
                    e_forcado=bool(r["e_forcado"]),
                    e_recaptura=bool(r["e_recaptura"]),
                    nota=r["nota"] or "",
                )
            )
        ga = analyzer.GameAnalysis(game=gd, moves=moves)
        ga.precisao_brancas = game["precisao_brancas"]
        ga.precisao_pretas = game["precisao_pretas"]
        return ga


def _int_or_none(value) -> int | None:
    if value is None:
        return None
    s = str(value).strip()
    if s in ("", "?", "-"):
        return None
    try:
        return int(s)
    except ValueError:
        return None
