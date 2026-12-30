# Seleção dos seis jogos e Quadra Maximizer

## Seleção dos seis (`scripts/selecao_final.py`, `resultados/selecao_final.json`)
Regra registrada em `docs/CRITERIOS.md` antes do cálculo: entre o 1% menos popular do universo (500.647 jogos), os que mais teriam sido
premiados nos 3.099 sorteios, com no máximo 1 dezena em comum.

**O passado serve para prever? Teste com os primeiros 2.479 sorteios contra os 620 seguintes** (45.966 "campeãs"):
| | Antes | Depois | Acaso |
|---|---|---|---|
| Taxa de premiação por concurso | 0,249% | 0,046% (p = 0,20) | 0,044% |
| Acertos por jogo | - | 0,6057 (p = 0,008) | 0,6000 |

As campeãs voltaram ao nível do acaso em premiação. A média de acertos ficou 1% acima, diferença pequena mas estatisticamente detectável,
coerente com o desvio de frequência já documentado; não se traduziu em prêmios. O recorde real no universo (11 premiações) é igual ou menor que
o de 12 históricos 100% aleatórios (11 a 13). Por isso o histórico só ordena jogos dentro do grupo validado.

**Limites:** o corte de 1% é uma escolha; o jogo 2 está fora da faixa de popularidade observada (estimativa extrapolada).

## Quadra Maximizer (`scripts/maximizar_quadra.py`, `resultados/maximizar_quadra.json`)
- Cada jogo é premiado (quadra ou mais) em C(6,4)·C(54,2) + 6·54 + 1 = 21.790 dos 50.063.860 sorteios.
- **Teto:** n jogos cobrem no máximo n × 21.790 sorteios.
- **O teto é atingido** quando dois jogos têm no máximo 1 dezena em comum: |D∩A| + |D∩B| ≤ |D| + |A∩B| ≤ 7, e premiar os dois exigiria 8.
- **Mínimo para passar de 1%: 23 jogos.** 22 × 21.790 = 479.380 (0,9575%), que é o teto para 22; 23 × 21.790 = 501.170 (1,0011%).
- A união foi conferida por dois métodos: construção dos sorteios premiados e enumeração dos 50.063.860.
- Custo com a aposta simples a R$ 6,00 (valor de 2026 segundo a imprensa; confirme na Caixa).

## Top 6 otimizado em conjunto (`scripts/top6.py`, `scripts/modelo_sorteio.py`, 30/12/2026)
Critérios registrados em `docs/CRITERIOS.md` antes do cálculo.

**A. Só descrevem o passado (fora da escolha).** 11 indicadores do sorteio em logística condicional com ridge, medidos em 520 concursos nunca
vistos: nenhum passou após Holm. O mais próximo foi a frequência total (p = 0,005; Holm 0,066; ganho de 0,003 nat por concurso). O modelo com
todos juntos ganhou no treino (+0,0072) e perdeu no teste (-0,0011): sobreajuste. Soma, amplitude, faixas, paridade, consecutivos, colunas e
distâncias seguem a distribuição exata do universo (Holm 1,0).

**B. Validado fora da amostra.** Popularidade da combinação (correlação 0,80 com o prêmio da quadra). Prevê a divisão do prêmio, não o sorteio.

**C. Só diversificação.** Dezenas em comum entre jogos.

| Máximo em comum | Chance de quadra | Prêmio relativo previsto (teto 1,870) |
|---|---|---|
| 0 | 0,26115% (teto) | 1,572 |
| **1** | **0,26115% (teto)** | **1,870 (teto)** |
| 2 | 0,26007% | 1,870 (teto) |
| 3 | 0,24795% | 1,870 (teto) |

O limite de 1 é a única configuração que atinge os dois tetos. Nos dois primeiros objetivos o conjunto é ótimo com prova. No terceiro (nota do pior
jogo), a busca chegou a -686.109; a cota é -688.934 (0,41%): é o melhor encontrado, sem prova de ser o ótimo.

**Teste do método** (pesos anteriores, 193 concursos seguintes): 0 quadras, 0 quinas, 0 senas; conjuntos aleatórios fazem 0,49 quadra em média.
Sem vantagem de acerto. A amostra é pequena para detectar diferenças.

**Limites:** o prêmio relativo é medido na quadra; o modelo não enxerga desenhos no volante; os jogos concentram dezenas altas.

## Top 6 só para acertar (`scripts/top6_acerto.py`, 30/12/2026)
A pedido do usuário, ignora a divisão do prêmio. Usa a frequência total, o indicador do sorteio que chegou mais perto de passar (Holm 0,066, **não
comprovado**). A escolha foi feita depois de ver os testes. Em 520 concursos posteriores ao ajuste: 0,630 acerto por jogo contra 0,600 do acaso
(p = 0,008, sem correção e sobre o mesmo sinal que motivou a escolha), 0 quadras contra 1,3 esperada. Se o desvio de frequência for real, cada
jogo teria de 13% a 17% mais chance; se não for, a chance é a de qualquer outro.
