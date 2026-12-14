---
name: conviso-pmo-vendor-assessment
description: Cria na Conviso Platform (via MCP da Conviso) o cronograma completo de Vendor Assessment de um sistema de fornecedor (10 projetos, pacotes P/M/G/GG, datas calculadas). Use ao criar cronograma/projetos de Vendor Assessment ou homologação de sistema.
---

# Cronograma de Vendor Assessment

Cria os 10 projetos do cronograma de Vendor Assessment de um sistema numa company (cooperativa) da Conviso Platform. Todos os pacotes têm as mesmas etapas e os mesmos prazos; muda só a quantidade de horas.

## 1. Dados que você precisa pedir

Pergunte tudo o que faltar **numa única mensagem**:
- **Company ID** (ex.: 123)
- **Nome do sistema** (ex.: Sistema de Pagamentos)
- **Pacote**: P, M, G ou GG
- **Data de entrada do deal no HubSpot**: é o início do KickOff. O usuário informa; não deduza.
- **Contratante**: a organização que contrata o Vendor Assessment dos sistemas dos seus fornecedores (vai no goal do pentest).
- **E-mail do PMO** que fica alocado no KickOff (o e-mail cadastrado na Conviso Platform).
- **Número do deal no HubSpot**: vira tag em todos os projetos e serve para buscar o escopo do pentest.
- **Pentest**, se não der para tirar do escopo do deal (ver seção 2):
  - **Type of Penetration Testing**: AI, API, Cloud, Mobile, Network (Infra), PCI, Physical, Web ou Wireless
  - **Penetration Testing Approach** (modalidade): Black Box, Gray Box ou White Box

## 2. Escopo do pentest (HubSpot)

1. Se o HubSpot estiver conectado, busque o deal pelo número (`get_crm_objects`, objectType `DEAL`, objectIds `[número]`, properties `["dealname", "escopo"]`). O escopo fica na aba Visão geral, no campo **Escopo** (propriedade `escopo`). Mostre o nome do deal para o usuário confirmar que é o certo.
2. Se o escopo citar o tipo de teste ou a modalidade (ex.: "aplicação web", "Gray Box"), **sugira** esses valores e peça confirmação. Se não citar, pergunte. Nunca assuma sem confirmar.
3. Se o HubSpot não estiver conectado, o deal não for encontrado ou o campo estiver vazio, peça: *"Me informe o escopo do pentest."* Se ainda não houver escopo, o projeto é criado com "A adicionar" e o PMO completa depois.
4. Salve o escopo num arquivo (ex.: `escopo_pentest.txt`). Texto puro vira HTML com quebras de linha automaticamente.

## 3. Preparação

1. Busque a company (`get_company_info` ou `get_companies`) para obter o nome da cooperativa. O label vem como "123 - Cooperativa Exemplo"; o nome é o trecho depois do código e do " - " → **Cooperativa Exemplo**.
2. Verifique se o cronograma já existe: `get_projects(company_id, tags=[sistema])` e `get_projects(company_id, tags=["<número do deal>"])`. Se já houver projetos, **pare** e pergunte antes de criar qualquer coisa, para não duplicar.

## 4. Calcular o cronograma

Rode o script `scripts/vendor_assessment_schedule.py`:

```
python3 scripts/vendor_assessment_schedule.py --inicio AAAA-MM-DD --pacote M --sistema "Exemplo" \
  --cooperativa "Cooperativa Exemplo" --contratante "Contratante Exemplo" --company-id 123 --deal 12345678 \
  --pmo-email pmo@exemplo.com --tipo-pentest web --modalidade "Gray Box" [--escopo-pentest escopo_pentest.txt]
```

Tipos aceitos em `--tipo-pentest`: `web`, `network` (ou `infra`), `api`, `mobile`, `cloud`, `pci`, `ai`, `physical`, `wireless`.

`--pmo-email` é quem fica alocado no KickOff. Pergunte qual e-mail usar se não foi informado.

A saída em JSON traz `tabela_conferencia`, `avisos` e `projetos` (cada um com o payload pronto em `create_project`). Se não for possível executar código, calcule à mão seguindo as regras da seção 7.

## 5. Confirmar antes de criar

Mostre ao usuário a `tabela_conferencia` (projeto, início, fim, horas, tags, feriados pulados), além da company, do pacote, do tipo e da modalidade do pentest, um resumo do escopo e eventuais `avisos`. **Só crie depois do "ok" explícito.**

## 6. Criar e conferir

1. Crie os projetos **na ordem**, um `create_project` por item, passando exatamente os campos de `projetos[i].create_project`: `company_id`, `type_id`, `label`, `goal`, `scope`, `start_date`, `end_date`, `requirement_ids` e `extra` (com `estimatedHours`, `tags` e, no KickOff, `allocatedPortalUserEmails`).
   - Há dois servidores do MCP da Conviso (`Conviso_MCP_Server` e `conviso-mcp` local). Se um falhar, use o outro.
   - Não vincule assets e não aloque ninguém além do PMO no KickOff: isso é responsabilidade do tech lead e do pentester.
2. Se algum projeto falhar, pare, informe qual falhou e por quê, e não recrie os que já foram criados.
3. No fim, liste os projetos com `get_projects(company_id, tags=["<número do deal>"])` e confira se são 10, com as datas, as horas e os tipos esperados: todos `vendor_assessment`, exceto o pentest, que deve ter o tipo de Penetration Testing escolhido (ex.: `web_penetration_testing`).
4. Responda com uma tabela final: ID, nome, datas, horas e link (`create_project_url`).
5. **Avise sempre:** o campo **Penetration Testing Approach** (Black/Gray/White Box) não pode ser preenchido pela API. A modalidade fica no nome e no goal do pentest, mas o usuário precisa selecionar o Approach manualmente na plataforma, no projeto de pentest (mande o link dele).

## 7. Regras do cronograma (referência)

**Feriados** (sempre pulados): os nacionais (01/01, 21/04, 01/05, 07/09, 12/10, 02/11, 15/11, 20/11, 25/12), mais Carnaval (segunda e terça), Quarta-feira de Cinzas, Corpus Christi, **24/12 e 31/12**.
**São dias trabalhados**: a sexta-feira antes do Carnaval e a **Sexta-feira Santa**.

**Etapas em dias corridos** (todas, exceto o pentest):
- O dia de início conta (7 dias começando no dia 1 → termina no dia 7).
- Fim de semana conta como dia corrido. Feriado em dia de semana **não conta** e empurra o fim um dia para frente. Feriado que cai em fim de semana não empurra nada.
- Se o **início** cair em fim de semana ou feriado → passa para o próximo dia útil.
- Se o **fim** cair em fim de semana (ou feriado) → volta para o dia útil anterior.
- Cada etapa começa no dia útil seguinte ao fim da anterior.

**Pentest** (dias úteis):
- Conta 8h por dia útil, pulando fins de semana e feriados. Dias = arredondar para cima ((horas de pentest + 6h de requisitos) ÷ 8).
- Termina **2 dias úteis antes** do fim do Envio de Evidências (envio termina na sexta → pentest termina na quarta). A data de início é calculada de trás para frente.
- O campo de horas recebe a soma (pentest + 6h). O Scope traz o escopo e detalha as duas parcelas de horas.

**Sequência**: KickOff (7) → Envio ASVS e Envio Infra em paralelo (30) → Pentest dentro do envio → Análise (10) → Apresentação (7) → Reenvio (60) → Reanálise (7) → Relatório Final (7) → Apresentação Final (7).

## 8. Modelo das etapas

Nome do projeto: `Sistema {X} :: {Etapa}`. O pentest fica `Sistema {X} :: Pentest {Tipo} - {Modalidade}` (ex.: Sistema Exemplo :: Pentest Web - Gray Box).

Tags (tudo minúsculo nas tags fixas):
- `{X}` (nome do sistema) e o **número do deal** (só o número, sem prefixo) em **todos** os projetos;
- `offsec` também no pentest;
- `cliente` também em Envio de Evidências ASVS, Envio de Evidências Infra e Reenvio de Evidências e Correção de Vulnerabilidades.

Scope padrão: `Processo de Vendor Assessment da {Cooperativa} - Sistema {X}.` No pentest, o scope é o escopo do deal mais as horas.

**Tipo do projeto:**
- Todas as etapas, exceto o pentest: Project Type **Assessment** → Type of assessment **Vendor Assessment** (`type_id` 34).
- Pentest: Project Type **Penetration Testing** → Type of Penetration Testing escolhido: Web 14 · Network/Infra 13 · API 36 · Mobile 15 · Cloud 47 · PCI 42 · AI 38 · Physical 49 · Wireless 48. O **Approach** é selecionado manualmente na plataforma (seção 6).

| # | Etapa | Tipo (type_id) | Requirement | Tags extras | Dias | P | M | G | GG |
|---|---|---|---|---|---|---|---|---|---|
| 1 | KickOff (alocar PMO) | Vendor Assessment (34) | 1557 PMO :: Kick-Off | — | 7 corridos | 1 | 1 | 1 | 1 |
| 2 | Envio de Evidências ASVS | Vendor Assessment (34) | 2126 Vendor Assessment - ASVS | cliente | 30 corridos | 1 | 1 | 1 | 1 |
| 3 | Envio de Evidências Infra | Vendor Assessment (34) | 1070 Homologação de Sistemas - Controles de Ambiente | cliente | 30 corridos | 1 | 1 | 1 | 1 |
| 4 | Pentest {Tipo} - {Modalidade} | Penetration Testing (conforme o tipo) | 450 [PT] Teste de Intrusão em Aplicações Web | offsec | úteis | 24+6 | 36+6 | 50+6 | 70+6 |
| 5 | Análise de Evidências & Desenvolvimento de Relatório [1] | Vendor Assessment (34) | — | — | 10 corridos | 10 | 14 | 16 | 26 |
| 6 | Apresentação do Relatório | Vendor Assessment (34) | — | — | 7 corridos | 1 | 1 | 1 | 1 |
| 7 | Reenvio de Evidências e Correção de Vulnerabilidades | Vendor Assessment (34) | — | cliente | 60 corridos | 1 | 1 | 1 | 1 |
| 8 | Reanálise de Evidências e Reteste | Vendor Assessment (34) | — | — | 7 corridos | 8 | 24 | 28 | 30 |
| 9 | Desenvolvimento de Relatório Final | Vendor Assessment (34) | — | — | 7 corridos | 4 | 16 | 20 | 28 |
| 10 | Apresentação do Relatório Final | Vendor Assessment (34) | — | — | 7 corridos | 1 | 1 | 1 | 1 |

Todos os projetos levam também a tag com o número do deal. Os goals de cada etapa estão no bloco `CFG` do script. Se mudar horas, textos, tipos, tags ou requirements, atualize a tabela e o `CFG`.


