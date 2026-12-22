"""Modelo de popularidade ESTIMADO de dados reais (critérios em docs/CRITERIOS.md).

Quanto mais gente aposta nas dezenas sorteadas, menor o prêmio por ganhador da quadra. Logo -ln(prêmio da quadra), centrado
em blocos de 50 concursos, mede a popularidade do sorteio. O modelo prevê com quem se dividiria o prêmio, não o sorteio.
"""
import hashlib, json, os
import numpy as np

BLOCO = 50
LAMBDAS = (0.1, 1, 3, 10, 30, 100, 300)
MODELOS = ("M0", "M1", "M2", "M3")
ESCALA = 1_000_000
MIN_CONCURSOS = 300
JANELA = 1000  # só os concursos mais recentes: o comportamento dos apostadores muda com o tempo


def atributos(dez, nome):
    d = np.asarray(dez, dtype=np.int64) - 1
    n = len(d)
    if nome == "M0": return np.zeros((n, 0))
    if nome == "M1": return (d < 31).sum(1, keepdims=True).astype(float)
    X = np.zeros((n, 60)); X[np.arange(n)[:, None], d] = 1
    if nome == "M2": return X
    e = np.zeros((n, 3))
    for a in range(6):
        for b in range(a + 1, 6):
            i, j = d[:, a], d[:, b]
            e[:, 0] += abs(i - j) == 1; e[:, 1] += i % 10 == j % 10; e[:, 2] += i // 10 == j // 10
    return np.hstack([X, e])


def alvo(hist, ganhadores):
    """(índices no histórico, y centrado por bloco, id do bloco), em ordem cronológica, sem concursos especiais."""
    idx, y = [], []
    for i, c in list(enumerate(hist.concursos))[-JANELA:]:
        g = ganhadores.get(int(c))
        if not g or g[4] <= 0 or g[5] <= 0: continue
        md = str(hist.datas[i])[5:]
        if md in ("12-31", "01-01"): continue
        idx.append(i); y.append(-np.log(g[5]))
    idx, y = np.array(idx, dtype=int), np.array(y)
    bl = np.arange(len(y)) // BLOCO
    if len(y) and (bl == bl[-1]).sum() < BLOCO // 2 and bl[-1] > 0: bl[bl == bl[-1]] -= 1  # último bloco curto junta ao anterior
    return idx, _centrar(y, bl), bl


def _centrar(M, bl):
    M = np.array(M, dtype=float)
    for b in np.unique(bl): M[bl == b] -= M[bl == b].mean(0)
    return M


def ajustar(X, y, lam):
    if X.shape[1] == 0: return np.zeros(0)
    return np.linalg.solve(X.T @ X + lam * np.eye(X.shape[1]), X.T @ y)


def _ic_corr(r, n):
    z, e = np.arctanh(r), 1.96 / np.sqrt(n - 3)
    return float(np.tanh(z - e)), float(np.tanh(z + e))


def treinar(hist, ganhadores):
    """Treino 60% / validação 20% / teste 20% em ordem cronológica; o teste só é usado para relatar."""
    idx, y, bl = alvo(hist, ganhadores)
    n = len(y)
    if n < MIN_CONCURSOS: raise ValueError(f"poucos concursos com ganhadores ({n}); mínimo {MIN_CONCURSOS}")
    # cortes em limites de bloco, para a centragem de um período não usar concursos de outro
    nb = bl[-1] + 1
    a, b = [int(np.searchsorted(bl, round(nb * f))) for f in (0.6, 0.8)]
    tr, va, te = slice(0, a), slice(a, b), slice(b, n)
    d = hist.dezenas[idx]
    Xs = {m: _centrar(atributos(d, m), bl) if m != "M0" else atributos(d, m) for m in MODELOS}
    cand = {}
    for m in MODELOS:
        for lam in (LAMBDAS if m in ("M2", "M3") else (0.1,)):
            e2 = (y[va] - Xs[m][va] @ ajustar(Xs[m][tr], y[tr], lam)) ** 2
            if m not in cand or e2.mean() < cand[m]["eqm_val"]:
                cand[m] = {"lambda": lam, "eqm_val": float(e2.mean()), "ep_val": float(e2.std(ddof=1) / np.sqrt(len(e2)))}
    melhor = min(cand, key=lambda m: cand[m]["eqm_val"])
    lim = cand[melhor]["eqm_val"] + cand[melhor]["ep_val"]
    esc = next(m for m in MODELOS if cand[m]["eqm_val"] <= lim)
    lam = cand[esc]["lambda"]
    tv = slice(0, b)
    bt = ajustar(Xs[esc][tv], y[tv], lam)
    pred = Xs[esc][te] @ bt
    rel = {"concursos_usados": n, "periodo": [int(hist.concursos[idx[0]]), int(hist.concursos[idx[-1]])],
           "treino": a, "validacao": b - a, "teste": n - b, "primeiro_concurso_teste": int(hist.concursos[idx[b]]),
           "candidatos": cand, "menor_erro": melhor, "escolhido": esc, "lambda": lam}
    if esc == "M0": rel.update(aprovado=False)
    else:
        r = float(np.corrcoef(pred, y[te])[0, 1]); ic = _ic_corr(r, n - b)
        q = np.argsort(np.argsort(pred)) * 5 // len(pred)
        rel.update(corr_teste=r, ic95_corr_teste=ic, r2_teste=float(1 - ((y[te] - pred) ** 2).sum() / (y[te] ** 2).sum()),
                   premio_quadra_por_quinto=[float(np.exp(-y[te][q == k].mean())) for k in range(5)], aprovado=ic[0] > 0)
        esp = [i for i in range(max(0, len(hist) - JANELA), len(hist)) if str(hist.datas[i])[5:] in ("12-31", "01-01") and ganhadores.get(int(hist.concursos[i]), (0,) * 6)[5] > 0]
        if len(esp) >= 5:  # especiais ficaram fora do ajuste: servem de prova extra (poucos casos)
            from scipy.stats import spearmanr
            rel["especiais"] = {"n": len(esp), "spearman": float(spearmanr(atributos(hist.dezenas[esp], esc) @ ajustar(Xs[esc], y, lam),
                                                                           [-ganhadores[int(hist.concursos[i])][5] for i in esp])[0])}
        # sensibilidade: outros lambdas e só a metade mais recente dão o mesmo ordenamento das dezenas?
        ref = ajustar(Xs[esc], y, lam)
        rel["sensibilidade"] = {f"lambda_{l:g}": float(np.corrcoef(ajustar(Xs[esc], y, l), ref)[0, 1]) for l in LAMBDAS} if len(ref) > 1 else {}
        if len(ref) > 1:
            h = int(np.searchsorted(bl, nb // 2)); p = ajustar(Xs[esc][:h], y[:h], lam); s = ajustar(Xs[esc][h:], y[h:], lam)
            rel["sensibilidade"]["1a_metade_x_2a_metade"] = float(np.corrcoef(p, s)[0, 1])
    cheio = ajustar(Xs[esc], y, lam) if rel["aprovado"] else np.zeros(0)
    final = _inteiros(cheio, esc if rel["aprovado"] else "M0")
    from .enumeracao import pontuar
    obs = pontuar(d, final)  # fora desta faixa a estimativa de prêmio é extrapolação
    rel["faixa_observada"] = [int(obs.min()), int(obs.max())]
    return {**final, "relatorio": rel,
            "pesos_antes_do_teste": _inteiros(bt if rel["aprovado"] else np.zeros(0), esc if rel["aprovado"] else "M0")}


def estabilidade(hist, ganhadores, modelo, jogos, reamostras=40, amostra=200_000, semente=31):
    """Reestima os pesos de várias formas e vê em que percentil de popularidade cada finalista fica (docs/CRITERIOS.md)."""
    from .core import amostrar
    from .enumeracao import pontuar
    if modelo["nome"] == "M0": return None
    idx, y, bl = alvo(hist, ganhadores); d = hist.dezenas[idx]; lam = modelo["relatorio"]["lambda"]; nome = modelo["nome"]
    rng = np.random.default_rng(semente); X = {m: _centrar(atributos(d, m), bl) for m in {nome, "M3"}}
    var = {f"lambda {l:g}": (nome, slice(None), l) for l in LAMBDAS}; var["modelo M3"] = ("M3", slice(None), lam)
    h = len(y) // 2; var["1ª metade"] = (nome, slice(0, h), lam); var["2ª metade"] = (nome, slice(h, None), lam)
    for k in range(reamostras):
        var[f"reamostra {k + 1}"] = (nome, np.concatenate([np.flatnonzero(bl == b) for b in rng.integers(0, bl[-1] + 1, bl[-1] + 1)]), lam)
    c = amostrar(amostra, rng); P = []
    for m, q, l in var.values():
        w = _inteiros(ajustar(X[m][q], y[q], l), m)
        ref = np.sort(pontuar(c, w)); P.append(np.searchsorted(ref, pontuar(jogos, w)) / amostra * 100)
    P = np.array(P); dentro = (P <= 10).mean(0)
    return {"variacoes": len(var), "amostra": amostra, "percentil_mediano": np.median(P, 0).round(2).tolist(), "percentil_pior": P.max(0).round(2).tolist(),
            "pior_variacao": [list(var)[i] for i in P.argmax(0)], "fracao_nos_10pct": dentro.round(3).tolist(), "estavel": bool((dentro >= 0.95).all())}


def _inteiros(b, nome):
    w, e = np.zeros(60), np.zeros(3)
    if nome == "M1": w[:31] = b[0]
    elif nome in ("M2", "M3"):
        w = b[:60].copy()
        if nome == "M3": e = b[60:]
    w = w - w.mean()  # constante comum a todos os jogos: não muda a ordem
    q = lambda v: int(round(float(v) * ESCALA))
    return {"nome": nome, "dezenas": [q(v) for v in w], "consecutivo": q(e[0]), "mesma_coluna": q(e[1]), "mesma_linha": q(e[2])}


def salvar(modelo, caminho, dados_hash):
    m = {**modelo, "dados_hash": dados_hash}
    m["hash"] = hash_pesos(m)
    with open(caminho + ".tmp", "w", encoding="utf-8") as f: json.dump(m, f, ensure_ascii=False, indent=1)
    os.replace(caminho + ".tmp", caminho)
    return carregar(caminho)  # o que se usa é exatamente o que ficou salvo


def hash_pesos(m):
    return hashlib.sha256(json.dumps([m[k] for k in ("dezenas", "consecutivo", "mesma_coluna", "mesma_linha")]).encode()).hexdigest()[:16]


def carregar(caminho):
    if not os.path.exists(caminho): raise FileNotFoundError(f"modelo ausente em {caminho}; rode: msq.py modelo")
    with open(caminho, encoding="utf-8") as f: m = json.load(f)
    if len(m["dezenas"]) != 60 or m.get("hash") != hash_pesos(m): raise ValueError("modelo de popularidade corrompido")
    return m
