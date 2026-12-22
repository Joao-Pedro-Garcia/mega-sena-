"""Leitura, validação, download e cache dos resultados históricos."""
import csv, datetime as dt, hashlib, json, os, time, urllib.request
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


def _get(url, tentativas=4):
    for k in range(tentativas):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0", "Accept": "application/json"})
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.load(r)
        except Exception:
            if k == tentativas - 1: raise
            time.sleep(2 ** k)


def baixar(caminho, pausa=0.15, log=print):
    """Baixa da API oficial da Caixa só os concursos que faltam no CSV."""
    existentes = {}
    if os.path.exists(caminho):
        h = carregar(caminho)
        existentes = {int(c): (int(c), "" if np.isnat(d) else str(d), [int(x) for x in ns]) for c, d, ns in zip(h.concursos, h.datas, h.dezenas)}
    ultimo = _get(API)["numero"]
    novos = 0
    cg = caminho_ganhadores(caminho); ganh = carregar_ganhadores(cg)
    for n in range(1, ultimo + 1):
        if n in existentes: continue
        j = _get(f"{API}{n}")
        d = dt.datetime.strptime(j["dataApuracao"], "%d/%m/%Y").date().isoformat()
        existentes[n] = (n, d, [int(x) for x in j["listaDezenas"]])
        fx = {int(x["faixa"]): x for x in j.get("listaRateioPremio") or []}
        if {1, 2, 3} <= fx.keys():
            ganh[n] = tuple(float(fx[k][c] or 0) for k in (1, 2, 3) for c in ("numeroDeGanhadores", "valorPremio"))
        novos += 1
        if novos % 200 == 0:
            salvar(caminho, existentes.values()); salvar_ganhadores(cg, ganh); log(f"  {n}/{ultimo} concursos")
        time.sleep(pausa)
    salvar(caminho, existentes.values())
    if ganh: salvar_ganhadores(cg, ganh)
    return ultimo, novos


ABERTO = "https://valorfinal.com.br/dados/loterias/megasena.csv"  # dataset aberto (CC BY 4.0), para quando a Caixa recusar


def atualizar(caminho, ultimos=1000, log=print):
    """Atualiza pelo dataset aberto. Recusa a atualização se algum concurso já salvo mudar."""
    req = urllib.request.Request(ABERTO, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=60) as r: txt = r.read().decode("utf-8")
    regs = [(int(l["concurso"]), l["data"], [int(x) for x in l["dezenas"].split()]) for l in csv.DictReader(txt.splitlines(), delimiter=";")]
    novos = {c: sorted(ns) for c, _, ns in regs}; antes = 0
    if os.path.exists(caminho):
        h = carregar(caminho); antes = len(h)
        dif = [int(c) for c, ns in zip(h.concursos, h.dezenas.tolist()) if novos.get(int(c)) != ns]
        if dif: raise DadosInvalidos(f"a fonte diverge do histórico local nos concursos {dif[:5]}: nada foi alterado")
    tmp = caminho + ".novo"; salvar(tmp, regs)
    try: h = carregar(tmp)
    except DadosInvalidos: os.remove(tmp); raise
    os.replace(tmp, caminho)
    n, falhas = baixar_ganhadores(h, caminho_ganhadores(caminho), ultimos, log=log)
    return h, len(h) - antes, n, falhas


def caminho_ganhadores(caminho):
    return os.path.join(os.path.dirname(os.path.abspath(caminho)), "ganhadores.csv")


def _norm(s):
    import unicodedata
    s = unicodedata.normalize("NFKD", str(s or "")).encode("ascii", "ignore").decode().lower()
    return "".join(ch for ch in s if ch.isalnum())


def importar_planilha(origem, destino):
    """Converte a planilha oficial da Caixa (.xlsx) ou um CSV com cabeçalho parecido
    (Concurso, Data do Sorteio, Bola1..Bola6) para o CSV padrão, e valida."""
    linhas = []
    if str(origem).lower().endswith((".xlsx", ".xlsm")):
        import openpyxl
        ws = openpyxl.load_workbook(origem, read_only=True, data_only=True).worksheets[0]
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
    salvar(destino, regs)
    if ganh: salvar_ganhadores(caminho_ganhadores(destino), {**carregar_ganhadores(caminho_ganhadores(destino)), **ganh})
    return carregar(destino)  # valida; levanta DadosInvalidos se algo estiver errado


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
