# Histórico de mudanças

## 1.3.0

### Correções importantes

- **A tela de análise cabe em 1366×768** (e na janela mínima do app): o gráfico de
  avaliação não cobre mais a última fileira do tabuleiro nem o valor da avaliação.
  Era isso que fazia peças parecerem "sumir" — com o tabuleiro virado, o rei na
  fileira de baixo ficava atrás do gráfico.
- **Barra de informações** acompanha a altura do texto (não corta mais a dica em
  telas de 1024px).
- O valor da avaliação (`+1,2` / `-6,4`) agora é desenhado **dentro da barra**, e
  não na faixa de coordenadas que era a primeira a ser cortada.

### Anotações no tabuleiro

- O botão esquerdo limpa **somente as anotações da posição exibida** (antes apagava
  as de toda a partida).
- **Ctrl+Z** desfaz a última seta/destaque (e, na caixa de nota, desfaz o texto).
- Clicar na barra de avaliação não apaga mais nada.

### Análise

- **Cancelar** agora interrompe a busca do Stockfish imediatamente (antes só parava
  entre um lance e outro).
- **Fechar o app** no meio da análise encerra o processo do Stockfish (não fica um
  `stockfish.exe` órfão consumindo CPU).
- Peças do tabuleiro são rasterizadas uma vez por tamanho: menos CPU no pulso do
  xeque (importante em notebooks).

### Confiança e distribuição

- O download do Stockfish confere o **SHA-256** do arquivo.
- O lote avisa **quais partidas foram ignoradas** e por quê, em vez de descartá-las
  em silêncio.
- Trava de **instância única** (abrir o app duas vezes avisa em vez de criar dois
  bancos abertos).
- CI passou a rodar os **testes de interface** (tabuleiro, anotações e layout) no
  Windows, além do núcleo no Linux. 28 testes.

## 1.2.0

- Análise em lote: um PGN com várias partidas é analisado de uma vez (pula as já salvas).
- Profundidade ajustável na tela de análise (10 a 20).
- Gráfico de avaliação clicável abaixo do tabuleiro.
- Anotações por lance, salvas junto com a partida (preservadas na reanálise).
- Exportar: copiar PGN, copiar FEN, salvar tabuleiro e resumo em PNG.
- Histórico com busca, ordenação e estatísticas.
- Aviso de versão nova no GitHub e log de erros em `%APPDATA%\PgnCraft\pgncraft.log`.
- Licença alterada para **GPLv3**.

## 1.1.0

- Primeira versão publicada: importação de PGN do Chess.com, análise com Stockfish,
  6 categorias de lance, precisão por lado, resumo, histórico em SQLite e download
  automático do motor.
