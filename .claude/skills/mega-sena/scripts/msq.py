#!/usr/bin/env python3
"""CLI do MEGA SENA QUANT PRO. Uso: python3 msq.py <comando> [--dados CSV] [--json]

Comandos: importar ARQUIVO, baixar, validar, historico, frequencia, atraso, pares, estatistica,
otimizar, montecarlo, padroes, entropia, backtest, ranking, tudo
"""
import argparse, json, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import numpy as np
from msq import AVISO, data, analysis as A, simulate as S, combos as C, ranking as R
from msq.core import TOTAL, rank

DADOS = os.environ.get("MSQ_DADOS", os.path.join(os.getcwd(), "dados", "megasena.csv"))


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
    ap.add_argument("--n", type=int, default=None, help="quantidade (sorteios simulados / candidatos / jogos)")
    ap.add_argument("--k", type=int, default=10, help="jogos na carteira/ranking")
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
    elif cmd == "montecarlo":
        jogos = _jogos(a.jogos) if a.jogos else np.array([h.dezenas[-1]])
        r = S.monte_carlo(jogos, a.n or 1_000_000)
    elif cmd == "otimizar":
        cands, av = C.melhores(a.n or 1_000_000, max(200, a.k * 40), np.random.default_rng(7), rank(h.dezenas))
        r = {"avaliadas": av, "carteira": C.carteira(cands, a.k)}
    elif cmd == "backtest": r = S.backtest(h, inicio=a.inicio, passo=a.passo)
    elif cmd in ("ranking", "final-ranking"): r = R.final_ranking(h, jogos=a.k, candidatos=a.n or 2_000_000)
    elif cmd == "tudo":
        r = {"validar": {"sorteios": len(h), "avisos": h.avisos}, "estatistica": A.estatistica(h),
             "entropia": A.entropia(h), "padroes": A.padroes(h),
             "backtest": S.backtest(h, inicio=a.inicio, passo=max(a.passo, 5)),
             "ranking": R.final_ranking(h, jogos=a.k, candidatos=a.n or 2_000_000)}
    else:
        sys.exit(f"comando desconhecido: {cmd}\n{__doc__}")
    print(_json(r) if a.json else resumo(cmd, r))
    print(f"\n({time.time()-t0:.1f}s; resultados em cache em .msq_cache/)", file=sys.stderr)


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
              f"- sorteios com dezenas consecutivas: {100*r['com_consecutivas']:.1f}%"]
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
              f"- trincas que nunca saíram: {r['trincas_nunca']} de 34.220"]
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
        L.append("- conclusão: " + ("há desvio a investigar (pode ser erro nos dados)" if r["algum_significativo"] else "nenhum padrão explorável; compatível com sorteios aleatórios"))
    elif cmd == "montecarlo":
        L += [f"**Monte Carlo**: {r['sorteios_simulados']:,} sorteios × {r['jogos']} jogo(s)".replace(",", ".")]
        L += [f"- {k} acertos: simulado {r['simulado'][k]:.6f} | exato {r['exato'][k]:.6f}" for k in range(7)]
    elif cmd == "otimizar":
        L += [f"**Carteira** ({r['avaliadas']:,} combinações avaliadas)".replace(",", ".")] + [f"- {d} (nota {n:.2f})" for d, n in r["carteira"]]
    elif cmd == "backtest":
        L += [f"**Backtest walk-forward** a partir do sorteio {r['inicio']} (esperado: {r['esperado_media']} acerto por jogo)"]
        for k, v in r["estrategias"].items():
            L.append(f"- {k}: {v['jogos']} jogos, média {v['media_acertos']:.3f} (IC95% {v['ic95_media'][0]:.3f}–{v['ic95_media'][1]:.3f}), quadras {v['dist'][4]}, quinas {v['dist'][5]}, senas {v['dist'][6]}")
        L.append("- leitura: se os intervalos incluem 0,6, nenhuma estratégia superou o acaso.")
    elif cmd in ("ranking", "final-ranking"):
        h = r["historico"]
        L += [f"# Ranking final — {h['sorteios']} sorteios até o concurso {h['ultimo'][0]}",
              f"{r['combinacoes_avaliadas']:,} combinações avaliadas; {len(r['jogos'])} jogos, {r['dezenas_cobertas']} dezenas cobertas, no máximo 2 dezenas em comum entre jogos.".replace(",", "."), "",
              "| # | Dezenas | Nota* | Soma | Pares | Baixas | Décadas |", "|---|---|---|---|---|---|---|"]
        for i, j in enumerate(r["jogos"], 1):
            L.append(f"| {i} | {' '.join(f'{x:02d}' for x in j['dezenas'])} | {j['popularidade_mais_equilibrio']} | {j['soma']} | {j['pares']} | {j['baixos']} | {j['decadas']} |")
        L += ["", "*Nota: menor = menos parecida com escolhas populares (datas, sequências, desenhos) e com estrutura típica. Não é chance de acerto.",
              f"- Chance de sena por jogo: {r['chance_sena_por_jogo']}; quadra ou mais: {r['chance_quadra_ou_mais_por_jogo']:.5f}",
              f"- Padrão significativo no histórico: {'sim, investigar' if r['padrao_significativo_no_historico'] else 'não'}", f"- {r['aviso']}"]
    elif cmd == "tudo":
        return "\n\n".join(resumo(k, v) for k, v in r.items() if k not in ("validar",))
    if cmd not in ("ranking", "final-ranking", "validar"):
        L.append(f"\n_{AVISO}_")
    return "\n".join(L)


if __name__ == "__main__":
    main()
