# -*- mode: python ; coding: utf-8 -*-
"""Build do PgnCraft (PyInstaller).

Use `python tools/build_exe.py`: ele gera build/version_info.txt a partir de
pgncraft.__version__ e chama este arquivo. Não rode o PyInstaller direto sem
gerar o version_info antes, senão o .exe fica sem metadados.

O Stockfish NÃO entra no pacote: o próprio aplicativo baixa o motor no
primeiro uso (e o binário é GPLv3, então melhor não redistribuir junto).
"""
import os

RAIZ = os.path.abspath(SPECPATH)  # noqa: F821 - definido pelo PyInstaller

# Módulos do Qt que o PgnCraft não usa. Mantê-los fora economiza dezenas de MB.
EXCLUDES = [
    "PySide6.QtQml",
    "PySide6.QtQuick",
    "PySide6.QtQuickWidgets",
    "PySide6.QtQuickControls2",
    "PySide6.QtPdf",
    "PySide6.QtPdfWidgets",
    "PySide6.QtNetwork",
    "PySide6.QtMultimedia",
    "PySide6.QtMultimediaWidgets",
    "PySide6.QtWebEngineCore",
    "PySide6.QtWebEngineWidgets",
    "PySide6.QtWebChannel",
    "PySide6.QtWebSockets",
    "PySide6.QtSql",
    "PySide6.QtTest",
    "PySide6.QtDBus",
    "PySide6.QtOpenGL",
    "PySide6.QtOpenGLWidgets",
    "PySide6.QtPrintSupport",
    "PySide6.QtHelp",
    "PySide6.QtUiTools",
    "PySide6.QtDesigner",
    "PySide6.QtCharts",
    "PySide6.QtDataVisualization",
    "PySide6.Qt3DCore",
    "PySide6.Qt3DRender",
    "PySide6.QtBluetooth",
    "PySide6.QtPositioning",
    "PySide6.QtLocation",
    "PySide6.QtSerialPort",
    "PySide6.QtStateMachine",
    "PySide6.QtSensors",
    "PySide6.QtSpatialAudio",
    "PySide6.QtTextToSpeech",
    "PySide6.QtHttpServer",
    "tkinter",
]

_version_info = os.path.join(RAIZ, "build", "version_info.txt")

a = Analysis(
    [os.path.join(RAIZ, "main.py")],
    pathex=[RAIZ],
    binaries=[],
    datas=[(os.path.join(RAIZ, "assets"), "assets")],
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=EXCLUDES,
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="PgnCraft",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    icon=os.path.join(RAIZ, "assets", "icon.ico"),
    version=_version_info if os.path.isfile(_version_info) else None,
)

# --- enxugar o pacote -------------------------------------------------------
# opengl32sw.dll (~20 MB) é o fallback de OpenGL por software; o PgnCraft só
# desenha com QPainter (raster), então nunca carrega essa DLL.
# PySide6/translations (~7 MB) são as traduções do próprio Qt; o app não usa
# QTranslator.
# Os módulos Qt abaixo também são excluídos via `excludes`, mas dependendo da
# versão do PySide6 o hook do PyInstaller ainda copia as DLLs deles; o filtro
# por nome garante que não entrem no pacote em nenhuma versão.
_DLLS_INUTEIS = (
    "qt6quick",
    "qt6qml",
    "qt6pdf",
    "qt6opengl",
    "qt6network",
    "qt6virtualkeyboard",
    "qt6webengine",
    "qt6webchannel",
    "qt6multimedia",
    "qt6charts",
    "qt6datavisualization",
    "qt6sql",
    "qt6test",
    "qt6designer",
    "qt6help",
    "qt6bluetooth",
    "qt6positioning",
    "qt6location",
    "qt6serialport",
    "qt6sensors",
    "qt6statemachine",
    "qt6texttospeech",
    "qt6spatialaudio",
    "qt6httpserver",
    "qt6concurrent",
)
_PLUGINS_INUTEIS = (
    "/plugins/qmltooling/",
    "/plugins/sqldrivers/",
    "/plugins/tls/",
    "/plugins/networkinformation/",
    "/plugins/virtualkeyboard/",
    "/plugins/platforminputcontexts/",
    "/plugins/designer/",
    "/plugins/generic/qtuiotouch",
    "/plugins/imageformats/qpdf",
)


def _manter(item):
    nome = item[0].replace("\\", "/").lower()
    base = nome.rsplit("/", 1)[-1]
    if nome.endswith("opengl32sw.dll"):
        return False
    if "/translations/" in nome:
        return False
    if base.startswith(_DLLS_INUTEIS):
        return False
    if any(p in nome for p in _PLUGINS_INUTEIS):
        return False
    return True


a.binaries = [b for b in a.binaries if _manter(b)]
a.datas = [d for d in a.datas if _manter(d)]

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="PgnCraft",
)
