---
name: backtesting-engine
description: "Backtesting walk-forward de estratégias da Mega-Sena (aleatória, mais frequentes, mais atrasadas, menos popular) sem usar informação futura. Use quando perguntarem se uma estratégia funciona, se teria ganhado no passado ou para comparar métodos."
---

# Backtesting Engine (MEGA SENA QUANT PRO)

Para cada sorteio t a partir de `--inicio`, cada estratégia recebe **só** os sorteios anteriores a t, em array somente leitura, e escolhe um jogo. Trocar todo o futuro não muda nenhuma escolha (`sem_vazamento`, verificado nos testes e no portão).

- **Referência:** 10.000 apostadores aleatórios nos mesmos concursos; p-valor bilateral com correção de Holm.
- **Divisão temporal:** 60% treino, 20% validação, 20% teste.
- **Sobreajuste:** a melhor do treino medida no teste, e a PBO (perto de 50% = só acaso).
- **Calibração:** o mesmo backtest em 120 históricos aleatórios mostra o quanto a "campeã" do acaso costuma fazer.
- **menos_popular:** só no período de teste do modelo, com pesos ajustados antes dele.

Relate também os resultados negativos e os limítrofes. Para uma estratégia nova, adicione `f(passado, rng) -> 6 dezenas` em `ESTRATEGIAS` de `msq/simulate.py`; os testes de vazamento passam a cobri-la sozinhos.

**Entrada:** a base única e validada `dados/megasena.csv` e `dados/ganhadores.csv`.
**Saída:** acertos por estratégia, p corrigido, PBO e calibração.

## Como rodar
```bash
M=$(ls -d .claude/skills/mega-sena ~/.claude/skills/mega-sena 2>/dev/null | head -1)
python3 "$M/scripts/msq.py" backtest [--inicio 100] [--passo 1]
```

## Regras que valem sempre
- Rode o motor em Python; não calcule à mão nem cole tabelas grandes na conversa. A saída padrão já é um resumo curto. Use `--json` só quando precisar do detalhe, e leia só a parte necessária.
- Os resultados ficam em cache (`.msq_cache/`), separados por versão do histórico e do código. Rodar de novo não recalcula nada.
- Os dados ficam em `dados/megasena.csv` (concurso,data,d1..d6), a partir da pasta do projeto. Outro arquivo: `--dados caminho.csv` ou a variável `MSQ_DADOS`. Se não existir, rode `msq.py sincronizar` (Caixa primeiro). Nunca invente resultados.
- Os sorteios são independentes e uniformes: toda combinação tem chance 1 em 50.063.860. Não diga que um número "está quente", "vai sair" ou que um método aumenta a chance. Apresente os números como descrição do passado e repita o aviso que o motor imprime.
- Se o comando acusar dados inválidos, pare e use `data-validator`.

Visão geral e ordem das skills: `/mega-sena`.
