# MEGA SENA QUANT PRO

Análise estatística da Mega-Sena em Python (NumPy). Tem 12 skills em `.claude/skills/` e um motor único em `.claude/skills/mega-sena/msq/`.

## Rodar
```bash
./rodar.sh                    # usa dados/megasena.csv
./rodar.sh Mega-Sena.xlsx     # importa a planilha oficial da Caixa primeiro
N=10000000 ./rodar.sh         # 10 milhões de combinações candidatas
```
O comando valida os dados e roda estatística, entropia, padrões, backtest walk-forward e o ranking final com **5 jogos**.

## Atualizar o histórico
- **Download incremental:** `python3 .claude/skills/mega-sena/scripts/msq.py baixar` usa a API oficial da Caixa e baixa só os concursos que faltam. A Caixa costuma recusar acessos vindos de servidores em nuvem; nesse caso use a planilha.
- **Planilha:** baixe "Mega-Sena.xlsx" em loterias.caixa.gov.br (Resultados > Mega-Sena > download) e rode `./rodar.sh Mega-Sena.xlsx`.
- **Fonte atual:** dataset aberto do ValorFinal (https://valorfinal.com.br/dados/loteria-megasena, CC BY 4.0), concursos 1 a 3099 (até 15/12/2026), com datas. Os concursos 1 a 2797 foram conferidos com `guilhermeasn/loteria.json`. Os concursos 3051 a 3099, mais uma amostra dos anteriores, foram conferidos com resultadomega.com.br. Não houve divergências.
- Os dados ficam em `dados/megasena.csv` (colunas concurso,data,d1..d6; a data pode ficar vazia). O validador bloqueia duplicatas, dezenas fora de 1..60 e dezenas repetidas. O cache em `.msq_cache/` é refeito sozinho quando os dados mudam.

## Testes
```bash
python3 -m pytest -q .claude/skills/mega-sena/tests
```

## Aviso
Os sorteios são independentes e uniformes: cada combinação tem 1 chance em 50.063.860. O ranking evita jogos populares (que dividem prêmio) e escolhe jogos diversificados entre si. Ele **não** aumenta a chance de acertar.
