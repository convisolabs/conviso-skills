#!/usr/bin/env bash
set -euo pipefail
source "$(dirname "$0")/common.sh"

# Usage: 20_generate_schedule.sh --template <csv> --start YYYY-MM-DD [--holidays <csv>]
#        [--var key=value ...] [--scope-file <file>] [--assign step_id=email ...]
ensure_out_dir
scheduler generate --output "$(skill_root)/out/schedule_plan.csv" "$@"
