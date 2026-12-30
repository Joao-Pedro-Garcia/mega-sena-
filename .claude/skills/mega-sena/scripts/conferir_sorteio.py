"""Confere os jogos registrados com o resultado de um concurso. Só aceita o resultado se duas fontes concordarem.
Uso, na pasta do projeto: python3 .claude/skills/mega-sena/scripts/conferir_sorteio.py 3100 [d1 d2 d3 d4 d5 d6]
Saída: 0 = conferido; 3 = ainda não saiu (ou só uma fonte tem); 4 = as fontes discordam."""
import html, json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from msq import data


def pela_caixa(n): return data.registro_caixa(data._get(f"{data.API}{n}"), n)[0][2]


def pelo_resultadomega(n):
    j = data._get("https://resultadomega.com.br/api/ultimo.json")
    if j["concurso"] == n: return sorted(j["dezenas"])
    return next((sorted(ns) for c, _, ns in data._get("https://resultadomega.com.br/api/concursos.json") if c == n), None)


def pelo_resultadosdeloteria(n):
    t = data._abrir("https://resultadosdeloteria.com.br/loterias/mega-sena/sorteios", aceita="text/html").decode("utf-8", "ignore")
    t = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style).*?</\1>", " ", t))))
    m = re.search(rf"\b{n} \d\d/\d\d/\d{{4}} ((?:\d\d ){{6}})", t)
    return sorted(map(int, m[1].split())) if m else None


def main(a):
    n, manual, fontes = int(a[0]), sorted(map(int, a[1:])), {}
    if manual: fontes["informado"] = manual
    else:
        for nome, fn in (("Caixa", pela_caixa), ("Resultado Mega", pelo_resultadomega), ("Resultados de Loteria", pelo_resultadosdeloteria)):
            try: r = fn(n)
            except (OSError, ValueError, KeyError, TypeError) as e: print(f"- {nome}: sem resposta ({e})"); continue
            print(f"- {nome}: {r or 'ainda não tem o concurso'}")
            if r: fontes[nome] = r
    if len({tuple(r) for r in fontes.values()}) > 1: print("AS FONTES DISCORDAM: nada foi conferido"); return 4
    if not manual and "Caixa" not in fontes and len(fontes) < 2: print(f"O concurso {n} ainda não saiu ou só uma fonte o tem."); return 3
    s = next(iter(fontes.values()))
    if len(s) != 6 or len(set(s)) != 6 or not (1 <= s[0] and s[-1] <= 60): print("resultado inválido:", s); return 4
    ler = lambda f, k="jogos": json.load(open(os.path.join("resultados", f), encoding="utf-8"))[k]
    listas = {"50 jogos antigos (07 08 09...)": ler("cinquenta_jogos.json"), "6 jogos menos apostados": [j["dezenas"] for j in ler("selecao_final.json")]}
    if os.path.exists("resultados/top6.json"): listas = {"TOP 6 (otimizado em conjunto)": [j["dezenas"] for j in ler("top6.json")], **listas}
    if os.path.exists("resultados/top6_acerto.json"): listas = {"6 JOGOS SÓ PARA ACERTAR (lista final)": ler("top6_acerto.json"), **listas}
    fora = {3, 7, 12, 15, 21, 22, 26, 31, 48, 55}  # a lista de 50 números era todos menos estes
    print(f"\nConcurso {n}: {' '.join(f'{x:02d}' for x in s)}")
    for nome, js in listas.items():
        ac = [(len(set(j) & set(s)), i, j) for i, j in enumerate(js, 1)]; c = [sum(x == k for x, _, _ in ac) for k in range(7)]
        print(f"\n{nome}: senas {c[6]}, quinas {c[5]}, quadras {c[4]}, ternos {c[3]} (terno não paga), 2 acertos {c[2]}, 1 acerto {c[1]}, nenhum {c[0]}")
        for x, i, j in sorted(ac, key=lambda t: (-t[0], t[1])):
            if x >= 3 or x == max(ac)[0]: print(f"  jogo {i}: {' '.join(f'{v:02d}' for v in j)} -> {x} acertos ({' '.join(f'{v:02d}' for v in j if v in s)})")
    if os.path.exists("resultados/cinquenta_acerto.json"):  # ranking completo, do que mais acertou ao que menos acertou
        rk = sorted(((len(set(j) & set(s)), i, j) for i, j in enumerate(ler("cinquenta_acerto.json"), 1)), key=lambda t: (-t[0], t[1])); c = [sum(x == k for x, _, _ in rk) for k in range(7)]
        L = [f"# Ranking dos 50 jogos no concurso {n}", "", f"Sorteados: **{' '.join(f'{x:02d}' for x in s)}** ({', '.join(fontes)})", "", f"Senas {c[6]}, quinas {c[5]}, quadras {c[4]}, ternos {c[3]}, 2 acertos {c[2]}, 1 acerto {c[1]}, nenhum {c[0]}", "",
             "| Posição | Jogo | Dezenas | Acertos | Números acertados |", "|---|---|---|---|---|"]
        L += [f"| {p}º | {i} | {' '.join(f'{v:02d}' for v in j)} | {x} | {' '.join(f'{v:02d}' for v in j if v in s) or '-'} |" for p, (x, i, j) in enumerate(rk, 1)]
        print("\n" + "\n".join(L))
        if not manual:
            with open(f"resultados/ranking_{n}.md", "w", encoding="utf-8") as f: f.write("\n".join(L) + "\n")
    print(f"\nlista de 50 números: {6 - len(fora & set(s))} dos 6 sorteados estavam nela")
    return 0


if __name__ == "__main__": sys.exit(main(sys.argv[1:]))
