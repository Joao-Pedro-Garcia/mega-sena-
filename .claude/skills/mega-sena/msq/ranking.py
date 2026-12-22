"""Ranking final: universo completo + auditoria independente + manifesto reproduzível + portão de qualidade."""
import datetime as dt, hashlib, json, os, platform, subprocess, tempfile, time
import numpy as np
from . import AVISO, auditoria, benchmark, enumeracao as E, popularidade as P
from .cache import versao_codigo
from .combos import caracteristicas, diversidade
from .core import TOTAL, prob_acertos


def _hash(x):
    return hashlib.sha256(json.dumps(x, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def _arquivo_hash(p):
    with open(p, "rb") as f: return hashlib.sha256(f.read()).hexdigest()


def obter_modelo(hist, ganhadores, caminho):
    """Reutiliza o modelo salvo se dados e código forem os mesmos; senão reajusta (determinístico)."""
    h = _hash([hist.fonte_hash, sorted(ganhadores.items()), _arquivo_hash(P.__file__)])[:16]
    if os.path.exists(caminho):
        m = P.carregar(caminho)
        if m["dados_hash"] == h or not ganhadores: return m
    return P.salvar(P.treinar(hist, ganhadores), caminho, h)


def final_ranking(hist, modelo, dir_ck, jogos=5, config=None, auditar=True, log=None, max_comuns=E.MAX_COMUNS):
    """Avalia as 50.063.860 combinações e devolve os finalistas. Falha se a auditoria independente não aprovar."""
    bench = None
    if config is None:
        bench = benchmark.configuracao(modelo, dir_ck); config = bench["escolhida"]
    fin, passes = E.finalistas(modelo, dir_ck, jogos, log, max_comuns=max_comuns, **config)
    media = passes[0]["soma_nota"] / passes[0]["avaliadas"]
    passados = {tuple(x) for x in hist.dezenas.tolist()}
    for f in fin:
        c = caracteristicas(np.array([f["dezenas"]]))
        f.update({k: int(c[k][0]) for k in ("soma", "amplitude", "pares", "baixos", "decadas")},
                 premio_quadra_vs_medio=round(float(np.exp((media - f["nota"]) / P.ESCALA)), 3), ja_sorteado=tuple(f["dezenas"]) in passados,
                 extrapolado=f["nota"] < modelo.get("relatorio", {}).get("faixa_observada", [f["nota"]])[0])
    aud = auditoria.auditar(modelo, passes[0], fin, max_comuns, threads=config["threads"]) if auditar else None
    if aud and not aud["aprovada"]:
        raise E.FalhaEnumeracao("auditoria reprovada: " + "; ".join(e["item"] for e in aud["evidencias"] if not e["ok"]))
    p = prob_acertos()
    # só o que é determinístico entra no resultado (e no hash); tempos e máquina ficam no manifesto
    res = {"universo": TOTAL, "combinacoes_avaliadas": passes[0]["avaliadas"], "passagens_completas": len(passes),
           "avaliacoes_somadas": sum(x["avaliadas"] for x in passes), "soma_hash": f"{passes[0]['soma_hash']:016x}",
           "xor_hash": f"{passes[0]['xor_hash']:016x}", "soma_nota": passes[0]["soma_nota"], "soma_ligada": f"{passes[0]['soma_ligada']:016x}", "modelo": modelo["nome"], "modelo_hash": P.hash_pesos(modelo),
           "base": {"concursos": len(hist), "ultimo": int(hist.concursos[-1]), "data": str(hist.datas[-1]), "hash": hist.fonte_hash},
           "criterio": {"max_em_comum": max_comuns, "semente_desempate": E.SEMENTE_DESEMPATE}, "jogos": fin,
           "diversidade": diversidade([f["dezenas"] for f in fin]),
           "chance_sena_por_jogo": f"1 em {TOTAL:,}".replace(",", "."), "chance_quadra_ou_mais_por_jogo": p[4] + p[5] + p[6], "aviso": AVISO}
    return {"resultado": res, "hash_resultado": _hash(res), "auditoria": aud, "config": config, "benchmark": bench,
            "execucao": {"segundos_enumeracao": round(sum(x["segundos"] for x in passes), 2), "motor": passes[0]["motor"],
                         "lotes": sum(x["lotes"] for x in passes), "lotes_retomados": sum(x["lotes_retomados"] for x in passes)}}


def reproduz(modelo, r):
    """Refaz a escolha do zero (sem checkpoint, com outro tamanho de lote e 1 thread) e compara."""
    with tempfile.TemporaryDirectory() as d:
        fin, passes = E.finalistas(modelo, d, len(r["resultado"]["jogos"]), tam_lote=3_333_333, threads=1,
                                    max_comuns=r["resultado"]["criterio"]["max_em_comum"])
    return ([f["dezenas"] for f in fin] == [j["dezenas"] for j in r["resultado"]["jogos"]]
            and f"{passes[0]['soma_hash']:016x}" == r["resultado"]["soma_hash"] and passes[0]["soma_nota"] == r["resultado"]["soma_nota"])


def _git(raiz):
    try:
        q = lambda *a: subprocess.run(["git", "-C", raiz, *a], capture_output=True, text=True, timeout=10, check=True).stdout.strip()
        return {"commit": q("rev-parse", "HEAD"), "codigo_alterado": bool(q("status", "--porcelain", "--", ".claude"))}
    except Exception:
        return {"commit": None}


def ler_testes(dir_res):
    p = os.path.join(dir_res, "testes.json")
    if not os.path.exists(p): return {"status": "não executados"}
    with open(p, encoding="utf-8") as f: t = json.load(f)
    return t if t.get("codigo") == versao_codigo() else {"status": "desatualizados (o código mudou)"}


def portao(hist, r, modelo, bt, vazamento_ok, testes, reproduzivel, estab=None, sinc=None):
    """Quality gate: só aprova com evidência de cada item."""
    a = r["auditoria"]; jogos = [tuple(j["dezenas"]) for j in r["resultado"]["jogos"]]
    itens = {
        "cobertura integral das 50.063.860 combinações": r["resultado"]["combinacoes_avaliadas"] == TOTAL,
        "auditoria independente aprovada": bool(a and a["aprovada"]),
        "testes automatizados aprovados (código atual)": testes.get("status") == "aprovados",
        "backtest com divisão temporal e referência aleatória": bool(bt and bt["sobreajuste"] and bt["apostadores_referencia"] >= 1000),
        "benchmark realizado": bool(r["benchmark"] and r["benchmark"]["medicoes"]),
        "integridade da base (sem avisos)": not hist.avisos,
        "modelo de popularidade aprovado fora da amostra": bool(modelo["relatorio"]["aprovado"]),
        "jogos distintos, válidos, dentro da regra de sobreposição e reproduzíveis": reproduzivel and len(set(jogos)) == len(jogos) and r["resultado"]["diversidade"]["max_em_comum"] <= r["resultado"]["criterio"]["max_em_comum"] and all(len(set(j)) == 6 and 1 <= min(j) and max(j) <= 60 and list(j) == sorted(j) for j in jogos),
        "classificação estável a mudanças nos pesos": bool(estab and estab["estavel"]),
        "sem vazamento de dados futuros": vazamento_ok}
    if sinc is not None: itens["base sincronizada, completa e sem divergências"] = bool(sinc.get("completa") and not sinc.get("divergencias"))
    pend = [] if sinc and sinc.get("conferida_com_caixa") else [f"conferência direta com a Caixa: {(sinc or {}).get('conferidos_com_caixa', 0)} de {len(hist)} concursos"]
    return {"aprovado": all(itens.values()), "completo": all(itens.values()) and not pend, "itens": itens, "pendencias": pend}


def registrar(dir_res, r, extras, segundos):
    """Grava o resultado determinístico e acrescenta uma linha ao manifesto de execuções."""
    os.makedirs(dir_res, exist_ok=True)
    arq = {"resultado.json": r["resultado"], "auditoria.json": {k: r["auditoria"][k] for k in ("aprovada", "evidencias")} if r["auditoria"] else None,
           "benchmark.json": r["benchmark"], **extras}
    hashes = {}
    for nome, c in arq.items():
        if c is None: continue
        p = os.path.join(dir_res, nome)
        with open(p + ".tmp", "w", encoding="utf-8") as f: json.dump(c, f, ensure_ascii=False, indent=1, default=lambda o: o.item() if hasattr(o, "item") else str(o))
        os.replace(p + ".tmp", p); hashes[nome] = _arquivo_hash(p)
    import numpy
    quando = dt.datetime.now(dt.timezone.utc)
    m = {"id": f"{quando:%Y%m%dT%H%M%SZ}-{r['hash_resultado'][:8]}", "pico_ram_mb": round(benchmark._pico_mb()), "quando": quando.isoformat(timespec="seconds"), "codigo": versao_codigo(), "git": _git(os.path.dirname(os.path.abspath(dir_res))),
         "base_hash": r["resultado"]["base"]["hash"], "modelo_hash": r["resultado"]["modelo_hash"], "config": r["config"],
         "sementes": {"desempate": E.SEMENTE_DESEMPATE, "backtest": 3, "padroes": 11, "entropia": 7, "pares": 13, "temporal": 17, "calibracao": 99},
         "combinacoes": r["resultado"]["combinacoes_avaliadas"], "avaliacoes_somadas": r["resultado"]["avaliacoes_somadas"], **r["execucao"],
         "segundos_total": round(segundos, 1), "criterio": r["resultado"]["criterio"], "auditoria": bool(r["auditoria"] and r["auditoria"]["aprovada"]),
         "jogos": [j["dezenas"] for j in r["resultado"]["jogos"]], "hash_resultado": r["hash_resultado"],
         "hash_arquivos": hashes, "testes": ler_testes(dir_res), "ambiente": {"python": platform.python_version(), "numpy": numpy.__version__, "numba": E.numba.__version__ if E.TEM_NUMBA else None}}
    if "portao.json" in extras: m["portao_aprovado"] = extras["portao.json"]["aprovado"]
    with open(os.path.join(dir_res, "execucoes.jsonl"), "a", encoding="utf-8") as f: f.write(json.dumps(m, ensure_ascii=False) + "\n")
    return m


def ler_execucoes(dir_res):
    p = os.path.join(dir_res, "execucoes.jsonl")
    if not os.path.exists(p): return []
    with open(p, encoding="utf-8") as f: return [json.loads(l) for l in f if l.strip()]


def reproduzir(hist, modelo, dir_res, ident=None):
    """Refaz do zero uma execução registrada e compara. Se a base, o modelo ou o código mudaram, diz qual mudou."""
    ex = [e for e in ler_execucoes(dir_res) if not ident or e.get("id") == ident]
    if not ex: raise ValueError("execução não encontrada em execucoes.jsonl")
    e = ex[-1]
    mudou = [n for n, a, b in (("base", e["base_hash"], hist.fonte_hash), ("modelo", e["modelo_hash"], P.hash_pesos(modelo)), ("código", e["codigo"], versao_codigo())) if a != b]
    with tempfile.TemporaryDirectory() as d:
        r = final_ranking(hist, modelo, d, len(e["jogos"]), e["config"], auditar=False, max_comuns=e.get("criterio", {}).get("max_em_comum", E.MAX_COMUNS))
    return {"id": e.get("id"), "quando": e["quando"], "mudou": mudou, "mesmos_jogos": [j["dezenas"] for j in r["resultado"]["jogos"]] == e["jogos"],
            "mesmo_hash": r["hash_resultado"] == e["hash_resultado"]}
