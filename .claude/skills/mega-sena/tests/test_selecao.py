"""Seleção contra o histórico e Quadra Maximizer: contagens conferidas por força bruta."""
import os, sys
from itertools import combinations
import numpy as np, pytest
from msq import core, enumeracao as E
if not E.TEM_NUMBA: pytest.skip("precisa do Numba", allow_module_level=True)
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
import maximizar_quadra as Q, melhores_do_historico as M


def test_contagem_do_historico_igual_a_forca_bruta():
    rng = np.random.default_rng(1); d = core.amostrar(40, rng).astype(np.int64)
    c = M.premiadas(d - 1, core.BINOM, core.TOTAL)
    assert int(c.sum(dtype=np.int64)) == 40 * 21790
    r = np.concatenate([rng.integers(0, core.TOTAL, 3000), np.flatnonzero(c)[::700]])
    assert c[r].tolist() == [sum(len(set(j) & set(s)) >= 4 for s in d.tolist()) for j in core.unrank(r).tolist()]
    assert (M.acertos(d, d).diagonal() == 6).all()


def test_sorteios_premiados_de_um_jogo():
    j = [3, 17, 28, 40, 51, 60]; r = Q.premiados(j)
    assert len(r) == len(np.unique(r)) == Q.POR_JOGO == 21790
    assert all(len(set(j) & set(s)) >= 4 for s in core.unrank(r[::50]).tolist())


@pytest.mark.parametrize("k,esperado", [(0, 0), (1, 0), (2, 36)])
def test_intersecao_entre_dois_jogos(k, esperado):
    a = [1, 2, 3, 4, 5, 6]; b = a[:k] + list(range(20, 26 - k))
    assert 2 * Q.POR_JOGO - Q.uniao([a, b]) == esperado  # 36 = C(4,2) x C(4,2)


def test_uniao_por_dois_metodos():
    js = [[1, 2, 3, 4, 5, 6], [1, 2, 3, 4, 5, 7], [4, 5, 6, 7, 8, 9], [10, 20, 30, 40, 50, 60]]
    assert Q.unioes(js).tolist() == [Q.uniao(js[:n]) for n in range(1, 5)] == Q.por_enumeracao(js)


def test_top6_respeita_restricao_e_cota():
    import top6 as T
    w = [int(x) for x in np.random.default_rng(3).normal(0, 1e5, 60)]; m = {"dezenas": w, "consecutivo": 0, "mesma_coluna": 0, "mesma_linha": 0}
    for c in (0, 1):
        (_, pior, soma, js), _ = T.otimizar(m, -10**9, c, 3, 100_000)
        assert len(js) == 6 and all(len(set(j)) == 6 and j == sorted(j) and 1 <= j[0] and j[-1] <= 60 for j in js)
        assert max(len(set(a) & set(b)) for a, b in combinations(js, 2)) <= c
        assert soma >= T.cota_soma(w, 15 * c) and pior == max(sum(w[x - 1] for x in j) for j in js)
    assert T.cota_soma(w, 0) == sum(sorted(w)[:36])


def test_modelo_do_sorteio_normalizador_e_passado():
    import modelo_sorteio as S
    rng = np.random.default_rng(4); s = rng.normal(0, 1, (1, 60)); s[:, 9:] = -60  # só 9 dezenas contam: dá para somar à mão
    assert abs(S.loge6(s)[0] - np.log(sum(np.exp(s[0][list(c)].sum()) for c in combinations(range(9), 6)))) < 1e-9
    assert abs(S.loge6(np.zeros((1, 60)))[0] + S.LOGU) < 1e-9
    d = core.amostrar(560, rng).astype(int); e = d.copy(); e[530:] = core.amostrar(30, rng)
    a, b = S.indicadores(d), S.indicadores(e)
    assert np.array_equal(a[:31], b[:31]) and not np.array_equal(a[31:], b[31:])  # mudar o futuro não muda o indicador
