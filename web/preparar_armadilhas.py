"""
Philidor - prepara as armadilhas para o app

Lê web/armadilhas.json e web/aberturas.json, confere cada lance com a biblioteca de
xadrez e grava web/dados_armadilhas.json e web/dados_aberturas.json (com os lances em
português e as casas disponíveis).
Roda sozinho quando o servidor local sobe e na publicação do Netlify.

Uso:  py web/preparar_armadilhas.py
"""

import json
import sys
from pathlib import Path

import chess

WEB = Path(__file__).resolve().parent


def em_portugues(san):
    return san.translate(str.maketrans({"N": "C", "Q": "D", "R": "T", "K": "R"}))


ARQUIVOS = [("armadilhas.json", "dados_armadilhas.json", "armadilha"),
            ("aberturas.json", "dados_aberturas.json", "linha")]


def preparar():
    prontas, avisos = [], []
    for entrada, saida, tipo in ARQUIVOS:
        p, a = preparar_arquivo(entrada, saida, tipo)
        prontas += p
        avisos += a
    return prontas, avisos


def preparar_arquivo(entrada, saida, tipo_padrao):
    dados = json.loads((WEB / entrada).read_text(encoding="utf-8"))
    prontas, avisos = [], []
    for a in dados:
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
            avisos.append(f"'{a['id']}' tem um lance inválido no lance {k + 1} ({san}): {e}")
            continue
        prontas.append({**{c: v for c, v in a.items() if c != "lances"},
                        "tipo": a.get("tipo", tipo_padrao),
                        "fen_inicial": chess.STARTING_FEN, "passos": passos})
        for k in (a.get("notas") or {}):
            if not (0 <= int(k) < len(passos)):
                avisos.append(f"'{a['id']}' tem nota no lance {k}, que não existe")
    (WEB / saida).write_text(json.dumps(prontas, ensure_ascii=False), encoding="utf-8")
    return prontas, avisos


if __name__ == "__main__":
    prontas, avisos = preparar()
    for a in avisos:
        print("Aviso:", a)
    print(f"{len(prontas)} armadilhas e linhas de abertura prontas")
    sys.exit(1 if avisos else 0)
