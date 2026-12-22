"""Benchmark curto do núcleo: tamanho do lote x threads, com pico de RAM; escolhe a configuração para este computador."""
import json, os, platform, resource, sys, tempfile, time
from . import enumeracao as E
from .core import TOTAL


def ram_livre_mb():
    try:
        with open("/proc/meminfo") as f:
            return next(int(l.split()[1]) for l in f if l.startswith("MemAvailable")) / 1024
    except (OSError, StopIteration):
        return None


def _pico_mb():
    r = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return r / (1024 if sys.platform != "darwin" else 2**20)


def _medir(modelo, tam, th, motor, alvo):
    with tempfile.TemporaryDirectory() as d:
        t = time.perf_counter()
        E.enumerar(modelo, d, tam_lote=tam, threads=th, total=alvo, motor=motor)
        return time.perf_counter() - t


def medir(modelo, motor=None, lotes=(250_000, 1_000_000, 2_000_000, 5_000_000), repeticoes=3):
    motor = motor or ("numba" if E.TEM_NUMBA else "numpy")
    nucleos = os.cpu_count() or 1
    maxt = max(1, nucleos - 1)  # deixa um núcleo livre para o computador continuar utilizável
    alvo = 20_358_520 if motor == "numba" else 1_947_792  # C(53,6) ou C(36,6): em ordem colex, é um universo completo menor
    E.processar_lote(0, 1000, modelo, motor=motor)     # compila fora da medição
    linhas = []
    for th in sorted({1, max(1, maxt // 2), maxt}):
        for tam in lotes:
            s = min(_medir(modelo, tam, th, motor, alvo) for _ in range(repeticoes))
            linhas.append({"threads": th, "lote": tam, "segundos": round(s, 4), "milhoes_por_s": round(alvo / s / 1e6, 2), "pico_ram_mb": round(_pico_mb())})
    topo = max(l["milhoes_por_s"] for l in linhas)
    # entre as que ficam a até 5% da melhor: menos threads e, depois, lote menor (perde menos trabalho se for interrompido)
    esc = min((l for l in linhas if l["milhoes_por_s"] >= 0.95 * topo), key=lambda l: (l["threads"], l["lote"]))
    seq = max(l["milhoes_por_s"] for l in linhas if l["threads"] == 1)
    return {"motor": motor, "nucleos": nucleos, "python": platform.python_version(), "ram_livre_mb": ram_livre_mb(), "medicoes": linhas,
            "ganho_paralelo": round(topo / seq, 2), "escolhida": {"threads": esc["threads"], "tam_lote": esc["lote"]},
            "estimativa_universo_s": round(TOTAL / esc["milhoes_por_s"] / 1e6, 1)}


def configuracao(modelo, dir_ck):
    """Reutiliza a medição se o computador, o motor e o código não mudaram."""
    ram = ram_livre_mb()
    if ram is not None and ram < 500: raise E.FalhaEnumeracao(f"pouca memória livre ({ram:.0f} MB): execução não iniciada")
    os.makedirs(dir_ck, exist_ok=True)
    p = os.path.join(dir_ck, "benchmark.json")
    chave = [os.cpu_count(), platform.processor() or platform.machine(), platform.python_version(), E.TEM_NUMBA, E._codigo()]
    if os.path.exists(p):
        with open(p, encoding="utf-8") as f: b = json.load(f)
        if b.get("chave") == chave: return b
    b = {**medir(modelo), "chave": chave}
    with open(p, "w", encoding="utf-8") as f: json.dump(b, f, indent=1)
    return b
