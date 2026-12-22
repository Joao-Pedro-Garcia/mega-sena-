---
name: final-ranking
description: "Ranking final do MEGA SENA QUANT PRO: avalia todas as 50.063.860 combinações, com auditoria independente, e entrega cinco jogos (menos populares e pouco parecidos entre si), com o resumo das análises e as chances reais. Use em /final-ranking, quando pedirem os jogos finais, a recomendação ou o resultado completo."
---

# Final Ranking (MEGA SENA QUANT PRO)

Junta tudo, reaproveitando o cache:
1. Valida os dados e mede (ou reutiliza) o benchmark para escolher threads e tamanho do lote. Não começa se faltar memória ou disco.
2. Avalia as 50.063.860 combinações em cada passagem (uma por jogo), com checkpoint por lote. Se for interrompido, rode de novo: ele retoma.
3. Audita com uma segunda implementação independente (`msq/auditoria.py`). Se algo divergir, não há resultado.
4. Grava `resultados/resultado.json` e acrescenta uma linha a `resultados/execucoes.jsonl` (versão do código e dos dados, sementes, tempos, hashes e status dos testes).

`msq.py tudo` roda também as análises, o backtest e o **portão de qualidade**. Só diga que está aprovado se o portão imprimir APROVADO, e cite as pendências se houver. `msq.py reproduzir [ID]` refaz do zero uma execução registrada.

Apresente os jogos e, em linguagem simples: o critério (menos populares, com base em prêmios reais), as chances reais (sena 1 em 50.063.860 por jogo), as extrapolações marcadas e o aviso de que o ranking não aumenta a chance de acertar.

**Entrada:** a base única e validada `dados/megasena.csv` e `dados/ganhadores.csv`.
**Saída:** cinco jogos, `resultados/*.json` e o manifesto `execucoes.jsonl`.

## Como rodar
```bash
M=$(ls -d .claude/skills/mega-sena ~/.claude/skills/mega-sena 2>/dev/null | head -1)
python3 "$M/scripts/msq.py" ranking [--k 5] [--comuns 1]
```

## Regras que valem sempre
- Rode o motor em Python; não calcule à mão nem cole tabelas grandes na conversa. A saída padrão já é um resumo curto. Use `--json` só quando precisar do detalhe, e leia só a parte necessária.
- Os resultados ficam em cache (`.msq_cache/`), separados por versão do histórico e do código. Rodar de novo não recalcula nada.
- Os dados ficam em `dados/megasena.csv` (concurso,data,d1..d6), a partir da pasta do projeto. Outro arquivo: `--dados caminho.csv` ou a variável `MSQ_DADOS`. Se não existir, rode `msq.py sincronizar` (Caixa primeiro). Nunca invente resultados.
- Os sorteios são independentes e uniformes: toda combinação tem chance 1 em 50.063.860. Não diga que um número "está quente", "vai sair" ou que um método aumenta a chance. Apresente os números como descrição do passado e repita o aviso que o motor imprime.
- Se o comando acusar dados inválidos, pare e use `data-validator`.

Visão geral e ordem das skills: `/mega-sena`.
