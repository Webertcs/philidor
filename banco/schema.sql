-- Philidor - estrutura do banco (Neon / Postgres)
-- Já foi criada no projeto "philidor" do Neon. Fica aqui como documentação.

CREATE TABLE partidas (
  url TEXT PRIMARY KEY,
  site TEXT NOT NULL DEFAULT 'chess.com',
  data TIMESTAMPTZ NOT NULL,
  ritmo TEXT,
  controle TEXT,
  cor TEXT NOT NULL CHECK (cor IN ('brancas','pretas')),
  resultado TEXT NOT NULL CHECK (resultado IN ('vitoria','derrota','empate')),
  como_terminou TEXT,
  meu_rating INT,
  adversario TEXT,
  rating_adversario INT,
  abertura TEXT,
  abertura_familia TEXT,
  precisao NUMERIC(5,1),
  erros_graves INT,
  erros INT,
  imprecisoes INT,
  pgn TEXT,
  analisada_em TIMESTAMPTZ DEFAULT now()
);

-- Um registro por lance SEU (para estatísticas por fase e relógio)
CREATE TABLE lances (
  id BIGSERIAL PRIMARY KEY,
  partida_url TEXT NOT NULL REFERENCES partidas(url) ON DELETE CASCADE,
  ordem INT NOT NULL,
  precisao NUMERIC(5,1),
  fase TEXT CHECK (fase IN ('abertura','meio-jogo','final')),
  pouco_tempo BOOLEAN,
  tipo TEXT CHECK (tipo IN ('imprecisão','erro','erro grave')),
  UNIQUE (partida_url, ordem)
);

-- Seus erros e erros graves: viram os puzzles do treino
CREATE TABLE erros (
  id BIGSERIAL PRIMARY KEY,
  partida_url TEXT NOT NULL REFERENCES partidas(url) ON DELETE CASCADE,
  tipo TEXT NOT NULL,
  fen TEXT NOT NULL,
  lance_jogado TEXT,
  melhor_lance TEXT,
  melhor_uci TEXT,
  perda NUMERIC(5,1),
  fase TEXT,
  relogio NUMERIC(7,1),
  lance_n INT,
  cor TEXT,
  criado_em TIMESTAMPTZ DEFAULT now(),
  UNIQUE (partida_url, fen)
);

-- Repetição espaçada: quando cada puzzle volta
CREATE TABLE treino (
  erro_id BIGINT PRIMARY KEY REFERENCES erros(id) ON DELETE CASCADE,
  proxima_revisao DATE NOT NULL DEFAULT CURRENT_DATE,
  intervalo_dias INT NOT NULL DEFAULT 0,
  tentativas INT NOT NULL DEFAULT 0,
  acertos INT NOT NULL DEFAULT 0,
  ultima_tentativa TIMESTAMPTZ
);

-- Histórico de cada tentativa nos puzzles
CREATE TABLE tentativas (
  id BIGSERIAL PRIMARY KEY,
  erro_id BIGINT NOT NULL REFERENCES erros(id) ON DELETE CASCADE,
  quando TIMESTAMPTZ NOT NULL DEFAULT now(),
  acertou BOOLEAN NOT NULL,
  usou_dica BOOLEAN NOT NULL DEFAULT false
);

-- Progresso nas armadilhas
CREATE TABLE armadilhas_progresso (
  id TEXT PRIMARY KEY,
  tentativas INT NOT NULL DEFAULT 0,
  sem_erro INT NOT NULL DEFAULT 0,
  ultima TIMESTAMPTZ
);

CREATE INDEX ON partidas (data DESC);
CREATE INDEX ON tentativas (quando DESC);
CREATE INDEX ON lances (partida_url);
CREATE INDEX ON erros (fase, tipo);
CREATE INDEX ON treino (proxima_revisao);
