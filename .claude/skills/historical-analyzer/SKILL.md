---
name: historical-analyzer
description: "Resume o histórico da Mega-Sena: período, último concurso, distribuição de soma, pares/ímpares, baixas/altas, consecutivas e sorteios por ano. Use quando pedirem visão geral, resumo, estatísticas descritivas ou 'o que já saiu' na Mega-Sena."
---

# Historical Analyzer (MEGA SENA QUANT PRO)

Faz a visão geral descritiva do histórico, calculada uma vez e guardada em cache.

Mostra: total de sorteios e período; último concurso e dezenas; soma (média, mínimo, máximo, faixa onde caem 80%); distribuição de pares e de baixas (1–30) por sorteio; % de sorteios com dezenas consecutivas; sorteios por ano; amplitude. Soma, amplitude, paridade, baixas, décadas e consecutivas são comparadas com a distribuição exata das 50.063.860 combinações (qui-quadrado).

Use estes números para explicar como os sorteios costumam ser, nunca para prever o próximo. Faixas "típicas" só refletem que existem mais combinações com soma média, e não que elas saiam mais.

**Entrada:** a base única e validada `dados/megasena.csv`.
**Saída:** resumo do histórico, forma x distribuição exata e avisos.

## Como rodar
```bash
M=$(ls -d .claude/skills/mega-sena ~/.claude/skills/mega-sena 2>/dev/null | head -1)
python3 "$M/scripts/msq.py" historico
```

## Regras que valem sempre
- Rode o motor em Python; não calcule à mão nem cole tabelas grandes na conversa. A saída padrão já é um resumo curto. Use `--json` só quando precisar do detalhe, e leia só a parte necessária.
- Os resultados ficam em cache (`.msq_cache/`), separados por versão do histórico e do código. Rodar de novo não recalcula nada.
- Os dados ficam em `dados/megasena.csv` (concurso,data,d1..d6), a partir da pasta do projeto. Outro arquivo: `--dados caminho.csv` ou a variável `MSQ_DADOS`. Se não existir, rode `msq.py sincronizar` (Caixa primeiro). Nunca invente resultados.
- Os sorteios são independentes e uniformes: toda combinação tem chance 1 em 50.063.860. Não diga que um número "está quente", "vai sair" ou que um método aumenta a chance. Apresente os números como descrição do passado e repita o aviso que o motor imprime.
- Se o comando acusar dados inválidos, pare e use `data-validator`.

Visão geral e ordem das skills: `/mega-sena`.
