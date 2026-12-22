"""Quadra Maximizer: conjuntos de apostas simples com a MAIOR probabilidade possível de ao menos uma quadra (ou mais), com prova.

Cada jogo é premiado em 21.790 dos 50.063.860 sorteios. A união de n jogos não passa de n x 21.790 (cota da união).
Se dois jogos têm no máximo 1 dezena em comum, nenhum sorteio premia os dois: |D∩A| + |D∩B| <= |D| + |A∩B| <= 7 < 8.
Logo, qualquer conjunto assim ATINGE a cota e é ótimo. O script constrói os conjuntos e confere a união por enumeração.
Uso, na pasta do projeto: python3 .claude/skills/mega-sena/scripts/maximizar_quadra.py"""
import json, os, sys, time
from concurrent.futures import ThreadPoolExecutor
from itertools import combinations
from math import comb
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import numpy as np
from msq import cache, data, enumeracao as E, popularidade as P
from msq.combos import diversidade
from msq.core import TOTAL, amostrar, rank, unrank

ORCAMENTOS, PRECO, POR_JOGO = (6, 10, 15, 20, 22, 23, 25, 30), 6.0, comb(6, 4) * comb(54, 2) + 6 * 54 + 1


def premiados(jogo):
    """Índices de todos os sorteios em que o jogo faz 4, 5 ou 6 acertos (método 1: constrói os sorteios)."""
    fora = np.array([x for x in range(1, 61) if x not in set(jogo)]); s = [np.array([jogo])]
    s += [np.column_stack([np.tile(q, (54, 1)), fora]) for q in combinations(jogo, 5)]
    pf = fora[np.array(list(combinations(range(54), 2)))]; s += [np.column_stack([np.tile(q, (len(pf), 1)), pf]) for q in combinations(jogo, 4)]
    return rank(np.concatenate(s))


def uniao(jogos): return len(np.unique(np.concatenate([premiados(j) for j in jogos])))


def unioes(jogos):
    """União para 1, 2, ..., n jogos: conta cada sorteio no primeiro jogo que ele premia."""
    _, prim = np.unique(np.concatenate([premiados(j) for j in jogos]), return_index=True)
    return np.cumsum(np.bincount(prim // POR_JOGO, minlength=len(jogos)))


def por_enumeracao(jogos, lote=500_000):
    """Método 2: percorre os 50.063.860 sorteios e acha o primeiro jogo premiado em cada um. Devolve a união para 1, 2, ..., n jogos."""
    g = E.mascara(jogos)
    def um(a):
        m = E.mascara(unrank(np.arange(a, min(a + lote, TOTAL)))); prim = np.full(len(m), len(g))
        for i in range(len(g) - 1, -1, -1): prim[np.bitwise_count(m & g[i]) >= 4] = i
        return np.bincount(prim, minlength=len(g) + 1)
    with ThreadPoolExecutor(max(1, (os.cpu_count() or 2) - 1)) as ex: t = sum(ex.map(um, range(0, TOTAL, lote)))
    assert int(t.sum()) == TOTAL
    return np.cumsum(t[:-1]).tolist()


def main():
    t0 = time.time(); m = P.carregar("dados/modelo_popularidade.json"); jogos = [j["dezenas"] for j in json.load(open("resultados/selecao_final.json"))["jogos"]]
    # quanto dois jogos se sobrepõem na premiação, conforme as dezenas em comum
    base = [1, 2, 3, 4, 5, 6]; inter = {k: 2 * POR_JOGO - uniao([base, base[:k] + list(range(10, 16 - k))]) for k in range(6)}
    while len(jogos) < max(ORCAMENTOS):  # próximo jogo: o menos popular do universo com no máximo 1 dezena em comum com todos
        r = E.enumerar(m, cache.DIR, escolhidas=[int(x) for x in E.mascara(jogos)], tam_lote=1_000_000, threads=max(1, (os.cpu_count() or 2) - 1), max_comuns=1)
        jogos.append(E.de_mascara(r["melhor"][2]))
    print(f"jogos {time.time() - t0:.0f} s", file=sys.stderr)
    enum, rng, L = por_enumeracao(jogos), np.random.default_rng(2026), []
    print(f"enumeração {time.time() - t0:.0f} s", file=sys.stderr)
    g = data.carregar_ganhadores("dados/ganhadores.csv"); q100 = float(np.mean([g[c][5] for c in sorted(g)[-100:]]))
    sorteados = [amostrar(max(ORCAMENTOS), rng).tolist() for _ in range(200)]  # 200 apostadores com jogos ao acaso
    with ThreadPoolExecutor(max(1, (os.cpu_count() or 2) - 1)) as ex: R = np.array(list(ex.map(unioes, sorteados))) / TOTAL
    U = unioes(jogos)
    for n in ORCAMENTOS:
        u, ref = int(U[n - 1]), R[:, n - 1]
        L.append({"jogos": n, "custo": n * PRECO, "sorteios_premiados": u, "cota_maxima": n * POR_JOGO, "por_enumeracao": enum[n - 1], "prob": u / TOTAL, "um_em": round(TOTAL / u, 1), "passa_1pct": u * 100 > TOTAL,
                  "aleatorios_media": float(ref.mean()), "aleatorios_min": float(ref.min()), "aleatorios_max": float(ref.max()), "prob_quina_ou_mais": n * 325 / TOTAL, "prob_sena": n / TOTAL,
                  "retorno_medio_quadras": round(n * comb(6, 4) * comb(54, 2) / TOTAL * q100, 2), "diversidade": diversidade(jogos[:n])})
    minimo = next(n for n in range(1, 100) if n * POR_JOGO * 100 > TOTAL)
    mult = {k: {"custo": comb(k, 6) * PRECO, "prob": sum(comb(k, i) * comb(60 - k, 6 - i) for i in (4, 5, 6)) / TOTAL, "prob_mesmo_custo_em_simples": min(1, comb(k, 6) * POR_JOGO / TOTAL)} for k in (7, 8, 9)}
    aud = {"construção = enumeração = cota, em todos os orçamentos": all(l["sorteios_premiados"] == l["por_enumeracao"] == l["cota_maxima"] for l in L),
           "união prefixo a prefixo (1 a 30)": enum == [i * POR_JOGO for i in range(1, len(jogos) + 1)], "no máximo 1 dezena em comum": all(len(set(a) & set(b)) <= 1 for a, b in combinations(jogos, 2)),
           "interseção nula com 0 ou 1 em comum": inter[0] == inter[1] == 0, "jogos válidos e distintos": len({tuple(j) for j in jogos}) == len(jogos) and all(j == sorted(set(j)) and len(j) == 6 and 1 <= j[0] and j[-1] <= 60 for j in jogos),
           "nenhum conjunto aleatório passou do ótimo": all(l["aleatorios_max"] <= l["prob"] for l in L)}
    out = {"por_jogo": POR_JOGO, "minimo_para_1pct": minimo, "cota_com_um_a_menos": (minimo - 1) * POR_JOGO / TOTAL, "premio_quadra_medio_100_ultimos": round(q100, 2), "sobreposicao_por_dezenas_em_comum": inter,
           "orcamentos": L, "apostas_multiplas": mult, "jogos": jogos, "auditoria": aud, "aprovada": all(aud.values())}
    with open("resultados/maximizar_quadra.json", "w", encoding="utf-8") as f: json.dump(out, f, ensure_ascii=False, indent=1)
    for l in L: print({k: v for k, v in l.items() if k != "diversidade"}, l["diversidade"]["dezenas_cobertas"], l["diversidade"]["max_em_comum"])
    print({k: v for k, v in out.items() if k not in ("orcamentos", "jogos")})
    for i, j in enumerate(jogos, 1): print(i, " ".join(f"{x:02d}" for x in j), round(float(E.pontuar([j], m)[0] / 1e6), 2))
    print(f"{time.time() - t0:.0f} s")


if __name__ == "__main__": main()
