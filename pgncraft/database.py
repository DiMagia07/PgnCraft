"""Banco de dados SQLite para armazenar partidas e análises."""
import json
import sqlite3
from datetime import datetime

from . import analyzer, config, pgn_reader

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
    e_recaptura INTEGER
);
"""


class Database:
    def __init__(self, path: str | None = None):
        self.path = path or config.get_db_path()
        self.conn = sqlite3.connect(self.path)
        self.conn.row_factory = sqlite3.Row
        self.conn.executescript(_SCHEMA)
        self.conn.commit()

    def close(self) -> None:
        self.conn.close()

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()

    # ------------------------------------------------------------------ jogos

    def find_by_signature(self, signature: str) -> int | None:
        row = self.conn.execute(
            "SELECT id FROM games WHERE signature = ?", (signature,)
        ).fetchone()
        return row["id"] if row else None

    def save_game(self, gd: pgn_reader.GameData, ga: analyzer.GameAnalysis) -> int:
        signature = pgn_reader.game_signature(gd)
        existing = self.find_by_signature(signature)
        if existing is not None:
            return existing

        h = gd.headers
        cur = self.conn.execute(
            """
            INSERT INTO games (
                signature, pgn, white, black, white_elo, black_elo, date,
                result, termination, eco, time_control, round, event, site,
                final_fen, precisao_brancas, precisao_pretas, created_at
            ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
            """,
            (
                signature,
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
                datetime.now().isoformat(timespec="seconds"),
            ),
        )
        game_id = cur.lastrowid

        for m in ga.moves:
            self.conn.execute(
                """
                INSERT INTO moves (
                    game_id, numero, cor, san, uci, fen_antes, clock, timestamp,
                    categoria, perda, precisao, eval_antes, eval_depois,
                    melhor_uci, melhor_san, segundo_cp, e_mate, e_forcado, e_recaptura
                ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
                """,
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
                ),
            )
        self.conn.commit()
        return game_id

    def list_games(self) -> list[sqlite3.Row]:
        return self.conn.execute(
            "SELECT * FROM games ORDER BY created_at DESC, id DESC"
        ).fetchall()

    def get_game(self, game_id: int) -> sqlite3.Row | None:
        return self.conn.execute(
            "SELECT * FROM games WHERE id = ?", (game_id,)
        ).fetchone()

    def get_moves(self, game_id: int) -> list[sqlite3.Row]:
        return self.conn.execute(
            "SELECT * FROM moves WHERE game_id = ? ORDER BY id", (game_id,)
        ).fetchall()

    def delete_game(self, game_id: int) -> None:
        self.conn.execute("DELETE FROM games WHERE id = ?", (game_id,))
        self.conn.commit()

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
