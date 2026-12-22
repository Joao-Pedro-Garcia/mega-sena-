from itertools import combinations
from math import comb
import numpy as np, pytest
from msq import core, data, analysis as A, combos as C, simulate as S
from conftest import escrever_csv


# ---------- core ----------
def test_rank_unrank_ida_e_volta():
    rng = np.random.default_rng(1)
    r = rng.integers(0, core.TOTAL, 20_000)
    assert np.array_equal(core.rank(core.unrank(r)), r)
    assert core.unrank([0]).tolist() == [[1, 2, 3, 4, 5, 6]]
    assert core.unrank([core.TOTAL - 1]).tolist() == [[55, 56, 57, 58, 59, 60]]


def test_amostra_valida():
    c = core.amostrar(50_000, np.random.default_rng(2))
    assert c.min() >= 1 and c.max() <= 60 and (np.diff(c, axis=1) > 0).all()


def test_probabilidades_somam_1():
    p = core.prob_acertos()
    assert abs(sum(p.values()) - 1) < 1e-12 and abs(p[6] - 1 / 50_063_860) < 1e-18
    assert abs(sum(k * v for k, v in p.items()) - 0.6) < 1e-12


# ---------- data-validator ----------
def test_carrega_csv_valido(hist):
    assert len(hist) == 300 and hist.dezenas.shape == (300, 6) and not hist.avisos
    with pytest.raises(ValueError):
        hist.dezenas[0, 0] = 1  # somente leitura


@pytest.mark.parametrize("mexer,trecho", [
    (lambda l: l[5].__setitem__(2, 61), "fora de 1..60"),
    (lambda l: l[5].__setitem__(3, l[5][2]), "repetidas"),
    (lambda l: l[5].__setitem__(1, "2999-01-01"), "futuro"),
    (lambda l: l[6].__setitem__(0, 5), "repetido"),
    (lambda l: l.__setitem__(slice(7, 9), [l[8], l[7]]), "fora de ordem"),
    (lambda l: l[9].__setitem__(1, "1990-01-01"), "anterior"),
    (lambda l: l[9].__setitem__(4, "x"), "inválido"),
])
def test_rejeita_dados_ruins(tmp_path, mexer, trecho):
    with pytest.raises(data.DadosInvalidos, match=trecho):
        data.carregar(escrever_csv(tmp_path / "r.csv", mexer=mexer))


def test_avisa_concurso_ausente(tmp_path):
    h = data.carregar(escrever_csv(tmp_path / "a.csv", mexer=lambda l: l.pop(10)))
    assert any("ausentes" in a for a in h.avisos)


def test_cabecalho_errado(tmp_path):
    p = tmp_path / "c.csv"; p.write_text("a,b\n1,2\n")
    with pytest.raises(data.DadosInvalidos, match="cabeçalho"):
        data.carregar(p)


# ---------- análises (comparadas com força bruta) ----------
def test_frequencia_bate_com_contagem_manual(hist):
    f = A.frequencia(hist)
    manual = [sum(n in row for row in hist.dezenas.tolist()) for n in range(1, 61)]
    assert f["contagem"] == manual and abs(f["esperado"] - 30) < 1e-9 and 0 <= f["p_valor"] <= 1


def test_atraso_bate_com_forca_bruta(hist):
    d = hist.dezenas.tolist()
    manual = []
    for n in range(1, 61):
        idx = [i for i, row in enumerate(d) if n in row]
        manual.append(len(d) - 1 - idx[-1] if idx else len(d))
    assert A.atrasos_vetor(hist.dezenas).tolist() == manual
    assert {r["dezena"]: r["atual"] for r in A.atraso(hist)["por_dezena"]} == dict(zip(range(1, 61), manual))


def test_pares_e_trincas_forca_bruta(hist):
    r = A.pares_trincas(hist)
    d = [set(x) for x in hist.dezenas.tolist()]
    (a, b), c = r["pares_top"][0]
    assert c == sum({a, b} <= s for s in d) and r["matriz_pares"][a - 1, b - 1] == c
    t, ct = r["trincas_top"][0]
    assert ct == sum(set(t) <= s for s in d)
    assert abs(r["esperado_par"] - 300 * 30 / 3540) < 1e-9


def test_entropia_limites(hist):
    e = A.entropia(hist, sims=200)
    assert 0 < e["H"] <= e["H_max"] and 0 <= e["p_valor_baixa"] <= 1


def test_padroes_em_dados_aleatorios_nao_acusa(hist):
    p = A.padroes(hist, sims=200)
    assert set(p["testes"]) and not p["algum_significativo"]


# ---------- Monte Carlo ----------
def test_monte_carlo_bate_com_exato():
    r = S.monte_carlo(np.array([[1, 2, 3, 4, 5, 6], [10, 20, 30, 40, 50, 60]]), 400_000, semente=5)
    for k in range(4):
        assert abs(r["simulado"][k] - r["exato"][k]) < 5 * r["erro_padrao"][k] + 1e-9


# ---------- backtesting sem informação futura ----------
def test_backtest_so_ve_o_passado(hist):
    vistos = []

    def espia(passado, rng):
        vistos.append(len(passado))
        assert not passado.flags.writeable
        return np.array([1, 2, 3, 4, 5, 6])
    S.ESTRATEGIAS["espia"] = espia
    try:
        S.backtest(hist, ["espia"], inicio=250)
    finally:
        del S.ESTRATEGIAS["espia"]
    assert vistos == list(range(250, 300))


@pytest.mark.parametrize("nome", [k for k in S.ESTRATEGIAS])
def test_mudar_o_futuro_nao_muda_a_escolha(nome):
    rng = np.random.default_rng(9)
    d = core.amostrar(200, rng)
    d2 = d.copy(); d2[150:] = core.amostrar(50, rng)
    fn = S.ESTRATEGIAS[nome]
    for t in (50, 120, 150):
        assert np.array_equal(fn(d[:t], np.random.default_rng(1)), fn(d2[:t], np.random.default_rng(1)))


def test_backtest_resultado_coerente(hist):
    r = S.backtest(hist, ["aleatoria", "mais_frequentes"], inicio=100)
    for v in r["estrategias"].values():
        assert v["jogos"] == 200 and sum(v["dist"].values()) == 200 and 0 <= v["media_acertos"] <= 6


# ---------- cache ----------
def test_cache_evita_recalculo(hist, monkeypatch):
    chamadas = []
    orig = A.onehot
    monkeypatch.setattr(A, "onehot", lambda d: chamadas.append(1) or orig(d))
    A.frequencia(hist, 50); A.frequencia(hist, 50)
    assert len(chamadas) == 1


def test_importa_planilha_oficial_xlsx(tmp_path):
    import openpyxl, datetime as dt
    wb = openpyxl.Workbook(); ws = wb.active
    ws.append(["Concurso", "Data do Sorteio", "Bola1", "Bola2", "Bola3", "Bola4", "Bola5", "Bola6", "Ganhadores 6 acertos"])
    ws.append([1, "11/03/1996", 41, 5, 4, 52, 30, 33, 0])   # linhas SINTÉTICAS de teste
    ws.append([2, dt.datetime(1996, 3, 18), 9, 39, 37, 49, 43, 41, 1])
    wb.save(tmp_path / "Mega-Sena.xlsx")
    h = data.importar_planilha(str(tmp_path / "Mega-Sena.xlsx"), str(tmp_path / "out.csv"))
    assert len(h) == 2 and h.dezenas[0].tolist() == [4, 5, 30, 33, 41, 52] and str(h.datas[1]) == "1996-03-18"


def test_importa_csv_ponto_e_virgula_e_rejeita_ruim(tmp_path):
    p = tmp_path / "r.csv"
    p.write_text("Concurso;Data;Bola1;Bola2;Bola3;Bola4;Bola5;Bola6\n1;11/03/1996;1;2;3;4;5;70\n")
    with pytest.raises(data.DadosInvalidos, match="fora de 1..60"):
        data.importar_planilha(str(p), str(tmp_path / "o.csv"))


def test_data_opcional(tmp_path):
    from msq import data, analysis
    p = tmp_path / "s.csv"
    p.write_text("concurso,data,d1,d2,d3,d4,d5,d6\n1,,1,2,3,4,5,6\n2,,7,8,9,10,11,12\n")
    h = data.carregar(str(p))
    assert len(h) == 2 and any("sem data" in a for a in h.avisos)
    assert analysis.historico(h)["sorteios_por_ano"] == {}


def test_data_vazia_sobrevive_a_regravacao(tmp_path, monkeypatch):
    p = tmp_path / "s.csv"
    p.write_text("concurso,data,d1,d2,d3,d4,d5,d6\n1,,1,2,3,4,5,6\n")
    premio = [{"faixa": k, "numeroDeGanhadores": k, "valorPremio": 10.0 * k} for k in (1, 2, 3)]
    monkeypatch.setattr(data, "_get", lambda u: {"numero": 2} if u == data.API else
                        {"dataApuracao": "01/02/2000", "listaDezenas": ["07", "08", "09", "10", "11", "12"], "listaRateioPremio": premio})
    assert data.baixar(str(p), pausa=0) == (2, 1)
    assert len(data.carregar(str(p))) == 2
    assert data.carregar_ganhadores(str(tmp_path / "ganhadores.csv"))[2] == (1, 10, 2, 20, 3, 30)
