---
name: pair-triple-analyzer
description: "Pares e trincas de dezenas que mais saíram juntas na Mega-Sena, com o esperado e quantas trincas nunca saíram. Use quando perguntarem combinações que saem juntas, duplas, trincas ou coocorrência de números."
---

# Pair Triple Analyzer (MEGA SENA QUANT PRO)

Conta a coocorrência de pares, com matriz 60×60 calculada por multiplicação de matrizes, e de todas as 34.220 trincas. Cada trinca vira um índice, e a contagem é feita de uma vez, sem laços sobre combinações.

Mostra os pares e trincas mais frequentes, o esperado (par ≈ n/118; trinca ≈ n×20/34.220), o z do par mais frequente e quantas trincas nunca saíram.

O par e a trinca campeões são comparados com os campeões de 1.000 históricos simulados (p-valor), e não com um par qualquer. Com 1.770 pares, é normal alguns ficarem bem acima do esperado por acaso. Não trate isso como "afinidade" entre números.

**Entrada:** a base única e validada `dados/megasena.csv`.
**Saída:** pares e trincas, esperado, p-valores, pares significativos após correção (FDR) e estabilidade entre metades.

## Como rodar
```bash
M=$(ls -d .claude/skills/mega-sena ~/.claude/skills/mega-sena 2>/dev/null | head -1)
python3 "$M/scripts/msq.py" pares
```

## Regras que valem sempre
- Rode o motor em Python; não calcule à mão nem cole tabelas grandes na conversa. A saída padrão já é um resumo curto. Use `--json` só quando precisar do detalhe, e leia só a parte necessária.
- Os resultados ficam em cache (`.msq_cache/`), separados por versão do histórico e do código. Rodar de novo não recalcula nada.
- Os dados ficam em `dados/megasena.csv` (concurso,data,d1..d6), a partir da pasta do projeto. Outro arquivo: `--dados caminho.csv` ou a variável `MSQ_DADOS`. Se não existir, rode `msq.py sincronizar` (Caixa primeiro). Nunca invente resultados.
- Os sorteios são independentes e uniformes: toda combinação tem chance 1 em 50.063.860. Não diga que um número "está quente", "vai sair" ou que um método aumenta a chance. Apresente os números como descrição do passado e repita o aviso que o motor imprime.
- Se o comando acusar dados inválidos, pare e use `data-validator`.

Visão geral e ordem das skills: `/mega-sena`.
