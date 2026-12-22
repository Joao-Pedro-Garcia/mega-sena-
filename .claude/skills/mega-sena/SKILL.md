---
name: mega-sena
description: "MEGA SENA QUANT PRO — análise estatística completa da Mega-Sena (validação de dados, histórico, frequência, atraso, pares e trincas, estatística, entropia, padrões, Monte Carlo, backtesting, otimização e ranking final de jogos). Use em /mega-sena ou sempre que o usuário falar de Mega-Sena, loteria, sorteios, dezenas, jogos, bolão ou chances de ganhar."
---

# /mega-sena — MEGA SENA QUANT PRO

Painel geral das 12 skills. Todas usam o mesmo motor em Python (`msq/` nesta pasta). Cada cálculo roda uma vez por versão dos dados e fica em cache. A conversa recebe só resumos curtos, o que economiza créditos.

## Ordem recomendada
| # | Skill | Comando `msq.py` | Para quê |
|---|---|---|---|
| 1 | `data-validator` | `importar`, `baixar`, `validar` | baixar da Caixa e bloquear dados errados |
| 2 | `historical-analyzer` | `historico` | visão geral do histórico |
| 3 | `frequency-intelligence` | `frequencia` | quantas vezes cada dezena saiu + qui-quadrado |
| 4 | `delay-analyzer` | `atraso` | atraso atual, máximo e médio |
| 5 | `pair-triple-analyzer` | `pares` | pares e trincas que saíram juntos |
| 6 | `statistical-engine` | `estatistica` | probabilidades exatas e uniformidade |
| 7 | `entropy-analyzer` | `entropia` | aleatoriedade vs. acaso simulado |
| 8 | `pattern-detector` | `padroes` | padrões testados por Monte Carlo |
| 9 | `monte-carlo-simulator` | `montecarlo` | simular milhões de sorteios |
| 10 | `backtesting-engine` | `backtest` | estratégias no passado, sem olhar o futuro |
| 11 | `combination-optimizer` | `otimizar` | carteira de jogos menos populares e diversa |
| 12 | `final-ranking` | `ranking` | resultado final |

Tudo de uma vez: `msq.py tudo`.

```bash
M=$(ls -d .claude/skills/mega-sena ~/.claude/skills/mega-sena 2>/dev/null | head -1)
python3 "$M/scripts/msq.py" validar          # sempre primeiro
python3 "$M/scripts/msq.py" ranking --k 10   # jogos finais
python3 -m pytest -q "$M/tests"              # testes automáticos do motor
```

## Princípios (não negociáveis)
- **Honestidade:** os sorteios são independentes e uniformes. Toda combinação tem chance 1 em 50.063.860, e nenhum método aumenta essa chance. O que o projeto entrega é descrição do passado, testes contra o acaso, prevenção de jogos populares (que dividem prêmio) e carteiras sem sobreposição. Nunca prometa previsão.
- **Dados reais e validados:** só `dados/megasena.csv` validado (ou `--dados`). Nunca invente resultados. Se faltar o arquivo, use `importar Mega-Sena.xlsx` (planilha oficial da Caixa) ou `baixar` (API da Caixa; costuma recusar acessos da nuvem).
- **Sem informação futura:** o backtest dá a cada estratégia só os sorteios anteriores, em array somente leitura, e há testes que garantem isso.
- **Economia:** use o Python e o cache. Não reimprima tabelas grandes; use `--json` só quando precisar.

## Estrutura
- `msq/core.py`: binômios, rank e unrank de combinações (índice 0..50.063.859), amostragem uniforme, hipergeométrica
- `msq/data.py`: CSV, validação, download incremental da Caixa
- `msq/analysis.py`: histórico, frequência, atraso, pares e trincas, entropia, padrões
- `msq/combos.py`: pontuação vetorizada, top-N em blocos, carteira
- `msq/simulate.py`: Monte Carlo e backtest walk-forward
- `msq/ranking.py`: ranking final
- `msq/cache.py`: cache por hash dos dados
- `scripts/msq.py`: linha de comando; `tests/`: testes automáticos (pytest)
