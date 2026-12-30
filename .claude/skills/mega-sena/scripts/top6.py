"""Top 6: otimização CONJUNTA de seis jogos (critérios em docs/CRITERIOS.md, 30/12/2026).
Ordem: (1) maior chance exata de quadra; (2) maior prêmio relativo previsto, limitado ao já observado; (3) menor nota do pior jogo; (4) menor soma.
Uso, na pasta do projeto: python3 .claude/skills/mega-sena/scripts/top6.py"""
import json, os, sys, time
from concurrent.futures import ThreadPoolExecutor
from itertools import combinations
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numba, numpy as np
import maximizar_quadra as Q
from msq import analysis as A, auditoria as U, data, enumeracao as E, popularidade as P
from msq.combos import caracteristicas, diversidade
from msq.core import TOTAL, amostrar, onehot, unrank
from msq.simulate import _holm

ESFORCO = {1: (180, 4_000_000)}  # mais busca na configuração que atinge os dois primeiros tetos
TH = max(1, (os.cpu_count() or 2) - 1); POOL = lambda f, xs: list(ThreadPoolExecutor(TH).map(f, xs))


@numba.njit(cache=True, nogil=True)
def recozer(w, teto, comuns, semente, passos):
    """Recozimento simulado sobre conjuntos de 6 jogos. Energia: prêmio limitado; depois pior nota; depois soma."""
    np.random.seed(semente); J = np.zeros((6, 6), np.int64); M = np.zeros((6, 60), np.bool_)
    for g in range(6):
        for i in range(6): J[g, i] = g * 6 + i; M[g, g * 6 + i] = True
    I = np.zeros((6, 6), np.int64); nota = np.zeros(6)
    for g in range(6): nota[g] = w[J[g]].sum()
    def_e = 1e18; e = def_e; me = def_e; mJ = J.copy()
    for s in range(passos):
        T = 0.5 * (1e-6 / 0.5) ** (s / passos)
        g = np.random.randint(6); i = np.random.randint(6); y = np.random.randint(60); x = J[g, i]
        if M[g, y]: continue
        ok = True
        for h in range(6):
            if h != g and I[g, h] - M[h, x] + M[h, y] > comuns: ok = False; break
        if not ok: continue
        ant = nota[g]; nota[g] = ant - w[x] + w[y]
        f = 0.0; pior = -1e18; so = 0.0
        for h in range(6): f += min(teto, np.exp(-nota[h])); pior = max(pior, nota[h]); so += nota[h]
        ne = -f + 0.02 * pior + 0.0005 * so
        if ne <= e or np.random.random() < np.exp((e - ne) / T):
            e = ne; J[g, i] = y; M[g, x] = False; M[g, y] = True
            for h in range(6):
                if h != g: v = M[h, y] * 1 - M[h, x] * 1; I[g, h] += v; I[h, g] += v
            if e < me - 1e-12: me = e; mJ[:] = J
        else: nota[g] = ant
    return mJ


def otimizar(pesos, corte, comuns, partidas=24, passos=1_500_000):
    """Várias partidas com sementes fixas; compara pelos critérios exatos, em inteiros. Com `corte`, a nota abaixo dele não rende mais prêmio."""
    w = np.array(pesos["dezenas"]) / 1e6; teto = float(np.exp(-corte / 1e6))
    def um(s):
        js = [sorted((x + 1).tolist()) for x in recozer(w, teto, comuns, s, passos)]
        n = [U.nota_simples(j, pesos) for j in js]; js = [j for _, j in sorted(zip(n, js))]; n.sort()
        return (-round(sum(min(teto, float(np.exp(-x / 1e6))) for x in n), 9), n[-1], sum(n), js)
    R = sorted(POOL(um, range(1, partidas + 1))); return R[0], sum(r[:3] == R[0][:3] for r in R)


def cota_soma(w, pares=15):
    """Menor soma de notas possível com no máximo 1 em comum: 36 vagas; usar uma dezena r vezes gasta r(r-1)/2 dos 15 pares de jogos."""
    dp = {(0, 0): 0}
    for x in w:
        nv = {}
        for (v, p), c in dp.items():
            for r in range(7):
                k = (v + r, p + r * (r - 1) // 2)
                if k[0] > 36 or k[1] > pares: break
                if c + r * x < nv.get(k, 1 << 60): nv[k] = c + r * x
        dp = nv
    return min(c for (v, _), c in dp.items() if v == 36)


def main():
    t0 = time.time(); h = data.carregar("dados/megasena.csv"); d = h.dezenas.astype(int); m = P.carregar("dados/modelo_popularidade.json"); g = data.carregar_ganhadores("dados/ganhadores.csv"); corte = m["relatorio"]["faixa_observada"][0]
    ms = json.load(open("resultados/modelo_sorteio.json"))["aprovados"]
    if ms: sys.exit(f"há indicadores do sorteio aprovados {ms}: incluir no objetivo antes de otimizar")
    conf = {}
    for c in (0, 1, 2, 3):
        (f, pior, soma, js), igual = otimizar(m, corte, c, *ESFORCO.get(c, ())); u = Q.uniao(js)
        conf[c] = {"jogos": js, "premio_relativo": -f / 6, "pior_nota": pior, "soma_notas": soma, "prob_quadra": u / TOTAL, "sorteios_quadra": u, "partidas_iguais": igual, **diversidade(js)}
        print(c, {k: v for k, v in conf[c].items() if k != "jogos"}, f"{time.time() - t0:.0f}s", flush=True)
    ordem = sorted(conf, key=lambda c: (-conf[c]["sorteios_quadra"], -round(conf[c]["premio_relativo"], 9), conf[c]["pior_nota"], conf[c]["soma_notas"])); C = conf[ordem[0]]; js = C["jogos"]
    teto = float(np.exp(-corte / 1e6)); cota = cota_soma(m["dezenas"])
    # universo inteiro: posição de cada jogo, com duas implementações da nota
    notas = [U.nota_simples(j, m) for j in js]; tab = U._tabelas(m["dezenas"]); L = 500_000
    def lote(a):
        x = unrank(np.arange(a, min(a + L, TOTAL))); s = E.pontuar(x, m); mk = E.mascara(x)
        b = np.max([np.bitwise_count(mk & z) for z in E.mascara(js)], axis=0)
        return len(x), int((s == U.nota_bits(mk, tab, 0, 0, 0)).sum()), np.array([(s < q).sum() for q in notas]), int((s <= corte).sum()), np.bincount(b, minlength=7)
    Z = POOL(lote, range(0, TOTAL, L)); tot, igu, abaixo, no_teto = sum(z[0] for z in Z), sum(z[1] for z in Z), sum(z[2] for z in Z), sum(z[3] for z in Z); cob = sum(z[4] for z in Z)
    print(f"universo {time.time() - t0:.0f}s", flush=True)
    H = onehot(js).astype(int) @ onehot(d).astype(int).T; aleat = np.array(POOL(lambda s: Q.uniao(amostrar(6, np.random.default_rng([5, s])).tolist()), range(400))) / TOTAL
    J = [{"dezenas": j, "nota": n, "premio_relativo_limitado": round(min(teto, float(np.exp(-n / 1e6))), 3), "menos_populares_que_ele": int(k), "percentil": round(k / TOTAL * 100, 3), "historico": np.bincount(H[i], minlength=7).tolist(),
          **{q: int(v[0]) for q, v in caracteristicas(np.array([j])).items() if q in ("soma", "amplitude", "pares", "decadas")}} for i, (j, n, k) in enumerate(zip(js, notas, abaixo))]
    # teste honesto do MÉTODO: pesos de antes do teste, mesma otimização, concursos nunca vistos
    p0 = m["pesos_antes_do_teste"]; ini = m["relatorio"]["primeiro_concurso_teste"]; ia = [i for i, c in enumerate(h.concursos) if int(c) < ini and int(c) in g][-800:]
    c0 = int(E.pontuar(d[ia], p0).min()); (_, _, _, jt), _ = otimizar(p0, c0, 1); dt = d[h.concursos >= ini]; ht = onehot(jt).astype(int) @ onehot(dt).astype(int).T
    rng = np.random.default_rng(6); aj = onehot(amostrar(60_000, rng)).astype(np.float32) @ onehot(dt).astype(np.float32).T; teste = {"jogos": jt, "concursos": len(dt), "primeiro": ini}
    from scipy.stats import beta
    for nome, k in (("quadra", 4), ("quina", 5), ("sena", 6)):
        o = int((ht == k).sum()); N = ht.size; r = (aj == k).sum(1).reshape(-1, 6).sum(1)
        teste[nome] = {"obtidas": o, "taxa": o / N, "ic95_taxa": [float(beta.ppf(.025, o, N - o + 1)) if o else 0.0, float(beta.ppf(.975, o + 1, N - o))], "aleatorios_media": float(r.mean()), "aleatorios_p95": float(np.percentile(r, 95)), "p": A.p_mc(r, o, "maior")}
    ph = _holm({k: teste[k]["p"] for k in ("quadra", "quina", "sena")}); [teste[k].update(p_holm=ph[k]) for k in ph]
    y = {int(c): g[int(c)][5] for c in h.concursos if int(c) >= ini}; ps = E.pontuar(dt, p0); pr = np.array([y[int(c)] for c in h.concursos if int(c) >= ini]); q = np.argsort(ps); teste["premio_quadra_real"] = {"quinto_menos_popular": float(np.median(pr[q[:len(q) // 5]])), "quinto_mais_popular": float(np.median(pr[q[-(len(q) // 5):]]))}
    est = P.estabilidade(h, g, m, js); mat = [[len(set(a) & set(b)) for b in js] for a in js]; en = Q.por_enumeracao(js)[-1]
    aud = {"universo completo (50.063.860) com notas iguais em 2 implementações": tot == igu == TOTAL, "6 jogos válidos, distintos e em ordem": len({tuple(j) for j in js}) == 6 and all(j == sorted(set(j)) and len(j) == 6 and 1 <= j[0] and j[-1] <= 60 for j in js),
           "chance de quadra: construção = enumeração": Q.uniao(js) == en == int(cob[4:].sum()), "chance de quadra atinge o teto teórico": en == 6 * Q.POR_JOGO, "prêmio limitado atinge o teto teórico": all(n <= corte for n in notas),
           "soma respeita a cota": sum(notas) >= cota, "histórico em Python puro": all(j["historico"] == [sum(len(set(j["dezenas"]) & set(s)) == k for s in d.tolist()) for k in range(7)] for j in J),
           "reproduz com as mesmas sementes": otimizar(m, corte, ordem[0], *ESFORCO.get(ordem[0], ()))[0][3] == js, "estável a mudanças nos pesos": est["estavel"]}
    out = {"base_sha256": data._sha("dados/megasena.csv"), "modelo_hash": P.hash_pesos(m), "max_em_comum": ordem[0], "configuracoes": conf, "corte_premio": corte, "teto_premio": teto, "combinacoes_no_teto": no_teto, "jogos": J, "matriz_intersecao": mat,
           "cobertura": {"quadruplas_distintas": len({q for j in js for q in combinations(j, 4)}), "quintuplas_distintas": len({q for j in js for q in combinations(j, 5)}), "sorteios_por_melhor_acerto": cob.tolist(), "um_em": {k: round(TOTAL / int(cob[k:].sum())) for k in (3, 4, 5, 6)}, "aleatorio_media_quadra": float(aleat.mean()), "aleatorio_min": float(aleat.min()), "aleatorio_max": float(aleat.max())},
           "otimalidade": {"pior_nota": C["pior_nota"], "cota_pior_nota": -(-cota // 6), "soma": sum(notas), "cota_soma": cota}, "diversidade": diversidade(js), "teste_do_metodo": teste, "estabilidade": est, "auditoria": aud, "aprovada": all(aud.values())}
    with open("resultados/top6.json", "w", encoding="utf-8") as f: json.dump(out, f, ensure_ascii=False, indent=1)
    for k in ("max_em_comum", "teto_premio", "combinacoes_no_teto", "matriz_intersecao", "cobertura", "otimalidade", "diversidade", "teste_do_metodo", "estabilidade", "auditoria", "aprovada"): print(k, out[k])
    for j in J: print(j)
    print(f"{time.time() - t0:.0f} s; sha256 {data._sha('resultados/top6.json')}")


if __name__ == "__main__": main()
