---
name: data-validator
description: "Valida o histórico da Mega-Sena antes de qualquer análise. Use sempre que for carregar, baixar ou atualizar resultados, quando um CSV de sorteios for enviado ou editado, ou quando outra skill do MEGA SENA QUANT PRO acusar dados inválidos."
---

# Data Validator (MEGA SENA QUANT PRO)

Confere o arquivo de resultados e bloqueia análises com dados errados.

**O que é verificado (erro bloqueia):** cabeçalho `concurso,data,d1..d6`; 6 dezenas inteiras entre 1 e 60, sem repetição; concurso positivo, único e em ordem crescente; data válida, não futura e que não volta no tempo.
**Avisos (não bloqueiam):** concursos faltando na sequência; dois sorteios com as mesmas 6 dezenas (provável linha duplicada).

**Planilha oficial da Caixa** (o .xlsx do site "Loterias Caixa → Mega-Sena → Download de resultados") ou CSV com colunas Concurso, Data, Bola1..Bola6: `msq.py importar ARQUIVO.xlsx`. Converte, grava `dados/megasena.csv` e valida.

Para baixar ou atualizar direto da API da Caixa: `msq.py baixar`. Só busca os concursos que faltam e salva o progresso a cada 200. Precisa do site `servicebus2.caixa.gov.br` liberado na rede. O site costuma recusar (403) acessos vindos da nuvem; nesse caso, use `importar` com a planilha.

Se a Caixa recusar, `msq.py atualizar` usa um dataset aberto, recusa a atualização se algum concurso já salvo mudar e baixa só os ganhadores que faltam. Os ganhadores e prêmios por faixa ficam em `dados/ganhadores.csv` (base do modelo de popularidade); a planilha oficial também os traz.

Ao terminar, informe: quantidade de sorteios, faixa de concursos e datas, avisos e o hash dos dados.

## Como rodar
```bash
M=$(ls -d .claude/skills/mega-sena ~/.claude/skills/mega-sena 2>/dev/null | head -1)
python3 "$M/scripts/msq.py" validar
```

## Regras que valem sempre
- Rode o motor em Python; não calcule à mão nem cole tabelas grandes na conversa. A saída padrão já é um resumo curto. Use `--json` só quando precisar do detalhe, e leia só a parte necessária.
- Os resultados ficam em cache (`.msq_cache/`), separados por versão do histórico e do código. Rodar de novo não recalcula nada.
- Os dados ficam em `dados/megasena.csv` (concurso,data,d1..d6), a partir da pasta do projeto. Outro arquivo: `--dados caminho.csv` ou a variável `MSQ_DADOS`. Se não existir, rode `msq.py baixar` (API oficial da Caixa). Nunca invente resultados.
- Os sorteios são independentes e uniformes: toda combinação tem chance 1 em 50.063.860. Não diga que um número "está quente", "vai sair" ou que um método aumenta a chance. Apresente os números como descrição do passado e repita o aviso que o motor imprime.
- Se o comando acusar dados inválidos, pare e use `data-validator`.

Visão geral e ordem das skills: `/mega-sena`.
