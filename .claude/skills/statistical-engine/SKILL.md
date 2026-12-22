---
name: statistical-engine
description: "Motor estatístico da Mega-Sena: probabilidade exata de cada faixa de acertos (hipergeométrica), valor esperado e teste de uniformidade. Use quando perguntarem chances de ganhar, probabilidade de quadra, quina ou sena, ou se o sorteio é justo."
---

# Statistical Engine (MEGA SENA QUANT PRO)

Junta as contas exatas que servem de base para todas as outras skills:
- P(k acertos) = C(6,k)·C(54,6−k)/C(60,6). Sena: 1 em 50.063.860; quina ≈ 1 em 154.518; quadra ≈ 1 em 2.332.
- Acertos esperados por jogo: 0,6, igual para qualquer combinação.
- Uniformidade: qui-quadrado das frequências e faixa dos z-scores.

O código está em `msq/core.py` (binômios, rank e unrank de combinações) e `msq/analysis.py`. Outras skills reutilizam esses resultados pelo cache, sem refazer as contas.

**Entrada:** a base única e validada `dados/megasena.csv`.
**Saída:** probabilidades exatas e teste de uniformidade.

## Como rodar
```bash
M=$(ls -d .claude/skills/mega-sena ~/.claude/skills/mega-sena 2>/dev/null | head -1)
python3 "$M/scripts/msq.py" estatistica
```

## Regras que valem sempre
- Rode o motor em Python; não calcule à mão nem cole tabelas grandes na conversa. A saída padrão já é um resumo curto. Use `--json` só quando precisar do detalhe, e leia só a parte necessária.
- Os resultados ficam em cache (`.msq_cache/`), separados por versão do histórico e do código. Rodar de novo não recalcula nada.
- Os dados ficam em `dados/megasena.csv` (concurso,data,d1..d6), a partir da pasta do projeto. Outro arquivo: `--dados caminho.csv` ou a variável `MSQ_DADOS`. Se não existir, rode `msq.py sincronizar` (Caixa primeiro). Nunca invente resultados.
- Os sorteios são independentes e uniformes: toda combinação tem chance 1 em 50.063.860. Não diga que um número "está quente", "vai sair" ou que um método aumenta a chance. Apresente os números como descrição do passado e repita o aviso que o motor imprime.
- Se o comando acusar dados inválidos, pare e use `data-validator`.

Visão geral e ordem das skills: `/mega-sena`.
