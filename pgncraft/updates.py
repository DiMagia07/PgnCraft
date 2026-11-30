"""Consulta da última versão publicada no GitHub (sem dependências externas)."""
import json
import urllib.request

REPO = "DiMagia07/PgnCraft"
API_URL = f"https://api.github.com/repos/{REPO}/releases/latest"
RELEASES_URL = f"https://github.com/{REPO}/releases/latest"

_VERSION_KEYS = 3


def parse_version(texto: str) -> tuple[int, ...]:
    """'v1.2.0' / '1.2' / '1.2.0-beta' -> (1, 2, 0)."""
    bruto = (texto or "").strip().lstrip("vV")
    bruto = bruto.split("-")[0].split("+")[0]
    partes = []
    for pedaco in bruto.split("."):
        try:
            partes.append(int(pedaco))
        except ValueError:
            partes.append(0)
    return tuple(partes)


def is_newer(remota: str, atual: str) -> bool:
    """True se a versão remota é mais nova que a atual."""
    def chave(v):
        return (parse_version(v) + (0,) * _VERSION_KEYS)[:_VERSION_KEYS]

    return chave(remota) > chave(atual)


def latest_release(timeout: float = 6.0) -> dict:
    """Baixa os metadados da última release estável (tag_name, html_url, ...)."""
    req = urllib.request.Request(
        API_URL,
        headers={
            "User-Agent": "PgnCraft-update-check",
            "Accept": "application/vnd.github+json",
        },
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.load(resp)
