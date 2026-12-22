---
name: pattern-detector
description: "Procura padrões no histórico da Mega-Sena (autocorrelação da soma, repetições entre sorteios seguidos, alternância de paridade, consecutivas, uniformidade) e testa contra o acaso por Monte Carlo. Use quando perguntarem se existe padrão, tendência, ciclo ou viés nos sorteios."
---

# Pattern Detector (MEGA SENA QUANT PRO)

Calcula 5 estatísticas do histórico e compara cada uma com 4.000 históricos simulados do mesmo tamanho: autocorrelação da soma (lag 1), dezenas repetidas do sorteio anterior, runs de paridade da soma, consecutivas por sorteio e qui-quadrado das frequências. O p-valor é bilateral, `(b+1)/(m+1)`, e o ⚠️ só aparece se passar em Bonferroni (0,05/5).

`temporal` responde à pergunta que importa quando há desvio: ele **persiste**? Compara as duas metades e três épocas do histórico. Se as dezenas mais sorteadas de uma metade não continuam na outra, o desvio não serve para prever.

Se algo for significativo, primeiro desconfie dos dados (`data-validator`), depois veja `temporal` e o backtest. Qui-quadrado e entropia medem quase a mesma coisa: não conte os dois como provas separadas.

**Entrada:** a base única e validada `dados/megasena.csv`.
**Saída:** p-valores por teste, com Bonferroni, e estabilidade no tempo.

## Como rodar
```bash
M=$(ls -d .claude/skills/mega-sena ~/.claude/skills/mega-sena 2>/dev/null | head -1)
python3 "$M/scripts/msq.py" padroes
python3 "$M/scripts/msq.py" temporal
```

## Regras que valem sempre
- Rode o motor em Python; não calcule à mão nem cole tabelas grandes na conversa. A saída padrão já é um resumo curto. Use `--json` só quando precisar do detalhe, e leia só a parte necessária.
- Os resultados ficam em cache (`.msq_cache/`), separados por versão do histórico e do código. Rodar de novo não recalcula nada.
- Os dados ficam em `dados/megasena.csv` (concurso,data,d1..d6), a partir da pasta do projeto. Outro arquivo: `--dados caminho.csv` ou a variável `MSQ_DADOS`. Se não existir, rode `msq.py sincronizar` (Caixa primeiro). Nunca invente resultados.
- Os sorteios são independentes e uniformes: toda combinação tem chance 1 em 50.063.860. Não diga que um número "está quente", "vai sair" ou que um método aumenta a chance. Apresente os números como descrição do passado e repita o aviso que o motor imprime.
- Se o comando acusar dados inválidos, pare e use `data-validator`.

Visão geral e ordem das skills: `/mega-sena`.
