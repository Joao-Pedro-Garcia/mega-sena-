"""Enumeração completa, auditoria independente, prova de cobertura, checkpoint e pontuação."""
import copy, functools, json, os
from itertools import combinations
from math import comb
import numpy as np, pytest
from msq import auditoria as U, benchmark as B, core, enumeracao as E

MODELO = {"nome": "teste", "dezenas": [int(x) for x in np.random.default_rng(0).integers(-200_000, 200_000, 60)],
          "consecutivo": 30_001, "mesma_coluna": 5_003, "mesma_linha": -7_001}
NULO = {"nome": "M0", "dezenas": [0] * 60, "consecutivo": 0, "mesma_coluna": 0, "mesma_linha": 0}
MOTORES = ["numpy"] + (["numba"] if E.TEM_NUMBA else [])


@functools.lru_cache
def bruto20():
    return bruto(20, MODELO)


def bruto(n, modelo):
    return {c: U.nota_simples(c, modelo) for c in combinations(range(1, n + 1), 6)}


@pytest.fixture(scope="module")
def universo(tmp_path_factory):
    """Uma execução COMPLETA das 50.063.860 combinações, com os 5 finalistas."""
    d = tmp_path_factory.mktemp("universo")
    return E.finalistas(MODELO, str(d), 5, threads=max(1, (os.cpu_count() or 2) - 1))


# ---------- enumeração ----------
def test_enumeracao_completa_e_auditoria_aprovada(universo):
    fin, passes = universo
    assert all(p["avaliadas"] == 50_063_860 == comb(60, 6) for p in passes)
    a = U.auditar(MODELO, passes[0], fin, threads=2)
    assert a["aprovada"], [e for e in a["evidencias"] if not e["ok"]]
    for k, v in core.distribuicoes_exatas().items():
        assert sum(v) == core.TOTAL and passes[0]["hist"].get(k, v) == v


@pytest.mark.parametrize("motor", MOTORES)
@pytest.mark.parametrize("lote", [777, 5000, 10**6])
def test_universo_pequeno_igual_a_itertools(tmp_path, motor, lote):
    ref = bruto20()
    r = E.enumerar(MODELO, str(tmp_path), total=comb(20, 6), tam_lote=lote, motor=motor, threads=2)
    assert r["avaliadas"] == len(ref) == 38_760 and r["soma_nota"] == sum(ref.values())
    assert r["melhor"][0] == min(ref.values()) == ref[tuple(E.de_mascara(r["melhor"][2]))]
    assert r["maior_nota"] == max(ref.values())


def test_numba_e_numpy_dao_o_mesmo_registro():
    if not E.TEM_NUMBA: pytest.skip("sem numba")
    esc = [int(E.mascara([[3, 9, 17, 33, 48, 59]])[0])]
    for ini in (0, 12_345_678, core.TOTAL - 300_000):
        assert E.processar_lote(ini, ini + 300_000, MODELO, esc, motor="numba") == E.processar_lote(ini, ini + 300_000, MODELO, esc, motor="numpy")


def test_guloso_exato_contra_forca_bruta(tmp_path):
    ref = bruto(18, MODELO); esc = []
    for _ in range(4):
        ok = [k for k in ref if all(len(set(k) & set(e)) <= 2 for e in esc)]
        esc.append(min(ok, key=lambda k: (ref[k], int(E.mistura(E.mascara([k]))[0]))))
    fin, _ = E.finalistas(MODELO, str(tmp_path), 4, total=comb(18, 6), tam_lote=4000)
    assert [tuple(f["dezenas"]) for f in fin] == esc


def test_desempate_deterministico_e_sem_vies(tmp_path):
    """Com todas as notas iguais, a escolha não pode favorecer números baixos (defeito da versão anterior)."""
    js = [E.finalistas(NULO, str(tmp_path), 1, semente=s, threads=2)[0][0]["dezenas"] for s in range(8)]
    assert js[:2] == [E.finalistas(NULO, str(tmp_path), 1, semente=s, tam_lote=7_000_000, threads=2)[0][0]["dezenas"] for s in range(2)]
    m = np.mean(js)  # média esperada 30,5; erro-padrão de 48 dezenas = 2,4
    assert 21 < m < 40 and max(map(max, js)) > 50


# ---------- a prova de cobertura detecta erros ----------
def _lotes():
    n = comb(20, 6)
    return [E.processar_lote(i, min(i + 10_000, n), MODELO) for i in range(0, n, 10_000)], n


@pytest.mark.parametrize("estraga,msg", [
    (lambda l: l.pop(1), "lacuna"), (lambda l: l.append(copy.deepcopy(l[1])), "sobreposição"), (lambda l: l.pop(), "incompleta"),
    (lambda l: l[2].update(contados=l[2]["contados"] - 1), "contagem"), (lambda l: l[2].update(invalidos=1), "inválido"),
    (lambda l: l[2].update(fora_ordem=1), "repetido"), (lambda l: l[2].update(primeira=l[1]["ultima"]), "emenda")])
def test_juntar_detecta_falhas(estraga, msg):
    lotes, n = _lotes()
    assert E.juntar(lotes, n)["avaliadas"] == n
    estraga(lotes)
    with pytest.raises(E.FalhaEnumeracao, match=msg): E.juntar(lotes, n)


def test_auditoria_reprova_resultado_adulterado(universo):
    fin, passes = universo
    p = {**passes[0], "soma_nota": passes[0]["soma_nota"] + 1, "soma_hash": passes[0]["soma_hash"] ^ 1}
    f = copy.deepcopy(fin); f[4]["dezenas"] = [1, 2, 3, 4, 5, 6]
    a = U.auditar(MODELO, p, f, threads=2); ruins = " ".join(e["item"] for e in a["evidencias"] if not e["ok"])
    assert not a["aprovada"] and "soma de notas" in ruins and "hash" in ruins and "finalista" in ruins


def test_auditoria_percebe_notas_trocadas_com_a_mesma_soma(universo):
    """Trocar o peso de duas dezenas mantém a soma total das notas; a auditoria tem de perceber mesmo assim."""
    fin, passes = universo; w = list(MODELO["dezenas"]); w[7], w[44] = w[44], w[7]
    a = U.auditar({**MODELO, "dezenas": w}, passes[0], fin, threads=2)
    itens = {e["item"]: e["ok"] for e in a["evidencias"]}
    assert itens["mesma soma de notas"] and not itens["cada nota igual nas duas implementações (soma de hash x nota)"] and not a["aprovada"]


# ---------- checkpoint ----------
def test_interrompe_e_retoma_com_o_mesmo_resultado(tmp_path):
    n = comb(25, 6); kw = dict(total=n, tam_lote=10_000)
    inteiro = E.enumerar(MODELO, str(tmp_path / "a"), **kw)

    def cai(feitos, _):
        if feitos == 7: raise KeyboardInterrupt
    with pytest.raises(KeyboardInterrupt): E.enumerar(MODELO, str(tmp_path / "b"), apos_lote=cai, **kw)
    r = E.enumerar(MODELO, str(tmp_path / "b"), **kw)
    assert r["lotes_retomados"] == 7
    fixos = ("avaliadas", "soma_nota", "soma_hash", "xor_hash", "soma_ligada", "melhor", "hist", "elegiveis", "empates_no_melhor")
    assert all(r[k] == inteiro[k] for k in fixos)
    assert E.enumerar(MODELO, str(tmp_path / "b"), **kw)["lotes_retomados"] == r["lotes"]  # nada é recalculado


def test_checkpoint_corrompido_e_refeito(tmp_path):
    kw = dict(total=comb(22, 6), tam_lote=10_000)
    a = E.enumerar(MODELO, str(tmp_path), **kw)
    ck = next(tmp_path.glob("enum-*.jsonl")); l = ck.read_text().splitlines()
    r = json.loads(l[0]); r["soma_nota"] += 5; l[0] = json.dumps(r)  # valor adulterado
    l[-1] = l[-1][:50]                                               # linha cortada por queda de energia
    ck.write_text("\n".join(l))
    b = E.enumerar(MODELO, str(tmp_path), **kw)
    assert b["lotes_descartados"] == 2 and b["soma_nota"] == a["soma_nota"] and b["avaliadas"] == a["avaliadas"]


def test_checkpoint_de_outro_modelo_nao_e_reaproveitado(tmp_path):
    kw = dict(total=comb(20, 6), tam_lote=10_000)
    E.enumerar(MODELO, str(tmp_path), **kw)
    assert E.enumerar({**MODELO, "consecutivo": 1}, str(tmp_path), **kw)["lotes_retomados"] == 0


def test_nao_inicia_sem_disco_ou_memoria(tmp_path, monkeypatch):
    with pytest.raises(E.FalhaEnumeracao, match="disco"): E.enumerar(MODELO, str(tmp_path), min_disco_mb=1e15)
    monkeypatch.setattr(B, "ram_livre_mb", lambda: 100)
    with pytest.raises(E.FalhaEnumeracao, match="memória"): B.configuracao(MODELO, str(tmp_path))


# ---------- pontuação ----------
def test_tres_implementacoes_da_nota():
    c = np.vstack([core.amostrar(3000, np.random.default_rng(4)), [[1, 2, 3, 4, 5, 6], [10, 20, 30, 40, 50, 60], [9, 10, 11, 20, 21, 31]]])
    m = E.mascara(c)
    bits = U.nota_bits(m, U._tabelas(MODELO["dezenas"]), MODELO["consecutivo"], MODELO["mesma_coluna"], MODELO["mesma_linha"])
    assert E.pontuar(c, MODELO).tolist() == bits.tolist() == [U.nota_simples([int(x) for x in j], MODELO) for j in c]
