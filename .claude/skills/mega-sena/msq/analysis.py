"""Análises descritivas do histórico: frequência, atraso, pares/trincas, entropia, padrões."""
from math import comb, log2, sqrt
import numpy as np
from .core import onehot, BINOM, prob_acertos
from .cache import em_cache

P = 6 / 60  # chance de uma dezena sair num sorteio


def _base(hist):
    return onehot(hist.dezenas)


@em_cache("historico")
def historico(hist):
    d = hist.dezenas.astype(int)
    somas = d.sum(1)
    pares = (d % 2 == 0).sum(1)
    baixos = (d <= 30).sum(1)
    consec = (np.diff(d, axis=1) == 1).sum(1)
    ok = ~np.isnat(hist.datas)
    anos = hist.datas[ok].astype("datetime64[Y]").astype(int) + 1970
    return {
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
    chi2 = float(((cont - esp) ** 2 / esp).sum())
    try:
        from scipy.stats import chi2 as _c
        p = float(_c.sf(chi2, 59))
    except Exception:
        p = None
    ordem = np.argsort(-cont, kind="stable")
    return {"n": n, "contagem": cont.tolist(), "esperado": esp, "z": z.round(3).tolist(),
            "mais": [int(i + 1) for i in ordem[:10]], "menos": [int(i + 1) for i in ordem[::-1][:10]],
            "chi2": chi2, "gl": 59, "p_valor": p}


@em_cache("atraso")
def atraso(hist):
    m = _base(hist)
    n = m.shape[0]
    res = []
    for j in range(60):
        idx = np.flatnonzero(m[:, j])
        if idx.size == 0:
            res.append({"dezena": j + 1, "atual": n, "max": n, "media": None}); continue
        gaps = np.diff(np.concatenate([[-1], idx])) - 1
        res.append({"dezena": j + 1, "atual": int(n - 1 - idx[-1]), "max": int(max(gaps.max(), n - 1 - idx[-1])),
                    "media": float(gaps.mean())})
    res.sort(key=lambda r: -r["atual"])
    # sob independência, o atraso segue geométrica: P(atraso >= a) = 0.9^a, média esperada 9
    return {"n": n, "por_dezena": res, "media_teorica": (1 - P) / P,
            "p_atraso_ge": {r["dezena"]: (1 - P) ** r["atual"] for r in res}}


def atrasos_vetor(dezenas):
    """Atraso atual de cada dezena (vetor de 60): sorteios desde a última aparição."""
    m = onehot(dezenas)
    return np.where(m.any(0), np.argmax(m[::-1], axis=0), m.shape[0])


@em_cache("pares_trincas")
def pares_trincas(hist, top=15):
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
    return {"n": n, "pares_top": pares, "esperado_par": esp_par, "par_max_z": float((pc.max() - esp_par) / sqrt(esp_par)),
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
    return {"n": n, "H": H, "H_max": log2(60), "nulo_media": float(nulo.mean()), "nulo_p05": float(np.percentile(nulo, 5)),
            "p_valor_baixa": float((nulo <= H).mean()), "janela": janela,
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
def padroes(hist, sims=1000, semente=11):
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
        p = float(min(1.0, 2 * min((a >= v).mean(), (a <= v).mean()) + 1 / sims))
        out[k] = {"observado": v, "nulo_media": float(a.mean()), "nulo_p2.5": float(np.percentile(a, 2.5)),
                  "nulo_p97.5": float(np.percentile(a, 97.5)), "p_valor": p,
                  "significativo_bonferroni": p < 0.05 / testes}
    return {"n": len(hist), "sims": sims, "testes": out,
            "algum_significativo": any(x["significativo_bonferroni"] for x in out.values())}


def estatistica(hist):
    """Resumo estatístico: uniformidade e probabilidades exatas."""
    f = frequencia(hist)
    return {"n": f["n"], "chi2": f["chi2"], "gl": 59, "p_valor": f["p_valor"],
            "z_max": max(f["z"]), "z_min": min(f["z"]), "prob_acertos": prob_acertos(),
            "esperado_acertos_por_jogo": 0.6}
