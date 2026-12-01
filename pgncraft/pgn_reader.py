"""Leitura robusta de PGN (inclusive o formato do Chess.com com %clk/%timestamp)."""
import io
import logging
import re
from dataclasses import dataclass, field

import chess
import chess.pgn


@dataclass
class MoveInfo:
    numero: int
    cor: str  # "white" ou "black"
    san: str
    uci: str
    clock: str | None = None
    timestamp: int | None = None


@dataclass
class GameData:
    headers: dict
    white: str
    black: str
    result: str
    moves: list[MoveInfo] = field(default_factory=list)
    final_fen: str = ""
    pgn: str = ""

    @property
    def num_meios_lances(self) -> int:
        return len(self.moves)


logging.getLogger("chess.pgn").setLevel(logging.CRITICAL)


class PgnError(Exception):
    pass


_TIMESTAMP_RE = re.compile(r"%timestamp\s+(\d+)")


def _extract_timestamp(comment: str) -> int | None:
    m = _TIMESTAMP_RE.search(comment or "")
    if m:
        return int(m.group(1))
    return None


def _clean_movetext(movetext: str) -> str:
    """Remove números de lance isolados em linhas próprias (1.\n e4 -> 1. e4)."""
    # junta "número." no fim de linha com o próximo lance
    cleaned = re.sub(r"(\d+\.(?:\.\.)?)\s*\n\s*", r"\1 ", movetext)
    return cleaned


def _read_all(text: str) -> list:
    """Lê todas as partidas do texto (ignora blocos sem lances nem cabeçalhos)."""
    stream = io.StringIO(text)
    games = []
    while True:
        try:
            g = chess.pgn.read_game(stream)
        except Exception:  # noqa: BLE001
            break
        if g is None:
            break
        games.append(g)
    return games


def _to_game_data(game, pgn_text: str | None = None) -> GameData:
    """Converte um jogo do python-chess no GameData usado pelo app."""
    headers = dict(game.headers)
    white = headers.get("White", "?").strip() or "?"
    black = headers.get("Black", "?").strip() or "?"
    result = headers.get("Result", "*").strip() or "*"

    moves: list[MoveInfo] = []
    board = game.board()
    numero = 1
    for node in game.mainline():
        san = node.san()
        uci = node.uci()
        color = "white" if board.turn == chess.WHITE else "black"
        clock = node.clock()
        timestamp = _extract_timestamp(node.comment)
        moves.append(
            MoveInfo(
                numero=numero,
                cor=color,
                san=san,
                uci=uci,
                clock=clock,
                timestamp=timestamp,
            )
        )
        if color == "black":
            numero += 1
        board = node.board()

    return GameData(
        headers=headers,
        white=white,
        black=black,
        result=result,
        moves=moves,
        final_fen=board.fen(),
        pgn=pgn_text if pgn_text is not None else str(game),
    )


def parse_pgn(text: str) -> GameData:
    """Interpreta o texto PGN. Levanta PgnError se for inválido."""
    if not text or not text.strip():
        raise PgnError("O PGN está vazio. Cole o texto da partida ou abra um arquivo.")

    raw = text.strip()
    candidates = [raw]
    # tenta também a versão com números de lance quebrados em duas linhas
    parts = re.split(r"\n\s*\n", raw, maxsplit=1)
    if len(parts) == 2:
        candidates.append(parts[0] + "\n\n" + _clean_movetext(parts[1]))

    game = None
    erro_lance = None
    for candidate in candidates:
        games = [g for g in _read_all(candidate) if g.headers or g.next() is not None]
        if not games:
            continue
        if len(games) > 1:
            raise PgnError(
                f"Foram encontradas {len(games)} partidas no texto. "
                "Analise uma partida por vez."
            )
        g = games[0]
        if g.errors:
            erro_lance = str(g.errors[0])
            continue
        if g.next() is None:
            continue
        game = g
        break

    if game is None:
        if erro_lance:
            m = re.search(r"san: '([^']+)'", erro_lance)
            lance = f" ({m.group(1)})" if m else ""
            raise PgnError(
                f"PGN inválido: há um lance ilegal ou mal escrito{lance}. "
                "Confira o texto da partida."
            )
        raise PgnError(
            "PGN inválido: não encontrei nenhum lance. "
            "Verifique se o texto foi exportado pelo Chess.com."
        )

    return _to_game_data(game, raw)


def _descrever_partida_com_erro(game, erro: str) -> str:
    """Texto curto para o resumo do lote: 'Fulano vs Ciclano: lance ilegal (Nf9)'."""
    brancas = (game.headers.get("White") or "?").strip() or "?"
    pretas = (game.headers.get("Black") or "?").strip() or "?"
    m = re.search(r"san: '([^']+)'", erro)
    detalhe = f"lance ilegal ({m.group(1)})" if m else "lance ilegal"
    return f"{brancas} vs {pretas}: {detalhe}"


def _erro_de_leitura(erro_lance: str | None) -> PgnError:
    if erro_lance:
        m = re.search(r"san: '([^']+)'", erro_lance)
        lance = f" ({m.group(1)})" if m else ""
        return PgnError(
            f"PGN inválido: há um lance ilegal ou mal escrito{lance}. "
            "Confira o texto da partida."
        )
    return PgnError(
        "PGN inválido: não encontrei nenhum lance. "
        "Verifique se o texto foi exportado pelo Chess.com."
    )


def _ler_partidas(text: str) -> tuple[list[GameData], list[str], str | None]:
    """Lê as partidas válidas e descreve as descartadas (para avisar no lote)."""
    raw = text.strip()
    candidatos = [raw]
    partes = re.split(r"\n\s*\n", raw, maxsplit=1)
    if len(partes) == 2:
        candidatos.append(partes[0] + "\n\n" + _clean_movetext(partes[1]))

    melhor: list[GameData] = []
    descartes: list[str] = []
    erro_lance = None
    for candidato in candidatos:
        jogos = [g for g in _read_all(candidato) if g.headers or g.next() is not None]
        validos: list[GameData] = []
        problemas: list[str] = []
        for g in jogos:
            if g.errors:
                erro_lance = str(g.errors[0])
                problemas.append(_descrever_partida_com_erro(g, erro_lance))
                continue
            if g.next() is None:
                continue
            validos.append(_to_game_data(g))
        if len(validos) > len(melhor):
            melhor, descartes = validos, problemas
        if melhor:
            break
    return melhor, descartes, erro_lance


def parse_pgn_games(text: str) -> list[GameData]:
    """Interpreta uma ou mais partidas do mesmo texto.

    Diferente de parse_pgn (que exige exatamente uma), aceita arquivos com
    várias partidas e devolve só as válidas. Levanta PgnError se nenhuma
    puder ser lida.
    """
    if not text or not text.strip():
        raise PgnError("O PGN está vazio. Cole o texto da partida ou abra um arquivo.")
    validos, _descartes, erro_lance = _ler_partidas(text)
    if not validos:
        raise _erro_de_leitura(erro_lance)
    return validos


def parse_pgn_games_com_erros(text: str) -> tuple[list[GameData], list[str]]:
    """Como parse_pgn_games, mas também devolve a descrição das descartadas."""
    if not text or not text.strip():
        raise PgnError("O PGN está vazio. Cole o texto da partida ou abra um arquivo.")
    validos, descartes, erro_lance = _ler_partidas(text)
    if not validos:
        raise _erro_de_leitura(erro_lance)
    return validos, descartes


def game_signature(gd: GameData) -> str:
    """Assinatura estável para deduplicação (ignora comentários de tempo)."""
    import hashlib

    parts = [
        gd.white,
        gd.black,
        gd.headers.get("Date", ""),
        gd.result,
    ] + [m.san for m in gd.moves]
    blob = "|".join(parts).encode("utf-8")
    return hashlib.sha256(blob).hexdigest()
