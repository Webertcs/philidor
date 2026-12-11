# Philidor ♞

Treinador pessoal de xadrez que transforma seus erros em treino.

O Philidor puxa suas partidas do **Chess.com**, analisa com o **Stockfish** e mostra onde você perde pontos: fase da partida, aberturas, tempo no relógio e os tipos de erro mais comuns. Depois cria puzzles com as posições onde **você** errou.

## Etapas

- [x] **1. Coleta**: baixar as partidas da última semana do Chess.com
- [x] **2. Análise**: Stockfish lance a lance (precisão, erros por fase, relógio, tilt, horário)
- [ ] **3. Banco de dados**: salvar tudo no Supabase
- [ ] **4. Telas**: Início, Meus erros, Aberturas, Treino, Partida analisada, Treino de abertura
- [ ] **5. Puzzles e treino de abertura** com repetição espaçada

## Como rodar

Pré-requisito: Python 3.10 ou mais novo, instalado com a opção "Add Python to PATH".

```bash
# primeira vez
git clone https://github.com/Webertcs/philidor.git
cd philidor

# sempre que houver atualização
git pull

# etapa 1: baixar as partidas da última semana
py coleta/baixar_partidas.py
```

O resumo aparece no terminal e as partidas ficam salvas em `dados/partidas_semana.json`.

### Etapa 2: análise com o Stockfish

Preparação (só uma vez):

1. Instale a biblioteca de xadrez: `py -m pip install -r requirements.txt`
2. Baixe o Stockfish para Windows em https://stockfishchess.org/download/
3. Extraia o zip dentro de uma pasta `engine` no projeto (fica `philidor/engine/stockfish/...exe`)

Depois:

```bash
py analise/analisar.py
```

Leva uns 20 a 30 minutos para uma semana de blitz. Pode interromper com Ctrl+C: ao rodar de novo, ele continua de onde parou. O relatório sai no terminal e em `dados/analise_semana.json`.

## Estrutura

```
philidor/
├── coleta/     scripts que baixam as partidas
├── analise/    análise com o Stockfish
├── engine/     Stockfish (fica só no seu PC)
├── dados/      partidas baixadas (fica só no seu PC, não vai pro GitHub)
└── README.md
```

## Contas

- Chess.com: `acckerman`
- Lichess: `Acckerman` (desligado por enquanto; para ligar, `USAR_LICHESS = True` no script)
