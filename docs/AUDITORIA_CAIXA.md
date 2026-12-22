# Auditoria da base histórica contra a planilha da Caixa

**Situação: APROVADA.** 3.099 de 3.099 concursos iguais em número, data e seis dezenas. Nenhuma divergência.

## Fonte
| Item | Valor |
|---|---|
| Arquivo recebido | `Mega-Sena_2.xlsx`, 231.704 bytes, aba "MEGA SENA" |
| SHA-256 | `315b2c84e0cb08025124017bf4976e289bfba60e064b1eac6763493e316dfd2b` |
| Origem declarada | portal Loterias CAIXA, baixado e enviado pelo usuário |
| Recebido em | 22/12/2026, 18:15 UTC (o momento do download no portal não consta no arquivo) |
| Conteúdo | 3.099 concursos, do 1 (11/03/1996) ao 3099 (15/12/2026), 20 colunas |

**Indícios de origem:** formato e colunas do arquivo oficial e etiqueta interna `#INTERNO.CAIXA` nos metadados. O arquivo não tem assinatura
digital, então a origem depende da declaração de quem baixou; o servidor da Caixa recusa o acesso deste ambiente (HTTP 403).

## Resultado
| Verificação | Resultado |
|---|---|
| Registros conferidos | 3.099 de 3.099 (24.792 campos) |
| Dezenas divergentes | 0 |
| Datas divergentes | 0 |
| Ausentes na base / ausentes na planilha | 0 / 0 |
| Duplicados na base / na planilha | 0 / 0 |
| Registros inválidos na planilha | 0 |
| Datas fora de ordem | 0 |
| Ganhadores e prêmios já salvos (2100 a 3099) | 1.000 comparados, 0 divergentes |

## Método
- Duas leituras: `scripts/auditar_planilha_caixa.py`, que abre o XML bruto sem usar o código do projeto, e o importador do projeto.
- Controle: numa cópia com três erros plantados (uma dezena, uma data e um concurso removido), a auditoria apontou os três.

## O que mudou nos dados
- `dados/megasena.csv`: nada. Mesmo SHA-256 antes e depois: `15df38d60a59c01207eb14cf1df495c40c428f5fd2e9518d59daeeeda4f8ecdc`.
- `dados/ganhadores.csv`: acrescentados os concursos 1 a 2099, vindos da planilha. Os 1.000 existentes não mudaram.
- `dados/caixa_oficial.jsonl`: novo, com os 3.099 registros extraídos da planilha.
- Backup anterior, com hashes: `dados/backup/antes-da-auditoria-caixa-20261222/`.
- A planilha original fica só na cópia local (`dados/Mega-Sena-caixa.xlsx`); não foi publicada porque o repositório é público e ela tem
  metadados internos.

## Defeito encontrado e corrigido
A planilha da Caixa declara a dimensão errada (`A1:T1`), e o importador do projeto lia só o cabeçalho. Ele recusava o arquivo, sem alterar a
base. Foi corrigido, e a planilha simulada dos testes agora repete esse defeito (108 testes aprovados).
