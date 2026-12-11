# Philidor ♞

Treinador pessoal de xadrez que transforma seus erros em treino.

O Philidor puxa suas partidas do **Chess.com**, analisa com o **Stockfish** e mostra onde você perde pontos: fase da partida, aberturas, tempo no relógio e os tipos de erro mais comuns. Depois cria puzzles com as posições onde **você** errou.

## Etapas

- [x] **1. Coleta**: baixar as partidas da última semana do Chess.com
- [ ] **2. Análise**: Stockfish lance a lance (erros, precisão, fase, relógio)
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

## Estrutura

```
philidor/
├── coleta/     scripts que baixam as partidas
├── dados/      partidas baixadas (fica só no seu PC, não vai pro GitHub)
└── README.md
```

## Contas

- Chess.com: `acckerman`
- Lichess: `Acckerman` (desligado por enquanto; para ligar, `USAR_LICHESS = True` no script)
