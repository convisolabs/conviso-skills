#!/usr/bin/env python3
"""Gera o cronograma de Vendor Assessment pronto para o create_project do MCP da Conviso.

Uso:
  python3 scripts/vendor_assessment_schedule.py --inicio 2026-11-09 --pacote M --sistema "Exemplo" \
      --cooperativa "Cooperativa Exemplo" --contratante "Contratante Exemplo" --company-id 123 --deal 12345678 \
      --pmo-email pmo@exemplo.com \
      --tipo-pentest web --modalidade "Gray Box" [--escopo-pentest escopo.txt]

Saída: JSON (stdout) com a lista de projetos na ordem de criação e uma tabela de conferência.
"""
import argparse
import datetime as dt
import html
import json
import math
import re
import sys

# Dados do modelo (mantidos em sincronia com a tabela da skill)
# type_id 34 = Assessment > Vendor Assessment. O pentest usa o type_id de Penetration Testing (TIPOS_PENTEST).
CFG = json.loads(r"""{
 "horas_preenchimento_requisitos_pentest": 6,
 "horas_por_dia_util": 8,
 "pacotes": ["P", "M", "G", "GG"],
 "etapas": [
  {"chave": "kickoff", "nome": "KickOff", "type_id": 34, "requirement_ids": [1557], "dias_corridos": 7,
   "horas": {"P": 1, "M": 1, "G": 1, "GG": 1}, "alocar_pmo": true,
   "goal": "O processo de Vendor Assessment avalia tecnicamente e regularmente fornecedores que lidam com dados ou impactam aplicações e APIs críticas. Inclui testes técnicos, análise de processos e verificação de conformidade para identificar vulnerabilidades e riscos."},
  {"chave": "envio_asvs", "nome": "Envio de Evidências ASVS", "type_id": 34, "requirement_ids": [2126], "dias_corridos": 30, "tags_extras": ["cliente"],
   "horas": {"P": 1, "M": 1, "G": 1, "GG": 1},
   "goal": "Período destinado ao envio, por parte da cooperativa e fornecedor do sistema, das evidências de ASVS."},
  {"chave": "envio_infra", "nome": "Envio de Evidências Infra", "type_id": 34, "requirement_ids": [1070], "dias_corridos": 30, "tags_extras": ["cliente"],
   "horas": {"P": 1, "M": 1, "G": 1, "GG": 1},
   "goal": "Período destinado ao envio, por parte da cooperativa e fornecedor do sistema, das evidências de Infraestrutura."},
  {"chave": "pentest", "requirement_ids": [450], "tags_extras": ["offsec"],
   "horas_pentest": {"P": 24, "M": 36, "G": 50, "GG": 70},
   "goal": "Período destinado à execução de testes de intrusão ({tipo}) no sistema {sistema} utilizado pela {contratante}, na modalidade {modalidade}, para identificar vulnerabilidades e avaliar os mecanismos de autenticação, autorização e segregação de dados."},
  {"chave": "analise", "nome": "Análise de Evidências & Desenvolvimento de Relatório [1]", "type_id": 34, "requirement_ids": [], "dias_corridos": 10,
   "horas": {"P": 10, "M": 14, "G": 16, "GG": 26},
   "goal": "Com base nas evidências recebidas e do Pentest, o parceiro homologador analisa as evidências e elabora um relatório com os pontos de vulnerabilidades encontrados e sugestões de como resolvê-las."},
  {"chave": "apresentacao", "nome": "Apresentação do Relatório", "type_id": 34, "requirement_ids": [], "dias_corridos": 7,
   "horas": {"P": 1, "M": 1, "G": 1, "GG": 1},
   "goal": "Agenda entre parceiro homologador, cooperativa e fornecedora do sistema, onde o relatório elaborado pelo homologador é apresentado."},
  {"chave": "reenvio", "nome": "Reenvio de Evidências e Correção de Vulnerabilidades", "type_id": 34, "requirement_ids": [], "dias_corridos": 60, "tags_extras": ["cliente"],
   "horas": {"P": 1, "M": 1, "G": 1, "GG": 1},
   "goal": "Período reservado para a cooperativa e o fornecedor do sistema realizarem a correção dos apontamentos identificados durante a avaliação inicial, incluindo o <u>reenvio de todas as evidências classificadas com o status Not According</u> pelo homologador, bem como a <u>correção de todas as vulnerabilidades</u> identificadas durante a execução do Pentest."},
  {"chave": "reanalise", "nome": "Reanálise de Evidências e Reteste", "type_id": 34, "requirement_ids": [], "dias_corridos": 7,
   "horas": {"P": 8, "M": 24, "G": 28, "GG": 30},
   "goal": "Período reservado para a <u>análise das evidências reenviadas pelo cliente</u> após os apontamentos realizados pelo homologador, contemplando a validação das evidências anteriormente classificadas como Not According, bem como a <u>execução dos retestes das vulnerabilidades</u> identificadas durante o Pentest e posteriormente corrigidas."},
  {"chave": "relatorio_final", "nome": "Desenvolvimento de Relatório Final", "type_id": 34, "requirement_ids": [], "dias_corridos": 7,
   "horas": {"P": 4, "M": 16, "G": 20, "GG": 28},
   "goal": "Com base no resultado da análise de evidências e reteste, o parceiro homologador elabora um relatório final."},
  {"chave": "apresentacao_final", "nome": "Apresentação do Relatório Final", "type_id": 34, "requirement_ids": [], "dias_corridos": 7,
   "horas": {"P": 1, "M": 1, "G": 1, "GG": 1},
   "goal": "Apresentação do resultado da homologação para a cooperativa e fornecedor."}
 ]
}""")

# Project Type = Penetration Testing -> Type of Penetration Testing
TIPOS_PENTEST = {
    "web":      {"type_id": 14, "nome": "Web",      "plataforma": "Web Penetration Testing"},
    "network":  {"type_id": 13, "nome": "Infra",    "plataforma": "Network Penetration Testing"},
    "api":      {"type_id": 36, "nome": "API",      "plataforma": "API Penetration Testing"},
    "mobile":   {"type_id": 15, "nome": "Mobile",   "plataforma": "Mobile Penetration Testing"},
    "cloud":    {"type_id": 47, "nome": "Cloud",    "plataforma": "Cloud Penetration Testing"},
    "pci":      {"type_id": 42, "nome": "PCI",      "plataforma": "PCI Penetration Testing"},
    "ai":       {"type_id": 38, "nome": "IA",       "plataforma": "AI Penetration Testing"},
    "physical": {"type_id": 49, "nome": "Físico",   "plataforma": "Physical Penetration Testing"},
    "wireless": {"type_id": 48, "nome": "Wireless", "plataforma": "Wireless Penetration Testing"},
}
APELIDOS = {"infra": "network", "rede": "network", "ia": "ai", "fisico": "physical", "físico": "physical"}
MODALIDADES = {"black box": "Black Box", "gray box": "Gray Box", "grey box": "Gray Box", "white box": "White Box"}
UM = dt.timedelta(days=1)


# ---------- feriados ----------
def pascoa(ano):
    a = ano % 19; b = ano // 100; c = ano % 100
    d = b // 4; e = b % 4; f = (b + 8) // 25; g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i = c // 4; k = c % 4
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    mes = (h + l - 7 * m + 114) // 31
    dia = ((h + l - 7 * m + 114) % 31) + 1
    return dt.date(ano, mes, dia)


_cache = {}
def feriados(ano):
    """Sexta-feira Santa e a sexta antes do Carnaval são dias trabalhados."""
    if ano not in _cache:
        p = pascoa(ano)
        fixos = [(1, 1, "Confraternização Universal"), (4, 21, "Tiradentes"), (5, 1, "Dia do Trabalho"),
                 (9, 7, "Independência"), (10, 12, "N. Sra. Aparecida"), (11, 2, "Finados"),
                 (11, 15, "Proclamação da República"), (11, 20, "Consciência Negra"),
                 (12, 24, "Véspera de Natal"), (12, 25, "Natal"), (12, 31, "Véspera de Ano Novo")]
        f = {dt.date(ano, m, d): n for m, d, n in fixos}
        f[p - dt.timedelta(days=48)] = "Carnaval (segunda)"
        f[p - dt.timedelta(days=47)] = "Carnaval (terça)"
        f[p - dt.timedelta(days=46)] = "Quarta-feira de Cinzas"
        f[p + dt.timedelta(days=60)] = "Corpus Christi"
        _cache[ano] = f
    return _cache[ano]


def eh_feriado(d):
    return d in feriados(d.year)


def eh_util(d):
    return d.weekday() < 5 and not eh_feriado(d)


def proximo_util(d):
    while not eh_util(d):
        d += UM
    return d


def anterior_util(d):
    while not eh_util(d):
        d -= UM
    return d


# ---------- regras ----------
def etapa_corrida(inicio, dias):
    """Dias corridos com o início incluso. Fim de semana conta; feriado em dia de semana não conta
    (empurra o fim). Se o fim cair em fim de semana, volta para o dia útil anterior."""
    inicio = proximo_util(inicio)
    d, contados = inicio, 0
    while True:
        if not (d.weekday() < 5 and eh_feriado(d)):
            contados += 1
            if contados == dias:
                break
        d += UM
    return inicio, anterior_util(d)


def pentest(fim_envio, horas):
    """Pentest em dias úteis de 8h; termina 2 dias úteis antes do fim do envio de evidências."""
    fim, k = fim_envio, 0
    while k < 2:
        fim -= UM
        if eh_util(fim):
            k += 1
    dias = math.ceil(horas / 8)
    ini, c = fim, 1
    while c < dias:
        ini -= UM
        if eh_util(ini):
            c += 1
    return ini, fim, dias


def feriados_no_periodo(a, b):
    out, d = [], a
    while d <= b:
        if eh_feriado(d):
            out.append(f"{d:%d/%m} {feriados(d.year)[d]}")
        d += UM
    return out


def escopo_html(txt):
    """Texto puro vira HTML com quebras de linha; HTML é mantido."""
    t = txt.strip()
    if not t:
        return "A adicionar."
    if re.search(r"</?(div|br|p|ul|ol|li|b|strong|span|i|u)\b", t, re.I):
        return t
    return "<br>".join(html.escape(l) for l in t.splitlines())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--inicio", required=True, help="Data de entrada do deal (início do KickOff), YYYY-MM-DD")
    ap.add_argument("--pacote", required=True, choices=["P", "M", "G", "GG"])
    ap.add_argument("--sistema", required=True)
    ap.add_argument("--cooperativa", required=True, help='Ex.: "Cooperativa Exemplo"')
    ap.add_argument("--contratante", required=True, help="Organização que contrata o Vendor Assessment (vai no goal do pentest)")
    ap.add_argument("--company-id", required=True, type=int)
    ap.add_argument("--deal", required=True, help="Número do deal no HubSpot (vira tag em todos os projetos)")
    ap.add_argument("--tipo-pentest", required=True, help="web, network/infra, api, mobile, cloud, pci, ai, physical, wireless")
    ap.add_argument("--modalidade", required=True, help='"Black Box", "Gray Box" ou "White Box"')
    ap.add_argument("--escopo-pentest", default="", help="Arquivo com o escopo do pentest (texto ou HTML)")
    ap.add_argument("--pmo-email", required=True, help="E-mail do PMO a alocar no KickOff")
    a = ap.parse_args()

    tipo = APELIDOS.get(a.tipo_pentest.strip().lower(), a.tipo_pentest.strip().lower())
    if tipo not in TIPOS_PENTEST:
        sys.exit(f"Tipo de pentest desconhecido: {a.tipo_pentest}. Use: {', '.join(TIPOS_PENTEST)}")
    T = TIPOS_PENTEST[tipo]
    mod = MODALIDADES.get(a.modalidade.strip().lower())
    if not mod:
        sys.exit(f"Modalidade inválida: {a.modalidade}. Use Black Box, Gray Box ou White Box")

    cfg = CFG
    E = {e["chave"]: e for e in cfg["etapas"]}
    pac, sis, deal = a.pacote, a.sistema.strip(), a.deal.strip()
    escopo_padrao = f"Processo de Vendor Assessment da {a.cooperativa.strip()} - Sistema {sis}."
    pmo = a.pmo_email.strip()

    datas = {}
    datas["kickoff"] = etapa_corrida(dt.date.fromisoformat(a.inicio), 7)
    ini_env = datas["kickoff"][1] + UM
    datas["envio_asvs"] = etapa_corrida(ini_env, E["envio_asvs"]["dias_corridos"])
    datas["envio_infra"] = etapa_corrida(ini_env, E["envio_infra"]["dias_corridos"])
    h_pt = E["pentest"]["horas_pentest"][pac]
    h_req = cfg["horas_preenchimento_requisitos_pentest"]
    pi, pf, pdias = pentest(datas["envio_asvs"][1], h_pt + h_req)
    datas["pentest"] = (pi, pf)
    anterior = datas["envio_asvs"][1]
    for ch in ["analise", "apresentacao", "reenvio", "reanalise", "relatorio_final", "apresentacao_final"]:
        datas[ch] = etapa_corrida(anterior + UM, E[ch]["dias_corridos"])
        anterior = datas[ch][1]

    avisos = ["O campo Penetration Testing Approach não é preenchido pela API: selecione "
              f"{mod} manualmente no projeto de pentest na plataforma."]
    if pi < datas["envio_asvs"][0]:
        avisos.append("O pentest começaria antes do início do envio de evidências. Revise com o PMO.")

    escopo_pt = ""
    if a.escopo_pentest:
        escopo_pt = open(a.escopo_pentest, encoding="utf-8").read()

    projetos = []
    for e in cfg["etapas"]:
        ch = e["chave"]
        ini, fim = datas[ch]
        tags = [sis] + e.get("tags_extras", []) + [deal]
        if ch == "pentest":
            type_id = T["type_id"]
            nome = f"Pentest {T['nome']} - {mod}"
            goal = e["goal"].format(tipo=T["plataforma"], sistema=sis, modalidade=mod, contratante=a.contratante.strip())
            scope = (f"<div><b>ESCOPO</b></div><div>{escopo_html(escopo_pt)}</div><div><br></div>"
                     f"<div><b>HORAS</b></div><div>{h_pt} horas de pentest</div>"
                     f"<div>{h_req} horas de preenchimento dos requisitos de pentest</div>")
            horas = h_pt + h_req
        else:
            type_id = e["type_id"]
            nome = e["nome"]
            goal = e["goal"]
            scope = escopo_padrao
            horas = e["horas"][pac]
        extra = {"estimatedHours": str(horas), "tags": tags}
        if e.get("alocar_pmo"):
            extra["allocatedPortalUserEmails"] = [pmo]
        projetos.append({
            "etapa": ch,
            "create_project": {
                "company_id": a.company_id,
                "type_id": type_id,
                "label": f"Sistema {sis} :: {nome}",
                "goal": goal,
                "scope": scope,
                "start_date": ini.isoformat(),
                "end_date": fim.isoformat(),
                "requirement_ids": e["requirement_ids"],
                "extra": extra,
            },
            "feriados_no_periodo": feriados_no_periodo(ini, fim),
        })

    dias_semana = ["seg", "ter", "qua", "qui", "sex", "sáb", "dom"]
    linhas = ["| # | Projeto | Início | Fim | Horas | Tags | Feriados pulados |", "|---|---|---|---|---|---|---|"]
    for i, p in enumerate(projetos, 1):
        c = p["create_project"]
        di, df = dt.date.fromisoformat(c["start_date"]), dt.date.fromisoformat(c["end_date"])
        linhas.append(f"| {i} | {c['label']} | {di:%d/%m/%Y} ({dias_semana[di.weekday()]}) | "
                      f"{df:%d/%m/%Y} ({dias_semana[df.weekday()]}) | {c['extra']['estimatedHours']} | "
                      f"{', '.join(c['extra']['tags'])} | {', '.join(p['feriados_no_periodo']) or '—'} |")

    json.dump({"pacote": pac, "sistema": sis, "pentest_tipo": T["plataforma"], "pentest_modalidade": mod,
               "pentest_dias_uteis": pdias, "avisos": avisos,
               "tabela_conferencia": "\n".join(linhas), "projetos": projetos},
              sys.stdout, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    main()
