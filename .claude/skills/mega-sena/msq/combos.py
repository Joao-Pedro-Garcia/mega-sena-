"""Características descritivas e diversidade de jogos (vetorizado).

A nota usada na classificação é estimada de dados reais (popularidade.py) e aplicada ao universo inteiro (enumeracao.py).
"""
import numpy as np


def caracteristicas(c):
    """c: (n,6) dezenas ordenadas. Devolve dict de vetores (n,)."""
    c = np.asarray(c, dtype=np.int16)
    dif = np.diff(c, axis=1)
    linha = (c - 1) // 10
    col = (c - 1) % 10
    linhas_ocup = (np.diff(np.sort(linha, 1), axis=1) != 0).sum(1) + 1
    cols_ocup = (np.diff(np.sort(col, 1), axis=1) != 0).sum(1) + 1
    return {
        "soma": c.sum(1, dtype=np.int32), "amplitude": c[:, 5] - c[:, 0],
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


def diversidade(jogos):
    """Descreve a sobreposição da carteira. Não é chance de acerto: 5 jogos distintos têm sempre 5 em C(60,6)."""
    js = [set(map(int, j)) for j in jogos]
    com = [len(js[a] & js[b]) for a in range(len(js)) for b in range(a + 1, len(js))]
    rep = {}
    for j in js:
        for x in j: rep[x] = rep.get(x, 0) + 1
    return {"dezenas_cobertas": len(rep), "max_em_comum": max(com, default=0),
            "media_em_comum": float(np.mean(com)) if com else 0.0,
            "media_em_comum_acaso": 0.6, "repetidas": dict(sorted((k, v) for k, v in rep.items() if v > 1))}
