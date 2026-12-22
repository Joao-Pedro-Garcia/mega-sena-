"""Pontuação vetorizada de combinações, otimizador de carteira e ranking final.

A pontuação NÃO mede chance de acerto (todas as combinações têm a mesma).
Ela estima popularidade (quanto a combinação se parece com escolhas humanas
comuns, que dividem prêmio) e equilíbrio estrutural, para evitar jogos
"de padrão" e montar carteiras sem sobreposição.
"""
import heapq
import numpy as np
from .core import rank, amostrar, TOTAL

PESOS_PADRAO = {"datas": 1.0, "sequencia": 1.0, "volante": 0.6, "progressao": 1.2, "repetido": 5.0, "multiplos": 0.4}


def caracteristicas(c):
    """c: (n,6) dezenas ordenadas. Devolve dict de vetores (n,)."""
    c = np.asarray(c, dtype=np.int16)
    dif = np.diff(c, axis=1)
    linha = (c - 1) // 10
    col = (c - 1) % 10
    linhas_ocup = (np.diff(np.sort(linha, 1), axis=1) != 0).sum(1) + 1
    cols_ocup = (np.diff(np.sort(col, 1), axis=1) != 0).sum(1) + 1
    return {
        "soma": c.sum(1, dtype=np.int32),
        "pares": (c % 2 == 0).sum(1),
        "baixos": (c <= 30).sum(1),
        "ate31": (c <= 31).sum(1),
        "consecutivos": (dif == 1).sum(1),
        "dif_iguais_max": _max_iguais(dif),
        "decadas": (np.diff(np.sort(linha, 1), axis=1) != 0).sum(1) + 1,
        "linhas": linhas_ocup, "colunas": cols_ocup,
        "mult5": (c % 5 == 0).sum(1),
    }


def _max_iguais(dif):
    """Maior quantidade de diferenças iguais entre vizinhos (indica progressão aritmética)."""
    s = np.sort(dif, axis=1)
    run = np.ones(s.shape[0], dtype=np.int16); best = run.copy()
    for i in range(1, s.shape[1]):
        run = np.where(s[:, i] == s[:, i - 1], run + 1, 1); best = np.maximum(best, run)
    return best


def popularidade(c, ranks_passados=None, pesos=PESOS_PADRAO):
    """Índice heurístico de popularidade (maior = mais gente costuma jogar parecido)."""
    f = caracteristicas(c)
    p = (pesos["datas"] * np.clip(f["ate31"] - 4, 0, None)           # só datas de aniversário
         + pesos["sequencia"] * np.clip(f["consecutivos"] - 1, 0, None)  # sequências
         + pesos["volante"] * ((f["linhas"] <= 2) | (f["colunas"] <= 2))  # desenhos no volante
         + pesos["progressao"] * np.clip(f["dif_iguais_max"] - 2, 0, None)
         + pesos["multiplos"] * np.clip(f["mult5"] - 3, 0, None))
    if ranks_passados is not None and len(ranks_passados):
        p = p + pesos["repetido"] * np.isin(rank(c), ranks_passados)  # repetir sorteio passado é popular
    return p.astype(float)


def equilibrio(c, faixas):
    """0 = dentro das faixas típicas (soma, pares, baixos, décadas); soma 1 por faixa violada."""
    f = caracteristicas(c)
    pen = np.zeros(len(c))
    for k, (lo, hi) in faixas.items():
        pen += (f[k] < lo) | (f[k] > hi)
    return pen


FAIXAS_PADRAO = {"soma": (120, 246), "pares": (2, 4), "baixos": (2, 4), "decadas": (4, 6)}


def pontuar(c, ranks_passados=None, faixas=FAIXAS_PADRAO):
    """Pontuação: menor é melhor = menos popular e estruturalmente equilibrada."""
    return popularidade(c, ranks_passados) + 0.5 * equilibrio(c, faixas)


def melhores(n_candidatos, top, rng, ranks_passados=None, bloco=500_000):
    """Avalia milhões de combinações uniformes em blocos; guarda só as `top` melhores."""
    heap = []  # (-pontuação, rank)
    vistos = set()
    feitos = 0
    while feitos < n_candidatos:
        k = min(bloco, n_candidatos - feitos)
        c = amostrar(k, rng)
        s = pontuar(c, ranks_passados)
        r = rank(c)
        sel = np.argpartition(s, min(top, k - 1))[:top * 2] if k > top else np.arange(k)
        for i in sel:
            ri = int(r[i])
            if ri in vistos: continue
            item = (-float(s[i]), -ri)
            if len(heap) < top * 4:
                heapq.heappush(heap, item); vistos.add(ri)
            elif item > heap[0]:
                old = heapq.heappushpop(heap, item); vistos.add(ri); vistos.discard(-old[1])
        feitos += k
    heap.sort(reverse=True)
    return [(-ri, -ns) for ns, ri in heap], feitos


def carteira(candidatos, k=10, max_comuns=2):
    """Escolha gulosa de k jogos entre candidatos (rank, pontuação), com no máximo
    `max_comuns` dezenas em comum entre quaisquer dois jogos e maior cobertura de dezenas."""
    from .core import unrank
    if not candidatos: return []
    ranks = np.array([r for r, _ in candidatos]); notas = np.array([s for _, s in candidatos])
    combos = unrank(ranks)
    sets = [set(map(int, x)) for x in combos]
    escolhidos, cobertas = [], set()
    ordem = np.lexsort((ranks, notas))
    while len(escolhidos) < k:
        melhor, chave = None, None
        for i in ordem:
            if i in escolhidos: continue
            if any(len(sets[i] & sets[j]) > max_comuns for j in escolhidos): continue
            ch = (-len(sets[i] - cobertas), notas[i])
            if chave is None or ch < chave: melhor, chave = i, ch
        if melhor is None: break
        escolhidos.append(melhor); cobertas |= sets[melhor]
    return [(sorted(sets[i]), float(notas[i])) for i in escolhidos]
