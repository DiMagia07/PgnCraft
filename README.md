# PgnCraft

[![Baixar para Windows](https://img.shields.io/badge/Baixar_para_Windows-PgnCraft--Windows.zip-a3162a?style=for-the-badge)](https://github.com/DiMagia07/PgnCraft/releases/latest/download/PgnCraft-Windows.zip)
[![Ver Releases](https://img.shields.io/badge/GitHub-Releases-262626?style=for-the-badge)](https://github.com/DiMagia07/PgnCraft/releases)

Aplicativo para **Windows** que analisa partidas de xadrez (PGN exportado do Chess.com) com o
motor **Stockfish**: avalia cada lance, classifica em 6 categorias, calcula a porcentagem de
acertos de cada lado e salva tudo localmente em SQLite.

## Recursos

- Importa PGN colando o texto ou abrindo arquivo `.pgn` (com ou sem marcação de tempo `%clk`/`%timestamp`).
- **Várias partidas de uma vez**: um arquivo com o histórico do Chess.com é analisado em lote (as já salvas são puladas).
- Escolha qual jogador você é na partida — o tabuleiro já abre do seu lado.
- **Profundidade ajustável** na própria tela de análise (10 a 20), sem editar arquivo de configuração.
- 6 categorias de lance: **!! Brilhante** · **! Excelente** · **★ Melhor** · **✓ Bom** · **? Erro** · **?? Colapso**.
- Porcentagem de acertos de brancas e pretas.
- Tabuleiro interativo com navegação (⏮ ◀ ▶ ⏭, setas do teclado e clique na lista), destaque do último lance,
  selo da categoria sobre a peça, seta da melhor opção e barra de vantagem.
- **Anotações no tabuleiro** (sessão atual, por posição — para estudar aquele lance):
  arraste com o botão direito para desenhar quantas setas quiser (setas em L para o cavalo),
  várias origens podem apontar para a mesma casa, e repetir o mesmo arrasto apaga a seta.
  Clique com o botão direito numa casa para destacá-la em vermelho. O botão esquerdo limpa
  as anotações **da posição exibida** e **Ctrl+Z** desfaz. As setas também saem na imagem PNG.
  Elas não são salvas no banco (somem ao fechar o app) — para algo permanente, use a nota do lance.
- **Gráfico de avaliação** clicável abaixo do tabuleiro: mostra a virada da partida lance a lance.
- **Rei em cheque** com halo vermelho pulsando; no **xeque-mate** o destaque fica fixo.
- **Sons** ao navegar (lance, captura, roque, promoção, cheque e mate), com botão **Som** para desligar.
- Botão **Virar tabuleiro** (atalho `F`).
- **Anotações por lance**, salvas junto com a análise.
- **Exportar**: copiar o PGN, copiar o FEN da posição e salvar o tabuleiro ou o resumo como imagem PNG.
- **Resumo** da partida e **Histórico** com busca, ordenação e estatísticas (partidas e precisão média).
- **Reanalisar** uma partida já salva com outra profundidade, sem criar duplicata e sem perder as anotações.
- Aviso discreto quando há uma **versão nova** publicada, e **log de erros** em `%APPDATA%\PgnCraft\pgncraft.log`.

## Como baixar e usar (Windows 10/11)

1. Clique em **Baixar para Windows** no topo desta página (ou baixe `PgnCraft-Windows.zip` na aba **Releases**).
2. Extraia o arquivo `.zip` em uma pasta do seu computador.
3. Abra **`PgnCraft.exe`**.

Na primeira vez, o PgnCraft oferece **baixar o Stockfish automaticamente** (~65 MB, só uma vez)
para a pasta `engine\`. Se preferir, baixe em <https://stockfishchess.org/download/> e salve como
`engine\stockfish.exe` dentro da pasta do programa.

### Passo a passo no aplicativo

1. Em **Nova partida**, cole o PGN ou clique em **Abrir arquivo .pgn** (pode conter várias partidas).
2. Selecione quem é você na partida e clique em **Analisar partida** (ou **Analisar todas**).
3. Navegue pelos lances, use **Virar tabuleiro** quando quiser e anote o que achar importante.
4. Veja o **Resumo**, exporte o PGN/FEN/imagem ou reabra partidas anteriores em **Histórico**.

## Onde ficam os dados

As análises e preferências ficam salvas localmente em `%APPDATA%\PgnCraft\` (`pgncraft.db`, `config.json`
e `pgncraft.log`).
Nenhum dado seu é enviado pela internet — as únicas conexões são o download opcional do Stockfish e a
consulta pública de versão no GitHub (que pode ser desligada com `"check_updates": false` no `config.json`).

- **Profundidade da análise:** escolhida na tela de análise (10 a 20; padrão `14`) e salva em `config.json`.
  Valores maiores aumentam a precisão e o tempo. Partidas já salvas mostram um aviso com a profundidade usada
  e o botão **Reanalisar** para refazer com o valor atual.
- As fórmulas de precisão e classificação são próprias e podem diferir um pouco das do Chess.com.
- Os sons em `assets/sounds` são sintetizados pelo projeto (sem licença de terceiros) e podem ser desligados no botão **Som**.

## Rodar a partir do código-fonte

Requer **Python 3.11+**:

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python main.py
```

Para gerar o executável localmente:

```powershell
.venv\Scripts\python tools\build_exe.py
```

### Estrutura

```
PgnCraft/
├── main.py            # ponto de entrada
├── assets/            # ícone, logo, peças do tabuleiro (SVG) e sons (WAV)
├── pgncraft/          # leitura de PGN, motor, análise e banco de dados
├── ui/                # interface (PySide6)
├── tools/             # geração do ícone, download do Stockfish e build
└── test_games/        # partidas de exemplo
```

## Licença

O PgnCraft é software livre sob a **GNU General Public License v3.0** (GPLv3) — veja
[LICENSE](LICENSE). Você pode usar, estudar, modificar e redistribuir, desde que as
versões redistribuídas continuem abertas sob a mesma licença.
Copyright (C) 2026 DiMagia07.

O código-fonte completo está neste repositório e o `.zip` publicado também inclui o
arquivo `LICENSE`. Componentes de terceiros e suas licenças estão em
[THIRD-PARTY.md](THIRD-PARTY.md):

- **python-chess** (biblioteca `chess`) — GPLv3.
- **PySide6 / Qt** — LGPLv3 (as DLLs ficam em arquivos separados, substituíveis).
- **Stockfish** — GPLv3; não é distribuído junto, o aplicativo baixa do site oficial.
- **Peças Cburnett** — CC BY-SA 3.0.
