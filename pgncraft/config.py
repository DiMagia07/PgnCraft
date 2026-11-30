"""Configurações, constantes e caminhos do PgnCraft."""
import json
import os
import shutil
import math
import sys

import chess

APP_NAME = "PgnCraft"
LEGACY_APP_NAME = "ChessCraft"


def _base_dir() -> str:
    """Diretório base dos arquivos empacotados (funciona com PyInstaller)."""
    if getattr(sys, "frozen", False):
        return getattr(sys, "_MEIPASS", os.path.dirname(sys.executable))
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


PROJECT_DIR = _base_dir()


def get_data_dir() -> str:
    """Diretório de dados do usuário (banco e configuração)."""
    base = os.environ.get("APPDATA") or os.path.expanduser("~")
    d = os.path.join(base, APP_NAME)
    if not os.path.isdir(d):
        legacy = os.path.join(base, LEGACY_APP_NAME)
        if os.path.isdir(legacy):  # migra dados da versão antiga (ChessCraft)
            try:
                shutil.copytree(legacy, d)
            except OSError:
                pass
    os.makedirs(d, exist_ok=True)
    return d


def get_db_path() -> str:
    d = get_data_dir()
    new = os.path.join(d, "pgncraft.db")
    old = os.path.join(d, "chesscraft.db")
    if not os.path.exists(new) and os.path.exists(old):
        try:
            os.replace(old, new)
        except OSError:
            return old
    return new


def get_config_path() -> str:
    return os.path.join(get_data_dir(), "config.json")


def find_stockfish() -> str | None:
    """Localiza o Stockfish: variável STOCKFISH_PATH, pasta engine/, raiz, pasta do .exe ou PATH."""
    candidates = []
    env = os.environ.get("STOCKFISH_PATH")
    if env:
        candidates.append(env)
    roots = [PROJECT_DIR]
    if getattr(sys, "frozen", False):
        roots.append(os.path.dirname(sys.executable))
    for r in roots:
        candidates += [
            os.path.join(r, "engine", "stockfish.exe"),
            os.path.join(r, "stockfish.exe"),
            os.path.join(r, "stockfish", "stockfish.exe"),
        ]
    for c in candidates:
        if c and os.path.isfile(c):
            return c
    for p in os.environ.get("PATH", "").split(os.pathsep):
        cand = os.path.join(p, "stockfish.exe")
        if os.path.isfile(cand):
            return cand
    return None


# ---------------------------------------------------------------- categorias

CATEGORY_ORDER = ["brilhante", "excelente", "melhor", "bom", "erro", "capivarada"]

CATEGORIES = {
    "brilhante": {"nome": "Brilhante", "selo": "!!", "cor": "#1dd3b0"},
    "excelente": {"nome": "Excelente", "selo": "!", "cor": "#4a9eff"},
    "melhor": {"nome": "Melhor", "selo": "\u2605", "cor": "#3fae5a"},
    "bom": {"nome": "Bom", "selo": "\u2713", "cor": "#8bc34a"},
    "erro": {"nome": "Erro", "selo": "?", "cor": "#ff9800"},
    "capivarada": {"nome": "Capivarada", "selo": "??", "cor": "#f44336"},
}


def category_color(key: str) -> str:
    return CATEGORIES[key]["cor"]


def category_selo(key: str) -> str:
    return CATEGORIES[key]["selo"]


# ------------------------------------------------------------------- análises

# valores de peça para detecção de sacrifício
PIECE_VALUES = {
    chess.PAWN: 1,
    chess.KNIGHT: 3,
    chess.BISHOP: 3,
    chess.ROOK: 5,
    chess.QUEEN: 9,
    chess.KING: 0,
}

MATE_SCORE = 100000
# profundidade padrão da análise (limite por profundidade = resultado reproduzível)
DEFAULT_ANALYSIS_DEPTH = 14
# "Excelente": diferença mínima (pontos de chance de vitória) entre o melhor
# lance e a segunda opção para o lance ser considerado decisivo.
EXCELENTE_MARGEM_PONTOS = 10.0
# perdas (em pontos de chance de vitória) que definem as faixas
BOM_LIMITE = 10.0
CAPIVARADA_LIMITE = 20.0
BRILHANTE_MAX_PERDA = 2.0
BRILHANTE_MIN_SACRIFICIO = 2.0  # saldo de material (peões) entregue na linha principal
BRILHANTE_CHANCE_JA_GANHA = 95.0  # não considerar se já estava ganha


def win_chance(cp: float) -> float:
    """Converte avaliação em centipawns para chance de vitória (0-100)."""
    return 50.0 + 50.0 * (2.0 / (1.0 + math.exp(-0.00368208 * cp)) - 1.0)


def accuracy_from_loss(perda: float) -> float:
    """Converte a perda (chance de vitória) em precisão (0-100)."""
    a = 103.1668 * math.exp(-0.04354 * perda) - 3.1669
    return max(0.0, min(100.0, a))


class ConfigStore:
    """Persistência simples de preferências em JSON."""

    def __init__(self, path: str | None = None):
        self.path = path or get_config_path()
        self._data: dict = {}
        self.load()

    def load(self) -> None:
        try:
            with open(self.path, "r", encoding="utf-8") as f:
                self._data = json.load(f)
        except (OSError, ValueError):
            self._data = {}

    def get(self, key: str, default=None):
        return self._data.get(key, default)

    def set(self, key: str, value) -> None:
        self._data[key] = value
        try:
            with open(self.path, "w", encoding="utf-8") as f:
                json.dump(self._data, f, ensure_ascii=False, indent=2)
        except OSError:
            pass
