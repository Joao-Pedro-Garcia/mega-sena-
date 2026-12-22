---
name: backtesting-engine
description: "Backtesting walk-forward de estratégias da Mega-Sena (aleatória, mais frequentes, mais atrasadas, menos popular) sem usar informação futura. Use quando perguntarem se uma estratégia funciona, se teria ganhado no passado ou para comparar métodos."
---

# Backtesting Engine (MEGA SENA QUANT PRO)

Para cada sorteio t a partir de `--inicio`, cada estratégia recebe **só** os sorteios anteriores a t, numa cópia somente leitura, e escolhe um jogo. Os acertos são contados no sorteio t. Nada do futuro entra na escolha, e os testes automáticos garantem isso: mudar sorteios futuros não muda a escolha.

Mostra, por estratégia: jogos, média de acertos com IC95%, e quantas quadras, quinas e senas teria feito, comparado com o esperado (0,6 por jogo).

Se o IC de uma estratégia inclui 0,6, ela não superou o acaso. Diga isso com clareza. `--passo 5` acelera usando um a cada 5 sorteios. Para criar uma estratégia nova, adicione uma função `f(passado, rng) -> 6 dezenas` em `ESTRATEGIAS` de `msq/simulate.py` e um teste.

## Como rodar
```bash
M=$(ls -d .claude/skills/mega-sena ~/.claude/skills/mega-sena 2>/dev/null | head -1)
python3 "$M/scripts/msq.py" backtest [--inicio 100] [--passo 1]
```

## Regras que valem sempre
- Rode o motor em Python; não calcule à mão nem cole tabelas grandes na conversa. A saída padrão já é um resumo curto. Use `--json` só quando precisar do detalhe, e leia só a parte necessária.
- Os resultados ficam em cache (`.msq_cache/`), separados por versão do histórico. Rodar de novo não recalcula nada.
- Os dados ficam em `dados/megasena.csv` (concurso,data,d1..d6), a partir da pasta do projeto. Outro arquivo: `--dados caminho.csv` ou a variável `MSQ_DADOS`. Se não existir, rode `msq.py baixar` (API oficial da Caixa). Nunca invente resultados.
- Os sorteios são independentes e uniformes: toda combinação tem chance 1 em 50.063.860. Não diga que um número "está quente", "vai sair" ou que um método aumenta a chance. Apresente os números como descrição do passado e repita o aviso que o motor imprime.
- Se o comando acusar dados inválidos, pare e use `data-validator`.

Visão geral e ordem das skills: `/mega-sena`.
