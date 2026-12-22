---
name: data-validator
description: "Valida o histórico da Mega-Sena antes de qualquer análise. Use sempre que for carregar, baixar ou atualizar resultados, quando um CSV de sorteios for enviado ou editado, ou quando outra skill do MEGA SENA QUANT PRO acusar dados inválidos."
---

# Data Validator (MEGA SENA QUANT PRO)

Confere o arquivo de resultados e bloqueia análises com dados errados.

**O que é verificado (erro bloqueia):** cabeçalho `concurso,data,d1..d6`; 6 dezenas inteiras entre 1 e 60, sem repetição; concurso positivo, único e em ordem crescente; data válida, não futura e que não volta no tempo.
**Avisos (não bloqueiam):** concursos faltando na sequência; dois sorteios com as mesmas 6 dezenas (provável linha duplicada).

**Sincronizar** (`msq.py sincronizar`), nesta ordem:
1. planilha oficial da Caixa com o histórico completo;
2. API da Caixa: concursos novos e conferência de 30 já salvos por vez (`--conferir 99999` confere todos);
3. dataset aberto, só se a Caixa recusar.

Regras: cada registro é validado; resposta duvidosa vira concurso **ausente e relatado**, nunca suposição; divergência com a fonte interrompe tudo sem gravar (`--aceitar-oficial` corrige pelo valor da Caixa e guarda cópia); o que já veio da Caixa fica em `dados/caixa_oficial.jsonl` e não é baixado de novo. `--se-antigo 20` só sincroniza se a última vez passou de 20 horas.

A Caixa costuma recusar (403) acessos da nuvem. Não tente contornar: rode no computador do usuário ou use `msq.py importar Mega-Sena.xlsx` com a planilha baixada do site (Resultados > Mega-Sena > Download).

Nunca diga que a base foi conferida com a Caixa se o relatório mostrar **PENDENTE**.

Ao terminar, informe: quantidade de sorteios, faixa de concursos e datas, avisos e o hash dos dados.

**Entrada:** a base única e validada `dados/megasena.csv`.
**Saída:** relatório da base; `dados/sincronizacao.json` e `dados/sincronizacoes.jsonl`.

## Como rodar
```bash
M=$(ls -d .claude/skills/mega-sena ~/.claude/skills/mega-sena 2>/dev/null | head -1)
python3 "$M/scripts/msq.py" validar
python3 "$M/scripts/msq.py" sincronizar
python3 "$M/scripts/msq.py" status
```

## Regras que valem sempre
- Rode o motor em Python; não calcule à mão nem cole tabelas grandes na conversa. A saída padrão já é um resumo curto. Use `--json` só quando precisar do detalhe, e leia só a parte necessária.
- Os resultados ficam em cache (`.msq_cache/`), separados por versão do histórico e do código. Rodar de novo não recalcula nada.
- Os dados ficam em `dados/megasena.csv` (concurso,data,d1..d6), a partir da pasta do projeto. Outro arquivo: `--dados caminho.csv` ou a variável `MSQ_DADOS`. Se não existir, rode `msq.py sincronizar` (Caixa primeiro). Nunca invente resultados.
- Os sorteios são independentes e uniformes: toda combinação tem chance 1 em 50.063.860. Não diga que um número "está quente", "vai sair" ou que um método aumenta a chance. Apresente os números como descrição do passado e repita o aviso que o motor imprime.
- Se o comando acusar dados inválidos, pare e use `data-validator`.

Visão geral e ordem das skills: `/mega-sena`.
