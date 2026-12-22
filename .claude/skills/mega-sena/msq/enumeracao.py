"""Enumeração exaustiva das C(60,6) = 50.063.860 combinações, em lotes, com checkpoint e retomada.

Prova de cobertura: em ordem colex, a máscara de 60 bits de cada jogo é estritamente crescente. O núcleo confere, jogo a
jogo, que a máscara tem 6 bits e é maior que a anterior; a junção dos lotes confere as emendas. Máscaras crescentes não se
repetem; C(60,6) máscaras distintas de 6 bits em 60 posições são, portanto, o universo inteiro.

A nota é inteira (milionésimos de log-popularidade): a soma é exata e não depende da ordem nem do número de threads.
"""
import hashlib, json, os, shutil, time
from concurrent.futures import ThreadPoolExecutor, as_completed
from math import comb
import numpy as np
from .core import BINOM, TOTAL, unrank

try:
    import numba
    TEM_NUMBA = True
except ImportError:  # sem Numba o motor usa NumPy (mesmo resultado, mais lento)
    TEM_NUMBA = False

SEMENTE_DESEMPATE = 2026
MAX_COMUNS = 2
HISTS = {"soma": 346, "amplitude": 60, "pares": 7, "baixos": 7, "decadas": 7, "consecutivos": 6, "maior": 61}
_M64 = (1 << 64) - 1


class FalhaEnumeracao(RuntimeError):
    pass


def matriz_pares(modelo):
    """Matriz 60x60 dos termos de par do modelo (consecutivos, mesma coluna, mesma linha)."""
    i, j = np.indices((60, 60))
    P = (modelo["consecutivo"] * (abs(i - j) == 1) + modelo["mesma_coluna"] * ((i % 10 == j % 10) & (i != j))
         + modelo["mesma_linha"] * ((i // 10 == j // 10) & (i != j)))
    return P.astype(np.int64)


def pontuar(c, modelo):
    """Nota inteira de cada jogo de c (n,6), dezenas 1..60."""
    c = np.asarray(c, dtype=np.int64).reshape(-1, 6) - 1
    w, P = np.asarray(modelo["dezenas"], dtype=np.int64), matriz_pares(modelo)
    s = w[c].sum(1)
    for a in range(6):
        for b in range(a + 1, 6):
            s = s + P[c[:, a], c[:, b]]
    return s


def mascara(c):
    c = np.asarray(c, dtype=np.uint64).reshape(-1, 6) - np.uint64(1)
    return np.bitwise_or.reduce(np.left_shift(np.uint64(1), c), axis=1)


def mistura(m, semente=SEMENTE_DESEMPATE):
    """splitmix64(máscara XOR semente), vetorizado: desempate determinístico sem viés para números baixos ou altos."""
    z = np.asarray(m, dtype=np.uint64) ^ np.uint64(semente)
    with np.errstate(over="ignore"):
        z = z + np.uint64(0x9E3779B97F4A7C15)
        z = (z ^ (z >> np.uint64(30))) * np.uint64(0xBF58476D1CE4E5B9)
        z = (z ^ (z >> np.uint64(27))) * np.uint64(0x94D049BB133111EB)
    return z ^ (z >> np.uint64(31))


def _nucleo(ini, n, b, w, P, escolhidas, max_comuns, semente, hists, saida, usaida):
    """Percorre n jogos a partir do jogo b (0-based, colex rank ini). Só inteiros; libera o GIL."""
    um = np.uint64(1)
    ant = np.uint64(0)
    soma_nota = 0; soma_hash = np.uint64(0); xor_hash = np.uint64(0); ligada = np.uint64(0)
    invalidos = 0; fora_ordem = 0
    tem = False; mn = 0; mh = np.uint64(0); mm = np.uint64(0); empates = 0; elegiveis = 0; mx = 0
    for k in range(n):
        m = np.uint64(0)
        for i in range(6):
            m |= um << np.uint64(b[i])
        x = m; bits = 0
        while x != np.uint64(0):
            x &= x - um; bits += 1
        if bits != 6 or b[0] < 0 or b[5] > 59: invalidos += 1
        if k == 0: usaida[2] = m
        elif m <= ant: fora_ordem += 1
        ant = m
        s = 0; soma = 6; par = 0; bx = 0; dec = 0; cons = 0
        for i in range(6):
            v = b[i]
            s += w[v]; soma += v
            par += v & 1          # v é 0-based: ímpar aqui = dezena par
            if v < 30: bx += 1
            if i == 0 or v // 10 != b[i - 1] // 10: dec += 1
            if i > 0 and v - b[i - 1] == 1: cons += 1
            for j in range(i):
                s += P[b[j], v]
        z = (m ^ semente) + np.uint64(0x9E3779B97F4A7C15)
        z = (z ^ (z >> np.uint64(30))) * np.uint64(0xBF58476D1CE4E5B9)
        z = (z ^ (z >> np.uint64(27))) * np.uint64(0x94D049BB133111EB)
        z = z ^ (z >> np.uint64(31))
        soma_nota += s; soma_hash += z; xor_hash ^= z
        ligada += z * np.uint64(s)  # amarra cada nota ao seu jogo: trocar notas entre jogos muda este valor
        if k == 0 or s > mx: mx = s
        hists[0, soma] += 1; hists[1, b[5] - b[0]] += 1; hists[2, par] += 1; hists[3, bx] += 1
        hists[4, dec] += 1; hists[5, cons] += 1; hists[6, b[5] + 1] += 1
        ok = True
        for q in range(escolhidas.shape[0]):
            x = m & escolhidas[q]; bits = 0
            while x != np.uint64(0):
                x &= x - um; bits += 1
            if bits > max_comuns:
                ok = False; break
        if ok:
            elegiveis += 1
            if not tem or s < mn:
                tem = True; mn = s; mh = z; mm = m; empates = 1
            elif s == mn:
                empates += 1
                if z < mh: mh = z; mm = m
        # próximo jogo em ordem colex
        i = 0
        while i < 5 and b[i] + 1 >= b[i + 1]: i += 1
        b[i] += 1
        for j in range(i): b[j] = j
    saida[0] = soma_nota; saida[1] = invalidos; saida[2] = fora_ordem; saida[3] = mn if tem else 0
    saida[4] = 1 if tem else 0; saida[5] = empates; saida[6] = elegiveis; saida[7] = mx
    usaida[0] = soma_hash; usaida[1] = xor_hash; usaida[3] = ant; usaida[4] = mm; usaida[5] = mh; usaida[6] = ligada


if TEM_NUMBA:
    _nucleo_jit = numba.njit(nogil=True, cache=True)(_nucleo)


def _lote_numba(ini, n, w, P, esc, max_comuns, semente):
    b = (unrank([ini])[0] - 1).astype(np.int64)
    hs = np.zeros((7, 346), dtype=np.int64); s = np.zeros(8, dtype=np.int64); u = np.zeros(7, dtype=np.uint64)
    _nucleo_jit(ini, n, b, w, P, esc, max_comuns, np.uint64(semente), hs, s, u)
    return hs, [int(x) for x in s], [int(x) for x in u]


def _lote_numpy(ini, n, w, P, esc, max_comuns, semente, bloco=250_000):
    """Mesmo cálculo do núcleo, vetorizado em NumPy (sem Numba)."""
    hs = np.zeros((7, 346), dtype=np.int64)
    s = [0, 0, 0, 0, 0, 0, 0, None]; u = [0, 0, 0, 0, 0, 0, 0]; melhor = None
    for a in range(ini, ini + n, bloco):
        c = unrank(np.arange(a, min(a + bloco, ini + n))).astype(np.int64) - 1
        m = np.bitwise_or.reduce(np.left_shift(np.uint64(1), c.astype(np.uint64)), axis=1)
        nota = w[c].sum(1)
        for i in range(6):
            for j in range(i): nota = nota + P[c[:, j], c[:, i]]
        z = mistura(m, semente)
        s[0] += int(nota.sum()); s[1] += int(((np.bitwise_count(m) != 6) | (c[:, 0] < 0) | (c[:, 5] > 59)).sum())
        s[2] += int((m[1:] <= m[:-1]).sum()) + (1 if a > ini and int(m[0]) <= u[3] else 0)
        s[7] = int(nota.max()) if s[7] is None else max(s[7], int(nota.max()))
        with np.errstate(over="ignore"): 
            u[0] = (u[0] + int(np.add.reduce(z))) & _M64
            u[6] = (u[6] + int(np.add.reduce(z * nota.astype(np.uint64)))) & _M64
        u[1] ^= int(np.bitwise_xor.reduce(z))
        if a == ini: u[2] = int(m[0])
        u[3] = int(m[-1])
        for k, v in enumerate((c.sum(1) + 6, c[:, 5] - c[:, 0], (c & 1).sum(1), (c < 30).sum(1),
                               (np.diff(c // 10, axis=1) != 0).sum(1) + 1, (np.diff(c, axis=1) == 1).sum(1), c[:, 5] + 1)):
            hs[k] += np.bincount(v, minlength=346)
        ok = np.ones(len(m), dtype=bool)
        for q in esc: ok &= np.bitwise_count(m & q) <= max_comuns
        s[6] += int(ok.sum())
        if ok.any():
            no, zo, mo = nota[ok], z[ok], m[ok]
            mn = int(no.min()); e = no == mn; j = int(np.argmin(zo[e])); cand = (mn, int(zo[e][j]), int(mo[e][j]))
            q = int(e.sum())
            if melhor is None or cand[0] < melhor[0]: s[5] = q; melhor = cand
            elif cand[0] == melhor[0]: s[5] += q; melhor = min(melhor, cand)
    if melhor: s[3], u[5], u[4] = melhor; s[4] = 1
    return hs, s, u


def _somar_verif(d):
    return hashlib.sha256(json.dumps(d, sort_keys=True).encode()).hexdigest()[:16]


def processar_lote(ini, fim, modelo, escolhidas=(), max_comuns=MAX_COMUNS, semente=SEMENTE_DESEMPATE, motor=None):
    """Processa os índices [ini, fim) e devolve um registro serializável com a própria soma de verificação."""
    motor = motor or ("numba" if TEM_NUMBA else "numpy")
    w, P = np.asarray(modelo["dezenas"], dtype=np.int64), matriz_pares(modelo)
    esc = np.array(list(escolhidas), dtype=np.uint64)
    fn = _lote_numba if motor == "numba" else _lote_numpy
    hs, s, u = fn(ini, fim - ini, w, P, esc, max_comuns, semente)
    r = {"ini": ini, "fim": fim, "contados": int(hs[0].sum()), "soma_nota": s[0], "invalidos": s[1], "fora_ordem": s[2],
         "melhor": [s[3], u[5], u[4]] if s[4] else None, "empates": s[5], "elegiveis": s[6], "maior_nota": s[7],
         "soma_hash": u[0], "xor_hash": u[1], "soma_ligada": u[6], "primeira": u[2], "ultima": u[3],
         "hist": {k: hs[i, :t].tolist() for i, (k, t) in enumerate(HISTS.items())}}
    r["verif"] = _somar_verif(r)
    return r


def _ler_checkpoint(caminho, esperados):
    """Lê só registros íntegros e com limites esperados; linha cortada ou alterada é ignorada (o lote será refeito)."""
    feitos, ruins = {}, 0
    if os.path.exists(caminho):
        with open(caminho, encoding="utf-8") as f:
            for linha in f:
                try:
                    r = json.loads(linha); v = r.pop("verif")
                    if v != _somar_verif(r) or r["fim"] != esperados.get(r["ini"]): raise ValueError
                    feitos[r["ini"]] = r
                except (ValueError, KeyError, TypeError, AttributeError):
                    ruins += 1
    return feitos, ruins


def juntar(lotes, total):
    """Soma os lotes e prova a cobertura. Levanta FalhaEnumeracao se houver lacuna, repetição ou jogo inválido."""
    lotes = sorted(lotes, key=lambda r: r["ini"])
    pos, ult = 0, -1
    for r in lotes:
        if r["ini"] != pos: raise FalhaEnumeracao(f"lacuna ou sobreposição no índice {pos} (lote começa em {r['ini']})")
        if r["contados"] != r["fim"] - r["ini"]: raise FalhaEnumeracao(f"lote {r['ini']}: contagem incorreta")
        if r["invalidos"] or r["fora_ordem"]: raise FalhaEnumeracao(f"lote {r['ini']}: jogo inválido ou repetido")
        if r["primeira"] <= ult: raise FalhaEnumeracao(f"emenda fora de ordem no índice {pos}")
        pos, ult = r["fim"], r["ultima"]
    if pos != total: raise FalhaEnumeracao(f"cobertura incompleta: {pos} de {total}")
    hist = {k: np.sum([r["hist"][k] for r in lotes], axis=0).astype(int).tolist() for k in HISTS}
    ms = [r["melhor"] for r in lotes if r["melhor"]]
    melhor = min(map(tuple, ms)) if ms else None
    x = 0
    for r in lotes: x ^= r["xor_hash"]
    return {"avaliadas": sum(r["contados"] for r in lotes), "lotes": len(lotes), "soma_nota": sum(r["soma_nota"] for r in lotes),
            "soma_hash": sum(r["soma_hash"] for r in lotes) & _M64, "xor_hash": x, "hist": hist,
            "soma_ligada": sum(r["soma_ligada"] for r in lotes) & _M64,
            "maior_nota": max(r["maior_nota"] for r in lotes), "melhor": list(melhor) if melhor else None,
            "empates_no_melhor": sum(r["empates"] for r in lotes if r["melhor"] and melhor and r["melhor"][0] == melhor[0]),
            "elegiveis": sum(r["elegiveis"] for r in lotes)}


def _codigo():
    with open(__file__, "rb") as f: return hashlib.sha256(f.read()).hexdigest()


def enumerar(modelo, dir_ck, escolhidas=(), tam_lote=2_000_000, threads=1, total=TOTAL, max_comuns=MAX_COMUNS,
             semente=SEMENTE_DESEMPATE, motor=None, apos_lote=None, min_disco_mb=50):
    """Passa por todo o universo. Cada lote pronto é gravado em disco (fsync); repetir a chamada retoma do ponto salvo."""
    motor = motor or ("numba" if TEM_NUMBA else "numpy")
    os.makedirs(dir_ck, exist_ok=True)
    if shutil.disk_usage(dir_ck).free < min_disco_mb * 2**20: raise FalhaEnumeracao("disco quase cheio: execução não iniciada")
    cfg = {"modelo": {k: modelo[k] for k in ("dezenas", "consecutivo", "mesma_coluna", "mesma_linha")},
           "escolhidas": [int(x) for x in escolhidas], "tam_lote": tam_lote, "total": total, "max_comuns": max_comuns,
           "semente": semente, "codigo": _codigo()}
    chave = hashlib.sha256(json.dumps(cfg, sort_keys=True).encode()).hexdigest()[:20]
    ck = os.path.join(dir_ck, f"enum-{chave}.jsonl")
    limites = {i: min(i + tam_lote, total) for i in range(0, total, tam_lote)}
    feitos, ruins = _ler_checkpoint(ck, limites)
    retomados = len(feitos)
    t0 = time.time()
    if ruins:  # reescreve só o que está íntegro
        with open(ck + ".tmp", "w", encoding="utf-8") as f:
            for r in feitos.values(): f.write(json.dumps({**r, "verif": _somar_verif(r)}) + "\n")
        os.replace(ck + ".tmp", ck)

    def um(i):
        for tent in range(2):  # uma nova tentativa por lote
            try: return processar_lote(i, limites[i], modelo, escolhidas, max_comuns, semente, motor)
            except MemoryError:
                if tent: raise
    faltam = [i for i in limites if i not in feitos]
    if faltam:
        ex = ThreadPoolExecutor(threads)
        try:
            with open(ck, "a", encoding="utf-8") as f:
                for fut in as_completed([ex.submit(um, i) for i in faltam]):
                    r = fut.result()
                    f.write(json.dumps(r) + "\n"); f.flush(); os.fsync(f.fileno())
                    feitos[r["ini"]] = r
                    if apos_lote: apos_lote(len(feitos), len(limites))
        finally:
            ex.shutdown(wait=True, cancel_futures=True)
    out = juntar(feitos.values(), total)
    out.update(chave=chave, lotes_retomados=retomados, lotes_descartados=ruins, segundos=time.time() - t0, motor=motor)
    return out


def de_mascara(m):
    return [i + 1 for i in range(60) if int(m) >> i & 1]


def finalistas(modelo, dir_ck, k=5, log=None, **kw):
    """Escolha gulosa EXATA: k passagens pelo universo inteiro; em cada uma, a menor nota entre os jogos com no máximo
    `max_comuns` dezenas em comum com os já escolhidos. Devolve (finalistas, resumos das passagens)."""
    esc, saida, passes = [], [], []
    for i in range(k):
        r = enumerar(modelo, dir_ck, escolhidas=esc, **kw)
        if r["melhor"] is None: raise FalhaEnumeracao(f"não há {k} jogos compatíveis")
        nota, _, m = r["melhor"]
        esc.append(m); passes.append(r)
        saida.append({"dezenas": de_mascara(m), "nota": nota, "empates": r["empates_no_melhor"], "elegiveis": r["elegiveis"]})
        if log: log(f"passagem {i+1}/{k}: {r['avaliadas']:,} combinações em {r['segundos']:.1f}s ({r['lotes_retomados']} lotes retomados)".replace(",", "."))
    return saida, passes
