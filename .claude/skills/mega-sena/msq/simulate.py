"""Monte Carlo e backtesting walk-forward (sem informação futura)."""
import numpy as np
from .core import onehot, prob_acertos, rank
from .analysis import _sorteios, atrasos_vetor
from .combos import pontuar, carteira, melhores


def acertos(jogos, sorteios):
    """Matriz (n_sorteios, n_jogos) com a quantidade de acertos."""
    return onehot(sorteios).astype(np.int8) @ onehot(jogos).astype(np.int8).T


def monte_carlo(jogos, n_sorteios=1_000_000, semente=1, bloco=200_000):
    """Simula sorteios uniformes e conta acertos dos jogos; compara com o valor exato."""
    jogos = np.asarray(jogos)
    rng = np.random.default_rng(semente)
    cont = np.zeros(7, dtype=np.int64)
    feitos = 0
    while feitos < n_sorteios:
        k = min(bloco, n_sorteios - feitos)
        a = acertos(jogos, _sorteios(rng, k))
        cont += np.bincount(a.ravel(), minlength=7)
        feitos += k
    total = cont.sum()
    exato = prob_acertos()
    return {"sorteios_simulados": n_sorteios, "jogos": len(jogos),
            "simulado": {k: float(cont[k] / total) for k in range(7)},
            "exato": exato,
            "erro_padrao": {k: float(np.sqrt(exato[k] * (1 - exato[k]) / total)) for k in range(7)},
            "contagem": cont.tolist()}


# ---- estratégias: cada uma recebe SÓ o passado (array somente leitura) ----

def est_aleatoria(passado, rng):
    return _sorteios(rng, 1)[0]


def est_mais_frequentes(passado, rng):
    cont = onehot(passado).sum(0) if len(passado) else np.zeros(60)
    ordem = np.lexsort((rng.random(60), -cont))
    return np.sort(ordem[:6] + 1)


def est_mais_atrasadas(passado, rng):
    a = atrasos_vetor(passado) if len(passado) else np.zeros(60)
    ordem = np.lexsort((rng.random(60), -a))
    return np.sort(ordem[:6] + 1)


def est_menos_popular(passado, rng, candidatos=20_000):
    rp = rank(passado) if len(passado) else None
    top, _ = melhores(candidatos, 1, rng, rp, bloco=candidatos)
    from .core import unrank
    return unrank(np.array([top[0][0]]))[0]


ESTRATEGIAS = {"aleatoria": est_aleatoria, "mais_frequentes": est_mais_frequentes,
               "mais_atrasadas": est_mais_atrasadas, "menos_popular": est_menos_popular}


def backtest(hist, estrategias=None, inicio=100, passo=1, semente=3):
    """Walk-forward: no sorteio t, cada estratégia vê apenas hist[:t] e escolhe um jogo;
    conta os acertos no sorteio t. Compara com o esperado (0,6 acerto por jogo)."""
    estrategias = estrategias or list(ESTRATEGIAS)
    d = np.asarray(hist.dezenas)
    n = len(d)
    if n <= inicio:
        raise ValueError(f"histórico curto: {n} sorteios, início em {inicio}")
    res = {}
    for nome in estrategias:
        rng = np.random.default_rng(semente)
        fn = ESTRATEGIAS[nome]
        hits = []
        for t in range(inicio, n, passo):
            passado = d[:t]
            passado.setflags(write=False) if passado.flags.writeable else None
            jogo = fn(passado, rng)
            hits.append(len(set(map(int, jogo)) & set(map(int, d[t]))))
        h = np.array(hits)
        res[nome] = {"jogos": len(h), "media_acertos": float(h.mean()),
                     "dist": {k: int((h == k).sum()) for k in range(7)},
                     "ic95_media": (float(h.mean() - 1.96 * h.std(ddof=1) / np.sqrt(len(h))),
                                    float(h.mean() + 1.96 * h.std(ddof=1) / np.sqrt(len(h))))}
    exato = prob_acertos()
    return {"inicio": inicio, "passo": passo, "estrategias": res, "esperado_media": 0.6,
            "esperado_dist": {k: exato[k] for k in range(7)}}
