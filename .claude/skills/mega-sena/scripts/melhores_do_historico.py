"""Confere as 50.063.860 combinações contra todos os sorteios e lista as que mais teriam sido premiadas.
Descreve o PASSADO; não é chance futura. Uso, na pasta do projeto: python3 .claude/skills/mega-sena/scripts/melhores_do_historico.py
Ordem: vezes com 4+ acertos; depois ternos; depois acertos totais; depois índice. Entre os jogos, no máximo 1 dezena em comum."""
import json, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from concurrent.futures import ThreadPoolExecutor
import numba, numpy as np
from msq import data
from msq.core import BINOM, TOTAL, onehot, rank, unrank
from msq.analysis import _sorteios


@numba.njit(cache=True, nogil=True)
def _marca(c, v, B):
    x = v.copy()
    for i in range(1, 6):
        k = x[i]; j = i - 1
        while j >= 0 and x[j] > k: x[j + 1] = x[j]; j -= 1
        x[j + 1] = k
    r = 0
    for i in range(6): r += B[x[i], i + 1]
    c[r] += 1


@numba.njit(cache=True, nogil=True)
def premiadas(d, B, total):
    """c[r] = em quantos sorteios a combinação r faz 4, 5 ou 6 acertos. Para cada sorteio, marca todas as 21.790 premiadas."""
    c = np.zeros(total, np.uint8); v = np.empty(6, np.int64); fora = np.empty(54, np.int64)
    for t in range(d.shape[0]):
        s = d[t]; k = 0
        for x in range(60):
            if not (s == x).any(): fora[k] = x; k += 1
        v[:] = s; _marca(c, v, B)
        for a in range(6):
            for i in range(54):
                v[:] = s; v[a] = fora[i]; _marca(c, v, B)
            for b in range(a + 1, 6):
                for i in range(54):
                    for j in range(i + 1, 54):
                        v[:] = s; v[a] = fora[i]; v[b] = fora[j]; _marca(c, v, B)
    return c


def acertos(js, d): return (onehot(js).astype(np.float32) @ onehot(d).astype(np.float32).T).astype(np.int8)  # exato: valores de 0 a 6


def melhores(d, k=6, comuns=1):
    c = premiadas(np.asarray(d, dtype=np.int64) - 1, BINOM, TOTAL)
    assert int(c.sum(dtype=np.int64)) == len(d) * 21790  # contagem exata: C(6,4)C(54,2) + 6*54 + 1 por sorteio
    corte = int(c.max())
    while True:  # tudo que fica abaixo do corte é pior que qualquer candidato: a escolha é exata no universo inteiro
        r = np.flatnonzero(c >= corte); js = unrank(r); H = np.concatenate([acertos(b, d) for b in np.array_split(js, len(js) // 5000 + 1)]) if len(r) < 200_000 else None
        t3, tot = (H == 3).sum(1), H.sum(1, dtype=int); esc = []
        for i in np.lexsort((r, -tot, -t3, -c[r].astype(int))):
            if all(len(set(js[i]) & set(js[e])) <= comuns for e in esc): esc.append(i)
            if len(esc) == k: return c, [(js[i].tolist(), [int((H[i] == n).sum()) for n in range(7)]) for i in esc], corte
        corte -= 1


if __name__ == "__main__":
    t0 = time.time(); h = data.carregar("dados/megasena.csv"); d = h.dezenas.astype(int); n = len(d)
    c, J, corte = melhores(d); cont = np.bincount(c)
    assert all(sum(sum(x in s for x in j) >= 4 for s in d.tolist()) == sum(a[4:]) for j, a in J)  # confere em Python puro
    assert all(c[rank(np.array([j]))[0]] == sum(a[4:]) for j, a in J)
    print(f"{len(c)} combinações x {n} sorteios; distribuição de vezes premiadas: {cont.tolist()}")
    for i, (j, a) in enumerate(J, 1): print(i, " ".join(f"{x:02d}" for x in j), "ternos/quadras/quinas/senas:", a[3:], "média", round(sum(k * x for k, x in enumerate(a)) / n, 3))
    # prova de fogo: escolher só com os primeiros 80% e medir nos 20% seguintes
    m = int(n * .8); c1, J1, _ = melhores(d[:m]); lim = np.sort(np.partition(c1, TOTAL - 10_000)[-10_000:])[0]
    top = np.flatnonzero(c1 >= lim); A = np.concatenate([acertos(b, d[m:]) for b in np.array_split(unrank(top), len(top) // 5000 + 1)])
    fut = {"sorteios_antes": m, "sorteios_depois": n - m, "campeas": len(top), "minimo_premios_antes": int(lim), "taxa_antes": float(c1[top].mean() / m),
           "media_acertos_depois": float(A.mean()), "taxa_premio_depois": float((A >= 4).mean()), "taxa_premio_acaso": 21790 / TOTAL,
           "seis_jogos_antes": [sum(a[4:]) for _, a in J1], "seis_jogos_depois": (acertos(np.array([j for j, _ in J1]), d[m:]) >= 4).sum(1).tolist()}
    print(json.dumps(fut, indent=1))
    rec = lambda s: int(premiadas(np.sort(_sorteios(np.random.default_rng(s), n), 1).astype(np.int64) - 1, BINOM, TOTAL).max())
    with ThreadPoolExecutor(max(1, (os.cpu_count() or 2) - 1)) as ex: ac = list(ex.map(rec, range(12)))
    print("recorde real", int(c.max()), "| recorde em 12 históricos aleatórios", ac)
    with open("resultados/melhores_do_historico.json", "w", encoding="utf-8") as f:
        json.dump({"combinacoes": len(c), "sorteios": n, "base_hash": h.fonte_hash, "vezes_premiadas": cont.tolist(), "jogos": [{"dezenas": j, "sorteios_por_acertos": a} for j, a in J], "teste_no_futuro": fut, "recorde_no_acaso": ac}, f, ensure_ascii=False, indent=1)
    print(f"{time.time() - t0:.0f} s")
