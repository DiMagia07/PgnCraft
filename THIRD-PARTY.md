# Componentes de terceiros

O PgnCraft é distribuído sob a GNU General Public License v3.0 (veja `LICENSE`).
Abaixo estão os componentes usados e suas licenças.

## python-chess (`chess`)

- Uso: leitura de PGN, regras do xadrez e comunicação UCI com o Stockfish.
- Licença: **GPLv3** — <https://www.gnu.org/licenses/gpl-3.0.html>
- Projeto: <https://github.com/niklasf/python-chess>

## PySide6 / Qt

- Uso: interface gráfica.
- Licença: **LGPLv3** — <https://www.gnu.org/licenses/lgpl-3.0.html>
- Projeto: <https://www.qt.io/qt-for-python>
- O `PgnCraft.exe` carrega as DLLs do Qt a partir de arquivos separados na pasta
  `_internal\PySide6`, de modo que elas podem ser substituídas por versões
  modificadas do Qt. O código-fonte do Qt está disponível em
  <https://download.qt.io/official_releases/qt/>.

## Stockfish

- Uso: motor de análise.
- Licença: **GPLv3** — <https://www.gnu.org/licenses/gpl-3.0.html>
- Projeto: <https://stockfishchess.org/>
- O Stockfish **não** é distribuído junto com o PgnCraft: o aplicativo oferece o
  download a partir das releases oficiais, e o binário baixado continua sob GPLv3.

## Peças do tabuleiro (Cburnett)

- Uso: imagens SVG das peças em `assets/pieces`.
- Licença: **CC BY-SA 3.0** — <https://creativecommons.org/licenses/by-sa/3.0/>
- Autor: Colin M.L. Burnett.
- Projeto: <https://commons.wikimedia.org/wiki/Category:SVG_chess_pieces>

## Sons

Os sons em `assets/sounds` são sintetizados pelo próprio projeto (sem samples de
terceiros) e seguem a mesma licença do PgnCraft.
