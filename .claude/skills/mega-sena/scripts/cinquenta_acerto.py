"""50 jogos pelo critério de top6_acerto.py (frequência total, NÃO comprovado): os 6 primeiros são os dele; cada jogo seguinte é o de maior
chance prevista no universo inteiro com no máximo 1 dezena em comum com todos os anteriores."""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from itertools import combinations
import numpy as np
import maximizar_quadra as Q
from msq import cache, data, enumeracao as E
from msq.core import TOTAL, onehot
h = data.carregar("dados/megasena.csv"); d = h.dezenas.astype(int); f = onehot(d).sum(0); T = json.load(open("resultados/top6_acerto.json")); js = [list(j) for j in T["jogos"]]
z = (f - f.mean()) / f.std(); m = {"dezenas": [int(round(-x * T["coef"] * 1e6)) for x in z], "consecutivo": 0, "mesma_coluna": 0, "mesma_linha": 0}
while len(js) < 50:
    r = E.enumerar(m, cache.DIR, escolhidas=[int(x) for x in E.mascara(js)], tam_lote=1_000_000, threads=max(1, (os.cpu_count() or 2) - 1), max_comuns=1)
    assert r["avaliadas"] == TOTAL; js.append(E.de_mascara(r["melhor"][2]))
u = Q.por_enumeracao(js)[-1]
assert len({tuple(j) for j in js}) == 50 and all(j == sorted(set(j)) and len(j) == 6 and 1 <= j[0] and j[-1] <= 60 for j in js) and max(len(set(a) & set(b)) for a, b in combinations(js, 2)) == 1 and u == 50 * Q.POR_JOGO
json.dump({"concurso": 3100, "criterio": "frequência total (não comprovado)", "base_sha256": data._sha("dados/megasena.csv"), "jogos": js, "prob_quadra_ou_mais": u / TOTAL}, open("resultados/cinquenta_acerto.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
for i, j in enumerate(js, 1): print(i, " ".join(f"{x:02d}" for x in j))
print("quadra+ 1 em", TOTAL / u, "dezenas", len({x for j in js for x in j}))
