"""Gera o executável do PgnCraft com o PyInstaller.

Uso:
    python tools/build_exe.py          # gera dist/PgnCraft
    python tools/build_exe.py --zip    # e também o dist/PgnCraft-Windows.zip

O Stockfish NÃO é copiado para o pacote de propósito: o próprio aplicativo
baixa o motor no primeiro uso (e o binário é GPLv3, evitando redistribuição).
"""
import argparse
import os
import shutil
import subprocess
import sys
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DIST = os.path.join(ROOT, "dist", "PgnCraft")
NOME_ZIP = "PgnCraft-Windows.zip"


def run(*args):
    subprocess.check_call([sys.executable, *args], cwd=ROOT)


def versao() -> str:
    sys.path.insert(0, ROOT)
    from pgncraft import __version__

    return __version__


def escrever_version_info(versao: str) -> str:
    """Gera o arquivo de versão do Windows a partir de pgncraft.__version__."""
    numeros = [int(p) for p in versao.split(".")][:4]
    while len(numeros) < 4:
        numeros.append(0)
    tupla = ", ".join(str(n) for n in numeros)

    os.makedirs(os.path.join(ROOT, "build"), exist_ok=True)
    caminho = os.path.join(ROOT, "build", "version_info.txt")
    conteudo = f"""VSVersionInfo(
  ffi=FixedFileInfo(
    filevers=({tupla}),
    prodvers=({tupla}),
    mask=0x3f,
    flags=0x0,
    OS=0x40004,
    fileType=0x1,
    subtype=0x0,
    date=(0, 0)
  ),
  kids=[
    StringFileInfo([
      StringTable(
        u'040904B0',
        [StringStruct(u'CompanyName', u'PgnCraft'),
         StringStruct(u'FileDescription', u'PgnCraft - analise de partidas de xadrez'),
         StringStruct(u'FileVersion', u'{versao}'),
         StringStruct(u'InternalName', u'PgnCraft'),
         StringStruct(u'LegalCopyright', u'GPLv3'),
         StringStruct(u'OriginalFilename', u'PgnCraft.exe'),
         StringStruct(u'ProductName', u'PgnCraft'),
         StringStruct(u'ProductVersion', u'{versao}')])
    ]),
    VarFileInfo([VarStruct(u'Translation', [1033, 1200])])
  ]
)
"""
    with open(caminho, "w", encoding="utf-8") as f:
        f.write(conteudo)
    return caminho


def garantir_pyinstaller() -> None:
    try:
        import PyInstaller  # noqa: F401
    except ImportError:
        run("-m", "pip", "install", "pyinstaller")


def criar_zip() -> str:
    """Compacta dist/PgnCraft em dist/PgnCraft-Windows.zip (com a pasta na raiz)."""
    caminho = os.path.join(ROOT, "dist", NOME_ZIP)
    if os.path.exists(caminho):
        os.remove(caminho)
    with zipfile.ZipFile(caminho, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for base, _dirs, arquivos in os.walk(DIST):
            for nome in arquivos:
                completo = os.path.join(base, nome)
                relativo = os.path.relpath(completo, DIST).replace("\\", "/")
                z.write(completo, f"PgnCraft/{relativo}")
    return caminho


def _achar_iscc() -> str | None:
    """Procura o compilador do Inno Setup (opcional)."""
    for p in (
        shutil.which("iscc"),
        r"C:\Program Files (x86)\Inno Setup 6\ISCC.exe",
        r"C:\Program Files\Inno Setup 6\ISCC.exe",
    ):
        if p and os.path.isfile(p):
            return p
    return None


def criar_instalador(versao: str) -> str | None:
    """Compila tools/installer.iss, se o Inno Setup estiver instalado."""
    iscc = _achar_iscc()
    if iscc is None:
        print(
            "\nInno Setup não encontrado. Para gerar o instalador, instale o "
            "Inno Setup 6 (https://jrsoftware.org/isdl.php) e rode:\n"
            f"    iscc /DMyAppVersion={versao} tools\\installer.iss"
        )
        return None
    subprocess.check_call(
        [iscc, f"/DMyAppVersion={versao}", os.path.join(ROOT, "tools", "installer.iss")]
    )
    caminho = os.path.join(ROOT, "dist", f"PgnCraft-Setup-{versao}.exe")
    return caminho if os.path.isfile(caminho) else None


def main() -> int:
    ap = argparse.ArgumentParser(description="Gera o executável do PgnCraft.")
    ap.add_argument("--zip", action="store_true", help="também gera o .zip da release")
    ap.add_argument(
        "--installer", action="store_true",
        help="também compila o instalador (precisa do Inno Setup 6)",
    )
    args = ap.parse_args()

    v = versao()
    print(f"PgnCraft {v}")
    garantir_pyinstaller()

    icone = os.path.join(ROOT, "assets", "icon.ico")
    if not os.path.isfile(icone):
        run(os.path.join("tools", "make_icon.py"))

    escrever_version_info(v)
    run("-m", "PyInstaller", "--noconfirm", "--clean", os.path.join(ROOT, "PgnCraft.spec"))

    for doc in ("README.md", "LICENSE", "THIRD-PARTY.md", "CHANGELOG.md"):
        origem = os.path.join(ROOT, doc)
        if os.path.isfile(origem):
            shutil.copy2(origem, os.path.join(DIST, doc))

    if args.zip:
        caminho = criar_zip()
        tamanho = os.path.getsize(caminho) / 1024 / 1024
        print(f"\nzip: {caminho} ({tamanho:.1f} MB)")

    if args.installer:
        setup = criar_instalador(v)
        if setup:
            tamanho = os.path.getsize(setup) / 1024 / 1024
            print(f"\ninstalador: {setup} ({tamanho:.1f} MB)")

    print(f"\nPronto! Abra {os.path.join(DIST, 'PgnCraft.exe')}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
