#!/usr/bin/env python3
"""CLI do MEGA SENA QUANT PRO. Uso: python3 msq.py <comando> [--dados CSV] [--json]

Comandos: importar ARQUIVO, baixar (Caixa), atualizar (dataset aberto), validar, historico, frequencia, atraso, pares,
estatistica, modelo, benchmark, otimizar, montecarlo, padroes, temporal, entropia, backtest, testar, ranking, tudo
"""
import argparse, json, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import numpy as np
from msq import AVISO, data, analysis as A, simulate as S, combos as C, ranking as R, benchmark as B, enumeracao as E, cache

DADOS = os.environ.get("MSQ_DADOS", os.path.join(os.getcwd(), "dados", "megasena.csv"))
RES = os.environ.get("MSQ_RESULTADOS", os.path.join(os.getcwd(), "resultados"))


def _json(x):
    def conv(o):
        if isinstance(o, np.integer): return int(o)
        if isinstance(o, np.floating): return float(o)
        if isinstance(o, np.ndarray): return o.tolist()
        return str(o)
    return json.dumps(x, ensure_ascii=False, indent=1, default=conv)


def _jogos(txt):
    out = []
    for g in txt.split(";"):
        ns = sorted(int(x) for x in g.replace(",", " ").split())
        if len(ns) != 6 or len(set(ns)) != 6 or not all(1 <= n <= 60 for n in ns):
            sys.exit(f"jogo inválido: {g!r} (6 dezenas distintas de 1 a 60)")
        out.append(ns)
    return np.array(out)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("comando")
    ap.add_argument("arquivo", nargs="?", help="planilha para o comando importar")
    ap.add_argument("--dados", default=DADOS)
    ap.add_argument("--json", action="store_true", help="saída completa em JSON")
    ap.add_argument("--janela", type=int, default=None)
    ap.add_argument("--jogos", default=None, help='jogos para montecarlo: "1 2 3 4 5 6; 7 8 9 10 11 12"')
    ap.add_argument("--n", type=int, default=None, help="sorteios simulados no montecarlo")
    ap.add_argument("--k", type=int, default=6, help="jogos na carteira/ranking")
    ap.add_argument("--comuns", type=int, default=0, help="máximo de dezenas em comum entre dois jogos")
    ap.add_argument("--inicio", type=int, default=100)
    ap.add_argument("--passo", type=int, default=1)
    a = ap.parse_args(argv)
    t0 = time.time()

    if a.comando == "importar":
        if not a.arquivo: sys.exit("uso: msq.py importar ARQUIVO.xlsx|csv")
        h = data.importar_planilha(a.arquivo, a.dados)
        print(f"OK: {len(h)} sorteios importados e validados em {a.dados} (concursos {h.concursos[0]}–{h.concursos[-1]})")
        for x in h.avisos: print(f"- aviso: {x}")
        return
    if a.comando == "baixar":
        ult, novos = data.baixar(a.dados)
        print(f"OK: {a.dados} atualizado até o concurso {ult} ({novos} novos)."); return
    if a.comando == "atualizar":
        try: h, novos, g, falhas = data.atualizar(a.dados)
        except data.DadosInvalidos as e: sys.exit(f"Atualização recusada: {e}")
        except OSError as e: sys.exit(f"Sem acesso à fonte ({e}). O histórico salvo não foi alterado.")
        print(f"OK: até o concurso {h.concursos[-1]} ({novos} novos; ganhadores de {g} concursos baixados)")
        if falhas: print(f"- aviso: sem ganhadores em {len(falhas)} concursos (ex.: {falhas[0]})")
        return
    if a.comando == "testar": sys.exit(testar())
    try:
        h = data.carregar(a.dados)
    except FileNotFoundError:
        sys.exit(f"Sem dados em {a.dados}. Rode: msq.py baixar  (ou forneça um CSV: concurso,data,d1..d6)")
    except data.DadosInvalidos as e:
        sys.exit(f"DADOS INVÁLIDOS — corrija antes de analisar:\n{e}")

    cmd = a.comando
    if cmd == "validar":
        r = {"ok": True, "sorteios": len(h), "concursos": (int(h.concursos[0]), int(h.concursos[-1])),
             "datas": (str(h.datas[0]), str(h.datas[-1])), "avisos": h.avisos, "hash": h.fonte_hash}
    elif cmd == "historico": r = A.historico(h)
    elif cmd == "frequencia": r = A.frequencia(h, a.janela)
    elif cmd == "atraso": r = A.atraso(h)
    elif cmd == "pares":
        r = dict(A.pares_trincas(h)); r.pop("matriz_pares")
    elif cmd == "estatistica": r = A.estatistica(h)
    elif cmd == "entropia": r = A.entropia(h)
    elif cmd == "padroes": r = A.padroes(h)
    elif cmd == "temporal": r = A.temporal(h)
    elif cmd == "montecarlo":
        jogos = _jogos(a.jogos) if a.jogos else np.array([h.dezenas[-1]])
        r = S.monte_carlo(jogos, a.n or 1_000_000)
    elif cmd == "otimizar":
        m = modelo(h, a.dados)
        fin, ps = E.finalistas(m, cache.DIR, a.k, max_comuns=a.comuns, **B.configuracao(m, cache.DIR)["escolhida"])
        r = {"avaliadas": ps[0]["avaliadas"], "carteira": fin, "diversidade": C.diversidade([f["dezenas"] for f in fin])}
    elif cmd == "modelo": r = modelo(h, a.dados)
    elif cmd == "benchmark": r = B.configuracao(modelo(h, a.dados), cache.DIR)
    elif cmd == "backtest": r = backtest_completo(h, a)
    elif cmd in ("ranking", "final-ranking"):
        r = R.final_ranking(h, modelo(h, a.dados), cache.DIR, jogos=a.k, max_comuns=a.comuns, log=lambda s: print("  " + s, file=sys.stderr))
        R.registrar(RES, r, {}, time.time() - t0)
    elif cmd == "tudo":
        m = modelo(h, a.dados)
        rk = R.final_ranking(h, m, cache.DIR, jogos=a.k, max_comuns=a.comuns, log=lambda s: print("  " + s, file=sys.stderr))
        pares = dict(A.pares_trincas(h)); pares.pop("matriz_pares")
        bt = backtest_completo(h, a)
        g = R.portao(h, rk, m, bt, S.sem_vazamento(h), R.ler_testes(RES), R.reproduz(m, rk))
        r = {"historico": A.historico(h), "estatistica": A.estatistica(h), "pares": pares, "entropia": A.entropia(h), "padroes": A.padroes(h),
             "temporal": A.temporal(h), "modelo": m, "backtest": bt, "ranking": rk, "portao": g}
        R.registrar(RES, rk, {"backtest.json": bt, "portao.json": g, "analises.json": {k: r[k] for k in ("historico", "estatistica", "pares", "entropia", "padroes", "temporal")}}, time.time() - t0)
    else:
        sys.exit(f"comando desconhecido: {cmd}\n{__doc__}")
    print(_json(r) if a.json else resumo(cmd, r))
    print(f"\n({time.time()-t0:.1f}s; resultados em cache em .msq_cache/)", file=sys.stderr)


def modelo(h, dados):
    pasta = os.path.dirname(os.path.abspath(dados))
    try:
        return R.obter_modelo(h, data.carregar_ganhadores(data.caminho_ganhadores(dados)), os.path.join(pasta, "modelo_popularidade.json"))
    except (ValueError, FileNotFoundError) as e:
        sys.exit(f"Sem modelo de popularidade: {e}\nRode 'msq.py atualizar' ou importe a planilha oficial da Caixa, que traz os ganhadores.")


def backtest_completo(h, a):
    """Backtest de todas as estratégias; se houver modelo, inclui o jogo menos popular com pesos anteriores ao teste."""
    fixo = None
    if os.path.exists(data.caminho_ganhadores(a.dados)):
        m = modelo(h, a.dados)
        if m["relatorio"]["aprovado"]:
            f, _ = E.finalistas(m["pesos_antes_do_teste"], cache.DIR, 1, **B.configuracao(m, cache.DIR)["escolhida"])
            fixo = (f[0]["dezenas"], m["relatorio"]["primeiro_concurso_teste"])
    r = dict(S.backtest(h, inicio=a.inicio, passo=a.passo, jogo_fixo=fixo))
    if len(h) >= 1000: r["calibracao"] = S.calibrar(h)
    return r


def testar():
    """Roda os testes automáticos e registra o resultado com a versão do código."""
    import glob, re, subprocess
    from concurrent.futures import ThreadPoolExecutor
    t = time.time()
    arqs = sorted(glob.glob(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tests", "test_*.py")))
    um = lambda f: subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", f], capture_output=True, text=True)
    with ThreadPoolExecutor(max(1, (os.cpu_count() or 2) - 1)) as ex: ps = list(ex.map(um, arqs))  # um processo por arquivo
    n = {}
    for p in ps:
        for v, k in re.findall(r"(\d+) (passed|failed|error|skipped)", (p.stdout.strip().splitlines() or [""])[-1]): n[k] = n.get(k, 0) + int(v)
    ok = bool(ps) and all(p.returncode == 0 for p in ps)
    os.makedirs(RES, exist_ok=True)
    with open(os.path.join(RES, "testes.json"), "w", encoding="utf-8") as f:
        json.dump({"status": "aprovados" if ok else "REPROVADOS", "codigo": cache.versao_codigo(), "aprovados": n.get("passed", 0),
                   "reprovados": n.get("failed", 0) + n.get("error", 0), "pulados": n.get("skipped", 0), "segundos": round(time.time() - t, 1)}, f, ensure_ascii=False, indent=1)
    for p in ps:
        if p.returncode: print((p.stdout + p.stderr)[-3000:])
    print(f"Testes: {n.get('passed', 0)} aprovados, {n.get('failed', 0) + n.get('error', 0)} reprovados, {n.get('skipped', 0)} pulados ({time.time() - t:.0f} s)")
    return 0 if ok else 1


def _mi(n): return f"{n:,}".replace(",", ".")


def resumo(cmd, r):
    """Saída curta em Markdown (economiza contexto: só o essencial)."""
    L = []
    if cmd == "validar":
        L += [f"**Dados válidos**: {r['sorteios']} sorteios, concursos {r['concursos'][0]}–{r['concursos'][1]} ({r['datas'][0]} a {r['datas'][1]})"]
        L += [f"- aviso: {x}" for x in r["avisos"]] or ["- sem avisos"]
    elif cmd == "historico":
        L += [f"**{r['sorteios']} sorteios** ({r['primeiro'][1]} a {r['ultimo'][1]}); último concurso {r['ultimo'][0]}: {r['ultimas_dezenas']}",
              f"- soma: média {r['soma']['media']:.1f}, 80% entre {r['soma']['p10']:.0f} e {r['soma']['p90']:.0f}",
              f"- pares por sorteio: {r['pares_dist']}", f"- baixas (1–30): {r['baixos_dist']}",
              f"- sorteios com dezenas consecutivas: {100*r['com_consecutivas']:.1f}%",
              f"- amplitude média {r['amplitude']['media']:.2f} (exata {r['amplitude']['media_exata']:.2f})",
              "- histórico x distribuição exata do universo (p): " + ", ".join(f"{k} {v['p_valor']:.2f}" for k, v in r["forma_vs_exato"].items() if v["p_valor"] is not None)]
    elif cmd == "frequencia":
        L += [f"**Frequência** ({r['n']} sorteios; esperado {r['esperado']:.1f} por dezena)",
              f"- mais sorteadas: {r['mais']}", f"- menos sorteadas: {r['menos']}",
              f"- qui-quadrado {r['chi2']:.1f} (gl 59), p = {r['p_valor']:.3f}" + (" → compatível com sorteio uniforme" if (r['p_valor'] or 0) > 0.05 else " → desvio estatístico; confira os dados")]
    elif cmd == "atraso":
        top = r["por_dezena"][:10]
        L += [f"**Atraso atual** (média teórica {r['media_teorica']:.0f} sorteios)",
              "- " + ", ".join(f"{x['dezena']}: {x['atual']}" for x in top),
              "- atraso não aumenta a chance da dezena: cada sorteio é independente (chance de sair continua 10%)."]
    elif cmd == "pares":
        L += [f"**Pares mais frequentes** (esperado {r['esperado_par']:.1f}): " + ", ".join(f"{p[0]}-{p[1]} ({c})" for p, c in r["pares_top"][:8]),
              f"**Trincas** (esperado {r['esperado_trinca']:.2f}): " + ", ".join(f"{'-'.join(map(str,t))} ({c})" for t, c in r["trincas_top"][:5]),
              f"- trincas que nunca saíram: {r['trincas_nunca']} de 34.220",
              f"- par campeão x campeão de históricos aleatórios (típico {r['par_campeao_tipico']:.0f}): p = {r['p_par_campeao']:.3f}; trinca (típica {r['trinca_campea_tipica']:.0f}): p = {r['p_trinca_campea']:.3f}"]
    elif cmd == "estatistica":
        L += [f"**Uniformidade**: qui-quadrado {r['chi2']:.1f} (gl 59), p = {r['p_valor']:.3f}; z entre {r['z_min']:.2f} e {r['z_max']:.2f}",
              "**Probabilidade exata por jogo de 6**: " + ", ".join(f"{k} acertos: {v:.2e}" for k, v in r["prob_acertos"].items() if k >= 3)]
    elif cmd == "entropia":
        L += [f"**Entropia** {r['H']:.4f} bits (máximo {r['H_max']:.4f}; esperado sob sorteio uniforme {r['nulo_media']:.4f})",
              f"- p (entropia tão baixa por acaso) = {r['p_valor_baixa']:.3f}"]
    elif cmd == "padroes":
        L += [f"**Padrões vs. sorteio uniforme** ({r['sims']} simulações, correção de Bonferroni)"]
        for k, v in r["testes"].items():
            L.append(f"- {k}: {v['observado']:.3f} (faixa normal {v['nulo_p2.5']:.3f}–{v['nulo_p97.5']:.3f}), p = {v['p_valor']:.3f}" + (" ⚠️" if v["significativo_bonferroni"] else ""))
        L.append("- conclusão: " + ("há desvio em relação ao acaso; veja a estabilidade no tempo antes de interpretar" if r["algum_significativo"] else "nenhum padrão explorável; compatível com sorteios aleatórios"))
    elif cmd == "temporal":
        L += [f"**Estabilidade no tempo**: correlação entre a 1ª e a 2ª metade {r['corr_metades']:.3f} (p = {r['p_corr_metades']:.3f}); diferença entre {r['epocas']} épocas p = {r['p_heterogeneidade']:.3f}",
              "- " + ("o desvio persiste entre as metades: investigar" if r["p_corr_metades"] < 0.05 else "sem evidência de que as dezenas mais sorteadas de uma metade continuem na outra")]
    elif cmd == "modelo":
        m = r["relatorio"]; o = np.argsort(r["dezenas"])
        L += [f"**Popularidade medida** ({m['concursos_usados']} concursos): modelo {m['escolhido']}, lambda {m['lambda']}, {'aprovado' if m['aprovado'] else 'REPROVADO'} no teste"]
        if "corr_teste" in m:
            L += [f"- correlação fora da amostra {m['corr_teste']:.2f} (IC95% {m['ic95_corr_teste'][0]:.2f} a {m['ic95_corr_teste'][1]:.2f}) em {m['teste']} concursos",
                  "- prêmio da quadra por quinto, do previsto menos popular ao mais popular (1 = média): " + ", ".join(f"{x:.2f}" for x in m["premio_quadra_por_quinto"])]
        if "especiais" in m: L.append(f"- Megas da Virada, fora do ajuste ({m['especiais']['n']}): correlação de postos {m['especiais']['spearman']:.2f}")
        L += [f"- dezenas menos apostadas: {[int(i) + 1 for i in o[:10]]}", f"- mais apostadas: {[int(i) + 1 for i in o[::-1][:10]]}"]
    elif cmd == "benchmark":
        L += [f"**Benchmark** ({r['motor']}, {r['nucleos']} núcleos)", "| Threads | Lote | Milhões/s | Pico RAM (MB) |", "|---|---|---|---|"]
        L += [f"| {x['threads']} | {_mi(x['lote'])} | {x['milhoes_por_s']} | {x['pico_ram_mb']} |" for x in r["medicoes"]]
        L += [f"- paralelo {r['ganho_paralelo']}x mais rápido; escolhida {r['escolhida']}; universo em cerca de {r['estimativa_universo_s']} s"]
    elif cmd == "portao":
        L += ["**Portão de qualidade: " + ("APROVADO" if r["aprovado"] else "REPROVADO") + "**"] + [f"- {'ok' if v else 'FALHOU'}: {k}" for k, v in r["itens"].items()]
    elif cmd == "montecarlo":
        L += [f"**Monte Carlo**: {r['sorteios_simulados']:,} sorteios × {r['jogos']} jogo(s)".replace(",", ".")]
        L += [f"- {k} acertos: simulado {r['simulado'][k]:.6f} | exato {r['exato'][k]:.6f}" for k in range(7)]
    elif cmd == "otimizar":
        L += [f"**Carteira** ({r['avaliadas']:,} combinações avaliadas)".replace(",", ".")] + [f"- {f['dezenas']} (nota {f['nota']})" for f in r["carteira"]]
    elif cmd == "backtest":
        L += [f"**Backtest walk-forward** a partir do sorteio {r['inicio']} (esperado: {r['esperado_media']} acerto por jogo)"]
        for k, v in r["estrategias"].items():
            L.append(f"- {k}: {v['jogos']} jogos, média {v['media_acertos']:.3f} (IC95% {v['ic95_media'][0]:.3f}–{v['ic95_media'][1]:.3f}), teste {v['teste']:.3f}, quadras {v['dist'][4]}, quinas {v['dist'][5]}, senas {v['dist'][6]}, " + (f"p corrigido {v['p_holm']:.3f}" if 'p_holm' in v else "referência"))
        s, c = r["sobreajuste"], r.get("calibracao")
        L.append(f"- 95% de {_mi(r['apostadores_referencia'])} apostadores aleatórios ficam entre {r['faixa95_aleatorios'][0]:.3f} e {r['faixa95_aleatorios'][1]:.3f}")
        if s: L.append(f"- melhor no treino: {s['melhor_no_treino']} — treino {s['treino']:.3f}, validação {s['validacao']:.3f}, teste {s['teste']:.3f}; PBO {100*s['pbo']:.0f}%")
        if c: L.append(f"- calibração ({c['sims']} históricos aleatórios): a campeã típica do acaso faz {c['melhor_tipica_no_acaso']:.3f}; a real fez {c['melhor_real']:.3f} (p = {c['p_melhor']:.3f}); PBO no acaso {', '.join(f'{100*x:.0f}%' for x in c['pbo_no_acaso'])} (p5, mediana, p95)")
        L.append("- leitura: " + ("alguma estratégia passou na correção; investigar antes de acreditar" if r["alguma_superou"] else "nenhuma estratégia superou o acaso após a correção de Holm."
                 + (" A campeã, porém, ficou acima do comum na calibração: sinal limítrofe, sem confirmação." if c and c["p_melhor"] < 0.05 else "")))
    elif cmd in ("ranking", "final-ranking"):
        x, a = r["resultado"], r["auditoria"]; b, dv = x["base"], x["diversidade"]
        L += [f"# Ranking final — {b['concursos']} sorteios até o concurso {b['ultimo']}",
              f"{_mi(x['combinacoes_avaliadas'])} de {_mi(x['universo'])} combinações avaliadas (universo completo), em {x['passagens_completas']} passagens ({r['execucao']['segundos_enumeracao']} s, {r['execucao']['lotes_retomados']} lotes retomados de checkpoint).", "",
              "| # | Dezenas | Nota* | Prêmio da quadra vs. jogo médio** | Empates |", "|---|---|---|---|---|"]
        for i, j in enumerate(x["jogos"], 1):
            L.append(f"| {i} | {' '.join(f'{n:02d}' for n in j['dezenas'])} | {j['nota']} | {j['premio_quadra_vs_medio']:.2f}x{' ***' if j['extrapolado'] else ''} | {j['empates']} |")
        L += ["", "*Menor = menos popular, segundo o modelo medido em prêmios reais. Não é chance de acerto.",
              "**Estimativa do prêmio por ganhador da quadra se essas dezenas saíssem.",
              *(["***Extrapolação: nenhum sorteio usado no ajuste foi tão impopular; o valor real pode ser bem menor."] if any(j["extrapolado"] for j in x["jogos"]) else []),
              f"- diversidade: {dv['dezenas_cobertas']} dezenas cobertas, no máximo {dv['max_em_comum']} em comum entre jogos (não muda a chance de sena)",
              f"- auditoria independente: {'aprovada' if a and a['aprovada'] else 'NÃO EXECUTADA'}" + (f" ({len(a['evidencias'])} verificações, {a['segundos']:.1f} s)" if a else ""),
              f"- chance de sena por jogo: {x['chance_sena_por_jogo']}; quadra ou mais: {x['chance_quadra_ou_mais_por_jogo']:.5f}",
              f"- hash do resultado: {r['hash_resultado'][:16]}", f"- {x['aviso']}"]
    elif cmd == "tudo":
        return "\n\n".join(resumo(k, v) for k, v in r.items()).replace(f"\n_{AVISO}_", "")
    if cmd not in ("ranking", "final-ranking", "validar", "benchmark", "portao"):
        L.append(f"\n_{AVISO}_")
    return "\n".join(L)


if __name__ == "__main__":
    main()
