"""
Philidor - Etapa 3: salvar as partidas analisadas no banco (Neon)

Lê dados/partidas_semana.json (etapa 1) e dados/analise_semana.json (etapa 2)
e guarda tudo no banco. Pode rodar quantas vezes quiser: partidas repetidas
são atualizadas, não duplicadas. Cada erro novo vira um puzzle de treino.

Como rodar (na pasta do projeto):  py banco/salvar_no_banco.py
Precisa do arquivo .env com DATABASE_URL (veja .env.exemplo).
"""

import json
import os
import re
import sys
from pathlib import Path

try:
    import psycopg
except ImportError:
    print("Falta a biblioteca do banco. Rode:  py -m pip install -r requirements.txt")
    sys.exit(1)

try:
    import chess
except ImportError:
    chess = None

RAIZ = Path(__file__).resolve().parent.parent
DADOS = RAIZ / "dados"


def ler_env():
    if os.environ.get("DATABASE_URL"):
        return os.environ["DATABASE_URL"]
    env = RAIZ / ".env"
    if not env.exists():
        print("Não achei o arquivo .env na pasta do projeto.")
        print("Crie um arquivo chamado .env com a linha:  DATABASE_URL=postgresql://...")
        sys.exit(1)
    valores = {}
    for linha in env.read_text(encoding="utf-8").splitlines():
        linha = linha.strip()
        if linha and not linha.startswith("#") and "=" in linha:
            chave, valor = linha.split("=", 1)
            valores[chave.strip()] = valor.strip().strip('"').strip("'")
    if not valores.get("DATABASE_URL"):
        print("O .env existe, mas não tem DATABASE_URL.")
        sys.exit(1)
    return valores["DATABASE_URL"]


def familia(nome):
    """'French Defense Exchange Variation 3...exd5' -> 'French Defense'"""
    if not nome:
        return None
    nome = nome.replace("Giuoco Piano Game", "Italian Game").replace("Giuoco Piano", "Italian Game")
    m = re.match(r"^(.*?\b(?:Defense|Opening|Game|Gambit|Countergambit|Attack|System))\b", nome)
    if m:
        return m.group(1)
    return " ".join(nome.split()[:2])


def uci_do_melhor(fen, melhor_pt):
    """Converte o melhor lance (em português) para o formato e2e4, usado no treino."""
    if not (chess and fen and melhor_pt):
        return None
    ingles = melhor_pt.translate(str.maketrans({"C": "N", "D": "Q", "T": "R", "R": "K"}))
    try:
        return chess.Board(fen).parse_san(ingles).uci()
    except ValueError:
        return None


def lances_legais(fen):
    """Casas disponíveis de cada peça e lances de captura (usados pelo app publicado)."""
    board = chess.Board(fen)
    legais, capturas = {}, []
    for m in board.legal_moves:
        de, para = chess.square_name(m.from_square), chess.square_name(m.to_square)
        if para not in legais.setdefault(de, []):
            legais[de].append(para)
        if board.is_capture(m):
            capturas.append(de + para)
    return legais, capturas


def completar_legais(cur):
    """Preenche as casas disponíveis dos puzzles que ainda não têm."""
    if not chess:
        return 0
    cur.execute("SELECT id, fen FROM erros WHERE legais IS NULL")
    faltando = cur.fetchall()
    linhas = []
    for id_, fen in faltando:
        legais, capturas = lances_legais(fen)
        linhas.append((json.dumps(legais), json.dumps(capturas), id_))
    if linhas:
        cur.executemany("UPDATE erros SET legais = %s, capturas = %s WHERE id = %s", linhas)
    return len(faltando)


def main():
    url_banco = ler_env()
    arq_partidas = DADOS / "partidas_semana.json"
    arq_analise = DADOS / "analise_semana.json"
    if not arq_analise.exists():
        print("Não achei dados/analise_semana.json. Rode antes: py analise/analisar.py")
        sys.exit(1)

    brutas = {p["url"]: p for p in json.loads(arq_partidas.read_text(encoding="utf-8"))}
    analises = json.loads(arq_analise.read_text(encoding="utf-8"))
    if not analises:
        print("Nenhuma partida nova para salvar.")
    novos_puzzles = 0

    with psycopg.connect(url_banco) as con, con.cursor() as cur:
        print(f"Enviando {len(analises)} partidas para o banco...")
        for i, a in enumerate(analises, 1):
            if i % 25 == 0 or i == len(analises):
                print(f"  {i}/{len(analises)}")
            p = brutas.get(a["url"], {})
            lances = a.get("lances", [])
            cont = lambda t: sum(1 for l in lances if l.get("tipo") == t)
            cur.execute("""
                INSERT INTO partidas (url, site, data, ritmo, controle, cor, resultado,
                    como_terminou, meu_rating, adversario, rating_adversario, abertura,
                    abertura_familia, precisao, erros_graves, erros, imprecisoes, pgn)
                VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                ON CONFLICT (url) DO UPDATE SET
                    precisao = EXCLUDED.precisao, erros_graves = EXCLUDED.erros_graves,
                    erros = EXCLUDED.erros, imprecisoes = EXCLUDED.imprecisoes,
                    abertura_familia = EXCLUDED.abertura_familia, analisada_em = now()
            """, (a["url"], p.get("site", "chess.com"), a["data"], p.get("ritmo"),
                  p.get("controle"), a["cor"], a["resultado"], p.get("como_terminou"),
                  a.get("meu_rating"), p.get("adversario"), p.get("rating_adversario"),
                  a.get("abertura"), familia(a.get("abertura")), a.get("precisao"),
                  cont("erro grave"), cont("erro"), cont("imprecisão"), p.get("pgn")))

            cur.execute("DELETE FROM lances WHERE partida_url = %s", (a["url"],))
            cur.executemany("""
                INSERT INTO lances (partida_url, ordem, precisao, fase, pouco_tempo, tipo)
                VALUES (%s,%s,%s,%s,%s,%s)
            """, [(a["url"], i, round(l["precisao"], 1), l["fase"], l["pouco_tempo"], l["tipo"])
                  for i, l in enumerate(lances, 1)])

            for e in a.get("erros", []):
                uci = e.get("melhor_uci") or uci_do_melhor(e["fen"], e.get("melhor_lance"))
                cur.execute("""
                    INSERT INTO erros (partida_url, tipo, fen, lance_jogado, melhor_lance,
                        melhor_uci, perda, fase, relogio, lance_n, cor)
                    VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                    ON CONFLICT (partida_url, fen) DO NOTHING
                    RETURNING id
                """, (a["url"], e["tipo"], e["fen"], e.get("lance_jogado"),
                      e.get("melhor_lance"), uci, e.get("perda"), e.get("fase"),
                      e.get("relogio"), e.get("lance_n"), e.get("cor")))
                novo = cur.fetchone()
                if novo and uci:
                    cur.execute("INSERT INTO treino (erro_id) VALUES (%s) ON CONFLICT DO NOTHING",
                                (novo[0],))
                    novos_puzzles += 1
        completados = completar_legais(cur)
        if completados:
            print(f"Casas disponíveis preenchidas em {completados} puzzles")
        con.commit()

        cur.execute("SELECT count(*), round(avg(precisao), 1), min(data)::date, max(data)::date FROM partidas")
        total, prec, de, ate = cur.fetchone()
        cur.execute("SELECT count(*) FROM treino WHERE proxima_revisao <= (now() AT TIME ZONE 'America/Sao_Paulo')::date")
        para_hoje = cur.fetchone()[0]
        cur.execute("""
            SELECT abertura_familia, cor, count(*),
                   round(100.0 * avg((resultado = 'vitoria')::int)) AS vit
            FROM partidas GROUP BY 1, 2 HAVING count(*) >= 3 ORDER BY 3 DESC LIMIT 10
        """)
        aberturas = cur.fetchall()

    print(f"\nBanco atualizado: {len(analises)} partidas enviadas, {novos_puzzles} puzzles novos.")
    print(f"No banco: {total} partidas de {de:%d/%m} a {ate:%d/%m} | precisão média {prec}%")
    print(f"Puzzles para treinar hoje: {para_hoje}")
    print("\nAberturas (agrupadas por família, mín. 3 partidas):")
    for fam, cor, n, vit in aberturas:
        print(f"  {n:>3}x  {vit:>3}% vit.  de {cor:<7}  {fam}")


if __name__ == "__main__":
    main()
