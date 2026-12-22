"""Ranking final: junta as análises (cada uma calculada uma vez, via cache) num relatório."""
import numpy as np
from . import AVISO
from .core import rank, prob_acertos, TOTAL
from .combos import melhores, carteira, caracteristicas
from .analysis import historico, frequencia, atraso, padroes


def final_ranking(hist, jogos=10, candidatos=2_000_000, semente=2026):
    rng = np.random.default_rng(semente)
    rp = rank(hist.dezenas)
    cands, avaliadas = melhores(candidatos, max(200, jogos * 40), rng, rp)
    cart = carteira(cands, k=jogos)
    freq = frequencia(hist); atr = atraso(hist); pad = padroes(hist)
    atual = {r["dezena"]: r["atual"] for r in atr["por_dezena"]}
    linhas = []
    for dez, nota in cart:
        f = {k: int(v[0]) for k, v in caracteristicas(np.array([dez])).items()}
        linhas.append({"dezenas": dez, "popularidade_mais_equilibrio": round(nota, 2),
                       "soma": f["soma"], "pares": f["pares"], "baixos": f["baixos"], "decadas": f["decadas"],
                       "freq_media_hist": round(float(np.mean([freq["contagem"][x - 1] for x in dez])), 1),
                       "atraso_medio": round(float(np.mean([atual[x] for x in dez])), 1)})
    p = prob_acertos()
    return {"historico": historico(hist), "combinacoes_avaliadas": avaliadas, "jogos": linhas,
            "dezenas_cobertas": len({x for l in linhas for x in l["dezenas"]}),
            "chance_sena_por_jogo": f"1 em {TOTAL:,}".replace(",", "."),
            "chance_quadra_ou_mais_por_jogo": p[4] + p[5] + p[6],
            "padrao_significativo_no_historico": pad["algum_significativo"], "aviso": AVISO}
