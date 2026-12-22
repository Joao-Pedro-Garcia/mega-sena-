"""Cache em disco por hash dos dados E do código: cada cálculo roda uma vez por versão do histórico e do motor."""
import functools, hashlib, json, os, pickle

DIR = os.environ.get("MSQ_CACHE", os.path.join(os.getcwd(), ".msq_cache"))


ANALISE = ("core.py", "cache.py", "analysis.py", "simulate.py")  # módulos de que os resultados em cache dependem


@functools.lru_cache(maxsize=4)
def versao_codigo(modulos=None):
    """Hash do motor (sem isso, uma correção no código continuaria devolvendo o resultado antigo)."""
    h, d = hashlib.sha256(), os.path.dirname(os.path.abspath(__file__))
    for n in sorted(x for x in os.listdir(d) if x.endswith(".py") and (not modulos or x in modulos)):
        with open(os.path.join(d, n), "rb") as f: h.update(n.encode() + b"\0" + f.read())
    cli = os.path.join(os.path.dirname(d), "scripts", "msq.py")
    if not modulos and os.path.exists(cli):
        with open(cli, "rb") as f: h.update(f.read())
    return h.hexdigest()[:16]


def em_cache(nome):
    def deco(fn):
        @functools.wraps(fn)
        def wrap(hist, *a, **kw):
            if os.environ.get("MSQ_SEM_CACHE"):
                return fn(hist, *a, **kw)
            chave = hashlib.sha256(json.dumps([nome, versao_codigo(ANALISE), hist.fonte_hash, a, sorted(kw.items())], default=str).encode()).hexdigest()[:20]
            p = os.path.join(DIR, f"{nome}-{chave}.pkl")
            if os.path.exists(p):
                with open(p, "rb") as f:
                    return pickle.load(f)
            r = fn(hist, *a, **kw)
            os.makedirs(DIR, exist_ok=True)
            with open(p + ".tmp", "wb") as f:
                pickle.dump(r, f)
            os.replace(p + ".tmp", p)
            return r
        return wrap
    return deco
