"""Cache em disco por hash dos dados: cada cálculo roda uma vez por versão do histórico."""
import functools, hashlib, json, os, pickle

DIR = os.environ.get("MSQ_CACHE", os.path.join(os.getcwd(), ".msq_cache"))


def em_cache(nome):
    def deco(fn):
        @functools.wraps(fn)
        def wrap(hist, *a, **kw):
            if os.environ.get("MSQ_SEM_CACHE"):
                return fn(hist, *a, **kw)
            chave = hashlib.sha256(json.dumps([nome, hist.fonte_hash, a, sorted(kw.items())], default=str).encode()).hexdigest()[:20]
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
