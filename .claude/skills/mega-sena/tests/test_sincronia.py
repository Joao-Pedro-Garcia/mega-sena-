"""Sincronização contra uma Caixa SIMULADA por HTTP: nada é inventado, alterado em silêncio nem baixado duas vezes."""
import hashlib, io, json, re, threading, zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import numpy as np, pytest
from msq import data
from conftest import escrever_csv


class Caixa:
    """Servidor local que imita a API, a planilha e o dataset aberto. `estraga[n]` altera a resposta do concurso n."""
    def __init__(self, tmp, n=40):
        h = data.carregar(escrever_csv(tmp / "fonte.csv", n=n))
        self.regs = {int(c): (str(d), ns) for c, d, ns in zip(h.concursos, h.datas, h.dezenas.tolist())}
        self.ultimo, self.recusa, self.estraga, self.pedidos, self.cai_no = n, set(), {}, [], None
        eu = self

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a): pass
            def do_GET(self):
                p = self.path.strip("/"); eu.pedidos.append(p)
                tipo = "planilha" if p == "planilha" else "aberto" if p == "aberto" else "api"
                if tipo in eu.recusa: return self.responde(403, b"<html>Forbidden</html>")
                self.responde(200, eu.planilha() if tipo == "planilha" else eu.aberto() if tipo == "aberto" else eu.api(p))
            def responde(self, cod, corpo):
                self.send_response(cod); self.send_header("Content-Length", str(len(corpo))); self.end_headers(); self.wfile.write(corpo)
        self.s = ThreadingHTTPServer(("127.0.0.1", 0), H); threading.Thread(target=self.s.serve_forever, daemon=True).start()
        self.url = f"http://127.0.0.1:{self.s.server_port}/"

    def json(self, n):
        d, ns = self.regs[n]; a, m, dia = d.split("-")
        return {"numero": n, "dataApuracao": f"{dia}/{m}/{a}", "listaDezenas": [f"{x:02d}" for x in ns], "tipoJogo": "MEGA_SENA",
                "dezenasSorteadasOrdemSorteio": [f"{x:02d}" for x in ns[::-1]],
                "listaRateioPremio": [{"faixa": k, "numeroDeGanhadores": k, "valorPremio": 100.5 * k} for k in (1, 2, 3)]}

    def api(self, p):
        n = int(p.split("/")[1]) if "/" in p else self.ultimo
        j = self.json(n); self.estraga.get(n, lambda j: None)(j)
        return json.dumps(j).encode()

    def planilha(self):
        import openpyxl
        wb = openpyxl.Workbook(); ws = wb.active
        ws.append(["Concurso", "Data do Sorteio", *[f"Bola{i}" for i in range(1, 7)], "Ganhadores 6 acertos", "Rateio 6 acertos", "Ganhadores 5 acertos", "Rateio 5 acertos", "Ganhadores 4 acertos", "Rateio 4 acertos"])
        for n, (d, ns) in self.regs.items():
            a, m, dia = d.split("-"); ws.append([n, f"{dia}/{m}/{a}", *ns[::-1], 1, "R$100,50", 2, "R$201,00", 3, "R$1.301,50"])
        b = io.BytesIO(); wb.save(b)
        # a planilha real da Caixa declara a dimensão só do cabeçalho: repete o defeito
        z, out = zipfile.ZipFile(b), io.BytesIO()
        with zipfile.ZipFile(out, "w") as w:
            for i in z.namelist():
                x = z.read(i)
                if i.endswith("sheet1.xml"):
                    y = re.sub(rb'<dimension ref="[^"]*"', b'<dimension ref="A1:N1"', x); assert y != x; x = y
                w.writestr(i, x)
        return out.getvalue()

    def aberto(self):
        return ("concurso;data;dezenas\n" + "\n".join(f"{n};{d};{' '.join(map(str, ns))}" for n, (d, ns) in self.regs.items())).encode()


@pytest.fixture
def caixa(tmp_path, monkeypatch):
    c = Caixa(tmp_path)
    for k in ("HTTP_PROXY", "http_proxy"): monkeypatch.delenv(k, raising=False)
    monkeypatch.setenv("no_proxy", "127.0.0.1")
    monkeypatch.setattr(data, "API", c.url + "megasena/"); monkeypatch.setattr(data, "PLANILHA", c.url + "planilha"); monkeypatch.setattr(data, "ABERTO", c.url + "aberto")
    c.base = str(tmp_path / "d" / "megasena.csv")
    yield c
    c.s.shutdown(); c.s.server_close()


def sinc(c, **k): return data.sincronizar(c.base, pausa=0, log=lambda *_: None, **k)


def iguais(c):
    h = data.carregar(c.base)
    return {int(a): (str(b), n) for a, b, n in zip(h.concursos, h.datas, h.dezenas.tolist())} == c.regs


def test_historico_completo_pela_planilha_oficial(caixa):
    r = sinc(caixa)
    assert r["fontes"] == {"caixa_planilha": "ok", "caixa_api": "ok"} and r["novos"] == 40 and r["completa"] and r["conferida_com_caixa"]
    assert iguais(caixa) and "aberto" not in caixa.pedidos
    assert data.carregar_ganhadores(data.caminho_ganhadores(caixa.base))[7] == (1, 100.5, 2, 201, 3, 1301.5)
    assert not data.carregar(caixa.base).avisos


def test_api_baixa_so_o_que_falta_e_nunca_duas_vezes(caixa):
    caixa.recusa = {"planilha"}; todos = dict(caixa.regs)
    caixa.ultimo = 35; r = sinc(caixa)
    assert r["novos"] == 35 and r["conferida_com_caixa"]
    caixa.pedidos.clear(); r = sinc(caixa)
    assert caixa.pedidos == ["planilha", "megasena"] and r["novos"] == 0 and r["versao"] == 1  # nada foi baixado de novo
    caixa.ultimo = 40; caixa.pedidos.clear(); r = sinc(caixa)
    assert r["novos"] == 5 and r["versao"] == 2 and len(caixa.pedidos) == 2 + 4 and iguais(caixa) and caixa.regs == todos


def test_caixa_recusa_usa_dataset_e_declara_pendencia(caixa):
    caixa.recusa = {"planilha", "api"}; r = sinc(caixa)
    assert r["fontes"]["dataset_aberto"] == "ok" and "403" in r["fontes"]["caixa_api"]
    assert r["completa"] and not r["conferida_com_caixa"] and r["conferidos_com_caixa"] == 0 and iguais(caixa)
    caixa.recusa = {"planilha"}; r = sinc(caixa, conferir=10)  # a Caixa voltou: confere os salvos, aos poucos
    assert r["conferidos_com_caixa"] == 10 and sinc(caixa, conferir=99)["conferida_com_caixa"]


def test_nenhuma_fonte_nao_altera_nada(caixa):
    sinc(caixa); antes = open(caixa.base, "rb").read()
    caixa.recusa = {"planilha", "api", "aberto"}
    with pytest.raises(data.FonteIndisponivel): sinc(caixa)
    assert open(caixa.base, "rb").read() == antes
    log = [json.loads(l) for l in open(data._irmao(caixa.base, "sincronizacoes.jsonl"))]
    assert [x["concluida"] for x in log] == [True, False] and log[1]["erros"]


@pytest.mark.parametrize("fontes", [("caixa_planilha",), ("caixa_api",), ("dataset_aberto",)])
def test_divergencia_interrompe_sem_gravar(caixa, fontes):
    caixa.recusa = {"planilha", "api"}; sinc(caixa); caixa.recusa = set()
    antes = open(caixa.base, "rb").read()
    d, ns = caixa.regs[38]; caixa.regs[38] = (d, sorted({*ns[:5], next(x for x in range(1, 61) if x not in ns)}))
    with pytest.raises(data.DadosInvalidos, match="divergência em 1 .*38"): sinc(caixa, fontes=fontes)
    assert open(caixa.base, "rb").read() == antes


def test_correcao_oficial_so_com_autorizacao_e_com_copia(caixa, tmp_path):
    caixa.recusa = {"planilha", "api"}; sinc(caixa); caixa.recusa = set(); antes = open(caixa.base, "rb").read()
    d, ns = caixa.regs[38]; caixa.regs[38] = (d, sorted({*ns[:5], next(x for x in range(1, 61) if x not in ns)}))
    r = sinc(caixa, aceitar_oficial=True)
    assert iguais(caixa) and r["divergencias"][0]["concurso"] == 38
    assert [p.read_bytes() for p in (tmp_path / "d").glob("megasena-antes-*.csv")] == [antes]


@pytest.mark.parametrize("estraga", [
    lambda j: j["listaDezenas"].__setitem__(0, "61"), lambda j: j["listaDezenas"].__setitem__(0, j["listaDezenas"][1]),
    lambda j: j["listaDezenas"].pop(), lambda j: j.__setitem__("dataApuracao", "31/02/2001"), lambda j: j.__setitem__("dataApuracao", "01/01/2999"),
    lambda j: j.__setitem__("numero", 11), lambda j: j.pop("listaDezenas"), lambda j: j.__setitem__("tipoJogo", "QUINA"),
    lambda j: j["dezenasSorteadasOrdemSorteio"].__setitem__(0, "99")])
def test_registro_ruim_vira_ausencia_relatada_nunca_suposicao(caixa, estraga):
    caixa.recusa = {"planilha"}; caixa.estraga = {12: estraga}
    r = sinc(caixa)
    assert r["ausentes"] == [12] and not r["completa"] and any("concurso 12" in e for e in r["erros"])
    assert 12 not in data.carregar(caixa.base).concursos
    caixa.estraga = {}; r = sinc(caixa)
    assert r["novos"] == 1 and r["completa"] and iguais(caixa)


def test_interrupcao_nao_perde_o_que_ja_veio(caixa):
    caixa.recusa = {"planilha"}
    orig = data._get
    def limitado(u):
        if u.endswith("/20"): raise KeyboardInterrupt
        return orig(u)
    data._get = limitado
    try:
        with pytest.raises(KeyboardInterrupt): sinc(caixa)
    finally: data._get = orig
    caixa.pedidos.clear(); sinc(caixa)
    assert iguais(caixa) and len([p for p in caixa.pedidos if p.startswith("megasena/")]) == 20  # do 20 ao 39; o 40 é o "último"


def test_pagina_de_erro_no_lugar_da_planilha(caixa, monkeypatch):
    monkeypatch.setattr(caixa, "planilha", lambda: b"<html>manutencao</html>")
    assert "não é uma planilha" in sinc(caixa)["fontes"]["caixa_planilha"] and iguais(caixa)


def test_alteracao_por_fora_e_percebida(caixa):
    sinc(caixa); l = open(caixa.base).read().splitlines(); c = l[5].split(","); c[2:] = map(str, [1, 2, 3, 4, 5, 6]); l[5] = ",".join(c)
    open(caixa.base, "w").write("\n".join(l) + "\n")
    assert any("hash diferente" in a for a in data.carregar(caixa.base).avisos)
    with pytest.raises(data.DadosInvalidos, match="divergência"): sinc(caixa)


def test_planilha_do_usuario_sem_rede(caixa, tmp_path):
    p = tmp_path / "Mega-Sena.xlsx"; p.write_bytes(caixa.planilha())
    r = sinc(caixa, fontes=(), planilha=str(p))
    assert r["conferida_com_caixa"] and iguais(caixa) and not caixa.pedidos
    assert r["sha256_planilha"] == hashlib.sha256(p.read_bytes()).hexdigest()


def test_data_vazia_e_preenchida_pela_fonte(caixa):
    import os
    os.makedirs(os.path.dirname(caixa.base)); data.salvar(caixa.base, [(n, "", ns) for n, (d, ns) in caixa.regs.items()])
    assert sinc(caixa)["novos"] == 0 and iguais(caixa)
