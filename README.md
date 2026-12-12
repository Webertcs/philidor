# Philidor ♞

Treinador pessoal de xadrez que transforma seus erros em treino.

O Philidor puxa suas partidas do **Chess.com**, analisa com o **Stockfish** e mostra onde você perde pontos: fase da partida, aberturas, tempo no relógio e os tipos de erro mais comuns. Depois cria puzzles com as posições onde **você** errou.

## Etapas

- [x] **1. Coleta**: baixar as partidas da última semana do Chess.com
- [x] **2. Análise**: Stockfish lance a lance (precisão, erros por fase, relógio, tilt, horário)
- [x] **3. Banco de dados**: salvar tudo no Neon (projeto `philidor`)
- [x] **4. Telas**: Início, Treino, Aberturas (repertório comentado), Finais (contra a tabela de finais), Armadilhas, Erros · falta: Partida analisada
- [x] **5. Puzzles** com repetição espaçada, **armadilhas** e **linhas da Defesa Francesa**
- [x] **6. Publicação** no Netlify (app no celular) e **atualização automática** pelo GitHub Actions

## Publicação no Netlify

O `netlify.toml` já está pronto: o site é a pasta `web/` e a API fica em `netlify/functions/api.mjs`.
No Netlify, importe o repositório do GitHub e configure a variável `DATABASE_URL` (a mesma do `.env`).
Opcional: `PHILIDOR_CHAVE` com uma senha; o app pede essa senha uma vez em cada aparelho.
Cada `git push` publica uma versão nova sozinho.

## Atualização automática

O arquivo `.github/workflows/atualizar.yml` roda duas vezes por dia (06:17 e 20:17, horário de Brasília):
baixa as partidas, analisa só as novas e salva no Neon. Precisa do segredo `DATABASE_URL` em
GitHub > Settings > Secrets and variables > Actions. Para rodar na hora: aba Actions > "Atualizar partidas" > Run workflow.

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

### Etapa 3: salvar no banco (Neon)

Preparação (só uma vez):

1. `py -m pip install -r requirements.txt` (instala o conector do banco)
2. Crie um arquivo `.env` na pasta do projeto (use o `.env.exemplo` como modelo) com a linha `DATABASE_URL=...` do Neon. Esse arquivo nunca vai para o GitHub.

Depois:

```bash
py banco/salvar_no_banco.py
```

Pode rodar sempre que quiser: partidas repetidas são atualizadas, e cada erro novo vira um puzzle de treino.

### Treino no navegador

```bash
py web/servidor.py
```

Abre sozinho em http://localhost:8000. Abas: **Início** (resumo e evolução), **Treino** (puzzles dos seus erros), **Aberturas** (92 linhas comentadas, 46 de brancas e 46 de pretas: Italiana, Escocesa, Ruy Lopez, gambitos, London, Colle, Catalão, anti-Siciliana…; defesas Caro-Kann, Siciliana, Francesa, Escandinava, Pirc, 1...e5, Índia do Rei, Nimzo, Grünfeld, Eslava, Benoni, Holandesa…; grupos que abrem e fecham, busca e treino do repertório por lado; lista em `web/aberturas.json`; os números por abertura ficam em `/numeros`), **Finais** (posições em `web/finais.json`; o adversário joga com a tabela de finais do Lichess, precisa de internet), **Armadilhas** (clássicas para assistir e praticar; lista em `web/armadilhas.json`) e **Erros** (fases, relógio, tilt, horário, piores lances). Período: 7 dias, 30 dias ou tudo. Para mover: clique na peça e na casa, ou arraste. Errou: o puzzle volta amanhã. Acertou de primeira: volta em 3, 6, 12... dias. Para parar: Ctrl+C.

### Rotina para atualizar

```bash
py coleta/baixar_partidas.py
py analise/analisar.py
py banco/salvar_no_banco.py
py analise/explicar.py
```

`explicar.py` gera, para cada puzzle, o motivo do erro e a linha certa (o que aparece depois de resolver).

## Estrutura

```
philidor/
├── coleta/     scripts que baixam as partidas
├── analise/    análise com o Stockfish
├── banco/      envio para o Neon + estrutura das tabelas (schema.sql)
├── web/        tela de treino no navegador
├── engine/     Stockfish (fica só no seu PC)
├── dados/      partidas baixadas (fica só no seu PC, não vai pro GitHub)
└── README.md
```

## Contas

- Chess.com: `acckerman`
- Lichess: `Acckerman` (desligado por enquanto; para ligar, `USAR_LICHESS = True` no script)
