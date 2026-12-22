---
name: combination-optimizer
description: "Monta carteiras de jogos da Mega-Sena avaliando milhões de combinações: evita combinações populares, que dividem prêmio, e jogos sobrepostos. Use quando pedirem para gerar, escolher ou otimizar jogos, bolões ou desdobramentos."
---

# Combination Optimizer (MEGA SENA QUANT PRO)

Avalia `--n` combinações sorteadas uniformemente, em blocos de 500 mil, com numpy. Guarda só as melhores e monta uma carteira de `--k` jogos.

**Nota (menor é melhor):** popularidade estimada (muitas datas ≤31, sequências, progressão aritmética, desenho em linha ou coluna do volante, repetir um sorteio passado) + 0,5 × faixas atípicas (soma fora de 120–246, pares ou baixas fora de 2–4, menos de 4 décadas).
**Carteira:** escolha gulosa com no máximo 2 dezenas em comum entre jogos e o máximo de dezenas diferentes cobertas.

Explique ao usuário: isso não aumenta a chance de ganhar. Pode diminuir a chance de dividir o prêmio com muita gente, se ganhar, e evita jogos repetidos entre si. Rodar 1 milhão leva cerca de 1 s; não é preciso enumerar os 50 milhões.

## Como rodar
```bash
M=$(ls -d .claude/skills/mega-sena ~/.claude/skills/mega-sena 2>/dev/null | head -1)
python3 "$M/scripts/msq.py" otimizar [--n 1000000] [--k 10]
```

## Regras que valem sempre
- Rode o motor em Python; não calcule à mão nem cole tabelas grandes na conversa. A saída padrão já é um resumo curto. Use `--json` só quando precisar do detalhe, e leia só a parte necessária.
- Os resultados ficam em cache (`.msq_cache/`), separados por versão do histórico. Rodar de novo não recalcula nada.
- Os dados ficam em `dados/megasena.csv` (concurso,data,d1..d6), a partir da pasta do projeto. Outro arquivo: `--dados caminho.csv` ou a variável `MSQ_DADOS`. Se não existir, rode `msq.py baixar` (API oficial da Caixa). Nunca invente resultados.
- Os sorteios são independentes e uniformes: toda combinação tem chance 1 em 50.063.860. Não diga que um número "está quente", "vai sair" ou que um método aumenta a chance. Apresente os números como descrição do passado e repita o aviso que o motor imprime.
- Se o comando acusar dados inválidos, pare e use `data-validator`.

Visão geral e ordem das skills: `/mega-sena`.
