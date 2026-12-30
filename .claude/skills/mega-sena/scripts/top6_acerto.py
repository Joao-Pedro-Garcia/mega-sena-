"""Top 6 só para ACERTAR (ignora divisão do prêmio): maximiza a chance prevista pelo indicador que mais perto chegou de passar no teste do
sorteio (frequência total, p com Holm 0,066: NÃO comprovado), com no máximo 1 dezena em comum. Escolhido depois de ver os testes.
Uso, na pasta do projeto: python3 .claude/skills/mega-sena/scripts/top6_acerto.py"""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import maximizar_quadra as Q, modelo_sorteio as S, top6 as T
from msq import analysis as A, data
from msq.core import TOTAL, onehot

h = data.carregar("dados/megasena.csv"); d = h.dezenas.astype(int); n = len(d)
F, Y = S.indicadores(np.vstack([d, d[-1:]])), onehot(d)[S.INI:].astype(float)  # a linha extra é o próximo concurso: só usa os n anteriores
G = F[:, :, [0]]; lam = json.load(open("resultados/modelo_sorteio.json"))["indicadores"]["freq_total"]["lambda"]
b = S.ajustar(G[:-1], Y, lam)
pesos = lambda s: {"dezenas": [int(round(-x * 1e6)) for x in s], "consecutivo": 0, "mesma_coluna": 0, "mesma_linha": 0}
def conjunto(s, partidas, passos): return T.otimizar(pesos(s), -20_000_000, 1, partidas, passos)[0][3]
s = G[-1] @ b; js = conjunto(s, 96, 2_000_000); z = S.loge6(s[None])[0]; rel = [float(np.exp(s[np.array(j) - 1].sum() - z - S.LOGU)) for j in js]
js, rel = zip(*sorted(zip(js, rel), key=lambda t: -t[1]))
# teste no futuro: pesos só do passado, conjunto refeito a cada 10 concursos
cut = int(len(Y) * .8); bt = S.ajustar(G[:cut], Y[:cut], lam); hits = []
for t in range(cut, len(Y), 10):
    m = onehot(conjunto(G[t] @ bt, 3, 200_000)).astype(int); hits.append(m @ Y[t:t + 10].T)
H = np.concatenate(hits, 1); r = np.random.default_rng(8).hypergeometric(6, 54, 6, (20000, H.size)).mean(1)
f = onehot(d).sum(0)
out = {"jogos": [list(j) for j in js], "chance_relativa_prevista": rel, "frequencias": [[int(f[x - 1]) for x in j] for j in js], "coef": float(b[0]), "uniao_quadra_um_em": TOTAL / Q.uniao(js),
       "historico": [np.bincount(x, minlength=7).tolist() for x in onehot(js).astype(int) @ onehot(d).astype(int).T],
       "teste": {"concursos": H.shape[1], "media_acertos": float(H.mean()), "acaso": .6, "p": A.p_mc(r, H.mean()), "quadras": int((H == 4).sum()), "quinas": int((H == 5).sum()), "senas": int((H == 6).sum()), "quadras_esperadas_acaso": H.size * 21465 / TOTAL}}
assert len({tuple(j) for j in js}) == 6 and all(len(set(j)) == 6 and j == sorted(j) and 1 <= j[0] and j[-1] <= 60 for j in js) and Q.uniao(js) == 6 * Q.POR_JOGO
json.dump(out, open("resultados/top6_acerto.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
for k, v in out.items(): print(k, v)
