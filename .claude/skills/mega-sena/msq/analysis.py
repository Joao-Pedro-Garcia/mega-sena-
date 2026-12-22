"""Análises descritivas do histórico: frequência, atraso, pares/trincas, entropia, padrões, forma e estabilidade no tempo."""
from math import comb, log2, sqrt
import numpy as np
from .core import onehot, BINOM, TOTAL, prob_acertos, distribuicoes_exatas
from .cache import em_cache

P = 6 / 60  # chance de uma dezena sair num sorteio


def _base(hist):
    return onehot(hist.dezenas)


def p_mc(nulo, obs, lado="maior"):
    """P-valor de Monte Carlo (b+1)/(m+1): nunca é zero e não é otimista."""
    a = np.asarray(nulo); m = len(a)
    ge, le = (np.sum(a >= obs) + 1) / (m + 1), (np.sum(a <= obs) + 1) / (m + 1)
    return float({"maior": ge, "menor": le, "dois": min(1.0, 2 * min(ge, le))}[lado])


def _qui2_p(x, gl):
    from scipy.stats import chi2 as _c
    return float(_c.sf(x, gl))


def ajuste_exato(valores, contagem_exata, minimo=5):
    """Qui-quadrado do observado contra a distribuição EXATA do universo; junta classes com esperado < `minimo`."""
    esp = np.array(contagem_exata, dtype=float) / TOTAL * len(valores)
    obs = np.bincount(valores, minlength=len(esp)).astype(float)
    O, E, o, e = [], [], 0.0, 0.0
    for i in range(len(esp)):
        o += obs[i]; e += esp[i]
        if e >= minimo: O.append(o); E.append(e); o = e = 0.0
    if E: O[-1] += o; E[-1] += e
    if len(E) < 2: return {"chi2": None, "gl": 0, "p_valor": None}
    x = float(((np.array(O) - np.array(E)) ** 2 / np.array(E)).sum())
    return {"chi2": x, "gl": len(E) - 1, "p_valor": _qui2_p(x, len(E) - 1)}


@em_cache("historico")
def historico(hist):
    d = hist.dezenas.astype(int)
    somas = d.sum(1)
    pares = (d % 2 == 0).sum(1)
    baixos = (d <= 30).sum(1)
    consec = (np.diff(d, axis=1) == 1).sum(1)
    ok = ~np.isnat(hist.datas)
    anos = hist.datas[ok].astype("datetime64[Y]").astype(int) + 1970
    ex = distribuicoes_exatas()
    val = {"soma": somas, "amplitude": d[:, 5] - d[:, 0], "pares": pares, "baixos": baixos,
           "decadas": (np.diff((d - 1) // 10, axis=1) != 0).sum(1) + 1, "consecutivos": consec,
           "distancia_minima": np.diff(d, axis=1).min(1), "colunas": (np.diff(np.sort((d - 1) % 10, axis=1), axis=1) != 0).sum(1) + 1}
    return {
        "forma_vs_exato": {k: ajuste_exato(v, ex[k]) for k, v in val.items()},
        "amplitude": {"media": float(val["amplitude"].mean()),
                      "media_exata": sum(a * c for a, c in enumerate(ex["amplitude"])) / TOTAL},
        "sorteios": len(hist), "primeiro": (int(hist.concursos[0]), str(hist.datas[0])),
        "ultimo": (int(hist.concursos[-1]), str(hist.datas[-1])),
        "ultimas_dezenas": [int(x) for x in d[-1]],
        "soma": {"media": float(somas.mean()), "min": int(somas.min()), "max": int(somas.max()),
                 "p10": float(np.percentile(somas, 10)), "p90": float(np.percentile(somas, 90))},
        "pares_dist": {int(k): int((pares == k).sum()) for k in range(7)},
        "baixos_dist": {int(k): int((baixos == k).sum()) for k in range(7)},
        "com_consecutivas": float((consec > 0).mean()),
        "sorteios_por_ano": {int(a): int((anos == a).sum()) for a in np.unique(anos)},
        "avisos": hist.avisos,
    }


@em_cache("frequencia")
def frequencia(hist, janela=None):
    m = _base(hist)
    if janela: m = m[-janela:]
    n = m.shape[0]
    cont = m.sum(0)
    esp, dp = n * P, sqrt(n * P * (1 - P))
    z = (cont - esp) / dp
    # As 6 dezenas de um sorteio são distintas: a soma dos desvios tem média 54, não 59. Fator exato 59/54.
    chi2 = float(((cont - esp) ** 2 / esp).sum()) * 59 / 54
    p = _qui2_p(chi2, 59)
    from scipy.stats import norm
    p_ext = float(min(1.0, 60 * 2 * norm.sf(np.abs(z).max())))  # dezena mais extrema, corrigida por serem 60
    ordem = np.argsort(-cont, kind="stable")
    acum = np.cumsum(m, 0)[[max(0, n * k // 10 - 1) for k in range(1, 11)]]  # em 10 pontos da história
    meio = 1.96 * np.sqrt(cont / n * (1 - cont / n) / n)
    return {"por_epoca": [x.sum(0).tolist() for x in np.array_split(m, 3)], "acumulada": acum.tolist(),
            "ic95_taxa": [(float(c / n - e), float(c / n + e)) for c, e in zip(cont, meio)],
            "n": n, "contagem": cont.tolist(), "esperado": esp, "z": z.round(3).tolist(),
            "mais": [int(i + 1) for i in ordem[:10]], "menos": [int(i + 1) for i in ordem[::-1][:10]],
            "chi2": chi2, "gl": 59, "p_valor": p, "p_mais_extrema": p_ext}


@em_cache("atraso")
def atraso(hist):
    m = _base(hist)
    n = m.shape[0]
    res, todos = [], []
    for j in range(60):
        idx = np.flatnonzero(m[:, j])
        if idx.size == 0:
            res.append({"dezena": j + 1, "atual": n, "max": n, "media": None, "mediana": None, "desvio": None}); continue
        gaps = np.diff(np.concatenate([[-1], idx])) - 1
        res.append({"dezena": j + 1, "atual": int(n - 1 - idx[-1]), "max": int(max(gaps.max(), n - 1 - idx[-1])),
                    "media": float(gaps.mean()), "mediana": float(np.median(gaps)), "desvio": float(gaps.std())})
        todos.append(gaps)
    res.sort(key=lambda r: -r["atual"])
    # sob independência, o atraso segue geométrica: P(atraso >= a) = 0.9^a, média esperada 9
    g = np.minimum(np.concatenate(todos), 60) if todos else np.zeros(0, int)
    esp = len(g) * np.append(P * (1 - P) ** np.arange(60), (1 - P) ** 60); obs = np.bincount(g, minlength=61)
    return {"n": n, "por_dezena": res, "media_teorica": (1 - P) / P,
            "intervalos": {"total": int(len(g)), "media": float(g.mean()) if len(g) else None, "mediana": float(np.median(g)) if len(g) else None,
                           "mediana_teorica": 6.0, "p_geometrica": _qui2_p(float(((obs - esp) ** 2 / esp).sum()), 60) if len(g) >= 3000 else None},
            "p_atraso_ge": {r["dezena"]: (1 - P) ** r["atual"] for r in res}}


def atrasos_vetor(dezenas):
    """Atraso atual de cada dezena (vetor de 60): sorteios desde a última aparição."""
    m = onehot(dezenas)
    return np.where(m.any(0), np.argmax(m[::-1], axis=0), m.shape[0])


def _cont_pares(d):
    m = onehot(d).astype(np.float32)
    return (m.T @ m)[np.triu_indices(60, 1)].astype(np.int64)


def _cont_trincas(d):
    d = np.sort(np.asarray(d, dtype=np.int64), axis=1) - 1
    return np.bincount(np.concatenate([BINOM[d[:, a], 1] + BINOM[d[:, b], 2] + BINOM[d[:, c], 3] for a in range(6)
                                       for b in range(a + 1, 6) for c in range(b + 1, 6)]), minlength=comb(60, 3))


@em_cache("pares_trincas")
def pares_trincas(hist, top=15, sims=1000, semente=13):
    m = _base(hist).astype(np.int32)
    n = m.shape[0]
    M = m.T @ m
    iu = np.triu_indices(60, 1)
    pc = M[iu]
    esp_par = n * comb(58, 4) / comb(60, 6)
    o = np.argsort(-pc, kind="stable")[:top]
    pares = [((int(iu[0][k] + 1), int(iu[1][k] + 1)), int(pc[k])) for k in o]
    # trincas: rank colex de cada uma das 20 trincas de cada sorteio, contadas com bincount
    d = hist.dezenas.astype(np.int64) - 1
    tr = []
    for a in range(6):
        for b in range(a + 1, 6):
            for c in range(b + 1, 6):
                tr.append(BINOM[d[:, a], 1] + BINOM[d[:, b], 2] + BINOM[d[:, c], 3])
    cont = np.bincount(np.concatenate(tr), minlength=comb(60, 3))
    esp_tri = n * comb(57, 3) / comb(60, 6)
    o3 = np.argsort(-cont, kind="stable")[:top]
    trincas = []
    for r in o3:
        x, out = int(r), []
        for i in range(3, 0, -1):
            v = int(np.searchsorted(BINOM[:, i], x, side="right") - 1); out.append(v + 1); x -= int(BINOM[v, i])
        trincas.append((tuple(sorted(out)), int(cont[r])))
    # o par (ou a trinca) campeão é comparado com o CAMPEÃO de históricos simulados, não com um par qualquer
    rng = np.random.default_rng(semente); np2, np3, nd = [], [], []
    for _ in range(sims):
        s = _sorteios(rng, n); q = _cont_pares(s)
        np2.append(q.max()); nd.append(q.var()); np3.append(_cont_trincas(s).max())
    p2 = comb(58, 4) / TOTAL
    from scipy.stats import binom
    pv = np.minimum(1, 2 * np.minimum(binom.sf(pc - 1, n, p2), binom.cdf(pc, n, p2)))  # os 1.770 pares, um a um
    so = np.sort(pv); bh = np.flatnonzero(so <= 0.05 * np.arange(1, len(so) + 1) / len(so))
    h = n // 2; est = float(np.corrcoef(_cont_pares(hist.dezenas[:h]), _cont_pares(hist.dezenas[h:]))[0, 1])
    ne = []
    for _ in range(300):
        s = _sorteios(rng, n); ne.append(np.corrcoef(_cont_pares(s[:h]), _cont_pares(s[h:]))[0, 1])
    return {"p_par_campeao": p_mc(np2, pc.max()), "p_trinca_campea": p_mc(np3, cont.max()), "p_dispersao_pares": p_mc(nd, pc.var(), "dois"),
            "pares_p_menor_5pct": int((pv < 0.05).sum()), "pares_significativos_fdr": int(bh[-1] + 1) if len(bh) else 0,
            "corr_pares_metades": est, "p_corr_pares": p_mc(ne, est),
            "par_campeao_tipico": float(np.median(np2)), "trinca_campea_tipica": float(np.median(np3)),
            "n": n, "pares_top": pares, "esperado_par": esp_par, "par_max_z": float((pc.max() - esp_par) / sqrt(n * p2 * (1 - p2))),
            "trincas_top": trincas, "esperado_trinca": esp_tri, "trincas_nunca": int((cont == 0).sum()),
            "matriz_pares": M}


def _entropia(cont):
    p = cont / cont.sum()
    p = p[p > 0]
    return float(-(p * np.log2(p)).sum())


@em_cache("entropia")
def entropia(hist, janela=100, sims=2000, semente=7):
    m = _base(hist)
    n = m.shape[0]
    H = _entropia(m.sum(0))
    rng = np.random.default_rng(semente)
    nulo = np.array([_entropia(np.bincount(_sorteios(rng, n).ravel() - 1, minlength=60)) for _ in range(sims)])
    rol = [(_entropia(m[i - janela:i].sum(0))) for i in range(janela, n + 1, max(1, janela // 2))] if n >= janela else []
    f = m.sum(0) / m.sum()
    return {"concentracao_hhi": float((f ** 2).sum()), "hhi_minimo": 1 / 60, "n": n, "H": H, "H_max": log2(60), "nulo_media": float(nulo.mean()), "nulo_p05": float(np.percentile(nulo, 5)),
            "p_valor_baixa": p_mc(nulo, H, "menor"), "janela": janela,
            "rolante_min": min(rol) if rol else None, "rolante_max": max(rol) if rol else None}


def _sorteios(rng, n):
    """n sorteios uniformes de 6 dezenas distintas (1..60), vetorizado."""
    return np.argpartition(rng.random((n, 60)), 6, axis=1)[:, :6] + 1


def _estatisticas_padrao(d):
    d = np.sort(d, axis=1)
    m = onehot(d)
    somas = d.sum(1).astype(float)
    s = somas - somas.mean()
    ac1 = float((s[1:] * s[:-1]).sum() / (s ** 2).sum()) if len(s) > 2 else 0.0
    rep = float((m[1:] & m[:-1]).sum(1).mean()) if len(d) > 1 else 0.0
    par = (somas % 2 == 0).astype(int)
    runs = int(1 + (np.diff(par) != 0).sum())
    cons = float((np.diff(d, axis=1) == 1).sum(1).mean())
    esp = len(d) * P
    chi2 = float(((m.sum(0) - esp) ** 2 / esp).sum())
    return {"autocorr_soma_lag1": ac1, "repeticoes_seguidas": rep, "runs_paridade_soma": runs,
            "consecutivas_por_sorteio": cons, "chi2_frequencia": chi2}


@em_cache("padroes")
def padroes(hist, sims=4000, semente=11):
    """Compara estatísticas do histórico com a distribuição sob sorteio uniforme (Monte Carlo)."""
    obs = _estatisticas_padrao(hist.dezenas.astype(int))
    rng = np.random.default_rng(semente)
    nulos = {k: [] for k in obs}
    for _ in range(sims):
        e = _estatisticas_padrao(_sorteios(rng, len(hist)))
        for k in obs: nulos[k].append(e[k])
    out, testes = {}, len(obs)
    for k, v in obs.items():
        a = np.array(nulos[k])
        p = p_mc(a, v, "dois")
        out[k] = {"observado": v, "nulo_media": float(a.mean()), "nulo_p2.5": float(np.percentile(a, 2.5)),
                  "nulo_p97.5": float(np.percentile(a, 97.5)), "p_valor": p,
                  "significativo_bonferroni": p < 0.05 / testes}
    return {"n": len(hist), "sims": sims, "testes": out,
            "algum_significativo": any(x["significativo_bonferroni"] for x in out.values())}


@em_cache("temporal")
def temporal(hist, epocas=3, sims=1500, semente=17):
    """Um desvio de frequência só seria útil se PERSISTISSE: compara épocas do histórico entre si e com o acaso."""
    d = hist.dezenas.astype(int); n = len(d)
    def est(x):
        m = onehot(x); h = n // 2
        f = np.array([p.sum(0) for p in np.array_split(m, epocas)], dtype=float)
        e = f.sum(0) * (f.sum(1, keepdims=True) / f.sum())
        with np.errstate(invalid="ignore", divide="ignore"): het = float(np.nansum((f - e) ** 2 / e))
        return float(np.corrcoef(m[:h].sum(0), m[h:].sum(0))[0, 1]), het
    r, het = est(d)
    rng = np.random.default_rng(semente)
    nulo = np.array([est(_sorteios(rng, n)) for _ in range(sims)])
    return {"n": n, "epocas": epocas, "corr_metades": r, "p_corr_metades": p_mc(nulo[:, 0], r),
            "chi2_por_epoca": [frequencia.__wrapped__(_Fatia(p))["chi2"] for p in np.array_split(d, epocas)],
            "heterogeneidade": het, "p_heterogeneidade": p_mc(nulo[:, 1], het)}


class _Fatia:
    def __init__(self, dezenas): self.dezenas = dezenas


def estatistica(hist):
    """Resumo estatístico: uniformidade e probabilidades exatas."""
    f = frequencia(hist)
    return {"n": f["n"], "chi2": f["chi2"], "gl": 59, "p_valor": f["p_valor"],
            "z_max": max(f["z"]), "z_min": min(f["z"]), "p_mais_extrema": f["p_mais_extrema"], "prob_acertos": prob_acertos(),
            "esperado_acertos_por_jogo": 0.6}
