"""Leitura, validação, download e cache dos resultados históricos."""
import csv, datetime as dt, hashlib, json, os, time, urllib.error, urllib.request
from dataclasses import dataclass
import numpy as np

CAMPOS = ["concurso", "data", "d1", "d2", "d3", "d4", "d5", "d6"]
API = "https://servicebus2.caixa.gov.br/portaldeloterias/api/megasena/"


class DadosInvalidos(ValueError):
    pass


@dataclass
class Historico:
    concursos: np.ndarray  # (n,) int
    datas: np.ndarray      # (n,) datetime64[D]
    dezenas: np.ndarray    # (n, 6) int16 ordenadas
    fonte_hash: str
    avisos: list

    def ate(self, t):
        """Somente os sorteios anteriores ao índice t (sem informação futura)."""
        h = Historico(self.concursos[:t], self.datas[:t], self.dezenas[:t], f"{self.fonte_hash}:{t}", [])
        h.dezenas.setflags(write=False)
        return h

    def __len__(self):
        return len(self.concursos)


def validar_linhas(linhas, hoje=None):
    """Valida linhas (concurso, data, 6 dezenas). Erros param; avisos só informam."""
    hoje = hoje or dt.date.today()
    erros, avisos, vistos, ant = [], [], {}, None
    conc, datas, dez = [], [], []
    for i, l in enumerate(linhas, start=2):
        try:
            c = int(l["concurso"])
            txt = str(l.get("data") or "").strip()
            d = dt.date.fromisoformat(txt) if txt else None   # data opcional (fontes sem data)
            ns = [int(l[f"d{j}"]) for j in range(1, 7)]
        except (KeyError, ValueError, TypeError) as e:
            erros.append(f"linha {i}: campo ausente ou inválido ({e})"); continue
        if c <= 0: erros.append(f"linha {i}: concurso {c} inválido")
        if c in vistos: erros.append(f"linha {i}: concurso {c} repetido (linha {vistos[c]})")
        vistos[c] = i
        if any(n < 1 or n > 60 for n in ns): erros.append(f"linha {i}: dezena fora de 1..60 {ns}")
        if len(set(ns)) != 6: erros.append(f"linha {i}: dezenas repetidas {ns}")
        if d is not None and d > hoje: erros.append(f"linha {i}: data {d} no futuro")
        if ant and c < ant[0]: erros.append(f"linha {i}: concurso {c} fora de ordem")
        if ant and d is not None and ant[1] is not None and c > ant[0] and d < ant[1]: erros.append(f"linha {i}: data {d} anterior à do concurso {ant[0]}")
        ant = (c, d)
        conc.append(c); datas.append(d); dez.append(sorted(ns))
    if erros:
        raise DadosInvalidos("\n".join(erros[:50]) + (f"\n... e mais {len(erros)-50}" if len(erros) > 50 else ""))
    if not conc:
        raise DadosInvalidos("arquivo sem sorteios")
    faltando = sorted(set(range(conc[0], conc[-1] + 1)) - set(conc))
    if faltando:
        avisos.append(f"{len(faltando)} concursos ausentes na sequência (ex.: {faltando[:5]})")
    sem = sum(x is None for x in datas)
    if sem:
        avisos.append(f"{sem} concursos sem data (as análises usam a ordem dos concursos)")
    tup = [tuple(x) for x in dez]
    if len(set(tup)) != len(tup):
        avisos.append("há sorteios com as mesmas 6 dezenas (confira se não é linha duplicada)")
    return conc, datas, dez, avisos


def carregar(caminho):
    with open(caminho, newline="", encoding="utf-8") as f:
        bruto = f.read()
    linhas = list(csv.DictReader(bruto.splitlines()))
    if not linhas or set(CAMPOS) - set(linhas[0].keys()):
        raise DadosInvalidos(f"cabeçalho esperado: {','.join(CAMPOS)}")
    conc, datas, dez, avisos = validar_linhas(linhas)
    m = ler_manifesto(caminho)
    if m and m.get("sha256") != hashlib.sha256(bruto.encode()).hexdigest():
        avisos.append("o arquivo mudou depois da última sincronização validada (hash diferente)")
    h = Historico(np.array(conc), np.array([x if x is not None else "NaT" for x in datas], dtype="datetime64[D]"),
                  np.array(dez, dtype=np.int16), hashlib.sha256(bruto.encode()).hexdigest()[:16], avisos)
    h.dezenas.setflags(write=False)
    return h


def salvar(caminho, registros):
    os.makedirs(os.path.dirname(os.path.abspath(caminho)), exist_ok=True)
    with open(caminho, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f); w.writerow(CAMPOS)
        for c, d, ns in sorted(registros):
            w.writerow([c, d, *sorted(ns)])


class FonteIndisponivel(OSError):
    pass


def _abrir(url, tentativas=3, aceita="application/json"):
    """Bytes da URL. Recusa (4xx) não é insistida; falha de rede ou 5xx tem nova tentativa."""
    for k in range(tentativas):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0", "Accept": aceita})
            with urllib.request.urlopen(req, timeout=60) as r: return r.read()
        except urllib.error.HTTPError as e:
            if e.code < 500 or k == tentativas - 1: raise FonteIndisponivel(f"HTTP {e.code}") from e
        except OSError as e:
            if k == tentativas - 1: raise FonteIndisponivel(str(getattr(e, "reason", e))) from e
        time.sleep(2 ** k)


def _get(url):
    try: return json.loads(_abrir(url))
    except ValueError as e: raise FonteIndisponivel("resposta não é JSON") from e


# ---- sincronização: Caixa primeiro; dataset aberto só quando ela recusa ----

PLANILHA = "https://servicebus2.caixa.gov.br/portaldeloterias/api/resultados/download?modalidade=Mega-Sena"
ABERTO = "https://valorfinal.com.br/dados/loterias/megasena.csv"  # dataset aberto (CC BY 4.0)
FONTES = ("caixa_planilha", "caixa_api", "dataset_aberto")


def _irmao(caminho, nome):
    return os.path.join(os.path.dirname(os.path.abspath(caminho)), nome)


def ler_manifesto(caminho):
    p = _irmao(caminho, "sincronizacao.json")
    if not os.path.exists(p): return None
    try:
        with open(p, encoding="utf-8") as f: m = json.load(f)
    except ValueError as e: raise DadosInvalidos(f"manifesto de sincronização corrompido: {p}") from e
    return m if m.get("arquivo") == os.path.basename(caminho) else None


def registro_caixa(j, n):
    """Converte e valida UMA resposta da API da Caixa. Qualquer dúvida é erro; nada é completado por suposição."""
    try:
        num, d = int(j["numero"]), dt.datetime.strptime(j["dataApuracao"], "%d/%m/%Y").date()
        ns = [int(x) for x in j["listaDezenas"]]
    except (KeyError, TypeError, ValueError) as e: raise DadosInvalidos(f"concurso {n}: resposta incompleta ({e})") from e
    if num != n: raise DadosInvalidos(f"concurso {n}: a fonte respondeu o concurso {num}")
    if j.get("tipoJogo") not in (None, "MEGA_SENA"): raise DadosInvalidos(f"concurso {n}: jogo {j['tipoJogo']}")
    if len(ns) != 6: raise DadosInvalidos(f"concurso {n}: {len(ns)} dezenas")
    try: validar_linhas([dict(zip(CAMPOS, (num, d.isoformat(), *ns)))])
    except DadosInvalidos as e: raise DadosInvalidos(f"concurso {n}: {str(e).removeprefix('linha 2: ')}") from e
    ordem = j.get("dezenasSorteadasOrdemSorteio")
    if ordem and sorted(map(int, ordem)) != sorted(ns): raise DadosInvalidos(f"concurso {n}: a ordem de sorteio não bate com as dezenas")
    fx = {int(x["faixa"]): x for x in j.get("listaRateioPremio") or []}
    g = tuple(float(fx[k][c] or 0) for k in (1, 2, 3) for c in ("numeroDeGanhadores", "valorPremio")) if {1, 2, 3} <= fx.keys() else None
    return (num, d.isoformat(), sorted(ns)), g


def _ler_oficiais(caminho):
    """Registros já obtidos da Caixa ({concurso: (data, dezenas)}): não são baixados de novo. Linha cortada é ignorada."""
    p, out = _irmao(caminho, "caixa_oficial.jsonl"), {}
    if os.path.exists(p):
        with open(p, encoding="utf-8") as f:
            for l in f:
                try: c, d, ns = json.loads(l)[:3]; validar_linhas([dict(zip(CAMPOS, (c, d, *ns)))]); out[c] = (d, sorted(ns))
                except (ValueError, TypeError): continue
    return out


def _da_planilha(origem, oficiais, ganh):
    regs, g = ler_planilha(origem)
    validar_linhas([dict(zip(CAMPOS, (c, d, *ns))) for c, d, ns in sorted(regs)])  # inclui duplicidade
    oficiais.update({c: (d, sorted(ns)) for c, d, ns in regs}); ganh.update(g)
    return max(c for c, _, _ in regs)


def sincronizar(caminho, fontes=FONTES, planilha=None, conferir=30, aceitar_oficial=False, pausa=0.15, log=print):
    """Traz concursos novos, confere os já salvos com a Caixa e só grava se tudo validar. Devolve o relatório.

    - `planilha`: arquivo .xlsx baixado do site da Caixa pelo usuário (dispensa a rede).
    - `conferir`: quantos concursos já salvos, ainda sem registro oficial, consultar na API (0 = nenhum).
    - Divergência com a Caixa interrompe tudo, sem gravar; `aceitar_oficial=True` corrige pelo valor oficial e guarda cópia.
    """
    t0 = dt.datetime.now(dt.timezone.utc)
    local, antes_hash = {}, None
    if os.path.exists(caminho):
        h = carregar(caminho); antes_hash = _sha(caminho)
        local = {int(c): ("" if np.isnat(d) else str(d), [int(x) for x in ns]) for c, d, ns in zip(h.concursos, h.datas, h.dezenas)}
    ant = ler_manifesto(caminho) or {}
    oficiais = _ler_oficiais(caminho); guardados = set(oficiais); aberto, ganh = {}, {}
    rel = {"quando_utc": t0.isoformat(timespec="seconds"), "fontes": {}, "erros": [], "divergencias": []}
    ultimo = 0

    def tentar(nome, fn):
        nonlocal ultimo
        try: ultimo = max(ultimo, fn()); rel["fontes"][nome] = "ok"; return True
        except (OSError, DadosInvalidos) as e: rel["fontes"][nome] = f"falhou: {e}"; rel["erros"].append(f"{nome}: {e}"); return False

    def por_planilha():
        b = _abrir(PLANILHA, aceita="*/*")
        if b[:2] != b"PK": raise DadosInvalidos("a resposta não é uma planilha .xlsx")
        p = _irmao(caminho, "Mega-Sena-caixa.xlsx"); os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p + ".tmp.xlsx", "wb") as f: f.write(b)
        u = _da_planilha(p + ".tmp.xlsx", oficiais, ganh); os.replace(p + ".tmp.xlsx", p)
        rel["sha256_planilha"] = _sha(p); return u

    def por_api():
        j = _get(API); u = int(j["numero"])
        sem = [n for n in range(u, 0, -1) if n in local and n not in oficiais][:conferir]
        alvo = sorted([n for n in range(1, u + 1) if n not in local and n not in oficiais] + sem)
        os.makedirs(os.path.dirname(os.path.abspath(caminho)), exist_ok=True)
        with open(_irmao(caminho, "caixa_oficial.jsonl"), "a", encoding="utf-8") as f:
            for k, n in enumerate(alvo, 1):  # gravado um a um: interromper não perde o que já veio
                try: (c, d, ns), g = registro_caixa(j if n == u else _get(f"{API}{n}"), n)
                except DadosInvalidos as e: rel["erros"].append(str(e)); continue
                oficiais[c] = (d, ns); guardados.add(c)
                if g: ganh[c] = g
                f.write(json.dumps([c, d, ns]) + "\n"); f.flush()
                if k % 200 == 0: log(f"  {k}/{len(alvo)} concursos da Caixa")
                if n != u: time.sleep(pausa)
        return u

    def por_aberto():
        regs = [(int(l["concurso"]), l["data"], [int(x) for x in l["dezenas"].split()]) for l in csv.DictReader(_abrir(ABERTO, aceita="*/*").decode("utf-8").splitlines(), delimiter=";")]
        validar_linhas([dict(zip(CAMPOS, (c, d, *ns))) for c, d, ns in regs])
        aberto.update({c: (d, sorted(ns)) for c, d, ns in regs}); return max(aberto)

    # só o .xlsx é tratado como registro da Caixa; um CSV qualquer vale como fonte secundária
    if planilha and tentar("planilha_informada", lambda: _da_planilha(planilha, oficiais if str(planilha).lower().endswith((".xlsx", ".xlsm")) else aberto, ganh)):
        rel["sha256_planilha"] = _sha(planilha)
    if "caixa_planilha" in fontes: tentar("caixa_planilha", por_planilha)
    api_ok = "caixa_api" in fontes and tentar("caixa_api", por_api)
    if "dataset_aberto" in fontes and not api_ok and rel["fontes"].get("caixa_planilha") != "ok" and not planilha: tentar("dataset_aberto", por_aberto)
    if "ok" not in rel["fontes"].values():
        rel["concluida"] = False; _registrar(caminho, rel); raise FonteIndisponivel("nenhuma fonte respondeu: " + "; ".join(rel["erros"]))

    # conferência campo a campo com cada fonte
    for nome, fonte in (("caixa", oficiais), ("dataset aberto", aberto)):
        for c in sorted(set(local) & set(fonte)):
            (dl, nl), (df, nf) = local[c], fonte[c]
            if nl != nf or (dl and dl != df): rel["divergencias"].append({"concurso": c, "fonte": nome, "local": [dl, nl], "na_fonte": [df, nf]})
    ruins = [x for x in rel["divergencias"] if x["fonte"] != "caixa" or not aceitar_oficial]
    if ruins:
        rel["concluida"] = False; _registrar(caminho, rel)
        raise DadosInvalidos(f"divergência em {len(ruins)} concurso(s) (ex.: {ruins[0]}): nada foi alterado")

    final = {**aberto, **local, **{c: v for c, v in oficiais.items() if c not in local or aceitar_oficial or not local[c][0]}}
    tmp = caminho + ".novo"; salvar(tmp, [(c, d, ns) for c, (d, ns) in final.items()])
    try:
        h = carregar(tmp)
        lido = {int(c): ("" if np.isnat(d) else str(d), ns) for c, d, ns in zip(h.concursos, h.datas, h.dezenas.tolist())}
        if lido != {c: (d, sorted(ns)) for c, (d, ns) in final.items()}: raise DadosInvalidos("o arquivo gravado não confere com o que foi recebido")
    except DadosInvalidos as e:
        os.remove(tmp); rel["concluida"] = False; rel["erros"].append(str(e)); _registrar(caminho, rel); raise
    if _sha(tmp) == antes_hash: os.remove(tmp)
    else:
        if antes_hash and rel["divergencias"]:  # correção de dado antigo: guarda a versão anterior
            import shutil
            shutil.copy2(caminho, _irmao(caminho, f"megasena-antes-{antes_hash[:12]}.csv"))
        os.replace(tmp, caminho)
    cg = caminho_ganhadores(caminho); g0 = carregar_ganhadores(cg)
    if any(g0.get(c) != v for c, v in ganh.items()): salvar_ganhadores(cg, {**g0, **ganh})
    novos_of = sorted(set(oficiais) - guardados)
    if novos_of:
        with open(_irmao(caminho, "caixa_oficial.jsonl"), "a", encoding="utf-8") as f:
            for c in novos_of: f.write(json.dumps([c, *oficiais[c]]) + "\n")

    aus = sorted(set(range(1, max(ultimo, max(final)) + 1)) - set(final))
    conf = sorted(c for c in final if c in oficiais and tuple(oficiais[c]) == tuple(final[c]))
    sha = _sha(caminho)
    rel.update(arquivo=os.path.basename(caminho), versao=int(ant.get("versao", 0)) + (ant.get("sha256") != sha), sha256=sha, concursos=len(final),
               ultimo=max(final), ultimo_na_fonte=ultimo, data_ultimo=final[max(final)][0], novos=len(set(final) - set(local)), ausentes=aus,
               conferidos_com_caixa=len(conf), pendentes_de_conferencia=len(final) - len(conf),
               completa=not aus and max(final) >= ultimo, conferida_com_caixa=len(conf) == len(final), concluida=True)
    with open(_irmao(caminho, "sincronizacao.json") + ".tmp", "w", encoding="utf-8") as f: json.dump(rel, f, ensure_ascii=False, indent=1)
    os.replace(_irmao(caminho, "sincronizacao.json") + ".tmp", _irmao(caminho, "sincronizacao.json"))
    _registrar(caminho, rel)
    return rel


def _sha(p):
    with open(p, "rb") as f: return hashlib.sha256(f.read()).hexdigest()


def _registrar(caminho, rel):
    """Histórico de sincronizações, inclusive as que falharam."""
    p = _irmao(caminho, "sincronizacoes.jsonl"); os.makedirs(os.path.dirname(p), exist_ok=True)
    r = {**rel, "ausentes": rel.get("ausentes", [])[:50], "divergencias": rel["divergencias"][:20]}
    with open(p, "a", encoding="utf-8") as f: f.write(json.dumps(r, ensure_ascii=False) + "\n")


def horas_desde_sincronizacao(caminho):
    m = ler_manifesto(caminho)
    return None if not m else (dt.datetime.now(dt.timezone.utc) - dt.datetime.fromisoformat(m["quando_utc"])).total_seconds() / 3600


def caminho_ganhadores(caminho):
    return os.path.join(os.path.dirname(os.path.abspath(caminho)), "ganhadores.csv")


def _norm(s):
    import unicodedata
    s = unicodedata.normalize("NFKD", str(s or "")).encode("ascii", "ignore").decode().lower()
    return "".join(ch for ch in s if ch.isalnum())


def importar_planilha(origem, destino):
    """Converte uma planilha para um CSV padrão novo e valida. Para juntar com a base existente, use sincronizar(planilha=...)."""
    regs, ganh = ler_planilha(origem)
    salvar(destino, regs)
    if ganh: salvar_ganhadores(caminho_ganhadores(destino), {**carregar_ganhadores(caminho_ganhadores(destino)), **ganh})
    return carregar(destino)  # valida; levanta DadosInvalidos se algo estiver errado


def ler_planilha(origem):
    """Lê a planilha oficial da Caixa (.xlsx) ou um CSV com cabeçalho parecido (Concurso, Data do Sorteio, Bola1..Bola6).
    Devolve ([(concurso, data, dezenas)], {concurso: ganhadores e prêmios})."""
    linhas = []
    if str(origem).lower().endswith((".xlsx", ".xlsm")):
        import openpyxl
        # sem read_only: a planilha da Caixa declara a dimensão errada (A1:T1), e esse modo leria só o cabeçalho
        ws = openpyxl.load_workbook(origem, data_only=True).worksheets[0]
        linhas = [list(r) for r in ws.iter_rows(values_only=True)]
    else:
        with open(origem, newline="", encoding="utf-8-sig") as f:
            amostra = f.read(4096); f.seek(0)
            linhas = list(csv.reader(f, delimiter=";" if amostra.count(";") > amostra.count(",") else ","))
    for i, cab in enumerate(linhas[:20]):  # acha a linha de cabeçalho
        n = [_norm(c) for c in cab]
        if any(x.startswith("concurso") for x in n): break
    else:
        raise DadosInvalidos("não achei a coluna 'Concurso' na planilha")
    ic = next(j for j, x in enumerate(n) if x.startswith("concurso"))
    idt = next((j for j, x in enumerate(n) if x.startswith("data")), None)
    ib = [j for j, x in enumerate(n) if x.startswith(("bola", "dezena", "coluna")) or x in ("d1", "d2", "d3", "d4", "d5", "d6")][:6]
    if idt is None or len(ib) != 6:
        raise DadosInvalidos(f"colunas esperadas: Concurso, Data, 6 dezenas (achei {cab})")
    # ganhadores e rateios por faixa, se a planilha tiver (a oficial tem)
    cg = [next((j for j, x in enumerate(n) if x.startswith(p) and f"{f}acertos" in x), None) for f in (6, 5, 4) for p in ("ganhadores", "rateio")]
    val = lambda v: float(v) if isinstance(v, (int, float)) else _num("".join(ch for ch in str(v or "") if ch.isdigit() or ch in ".,"))
    regs, ganh = [], {}
    for r in linhas[i + 1:]:
        if not r or r[ic] in (None, ""): continue
        d = r[idt]
        if isinstance(d, (dt.datetime, dt.date)):
            d = d.date() if isinstance(d, dt.datetime) else d
        else:
            s = str(d).strip()
            d = dt.datetime.strptime(s, "%d/%m/%Y").date() if "/" in s else dt.date.fromisoformat(s[:10])
        regs.append((int(float(r[ic])), d.isoformat(), [int(float(r[j])) for j in ib]))
        if None not in cg: ganh[regs[-1][0]] = tuple(val(r[j]) for j in cg)
    if not regs: raise DadosInvalidos("planilha sem concursos")
    return regs, ganh


# ---- ganhadores por faixa (base do modelo de popularidade) ----

CAMPOS_G = ["concurso", "g6", "r6", "g5", "r5", "g4", "r4"]  # g = ganhadores, r = prêmio por ganhador (R$)
SITE_G = "https://resultadosdeloteria.com.br/loterias/mega-sena/concurso_{c}_{d:02d}_{m}_{a}_{s}"
_MES = "janeiro fevereiro marco abril maio junho julho agosto setembro outubro novembro dezembro".split()
_SEM = "segunda terca quarta quinta sexta sabado domingo".split()


def _num(s):
    return float(s.replace(".", "").replace(",", ".")) if s else 0.0


def ler_pagina_ganhadores(html_txt, concurso, dezenas):
    """Extrai (g6,r6,g5,r5,g4,r4). Levanta erro se a página não for do concurso e das dezenas pedidas."""
    import html, re
    t = html.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style).*?</\1>", " ", html_txt)))
    t = re.sub(r"\s+", " ", t)
    m = re.search(rf"concurso {concurso} da Mega-Sena , realizado.*?\. ((?:\d\d ){{6}})", t)
    if not m or sorted(map(int, m[1].split())) != sorted(map(int, dezenas)):
        raise DadosInvalidos(f"página não confere com o concurso {concurso}")
    bloco = t[t.index("Faixa Ganhadores"):][:6000]
    out = []
    for nome in ("sena", "quina", "quadra"):
        x = re.search(rf"\({nome}\) ([\d.]+|N\S+)(.*?)(?=\d acertos|Compartilhar|$)", bloco)
        if not x: raise DadosInvalidos(f"faixa {nome} ausente no concurso {concurso}")
        g = int(x[1].replace(".", "")) if x[1][0].isdigit() else 0
        r = re.search(r"R\$ ([\d.]+,\d\d)", x[2])
        out += [g, _num(r[1]) if r and g else 0.0]
    return out


def carregar_ganhadores(caminho):
    """{concurso: (g6,r6,g5,r5,g4,r4)}; vazio se o arquivo não existir. Valida duplicatas e negativos."""
    if not os.path.exists(caminho): return {}
    out = {}
    with open(caminho, newline="", encoding="utf-8") as f:
        for l in csv.DictReader(f):
            c = int(l["concurso"]); v = tuple(float(l[k]) for k in CAMPOS_G[1:])
            if c in out: raise DadosInvalidos(f"ganhadores: concurso {c} repetido")
            if min(v) < 0: raise DadosInvalidos(f"ganhadores: valor negativo no concurso {c}")
            out[c] = v
    return out


def salvar_ganhadores(caminho, reg):
    os.makedirs(os.path.dirname(os.path.abspath(caminho)), exist_ok=True)
    tmp = caminho + ".tmp"
    with open(tmp, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f); w.writerow(CAMPOS_G)
        for c in sorted(reg):
            v = reg[c]; w.writerow([c, *(int(x) if i % 2 == 0 else f"{x:.2f}" for i, x in enumerate(v))])
    os.replace(tmp, caminho)


def baixar_ganhadores(hist, caminho, ultimos=1000, paralelos=4, log=print):
    """Baixa só o que falta (últimos N concursos), salvando a cada 100. Repetir não baixa de novo."""
    from concurrent.futures import ThreadPoolExecutor
    reg = carregar_ganhadores(caminho)
    alvo = [i for i in range(max(0, len(hist) - ultimos), len(hist))
            if int(hist.concursos[i]) not in reg and not np.isnat(hist.datas[i])]

    def um(i):
        c = int(hist.concursos[i]); d = hist.datas[i].astype(object)
        url = SITE_G.format(c=c, d=d.day, m=_MES[d.month - 1], a=d.year, s=_SEM[d.weekday()])
        for k in range(3):
            try:
                req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
                with urllib.request.urlopen(req, timeout=30) as r:
                    txt = r.read().decode("utf-8", "ignore")
                time.sleep(0.2)
                return c, ler_pagina_ganhadores(txt, c, hist.dezenas[i]), None
            except Exception as e:
                erro = f"{type(e).__name__}: {e}"
                if isinstance(e, DadosInvalidos) or getattr(e, "code", 0) == 404: break
                time.sleep(2 ** k)
        return c, None, erro
    falhas = []
    with ThreadPoolExecutor(paralelos) as ex:
        for n, (c, v, erro) in enumerate(ex.map(um, alvo), 1):
            if v is None: falhas.append((c, erro))
            else: reg[c] = tuple(v)
            if n % 100 == 0: salvar_ganhadores(caminho, reg); log(f"  {n}/{len(alvo)} ({len(falhas)} falhas)")
    salvar_ganhadores(caminho, reg)
    return len(alvo) - len(falhas), falhas
