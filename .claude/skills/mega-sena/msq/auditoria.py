"""Auditoria independente da enumeração: outra ordem (lexicográfica), outra representação (máscaras de bits), outra forma de
pontuar (tabelas de 15 bits e contagem de bits deslocados). Não usa o núcleo, a pontuação nem o gerador de enumeracao.py;
só recebe os resultados dele para comparar."""
import time
from concurrent.futures import ThreadPoolExecutor
from itertools import combinations
from math import comb
import numpy as np
from .core import distribuicoes_exatas, rank

U = np.uint64
T_ESPERADO = 50_063_860


def _tabelas(w):
    """Soma dos pesos de cada grupo de 15 dezenas, para todos os 2^15 subconjuntos."""
    t = np.zeros((4, 1 << 15), dtype=np.int64)
    for g in range(4):
        for b in range(15):
            t[g, 1 << b:1 << (b + 1)] = t[g, :1 << b] + w[15 * g + b]
    return t


def _pares_distantes(m, dist, base):
    """Quantos pares de bits estão a `dist` posições, com o menor bit dentro de `base`."""
    return np.bitwise_count(m & base & (m >> U(dist))).astype(np.int64)


_TODOS = U((1 << 60) - 1)
_MESMA_LINHA = [None] + [U(sum(1 << (10 * r + c) for r in range(6) for c in range(10 - d))) for d in range(1, 10)]


def nota_bits(m, tab, cons, col, lin):
    s = tab[0][(m & U(32767)).astype(np.int64)].copy()
    for g in range(1, 4): s += tab[g][((m >> U(15 * g)) & U(32767)).astype(np.int64)]
    if cons: s += cons * _pares_distantes(m, 1, _TODOS)
    if col:
        for d in range(10, 60, 10): s += col * _pares_distantes(m, d, _TODOS)
    if lin:
        for d in range(1, 10): s += lin * _pares_distantes(m, d, _MESMA_LINHA[d])
    return s


def _embaralha(m, semente):
    with np.errstate(over="ignore"):
        x = np.bitwise_xor(m, U(semente)) + U(11400714819323198485)
        x = np.bitwise_xor(x, x >> U(30)) * U(13787848793156543929)
        x = np.bitwise_xor(x, x >> U(27)) * U(10723151780598845931)
        return np.bitwise_xor(x, x >> U(31))


def varrer(modelo, finalistas_masc=(), max_comuns=2, semente=2026, threads=1):
    """Percorre o universo em ordem lexicográfica: prefixo (a,b) x sufixo de 4 dezenas."""
    caudas = np.fromiter((x for c in combinations(range(60), 4) for x in c), dtype=np.int64, count=4 * comb(60, 4)).reshape(-1, 4)
    masc4 = np.zeros(len(caudas), dtype=U)
    for i in range(4): masc4 |= U(1) << caudas[:, i].astype(U)
    if len(np.unique(masc4)) != len(caudas): raise AssertionError("sufixos repetidos")
    soma4, maior4 = caudas.sum(1) + 4, caudas[:, 3]
    binom = lambda n, k: np.array([comb(int(x), k) for x in range(61)], dtype=np.int64)[n]
    idx4 = sum(binom(caudas[:, i], i + 3) for i in range(4))
    tab = _tabelas(modelo["dezenas"])
    impares0 = U(sum(1 << i for i in range(1, 60, 2)))  # posição ímpar (0-based) = dezena par
    baixas = U((1 << 30) - 1)
    linhas = [U(1023 << (10 * r)) for r in range(6)]
    visto = np.zeros(T_ESPERADO, dtype=np.uint8)
    esc = [U(x) for x in finalistas_masc]

    def prefixo(a):
        r = {"n": 0, "nota": 0, "hash": 0, "xor": 0, "lig": 0, "h": {k: np.zeros(346, dtype=np.int64) for k in
             ("soma", "amplitude", "pares", "baixos", "decadas", "consecutivos", "maior")}, "min": [None] * max(1, len(esc))}
        for b in range(a + 1, 56):
            ini = len(caudas) - comb(59 - b, 4)
            m = masc4[ini:] | U((1 << a) | (1 << b))
            s = nota_bits(m, tab, modelo["consecutivo"], modelo["mesma_coluna"], modelo["mesma_linha"])
            z = _embaralha(m, semente)
            r["n"] += len(m); r["nota"] += int(s.sum())
            with np.errstate(over="ignore"): 
                r["hash"] = (r["hash"] + int(np.add.reduce(z))) % (1 << 64)
                r["lig"] = (r["lig"] + int(np.add.reduce(np.multiply(s.view(U), z)))) % (1 << 64)
            r["xor"] ^= int(np.bitwise_xor.reduce(z))
            visto[idx4[ini:] + a + comb(b, 2)] = 1
            for k, v in (("soma", soma4[ini:] + a + b + 2), ("amplitude", maior4[ini:] - a), ("pares", np.bitwise_count(m & impares0)),
                         ("baixos", np.bitwise_count(m & baixas)), ("decadas", sum(((m & l) != 0).astype(np.int64) for l in linhas)),
                         ("consecutivos", np.bitwise_count(m & (m >> U(1)))), ("maior", maior4[ini:] + 1)):
                r["h"][k] += np.bincount(v, minlength=346)
            ok = np.ones(len(m), dtype=bool)
            for k in range(len(r["min"])):
                if k: ok &= np.bitwise_count(m & esc[k - 1]) <= max_comuns
                if not ok.any(): break
                ss = s[ok]; mn = ss.min()
                if r["min"][k] is not None and mn > r["min"][k][0]: continue
                e = ss == mn; zz = z[ok][e]; j = int(np.argmin(zz))
                c = (int(mn), int(zz[j]), int(m[ok][e][j]))
                r["min"][k] = c if r["min"][k] is None else min(r["min"][k], c)
        return r
    with ThreadPoolExecutor(threads) as ex: partes = list(ex.map(prefixo, range(55)))
    x = 0
    for p in partes: x ^= p["xor"]
    return {"n": sum(p["n"] for p in partes), "soma_nota": sum(p["nota"] for p in partes),
            "soma_hash": sum(p["hash"] for p in partes) % (1 << 64), "xor_hash": x, "soma_ligada": sum(p["lig"] for p in partes) % (1 << 64),
            "hist": {k: sum(p["h"][k] for p in partes).tolist() for k in partes[0]["h"]},
            "indices_cobertos": int(np.count_nonzero(visto)),
            "minimos": [min(p["min"][k] for p in partes if p["min"][k]) for k in range(max(1, len(esc)))]}


def nota_simples(jogo, modelo):
    """Terceira implementação: Python puro, direto da definição."""
    s = sum(modelo["dezenas"][d - 1] for d in jogo)
    for a, b in combinations(sorted(jogo), 2):
        if b - a == 1: s += modelo["consecutivo"]
        if a % 10 == b % 10: s += modelo["mesma_coluna"]
        if (a - 1) // 10 == (b - 1) // 10: s += modelo["mesma_linha"]
    return s


def _colex_simples(r):
    """Jogo de índice r (colex) por busca direta com inteiros do Python."""
    out = []
    for k in range(6, 0, -1):
        v = k - 1
        while comb(v + 1, k) <= r: v += 1
        out.append(v + 1); r -= comb(v, k)
    return out[::-1]


def auditar(modelo, principal, finalistas, max_comuns=2, semente=2026, threads=1, lotes=6, tam=1500):
    """Compara o motor principal com a segunda enumeração, fórmulas fechadas e lotes em Python puro. Devolve evidências."""
    from . import enumeracao as E  # só o objeto auditado
    t0 = time.time(); ev = []
    def conf(nome, ok, det=""): ev.append({"item": nome, "ok": bool(ok), "detalhe": str(det)})
    masc = [sum(1 << (d - 1) for d in f["dezenas"]) for f in finalistas]
    B = varrer(modelo, masc, max_comuns, semente, threads)
    conf("total = C(60,6) por fatorial", 60 * 59 * 58 * 57 * 56 * 55 // 720 == T_ESPERADO == principal["avaliadas"], principal["avaliadas"])
    conf("total na 2ª enumeração (lexicográfica)", B["n"] == T_ESPERADO, B["n"])
    conf("sem lacunas nem repetições: índices distintos marcados", B["indices_cobertos"] == T_ESPERADO, B["indices_cobertos"])
    conf("mesmo conjunto de jogos (soma e XOR de hash)", (B["soma_hash"], B["xor_hash"]) == (principal["soma_hash"], principal["xor_hash"]), f"{B['soma_hash']:016x}/{B['xor_hash']:016x}")
    conf("cada nota igual nas duas implementações (soma de hash x nota)", B["soma_ligada"] == principal["soma_ligada"], f"{B['soma_ligada']:016x}")
    conf("mesma soma de notas", B["soma_nota"] == principal["soma_nota"], B["soma_nota"])
    P = [(i, j) for i, j in combinations(range(1, 61), 2)]
    fech = sum(modelo["dezenas"]) * comb(59, 5) + comb(58, 4) * (modelo["consecutivo"] * sum(j - i == 1 for i, j in P)
           + modelo["mesma_coluna"] * sum(i % 10 == j % 10 for i, j in P) + modelo["mesma_linha"] * sum((i - 1) // 10 == (j - 1) // 10 for i, j in P))
    conf("soma de notas por fórmula fechada", fech == principal["soma_nota"], fech)
    ex = distribuicoes_exatas()
    for k, v in ((k, ex[k]) for k in principal["hist"]):
        a, b = principal["hist"][k], B["hist"][k]
        conf(f"distribuição de {k}: motor = 2ª enumeração = fórmula", a == v and b[:len(v)] == v and not any(b[len(v):]))
    conf("limites", _colex_simples(0) == [1, 2, 3, 4, 5, 6] and _colex_simples(T_ESPERADO - 1) == [55, 56, 57, 58, 59, 60]
         and E.unrank([0, T_ESPERADO - 1]).tolist() == [[1, 2, 3, 4, 5, 6], [55, 56, 57, 58, 59, 60]])
    inis = [0, T_ESPERADO - tam] + np.random.default_rng(semente).integers(0, T_ESPERADO - tam, lotes - 2).tolist()
    ok = True
    for i in inis:
        js = [_colex_simples(r) for r in range(i, i + tam)]
        ns = [nota_simples(j, modelo) for j in js]
        r = E.processar_lote(i, i + tam, modelo, semente=semente)
        ok &= js == E.unrank(np.arange(i, i + tam)).tolist() and r["soma_nota"] == sum(ns) and r["melhor"][0] == min(ns) and r["maior_nota"] == max(ns)
        ok &= ns == E.pontuar(js, modelo).tolist() and rank(js).tolist() == list(range(i, i + tam))
    conf(f"{len(inis)} lotes de {tam} jogos em Python puro (ordem, limites e notas)", ok, inis)
    conf("cada finalista é o mínimo também na 2ª enumeração", [m[2] for m in B["minimos"]] == masc and [m[0] for m in B["minimos"]] == [f["nota"] for f in finalistas])
    conf("notas dos finalistas em Python puro", all(nota_simples(f["dezenas"], modelo) == f["nota"] for f in finalistas))
    return {"aprovada": all(e["ok"] for e in ev), "evidencias": ev, "segundos": time.time() - t0}
