---
name: conviso-pmo-pci-dss-audit
description: Cria na Conviso Platform (via MCP da Conviso) o cronograma completo de Auditoria PCI-DSS (Certification): 11 ou 12 projetos Audit, modelos de 84h a 140h, datas em dias úteis. Use ao criar cronograma/projetos de auditoria PCI-DSS.
---

# Cronograma de Auditoria PCI-DSS

Cria os projetos do cronograma de Auditoria PCI-DSS de um cliente na Conviso Platform. Todos os modelos têm as mesmas etapas e as mesmas durações; muda só a distribuição de horas. O modelo de 124h pode ou não ter visita presencial (Análise do Ambiente Físico).

## 1. Dados que você precisa pedir

Obrigatórios (pergunte o que faltar, numa única pergunta):
- **Company ID**
- **Modelo de horas**: 124h com visita presencial, 124h, 140h, 128h, 111h ou 84h
- **Data de início** (dia do KickOff). Não há regra de prazo a partir do deal; o PMO escolhe a data conforme disponibilidade e urgência do cliente.
- **Ano da auditoria** (vai no scope e nas tags). Se não for informado, **pergunte**; não deduza.
- **Número do deal no HubSpot** (vira tag em todos os projetos, só o número, sem prefixo).

Opcional:
- **Alguém para alocar no KickOff**. Por padrão ninguém é alocado em nenhum projeto; só aloque se quem pediu disser quem.

Se pedirem visita presencial num modelo que não seja 124h, avise que só existe modelo de horas com visita para 124h e pergunte como distribuir as horas antes de seguir.

## 2. Preparação

1. Busque a company (`get_company_info` ou `get_companies`) para obter o nome do cliente. Use o label da company; se vier com código na frente (ex.: "718 - Cliente X"), use só o nome. Confirme o nome com o usuário se houver dúvida.
2. Se o HubSpot estiver conectado, você pode buscar o deal pelo número (`get_crm_objects`, objectType `DEAL`, objectIds `[número]`, properties `["dealname"]`) e mostrar o nome para o usuário confirmar que é o deal certo.
3. Verifique se o cronograma já existe: `get_projects(company_id, tags=["pci-dss_{ano}"])` e `get_projects(company_id, tags=["<número do deal>"])`. Se já houver projetos, **pare** e pergunte antes de criar qualquer coisa.

## 3. Calcular o cronograma

Rode o script `scripts/pci_dss_audit_schedule.py`:

```
python3 scripts/pci_dss_audit_schedule.py --inicio AAAA-MM-DD --modelo 124V --cliente "Cliente Exemplo" --ano 2027 --company-id 123 \
  --deal 12345678 [--alocar-kickoff email]
```

Modelos: `124V` (124h com visita), `124`, `140`, `128`, `111`, `84`.

A saída em JSON traz `tabela_conferencia`, `soma_horas`, `avisos` e `projetos` (cada um com o payload pronto em `create_project`). Se não for possível executar código, calcule à mão seguindo as regras da seção 6.

## 4. Confirmar antes de criar

Mostre ao usuário a `tabela_conferencia` (projeto, início, fim, horas, tags, feriados no período e o mini-cronograma da fase final), além da company, do cliente, do ano, do deal, do modelo e de eventuais `avisos`. **Só crie depois do "ok" explícito.**

## 5. Criar e conferir

1. Crie os projetos **na ordem**, um `create_project` por item, passando exatamente os campos de `projetos[i].create_project`: `company_id`, `type_id` (sempre 41 = Audit), `label`, `goal`, `scope`, `start_date`, `end_date`, `requirement_ids` e `extra` (com `estimatedHours`, `tags` e, só se pedido, `allocatedPortalUserEmails`).
   - Há dois servidores do MCP da Conviso (`Conviso_MCP_Server` e `conviso-mcp` local). Se um falhar, use o outro.
   - Não vincule assets e não aloque ninguém, a menos que peçam.
2. Se algum projeto falhar, pare, informe qual falhou e por quê, e não recrie os que já foram criados.
3. No fim, liste com `get_projects(company_id, tags=["<número do deal>"])` e confira: 11 projetos (ou 12 com visita), todos do tipo `audit`, com as datas e as horas esperadas.
4. Responda com uma tabela final: ID, nome, datas, horas e link (`create_project_url`).

## 6. Regras do cronograma (referência)

**Tudo em dias úteis**: pula fins de semana e feriados. O dia de início conta. Se um início cair em fim de semana ou feriado, vai para o próximo dia útil.

**Feriados**: os nacionais (01/01, 21/04, 01/05, 07/09, 12/10, 02/11, 15/11, 20/11, 25/12), mais Carnaval (segunda e terça), Quarta-feira de Cinzas, Corpus Christi, **24/12 e 31/12**.
**São dias trabalhados**: a sexta-feira antes do Carnaval e a **Sexta-feira Santa**.

**Sequência** (padrão Cliente Exemplo):

| Etapa | Dias úteis | Quando começa |
|---|---|---|
| KickOff Auditoria PCI-DSS | 1 | Data informada |
| Envio de Evidências Altas | 5 | Dia útil seguinte ao KickOff |
| Envio de Evidências Médias e Baixas | 10 | Junto com Altas |
| Análise de Escopo e Evidências | 20 | Dia útil seguinte ao fim de Altas |
| Entrevistas | 2 | Dentro da Análise, terminando 1 dia útil antes do fim dela |
| Análise do Ambiente Físico (só 124h com visita) | 2 | Logo após as Entrevistas, em **2 dias úteis seguidos**, sem fim de semana ou feriado no meio. Ex.: Entrevistas terminam na quinta → visita na segunda e terça seguintes |
| Reenvio de Evidências | 5 | Dia útil seguinte ao fim da Análise (mesmo que a visita ainda esteja acontecendo) |
| Reanálise de Evidências | 5 | Após o Reenvio |
| Desenvolvimento de Documentação (RoC e AoC) | 10 | Em sequência |
| Q.A. Sobre a Documentação (RoC e AoC) | 8 | Em sequência |
| Correção de Apontamentos pós Q.A. | 2 | Em sequência |
| Q.A. do Cliente sobre o AoC + Assinatura do AoC e Entrega do RoC | 4 | Em sequência |

**Fase final**: os 2 primeiros dias úteis são o Q.A. do cliente sobre o AoC (draft disponibilizado no requirement); os 2 últimos são a assinatura do AoC; a entrega do RoC é no último dia. Esse mini-cronograma vai no goal do projeto, com as datas.

## 7. Modelo das etapas

- **Project Type**: sempre **Audit** (`type_id` 41) em todos os projetos.
- **Nome**: exatamente o nome da etapa, sem ano e sem prefixo.
- **Scope**: `Auditoria PCI-DSS da {Cliente} para o ano de {ano}.`
- **Tags** (em todos os projetos): `pci-dss_{ano}`, `{cliente}_{ano}` e o **número do deal**. O cliente vai em minúsculas, sem acentos, com espaços trocados por `_` (ex.: `cliente_exemplo_2027`). Os projetos de Envio de Evidências Altas, Envio de Evidências Médias e Baixas e Reenvio de Evidências levam também a tag `cliente`.

| Etapa | Requirements | 124h c/ visita | 124h | 140h | 128h | 111h | 84h |
|---|---|---|---|---|---|---|---|
| KickOff Auditoria PCI-DSS | 1557 | 1 | 1 | 1 | 1 | 1 | 1 |
| Envio de Evidências Altas* | 1564 | 1 | 1 | 1 | 1 | 1 | 1 |
| Envio de Evidências Médias e Baixas* | 1570, 1571 | 1 | 1 | 1 | 1 | 1 | 1 |
| Análise de Escopo e Evidências | 1921 | 28 | 28 | 30 | 28 | 28 | 17 |
| Entrevistas | 1726 | 10 | 10 | 10 | 10 | 10 | 10 |
| Análise do Ambiente Físico | 1569 | 13 | — | — | — | — | — |
| Reenvio de Evidências* | 2156 | 1 | 1 | 1 | 1 | 1 | 1 |
| Reanálise de Evidências | 2157 | 16 | 16 | 24 | 16 | 13 | 13 |
| Desenvolvimento de Documentação (RoC e AoC) | 1920 | 29 | 32 | 36 | 35 | 29 | 20 |
| Q.A. Sobre a Documentação (RoC e AoC) | 2284 | 24 | 34 | 36 | 35 | 27 | 20 |
| Correção de Apontamentos pós Q.A. | 3155 | 2 | 2 | 2 | 2 | 2 | 2 |
| Q.A. do Cliente sobre o AoC + Assinatura do AoC e Entrega do RoC | 1922 | 1 | 1 | 1 | 1 | 1 | 1 |

\* As horas dessas três etapas vão no projeto, mas **não entram na soma** do modelo. O script confere se a soma das demais dá o total do modelo.

Os goals de cada etapa estão no script. Se mudar horas, textos ou requirements, atualize a tabela e o script.


