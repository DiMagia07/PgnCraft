# PgnCraft

[![Baixar para Windows](https://img.shields.io/badge/Baixar_para_Windows-PgnCraft--Windows.zip-a3162a?style=for-the-badge)](https://github.com/DiMagia07/PgnCraft/releases/latest/download/PgnCraft-Windows.zip)
[![Ver Releases](https://img.shields.io/badge/GitHub-Releases-262626?style=for-the-badge)](https://github.com/DiMagia07/PgnCraft/releases)

Aplicativo para **Windows** que analisa partidas de xadrez (PGN exportado do Chess.com) com o
motor **Stockfish**: avalia cada lance, classifica em 6 categorias, mostra a porcentagem de
acertos de cada lado e guarda tudo em um banco local (SQLite). Tudo roda no seu computador.

## Recursos

- Cole o PGN ou abra um arquivo (com ou sem o tempo dos lances `%clk`/`%timestamp`).
- Escolha, entre os dois jogadores da partida, qual é você — o tabuleiro já abre do seu lado.
- 6 categorias de lance: **!! Brilhante** · **! Excelente** · **★ Melhor** · **✓ Bom** · **? Erro** · **?? Capivarada**
- Porcentagem de acertos de brancas e pretas.
- Tabuleiro com navegação (⏮ ◀ ▶ ⏭, setas do teclado, clique na lista), destaque do último lance,
  selo da categoria sobre a peça, seta da melhor opção e barra de vantagem.
- Botão **Virar tabuleiro** (atalho `F`).
- Revisão da partida (resumo) e **Histórico** de análises salvas — reabre sem recalcular e não duplica partidas.

## Como baixar e abrir (Windows 10/11)

### Opção 1 — Aplicativo pronto (recomendado, sem instalar Python)

1. Vá na aba **Releases** (na lateral direita desta página) e baixe o arquivo **`PgnCraft-Windows.zip`**.
2. Extraia o `.zip` em uma pasta do seu computador.
3. Abra **`PgnCraft.exe`**.

Na primeira abertura, o PgnCraft pergunta se pode **baixar o Stockfish automaticamente** (~65 MB, uma só vez)
para a pasta `engine\`. Se preferir, baixe manualmente em <https://stockfishchess.org/download/>
e salve como `engine\stockfish.exe` dentro da pasta do programa.

### Opção 2 — Rodar a partir do código-fonte

Você precisa do **Python 3.11 ou mais novo** ([python.org/downloads](https://www.python.org/downloads/),
marque *"Add Python to PATH"*). Depois, no terminal (PowerShell ou Prompt de Comando), dentro da pasta do projeto:

```
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python main.py
```

Nas próximas vezes basta rodar `.venv\Scripts\python main.py`.
Se preferir apontar um Stockfish já instalado no sistema, defina a variável de ambiente `STOCKFISH_PATH`.

### Gerar um executável (opcional)

```
.venv\Scripts\python tools\build_exe.py
```

O programa fica em `dist\PgnCraft\PgnCraft.exe`, com o ícone do cavalo. Para compartilhar, compacte
a pasta `dist\PgnCraft` inteira.

## Como usar

1. Em **Nova partida**, cole o PGN (ou use *Abrir arquivo*).
2. Escolha quem é você na partida e clique em **Analisar partida**.
3. Navegue pelos lances; use **Virar tabuleiro** quando quiser.
4. Veja o **Resumo** ou reabra partidas antigas em **Histórico**.

## Onde ficam os dados

Banco e preferências em `%APPDATA%\PgnCraft\` (`pgncraft.db` e `config.json`).
Nada é enviado pela internet — a única conexão é o download do Stockfish, que só acontece se você aceitar.

Opção avançada: em `config.json`, a chave `analysis_depth` (padrão `14`) controla a profundidade
do motor — valores maiores são mais precisos e mais lentos. A análise é reproduzível: a mesma
partida sempre gera o mesmo resultado.

## Observações

- A precisão e os selos usam fórmulas próprias e podem diferir um pouco das do Chess.com.
- Aceita **uma partida por vez**; PGN com lances ilegais ou texto inválido gera uma mensagem de erro.

## Estrutura

```
PgnCraft/
├── main.py            # ponto de entrada
├── assets/            # ícone, logo e peças do tabuleiro (SVG)
├── pgncraft/          # núcleo: leitura de PGN, motor, análise, banco
├── ui/                # interface (PySide6)
├── tools/             # gerar ícone, baixar Stockfish, gerar executável
└── test_games/        # partidas de exemplo (anonimizadas)
```

## Licença

[MIT](LICENSE). O Stockfish é distribuído separadamente sob a GPLv3.
As peças do tabuleiro (SVG) vêm de um conjunto livre; confira a licença antes de redistribuir.
