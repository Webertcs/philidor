"""
Philidor - Etapa 2: análise das partidas com o Stockfish

Lê dados/partidas_semana.json (da etapa 1), analisa cada lance seu com o
Stockfish e mostra: precisão, erros por fase, erros com pouco tempo, efeito
"tilt" (como você joga depois de perder) e desempenho por horário.

Como rodar (na pasta do projeto):  py analise/analisar.py
Resultado:  dados/analise_semana.json + relatório na tela

Pode interromper com Ctrl+C: as partidas já analisadas ficam guardadas e,
ao rodar de novo, ele continua de onde parou.
"""

import io
import json
import math
import os
import shutil
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

try:
    import chess
    import chess.engine
    import chess.pgn
except ImportError:
    print("Falta a biblioteca python-chess. Rode:  py -m pip install chess")
    sys.exit(1)

# ---------------- Configuração ----------------
RAIZ = Path(__file__).resolve().parent.parent
DADOS = RAIZ / "dados"
ENTRADA = DADOS / "partidas_semana.json"
SAIDA = DADOS / "analise_semana.json"
CACHE = DADOS / "cache_analise.json"

RITMOS = {"blitz"}          # quais ritmos analisar
PROFUNDIDADE = 12           # profundidade do Stockfish (maior = mais preciso e mais lento)
POUCO_TEMPO = 20            # segundos no relógio para contar como "pouco tempo"
FUSO = timezone(timedelta(hours=-3))  # horário de Brasília

# Perda de chance de vitória (em pontos percentuais) para classificar o lance
LIMITE_IMPRECISAO = 5
LIMITE_ERRO = 10
LIMITE_ERRO_GRAVE = 15

VALOR = {chess.KNIGHT: 3, chess.BISHOP: 3, chess.ROOK: 5, chess.QUEEN: 9}


# ---------------- Stockfish ----------------
def achar_stockfish():
    caminho = os.environ.get("STOCKFISH")
    if caminho and Path(caminho).exists():
        return caminho
    no_sistema = shutil.which("stockfish")
    if no_sistema:
        return no_sistema
    pasta = RAIZ / "engine"
    if pasta.exists():
        candidatos = sorted(pasta.glob("**/stockfish*.exe")) or sorted(
            p for p in pasta.glob("**/stockfish*") if p.is_file() and p.suffix == "")
        if candidatos:
            return str(candidatos[0])
    print("Não achei o Stockfish.")
    print("Baixe em https://stockfishchess.org/download/ (Windows), extraia o zip")
    print(f"e coloque a pasta dentro de: {pasta}")
    sys.exit(1)


# ---------------- Matemática da precisão ----------------
# Mesma ideia usada pelo Lichess: avaliação -> chance de vitória -> precisão do lance
def chance_vitoria(cp):
    cp = max(-1000, min(1000, cp))
    return 50 + 50 * (2 / (1 + math.exp(-0.00368208 * cp)) - 1)


def precisao_lance(antes, depois):
    if depois >= antes:
        return 100.0
    p = 103.1668 * math.exp(-0.04354 * (antes - depois)) - 3.1669
    return max(0.0, min(100.0, p))


def precisao_partida(lista):
    if not lista:
        return None
    media = sum(lista) / len(lista)
    harmonica = len(lista) / sum(1 / max(p, 1) for p in lista)
    return round((media + harmonica) / 2, 1)


def fase(board):
    material = sum(VALOR.get(p.piece_type, 0) for p in board.piece_map().values())
    if material <= 26:
        return "final"
    if board.fullmove_number <= 12:
        return "abertura"
    return "meio-jogo"


def em_portugues(san):
    """Nxe5 -> Cxe5, Qd8 -> Dd8, Rf1 -> Tf1, Kg2 -> Rg2."""
    if not san:
        return san
    return san.translate(str.maketrans({"N": "C", "Q": "D", "R": "T", "K": "R"}))


def tempo_inicial(controle):
    try:
        return float(str(controle).split("+")[0])
    except (ValueError, TypeError):
        return None


def avaliar(engine, board):
    """Avaliação em centipeões do ponto de vista das BRANCAS + melhor lance."""
    if board.is_checkmate():
        return (-10000 if board.turn == chess.WHITE else 10000), None
    if board.is_game_over():
        return 0, None
    info = engine.analyse(board, chess.engine.Limit(depth=PROFUNDIDADE))
    cp = info["score"].pov(chess.WHITE).score(mate_score=10000)
    pv = info.get("pv") or [None]
    return cp, pv[0]


# ---------------- Análise de uma partida ----------------
def analisar_partida(engine, p):
    jogo = chess.pgn.read_game(io.StringIO(p["pgn"]))
    if jogo is None:
        return None
    minha_cor = chess.WHITE if p["cor"] == "brancas" else chess.BLACK
    relogio = {chess.WHITE: tempo_inicial(p.get("controle")),
               chess.BLACK: tempo_inicial(p.get("controle"))}

    board = jogo.board()
    aval, melhor = avaliar(engine, board)
    lances, erros = [], []

    for node in jogo.mainline():
        lance = node.move
        cor = board.turn
        meu = cor == minha_cor
        fase_lance = fase(board)
        relogio_antes = relogio[cor]
        fen_antes = board.fen()
        san = em_portugues(board.san(lance))
        melhor_san = (em_portugues(board.san(melhor))
                      if (melhor and meu and melhor in board.legal_moves) else None)

        board.push(lance)
        aval_depois, melhor_depois = avaliar(engine, board)
        if node.clock() is not None:
            relogio[cor] = node.clock()

        if meu:
            sinal = 1 if minha_cor == chess.WHITE else -1
            antes = chance_vitoria(sinal * aval)
            depois = chance_vitoria(sinal * aval_depois)
            perda = max(0.0, antes - depois)
            pouco_tempo = relogio_antes is not None and relogio_antes < POUCO_TEMPO
            if perda >= LIMITE_ERRO_GRAVE:
                tipo = "erro grave"
            elif perda >= LIMITE_ERRO:
                tipo = "erro"
            elif perda >= LIMITE_IMPRECISAO:
                tipo = "imprecisão"
            else:
                tipo = None
            lances.append({"precisao": precisao_lance(antes, depois), "fase": fase_lance,
                           "pouco_tempo": pouco_tempo, "tipo": tipo})
            if tipo in ("erro", "erro grave"):
                erros.append({
                    "tipo": tipo, "fen": fen_antes, "lance_jogado": san,
                    "melhor_lance": melhor_san,
                    "melhor_uci": melhor.uci() if melhor_san else None,
                    "perda": round(perda, 1),
                    "fase": fase_lance, "relogio": relogio_antes,
                    "lance_n": board.fullmove_number if minha_cor == chess.WHITE
                               else board.fullmove_number - 1,
                    "url": p["url"], "cor": p["cor"],
                })
        aval, melhor = aval_depois, melhor_depois

    return {
        "url": p["url"], "data": p["data"], "cor": p["cor"],
        "resultado": p["resultado"], "abertura": p["abertura"],
        "meu_rating": p.get("meu_rating"),
        "precisao": precisao_partida([l["precisao"] for l in lances]),
        "lances": lances, "erros": erros,
    }


# ---------------- Relatório ----------------
def pct(a, b):
    return f"{100 * a / b:.0f}%" if b else "-"


def media(xs):
    xs = [x for x in xs if x is not None]
    return f"{sum(xs) / len(xs):.1f}%" if xs else "-"


def relatorio(analises):
    n = len(analises)
    print(f"\n================ PHILIDOR · {n} partidas analisadas ================")

    print(f"\nPrecisão média: {media(a['precisao'] for a in analises)}")
    for cor in ("brancas", "pretas"):
        print(f"  De {cor}: {media(a['precisao'] for a in analises if a['cor'] == cor)}")
    for res, nome in (("vitoria", "vitórias"), ("derrota", "derrotas")):
        print(f"  Nas {nome}: {media(a['precisao'] for a in analises if a['resultado'] == res)}")

    todos = [l for a in analises for l in a["lances"]]
    graves = [l for l in todos if l["tipo"] == "erro grave"]
    print(f"\nErros graves: {len(graves)} ({len(graves) / n:.1f} por partida)")
    print(f"Erros: {sum(l['tipo'] == 'erro' for l in todos)} | "
          f"Imprecisões: {sum(l['tipo'] == 'imprecisão' for l in todos)}")

    print("\nPor fase da partida:")
    for f in ("abertura", "meio-jogo", "final"):
        lf = [l for l in todos if l["fase"] == f]
        g = sum(l["tipo"] == "erro grave" for l in lf)
        print(f"  {f:<10} precisão {media(l['precisao'] for l in lf):>6} | "
              f"{g} erros graves ({pct(g, len(graves))} do total)")

    com = [l for l in todos if l["pouco_tempo"]]
    sem = [l for l in todos if not l["pouco_tempo"]]
    gc = sum(l["tipo"] == "erro grave" for l in com)
    gs = sum(l["tipo"] == "erro grave" for l in sem)
    print(f"\nRelógio (menos de {POUCO_TEMPO}s):")
    print(f"  Com tempo:   1 erro grave a cada {len(sem) / gs:.0f} lances" if gs else "  Com tempo:   nenhum erro grave")
    print(f"  Pouco tempo: 1 erro grave a cada {len(com) / gc:.0f} lances" if gc else "  Pouco tempo: nenhum erro grave")
    print(f"  {pct(gc, len(graves))} dos seus erros graves foram com pouco tempo")

    # Tilt: como você joga depois de perder
    ordem = sorted(analises, key=lambda a: a["data"])
    apos = {"vitoria": [], "derrota": [], "2 derrotas seguidas": []}
    rotulo = {"vitoria": "uma vitória", "derrota": "uma derrota", "2 derrotas seguidas": "2 derrotas seguidas"}
    for i in range(1, len(ordem)):
        ant = ordem[i - 1]["resultado"]
        if ant in apos:
            apos[ant].append(ordem[i])
        if i >= 2 and ant == "derrota" and ordem[i - 2]["resultado"] == "derrota":
            apos["2 derrotas seguidas"].append(ordem[i])
    print("\nDepois de cada resultado (efeito tilt):")
    for k, ps in apos.items():
        v = sum(p["resultado"] == "vitoria" for p in ps)
        print(f"  Depois de {rotulo[k]:<19} {len(ps):>3} partidas | {pct(v, len(ps)):>4} de vitórias | "
              f"precisão {media(p['precisao'] for p in ps)}")

    print("\nPor horário:")
    faixas = [("Madrugada (0h-6h)", 0, 6), ("Manhã (6h-12h)", 6, 12),
              ("Tarde (12h-18h)", 12, 18), ("Noite (18h-24h)", 18, 24)]
    for nome, ini, fim in faixas:
        ps = [a for a in analises
              if ini <= datetime.fromisoformat(a["data"]).astimezone(FUSO).hour < fim]
        v = sum(p["resultado"] == "vitoria" for p in ps)
        print(f"  {nome:<18} {len(ps):>3} partidas | {pct(v, len(ps)):>4} de vitórias | "
              f"precisão {media(p['precisao'] for p in ps)}")

    piores = sorted((e for a in analises for e in a["erros"]), key=lambda e: -e["perda"])[:5]
    print("\nSeus 5 piores lances da semana:")
    for e in piores:
        melhor = f" (melhor: {e['melhor_lance']})" if e["melhor_lance"] else ""
        rel = f", {e['relogio']:.0f}s no relógio" if e["relogio"] is not None else ""
        print(f"  Lance {e['lance_n']}: {e['lance_jogado']}{melhor} | {e['fase']}{rel}")
        print(f"     {e['url']}")


# ---------------- Partidas que já estão no banco ----------------
def urls_no_banco():
    """Partidas já analisadas e salvas no Neon, para não analisar de novo (usado na atualização automática)."""
    url = os.environ.get("DATABASE_URL")
    if not url and (RAIZ / ".env").exists():
        for linha in (RAIZ / ".env").read_text(encoding="utf-8").splitlines():
            if linha.strip().startswith("DATABASE_URL="):
                url = linha.split("=", 1)[1].strip().strip('"').strip("'")
    if not url:
        return set()
    try:
        import psycopg
        with psycopg.connect(url) as con, con.cursor() as cur:
            cur.execute("SELECT url FROM partidas WHERE data >= now() - interval '30 days'")
            return {r[0] for r in cur.fetchall()}
    except Exception as e:
        print(f"(não consegui consultar o banco, vou analisar tudo: {e})")
        return set()


# ---------------- Principal ----------------
def main():
    if not ENTRADA.exists():
        print("Não achei dados/partidas_semana.json. Rode antes: py coleta/baixar_partidas.py")
        sys.exit(1)
    partidas = [p for p in json.loads(ENTRADA.read_text(encoding="utf-8"))
                if p.get("ritmo") in RITMOS and p.get("pgn")]
    cache = json.loads(CACHE.read_text(encoding="utf-8")) if CACHE.exists() else {}
    no_banco = urls_no_banco()
    faltam = [p for p in partidas if p["url"] not in cache and p["url"] not in no_banco]
    print(f"{len(partidas)} partidas de {', '.join(RITMOS)} | "
          f"{len(partidas) - len(faltam)} já analisadas | {len(faltam)} para analisar")

    if faltam:
        engine = chess.engine.SimpleEngine.popen_uci(achar_stockfish())
        engine.configure({"Threads": max(1, (os.cpu_count() or 2) - 1), "Hash": 128})
        inicio = time.time()
        try:
            for i, p in enumerate(faltam, 1):
                r = analisar_partida(engine, p)
                if r:
                    cache[p["url"]] = r
                    CACHE.write_text(json.dumps(cache, ensure_ascii=False), encoding="utf-8")
                gasto = time.time() - inicio
                resta = gasto / i * (len(faltam) - i)
                prec = f"{r['precisao']}%" if r and r["precisao"] is not None else "-"
                print(f"  [{i}/{len(faltam)}] {p['resultado']:<8} precisão {prec:<6} "
                      f"| faltam ~{resta / 60:.0f} min")
        except KeyboardInterrupt:
            print("\nInterrompido. O que já foi analisado está salvo; rode de novo para continuar.")
        finally:
            engine.quit()

    analises = [cache[p["url"]] for p in partidas if p["url"] in cache]
    SAIDA.write_text(json.dumps(analises, ensure_ascii=False, indent=2), encoding="utf-8")
    if not analises:
        print("Nenhuma partida nova para analisar.")
        return
    relatorio(analises)
    print(f"\nSalvo em {SAIDA}")


if __name__ == "__main__":
    main()
