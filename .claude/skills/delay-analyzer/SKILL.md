---
name: delay-analyzer
description: "Atraso de cada dezena da Mega-Sena (sorteios desde a última aparição, atraso máximo e médio). Use quando perguntarem números atrasados, há quanto tempo um número não sai ou recorde de atraso."
---

# Delay Analyzer (MEGA SENA QUANT PRO)

Calcula, para as 60 dezenas: atraso atual, maior atraso histórico e atraso médio. Compara com a média teórica (9 sorteios) sob independência.

A chance de um atraso de pelo menos `a` sorteios é 0,9^a, e o motor mostra esse valor. Deixe claro o erro comum (falácia do apostador): uma dezena atrasada não fica "devendo". A chance de ela sair no próximo sorteio continua 10%. O backtest (`backtesting-engine`) mostra a estratégia "mais atrasadas" contra o acaso.

**Entrada:** a base única e validada `dados/megasena.csv`.
**Saída:** atraso atual, máximo, média, mediana e desvio por dezena; ajuste dos intervalos à geométrica.

## Como rodar
```bash
M=$(ls -d .claude/skills/mega-sena ~/.claude/skills/mega-sena 2>/dev/null | head -1)
python3 "$M/scripts/msq.py" atraso
```

## Regras que valem sempre
- Rode o motor em Python; não calcule à mão nem cole tabelas grandes na conversa. A saída padrão já é um resumo curto. Use `--json` só quando precisar do detalhe, e leia só a parte necessária.
- Os resultados ficam em cache (`.msq_cache/`), separados por versão do histórico e do código. Rodar de novo não recalcula nada.
- Os dados ficam em `dados/megasena.csv` (concurso,data,d1..d6), a partir da pasta do projeto. Outro arquivo: `--dados caminho.csv` ou a variável `MSQ_DADOS`. Se não existir, rode `msq.py sincronizar` (Caixa primeiro). Nunca invente resultados.
- Os sorteios são independentes e uniformes: toda combinação tem chance 1 em 50.063.860. Não diga que um número "está quente", "vai sair" ou que um método aumenta a chance. Apresente os números como descrição do passado e repita o aviso que o motor imprime.
- Se o comando acusar dados inválidos, pare e use `data-validator`.

Visão geral e ordem das skills: `/mega-sena`.
