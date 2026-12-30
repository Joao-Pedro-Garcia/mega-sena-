# Critérios definidos antes dos testes finais

Este arquivo foi salvo no Git **antes** de ajustar o modelo, rodar o backtest novo e escolher os jogos.
Mudanças posteriores aparecem no histórico do Git e devem ser justificadas na seção "Alterações".

## 1. O que pode e o que não pode ser otimizado
- Toda combinação tem chance 1 em 50.063.860. Nenhum critério abaixo altera isso.
- Frequência, atraso, pares, trincas, soma, paridade, entropia e "equilíbrio" **não entram na nota**. Eles descrevem o passado
  e são testados no backtest. Uma soma "típica" só é típica porque existem mais combinações com aquela soma.
- A única grandeza que a escolha do jogo altera é **com quantas pessoas o prêmio seria dividido**.
  Ela pode ser medida: quanto mais gente aposta nas dezenas sorteadas, menor o prêmio por ganhador da quadra.

## 2. Nota de cada combinação (menor = menos popular)
- Variável medida: `y = -ln(prêmio por ganhador da quadra)`, centrada em blocos de 50 concursos seguidos
  (isso remove mudanças de preço da aposta e de regras de rateio).
- Concursos especiais (31/12 e 1º/01) ficam fora do ajuste.
- Modelos candidatos, do mais simples ao mais complexo:
  - M0: constante (nenhum efeito);
  - M1: quantidade de dezenas até 31 (datas);
  - M2: um efeito para cada uma das 60 dezenas (ridge);
  - M3: M2 + pares de dezenas consecutivas + pares na mesma coluna + pares na mesma linha do volante.
- Divisão temporal: 60% treino, 20% validação, 20% teste, em ordem cronológica.
- Ridge: lambda na grade {0,1; 1; 3; 10; 30; 100; 300}, escolhido pelo erro na validação.
- Escolha do modelo: o **mais simples** cujo erro na validação esteja a até 1 erro-padrão do melhor.
- O teste é usado uma vez, só para relatar. Se a correlação no teste não for positiva (IC95% acima de 0), o modelo é
  declarado reprovado, e a escolha passa a ser só o desempate da seção 4.
- Depois do teste, o modelo escolhido é reajustado com todos os concursos disponíveis, com o mesmo lambda.
- Os pesos viram inteiros (milionésimos), para a soma ser exata e igual em qualquer implementação.

## 3. Universo
- Todas as 50.063.860 combinações, sem amostragem.

## 4. Os cinco finalistas
1. O jogo 1 é a combinação de menor nota em todo o universo.
2. Cada jogo seguinte é o de menor nota entre os que têm **no máximo 2 dezenas em comum** com cada jogo já escolhido.
3. Empate: vence o menor `splitmix64(máscara de bits do jogo XOR 2026)`. É determinístico e não favorece números baixos
   nem altos. (A versão anterior desempatava pelo menor índice, o que favorecia números baixos.)

O limite de 2 dezenas em comum já existia no projeto. Ele evita jogos quase iguais e não aumenta a chance de sena.

## 5. Backtest de acertos
- Começa no 101º concurso e usa todos os concursos seguintes. Cada escolha usa só concursos anteriores.
- Divisão: 60% treino, 20% validação, 20% teste, em ordem cronológica.
- Estratégias: mais frequentes, menos frequentes, mais atrasadas, frequentes em janela (25, 50, 100, 200, 500), pares mais
  frequentes e aleatória. A menos popular só é avaliada no período de teste do modelo, com pesos ajustados antes dele.
- Referência: 10.000 apostadores aleatórios jogando nos mesmos concursos. P-valores bilaterais com correção de Holm.
- Sobreajuste: escolher a melhor estratégia no treino e medir no teste; probabilidade de sobreajuste (PBO) por validação
  cruzada combinatória com 10 blocos.
- Resultados negativos são relatados.

## 6. Testes de padrão
- P-valor de Monte Carlo com `(b+1)/(m+1)`; Bonferroni pelo número de testes.
- O qui-quadrado das dezenas usa o fator 59/54, porque as seis dezenas de um sorteio são distintas.

## Alterações
- **22/12/2026, a pedido do usuário e depois dos resultados:** de 5 para 6 jogos, e de até 2 para **nenhuma** dezena em comum entre eles.
  A nota, os pesos e o desempate não mudaram.

- **22/12/2026, a pedido do usuário, registrado antes de calcular os novos jogos:** 5 jogos, com **no máximo 1** dezena em comum entre
  dois deles ("não precisa ser muito diferente, mas não pode ser igualzinho"). A nota, os pesos e o desempate não mudaram.
- **22/12/2026, a pedido do usuário, registrado antes de calcular a seleção de 6 jogos ("melhores contra todos os resultados anteriores"):**
  1. Candidatos: o 1% do universo com menor nota (critério validado fora da amostra). As 50.063.860 combinações são pontuadas.
  2. Entre eles, ordem por: vezes com 4 ou mais acertos nos sorteios já realizados; depois ternos; depois acertos totais; depois menor nota;
     depois menor índice. As 50.063.860 combinações são contadas contra todos os sorteios.
  3. Seis jogos, escolhidos nessa ordem, com no máximo 1 dezena em comum entre dois deles.
  Por que nessa ordem: o desempenho passado sozinho é sobreajuste (testado com os primeiros 80% dos sorteios contra os 20% finais). Usado só como
  desempate dentro do grupo validado, ele não muda a chance de ninguém e atende ao pedido. O corte de 1% é uma escolha, não uma estimativa.
- **30/12/2026, a pedido do usuário, registrado antes de calcular o "top 6" (otimização conjunta):**
  - **Modelo multivariado do sorteio.** Para cada concurso e dezena: frequência total e em janelas (25, 50, 100, 500), atraso, saiu no anterior,
    afinidade de pares com o sorteio anterior, valor da dezena, paridade, até 31. Logística condicional com ridge; 60% treino, 20% validação
    (lambda), 20% teste. Cada indicador também é testado sozinho e retirado do modelo completo. P-valores com Holm. **Só entra na escolha o
    indicador com ganho de verossimilhança no teste significativo após Holm.** Soma, amplitude, faixas, paridade do jogo e distâncias entram só se o histórico
    divergir da distribuição exata do universo (Holm). Os que falharem ficam como descrição.
  - **Objetivo do conjunto**, nesta ordem: (1) maior chance exata de ao menos uma quadra; (2) maior soma do prêmio relativo previsto,
    `exp(média - nota)`, **limitado ao maior valor já observado** (para não premiar extrapolação); (3) menor nota do pior jogo do conjunto;
    (4) menor soma das notas. Se algum indicador do sorteio passar no teste, ele entra antes do item 2.
  - **Configurações comparadas:** 0, 1, 2 e 3 dezenas em comum, no máximo. **Ordem de 1 a 6:** menor nota primeiro.
  - **Teste do conjunto:** refeito com pesos anteriores ao período de teste e comparado com conjuntos aleatórios: quadra, quina e sena em separado, com Holm.
- **Estabilidade da classificação (limite definido antes de medir):** os pesos são reestimados com cada lambda da grade, com o modelo M3,
  com cada metade dos concursos e em 40 reamostragens por blocos. A classificação é estável se cada finalista ficar entre os 10% menos
  populares do universo em pelo menos 95% dessas variações. O percentil é estimado em 200.000 jogos sorteados; só esta conferência usa amostra.

## Fórmula, justificativa e limites de cada critério
| Critério | Fórmula | Por que existe | Limite |
|---|---|---|---|
| Nota | soma de `w[d]` nas 6 dezenas; `w` = ridge de `-ln(prêmio da quadra)`, com média zero, em milionésimos | é a única grandeza que a escolha muda | mede quadra, não sena; não enxerga desenhos |
| Peso de cada dezena | estimado em `dados/modelo_popularidade.json`; lambda pela validação temporal | evita peso arbitrário | muda se o comportamento dos apostadores mudar |
| Sobreposição | dezenas em comum <= `--comuns` | evita jogos quase iguais | preferência, não ganho de chance |
| Desempate | menor `splitmix64(máscara XOR 2026)` | reprodutível e sem viés | arbitrário por natureza |

Quatro coisas diferentes, que o relatório não mistura: **nota** (popularidade estimada), **descrição do passado** (frequência, soma, atraso),
**probabilidade** (1 em 50.063.860 para todos) e **evidência de previsão** (backtest: nenhuma).

## Análises feitas depois dos resultados (exploratórias, não usadas na escolha)
- **Janela de 50 concursos.** "Frequentes em 50" fez 0,637 acerto por jogo (esperado 0,600; p com Holm 0,062). Em 800 históricos
  aleatórios, a campeã chegou a esse valor em 2,2% das vezes. Com 200 desempates diferentes, a média foi 0,594 na janela 30, 0,601 na 40,
  0,607 na 45, 0,631 na 50, 0,622 na 55, 0,624 na 60 e 0,629 na 75. É um sinal limítrofe e sem explicação física conhecida. Não foi
  confirmado e não entra na nota. Mesmo que fosse real, seriam 0,037 acerto a mais por jogo.
- **Heurística da versão anterior** (pesos escolhidos à mão): correlação de 0,34 com a popularidade real no período de teste, contra
  0,80 do modelo medido. Ela tratava 30 e 31 como dezenas populares; nos dados, estão entre as menos apostadas.
- **Megas da Virada** (fora do ajuste, 8 concursos): correlação de postos de 0,95 entre a popularidade prevista e a real. São poucos casos.
- **Extrapolação.** Os finalistas são mais impopulares que qualquer sorteio usado no ajuste. O prêmio relativo estimado para eles é
  extrapolação.
- **Limitação do modelo.** Ele soma efeitos de dezenas. Não enxerga desenhos no volante nem apostas famosas de seis dezenas exatas.
