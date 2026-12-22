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
        existentes = {int(c): (int(c), str(d), [int(x) for x in ns]) for c, d, ns in zip(h.concursos, h.datas, h.dezenas)}
    ultimo = _get(API)["numero"]
    novos = 0
    for n in range(1, ultimo + 1):
        if n in existentes: continue
        j = _get(f"{API}{n}")
        d = dt.datetime.strptime(j["dataApuracao"], "%d/%m/%Y").date().isoformat()
        existentes[n] = (n, d, [int(x) for x in j["listaDezenas"]])
        novos += 1
        if novos % 200 == 0:
            salvar(caminho, existentes.values()); log(f"  {n}/{ultimo} concursos")
        time.sleep(pausa)
    salvar(caminho, existentes.values())
    return ultimo, novos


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
    regs = []
    for r in linhas[i + 1:]:
        if not r or r[ic] in (None, ""): continue
        d = r[idt]
        if isinstance(d, (dt.datetime, dt.date)):
            d = d.date() if isinstance(d, dt.datetime) else d
        else:
            s = str(d).strip()
            d = dt.datetime.strptime(s, "%d/%m/%Y").date() if "/" in s else dt.date.fromisoformat(s[:10])
        regs.append((int(float(r[ic])), d.isoformat(), [int(float(r[j])) for j in ib]))
    salvar(destino, regs)
    return carregar(destino)  # valida; levanta DadosInvalidos se algo estiver errado
