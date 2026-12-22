---
name: combination-optimizer
description: "Monta carteiras de jogos da Mega-Sena avaliando todas as 50.063.860 combinações: evita combinações populares, que dividem prêmio, e jogos sobrepostos. Use quando pedirem para gerar, escolher ou otimizar jogos, bolões ou desdobramentos."
---

# Combination Optimizer (MEGA SENA QUANT PRO)

Avalia **todas** as 50.063.860 combinações, sem amostragem, em lotes com checkpoint (`msq/enumeracao.py`). Com Numba, cada passagem leva cerca de 1 s; sem Numba, usa NumPy e dá o mesmo resultado em mais tempo.

**Nota (menor = menos popular):** soma de um peso por dezena, em inteiros. Os pesos não são escolhidos à mão: vêm de `msq/popularidade.py`, que mede quanto cada dezena reduz o prêmio por ganhador da quadra em concursos reais, com treino, validação e teste em ordem cronológica. Soma, paridade e "equilíbrio" não entram na nota.
**Carteira:** o jogo 1 é o de menor nota no universo; cada jogo seguinte é o de menor nota no máximo 1 dezena em comum com cada um dos já escolhidos (`--comuns N` muda a regra). Empates são resolvidos por hash determinístico, sem favorecer números baixos. Os critérios estão em `docs/CRITERIOS.md`.

Explique ao usuário: isso não aumenta a chance de ganhar. Pode reduzir a divisão do prêmio, se ganhar. Quando a saída marcar "extrapolação", diga que a estimativa de prêmio está fora da faixa já observada.

**Entrada:** a base única e validada `dados/megasena.csv` e `dados/ganhadores.csv`.
**Saída:** jogos com nota, empates e diversidade.

## Como rodar
```bash
M=$(ls -d .claude/skills/mega-sena ~/.claude/skills/mega-sena 2>/dev/null | head -1)
python3 "$M/scripts/msq.py" otimizar [--k 5] [--comuns 1]
```

## Regras que valem sempre
- Rode o motor em Python; não calcule à mão nem cole tabelas grandes na conversa. A saída padrão já é um resumo curto. Use `--json` só quando precisar do detalhe, e leia só a parte necessária.
- Os resultados ficam em cache (`.msq_cache/`), separados por versão do histórico e do código. Rodar de novo não recalcula nada.
- Os dados ficam em `dados/megasena.csv` (concurso,data,d1..d6), a partir da pasta do projeto. Outro arquivo: `--dados caminho.csv` ou a variável `MSQ_DADOS`. Se não existir, rode `msq.py sincronizar` (Caixa primeiro). Nunca invente resultados.
- Os sorteios são independentes e uniformes: toda combinação tem chance 1 em 50.063.860. Não diga que um número "está quente", "vai sair" ou que um método aumenta a chance. Apresente os números como descrição do passado e repita o aviso que o motor imprime.
- Se o comando acusar dados inválidos, pare e use `data-validator`.

Visão geral e ordem das skills: `/mega-sena`.
