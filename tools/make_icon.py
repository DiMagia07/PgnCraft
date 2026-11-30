"""Gera o ícone do PgnCraft (cavalo vermelho) em assets/icon.png e assets/icon.ico.

Uso:  python tools/make_icon.py
"""
import os
import struct
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QBuffer, QByteArray, QIODevice, Qt
from PySide6.QtGui import QGuiApplication, QImage, QPainter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASSETS = os.path.join(ROOT, "assets")

KNIGHT_PNG = os.path.join(ASSETS, "knight.png")   # silhueta vermelha com fundo transparente


def render(size: int) -> QImage:
    """Cavalo vermelho centralizado, fundo transparente."""
    img = QImage(size, size, QImage.Format_ARGB32)
    img.fill(Qt.transparent)
    knight = QImage(KNIGHT_PNG)
    margin = size * 0.04
    box = size - 2 * margin
    scaled = knight.scaled(int(box), int(box), Qt.KeepAspectRatio, Qt.SmoothTransformation)
    p = QPainter(img)
    p.setRenderHint(QPainter.SmoothPixmapTransform)
    p.drawImage((size - scaled.width()) // 2, (size - scaled.height()) // 2, scaled)
    p.end()
    return img


def png_bytes(img: QImage) -> bytes:
    ba = QByteArray()
    buf = QBuffer(ba)
    buf.open(QIODevice.WriteOnly)
    img.save(buf, "PNG")
    return bytes(ba)


def write_ico(path: str, sizes=(16, 24, 32, 48, 64, 128, 256)) -> None:
    images = [png_bytes(render(s)) for s in sizes]
    header = struct.pack("<HHH", 0, 1, len(images))
    offset = 6 + 16 * len(images)
    entries = b""
    for s, data in zip(sizes, images):
        w = 0 if s >= 256 else s
        entries += struct.pack("<BBBBHHII", w, w, 0, 0, 1, 32, len(data), offset)
        offset += len(data)
    with open(path, "wb") as f:
        f.write(header + entries + b"".join(images))


def main() -> int:
    _app = QGuiApplication(sys.argv)
    render(256).save(os.path.join(ASSETS, "icon.png"), "PNG")
    write_ico(os.path.join(ASSETS, "icon.ico"))
    print("Ícones gerados em", ASSETS)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
