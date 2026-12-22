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
