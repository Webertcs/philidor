"""
Philidor - app no navegador (versão local)

Sobe um servidorzinho no seu PC com todas as telas (Início, Treino,
Armadilhas, Erros, Aberturas), lendo e gravando no banco Neon.
A versão publicada no Netlify usa as mesmas telas e a função em
netlify/functions/api.mjs, que responde as mesmas rotas /api/...

Como rodar (na pasta do projeto):  py web/servidor.py
Ele abre sozinho o navegador em http://localhost:8000
Para parar: Ctrl+C no terminal.
"""

import json
import os
import sys
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

try:
    import psycopg
    from psycopg.rows import dict_row
except ImportError:
    print("Falta a biblioteca do banco. Rode:  py -m pip install -r requirements.txt")
    sys.exit(1)

try:
    import chess
except ImportError:
    chess = None

RAIZ = Path(__file__).resolve().parent.parent
WEB = Path(__file__).resolve().parent
sys.path.insert(0, str(WEB))

ARQUIVOS = {  # endereço -> (arquivo, tipo)
    "/": ("index.html", "text/html"),
    "/index.html": ("index.html", "text/html"),
    "/treino": ("treino.html", "text/html"),
    "/armadilhas": ("armadilhas.html", "text/html"),
    "/erros": ("erros.html", "text/html"),
    "/aberturas": ("aberturas.html", "text/html"),
    "/finais": ("finais.html", "text/html"),
    "/numeros": ("numeros.html", "text/html"),
    "/comum.js": ("comum.js", "text/javascript"),
    "/estilo.css": ("estilo.css", "text/css"),
    "/dados_armadilhas.json": ("dados_armadilhas.json", "application/json"),
    "/dados_aberturas.json": ("dados_aberturas.json", "application/json"),
    "/finais.json": ("finais.json", "application/json"),
    "/manifest.webmanifest": ("manifest.webmanifest", "application/manifest+json"),
}
TIPOS = {".svg": "image/svg+xml", ".png": "image/png", ".jpg": "image/jpeg",
         ".webp": "image/webp", ".ico": "image/x-icon"}


def arquivo_estatico(caminho):
    """Imagens da pasta web/img (sem deixar sair da pasta)."""
    if not caminho.startswith("/img/") or ".." in caminho or "\\" in caminho:
        return None
    alvo = (WEB / caminho.lstrip("/")).resolve()
    if WEB.resolve() not in alvo.parents or not alvo.is_file():
        return None
    tipo = TIPOS.get(alvo.suffix.lower())
    return (alvo, tipo) if tipo else None
PORTA = 8000
HOJE = "(now() AT TIME ZONE 'America/Sao_Paulo')::date"


def ler_env():
    if os.environ.get("DATABASE_URL"):
        return os.environ["DATABASE_URL"]
    env = RAIZ / ".env"
    if env.exists():
        for linha in env.read_text(encoding="utf-8").splitlines():
            if linha.strip().startswith("DATABASE_URL="):
                return linha.split("=", 1)[1].strip().strip('"').strip("'")
    print("Não achei DATABASE_URL no arquivo .env da pasta do projeto.")
    sys.exit(1)


DATABASE_URL = ler_env()


def consultar(sql, params=None, um=False, escrever=False):
    with psycopg.connect(DATABASE_URL, row_factory=dict_row) as con, con.cursor() as cur:
        cur.execute(sql, params)
        if escrever and cur.description is None:
            return None
        return cur.fetchone() if um else cur.fetchall()


# ---------------- Treino ----------------
def lances_legais(fen):
    """{casa_origem: [casas_destino]} e a lista de lances que capturam (para o som)."""
    if not chess:
        return {}, []
    board = chess.Board(fen)
    legais, capturas = {}, []
    for m in board.legal_moves:
        de, para = chess.square_name(m.from_square), chess.square_name(m.to_square)
        if para not in legais.setdefault(de, []):
            legais[de].append(para)
        if board.is_capture(m):
            capturas.append(de + para)
    return legais, capturas


def proximo_puzzle():
    p = consultar(f"""
        SELECT e.id, e.fen, e.tipo, e.lance_jogado, e.melhor_lance, e.melhor_uci, e.cor,
               e.fase, e.lance_n, e.perda, e.relogio, e.legais, e.capturas, e.explicacao,
               p.url, p.data, p.adversario, p.rating_adversario, p.abertura_familia,
               t.tentativas, t.acertos
        FROM treino t
        JOIN erros e ON e.id = t.erro_id
        JOIN partidas p ON p.url = e.partida_url
        WHERE t.proxima_revisao <= {HOJE}
          AND (t.ultima_tentativa IS NULL
               OR (t.ultima_tentativa AT TIME ZONE 'America/Sao_Paulo')::date < {HOJE})
          AND e.melhor_uci IS NOT NULL
        ORDER BY (e.fase = 'meio-jogo') DESC, (e.tipo = 'erro grave') DESC, random()
        LIMIT 1
    """, um=True)
    if p and not p.get("legais"):
        p["legais"], p["capturas"] = lances_legais(p["fen"])
    return p


def registrar(erro_id, acertou, usou_dica):
    atual = consultar("SELECT intervalo_dias FROM treino WHERE erro_id = %s", (erro_id,), um=True)
    if not atual:
        return None
    intervalo = atual["intervalo_dias"]
    # Repetição espaçada: acertou -> volta em 3, 6, 12... dias; errou -> volta amanhã
    novo = (3 if intervalo == 0 else intervalo * 2) if acertou else 1
    consultar(f"""
        UPDATE treino SET tentativas = tentativas + 1,
                          acertos = acertos + %s,
                          intervalo_dias = %s,
                          proxima_revisao = {HOJE} + %s,
                          ultima_tentativa = now()
        WHERE erro_id = %s
    """, (int(acertou), novo, novo, erro_id), escrever=True)
    consultar("INSERT INTO tentativas (erro_id, acertou, usou_dica) VALUES (%s, %s, %s)",
              (erro_id, acertou, usou_dica), escrever=True)
    return novo


def resumo():
    return consultar(f"""
        SELECT
          (SELECT count(*) FROM tentativas
            WHERE (quando AT TIME ZONE 'America/Sao_Paulo')::date = {HOJE}) AS feitos_hoje,
          (SELECT count(*) FROM tentativas
            WHERE (quando AT TIME ZONE 'America/Sao_Paulo')::date = {HOJE} AND acertou) AS acertos_hoje,
          (SELECT count(*) FROM treino
            WHERE proxima_revisao <= {HOJE}
              AND (ultima_tentativa IS NULL
                   OR (ultima_tentativa AT TIME ZONE 'America/Sao_Paulo')::date < {HOJE})) AS faltam_hoje,
          (SELECT count(*) FROM treino) AS total
    """, um=True)


# ---------------- Painel (Início, Erros, Aberturas) ----------------
# As mesmas consultas existem em netlify/functions/api.mjs (com $1 no lugar de %(dias)s).
PERIODO = "p.data >= now() - make_interval(days => %(dias)s)"
CONSULTAS_PAINEL = {
    "geral": (True, f"""
        SELECT count(*) AS partidas,
               count(*) FILTER (WHERE resultado = 'vitoria') AS vitorias,
               count(*) FILTER (WHERE resultado = 'derrota') AS derrotas,
               count(*) FILTER (WHERE resultado = 'empate') AS empates,
               round(avg(precisao), 1) AS precisao,
               round(avg(erros_graves), 1) AS graves_por_partida
        FROM partidas p WHERE {PERIODO}"""),
    "por_cor": (False, f"""
        SELECT cor, count(*) AS n, round(100 * avg((resultado = 'vitoria')::int)) AS vit,
               round(avg(precisao), 1) AS prec
        FROM partidas p WHERE {PERIODO} GROUP BY cor"""),
    "rating_atual": (True, """
        SELECT meu_rating, data FROM partidas p WHERE ritmo = 'blitz' ORDER BY data DESC LIMIT 1"""),
    "rating_inicio": (True, f"""
        SELECT meu_rating FROM partidas p WHERE ritmo = 'blitz' AND {PERIODO} ORDER BY data ASC LIMIT 1"""),
    "por_dia": (False, f"""
        SELECT (p.data AT TIME ZONE 'America/Sao_Paulo')::date AS dia, count(*) AS n,
               round(avg(precisao), 1) AS prec, round(100 * avg((resultado = 'vitoria')::int)) AS vit
        FROM partidas p WHERE {PERIODO} GROUP BY 1 ORDER BY 1"""),
    "fases": (False, f"""
        SELECT l.fase, round(avg(l.precisao), 1) AS prec,
               count(*) FILTER (WHERE l.tipo = 'erro grave') AS graves, count(*) AS lances
        FROM lances l JOIN partidas p ON p.url = l.partida_url WHERE {PERIODO} GROUP BY 1"""),
    "relogio": (False, f"""
        SELECT l.pouco_tempo, count(*) AS lances, count(*) FILTER (WHERE l.tipo = 'erro grave') AS graves
        FROM lances l JOIN partidas p ON p.url = l.partida_url WHERE {PERIODO} GROUP BY 1"""),
    "tilt": (True, f"""
        WITH o AS (SELECT resultado, lag(resultado) OVER (ORDER BY data) AS ant,
                          lag(resultado, 2) OVER (ORDER BY data) AS ant2
                   FROM partidas p WHERE {PERIODO})
        SELECT count(*) FILTER (WHERE ant = 'vitoria') AS n_vitoria,
               round(100 * avg((resultado = 'vitoria')::int) FILTER (WHERE ant = 'vitoria')) AS vit_vitoria,
               count(*) FILTER (WHERE ant = 'derrota') AS n_derrota,
               round(100 * avg((resultado = 'vitoria')::int) FILTER (WHERE ant = 'derrota')) AS vit_derrota,
               count(*) FILTER (WHERE ant = 'derrota' AND ant2 = 'derrota') AS n_2derrotas,
               round(100 * avg((resultado = 'vitoria')::int)
                     FILTER (WHERE ant = 'derrota' AND ant2 = 'derrota')) AS vit_2derrotas
        FROM o"""),
    "horario": (False, f"""
        SELECT faixa, ordem, count(*) AS n, round(100 * avg((resultado = 'vitoria')::int)) AS vit,
               round(avg(precisao), 1) AS prec
        FROM (SELECT CASE WHEN h < 6 THEN 'Madrugada' WHEN h < 12 THEN 'Manhã'
                          WHEN h < 18 THEN 'Tarde' ELSE 'Noite' END AS faixa,
                     CASE WHEN h < 6 THEN 1 WHEN h < 12 THEN 2 WHEN h < 18 THEN 3 ELSE 4 END AS ordem,
                     resultado, precisao
              FROM (SELECT extract(hour FROM p.data AT TIME ZONE 'America/Sao_Paulo') AS h,
                           resultado, precisao FROM partidas p WHERE {PERIODO}) x) y
        GROUP BY faixa, ordem ORDER BY ordem"""),
    "piores": (False, f"""
        SELECT e.lance_jogado, e.melhor_lance, e.fase, e.perda, e.lance_n, e.relogio,
               p.url, p.data, p.cor, p.adversario, p.abertura_familia
        FROM erros e JOIN partidas p ON p.url = e.partida_url
        WHERE {PERIODO} ORDER BY e.perda DESC LIMIT 5"""),
    "aberturas": (False, f"""
        SELECT abertura_familia AS familia, cor, count(*) AS n,
               round(100 * avg((resultado = 'vitoria')::int)) AS vit, round(avg(precisao), 1) AS prec,
               round(avg(erros_graves), 1) AS graves
        FROM partidas p WHERE {PERIODO} GROUP BY 1, 2 ORDER BY 3 DESC"""),
    "treino": (True, """
        SELECT count(*) AS tentativas, count(*) FILTER (WHERE acertou) AS acertos,
               count(DISTINCT erro_id) AS puzzles FROM tentativas"""),
    "treino_dias": (False, """
        SELECT to_char((quando AT TIME ZONE 'America/Sao_Paulo')::date, 'YYYY-MM-DD') AS dia,
               count(*) AS feitos, count(*) FILTER (WHERE acertou) AS acertos
        FROM tentativas WHERE quando >= now() - interval '120 days'
        GROUP BY 1 ORDER BY 1 DESC"""),
}


def painel(dias):
    saida = {"dias": dias}
    with psycopg.connect(DATABASE_URL, row_factory=dict_row) as con, con.cursor() as cur:
        for nome, (um, sql) in CONSULTAS_PAINEL.items():
            cur.execute(sql, {"dias": dias} if "%(dias)s" in sql else None)
            saida[nome] = cur.fetchone() if um else cur.fetchall()
    return saida


# ---------------- Armadilhas ----------------
def progresso_armadilhas():
    return consultar("SELECT id, tentativas, sem_erro, ultima FROM armadilhas_progresso")


def salvar_progresso(id_, sem_erro):
    consultar("""
        INSERT INTO armadilhas_progresso (id, tentativas, sem_erro, ultima)
        VALUES (%s, 1, %s, now())
        ON CONFLICT (id) DO UPDATE SET tentativas = armadilhas_progresso.tentativas + 1,
            sem_erro = armadilhas_progresso.sem_erro + EXCLUDED.sem_erro, ultima = now()
    """, (id_, int(sem_erro)), escrever=True)


# ---------------- Servidor ----------------
class Handler(BaseHTTPRequestHandler):
    def _json(self, dados, status=200):
        corpo = json.dumps(dados, ensure_ascii=False, default=str).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(corpo)))
        self.end_headers()
        self.wfile.write(corpo)

    def _corpo(self):
        tamanho = int(self.headers.get("Content-Length", 0))
        return json.loads(self.rfile.read(tamanho) or b"{}")

    def do_GET(self):
        caminho = self.path.split("?")[0].split("#")[0]
        try:
            if caminho in ARQUIVOS:
                nome, tipo = ARQUIVOS[caminho]
                corpo = (WEB / nome).read_bytes()
                self.send_response(200)
                self.send_header("Content-Type", f"{tipo}; charset=utf-8" if tipo.startswith(("text", "application")) else tipo)
                self.send_header("Content-Length", str(len(corpo)))
                self.send_header("Cache-Control", "no-cache")
                self.end_headers()
                self.wfile.write(corpo)
            elif arquivo_estatico(caminho):
                alvo, tipo = arquivo_estatico(caminho)
                corpo = alvo.read_bytes()
                self.send_response(200)
                self.send_header("Content-Type", tipo)
                self.send_header("Content-Length", str(len(corpo)))
                self.send_header("Cache-Control", "max-age=3600")
                self.end_headers()
                self.wfile.write(corpo)
            elif caminho == "/api/proximo":
                self._json({"puzzle": proximo_puzzle(), "resumo": resumo()})
            elif caminho == "/api/resumo":
                self._json(resumo())
            elif caminho == "/api/painel":
                try:
                    dias = int(self.path.split("dias=")[1].split("&")[0]) if "dias=" in self.path else 7
                except ValueError:
                    dias = 7
                self._json(painel(max(1, min(dias, 3650))))
            elif caminho == "/api/armadilhas/progresso":
                self._json(progresso_armadilhas())
            else:
                self._json({"erro": "não encontrado"}, 404)
        except Exception as e:
            print("Erro:", e)
            self._json({"erro": str(e)}, 500)

    def do_POST(self):
        caminho = self.path.split("?")[0]
        try:
            if caminho == "/api/resposta":
                d = self._corpo()
                dias = registrar(int(d["erro_id"]), bool(d["acertou"]), bool(d.get("usou_dica")))
                self._json({"volta_em_dias": dias, "resumo": resumo()})
            elif caminho == "/api/armadilhas/progresso":
                d = self._corpo()
                salvar_progresso(str(d["id"])[:80], bool(d.get("sem_erro")))
                self._json({"ok": True})
            else:
                self._json({"erro": "não encontrado"}, 404)
        except Exception as e:
            print("Erro:", e)
            self._json({"erro": str(e)}, 500)

    def log_message(self, *args):
        pass  # sem poluir o terminal


if __name__ == "__main__":
    if chess:
        from preparar_armadilhas import preparar
        prontas, avisos = preparar()
        for a in avisos:
            print("Aviso:", a)
        print(f"{len(prontas)} armadilhas e linhas carregadas")
    endereco = f"http://localhost:{PORTA}"
    try:
        servidor = ThreadingHTTPServer(("127.0.0.1", PORTA), Handler)
    except OSError:
        print(f"A porta {PORTA} já está em uso. Feche o outro servidor (ou o terminal antigo) e tente de novo.")
        sys.exit(1)
    print(f"Philidor rodando em {endereco}  (Ctrl+C para parar)")
    webbrowser.open(endereco)
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        print("\nAté a próxima!")
