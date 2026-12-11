#!/usr/bin/env bash
set -euo pipefail

# 按 external-skills.txt 逐行安装第三方 skills。
# 用法：./scripts/install-external.sh [--dry-run]

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd -P)"
LIST_FILE="${REPO_ROOT}/external-skills.txt"
DRY_RUN=0

if [[ "${1:-}" == "--dry-run" ]]; then
  DRY_RUN=1
elif [[ "${1:-}" == "-h" || "${1:-}" == "--help" ]]; then
  echo "Usage: scripts/install-external.sh [--dry-run]"
  exit 0
fi

if [[ ! -f "$LIST_FILE" ]]; then
  echo "No external-skills.txt found."
  exit 0
fi

COUNT=0
while IFS= read -r raw_line || [[ -n "$raw_line" ]]; do
  line="$(printf '%s' "$raw_line" | sed -e 's/^[[:space:]]*//' -e 's/[[:space:]]*$//')"
  [[ -z "$line" || "$line" == \#* ]] && continue
  COUNT=$((COUNT + 1))
  if [[ "$DRY_RUN" -eq 1 ]]; then
    echo "[dry-run] $line"
  else
    echo "==> $line"
    bash -c "$line"
  fi
done < "$LIST_FILE"

if [[ "$COUNT" -eq 0 ]]; then
  echo "external-skills.txt 中暂无待安装的第三方 skill。"
fi
