---
name: frequency-intelligence
description: "Frequência de cada dezena na Mega-Sena (total ou numa janela recente), com z-score e teste qui-quadrado de uniformidade. Use quando perguntarem quais números mais ou menos saíram, números quentes/frios ou se a frequência é normal."
---

# Frequency Intelligence (MEGA SENA QUANT PRO)

Conta quantas vezes cada dezena saiu e compara com o esperado (n × 6/60).

- `z` mostra quantos desvios-padrão cada dezena está do esperado; |z| < 2 é variação normal.
- O qui-quadrado (59 graus de liberdade, com o fator exato 59/54, porque as seis dezenas do sorteio são distintas) testa se o conjunto é compatível com sorteio uniforme. Com p > 0,05 não há evidência de desvio.
- `--janela N` analisa só os últimos N sorteios. Janelas curtas oscilam mais por puro acaso.

Explique: "mais sorteada" descreve o passado. A chance de cada dezena no próximo sorteio continua 10%.

**Entrada:** a base única e validada `dados/megasena.csv`.
**Saída:** contagem, IC95% da taxa, z, qui-quadrado, frequência por época e acumulada (`--json` traz tudo).

## Como rodar
```bash
M=$(ls -d .claude/skills/mega-sena ~/.claude/skills/mega-sena 2>/dev/null | head -1)
python3 "$M/scripts/msq.py" frequencia [--janela 100]
```

## Regras que valem sempre
- Rode o motor em Python; não calcule à mão nem cole tabelas grandes na conversa. A saída padrão já é um resumo curto. Use `--json` só quando precisar do detalhe, e leia só a parte necessária.
- Os resultados ficam em cache (`.msq_cache/`), separados por versão do histórico e do código. Rodar de novo não recalcula nada.
- Os dados ficam em `dados/megasena.csv` (concurso,data,d1..d6), a partir da pasta do projeto. Outro arquivo: `--dados caminho.csv` ou a variável `MSQ_DADOS`. Se não existir, rode `msq.py sincronizar` (Caixa primeiro). Nunca invente resultados.
- Os sorteios são independentes e uniformes: toda combinação tem chance 1 em 50.063.860. Não diga que um número "está quente", "vai sair" ou que um método aumenta a chance. Apresente os números como descrição do passado e repita o aviso que o motor imprime.
- Se o comando acusar dados inválidos, pare e use `data-validator`.

Visão geral e ordem das skills: `/mega-sena`.
