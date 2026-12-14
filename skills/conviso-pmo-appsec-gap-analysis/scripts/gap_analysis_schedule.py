#!/usr/bin/env python3
"""Gera os 2 projetos de Gap Analysis de AppSec prontos para o create_project do MCP da Conviso.

Uso:
  python3 scripts/gap_analysis_schedule.py --inicio 2027-01-11 --company-id 123 --cliente "Cliente Exemplo" --deal 12345678 \
      --horas 40 [--escopo escopo.txt] [--alocar-kickoff email] [--alocar-execucao email]

Saída: JSON (stdout) com os projetos na ordem de criação e uma tabela de conferência.
"""
import argparse
import datetime as dt
import html
import json
import re
import sys
import unicodedata

UM = dt.timedelta(days=1)
TYPE_ID_BUILDING_APPSEC = 43  # Building AppSec Program
REQ_KICKOFF = 1557            # PMO :: Kick-Off
REQ_SCOPE_STATEMENT = 1740    # Scope Statement
REQ_DISCOVERY = 1604          # GSMA - Discovery (Gap Analysis)
DIAS_KICKOFF = 5
DIAS_EXECUCAO = 10
HORAS_KICKOFF = 1


# ---------- dias não trabalhados ----------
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
    """Feriados nacionais + Carnaval (seg/ter), Cinzas, Corpus Christi, 24/12 e 31/12.
    Sexta-feira Santa e a sexta antes do Carnaval são dias trabalhados."""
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


def uteis(inicio, n):
    ini = proximo_util(inicio)
    fim, c = ini, 1
    while c < n:
        fim += UM
        if eh_util(fim):
            c += 1
    return ini, fim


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


def slug(txt):
    t = unicodedata.normalize("NFKD", txt).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "_", t.lower()).strip("_")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--inicio", required=True, help="Início do KickOff & Scope Statement, YYYY-MM-DD")
    ap.add_argument("--company-id", required=True, type=int)
    ap.add_argument("--cliente", required=True, help="Nome da company na Conviso Platform")
    ap.add_argument("--deal", required=True, help="Número do deal no HubSpot (vira tag)")
    ap.add_argument("--horas", required=True, type=int, help="Horas contratadas de Gap Analysis (vão na Execução)")
    ap.add_argument("--escopo", default="", help="Arquivo com o escopo (campo Escopo do deal)")
    ap.add_argument("--alocar-kickoff", default="", help="E-mails separados por vírgula (só se pedido)")
    ap.add_argument("--alocar-execucao", default="", help="E-mails separados por vírgula (só se pedido)")
    a = ap.parse_args()

    avisos = []
    inicio = dt.date.fromisoformat(a.inicio)
    if not eh_util(inicio):
        avisos.append(f"{inicio:%d/%m/%Y} não é dia útil; o KickOff começa no próximo dia útil.")
    k_ini, k_fim = uteis(inicio, DIAS_KICKOFF)
    e_ini, e_fim = uteis(k_fim + UM, DIAS_EXECUCAO)

    # Quarter e ano pela data de início do KickOff
    ano = k_ini.year
    quarter = f"Q{(k_ini.month - 1) // 3 + 1}/{ano}"
    cliente = a.cliente.strip()
    tags = [quarter, a.deal.strip(), f"{slug(cliente)}_{ano}", f"Gap-Analysis_{ano}"]
    escopo = escopo_html(open(a.escopo, encoding="utf-8").read() if a.escopo else "")
    if escopo == "A adicionar.":
        avisos.append("Escopo vazio: os projetos serão criados com 'A adicionar.' no Scope and Limitations.")

    def emails(s):
        return [x.strip() for x in s.split(",") if x.strip()]

    defs = [
        ("kickoff", "KickOff & Scope Statement", f"Gap Analysis de AppSec para o cliente {cliente}.",
         [REQ_KICKOFF, REQ_SCOPE_STATEMENT], HORAS_KICKOFF, (k_ini, k_fim), DIAS_KICKOFF, emails(a.alocar_kickoff)),
        ("execucao", "Execução do Gap Analysis",
         f"Execução técnica do projeto de Gap Analysis de AppSec para o cliente {cliente}.",
         [REQ_DISCOVERY], a.horas, (e_ini, e_fim), DIAS_EXECUCAO, emails(a.alocar_execucao)),
    ]
    projetos = []
    for chave, nome, goal, reqs, horas, (ini, fim), dias, aloc in defs:
        extra = {"estimatedHours": str(horas), "tags": tags}
        if aloc:
            extra["allocatedPortalUserEmails"] = aloc
        projetos.append({
            "etapa": chave,
            "dias_uteis": dias,
            "create_project": {
                "company_id": a.company_id, "type_id": TYPE_ID_BUILDING_APPSEC, "label": nome, "goal": goal,
                "scope": escopo, "start_date": ini.isoformat(), "end_date": fim.isoformat(),
                "requirement_ids": reqs, "extra": extra},
            "feriados_no_periodo": feriados_no_periodo(ini, fim),
        })

    ds = ["seg", "ter", "qua", "qui", "sex", "sáb", "dom"]
    linhas = ["| # | Projeto | Horas | Dias úteis | Início | Fim | Requirements | Tags | Feriados no período |",
              "|---|---|---|---|---|---|---|---|---|"]
    nomes_req = {REQ_KICKOFF: "PMO :: Kick-Off", REQ_SCOPE_STATEMENT: "Scope Statement",
                 REQ_DISCOVERY: "GSMA - Discovery (Gap Analysis)"}
    for i, p in enumerate(projetos, 1):
        c = p["create_project"]
        di, df = dt.date.fromisoformat(c["start_date"]), dt.date.fromisoformat(c["end_date"])
        linhas.append(f"| {i} | {c['label']} | {c['extra']['estimatedHours']} | {p['dias_uteis']} | "
                      f"{di:%d/%m/%Y} ({ds[di.weekday()]}) | {df:%d/%m/%Y} ({ds[df.weekday()]}) | "
                      f"{', '.join(nomes_req[r] for r in c['requirement_ids'])} | {', '.join(tags)} | "
                      f"{', '.join(p['feriados_no_periodo']) or '—'} |")

    json.dump({"avisos": avisos, "tabela_conferencia": "\n".join(linhas), "projetos": projetos},
              sys.stdout, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    main()
