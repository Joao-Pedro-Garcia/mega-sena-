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
