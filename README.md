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

## Seleção de seis jogos e Quadra Maximizer
```bash
python3 .claude/skills/mega-sena/scripts/selecao_final.py      # 6 jogos (cerca de 1 min)
python3 .claude/skills/mega-sena/scripts/maximizar_quadra.py   # conjuntos de 6 a 30 jogos com chance máxima de quadra
```
Método, provas e limites: `docs/SELECAO_E_QUADRA.md`. Precisam do Numba.

## Atualizar o histórico
`./rodar.sh` já sincroniza sozinho se a última vez passou de 20 horas. A ordem é: planilha oficial da Caixa, API da Caixa e, só se ela recusar, um dataset aberto.

- **A Caixa recusa acessos da nuvem (403).** Rode no seu computador, ou baixe "Mega-Sena.xlsx" em loterias.caixa.gov.br (Resultados > Mega-Sena) e use `./rodar.sh Mega-Sena.xlsx`.
- **Ver a situação:** `python3 .claude/skills/mega-sena/scripts/msq.py status`. Mostra quantos concursos já foram conferidos com a Caixa.
- **Registros:** `dados/sincronizacao.json` (versão, data, hash, ausentes, divergências) e `dados/sincronizacoes.jsonl` (todas as tentativas, inclusive as que falharam).
- **Proteção:** divergência com a fonte não altera nada. Para corrigir pelo valor da Caixa, use `sincronizar --aceitar-oficial`; a versão anterior é guardada.
- **Conferência com a Caixa:** os 3.099 concursos conferem com a planilha oficial (`docs/AUDITORIA_CAIXA.md`).
- **Fonte dos sorteios:** ValorFinal (https://valorfinal.com.br/dados/loteria-megasena, CC BY 4.0), conferida com outras duas fontes.
- **Fonte dos ganhadores e prêmios** (`dados/ganhadores.csv`, concursos 2100 em diante): resultadosdeloteria.com.br. Os valores da quadra foram conferidos com resultadomega.com.br em 45 concursos, sem divergências.
- Os dados ficam em `dados/megasena.csv` (colunas concurso,data,d1..d6; a data pode ficar vazia). O validador bloqueia duplicatas, dezenas fora de 1..60 e dezenas repetidas. O cache em `.msq_cache/` é refeito sozinho quando os dados mudam.

## Testes
```bash
python3 .claude/skills/mega-sena/scripts/msq.py testar
```

## Aviso
Os sorteios são independentes: cada combinação tem 1 chance em 50.063.860. O ranking escolhe jogos com que menos gente aposta, o que pode reduzir a divisão do prêmio. Ele **não** aumenta a chance de acertar.
