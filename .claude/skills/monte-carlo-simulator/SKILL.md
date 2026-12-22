---
name: monte-carlo-simulator
description: "Simula milhões de sorteios da Mega-Sena para estimar acertos de jogos e conferir as contas exatas. Use quando pedirem simulação, 'quantas vezes eu ganharia', teste de jogos ou validação de probabilidades."
---

# Monte Carlo Simulator (MEGA SENA QUANT PRO)

Gera sorteios uniformes de forma vetorizada (cerca de 1 milhão por segundo), conta os acertos de cada jogo e compara com o valor exato da hipergeométrica, com erro-padrão.

Use para mostrar ao usuário que qualquer jogo tem a mesma distribuição de acertos, e para validar o motor: o simulado deve ficar a poucos erros-padrão do exato. Sem `--jogos`, usa o último resultado como exemplo.

O mesmo gerador cria a distribuição "sob acaso" usada por `pattern-detector` e `entropy-analyzer`.

**Entrada:** a base única e validada `dados/megasena.csv`.
**Saída:** acertos simulados x exatos.

## Como rodar
```bash
M=$(ls -d .claude/skills/mega-sena ~/.claude/skills/mega-sena 2>/dev/null | head -1)
python3 "$M/scripts/msq.py" montecarlo --jogos "1 2 3 4 5 6; 7 13 22 35 41 59" [--n 1000000]
```

## Regras que valem sempre
- Rode o motor em Python; não calcule à mão nem cole tabelas grandes na conversa. A saída padrão já é um resumo curto. Use `--json` só quando precisar do detalhe, e leia só a parte necessária.
- Os resultados ficam em cache (`.msq_cache/`), separados por versão do histórico e do código. Rodar de novo não recalcula nada.
- Os dados ficam em `dados/megasena.csv` (concurso,data,d1..d6), a partir da pasta do projeto. Outro arquivo: `--dados caminho.csv` ou a variável `MSQ_DADOS`. Se não existir, rode `msq.py sincronizar` (Caixa primeiro). Nunca invente resultados.
- Os sorteios são independentes e uniformes: toda combinação tem chance 1 em 50.063.860. Não diga que um número "está quente", "vai sair" ou que um método aumenta a chance. Apresente os números como descrição do passado e repita o aviso que o motor imprime.
- Se o comando acusar dados inválidos, pare e use `data-validator`.

Visão geral e ordem das skills: `/mega-sena`.
