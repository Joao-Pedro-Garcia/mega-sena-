"""As 12 skills existem, são legíveis pelo Claude Code e seus comandos funcionam sobre a MESMA base validada."""
import importlib.util, os, re, shlex
import pytest
from msq import cache, data

RAIZ = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
DOZE = ["historical-analyzer", "frequency-intelligence", "delay-analyzer", "pair-triple-analyzer", "statistical-engine", "combination-optimizer",
        "monte-carlo-simulator", "pattern-detector", "entropy-analyzer", "backtesting-engine", "data-validator", "final-ranking"]


def ler(s):
    p = os.path.join(RAIZ, s, "SKILL.md")
    if not os.path.exists(p): pytest.skip(f"{s} não está instalada ao lado do motor")
    with open(p, encoding="utf-8") as f: return f.read()


def comandos(txt):
    out = []
    for l in re.findall(r'scripts/msq\.py" ([^\n#]+)', txt): out.append(shlex.split(re.sub(r"\[[^\]]*\]", "", l)))
    return out


@pytest.mark.parametrize("s", DOZE)
def test_skill_valida_e_comandos_funcionam(s, com_ganhadores, tmp_path, monkeypatch, capsys):
    t = ler(s); m = re.match(r'---\nname: ([a-z-]+)\ndescription: "?(.{40,1024}?)"?\n---\n', t)
    assert m and m[1] == s and "**Entrada:**" in t and "**Saída:**" in t
    cs = comandos(t); assert cs
    spec = importlib.util.spec_from_file_location("cli", os.path.join(RAIZ, "mega-sena", "scripts", "msq.py"))
    cli = importlib.util.module_from_spec(spec); spec.loader.exec_module(cli)
    monkeypatch.setattr(cli, "RES", str(tmp_path / "res"))
    monkeypatch.setattr(cli.B, "configuracao", lambda *a: {"escolhida": {"threads": 2, "tam_lote": 5_000_000}, "medicoes": []})
    lidos, orig = [], data.carregar
    monkeypatch.setattr(data, "carregar", lambda p: lidos.append(p) or orig(p))
    base = str(tmp_path / "megasena.csv")
    for c in cs:
        if c[0] in ("sincronizar", "importar", "testar", "tudo"): continue  # rede ou execução completa: testados à parte
        lidos.clear(); cli.main([*c, "--dados", base] + (["--n", "20000"] if c[0] == "montecarlo" else []))
        assert capsys.readouterr().out.strip()
        assert c[0] == "status" or base in lidos  # passou pelo validador, na mesma base


def test_comandos_citados_existem():
    fonte = open(os.path.join(RAIZ, "mega-sena", "scripts", "msq.py"), encoding="utf-8").read()
    for s in DOZE + ["mega-sena"]:
        for c in comandos(ler(s)): assert f'"{c[0]}"' in fonte, (s, c)
