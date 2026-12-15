#!/usr/bin/env bash
set -euo pipefail
source "$(dirname "$0")/common.sh"

FILE="$(skill_root)/out/schedule_plan.csv"
EXISTING="$(skill_root)/out/existing_projects.json"
while [[ $# -gt 0 ]]; do
  case "$1" in
    --file) FILE="$2"; shift 2 ;;
    --existing) EXISTING="$2"; shift 2 ;;
    *) echo "Unknown arg: $1" >&2; exit 1 ;;
  esac
done
require_file "$FILE"
scheduler validate --file "$FILE" --existing "$EXISTING"
