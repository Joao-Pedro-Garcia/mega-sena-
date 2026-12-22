import csv, datetime as dt, os, sys
import numpy as np, pytest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def escrever_csv(caminho, n=300, semente=0, mexer=None):
    """CSV SINTÉTICO (só para teste): n sorteios uniformes, um por semana desde 2000."""
    rng = np.random.default_rng(semente)
    linhas = []
    for i in range(n):
        d = sorted(int(x) for x in rng.choice(np.arange(1, 61), 6, replace=False))
        linhas.append([i + 1, (dt.date(2000, 1, 1) + dt.timedelta(days=7 * i)).isoformat(), *d])
    if mexer: mexer(linhas)
    with open(caminho, "w", newline="") as f:
        w = csv.writer(f); w.writerow(["concurso", "data", "d1", "d2", "d3", "d4", "d5", "d6"]); w.writerows(linhas)
    return caminho


@pytest.fixture(autouse=True)
def cache_isolado(tmp_path, monkeypatch):
    import msq.cache
    monkeypatch.setattr(msq.cache, "DIR", str(tmp_path / "cache"))


@pytest.fixture
def hist(tmp_path):
    from msq import data
    return data.carregar(escrever_csv(tmp_path / "s.csv"))
