"""
Philidor - Treino no navegador (versão local)

Sobe um servidorzinho no seu PC que mostra os puzzles feitos dos seus
próprios erros, lendo e gravando no banco Neon.

Como rodar (na pasta do projeto):  py web/servidor.py
Ele abre sozinho o navegador em http://localhost:8000
Para parar: Ctrl+C no terminal.
"""

import json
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
ARQUIVOS = {  # endereço -> (arquivo, tipo)
    "/": ("inicio.html", "text/html"),
    "/treino": ("index.html", "text/html"),
    "/armadilhas": ("armadilhas.html", "text/html"),
    "/erros": ("erros.html", "text/html"),
    "/aberturas": ("aberturas.html", "text/html"),
    "/comum.js": ("comum.js", "text/javascript"),
    "/estilo.css": ("estilo.css", "text/css"),
}
PORTA = 8000
HOJE = "(now() AT TIME ZONE 'America/Sao_Paulo')::date"


def ler_env():
    env = RAIZ / ".env"
    if env.exists():
        for linha in env.read_text(encoding="utf-8").splitlines():
            if linha.strip().startswith("DATABASE_URL="):
                return linha.split("=", 1)[1].strip().strip('"').strip("'")
    print("Não achei DATABASE_URL no arquivo .env da pasta do projeto.")
    sys.exit(1)


DATABASE_URL = ler_env()


def consultar(sql, params=(), um=False, escrever=False):
    with psycopg.connect(DATABASE_URL, row_factory=dict_row) as con, con.cursor() as cur:
        cur.execute(sql, params)
        if escrever and cur.description is None:
            return None
        return cur.fetchone() if um else cur.fetchall()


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
    p = _buscar_puzzle()
    if p:
        p["legais"], p["capturas"] = lances_legais(p["fen"])
    return p


def _buscar_puzzle():
    return consultar(f"""
        SELECT e.id, e.fen, e.tipo, e.lance_jogado, e.melhor_lance, e.melhor_uci, e.cor,
               e.fase, e.lance_n, e.perda, e.relogio,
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


def registrar(erro_id, acertou, usou_dica):
    atual = consultar("SELECT intervalo_dias FROM treino WHERE erro_id = %s", (erro_id,), um=True)
    if not atual:
        return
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


# ---------------- Painel (Início, Erros, Aberturas) ----------------
def painel(dias):
    periodo = "p.data >= now() - make_interval(days => %(dias)s)"
    with psycopg.connect(DATABASE_URL, row_factory=dict_row) as con, con.cursor() as _cur:
        def q(sql, um=False):
            _cur.execute(sql, {"dias": dias} if "%(dias)s" in sql else None)
            return _cur.fetchone() if um else _cur.fetchall()

        geral = q(f"""
            SELECT count(*) AS partidas,
                   count(*) FILTER (WHERE resultado = 'vitoria') AS vitorias,
                   count(*) FILTER (WHERE resultado = 'derrota') AS derrotas,
                   count(*) FILTER (WHERE resultado = 'empate') AS empates,
                   round(avg(precisao), 1) AS precisao,
                   round(avg(erros_graves), 1) AS graves_por_partida
            FROM partidas p WHERE {periodo}""", um=True)
        por_cor = q(f"""
            SELECT cor, count(*) AS n, round(100 * avg((resultado = 'vitoria')::int)) AS vit,
                   round(avg(precisao), 1) AS prec
            FROM partidas p WHERE {periodo} GROUP BY cor""")
        rating_atual = q("SELECT meu_rating, data FROM partidas p WHERE ritmo = 'blitz' ORDER BY data DESC LIMIT 1", um=True)
        rating_inicio = q(f"SELECT meu_rating FROM partidas p WHERE ritmo = 'blitz' AND {periodo} ORDER BY data ASC LIMIT 1", um=True)
        por_dia = q(f"""
            SELECT (p.data AT TIME ZONE 'America/Sao_Paulo')::date AS dia, count(*) AS n,
                   round(avg(precisao), 1) AS prec, round(100 * avg((resultado = 'vitoria')::int)) AS vit
            FROM partidas p WHERE {periodo} GROUP BY 1 ORDER BY 1""")
        fases = q(f"""
            SELECT l.fase, round(avg(l.precisao), 1) AS prec,
                   count(*) FILTER (WHERE l.tipo = 'erro grave') AS graves, count(*) AS lances
            FROM lances l JOIN partidas p ON p.url = l.partida_url WHERE {periodo} GROUP BY 1""")
        relogio = q(f"""
            SELECT l.pouco_tempo, count(*) AS lances, count(*) FILTER (WHERE l.tipo = 'erro grave') AS graves
            FROM lances l JOIN partidas p ON p.url = l.partida_url WHERE {periodo} GROUP BY 1""")
        tilt = q(f"""
            WITH o AS (SELECT resultado, lag(resultado) OVER (ORDER BY data) AS ant,
                              lag(resultado, 2) OVER (ORDER BY data) AS ant2
                       FROM partidas p WHERE {periodo})
            SELECT count(*) FILTER (WHERE ant = 'vitoria') AS n_vitoria,
                   round(100 * avg((resultado = 'vitoria')::int) FILTER (WHERE ant = 'vitoria')) AS vit_vitoria,
                   count(*) FILTER (WHERE ant = 'derrota') AS n_derrota,
                   round(100 * avg((resultado = 'vitoria')::int) FILTER (WHERE ant = 'derrota')) AS vit_derrota,
                   count(*) FILTER (WHERE ant = 'derrota' AND ant2 = 'derrota') AS n_2derrotas,
                   round(100 * avg((resultado = 'vitoria')::int)
                         FILTER (WHERE ant = 'derrota' AND ant2 = 'derrota')) AS vit_2derrotas
            FROM o""", um=True)
        horario = q(f"""
            SELECT faixa, ordem, count(*) AS n, round(100 * avg((resultado = 'vitoria')::int)) AS vit,
                   round(avg(precisao), 1) AS prec
            FROM (SELECT CASE WHEN h < 6 THEN 'Madrugada' WHEN h < 12 THEN 'Manhã'
                              WHEN h < 18 THEN 'Tarde' ELSE 'Noite' END AS faixa,
                         CASE WHEN h < 6 THEN 1 WHEN h < 12 THEN 2 WHEN h < 18 THEN 3 ELSE 4 END AS ordem,
                         resultado, precisao
                  FROM (SELECT extract(hour FROM p.data AT TIME ZONE 'America/Sao_Paulo') AS h,
                               resultado, precisao FROM partidas p WHERE {periodo}) x) y
            GROUP BY faixa, ordem ORDER BY ordem""")
        piores = q(f"""
            SELECT e.lance_jogado, e.melhor_lance, e.fase, e.perda, e.lance_n, e.relogio,
                   p.url, p.data, p.cor, p.adversario, p.abertura_familia
            FROM erros e JOIN partidas p ON p.url = e.partida_url
            WHERE {periodo} ORDER BY e.perda DESC LIMIT 5""")
        aberturas = q(f"""
            SELECT abertura_familia AS familia, cor, count(*) AS n,
                   round(100 * avg((resultado = 'vitoria')::int)) AS vit, round(avg(precisao), 1) AS prec,
                   round(avg(erros_graves), 1) AS graves
            FROM partidas p WHERE {periodo} GROUP BY 1, 2 ORDER BY 3 DESC""")
        treino = q("""
            SELECT count(*) AS tentativas, count(*) FILTER (WHERE acertou) AS acertos,
                   count(DISTINCT erro_id) AS puzzles FROM tentativas""", um=True)
    return {"dias": dias, "geral": geral, "por_cor": por_cor, "rating_atual": rating_atual,
            "rating_inicio": rating_inicio, "por_dia": por_dia, "fases": fases, "relogio": relogio,
            "tilt": tilt, "horario": horario, "piores": piores, "aberturas": aberturas, "treino": treino}


# ---------------- Armadilhas ----------------
def em_portugues(san):
    return san.translate(str.maketrans({"N": "C", "Q": "D", "R": "T", "K": "R"}))


def preparar_armadilhas():
    """Confere cada armadilha com a biblioteca de xadrez e monta os passos."""
    dados = json.loads((WEB / "armadilhas.json").read_text(encoding="utf-8"))
    prontas = {}
    for a in dados:
        if not chess:
            break
        board = chess.Board()
        passos = []
        try:
            for k, san in enumerate(a["lances"]):
                lance = board.parse_san(san)
                legais = {}
                for m in board.legal_moves:
                    legais.setdefault(chess.square_name(m.from_square), []).append(
                        chess.square_name(m.to_square))
                pt = em_portugues(board.san(lance))
                board.push(lance)
                passos.append({"uci": lance.uci(), "san": pt, "legais": legais,
                               "xeque": board.is_check()})
        except ValueError as e:
            print(f"  Aviso: armadilha '{a['id']}' tem um lance inválido no lance {k + 1} ({san}): {e}")
            continue
        prontas[a["id"]] = {**{c: v for c, v in a.items() if c != "lances"},
                            "fen_inicial": chess.STARTING_FEN, "passos": passos}
    return prontas


ARMADILHAS = preparar_armadilhas()


def lista_armadilhas():
    prog = {r["id"]: r for r in consultar("SELECT id, tentativas, sem_erro FROM armadilhas_progresso")}
    return [{"id": a["id"], "nome": a["nome"], "abertura": a["abertura"], "lado": a["lado"],
             "nivel": a["nivel"], "tentativas": prog.get(a["id"], {}).get("tentativas", 0),
             "sem_erro": prog.get(a["id"], {}).get("sem_erro", 0)}
            for a in ARMADILHAS.values()]


def salvar_progresso(id_, sem_erro):
    consultar("""
        INSERT INTO armadilhas_progresso (id, tentativas, sem_erro, ultima)
        VALUES (%s, 1, %s, now())
        ON CONFLICT (id) DO UPDATE SET tentativas = armadilhas_progresso.tentativas + 1,
            sem_erro = armadilhas_progresso.sem_erro + EXCLUDED.sem_erro, ultima = now()
    """, (id_, int(sem_erro)), escrever=True)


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


class Handler(BaseHTTPRequestHandler):
    def _json(self, dados, status=200):
        corpo = json.dumps(dados, ensure_ascii=False, default=str).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(corpo)))
        self.end_headers()
        self.wfile.write(corpo)

    def do_GET(self):
        try:
            caminho = self.path.split("?")[0].split("#")[0]
            if caminho in ARQUIVOS:
                nome, tipo = ARQUIVOS[caminho]
                corpo = (WEB / nome).read_bytes()
                self.send_response(200)
                self.send_header("Content-Type", f"{tipo}; charset=utf-8")
                self.send_header("Content-Length", str(len(corpo)))
                self.send_header("Cache-Control", "no-cache")
                self.end_headers()
                self.wfile.write(corpo)
            elif caminho == "/api/painel":
                try:
                    dias = int(self.path.split("dias=")[1].split("&")[0]) if "dias=" in self.path else 7
                except ValueError:
                    dias = 7
                self._json(painel(max(1, min(dias, 3650))))
            elif caminho == "/api/armadilhas":
                self._json(lista_armadilhas())
            elif caminho.startswith("/api/armadilhas/"):
                a = ARMADILHAS.get(caminho.rsplit("/", 1)[1])
                self._json(a if a else {"erro": "armadilha não encontrada"}, 200 if a else 404)
            elif self.path == "/api/proximo":
                self._json({"puzzle": proximo_puzzle(), "resumo": resumo()})
            elif self.path == "/api/resumo":
                self._json(resumo())
            else:
                self._json({"erro": "não encontrado"}, 404)
        except Exception as e:
            print("Erro:", e)
            self._json({"erro": str(e)}, 500)

    def do_POST(self):
        try:
            if self.path == "/api/armadilhas/progresso":
                tamanho = int(self.headers.get("Content-Length", 0))
                dados = json.loads(self.rfile.read(tamanho) or b"{}")
                if dados.get("id") in ARMADILHAS:
                    salvar_progresso(dados["id"], bool(dados.get("sem_erro")))
                self._json({"ok": True})
            elif self.path == "/api/resposta":
                tamanho = int(self.headers.get("Content-Length", 0))
                dados = json.loads(self.rfile.read(tamanho) or b"{}")
                dias = registrar(int(dados["erro_id"]), bool(dados["acertou"]),
                                 bool(dados.get("usou_dica")))
                self._json({"volta_em_dias": dias, "resumo": resumo()})
            else:
                self._json({"erro": "não encontrado"}, 404)
        except Exception as e:
            print("Erro:", e)
            self._json({"erro": str(e)}, 500)

    def log_message(self, *args):
        pass  # sem poluir o terminal


if __name__ == "__main__":
    endereco = f"http://localhost:{PORTA}"
    try:
        servidor = ThreadingHTTPServer(("127.0.0.1", PORTA), Handler)
    except OSError:
        print(f"A porta {PORTA} já está em uso. Feche o outro servidor (ou o terminal antigo) e tente de novo.")
        sys.exit(1)
    print(f"Philidor rodando em {endereco}  (Ctrl+C para parar)")
    print(f"{len(ARMADILHAS)} armadilhas carregadas")
    webbrowser.open(endereco)
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        print("\nAté a próxima!")
