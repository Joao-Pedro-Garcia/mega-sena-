---
name: entropy-analyzer
description: "Mede a entropia (aleatoriedade) da distribuição de dezenas da Mega-Sena e compara com o esperado sob sorteio uniforme. Use quando perguntarem se os sorteios são aleatórios, sobre entropia, previsibilidade ou concentração de números."
---

# Entropy Analyzer (MEGA SENA QUANT PRO)

Calcula a entropia de Shannon das frequências (máximo log2(60) ≈ 5,907 bits). Compara com 2.000 históricos simulados do mesmo tamanho e com janelas móveis de 100 sorteios.

Leitura: entropia próxima do valor simulado = distribuição compatível com sorteio uniforme. O p-valor indica a chance de uma entropia tão baixa surgir por acaso. A entropia mede quase a mesma coisa que o qui-quadrado das frequências: não conte os dois como evidências separadas. Janelas curtas têm entropia menor só porque têm menos sorteios, então compare sempre com a faixa simulada.

**Entrada:** a base única e validada `dados/megasena.csv`.
**Saída:** entropia, concentração (HHI) e p-valor.

## Como rodar
```bash
M=$(ls -d .claude/skills/mega-sena ~/.claude/skills/mega-sena 2>/dev/null | head -1)
python3 "$M/scripts/msq.py" entropia
```

## Regras que valem sempre
- Rode o motor em Python; não calcule à mão nem cole tabelas grandes na conversa. A saída padrão já é um resumo curto. Use `--json` só quando precisar do detalhe, e leia só a parte necessária.
- Os resultados ficam em cache (`.msq_cache/`), separados por versão do histórico e do código. Rodar de novo não recalcula nada.
- Os dados ficam em `dados/megasena.csv` (concurso,data,d1..d6), a partir da pasta do projeto. Outro arquivo: `--dados caminho.csv` ou a variável `MSQ_DADOS`. Se não existir, rode `msq.py sincronizar` (Caixa primeiro). Nunca invente resultados.
- Os sorteios são independentes e uniformes: toda combinação tem chance 1 em 50.063.860. Não diga que um número "está quente", "vai sair" ou que um método aumenta a chance. Apresente os números como descrição do passado e repita o aviso que o motor imprime.
- Se o comando acusar dados inválidos, pare e use `data-validator`.

Visão geral e ordem das skills: `/mega-sena`.
