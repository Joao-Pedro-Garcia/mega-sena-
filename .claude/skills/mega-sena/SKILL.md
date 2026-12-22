---
name: mega-sena
description: "MEGA SENA QUANT PRO — análise estatística completa da Mega-Sena (validação de dados, histórico, frequência, atraso, pares e trincas, estatística, entropia, padrões, Monte Carlo, backtesting, otimização e ranking final de jogos). Use em /mega-sena ou sempre que o usuário falar de Mega-Sena, loteria, sorteios, dezenas, jogos, bolão ou chances de ganhar."
---

# /mega-sena — MEGA SENA QUANT PRO

Painel geral das 12 skills. Todas usam o mesmo motor em Python (`msq/` nesta pasta). Cada cálculo roda uma vez por versão dos dados e fica em cache. A conversa recebe só resumos curtos, o que economiza créditos.

## Ordem recomendada
| # | Skill | Comando `msq.py` | Para quê |
|---|---|---|---|
| 1 | `data-validator` | `sincronizar`, `importar`, `validar`, `status` | obter e bloquear dados errados |
| 2 | `historical-analyzer` | `historico` | visão geral do histórico |
| 3 | `frequency-intelligence` | `frequencia` | quantas vezes cada dezena saiu + qui-quadrado |
| 4 | `delay-analyzer` | `atraso` | atraso atual, máximo e médio |
| 5 | `pair-triple-analyzer` | `pares` | pares e trincas que saíram juntos |
| 6 | `statistical-engine` | `estatistica` | probabilidades exatas e uniformidade |
| 7 | `entropy-analyzer` | `entropia` | aleatoriedade vs. acaso simulado |
| 8 | `pattern-detector` | `padroes`, `temporal` | padrões testados por Monte Carlo e estabilidade no tempo |
| 9 | `monte-carlo-simulator` | `montecarlo` | simular milhões de sorteios |
| 10 | `backtesting-engine` | `backtest` | estratégias no passado, sem olhar o futuro |
| 11 | `combination-optimizer` | `modelo`, `benchmark`, `otimizar` | popularidade medida e carteira no universo completo |
| 12 | `final-ranking` | `testar`, `ranking`, `reproduzir`, `tudo` | resultado final, auditoria e portão de qualidade |

Tudo de uma vez: `msq.py tudo`.

```bash
M=$(ls -d .claude/skills/mega-sena ~/.claude/skills/mega-sena 2>/dev/null | head -1)
python3 "$M/scripts/msq.py" validar          # sempre primeiro
python3 "$M/scripts/msq.py" ranking          # cinco jogos, universo completo
python3 -m pytest -q "$M/tests"              # testes automáticos do motor
```

## Princípios (não negociáveis)
- **Honestidade:** os sorteios são independentes e uniformes. Toda combinação tem chance 1 em 50.063.860, e nenhum método aumenta essa chance. O que o projeto entrega é descrição do passado, testes contra o acaso, prevenção de jogos populares (que dividem prêmio) e carteiras sem sobreposição. Nunca prometa previsão.
- **Dados reais e validados:** só `dados/megasena.csv` validado (ou `--dados`). Nunca invente resultados. Se faltar o arquivo, use `sincronizar` (Caixa primeiro; costuma recusar acessos da nuvem) ou `importar Mega-Sena.xlsx` (planilha oficial da Caixa).
- **Sem informação futura:** o backtest dá a cada estratégia só os sorteios anteriores, em array somente leitura, e há testes que garantem isso.
- **Economia:** use o Python e o cache. Não reimprima tabelas grandes; use `--json` só quando precisar.

## Estrutura
- `msq/core.py`: binômios, rank e unrank de combinações (índice 0..50.063.859), amostragem uniforme, hipergeométrica
- `msq/data.py`: CSV, validação e sincronização com a Caixa
- `msq/analysis.py`: histórico, frequência, atraso, pares e trincas, entropia, padrões
- `msq/combos.py`: características e diversidade dos jogos
- `msq/popularidade.py`: modelo de popularidade ajustado a prêmios reais
- `msq/enumeracao.py`: as 50.063.860 combinações em lotes, com checkpoint, retomada e prova de cobertura
- `msq/auditoria.py`: segunda implementação independente
- `msq/benchmark.py`: escolha de threads e tamanho do lote
- `msq/simulate.py`: Monte Carlo e backtest walk-forward
- `msq/ranking.py`: ranking final, manifesto de execuções e portão de qualidade
- `msq/cache.py`: cache por hash dos dados e do código
- `scripts/msq.py`: linha de comando; `tests/`: testes automáticos (pytest)
