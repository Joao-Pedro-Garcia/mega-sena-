---
name: pattern-detector
description: "Procura padrões no histórico da Mega-Sena (autocorrelação da soma, repetições entre sorteios seguidos, alternância de paridade, consecutivas, uniformidade) e testa contra o acaso por Monte Carlo. Use quando perguntarem se existe padrão, tendência, ciclo ou viés nos sorteios."
---

# Pattern Detector (MEGA SENA QUANT PRO)

Calcula 5 estatísticas do histórico e compara cada uma com 1.000 históricos simulados do mesmo tamanho, com sorteios uniformes:
autocorrelação da soma (lag 1), dezenas repetidas do sorteio anterior, runs de paridade da soma, consecutivas por sorteio e qui-quadrado das frequências.

Mostra o p-valor bilateral e marca ⚠️ só se passar na correção de Bonferroni (0,05/5). Se nada for significativo, diga claramente: não há padrão explorável. Se algo for, primeiro desconfie dos dados (`data-validator`). Mesmo um desvio real e pequeno não vira vantagem prática.

## Como rodar
```bash
M=$(ls -d .claude/skills/mega-sena ~/.claude/skills/mega-sena 2>/dev/null | head -1)
python3 "$M/scripts/msq.py" padroes
```

## Regras que valem sempre
- Rode o motor em Python; não calcule à mão nem cole tabelas grandes na conversa. A saída padrão já é um resumo curto. Use `--json` só quando precisar do detalhe, e leia só a parte necessária.
- Os resultados ficam em cache (`.msq_cache/`), separados por versão do histórico. Rodar de novo não recalcula nada.
- Os dados ficam em `dados/megasena.csv` (concurso,data,d1..d6), a partir da pasta do projeto. Outro arquivo: `--dados caminho.csv` ou a variável `MSQ_DADOS`. Se não existir, rode `msq.py baixar` (API oficial da Caixa). Nunca invente resultados.
- Os sorteios são independentes e uniformes: toda combinação tem chance 1 em 50.063.860. Não diga que um número "está quente", "vai sair" ou que um método aumenta a chance. Apresente os números como descrição do passado e repita o aviso que o motor imprime.
- Se o comando acusar dados inválidos, pare e use `data-validator`.

Visão geral e ordem das skills: `/mega-sena`.
