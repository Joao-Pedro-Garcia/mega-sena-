# MEGA SENA QUANT PRO

Análise estatística da Mega-Sena em Python (NumPy). Tem 12 skills em `.claude/skills/` e um motor único em `.claude/skills/mega-sena/msq/`.

## Rodar
```bash
./rodar.sh                    # testa, analisa, avalia todas as combinações, audita e mostra 5 jogos
./rodar.sh atualizar          # atualiza o histórico antes
./rodar.sh Mega-Sena.xlsx     # importa a planilha oficial da Caixa antes
```
As 50.063.860 combinações são avaliadas sem amostragem, em lotes com checkpoint. Se cair, rode de novo e ele retoma. Requer Python 3, NumPy 2 e SciPy; Numba é opcional (acelera). A primeira execução leva cerca de 2 minutos, quase tudo em testes e calibração do backtest; as seguintes usam o cache.

- **Critérios:** `docs/CRITERIOS.md`, definidos antes dos testes finais.
- **Resultados:** `resultados/` traz os jogos, a auditoria, o benchmark, o backtest, o portão de qualidade e o manifesto `execucoes.jsonl`.

## Atualizar o histórico
- **Dataset aberto:** `./rodar.sh atualizar`. Recusa a atualização se algum concurso já salvo mudar.
- **API da Caixa:** `python3 .claude/skills/mega-sena/scripts/msq.py baixar`. Costuma recusar acessos vindos da nuvem.
- **Planilha da Caixa:** baixe "Mega-Sena.xlsx" em loterias.caixa.gov.br (Resultados > Mega-Sena) e rode `./rodar.sh Mega-Sena.xlsx`.
- **Fonte dos sorteios:** ValorFinal (https://valorfinal.com.br/dados/loteria-megasena, CC BY 4.0), conferida com outras duas fontes.
- **Fonte dos ganhadores e prêmios** (`dados/ganhadores.csv`, concursos 2100 em diante): resultadosdeloteria.com.br. Os valores da quadra foram conferidos com resultadomega.com.br em 45 concursos, sem divergências.
- Os dados ficam em `dados/megasena.csv` (colunas concurso,data,d1..d6; a data pode ficar vazia). O validador bloqueia duplicatas, dezenas fora de 1..60 e dezenas repetidas. O cache em `.msq_cache/` é refeito sozinho quando os dados mudam.

## Testes
```bash
python3 .claude/skills/mega-sena/scripts/msq.py testar
```

## Aviso
Os sorteios são independentes: cada combinação tem 1 chance em 50.063.860. O ranking escolhe jogos com que menos gente aposta, o que pode reduzir a divisão do prêmio. Ele **não** aumenta a chance de acertar.
