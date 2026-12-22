"""Base combinatória: binômios, rank/unrank de combinações e one-hot."""
from math import comb
import numpy as np

N, K = 60, 6
# BINOM[n, k] = C(n, k), para n em 0..60, k em 0..6
BINOM = np.array([[comb(n, k) for k in range(K + 1)] for n in range(N + 1)], dtype=np.int64)
TOTAL = comb(N, K)  # 50.063.860


def rank(combos):
    """Rank colex (0..TOTAL-1) de combinações ordenadas, dezenas 1..60. Vetorizado."""
    c = np.asarray(combos, dtype=np.int64) - 1
    c = np.sort(c, axis=-1)
    return sum(BINOM[c[..., i], i + 1] for i in range(K))


def unrank(ranks):
    """Inverso de rank: devolve array (n, 6) de dezenas 1..60 ordenadas."""
    r = np.array(ranks, dtype=np.int64, copy=True)
    out = np.empty(r.shape + (K,), dtype=np.int16)
    for i in range(K, 0, -1):
        col = BINOM[:, i]  # crescente em n
        v = np.searchsorted(col, r, side="right") - 1  # maior v com C(v,i) <= r
        out[..., i - 1] = v + 1
        r -= col[v]
    return out


def amostrar(n, rng):
    """n combinações uniformes (todas com a mesma probabilidade)."""
    return unrank(rng.integers(0, TOTAL, size=n))


def onehot(draws):
    """Matriz booleana (n, 60): True onde a dezena saiu."""
    d = np.asarray(draws, dtype=np.int64)
    m = np.zeros((d.shape[0], N), dtype=bool)
    m[np.arange(d.shape[0])[:, None], d - 1] = True
    return m


def prob_acertos():
    """P(k acertos) exato para um jogo de 6: hipergeométrica."""
    return {k: comb(6, k) * comb(54, 6 - k) / TOTAL for k in range(7)}


def distribuicoes_exatas():
    """Contagem EXATA, por fórmula fechada, de cada característica no universo dos C(60,6) jogos (sem enumerar)."""
    dp = [[0] * 346 for _ in range(7)]; dp[0][0] = 1  # soma: programação dinâmica dezena a dezena
    for v in range(1, 61):
        for k in range(6, 0, -1):
            for s in range(345, v - 1, -1): dp[k][s] += dp[k - 1][s - v]
    dec = {(0, 0): 1}  # (dezenas usadas, linhas ocupadas), linha a linha do volante
    for _ in range(6):
        novo = {}
        for (k, r), c in dec.items():
            for x in range(0, 7 - k):
                q = (k + x, r + (x > 0)); novo[q] = novo.get(q, 0) + c * comb(10, x)
        dec = novo
    metade = [comb(30, k) * comb(30, 6 - k) for k in range(7)]
    return {"soma": dp[6], "amplitude": [(60 - a) * comb(a - 1, 4) if a >= 5 else 0 for a in range(60)],
            "pares": metade, "baixos": metade, "decadas": [dec.get((6, r), 0) for r in range(7)],
            "consecutivos": [comb(5, 5 - j) * comb(55, 6 - j) for j in range(6)],
            "maior": [comb(m - 1, 5) if m else 0 for m in range(61)]}
