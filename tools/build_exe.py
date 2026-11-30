"""Gera o executável do PgnCraft com o PyInstaller.

Uso:  python tools/build_exe.py
Resultado: dist/PgnCraft/PgnCraft.exe  (o Stockfish é baixado pelo próprio app, ou copiado se existir).
"""
import os
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def run(*args):
    subprocess.check_call([sys.executable, *args], cwd=ROOT)


def main() -> int:
    run("-m", "pip", "install", "pyinstaller")
    run(os.path.join("tools", "make_icon.py"))
    run("-m", "PyInstaller", "--noconfirm", "--clean", "--windowed",
        "--name", "PgnCraft", "--icon", os.path.join("assets", "icon.ico"),
        "--add-data", f"assets{os.pathsep}assets", "main.py")

    dist_app = os.path.join(ROOT, "dist", "PgnCraft")
    for doc in ("README.md", "LICENSE"):
        src = os.path.join(ROOT, doc)
        if os.path.isfile(src):
            shutil.copy2(src, os.path.join(dist_app, doc))

    out = os.path.join(dist_app, "engine")
    for candidate in (
        os.path.join(ROOT, "engine", "stockfish.exe"),
        os.path.join(ROOT, "stockfish.exe"),
    ):
        if os.path.isfile(candidate):
            os.makedirs(out, exist_ok=True)
            shutil.copy2(candidate, os.path.join(out, "stockfish.exe"))
            break
    print("\nPronto! Abra dist/PgnCraft/PgnCraft.exe")
    return 0


if __name__ == "__main__":
    sys.exit(main())
