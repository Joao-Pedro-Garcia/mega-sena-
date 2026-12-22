"""Seleção final (regra em docs/CRITERIOS.md): entre o 1% menos popular do universo, os jogos que mais teriam sido premiados nos
sorteios já realizados. Descreve popularidade e PASSADO; não é chance futura.
Uso, na pasta do projeto: python3 .claude/skills/mega-sena/scripts/selecao_final.py"""
import json, os, sys, time
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from melhores_do_historico import BINOM, TOTAL, acertos, data, melhores, np, premiadas, unrank  # mesmo contador, sem duplicar
from msq import auditoria as U, enumeracao as E, popularidade as P
from msq.analysis import _sorteios, p_mc
from msq.combos import caracteristicas, diversidade
from msq.core import onehot

LOTE = 500_000


def em_lotes(fn):
    with ThreadPoolExecutor(max(1, (os.cpu_count() or 2) - 1)) as ex: return list(ex.map(fn, range(0, TOTAL, LOTE)))


def selecionar(c, nota, d, k=6, comuns=1, fracao=100):
    corte = np.partition(nota, TOTAL // fracao - 1)[TOTAL // fracao - 1]
    r = np.flatnonzero(nota <= corte); js = unrank(r)
    t3, tot = np.zeros(len(r), int), np.zeros(len(r), int)
    for i in range(0, len(r), 20_000): a = acertos(js[i:i + 20_000], d); t3[i:i + 20_000] = (a == 3).sum(1); tot[i:i + 20_000] = a.sum(1, dtype=int)
    ordem, esc = np.lexsort((r, nota[r], -tot, -t3, -c[r].astype(int))), []
    for i in ordem:
        if all(len(set(js[i].tolist()) & set(js[e].tolist())) <= comuns for e in esc): esc.append(int(i))
        if len(esc) == k: return int(corte), r, js, t3, tot, esc


def main():
    t0 = time.time(); h = data.carregar("dados/megasena.csv"); d = h.dezenas.astype(int); n = len(d); m = P.carregar("dados/modelo_popularidade.json")
    c = premiadas(d.astype(np.int64) - 1, BINOM, TOTAL)
    nota = np.empty(TOTAL, np.int32); tab = U._tabelas(m["dezenas"])
    def pontua(a):
        x = unrank(np.arange(a, min(a + LOTE, TOTAL))); nota[a:a + LOTE] = E.pontuar(x, m)
        return int((U.nota_bits(E.mascara(x), tab, m["consecutivo"], m["mesma_coluna"], m["mesma_linha"]) == nota[a:a + LOTE]).sum())
    iguais = sum(em_lotes(pontua)); print(f'notas {time.time() - t0:.0f} s', file=sys.stderr)
    corte, r, js, t3, tot, esc = selecionar(c, nota, d)
    print(f'selecao {time.time() - t0:.0f} s', file=sys.stderr)
    media = nota.mean(dtype=np.float64); J = []
    for i in esc:
        x = js[i].tolist(); a = acertos(js[i:i + 1], d)[0]; f = {k: int(v[0]) for k, v in caracteristicas(js[i:i + 1]).items()}
        J.append({"dezenas": x, "nota": int(nota[r[i]]), "percentil_popularidade": round(float((nota < nota[r[i]]).mean() * 100), 3),
                  "premio_quadra_vs_medio": round(float(np.exp((media - nota[r[i]]) / P.ESCALA)), 2), "extrapolado": bool(nota[r[i]] < m["relatorio"]["faixa_observada"][0]),
                  "sorteios_por_acertos": [int((a == q).sum()) for q in range(7)], "premiado_por_terco": [int((p >= 4).sum()) for p in np.array_split(a, 3)],
                  "ternos_por_terco": [int((p == 3).sum()) for p in np.array_split(a, 3)], "soma": f["soma"], "amplitude": f["amplitude"], "pares": f["pares"], "decadas": f["decadas"]})
    # auditoria: contagem por bits em TODOS os candidatos e conferência final em Python puro
    mk, md = E.mascara(js), E.mascara(d); q4 = np.zeros(len(r), int); q3 = q4.copy(); qt = q4.copy()
    for s in md: b = np.bitwise_count(mk & s); q4 += b >= 4; q3 += b == 3; qt += b
    puro = [[sum(sum(z in s for z in j["dezenas"]) == q for s in d.tolist()) for q in range(7)] for j in J]
    ch = sorted(range(len(r)), key=lambda i: (-q4[i], -q3[i], -qt[i], nota[r[i]], r[i])); e2 = []
    for i in ch:
        if all(int(np.bitwise_count(mk[i] & mk[e])) <= 1 for e in e2): e2.append(i)
        if len(e2) == 6: break
    aud = {"contagem de premiadas = 21.790 por sorteio": int(c.sum(dtype=np.int64)) == n * 21790, "notas iguais nas duas implementações (universo)": iguais == TOTAL == len(c),
           "histórico dos candidatos por bits": bool((q4 == c[r]).all() and (q3 == t3).all() and (qt == tot).all()),
           "mesmos 6 jogos por outra implementação": [js[i].tolist() for i in e2] == [j["dezenas"] for j in J], "acertos em Python puro": puro == [j["sorteios_por_acertos"] for j in J],
           "6 jogos distintos, válidos e em ordem": len({tuple(j["dezenas"]) for j in J}) == 6 and all(len(set(j["dezenas"])) == 6 and sorted(j["dezenas"]) == j["dezenas"] and 1 <= j["dezenas"][0] and j["dezenas"][-1] <= 60 for j in J)}
    # o desempenho passado continua depois? campeãs dos primeiros 80% medidas nos 20% finais, contra 20.000 sorteios simulados
    k = int(n * .8); c1 = premiadas(d[:k].astype(np.int64) - 1, BINOM, TOTAL); lim = int(np.sort(np.partition(c1, TOTAL - 10_000)[-10_000:])[0]); top = np.flatnonzero(c1 >= lim)
    mt = E.mascara(unrank(top)); taxa = lambda S: np.array([(np.bitwise_count(mt & s) >= 4).mean() for s in E.mascara(S)])
    rng = np.random.default_rng(77); real = taxa(d[k:]); nulo = taxa(np.sort(_sorteios(rng, 20_000), 1)); q = onehot(unrank(top)).mean(0)
    na = np.array([onehot(_sorteios(rng, n - k)).dot(q).mean() for _ in range(4000)]); hit = float(onehot(d[k:]).dot(q).mean())
    fut = {"antes": k, "depois": n - k, "campeas": len(top), "premios_antes_minimo": lim, "taxa_premio_antes": float(c1[top].mean() / k), "taxa_premio_depois": float(real.mean()), "taxa_acaso": 21790 / TOTAL,
           "p_taxa": p_mc(rng.choice(nulo, (4000, n - k)).mean(1), real.mean(), "dois"), "acertos_depois": hit, "p_acertos": p_mc(na, hit, "dois")}
    mj = E.mascara([j["dezenas"] for j in J])
    cv = sum(em_lotes(lambda a: np.bincount(np.max([np.bitwise_count(E.mascara(unrank(np.arange(a, min(a + LOTE, TOTAL)))) & z) for z in mj], axis=0), minlength=7)))
    out = {"combinacoes": len(c), "sorteios": n, "base_sha256": data._sha("dados/megasena.csv"), "modelo_hash": P.hash_pesos(m), "candidatos": len(r), "corte_nota": corte,
           "jogos": J, "diversidade": diversidade([j["dezenas"] for j in J]), "chance_carteira_1_em": {q: round(TOTAL / int(cv[q:].sum())) for q in (4, 5, 6)}, "passado_x_futuro": fut, "auditoria": aud, "aprovada": all(aud.values())}
    if not out["aprovada"]: print(json.dumps(aud, ensure_ascii=False, indent=1)); sys.exit("AUDITORIA REPROVADA: nada foi salvo")
    with open("resultados/selecao_final.json", "w", encoding="utf-8") as f: json.dump(out, f, ensure_ascii=False, indent=1)
    print(json.dumps({**out, "jogos": None}, ensure_ascii=False, indent=1))
    for j in J: print(j)
    print(f"{time.time() - t0:.0f} s; sha256 {data._sha('resultados/selecao_final.json')}")


if __name__ == "__main__": main()
