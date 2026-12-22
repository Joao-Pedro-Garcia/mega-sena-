"""Monte Carlo e backtesting walk-forward (sem informação futura)."""
import numpy as np
from functools import partial
from itertools import combinations
from .core import onehot, prob_acertos
from .analysis import _sorteios, atrasos_vetor, p_mc
from .cache import em_cache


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

def _contar(passado):
    return np.bincount(np.asarray(passado).ravel(), minlength=61)[1:61]


def _seis_maiores(v, rng):
    return np.sort(np.lexsort((rng.random(60), -v))[:6] + 1)  # empate por sorteio


def est_aleatoria(passado, rng):
    return _sorteios(rng, 1)[0]


def est_mais_frequentes(passado, rng, janela=None):
    return _seis_maiores(_contar(passado[-janela:] if janela else passado), rng)


def est_menos_frequentes(passado, rng):
    return _seis_maiores(-_contar(passado), rng)


def est_mais_atrasadas(passado, rng):
    a = atrasos_vetor(passado[-400:]) if len(passado) else np.zeros(60)  # 400 bastam: P(atraso>400) < 1e-18
    return _seis_maiores(a, rng)


def est_pares(passado, rng):
    """Começa no par mais frequente e acrescenta a dezena que mais saiu junto com as já escolhidas."""
    d = np.sort(np.asarray(passado, dtype=np.int64), axis=1) - 1
    cod = np.concatenate([d[:, a] * 60 + d[:, b] for a in range(6) for b in range(a + 1, 6)])
    M = np.bincount(cod, minlength=3600).reshape(60, 60); M = (M + M.T) + rng.random((60, 60)) * 1e-3
    np.fill_diagonal(M, -1)
    esc = list(np.unravel_index(np.argmax(M), M.shape))
    while len(esc) < 6:
        v = M[esc].sum(0); v[esc] = -1; esc.append(int(np.argmax(v)))
    return np.sort(np.array(esc) + 1)


JANELAS = (25, 50, 100, 200, 500)
ESTRATEGIAS = {"aleatoria": est_aleatoria, "mais_frequentes": est_mais_frequentes, "menos_frequentes": est_menos_frequentes,
               "mais_atrasadas": est_mais_atrasadas, "pares_frequentes": est_pares,
               **{f"frequentes_{j}": partial(est_mais_frequentes, janela=j) for j in JANELAS}}


def _holm(ps):
    """Correção de Holm: controla a chance de algum falso positivo entre todos os testes."""
    ord_, out, ant = sorted(ps, key=ps.get), {}, 0.0
    for i, k in enumerate(ord_):
        ant = max(ant, min(1.0, ps[k] * (len(ps) - i))); out[k] = ant
    return out


def _pbo(H, blocos=10):
    """Probabilidade de sobreajuste (validação cruzada combinatória): com que frequência a melhor estratégia em metade dos
    blocos fica abaixo da mediana na outra metade. Sem habilidade real, fica perto de 50%."""
    M = np.array([b.mean(0) for b in np.array_split(H, blocos)])
    ruins = []
    for c in combinations(range(blocos), blocos // 2):
        dentro = np.zeros(blocos, bool); dentro[list(c)] = True
        k = int(np.argmax(M[dentro].mean(0))); fora = M[~dentro].mean(0)
        ruins.append((fora < fora[k]).sum() + 0.5 * ((fora == fora[k]).sum() - 1) < (len(fora) - 1) / 2)
    return float(np.mean(ruins))


@em_cache("backtest")
def backtest(hist, estrategias=None, inicio=100, passo=1, semente=3, apostadores=10_000, jogo_fixo=None):
    """Walk-forward: no sorteio t cada estratégia vê apenas os sorteios anteriores e escolhe um jogo.
    `jogo_fixo` = (dezenas, concurso inicial): jogo cujos critérios só usaram concursos anteriores ao inicial."""
    nomes = list(estrategias or ESTRATEGIAS)
    d = np.array(hist.dezenas); d.setflags(write=False)
    n = len(d)
    if n <= inicio:
        raise ValueError(f"histórico curto: {n} sorteios, início em {inicio}")
    ts = np.arange(inicio, n, passo); N = len(ts)
    X = onehot(d)
    a, b = int(N * 0.6), int(N * 0.8)
    H = np.zeros((N, len(nomes)), dtype=np.int8)
    for j, nome in enumerate(nomes):
        rng, fn = np.random.default_rng([semente, j]), ESTRATEGIAS[nome]
        for i, t in enumerate(ts):
            H[i, j] = X[t, np.asarray(fn(d[:t], rng)) - 1].sum()
    # referência: apostadores aleatórios nos mesmos concursos (acertos ~ hipergeométrica exata)
    rng = np.random.default_rng([semente, 10_000])
    def nulo(m): return np.array([rng.hypergeometric(6, 54, 6, size=(min(500, apostadores - k), m)).mean(1) for k in range(0, apostadores, 500)
                                  if apostadores - k >= 500]).ravel()
    ref = nulo(N)
    def linha(h, r):
        ep = h.std(ddof=1) / np.sqrt(len(h)) if len(h) > 1 else 0.0
        return {"jogos": len(h), "media_acertos": float(h.mean()), "dist": {k: int((h == k).sum()) for k in range(7)},
                "ic95_media": (float(h.mean() - 1.96 * ep), float(h.mean() + 1.96 * ep)), "p_valor": p_mc(r, h.mean(), "dois"),
                "percentil_entre_aleatorios": float((r < h.mean()).mean() * 100)}
    res = {}
    for j, nome in enumerate(nomes):
        h = H[:, j]
        res[nome] = {**linha(h, ref), "treino": float(h[:a].mean()), "validacao": float(h[a:b].mean()), "teste": float(h[b:].mean())}
    if jogo_fixo:
        q = np.flatnonzero(hist.concursos >= jogo_fixo[1]); h = X[q][:, np.array(jogo_fixo[0]) - 1].sum(1)
        res["menos_popular (só teste)"] = {**linha(h, nulo(len(h))), "treino": None, "validacao": None, "teste": float(h.mean())}
    for k, v in _holm({k: v["p_valor"] for k, v in res.items() if k != "aleatoria"}).items(): res[k]["p_holm"] = v
    comp = [j for j, k in enumerate(nomes) if k != "aleatoria"]
    sobre = None
    if len(comp) >= 3 and N >= 100:
        k = comp[int(np.argmax(H[:a, comp].mean(0)))]
        sobre = {"melhor_no_treino": nomes[k], "treino": float(H[:a, k].mean()), "validacao": float(H[a:b, k].mean()),
                 "teste": float(H[b:, k].mean()), "pbo": _pbo(H[:, comp])}
    exato = prob_acertos()
    return {"inicio": inicio, "passo": passo, "estrategias": res, "esperado_media": 0.6, "sobreajuste": sobre,
            "apostadores_referencia": len(ref), "faixa95_aleatorios": (float(np.percentile(ref, 2.5)), float(np.percentile(ref, 97.5))),
            "divisao": {"treino": a, "validacao": b - a, "teste": N - b}, "esperado_dist": {k: exato[k] for k in range(7)},
            "alguma_superou": any(v.get("p_holm", 1) < 0.05 and v["media_acertos"] > 0.6 for v in res.values())}


def _uma_calibracao(args):
    n, semente = args
    from .data import Historico
    d = np.sort(_sorteios(np.random.default_rng([99, semente]), n), axis=1).astype(np.int16)
    h = Historico(np.arange(1, n + 1), np.full(n, "NaT", dtype="datetime64[D]"), d, f"sim{semente}", [])
    r = backtest.__wrapped__(h, apostadores=1000)
    return max(v["media_acertos"] for k, v in r["estrategias"].items() if k != "aleatoria"), r["sobreajuste"]["pbo"]


@em_cache("calibracao")
def calibrar(hist, sims=120):
    """Roda o MESMO backtest em históricos 100% aleatórios: diz com que frequência o acaso produz uma 'campeã' tão boa."""
    import multiprocessing as mp, os
    from concurrent.futures import ProcessPoolExecutor
    real = backtest(hist)
    obs = max(v["media_acertos"] for k, v in real["estrategias"].items() if k != "aleatoria")
    with ProcessPoolExecutor(max(1, (os.cpu_count() or 2) - 1), mp_context=mp.get_context("spawn")) as ex:
        s = np.array(list(ex.map(_uma_calibracao, [(len(hist), i) for i in range(sims)], chunksize=4)))
    return {"sims": sims, "melhor_real": obs, "melhor_tipica_no_acaso": float(np.median(s[:, 0])),
            "p_melhor": p_mc(s[:, 0], obs), "pbo_real": real["sobreajuste"]["pbo"],
            "pbo_no_acaso": [float(x) for x in np.percentile(s[:, 1], [5, 50, 95])]}


def sem_vazamento(hist, pontos=6, semente=5):
    """Troca TODO o futuro por outros sorteios e confere que nenhuma estratégia muda de escolha."""
    d = np.array(hist.dezenas); n = len(d); rng = np.random.default_rng(semente)
    for t in np.linspace(min(100, n // 2), n - 1, pontos).astype(int):
        d2 = d.copy(); d2[t:] = np.sort(_sorteios(rng, n - t), axis=1)
        for j, fn in enumerate(ESTRATEGIAS.values()):
            if not np.array_equal(fn(d[:t], np.random.default_rng(j)), fn(d2[:t], np.random.default_rng(j))): return False
    return True
