#!/usr/bin/env python3
"""Gera o cronograma de Auditoria PCI-DSS pronto para o create_project do MCP da Conviso.

Uso:
  python3 scripts/pci_dss_audit_schedule.py --inicio 2026-11-05 --modelo 124V --cliente "Cliente Exemplo" --ano 2027 --company-id 123 \
      --deal 12345678 [--alocar-kickoff email]

Modelos: 124V (124h com visita presencial), 124, 140, 128, 111, 84.
Saída: JSON (stdout) com os projetos na ordem de criação e uma tabela de conferência.
"""
import argparse
import datetime as dt
import json
import re
import sys
import unicodedata

UM = dt.timedelta(days=1)
TYPE_ID_AUDIT = 41
ETAPAS_FORA_DA_SOMA = {"altas", "medias_baixas", "reenvio"}  # horas vão no projeto, mas não entram na soma do modelo

ETAPAS = [
    {"chave": "kickoff", "nome": "KickOff Auditoria PCI-DSS", "dias_uteis": 1, "requirement_ids": [1557],
     "goal": "A Auditoria PCI DSS (Payment Card Industry Data Security Standard) tem como objetivo validar a conformidade dos ambientes e processos do cliente em relação aos requisitos de segurança estabelecidos pelo padrão PCI DSS.<div><br></div><div>Esse processo é conduzido por auditores qualificados (QSAs - Qualified Security Assessors) e resulta na emissão das documentações oficiais de conformidade: ROC (Report on Compliance) e AOC (Attestation of Compliance).</div>"},
    {"chave": "altas", "nome": "Envio de Evidências Altas", "dias_uteis": 5, "requirement_ids": [1564], "tag_cliente": True,
     "goal": "Período destinado ao envio, por parte do cliente, das evidências classificadas como “Altas”. A classificação refere-se apenas à organização interna do cliente e priorização na preparação das evidências."},
    {"chave": "medias_baixas", "nome": "Envio de Evidências Médias e Baixas", "dias_uteis": 10, "requirement_ids": [1570, 1571], "tag_cliente": True,
     "goal": "Período destinado ao envio, por parte do cliente, das evidências classificadas como “Médias” e “Baixas”. A classificação refere-se apenas à organização interna do cliente e priorização na preparação das evidências."},
    {"chave": "analise", "nome": "Análise de Escopo e Evidências", "dias_uteis": 20, "requirement_ids": [1921],
     "goal": "Processo completo de análise do escopo de avaliação e das evidências recebidas. O QSA e os consultores avaliam a aderência das informações aos requisitos PCI-DSS, verificando possíveis lacunas ou pontos críticos."},
    {"chave": "entrevistas", "nome": "Entrevistas", "dias_uteis": 2, "requirement_ids": [1726],
     "goal": "Dois dias intensivos de entrevistas com o cliente (4 a 5 reuniões por dia), conduzidas pelo QSA e consultores. Servem para esclarecimentos sobre evidências, processos e entendimento técnico do ambiente avaliado."},
    {"chave": "fisico", "nome": "Análise do Ambiente Físico", "dias_uteis": 2, "requirement_ids": [1569], "so_com_visita": True,
     "goal": "Período reservado para avaliação in loco aos ambientes físicos do cliente. Tem como objetivo validar controles físicos, práticas operacionais e a aderência ao PCI-DSS no local."},
    {"chave": "reenvio", "nome": "Reenvio de Evidências", "dias_uteis": 5, "requirement_ids": [2156], "tag_cliente": True,
     "goal": "Período onde o cliente reenvia todas as evidências que já foram analisadas pelo QSA e tiveram algum apontamento para correção ou adição de informações, com status de Not According."},
    {"chave": "reanalise", "nome": "Reanálise de Evidências", "dias_uteis": 5, "requirement_ids": [2157],
     "goal": "Período onde o QSA reanalisa todas as evidências que foram reenviadas pelo cliente após a primeira análise."},
    {"chave": "documentacao", "nome": "Desenvolvimento de Documentação (RoC e AoC)", "dias_uteis": 10, "requirement_ids": [1920],
     "goal": "Fase de desenvolvimento do Report on Compliance (RoC) e Attestation of Compliance (AoC) com base nas evidências analisadas e entrevistas realizadas. O QSA e a equipe preparam a documentação conforme os padrões PCI-DSS."},
    {"chave": "qa", "nome": "Q.A. Sobre a Documentação (RoC e AoC)", "dias_uteis": 8, "requirement_ids": [2284],
     "goal": "Revisão interna de qualidade dos documentos (RoC e AoC) feita pela equipe de QA para garantir consistência, clareza, conformidade com os requisitos e ausência de erros."},
    {"chave": "correcao", "nome": "Correção de Apontamentos pós Q.A.", "dias_uteis": 2, "requirement_ids": [3155],
     "goal": "Período de Correção de Apontamentos pós Q.A. realizado sobre os entregáveis (RoC e AoC)."},
    {"chave": "final", "nome": "Q.A. do Cliente sobre o AoC + Assinatura do AoC e Entrega do RoC", "dias_uteis": 4, "requirement_ids": [1922],
     "goal": "Fase final do projeto, com QA do cliente sobre o AoC, assinatura deste e entrega do RoC finalizado."},
]

# Horas por modelo (ordem: kickoff, altas, medias_baixas, analise, entrevistas, fisico, reenvio, reanalise,
# documentacao, qa, correcao, final). fisico = None quando o modelo não tem visita presencial.
MODELOS = {
    "124V": {"nome": "124h com visita presencial", "total": 124, "horas": [1, 1, 1, 28, 10, 13, 1, 16, 29, 24, 2, 1]},
    "124":  {"nome": "124h", "total": 124, "horas": [1, 1, 1, 28, 10, None, 1, 16, 32, 34, 2, 1]},
    "140":  {"nome": "140h", "total": 140, "horas": [1, 1, 1, 30, 10, None, 1, 24, 36, 36, 2, 1]},
    "128":  {"nome": "128h", "total": 128, "horas": [1, 1, 1, 28, 10, None, 1, 16, 35, 35, 2, 1]},
    "111":  {"nome": "111h", "total": 111, "horas": [1, 1, 1, 28, 10, None, 1, 13, 29, 27, 2, 1]},
    "84":   {"nome": "84h", "total": 84, "horas": [1, 1, 1, 17, 10, None, 1, 13, 20, 20, 2, 1]},
}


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


def uteis(inicio, n):
    """n dias úteis a partir de inicio (incluso, empurrado para o próximo dia útil)."""
    ini = proximo_util(inicio)
    fim, c = ini, 1
    while c < n:
        fim += UM
        if eh_util(fim):
            c += 1
    return ini, fim


def seguinte(d):
    return proximo_util(d + UM)


def feriados_no_periodo(a, b):
    out, d = [], a
    while d <= b:
        if eh_feriado(d):
            out.append(f"{d:%d/%m} {feriados(d.year)[d]}")
        d += UM
    return out


def slug(txt):
    t = unicodedata.normalize("NFKD", txt).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "_", t.lower()).strip("_")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--inicio", required=True, help="Data do KickOff, YYYY-MM-DD")
    ap.add_argument("--modelo", required=True, choices=list(MODELOS))
    ap.add_argument("--cliente", required=True, help='Nome do cliente (da company), ex.: "Cliente Exemplo"')
    ap.add_argument("--ano", required=True, type=int, help="Ano da auditoria (scope e tags)")
    ap.add_argument("--company-id", required=True, type=int)
    ap.add_argument("--deal", required=True, help="Número do deal no HubSpot (vira tag em todos os projetos)")
    ap.add_argument("--alocar-kickoff", default="", help="E-mail a alocar no KickOff (só se pedido)")
    a = ap.parse_args()

    mod = MODELOS[a.modelo]
    horas = dict(zip([e["chave"] for e in ETAPAS], mod["horas"]))
    soma = sum(h for k, h in horas.items() if h is not None and k not in ETAPAS_FORA_DA_SOMA)
    avisos = []
    if soma != mod["total"]:
        avisos.append(f"Soma das horas ({soma}h) diferente do modelo ({mod['total']}h).")
    com_visita = horas["fisico"] is not None

    D = {}
    D["kickoff"] = uteis(dt.date.fromisoformat(a.inicio), 1)
    ini_envio = seguinte(D["kickoff"][1])
    D["altas"] = uteis(ini_envio, 5)
    D["medias_baixas"] = uteis(ini_envio, 10)
    D["analise"] = uteis(seguinte(D["altas"][1]), 20)
    # Entrevistas: 2 dias úteis terminando 1 dia útil antes do fim da Análise
    fim_ent = anterior_util(D["analise"][1] - UM)
    ini_ent = anterior_util(fim_ent - UM)
    D["entrevistas"] = (ini_ent, fim_ent)
    if com_visita:
        # Visita: 2 dias úteis seguidos (sem fim de semana/feriado no meio), logo após as Entrevistas
        s = seguinte(fim_ent)
        while not eh_util(s + UM):
            s = seguinte(s)
        D["fisico"] = (s, s + UM)
    D["reenvio"] = uteis(seguinte(D["analise"][1]), 5)
    anterior = D["reenvio"][1]
    for ch, n in [("reanalise", 5), ("documentacao", 10), ("qa", 8), ("correcao", 2), ("final", 4)]:
        D[ch] = uteis(seguinte(anterior), n)
        anterior = D[ch][1]

    # Mini-fases da fase final: 2 primeiros dias úteis = Q.A. do cliente; 2 últimos = assinatura; último = entrega do RoC
    fi, ff = D["final"]
    qa1, qa2 = uteis(fi, 2)
    as1 = seguinte(qa2)
    cronograma_final = (f"<div><br></div><div><b>Cronograma da fase:</b></div><div><ul>"
                        f"<li>Q.A. do Cliente sobre o AoC: {qa1:%d/%m} a {qa2:%d/%m/%Y};</li>"
                        f"<li>Assinatura do AoC: {as1:%d/%m} a {ff:%d/%m/%Y};</li>"
                        f"<li>Entrega do RoC: {ff:%d/%m/%Y}.</li></ul></div>")

    cliente = a.cliente.strip()
    tags_base = [f"pci-dss_{a.ano}", f"{slug(cliente)}_{a.ano}", a.deal.strip()]
    scope = f"Auditoria PCI-DSS da {cliente} para o ano de {a.ano}."

    projetos = []
    for e in ETAPAS:
        ch = e["chave"]
        if e.get("so_com_visita") and not com_visita:
            continue
        ini, fim = D[ch]
        tags = tags_base + (["cliente"] if e.get("tag_cliente") else [])
        goal = e["goal"] + (cronograma_final if ch == "final" else "")
        extra = {"estimatedHours": str(horas[ch]), "tags": tags}
        if ch == "kickoff" and a.alocar_kickoff:
            extra["allocatedPortalUserEmails"] = [a.alocar_kickoff]
        projetos.append({
            "etapa": ch,
            "create_project": {
                "company_id": a.company_id, "type_id": TYPE_ID_AUDIT, "label": e["nome"], "goal": goal,
                "scope": scope, "start_date": ini.isoformat(), "end_date": fim.isoformat(),
                "requirement_ids": e["requirement_ids"], "extra": extra},
            "feriados_no_periodo": feriados_no_periodo(ini, fim),
        })

    ds = ["seg", "ter", "qua", "qui", "sex", "sáb", "dom"]
    linhas = ["| # | Projeto | Início | Fim | Horas | Tags | Feriados no período |", "|---|---|---|---|---|---|---|"]
    for i, p in enumerate(projetos, 1):
        c = p["create_project"]
        di, df = dt.date.fromisoformat(c["start_date"]), dt.date.fromisoformat(c["end_date"])
        linhas.append(f"| {i} | {c['label']} | {di:%d/%m/%Y} ({ds[di.weekday()]}) | {df:%d/%m/%Y} ({ds[df.weekday()]}) | "
                      f"{c['extra']['estimatedHours']} | {', '.join(c['extra']['tags'])} | "
                      f"{', '.join(p['feriados_no_periodo']) or '—'} |")
    linhas.append("")
    linhas.append(f"Fase final: Q.A. do cliente {qa1:%d/%m} a {qa2:%d/%m/%Y} · Assinatura {as1:%d/%m} a {ff:%d/%m/%Y} · Entrega do RoC {ff:%d/%m/%Y}")

    json.dump({"modelo": mod["nome"], "soma_horas": soma, "avisos": avisos,
               "tabela_conferencia": "\n".join(linhas), "projetos": projetos},
              sys.stdout, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    main()
