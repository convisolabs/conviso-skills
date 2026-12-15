---
name: conviso-project-scheduler
description: Create a full schedule of Conviso Platform projects from a reusable template (steps, durations, dependencies, hours, requirements and tags) via conviso-cli, with business-day calendars and preview-first controls.
---

# Conviso Project Scheduler

## Objective

Turn a recurring engagement (a pentest, a gap analysis, a vendor assessment, or any multi-step program) into a set of Conviso Platform projects with consistent names, types, hours, requirements, tags and dates, created in one controlled run.

Each engagement is described once as a **template** (a CSV of steps). The skill calculates the dates from a start date and a holiday calendar, writes a reviewable plan, validates it, previews the `conviso-cli` commands and only creates the projects after explicit approval.

## Setup

- Conviso CLI installed (`conviso`) or configured through `CONVISO_CLI_BIN`.
- `CONVISO_API_KEY` (required) and `CONVISO_API_URL` (optional).
- `bash` and `python3`.

Verify before running:

```bash
${CONVISO_CLI_BIN:-conviso} --help
${CONVISO_CLI_BIN:-conviso} projects types --format json
```

Use `projects types` to find the `type_id` values for your templates.

## Inputs

- `COMPANY_ID` (required): the Conviso Platform company where the projects will be created.
- `TEMPLATE` (required): a template CSV from `assets/templates/` or your own.
- `START_DATE` (required): start date of the first step, `YYYY-MM-DD`.
- `HOLIDAYS` (optional): holiday rules CSV. Default example: `assets/holidays_br.csv` (Brazilian national holidays).
- Template variables (as required by the template), passed as `--var key=value`. Common ones: `client`, hours per step.
- `SCOPE_FILE` (optional): text or HTML file that fills `{scope}` in the template.
- Assignees (optional): `--assign step_id=email[;email]`. Nobody is assigned unless the operator asks.

## Safety Rules

- Default mode is plan/preview only.
- Projects are created only by step 6, with the explicit `--yes` flag, after the operator approves the preview.
- Always run validation before applying. Duplicate project names in the company are reported as warnings: confirm with the operator before applying.
- If a creation fails, the run stops. Do not re-run the full plan: remove the rows that were already created first (see `out/apply_log.txt`).
- This skill never updates or deletes existing projects.

## Workflow

1. Preflight:

```bash
./scripts/00_preflight.sh --company-id <COMPANY_ID>
```

2. Collect existing projects (used to detect duplicates):

```bash
./scripts/10_collect_projects.sh --company-id <COMPANY_ID>
```

3. Generate the schedule plan from a template:

```bash
./scripts/20_generate_schedule.sh \
  --template assets/templates/appsec_gap_analysis.csv \
  --start 2027-01-11 \
  --holidays assets/holidays_br.csv \
  --var client="Example Client" --var gap_hours=40 \
  --scope-file assets/scope_example.txt
```

Outputs `out/schedule_plan.csv` (the plan that will be applied) and `out/schedule_plan.md` (a review table). Show the table to the operator.

4. Validate the plan:

```bash
./scripts/30_validate_schedule.sh --file out/schedule_plan.csv
```

5. Preview (no changes):

```bash
./scripts/40_apply_schedule.sh --company-id <COMPANY_ID> --file out/schedule_plan.csv
```

6. Apply (only after explicit approval):

```bash
./scripts/40_apply_schedule.sh --company-id <COMPANY_ID> --file out/schedule_plan.csv --yes
```

After applying, list the projects (`conviso projects list --company-id <COMPANY_ID>`) and report the created projects to the operator.

## Templates

A template is a CSV with one row per project, in creation order:

| Column | Description |
|---|---|
| `step_id` | Unique id of the step, used by anchors and `--assign`. |
| `name` | Project name. |
| `type_id` | Project type id (see `conviso projects types`). |
| `duration` | Length of the step, in the unit below. |
| `unit` | `business_days`, `calendar_days`, or `hours` (hours ÷ 8, rounded up, in business days). |
| `anchor` | When the step starts: `start` (the start date), `after:<step_id>` (next business day after that step ends), `with:<step_id>` (same start as that step), or `ends_before:<step_id>:<n>` (ends `n` business days before that step ends). |
| `hours` | Estimated hours. Empty with `unit=hours` means the duration value. |
| `requirements` | Requirement (playbook) ids, separated by `;`. |
| `tags` | Tags, separated by `;`. |
| `goal` | Project goal. |
| `scope` | Project scope. Use `{scope}` to take it from `--scope-file`. |

Any `{variable}` in `name`, `type_id`, `duration`, `hours`, `requirements`, `tags`, `goal` or `scope` is replaced by `--var variable=value`. Built-in variables: `{year}` and `{quarter}` (from the first step's start date, e.g. `Q1/2027`) and `{client_slug}` (from `client`, lowercase with `_`).

### Date rules

- Business days skip weekends and the holidays in the calendar. The start day counts.
- Calendar days count weekends; a holiday on a weekday does not count and pushes the end. A start on a non-business day moves forward; an end on a non-business day moves back to the previous business day.

### Holiday calendar

`assets/holidays_br.csv` has one rule per line: `MM-DD` (fixed date), `easter+N` / `easter-N` (movable, e.g. Carnival is `easter-48` and `easter-47`) or `YYYY-MM-DD` (a one-off date). Copy it and add your organization's non-working days, or create a calendar for your country.

### Example templates

| Template | Steps | Variables |
|---|---|---|
| `appsec_gap_analysis.csv` | KickOff & Scope Statement (5 business days) → Gap Analysis Execution (10 business days) | `client`, `gap_hours` |
| `pentest_sequential.csv` | Web pentest → Infrastructure pentest, in sequence, duration from the hours | `client`, `web_hours`, `infra_hours` |
| `vendor_assessment.csv` | 10-step vendor assessment: kickoff, evidence submission, a pentest that ends 2 business days before the submission closes, analysis, presentation, remediation, retest and final report | `client`, `system`, `pentest_type_id`, `pentest_hours`, `analysis_hours`, `reanalysis_hours`, `final_report_hours` |

The requirement ids in the examples are global Conviso Platform requirements (for example `1557` is PMO :: Kick-Off). Replace ids, names, hours and tags with the ones your team uses.

## References

- Conviso CLI: [conviso-cli](https://github.com/convisolabs/conviso-cli)
- Conviso Skills docs: [conviso.io/docs/integrations/conviso-skills](https://conviso.io/docs/integrations/conviso-skills)
