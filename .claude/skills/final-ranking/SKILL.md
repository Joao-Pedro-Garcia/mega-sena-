---
name: final-ranking
description: "Ranking final do MEGA SENA QUANT PRO: avalia milhões de combinações e entrega os melhores jogos (menos populares, equilibrados, sem sobreposição), com o resumo das análises e as chances reais. Use em /final-ranking, quando pedirem os jogos finais, a recomendação ou o resultado completo."
---

# Final Ranking (MEGA SENA QUANT PRO)

Junta tudo, reaproveitando o cache das outras análises:
1. Valida os dados (para se houver erro).
2. Avalia `--n` combinações (padrão 2 milhões, cerca de 2 s) e exclui as que repetem sorteios passados.
3. Monta a carteira de `--k` jogos (`combination-optimizer`).
4. Anexa o resumo do histórico, a frequência e o atraso médio de cada jogo (só informativos), o resultado do `pattern-detector` e as chances reais.

Apresente a tabela que o motor imprime e, em seguida, em linguagem simples: o critério (menos popular, equilibrado e diversificado), as chances reais (sena 1 em 50.063.860 por jogo) e o aviso de que o ranking não aumenta a chance de acertar.

## Como rodar
```bash
M=$(ls -d .claude/skills/mega-sena ~/.claude/skills/mega-sena 2>/dev/null | head -1)
python3 "$M/scripts/msq.py" ranking [--k 10] [--n 2000000]
```

## Regras que valem sempre
- Rode o motor em Python; não calcule à mão nem cole tabelas grandes na conversa. A saída padrão já é um resumo curto. Use `--json` só quando precisar do detalhe, e leia só a parte necessária.
- Os resultados ficam em cache (`.msq_cache/`), separados por versão do histórico. Rodar de novo não recalcula nada.
- Os dados ficam em `dados/megasena.csv` (concurso,data,d1..d6), a partir da pasta do projeto. Outro arquivo: `--dados caminho.csv` ou a variável `MSQ_DADOS`. Se não existir, rode `msq.py baixar` (API oficial da Caixa). Nunca invente resultados.
- Os sorteios são independentes e uniformes: toda combinação tem chance 1 em 50.063.860. Não diga que um número "está quente", "vai sair" ou que um método aumenta a chance. Apresente os números como descrição do passado e repita o aviso que o motor imprime.
- Se o comando acusar dados inválidos, pare e use `data-validator`.

Visão geral e ordem das skills: `/mega-sena`.
