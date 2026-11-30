"""Análise de uma partida: avaliação, classificação das jogadas e precisão."""
from dataclasses import dataclass, field
from typing import Callable

import chess

from . import config, engine, pgn_reader


@dataclass
class MoveAnalysis:
    numero: int
    cor: str
    san: str
    uci: str
    fen_antes: str
    clock: str | None = None
    timestamp: int | None = None
    categoria: str = "bom"
    perda: float = 0.0
    precisao: float = 100.0
    eval_antes: int = 0          # centipawns, ponto de vista de quem jogou
    eval_depois: int = 0         # centipawns, ponto de vista de quem jogou
    melhor_uci: str | None = None
    melhor_san: str | None = None
    segundo_cp: int = 0          # centipawns da 2ª linha, ponto de vista de quem jogou
    e_mate: bool = False
    e_forcado: bool = False
    e_recaptura: bool = False
    nota: str = ""               # anotação do usuário para este lance

    @property
    def jogou_o_melhor(self) -> bool:
        return self.melhor_uci is not None and self.melhor_uci == self.uci


@dataclass
class GameAnalysis:
    game: pgn_reader.GameData
    moves: list[MoveAnalysis] = field(default_factory=list)
    precisao_brancas: float = 0.0
    precisao_pretas: float = 0.0

    @property
    def contagem(self) -> dict[str, dict[str, int]]:
        """Contagem de categorias por cor."""
        out = {c: {"white": 0, "black": 0} for c in config.CATEGORY_ORDER}
        for m in self.moves:
            out[m.categoria][m.cor] += 1
        return out


class AnalysisCancelled(Exception):
    """Levantada quando o usuário cancela a análise."""


def _material(board: chess.Board, color: chess.Color) -> int:
    total = 0
    for _sq, piece in board.piece_map().items():
        if piece.color == color:
            total += config.PIECE_VALUES.get(piece.piece_type, 0)
    return total


def _classificar(
    *, e_mate, e_forcado, e_recaptura, jogou_o_melhor,
    perda, eval_depois, eval_antes, chance_antes, segundo_cp,
    saldo_entregue,
) -> str:
    # saldo_entregue = quanto de material (em peões) quem jogou perde, em
    # relação ao adversário, na linha principal (lance + melhor resposta).
    sacrificio = saldo_entregue >= config.BRILHANTE_MIN_SACRIFICIO - 1e-9

    # 1. Brilhante
    if (
        sacrificio
        and perda <= config.BRILHANTE_MAX_PERDA
        and eval_depois >= -100
        and chance_antes < config.BRILHANTE_CHANCE_JA_GANHA
    ):
        return "brilhante"

    # 2. Excelente
    if (
        jogou_o_melhor
        and not e_forcado
        and not e_recaptura
        and (config.win_chance(eval_antes) - config.win_chance(segundo_cp))
        >= config.EXCELENTE_MARGEM_PONTOS
    ):
        return "excelente"

    # 3. Melhor
    if jogou_o_melhor or e_mate:
        return "melhor"

    # 4. Bom / 5. Erro / 6. Colapso
    if perda < config.BOM_LIMITE:
        return "bom"
    if perda < config.CAPIVARADA_LIMITE:
        return "erro"
    return "capivarada"


def analyze_game(
    gd: pgn_reader.GameData,
    eng: engine.Engine,
    progress_cb: Callable[[int, int], None] | None = None,
    should_cancel: Callable[[], bool] | None = None,
) -> GameAnalysis:
    board = chess.Board()
    result = GameAnalysis(game=gd)
    prev_captura_sq: int | None = None

    total = len(gd.moves)
    for idx, mv in enumerate(gd.moves):
        if should_cancel and should_cancel():
            raise AnalysisCancelled()
        mover = chess.WHITE if mv.cor == "white" else chess.BLACK
        fen_antes = board.fen()
        move = chess.Move.from_uci(mv.uci)

        legais = list(board.legal_moves)
        e_forcado = len(legais) == 1
        e_captura = board.is_capture(move)
        e_recaptura = e_captura and (prev_captura_sq is not None and move.to_square == prev_captura_sq)

        saldo_antes = _material(board, mover) - _material(board, not mover)

        # avaliação da posição antes do lance (MultiPV 2)
        linhas = eng.analyze_position(board, multipv=2)
        linha1 = linhas[0] if linhas else None
        linha2 = linhas[1] if len(linhas) > 1 else linha1

        if linha1 and linha1["pv"]:
            melhor_uci = linha1["pv"][0].uci()
            melhor_san = board.san(linha1["pv"][0])
        else:
            melhor_uci = None
            melhor_san = None

        def de_brancas_para_jogador(cp: int) -> int:
            return cp if mover == chess.WHITE else -cp

        eval_antes = de_brancas_para_jogador(linha1["cp_brancas"]) if linha1 else 0
        segundo_cp = de_brancas_para_jogador(linha2["cp_brancas"]) if linha2 else eval_antes

        # avaliação do lance jogado, medida na MESMA posição (antes do lance),
        # para reduzir o ruído entre buscas independentes
        if melhor_uci is not None and mv.uci == melhor_uci:
            played_cp_brancas = linha1["cp_brancas"]
            played_pv = linha1["pv"]
        elif linha2 and linha2["pv"] and linha2["pv"][0].uci() == mv.uci:
            played_cp_brancas = linha2["cp_brancas"]
            played_pv = linha2["pv"]
        else:
            res = eng.analyze_position(board, multipv=1, root_moves=[move])
            played_cp_brancas = res[0]["cp_brancas"] if res else (
                linha1["cp_brancas"] if linha1 else 0
            )
            played_pv = res[0]["pv"] if res else []
        eval_depois = de_brancas_para_jogador(played_cp_brancas)

        # aplica o lance jogado (posição seguinte + detecção de mate)
        # saldo de material após o lance e a melhor resposta (linha principal)
        linha = board.copy()
        linha.push(move)
        e_mate = linha.is_checkmate()
        if len(played_pv) > 1 and played_pv[0] == move and played_pv[1] in linha.legal_moves:
            linha.push(played_pv[1])
        saldo_entregue = saldo_antes - (
            _material(linha, mover) - _material(linha, not mover)
        )
        board.push(move)

        chance_antes = config.win_chance(eval_antes)
        chance_depois = config.win_chance(eval_depois)
        perda = max(0.0, chance_antes - chance_depois)

        jogou_o_melhor = melhor_uci is not None and melhor_uci == mv.uci

        categoria = _classificar(
            e_mate=e_mate,
            e_forcado=e_forcado,
            e_recaptura=e_recaptura,
            jogou_o_melhor=jogou_o_melhor,
            perda=perda,
            eval_depois=eval_depois,
            eval_antes=eval_antes,
            chance_antes=chance_antes,
            segundo_cp=segundo_cp,
            saldo_entregue=saldo_entregue,
        )

        precisao = config.accuracy_from_loss(perda)

        result.moves.append(
            MoveAnalysis(
                numero=mv.numero,
                cor=mv.cor,
                san=mv.san,
                uci=mv.uci,
                fen_antes=fen_antes,
                clock=mv.clock,
                timestamp=mv.timestamp,
                categoria=categoria,
                perda=perda,
                precisao=precisao,
                eval_antes=eval_antes,
                eval_depois=eval_depois,
                melhor_uci=melhor_uci,
                melhor_san=melhor_san,
                segundo_cp=segundo_cp,
                e_mate=e_mate,
                e_forcado=e_forcado,
                e_recaptura=e_recaptura,
            )
        )

        prev_captura_sq = move.to_square if e_captura else None

        if progress_cb:
            progress_cb(idx + 1, total)

    # precisões médias por lado
    brancas = [m.precisao for m in result.moves if m.cor == "white"]
    pretas = [m.precisao for m in result.moves if m.cor == "black"]
    result.precisao_brancas = sum(brancas) / len(brancas) if brancas else 0.0
    result.precisao_pretas = sum(pretas) / len(pretas) if pretas else 0.0

    return result
