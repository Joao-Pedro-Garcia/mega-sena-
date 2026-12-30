"""Modelo multivariado do SORTEIO: algum indicador do passado ajuda a prever as dezenas do concurso seguinte?
Logística condicional exata (6 dezenas de 60, sem reposição) com ridge; treino 60% / validação 20% / teste 20% em ordem cronológica.
Critérios em docs/CRITERIOS.md. Uso, na pasta do projeto: python3 .claude/skills/mega-sena/scripts/modelo_sorteio.py"""
import json, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from concurrent.futures import ThreadPoolExecutor
from math import comb, log
import numpy as np
from scipy.optimize import minimize
from msq import analysis as A, data
from msq.core import onehot
from msq.simulate import _holm

NOMES = ["freq_total", "freq_25", "freq_50", "freq_100", "freq_500", "atraso", "saiu_no_anterior", "afinidade_pares", "valor", "par", "ate_31"]
LAMBDAS, INI, LOGU = (1, 10, 100, 1000, 10000), 500, -log(comb(60, 6))


def indicadores(d):
    """(n - INI, 60, k): cada linha usa só concursos anteriores a t. Padronizado dentro de cada concurso."""
    X = onehot(d).astype(float); n = len(d); C = np.vstack([np.zeros(60), np.cumsum(X, 0)]); out = np.empty((n - INI, 60, len(NOMES)))
    ult = np.full(60, -1); M = np.zeros((60, 60)); v = np.arange(1, 61.)
    for t in range(n):
        if t >= INI:
            ant = X[t - 1] > 0; af = M[ant].sum(0) - C[t][ant].sum() * C[t] / t  # coocorrência com o sorteio anterior, menos o esperado
            out[t - INI] = np.column_stack([C[t], *(C[t] - C[t - w] for w in (25, 50, 100, 500)), t - 1 - ult, X[t - 1], np.where(ant, 0, af), v, v % 2 == 0, v <= 31])
        ult[X[t] > 0] = t; M += np.outer(X[t], X[t])
    dp = out.std(1, keepdims=True); return (out - out.mean(1, keepdims=True)) / np.where(dp > 0, dp, 1)


def loge6(S):
    """log da soma, sobre os C(60,6) jogos, de exp(soma dos escores): normalizador exato por programação dinâmica."""
    e = np.zeros((len(S), 7)); e[:, 0] = 1; W = np.exp(S)
    for i in range(60): e[:, 1:] += e[:, :-1] * W[:, i:i + 1]
    return np.log(e[:, 6])


def ajustar(F, Y, lam):
    k = F.shape[2]; obs = np.einsum("tik,ti->k", F, Y)
    f = lambda b: loge6(F @ b).sum() - obs @ b + lam * (b @ b) / 2
    return minimize(f, np.zeros(k), method="L-BFGS-B").x


def ganho(F, Y, b): return np.einsum("ti,ti->t", F @ b, Y) - loge6(F @ b) - LOGU  # log-verossimilhança acima do acaso, por concurso


def p_acaso(F, b, obs, rng, sims=2000):
    """Mesmo escore, sorteios uniformes no lugar dos reais: distribuição do ganho médio se o sorteio for justo."""
    S = F @ b; z = loge6(S) + LOGU; tot = np.zeros(sims)
    for t in range(len(S)): tot += S[t][A._sorteios(rng, sims) - 1].sum(1) - z[t]
    return A.p_mc(tot / len(S), obs)


def main():
    t0 = time.time(); h = data.carregar("dados/megasena.csv"); d = h.dezenas.astype(int); F = indicadores(d); Y = onehot(d)[INI:].astype(float); n = len(Y); a, b = int(n * .6), int(n * .8)
    tr, va, tv, te = slice(0, a), slice(a, b), slice(0, b), slice(b, n)
    def avalia(arg):
        i, cols = arg; G = F[:, :, cols]
        lam = max(LAMBDAS, key=lambda l: ganho(G[va], Y[va], ajustar(G[tr], Y[tr], l)).mean()); w = ajustar(G[tv], Y[tv], lam); g = ganho(G[te], Y[te], w)
        ep = 1.96 * g.std(ddof=1) / np.sqrt(len(g))
        return {"lambda": lam, "coef": dict(zip([NOMES[c] for c in cols], w.round(4).tolist())), "ganho_treino": float(ganho(G[tv], Y[tv], w).mean()), "ganho_teste": float(g.mean()), "ic95": [float(g.mean() - ep), float(g.mean() + ep)],
                "p": p_acaso(G[te], w, g.mean(), np.random.default_rng([41, i]))}, w
    k = len(NOMES); jobs = [(i, [i]) for i in range(k)] + [(k, list(range(k)))] + [(k + 1 + i, [j for j in range(k) if j != i]) for i in range(k)]
    with ThreadPoolExecutor(max(1, (os.cpu_count() or 2) - 1)) as ex: R = list(ex.map(avalia, jobs))
    soz, cheio, sem = [r for r, _ in R[:k]], R[k][0], [r for r, _ in R[k + 1:]]
    ph = _holm({**{NOMES[i]: soz[i]["p"] for i in range(k)}, "todos_juntos": cheio["p"]}); C = np.corrcoef(F[te].reshape(-1, k).T)
    ind = {NOMES[i]: {**soz[i], "p_holm": ph[NOMES[i]], "acrescenta_ao_conjunto": cheio["ganho_teste"] - sem[i]["ganho_teste"], "mais_correlacionado": max(((NOMES[j], round(float(C[i, j]), 2)) for j in range(k) if j != i), key=lambda x: abs(x[1])),
                      "aprovado": ph[NOMES[i]] < .05 and soz[i]["ganho_teste"] > 0} for i in range(k)}
    fo = A.historico(h)["forma_vs_exato"]; pf = _holm({q: v["p_valor"] for q, v in fo.items()})
    out = {"concursos": {"treino": a, "validacao": b - a, "teste": n - b, "primeiro_do_teste": int(h.concursos[INI + b])}, "indicadores": ind, "todos_juntos": {**cheio, "p_holm": ph["todos_juntos"], "aprovado": ph["todos_juntos"] < .05 and cheio["ganho_teste"] > 0},
           "forma_do_jogo_p_holm": pf, "aprovados": [q for q, v in ind.items() if v["aprovado"]] + [q for q, p in pf.items() if p < .05]}
    with open("resultados/modelo_sorteio.json", "w", encoding="utf-8") as f: json.dump(out, f, ensure_ascii=False, indent=1)
    for q, v in [*ind.items(), ("TODOS", out["todos_juntos"])]: print(f"{q:18s} treino {v['ganho_treino']:+.5f} teste {v['ganho_teste']:+.5f} IC [{v['ic95'][0]:+.5f},{v['ic95'][1]:+.5f}] p {v['p']:.3f} Holm {v['p_holm']:.3f} lam {v['lambda']}", v.get("mais_correlacionado", ""), round(v.get("acrescenta_ao_conjunto", 0), 5))
    print("forma", pf, "| APROVADOS:", out["aprovados"], out["concursos"], f"{time.time() - t0:.0f} s")


if __name__ == "__main__": main()
