"""Baixa o Stockfish para engine/stockfish.exe.

Uso:  python tools/get_stockfish.py
(O próprio aplicativo também oferece baixar o Stockfish na primeira abertura.)
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from pgncraft import engine_setup  # noqa: E402


def main() -> int:
    def progress(done, total):
        if total:
            print(f"\rBaixando Stockfish... {done * 100 // total}%", end="", flush=True)

    try:
        path = engine_setup.download_stockfish(progress)
    except Exception as exc:  # noqa: BLE001
        print("\nFalha ao baixar:", exc)
        print("Baixe manualmente em https://stockfishchess.org/download/ "
              "e salve como engine/stockfish.exe")
        return 1
    print("\nStockfish instalado em:", path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
