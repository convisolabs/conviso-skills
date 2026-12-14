---
name: conviso-pmo-appsec-gap-analysis
description: Cria na Conviso Platform (via MCP da Conviso) os 2 projetos de Gap Analysis de AppSec (KickOff & Scope Statement + Execução), com escopo e horas do deal do HubSpot, datas em dias úteis e tags. Use ao pedirem para criar projeto de Gap Analysis.
---

# Gap Analysis de AppSec

Cria os 2 projetos do Gap Analysis de AppSec numa company da Conviso Platform:

1. **KickOff & Scope Statement**: 5 dias úteis, 1 hora.
2. **Execução do Gap Analysis**: 10 dias úteis (as horas contratadas, mais tempo para as entrevistas), começa no dia útil seguinte ao fim do KickOff.

## 1. Coletar as informações (uma rodada só)

Veja o que a pessoa já informou e pergunte **tudo o que faltar numa única mensagem**:

- **Company ID**
- **Número do deal no HubSpot** (vira tag e serve para buscar escopo e horas)
- **Data de início** do KickOff & Scope Statement (sempre perguntar; não deduza)
- **Quer alocar alguém em algum dos projetos?** Se sim, peça o e-mail que a pessoa tem cadastrado na Conviso Platform e em qual projeto. **Nunca aloque ninguém automaticamente.**

## 2. Escopo e horas (HubSpot)

1. Busque o deal: `get_crm_objects`, objectType `DEAL`, objectIds `[número]`, properties `["dealname", "escopo"]`. O escopo fica na aba Visão geral, no campo **Escopo** (propriedade `escopo`). Mostre o nome do deal para a pessoa confirmar que é o certo.
2. **Horas da Execução**, nesta ordem:
   - procure as horas no texto do escopo (ex.: "40 horas", "40h");
   - se não houver, busque os **itens de linha** do deal: `search_crm_objects`, objectType `LINE_ITEM`, filterGroups `[{"associatedWith": [{"objectType": "deals", "operator": "EQUAL", "objectIdValues": [número]}]}]`, properties `["name", "quantity"]`. O item do Gap Analysis vem com as horas no nome (ex.: "Gap Analysis (AppSec) | 40h");
   - se não achar em nenhum dos dois, **pergunte** — a pessoa precisa ir atrás da informação.
   - **Sempre confirme as horas** com a pessoa antes de seguir, dizendo de onde vieram.
3. Itens de linha que não são Gap Analysis (ex.: Conviso Platform) não viram projeto: ignore.
4. Se o HubSpot não estiver conectado, peça o escopo e as horas. Salve o escopo num arquivo (ex.: `escopo.txt`); texto puro vira HTML com quebras de linha automaticamente.

## 3. Preparação

1. Busque a company (`get_company_info` ou `get_companies`) para pegar o **nome exato dela na Conviso Platform** (vai no Goal e na tag). Se o label vier com código na frente (ex.: "718 - Cliente"), use só o nome.
2. Verifique duplicidade: `get_projects(company_id, tags=["<número do deal>"])`. Se já houver projetos com esse deal, **pare** e pergunte antes de criar.

## 4. Calcular

Rode o script `scripts/gap_analysis_schedule.py`:

```
python3 scripts/gap_analysis_schedule.py --inicio AAAA-MM-DD --company-id 123 --cliente "Cliente Exemplo" --deal 12345678 \
  --horas 40 --escopo escopo.txt [--alocar-kickoff email] [--alocar-execucao email]
```

A saída em JSON traz `tabela_conferencia`, `avisos` e `projetos` (cada um com o payload pronto em `create_project`). Se não for possível executar código, calcule à mão seguindo a seção 6.

## 5. Confirmar, criar e conferir

1. Mostre a `tabela_conferencia` (projeto, horas, dias úteis, datas, requirements, tags, feriados), um resumo do escopo e os `avisos`. **Só crie depois do "ok" explícito.**
2. Crie os 2 projetos na ordem, um `create_project` por item, passando exatamente os campos de `projetos[i].create_project`: `company_id`, `type_id`, `label`, `goal`, `scope`, `start_date`, `end_date`, `requirement_ids` e `extra` (com `estimatedHours`, `tags` e, só se pedido, `allocatedPortalUserEmails`).
   - Há dois servidores do MCP da Conviso (`Conviso_MCP_Server` e `conviso-mcp` local). Se um falhar, use o outro.
   - Não vincule assets.
3. Se algum projeto falhar, pare, diga qual falhou e por quê, e não recrie o que já foi criado.
4. Confira com `get_projects(company_id, tags=["<número do deal>"])`: 2 projetos, tipo `building_appsec_program`, com as datas e horas esperadas.
5. Responda com uma tabela final: ID, nome, datas, horas e link (`create_project_url`).

## 6. Regras

**Datas**
- KickOff & Scope Statement: **5 dias úteis** a partir da data informada (o dia de início conta; se não for dia útil, começa no próximo dia útil).
- Execução do Gap Analysis: **10 dias úteis**, começando no dia útil seguinte ao fim do KickOff.

**Dias não trabalhados**: fins de semana; feriados nacionais (01/01, 21/04, 01/05, 07/09, 12/10, 02/11, 15/11, 20/11, 25/12); segunda e terça de Carnaval; Quarta-feira de Cinzas; Corpus Christi; 24/12 e 31/12.
**São dias trabalhados**: a sexta-feira antes do Carnaval e a Sexta-feira Santa.

**Tags** (iguais nos 2 projetos; quarter e ano pela **data de início do KickOff**):
- quarter: `Q{1-4}/{ano}`, tudo junto (ex.: `Q4/2026`, `Q1/2027`);
- número do deal (só o número, sem prefixo);
- `{cliente}_{ano}`: nome da company em minúsculas, sem acentos, espaços viram `_` (ex.: `cliente_exemplo_2027`);
- `Gap-Analysis_{ano}` (ex.: `Gap-Analysis_2027`).

**Campos de cada projeto**

| Campo | KickOff & Scope Statement | Execução do Gap Analysis |
|---|---|---|
| Project name | `KickOff & Scope Statement` | `Execução do Gap Analysis` |
| Project Type (`type_id`) | Building AppSec Program (43) | Building AppSec Program (43) |
| Requirement Templates | PMO :: Kick-Off (1557) e Scope Statement (1740) | GSMA - Discovery (Gap Analysis) (1604) |
| Goal | `Gap Analysis de AppSec para o cliente {Company}.` | `Execução técnica do projeto de Gap Analysis de AppSec para o cliente {Company}.` |
| Scope and Limitations | Escopo do deal no HubSpot | O mesmo escopo |
| Estimated Project Hours | 1 | Horas contratadas (escopo ou item de linha) |
| Duração | 5 dias úteis | 10 dias úteis |
| Alocação | Ninguém, salvo pedido | Ninguém, salvo pedido |


