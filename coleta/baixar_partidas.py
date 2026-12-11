"""
Philidor - Etapa 1: baixar as partidas da última semana
Chess.com (acckerman). Lichess fica desligado (USAR_LICHESS)

Como rodar (na pasta do projeto):  py coleta/baixar_partidas.py
Resultado:   dados/partidas_semana.json + um resumo na tela
Não precisa instalar nada: usa só o que já vem com o Python.
"""

import json
import re
import time
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

USUARIO_CHESSCOM = "acckerman"
USUARIO_LICHESS = "Acckerman"
USAR_LICHESS = False  # mude para True se quiser incluir o Lichess
DIAS = 7
PASTA_DADOS = Path(__file__).resolve().parent.parent / "dados"

HEADERS = {"User-Agent": "Philidor/0.1 (treinador pessoal de xadrez)"}
agora = datetime.now(timezone.utc)
inicio = agora - timedelta(days=DIAS)

EMPATES = {"agreed", "repetition", "stalemate", "insufficient", "50move",
           "timevsinsufficient"}


def baixar(url, accept="application/json"):
    req = urllib.request.Request(url, headers={**HEADERS, "Accept": accept})
    with urllib.request.urlopen(req, timeout=60) as resp:
        return resp.read().decode("utf-8")


def abertura_chesscom(pgn):
    m = re.search(r'\[ECOUrl "https://www\.chess\.com/openings/([^"]+)"\]', pgn)
    if not m:
        return "Desconhecida"
    return m.group(1).replace("-", " ")


# ---------------- Chess.com ----------------
def partidas_chesscom():
    meses = {(inicio.year, inicio.month), (agora.year, agora.month)}
    saida = []
    for ano, mes in sorted(meses):
        url = (f"https://api.chess.com/pub/player/{USUARIO_CHESSCOM}"
               f"/games/{ano}/{mes:02d}")
        try:
            dados = json.loads(baixar(url))
        except Exception as e:
            print(f"  Erro ao baixar Chess.com {mes:02d}/{ano}: {e}")
            continue
        for g in dados.get("games", []):
            fim = datetime.fromtimestamp(g["end_time"], timezone.utc)
            if fim < inicio:
                continue
            sou_brancas = g["white"]["username"].lower() == USUARIO_CHESSCOM
            eu = g["white"] if sou_brancas else g["black"]
            adv = g["black"] if sou_brancas else g["white"]
            if eu["result"] == "win":
                resultado = "vitoria"
            elif eu["result"] in EMPATES:
                resultado = "empate"
            else:
                resultado = "derrota"
            precisoes = g.get("accuracies", {})
            saida.append({
                "site": "chess.com",
                "url": g.get("url"),
                "data": fim.isoformat(),
                "ritmo": g.get("time_class"),
                "controle": g.get("time_control"),
                "cor": "brancas" if sou_brancas else "pretas",
                "resultado": resultado,
                "como_terminou": adv["result"] if resultado == "vitoria" else eu["result"],
                "meu_rating": eu.get("rating"),
                "adversario": adv.get("username"),
                "rating_adversario": adv.get("rating"),
                "abertura": abertura_chesscom(g.get("pgn", "")),
                "minha_precisao": precisoes.get("white" if sou_brancas else "black"),
                "pgn": g.get("pgn", ""),
            })
        time.sleep(1)  # educação com a API
    return saida


# ---------------- Lichess ----------------
def partidas_lichess():
    desde_ms = int(inicio.timestamp() * 1000)
    url = (f"https://lichess.org/api/games/user/{USUARIO_LICHESS}"
           f"?since={desde_ms}&pgnInJson=true&opening=true&clocks=true"
           f"&evals=true&accuracy=true")
    try:
        texto = baixar(url, accept="application/x-ndjson")
    except Exception as e:
        print(f"  Erro ao baixar Lichess: {e}")
        return []
    saida = []
    for linha in texto.splitlines():
        if not linha.strip():
            continue
        g = json.loads(linha)
        brancas = g["players"]["white"]
        pretas = g["players"]["black"]
        nome_brancas = brancas.get("user", {}).get("name", "").lower()
        sou_brancas = nome_brancas == USUARIO_LICHESS.lower()
        eu = brancas if sou_brancas else pretas
        adv = pretas if sou_brancas else brancas
        vencedor = g.get("winner")
        if vencedor is None:
            resultado = "empate"
        elif vencedor == ("white" if sou_brancas else "black"):
            resultado = "vitoria"
        else:
            resultado = "derrota"
        saida.append({
            "site": "lichess",
            "url": f"https://lichess.org/{g['id']}",
            "data": datetime.fromtimestamp(g["lastMoveAt"] / 1000, timezone.utc).isoformat(),
            "ritmo": g.get("speed"),
            "controle": g.get("clock", {}) and
                        f"{g['clock']['initial']}+{g['clock']['increment']}",
            "cor": "brancas" if sou_brancas else "pretas",
            "resultado": resultado,
            "como_terminou": g.get("status"),
            "meu_rating": eu.get("rating"),
            "adversario": adv.get("user", {}).get("name", "anônimo"),
            "rating_adversario": adv.get("rating"),
            "abertura": g.get("opening", {}).get("name", "Desconhecida"),
            "minha_precisao": eu.get("analysis", {}).get("accuracy"),
            "pgn": g.get("pgn", ""),
        })
    return saida


# ---------------- Resumo ----------------
def resumo(partidas):
    print(f"\n=== Última semana: {len(partidas)} partidas ===")
    for site in ("chess.com", "lichess") if USAR_LICHESS else ("chess.com",):
        ps = [p for p in partidas if p["site"] == site]
        if not ps:
            print(f"\n{site}: nenhuma partida encontrada (confira o nome de usuário)")
            continue
        v = sum(p["resultado"] == "vitoria" for p in ps)
        d = sum(p["resultado"] == "derrota" for p in ps)
        e = sum(p["resultado"] == "empate" for p in ps)
        print(f"\n{site}: {len(ps)} partidas | {v}V {d}D {e}E "
              f"({100 * v / len(ps):.0f}% de vitórias)")
        ritmos = {}
        for p in ps:
            ritmos[p["ritmo"]] = ritmos.get(p["ritmo"], 0) + 1
        print("  Ritmos:", ", ".join(f"{k}: {n}" for k, n in ritmos.items()))
        for cor in ("brancas", "pretas"):
            pc = [p for p in ps if p["cor"] == cor]
            if pc:
                vc = sum(p["resultado"] == "vitoria" for p in pc)
                print(f"  De {cor}: {len(pc)} partidas, {100 * vc / len(pc):.0f}% de vitórias")
        precs = [p["minha_precisao"] for p in ps if p["minha_precisao"]]
        if precs:
            print(f"  Precisão média (só das partidas já analisadas pelo site): "
                  f"{sum(precs) / len(precs):.1f}% em {len(precs)} partidas")

    aberturas = {}
    for p in partidas:
        a = aberturas.setdefault(p["abertura"], [0, 0])
        a[0] += 1
        a[1] += p["resultado"] == "vitoria"
    print("\nAberturas mais jogadas:")
    for nome, (n, v) in sorted(aberturas.items(), key=lambda x: -x[1][0])[:8]:
        print(f"  {n:>3}x  {100 * v / n:3.0f}% vit.  {nome[:60]}")


if __name__ == "__main__":
    print(f"Baixando partidas de {inicio:%d/%m} até {agora:%d/%m}...")
    print("- Chess.com")
    todas = partidas_chesscom()
    if USAR_LICHESS:
        print("- Lichess")
        todas += partidas_lichess()
    todas.sort(key=lambda p: p["data"], reverse=True)

    PASTA_DADOS.mkdir(exist_ok=True)
    arquivo = PASTA_DADOS / "partidas_semana.json"
    with open(arquivo, "w", encoding="utf-8") as f:
        json.dump(todas, f, ensure_ascii=False, indent=2)

    resumo(todas)
    print(f"\nSalvo em {arquivo}")
