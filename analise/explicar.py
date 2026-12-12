"""
Philidor - explicação dos puzzles

Para cada erro salvo no banco que ainda não tem explicação, o Stockfish analisa:
  1. a posição antes do seu lance: qual é a melhor sequência (linha certa)
  2. a posição depois do seu lance: como o adversário teria punido (linha do erro)
e gera um texto curto em português, como:
  "Depois de Bxc5, o adversário responde dxc5 e você perde um bispo."
  "Com Cd2 a posição fica equilibrada (+0,3)."

Como rodar (na pasta do projeto):  py analise/explicar.py
Refazer todas as explicações:       py analise/explicar.py --refazer
Também roda sozinho na atualização automática (GitHub Actions).
"""

import json
import os
import sys
from pathlib import Path

try:
    import chess
    import chess.engine
    import psycopg
except ImportError:
    print("Faltam bibliotecas. Rode:  py -m pip install -r requirements.txt")
    sys.exit(1)

sys.path.insert(0, str(Path(__file__).resolve().parent))
from analisar import achar_stockfish, em_portugues  # noqa: E402

RAIZ = Path(__file__).resolve().parent.parent
PROFUNDIDADE = 16
LANCES_NA_LINHA = 6          # meio-lances mostrados em cada linha
LIMITE_POR_EXECUCAO = 900    # para não estourar o tempo da atualização automática

VALOR = {chess.PAWN: 1, chess.KNIGHT: 3, chess.BISHOP: 3, chess.ROOK: 5, chess.QUEEN: 9}
NOME_PERDA = {1: "um peão", 2: "dois peões", 3: "uma peça", 4: "uma peça e um peão",
              5: "uma torre", 6: "uma torre e um peão", 7: "uma torre e dois peões",
              8: "uma torre e uma peça", 9: "a dama"}


def ler_env():
    if os.environ.get("DATABASE_URL"):
        return os.environ["DATABASE_URL"]
    env = RAIZ / ".env"
    if env.exists():
        for linha in env.read_text(encoding="utf-8").splitlines():
            if linha.strip().startswith("DATABASE_URL="):
                return linha.split("=", 1)[1].strip().strip('"').strip("'")
    print("Não achei DATABASE_URL (.env ou variável de ambiente).")
    sys.exit(1)


def material(board, cor):
    return sum(VALOR.get(p.piece_type, 0) for p in board.piece_map().values() if p.color == cor)


def saldo(board, cor):
    return material(board, cor) - material(board, not cor)


def descrever_perda(pontos):
    if pontos >= 9:
        return "a dama" if pontos < 12 else "muito material"
    return NOME_PERDA.get(pontos, f"{pontos} pontos de material")


def para_ingles(san_pt):
    return san_pt.translate(str.maketrans({"C": "N", "D": "Q", "T": "R", "R": "K"}))


def linha(engine, board, cor):
    """Melhor sequência a partir da posição: lances (pt e uci), avaliação para 'cor' e mate."""
    info = engine.analyse(board, chess.engine.Limit(depth=PROFUNDIDADE))
    score = info["score"].pov(cor)
    pv = (info.get("pv") or [])[:LANCES_NA_LINHA]
    b = board.copy()
    san, uci = [], []
    for m in pv:
        if m not in b.legal_moves:
            break
        san.append(em_portugues(b.san(m)))
        uci.append(m.uci())
        b.push(m)
    return {"san": san, "uci": uci, "cp": score.score(mate_score=10000),
            "mate": score.mate(), "fim": b}


def aval_texto(cp):
    if cp is None:
        return ""
    v = cp / 100
    if abs(v) < 0.3:
        return "a posição fica equilibrada"
    lado = "você fica melhor" if v > 0 else "o adversário fica melhor"
    return f"{lado} ({'+' if v > 0 else ''}{v:.1f})".replace(".", ",")


def forcar(engine, board, lance, cor):
    """Linha que começa obrigatoriamente com 'lance' e segue com o melhor do Stockfish."""
    b = board.copy()
    b.push(lance)
    if b.is_game_over():
        mate = 1 if b.is_checkmate() else None
        cp = 10000 if mate else 0
        r = {"san": [], "uci": [], "cp": cp, "mate": mate, "fim": b}
    else:
        r = linha(engine, b, cor)
        if r["mate"] is not None and r["mate"] > 0:
            r["mate"] += 1          # conta o próprio lance
    r["san"] = [em_portugues(board.san(lance))] + r["san"]
    r["uci"] = [lance.uci()] + r["uci"]
    return r


def aval_curta(cp, mate):
    if mate is not None:
        return f"mate em {abs(mate)}" if mate > 0 else f"o adversário tem mate em {abs(mate)}"
    if cp is None:
        return ""
    v = cp / 100
    return f"{'+' if v > 0 else ''}{v:.1f}".replace(".", ",")


def explicar(engine, fen, lance_jogado_pt, melhor_pt):
    board = chess.Board(fen)
    eu = board.turn

    # 1) Linha certa: começa SEMPRE pelo lance que o puzzle pede
    try:
        melhor = board.parse_san(para_ingles(melhor_pt))
        certa = forcar(engine, board, melhor, eu)
    except ValueError:
        certa = linha(engine, board, eu)
    ganho_certo = saldo(certa["fim"], eu) - saldo(board, eu)

    # 2) Linha do erro: seu lance + como o adversário pune
    errada = None
    try:
        jogado = board.parse_san(para_ingles(lance_jogado_pt))
        errada = forcar(engine, board, jogado, eu)
        errada["san"][0] = lance_jogado_pt
    except ValueError:
        pass
    perda = saldo(board, eu) - saldo(errada["fim"], eu) if errada else 0

    # Texto: o que deu errado
    texto_erro = ""
    if errada:
        resposta = errada["san"][1] if len(errada["san"]) > 1 else None
        if errada["mate"] is not None and errada["mate"] < 0:
            n = abs(errada["mate"])
            texto_erro = (f"Depois de {lance_jogado_pt}, o adversário tem mate em {n}"
                          + (f", começando com {resposta}." if resposta else "."))
        elif errada["mate"] is not None and errada["mate"] > 0:
            texto_erro = (f"{lance_jogado_pt} ainda dá mate, mas em {errada['mate']} lances"
                          + (f" (com {melhor_pt} era em {certa['mate']})." if certa["mate"] else "."))
        elif perda >= 1:
            texto_erro = (f"Depois de {lance_jogado_pt}, o adversário responde {resposta} e você perde "
                          f"{descrever_perda(perda)}." if resposta else
                          f"{lance_jogado_pt} entrega {descrever_perda(perda)}.")
        else:
            # Sem perda direta: mostra quanto você deixou na mesa em relação ao lance certo
            antes = aval_curta(certa["cp"], certa["mate"] if certa["mate"] and certa["mate"] > 0 else None)
            depois = aval_curta(errada["cp"], None)
            inicio = f"Depois de {lance_jogado_pt}" + (f" e {resposta}" if resposta else "")
            if certa["mate"] is not None and certa["mate"] > 0:
                texto_erro = f"{inicio}, o mate escapa e a avaliação cai para {depois}."
            elif ganho_certo >= 1:
                texto_erro = (f"{inicio}, você deixa de ganhar {descrever_perda(ganho_certo)} "
                              f"(avaliação {antes} → {depois}).")
            else:
                texto_erro = f"{inicio}, a avaliação cai de {antes} para {depois}."

    # Texto: por que o lance certo funciona
    if certa["mate"] is not None and certa["mate"] > 0:
        texto_certo = f"{melhor_pt} leva a mate em {certa['mate']}."
    elif ganho_certo >= 1:
        texto_certo = f"Com {melhor_pt} você ganha {descrever_perda(ganho_certo)} na sequência."
    else:
        av = aval_texto(certa["cp"])
        texto_certo = f"Com {melhor_pt}, {av}." if av else f"{melhor_pt} mantém a posição."
        if perda >= 1 and ganho_certo >= 0:
            texto_certo = f"{melhor_pt} evita a perda de material e {av}." if av else texto_certo

    return {
        "texto_erro": texto_erro, "texto_certo": texto_certo,
        "linha_certa": certa["san"], "linha_certa_uci": certa["uci"], "aval_certa": certa["cp"],
        "linha_erro": errada["san"] if errada else [], "linha_erro_uci": errada["uci"] if errada else [],
        "aval_erro": errada["cp"] if errada else None,
    }


def main():
    url = ler_env()
    with psycopg.connect(url) as con, con.cursor() as cur:
        refazer = "--refazer" in sys.argv   # refaz todas (depois de melhorar os textos)
        cur.execute(f"""SELECT id, fen, lance_jogado, melhor_lance FROM erros
                       WHERE {'TRUE' if refazer else 'explicacao IS NULL'} AND melhor_lance IS NOT NULL
                       ORDER BY id DESC LIMIT %s""", (100000 if refazer else LIMITE_POR_EXECUCAO,))
        faltam = cur.fetchall()
        print(f"{len(faltam)} puzzles para explicar")
        if not faltam:
            return
        engine = chess.engine.SimpleEngine.popen_uci(achar_stockfish())
        engine.configure({"Threads": max(1, (os.cpu_count() or 2) - 1), "Hash": 128})
        try:
            for i, (id_, fen, jogado, melhor) in enumerate(faltam, 1):
                try:
                    exp = explicar(engine, fen, jogado, melhor)
                except Exception as e:  # uma posição com problema não para as outras
                    print(f"  puzzle {id_}: não consegui explicar ({e})")
                    continue
                cur.execute("UPDATE erros SET explicacao = %s WHERE id = %s",
                            (json.dumps(exp, ensure_ascii=False), id_))
                if i % 25 == 0 or i == len(faltam):
                    con.commit()
                    print(f"  {i}/{len(faltam)}")
        except KeyboardInterrupt:
            print("\nInterrompido. O que já foi explicado está salvo.")
        finally:
            con.commit()
            engine.quit()


if __name__ == "__main__":
    main()
