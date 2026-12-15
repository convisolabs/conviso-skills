#!/usr/bin/env bash
set -euo pipefail
source "$(dirname "$0")/common.sh"

COMPANY_ID=""
FILE="$(skill_root)/out/schedule_plan.csv"
YES=""
while [[ $# -gt 0 ]]; do
  case "$1" in
    --company-id) COMPANY_ID="$2"; shift 2 ;;
    --file) FILE="$2"; shift 2 ;;
    --yes) YES="--yes"; shift ;;
    *) echo "Unknown arg: $1" >&2; exit 1 ;;
  esac
done
[[ -n "$COMPANY_ID" ]] || { echo "Usage: $0 --company-id <id> [--file <csv>] [--yes]" >&2; exit 1; }
require_file "$FILE"

"$(dirname "$0")/30_validate_schedule.sh" --file "$FILE"
if [[ -n "$YES" ]]; then require_env CONVISO_API_KEY; fi
scheduler apply --company-id "$COMPANY_ID" --file "$FILE" $YES
