"""Popularidade, análises, backtest, ranking reproduzível e portão de qualidade."""
import json, os
from itertools import combinations
import numpy as np, pytest
from msq import analysis as A, combos as C, popularidade as P, ranking as R, simulate as S
from conftest import PESOS


# ---------- popularidade ----------
def test_modelo_recupera_pesos_conhecidos(com_ganhadores):
    m = P.treinar(*com_ganhadores); r = m["relatorio"]
    assert r["aprovado"] and r["escolhido"] == "M2" and r["ic95_corr_teste"][0] > 0.5
    assert np.corrcoef(m["dezenas"], PESOS)[0, 1] > 0.95
    assert r["treino"] + r["validacao"] + r["teste"] == r["concursos_usados"]


def test_modelo_reprovado_quando_nao_ha_sinal(com_ganhadores):
    h, g = com_ganhadores
    v = list(g.values()); np.random.default_rng(3).shuffle(v)
    m = P.treinar(h, dict(zip(g, map(tuple, v))))
    assert not m["relatorio"]["aprovado"] and m["dezenas"] == [0] * 60


def test_teste_nao_influencia_a_escolha(com_ganhadores):
    """Mudar os concursos de teste não altera modelo, lambda nem pesos usados no backtest (sem vazamento)."""
    h, g = com_ganhadores; a = P.treinar(h, g); ini = a["relatorio"]["primeiro_concurso_teste"]
    g2 = {c: (*v[:5], v[5] * (1.05 if c % 2 else 1)) if c >= ini else v for c, v in g.items()}
    b = P.treinar(h, g2)
    assert a["pesos_antes_do_teste"] == b["pesos_antes_do_teste"] and a["relatorio"]["candidatos"] == b["relatorio"]["candidatos"]
    assert a["dezenas"] != b["dezenas"]


def test_modelo_salvo_detecta_corrupcao(com_ganhadores, tmp_path):
    p = str(tmp_path / "m.json"); m = R.obter_modelo(*com_ganhadores, p)
    assert R.obter_modelo(*com_ganhadores, p) == m
    j = json.load(open(p)); j["dezenas"][0] += 1; json.dump(j, open(p, "w"))
    with pytest.raises(ValueError, match="corrompido"): P.carregar(p)


# ---------- análises ----------
def test_qui_quadrado_corrigido_e_calibrado():
    """Em históricos justos, p < 0,05 em cerca de 5% das vezes (a fórmula antiga dava bem menos)."""
    rng = np.random.default_rng(6)
    ps = np.array([A.frequencia.__wrapped__(A._Fatia(A._sorteios(rng, 600)))["p_valor"] for _ in range(1500)])
    assert 0.03 < (ps < 0.05).mean() < 0.07 and 0.45 < ps.mean() < 0.55


def test_p_monte_carlo_nunca_e_zero():
    assert A.p_mc(np.zeros(99), 5) == 0.01 and A.p_mc(np.zeros(99), 0) == 1


def test_temporal_detecta_vicio_persistente(hist):
    from types import SimpleNamespace as N
    t = A.temporal(hist, sims=200)
    assert -1 <= t["corr_metades"] <= 1
    rng = np.random.default_rng(1); w = np.ones(60); w[:10] = 2
    d = np.argsort(-(np.log(rng.random((1500, 60))) / w), axis=1)[:, :6] + 1
    v = A.temporal.__wrapped__(N(dezenas=np.sort(d, 1)), sims=200)
    assert v["p_corr_metades"] < 0.02


# ---------- backtest ----------
def test_backtest_sem_vazamento_e_detector_funciona(hist, monkeypatch):
    assert S.sem_vazamento(hist)
    futuro = {"d": None}
    monkeypatch.setitem(S.ESTRATEGIAS, "trapaca", lambda passado, rng: passado.base[len(passado)] if passado.base is not None else passado[-1])
    assert not S.sem_vazamento(hist)


def test_backtest_divisao_holm_e_pbo(hist):
    r = S.backtest(hist, apostadores=2000)
    assert sum(r["divisao"].values()) == 200 and 0 <= r["sobreajuste"]["pbo"] <= 1
    assert all(v["p_holm"] >= v["p_valor"] for k, v in r["estrategias"].items() if k != "aleatoria")
    assert S._holm({"a": 0.01, "b": 0.04, "c": 0.03}) == {"a": 0.03, "c": 0.06, "b": 0.06}


def test_diversidade():
    d = C.diversidade([[1, 2, 3, 4, 5, 6], [5, 6, 7, 8, 9, 10], [20, 21, 22, 23, 24, 25]])
    assert d["dezenas_cobertas"] == 16 and d["max_em_comum"] == 2 and d["repetidas"] == {5: 2, 6: 2}


# ---------- ranking, reprodutibilidade e portão ----------
def test_cinco_finalistas_reproduziveis_e_portao(com_ganhadores, tmp_path):
    h, g = com_ganhadores; m = P.treinar(h, g); cfg = {"threads": 2, "tam_lote": 5_000_000}
    a = R.final_ranking(h, m, str(tmp_path / "1"), config=cfg)
    b = R.final_ranking(h, m, str(tmp_path / "2"), config={"threads": 2, "tam_lote": 9_999_991}, auditar=False)
    assert a["hash_resultado"] == b["hash_resultado"] and R.reproduz(m, a)
    js = [j["dezenas"] for j in a["resultado"]["jogos"]]
    assert len({tuple(j) for j in js}) == 5 and all(len(set(x) & set(y)) <= 2 for x, y in combinations(js, 2))
    a["benchmark"] = {"medicoes": [1]}
    bt = {"sobreajuste": {"pbo": 0.5}, "apostadores_referencia": 10_000}
    ok = dict(hist=h, r=a, modelo=m, bt=bt, vazamento_ok=True, testes={"status": "aprovados"}, reproduzivel=True)
    ok["estab"] = P.estabilidade(h, g, m, js, reamostras=5, amostra=20_000)
    assert ok["estab"]["estavel"] and ok["estab"]["variacoes"] == 15
    p = R.portao(**ok); assert p["aprovado"] and not p["completo"] and "Caixa" in p["pendencias"][0]
    assert R.portao(**ok, sinc={"completa": True, "divergencias": [], "conferida_com_caixa": True})["completo"]
    assert not R.portao(**ok, sinc={"completa": False, "divergencias": []})["aprovado"]
    for k, v in (("vazamento_ok", False), ("testes", {"status": "REPROVADOS"}), ("reproduzivel", False), ("bt", None)):
        assert not R.portao(**{**ok, k: v})["aprovado"]
    man = R.registrar(str(tmp_path / "res"), a, {}, 1.0)
    assert {"quando", "codigo", "base_hash", "config", "sementes", "combinacoes", "hash_resultado", "hash_arquivos", "testes"} <= man.keys()
    assert json.loads((tmp_path / "res" / "execucoes.jsonl").read_text())["combinacoes"] == 50_063_860
    q = R.reproduzir(h, m, str(tmp_path / "res"), man["id"])
    assert q["mesmos_jogos"] and q["mesmo_hash"] and not q["mudou"]
    assert "modelo" in R.reproduzir(h, {**m, "dezenas": [x + i for i, x in enumerate(m["dezenas"])]}, str(tmp_path / "res"))["mudou"]


def test_seis_jogos_sem_dezena_repetida(com_ganhadores, tmp_path):
    h, g = com_ganhadores
    r = R.final_ranking(h, P.treinar(h, g), str(tmp_path), jogos=6, max_comuns=0, config={"threads": 2, "tam_lote": 5_000_000})
    js = [j["dezenas"] for j in r["resultado"]["jogos"]]
    assert len(js) == 6 and len({x for j in js for x in j}) == 36 and r["auditoria"]["aprovada"]


def test_atualizar_falha_com_mensagem_simples(com_ganhadores, tmp_path, monkeypatch):
    import importlib.util
    spec = importlib.util.spec_from_file_location("cli2", os.path.join(os.path.dirname(__file__), "..", "scripts", "msq.py"))
    cli = importlib.util.module_from_spec(spec); spec.loader.exec_module(cli)
    def cai(*a, **k): raise OSError("sem rede")
    monkeypatch.setattr(cli.data, "sincronizar", cai)
    with pytest.raises(SystemExit, match="não foi alterado"): cli.main(["atualizar", "--dados", str(tmp_path / "megasena.csv")])


def test_cli(com_ganhadores, tmp_path, capsys, monkeypatch):
    import importlib.util, msq.cache
    spec = importlib.util.spec_from_file_location("cli", os.path.join(os.path.dirname(__file__), "..", "scripts", "msq.py"))
    cli = importlib.util.module_from_spec(spec); spec.loader.exec_module(cli)
    monkeypatch.setattr(cli, "RES", str(tmp_path / "res"))
    monkeypatch.setattr(cli.B, "configuracao", lambda *a: {"escolhida": {"threads": 2, "tam_lote": 5_000_000}, "medicoes": []})
    p = str(tmp_path / "megasena.csv")
    cli.main(["validar", "--dados", p]); assert "Dados válidos" in capsys.readouterr().out
    for c in ("historico", "frequencia", "atraso", "pares", "estatistica", "modelo", "otimizar", "backtest"):
        cli.main([c, "--dados", p]); assert capsys.readouterr().out.strip()
    cli.main(["ranking", "--dados", p]); out = capsys.readouterr().out
    assert "50.063.860 de 50.063.860" in out and "Não é chance de acerto" in out and "auditoria independente: aprovada" in out
