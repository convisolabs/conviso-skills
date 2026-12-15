#!/usr/bin/env python3
"""Schedule engine for conviso-project-scheduler.

Subcommands:
  generate  Build out/schedule_plan.csv (+ .md) from a template CSV, a start date and a holiday calendar.
  validate  Check a schedule plan before any write (optionally against existing projects).
  apply     Preview (default) or create (--yes) the projects in Conviso Platform with conviso-cli.

The shell scripts in this folder wrap these subcommands. Only `apply --yes` writes to the platform.
"""
import argparse
import csv
import datetime as dt
import json
import math
import os
import re
import shlex
import subprocess
import sys
import unicodedata

ONE_DAY = dt.timedelta(days=1)
HOURS_PER_DAY = 8
TEMPLATE_COLUMNS = ["step_id", "name", "type_id", "duration", "unit", "anchor",
                    "hours", "requirements", "tags", "goal", "scope"]
PLAN_COLUMNS = ["step_id", "name", "type_id", "start_date", "end_date", "business_days",
                "hours", "requirements", "tags", "assignees", "goal", "scope"]
UNITS = {"business_days", "calendar_days", "hours"}


# ---------------------------------------------------------------- calendar
def easter(year):
    a = year % 19; b = year // 100; c = year % 100
    d = b // 4; e = b % 4; f = (b + 8) // 25; g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i = c // 4; k = c % 4
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    month = (h + l - 7 * m + 114) // 31
    day = ((h + l - 7 * m + 114) % 31) + 1
    return dt.date(year, month, day)


class Calendar:
    """Holiday rules: 'MM-DD' (fixed date), 'easter+N' / 'easter-N' (movable) or 'YYYY-MM-DD' (one-off)."""

    def __init__(self, path):
        self.rules = []
        if path:
            with open(path, newline="", encoding="utf-8") as fh:
                for row in csv.DictReader(fh):
                    rule = (row.get("rule") or "").strip()
                    if rule:
                        self.rules.append((rule, (row.get("name") or rule).strip()))
        self._cache = {}

    def holidays(self, year):
        if year not in self._cache:
            out = {}
            for rule, name in self.rules:
                if re.fullmatch(r"\d{2}-\d{2}", rule):
                    m, d = map(int, rule.split("-"))
                    out[dt.date(year, m, d)] = name
                elif re.fullmatch(r"\d{4}-\d{2}-\d{2}", rule):
                    day = dt.date.fromisoformat(rule)
                    if day.year == year:
                        out[day] = name
                elif re.fullmatch(r"easter[+-]\d+", rule):
                    out[easter(year) + dt.timedelta(days=int(rule[6:]))] = name
                else:
                    sys.exit(f"Invalid holiday rule: {rule}")
            self._cache[year] = out
        return self._cache[year]

    def is_holiday(self, d):
        return d in self.holidays(d.year)

    def is_business_day(self, d):
        return d.weekday() < 5 and not self.is_holiday(d)

    def next_business_day(self, d):
        while not self.is_business_day(d):
            d += ONE_DAY
        return d

    def previous_business_day(self, d):
        while not self.is_business_day(d):
            d -= ONE_DAY
        return d

    def business_span(self, start, n):
        """n business days from start (start counts; moved to the next business day if needed)."""
        first = self.next_business_day(start)
        last, count = first, 1
        while count < n:
            last += ONE_DAY
            if self.is_business_day(last):
                count += 1
        return first, last

    def business_span_ending(self, end, n):
        """n business days ending on `end` (moved back to the previous business day if needed)."""
        last = self.previous_business_day(end)
        first, count = last, 1
        while count < n:
            first -= ONE_DAY
            if self.is_business_day(first):
                count += 1
        return first, last

    def calendar_span(self, start, n):
        """n calendar days, start included. Weekends count; a holiday on a weekday does not count (it pushes
        the end). The start moves to the next business day; an end on a non-business day moves back."""
        first = self.next_business_day(start)
        d, counted = first, 0
        while True:
            if not (d.weekday() < 5 and self.is_holiday(d)):
                counted += 1
                if counted == n:
                    break
            d += ONE_DAY
        return first, self.previous_business_day(d)

    def business_days_between(self, a, b):
        n, d = 0, a
        while d <= b:
            n += self.is_business_day(d)
            d += ONE_DAY
        return n


# ---------------------------------------------------------------- helpers
def slug(text):
    t = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "_", t.lower()).strip("_")


def fill(text, variables):
    def repl(m):
        key = m.group(1)
        if key not in variables:
            sys.exit(f"Missing variable: {{{key}}}. Pass it with --var {key}=...")
        return str(variables[key])
    return re.sub(r"\{([a-z0-9_]+)\}", repl, text or "")


def split_list(text):
    return [x.strip() for x in re.split(r"[;,]", text or "") if x.strip()]


def scope_html(text):
    """Plain text becomes HTML with line breaks; HTML is kept as is."""
    t = (text or "").strip()
    if re.search(r"</?(div|br|p|ul|ol|li|b|strong|span|i|u)\b", t, re.I):
        return t
    return "<br>".join(t.splitlines())


def read_csv(path):
    with open(path, newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


# ---------------------------------------------------------------- generate
def generate(a):
    cal = Calendar(a.holidays)
    rows = read_csv(a.template)
    missing = [c for c in TEMPLATE_COLUMNS if rows and c not in rows[0]]
    if missing:
        sys.exit(f"Template is missing columns: {', '.join(missing)}")
    start = dt.date.fromisoformat(a.start)
    first_day = cal.next_business_day(start)

    variables = {"year": first_day.year, "quarter": f"Q{(first_day.month - 1) // 3 + 1}/{first_day.year}"}
    for item in a.var or []:
        if "=" not in item:
            sys.exit(f"Invalid --var: {item} (use key=value)")
        k, v = item.split("=", 1)
        variables[k.strip()] = v.strip()
    if "client" in variables:
        variables.setdefault("client_slug", slug(variables["client"]))
    scope_text = ""
    if a.scope_file:
        with open(a.scope_file, encoding="utf-8") as fh:
            scope_text = fh.read()
    variables.setdefault("scope", scope_text)

    assignees = {}
    for item in a.assign or []:
        k, v = item.split("=", 1)
        assignees[k.strip()] = v.strip()

    dates, plan = {}, []
    for r in rows:
        sid = r["step_id"].strip()
        unit = r["unit"].strip()
        if unit not in UNITS:
            sys.exit(f"Step {sid}: invalid unit '{unit}' (use {', '.join(sorted(UNITS))})")
        duration = float(fill(r["duration"], variables))
        hours = fill(r["hours"], variables).strip() or (str(int(duration)) if unit == "hours" else "")
        days = math.ceil(duration / HOURS_PER_DAY) if unit == "hours" else int(duration)

        anchor = (r["anchor"] or "start").strip()
        kind, _, ref = anchor.partition(":")
        if kind == "start":
            begin = start
        elif kind in ("after", "with", "ends_before"):
            target = ref.split(":")[0]
            if target not in dates:
                sys.exit(f"Step {sid}: anchor '{anchor}' points to an unknown or later step")
            begin = dates[target][1] + ONE_DAY if kind == "after" else dates[target][0]
        else:
            sys.exit(f"Step {sid}: invalid anchor '{anchor}'")

        if kind == "ends_before":
            target, _, gap = ref.partition(":")
            end, k = dates[target][1], 0
            while k < int(gap or 0):
                end -= ONE_DAY
                k += cal.is_business_day(end)
            first, last = cal.business_span_ending(end, days)
        elif unit == "calendar_days":
            first, last = cal.calendar_span(begin, days)
        else:
            first, last = cal.business_span(begin, days)
        dates[sid] = (first, last)

        plan.append({
            "step_id": sid,
            "name": fill(r["name"], variables),
            "type_id": fill(r["type_id"], variables).strip(),
            "start_date": first.isoformat(),
            "end_date": last.isoformat(),
            "business_days": cal.business_days_between(first, last),
            "hours": hours,
            "requirements": ";".join(split_list(fill(r["requirements"], variables))),
            "tags": ";".join(split_list(fill(r["tags"], variables))),
            "assignees": assignees.get(sid, ""),
            "goal": fill(r["goal"], variables),
            "scope": scope_html(fill(r["scope"], variables)),
        })

    os.makedirs(os.path.dirname(a.output) or ".", exist_ok=True)
    with open(a.output, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=PLAN_COLUMNS)
        w.writeheader()
        w.writerows(plan)

    wd = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
    md = ["# Schedule plan", "", f"Template: `{os.path.basename(a.template)}` · Start: {first_day.isoformat()}", "",
          "| # | Project | Type | Start | End | Business days | Hours | Tags |",
          "|---|---|---|---|---|---|---|---|"]
    for i, p in enumerate(plan, 1):
        s, e = dt.date.fromisoformat(p["start_date"]), dt.date.fromisoformat(p["end_date"])
        md.append(f"| {i} | {p['name']} | {p['type_id']} | {s} ({wd[s.weekday()]}) | {e} ({wd[e.weekday()]}) | "
                  f"{p['business_days']} | {p['hours']} | {p['tags'].replace(';', ', ')} |")
    md_path = os.path.splitext(a.output)[0] + ".md"
    with open(md_path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(md) + "\n")
    print("\n".join(md[4:]))
    print(f"\n[generate] {len(plan)} projects -> {a.output} and {md_path}")


# ---------------------------------------------------------------- validate
def validate(a):
    rows = read_csv(a.file)
    errors = []
    if not rows:
        errors.append("Plan is empty.")
    elif list(rows[0].keys()) != PLAN_COLUMNS:
        errors.append(f"Unexpected columns. Expected: {','.join(PLAN_COLUMNS)}")
    for i, r in enumerate(rows, 2):
        for col in ("name", "type_id", "start_date", "end_date", "goal"):
            if not (r.get(col) or "").strip():
                errors.append(f"Line {i}: '{col}' is empty.")
        if (r.get("type_id") or "").strip() and not r["type_id"].strip().isdigit():
            errors.append(f"Line {i}: type_id must be a number.")
        try:
            if dt.date.fromisoformat(r["end_date"]) < dt.date.fromisoformat(r["start_date"]):
                errors.append(f"Line {i}: end_date is before start_date.")
        except (ValueError, KeyError):
            errors.append(f"Line {i}: invalid date.")
        if (r.get("hours") or "").strip() and not re.fullmatch(r"\d+(\.\d+)?", r["hours"].strip()):
            errors.append(f"Line {i}: hours must be a number.")
        if not (r.get("scope") or "").strip():
            print(f"[validate] warning: line {i} ({r.get('name')}) has an empty scope.")

    if a.existing and os.path.exists(a.existing):
        with open(a.existing, encoding="utf-8") as fh:
            data = json.load(fh)
        items = data if isinstance(data, list) else data.get("data") or data.get("projects") or data.get("collection") or []
        existing = {str(p.get("label") or p.get("name") or "").strip().lower() for p in items if isinstance(p, dict)}
        for r in rows:
            if r["name"].strip().lower() in existing:
                print(f"[validate] warning: a project named '{r['name']}' already exists in this company. "
                      "Confirm with the operator that this is not a duplicate before applying.")

    if errors:
        print("[validate] FAILED")
        for e in errors:
            print(f"  - {e}")
        sys.exit(1)
    print(f"[validate] OK ({len(rows)} projects)")


# ---------------------------------------------------------------- apply
def apply(a):
    cli = shlex.split(os.environ.get("CONVISO_CLI_BIN", "conviso"))
    rows = read_csv(a.file)
    commands = []
    for r in rows:
        cmd = cli + ["projects", "create", "--company-id", str(a.company_id),
                     "--name", r["name"], "--goal", r["goal"], "--scope", r["scope"] or "To be defined.",
                     "--type-id", r["type_id"], "--start-date", r["start_date"], "--end-date", r["end_date"]]
        if r["hours"]:
            cmd += ["--hours", r["hours"]]
        if r["tags"]:
            cmd += ["--tags", r["tags"].replace(";", ",")]
        if r["requirements"]:
            cmd += ["--requirements", r["requirements"].replace(";", ",")]
        if r["assignees"]:
            cmd += ["--assign", r["assignees"].replace(";", ",")]
        commands.append((r, cmd))

    if not a.yes:
        print("[preview] No changes were made. Commands that would run:")
        for _, cmd in commands:
            print("  " + " ".join(shlex.quote(c) if len(c) < 120 else shlex.quote(c[:117] + "...") for c in cmd))
        print(f"[preview] {len(commands)} projects. Re-run with --yes to create them.")
        return

    log_path = os.path.join(os.path.dirname(a.file) or ".", "apply_log.txt")
    with open(log_path, "a", encoding="utf-8") as log:
        for i, (r, cmd) in enumerate(commands, 1):
            res = subprocess.run(cmd, capture_output=True, text=True)
            log.write(f"## {r['name']}\n{res.stdout}\n{res.stderr}\n")
            if res.returncode != 0:
                print(f"[apply] FAILED on project {i} ({r['name']}): {res.stderr.strip() or res.stdout.strip()}")
                print(f"[apply] {i - 1} projects were created before the failure. Do not re-run the full plan; "
                      f"remove the created rows first. Log: {log_path}")
                sys.exit(1)
            print(f"[apply] created {i}/{len(commands)}: {r['name']}")
    print(f"[apply] done. Log: {log_path}")


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    g = sub.add_parser("generate")
    g.add_argument("--template", required=True)
    g.add_argument("--start", required=True, help="Start date of the first step, YYYY-MM-DD")
    g.add_argument("--holidays", default="", help="Holiday rules CSV (rule,name)")
    g.add_argument("--var", action="append", help="Template variable, key=value (repeatable)")
    g.add_argument("--scope-file", default="", help="File whose text fills {scope}")
    g.add_argument("--assign", action="append", help="step_id=email[;email] (repeatable, optional)")
    g.add_argument("--output", required=True)
    v = sub.add_parser("validate")
    v.add_argument("--file", required=True)
    v.add_argument("--existing", default="", help="JSON from 10_collect_projects.sh, to detect duplicates")
    p = sub.add_parser("apply")
    p.add_argument("--company-id", required=True)
    p.add_argument("--file", required=True)
    p.add_argument("--yes", action="store_true")
    a = ap.parse_args()
    {"generate": generate, "validate": validate, "apply": apply}[a.cmd](a)


if __name__ == "__main__":
    main()
