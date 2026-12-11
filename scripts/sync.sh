#!/usr/bin/env bash
set -euo pipefail

# 幂等将本仓库 skills/<name> 逐个软链到本机各 Agent 的 skills 目录。
# - 不覆盖已有的第三方 skill 目录或指向其他位置的软链
# - 自动清理指向本仓库的失效断链
# - 支持 --dry-run / --unsync / --all / --targets "dir1:dir2"

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd -P)"
SKILLS_DIR="${REPO_ROOT}/skills"

DRY_RUN=0
UNSYNC=0
FORCE_ALL=0
CUSTOM_TARGETS="${SKILL_TARGETS:-}"

usage() {
  cat <<'EOF'
Usage: scripts/sync.sh [options]

Options:
  --dry-run             仅打印将执行的操作，不做实际修改
  --unsync              移除目标目录中指向本仓库的软链（保留第三方 skills）
  --all                 强制同步到全部预置 Agent 目录（即使宿主目录尚未存在）
  --targets "d1:d2"     指定目标目录列表（冒号分隔），覆盖默认规则与 SKILL_TARGETS
  -h, --help            显示帮助
EOF
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --dry-run)
      DRY_RUN=1
      shift
      ;;
    --unsync)
      UNSYNC=1
      shift
      ;;
    --all)
      FORCE_ALL=1
      shift
      ;;
    --targets)
      if [[ $# -lt 2 ]]; then
        echo "Error: --targets requires an argument" >&2
        exit 1
      fi
      CUSTOM_TARGETS="$2"
      shift 2
      ;;
    -h|--help)
      usage
      exit 0
      ;;
    *)
      echo "Unknown option: $1" >&2
      usage >&2
      exit 1
      ;;
  esac
done

run_cmd() {
  if [[ "$DRY_RUN" -eq 1 ]]; then
    printf '[dry-run] %s\n' "$*"
  else
    "$@"
  fi
}

# 构建目标目录列表
TARGETS=()
if [[ -n "$CUSTOM_TARGETS" ]]; then
  IFS=':' read -r -a TARGETS <<< "$CUSTOM_TARGETS"
else
  # 默认始终启用 Antigravity 与通用 ~/.agents/skills
  TARGETS+=(
    "${HOME}/.gemini/config/skills"
    "${HOME}/.agents/skills"
  )
  # 其余 Agent：宿主配置目录存在（或指定 --all）时纳入同步
  OPTIONAL_PAIRS=(
    "${HOME}/.claude:${HOME}/.claude/skills"
    "${HOME}/.codex:${HOME}/.codex/skills"
    "${HOME}/.cursor:${HOME}/.cursor/skills"
  )
  for pair in "${OPTIONAL_PAIRS[@]}"; do
    parent="${pair%%:*}"
    target="${pair#*:}"
    if [[ "$FORCE_ALL" -eq 1 || -d "$parent" ]]; then
      TARGETS+=("$target")
    fi
  done
fi

# 收集本仓库中合法的 skill 目录（含 SKILL.md）
SKILLS=()
if [[ -d "$SKILLS_DIR" ]]; then
  while IFS= read -r skill_path; do
    [[ -n "$skill_path" ]] && SKILLS+=("$skill_path")
  done < <(find "$SKILLS_DIR" -mindepth 1 -maxdepth 1 -type d ! -name '.*' | sort)
fi

VALID_SKILLS=()
if [[ ${#SKILLS[@]} -gt 0 ]]; then
  for dir in "${SKILLS[@]}"; do
    if [[ -f "${dir}/SKILL.md" ]]; then
      VALID_SKILLS+=("$dir")
    else
      echo "[warn] skip $(basename "$dir"): missing SKILL.md" >&2
    fi
  done
fi

echo "Repo:   ${REPO_ROOT}"
echo "Skills: ${#VALID_SKILLS[@]}"
echo "Mode:   $([[ "$UNSYNC" -eq 1 ]] && echo "unsync" || echo "sync")$([[ "$DRY_RUN" -eq 1 ]] && echo " (dry-run)")"

for target_dir in ${TARGETS[@]+"${TARGETS[@]}"}; do
  [[ -z "$target_dir" ]] && continue
  echo ""
  echo "==> ${target_dir}"

  if [[ "$UNSYNC" -eq 1 ]]; then
    if [[ ! -d "$target_dir" ]]; then
      echo "  (skip: target directory does not exist)"
      continue
    fi
    shopt -s nullglob
    for entry in "${target_dir}"/*; do
      if [[ -L "$entry" ]]; then
        dest="$(readlink "$entry")"
        if [[ "$dest" == "${SKILLS_DIR}/"* ]]; then
          echo "  - unlink $(basename "$entry")"
          run_cmd rm "$entry"
        fi
      fi
    done
    shopt -u nullglob
    continue
  fi

  if [[ ! -d "$target_dir" ]]; then
    echo "  + mkdir -p ${target_dir}"
    run_cmd mkdir -p "$target_dir"
  fi

  # 1. 清理指向本仓库的失效断链
  if [[ -d "$target_dir" ]]; then
    shopt -s nullglob
    for entry in "${target_dir}"/*; do
      if [[ -L "$entry" ]]; then
        dest="$(readlink "$entry")"
        if [[ "$dest" == "${SKILLS_DIR}/"* && ! -d "$dest" ]]; then
          echo "  - prune broken link $(basename "$entry") -> ${dest}"
          run_cmd rm "$entry"
        fi
      fi
    done
    shopt -u nullglob
  fi

  # 2. 为每个有效 skill 建立/校验软链
  if [[ ${#VALID_SKILLS[@]} -eq 0 ]]; then
    echo "  (no skills in ${SKILLS_DIR} yet)"
    continue
  fi

  for skill_dir in ${VALID_SKILLS[@]+"${VALID_SKILLS[@]}"}; do
    name="$(basename "$skill_dir")"
    link_path="${target_dir}/${name}"

    if [[ -L "$link_path" ]]; then
      current="$(readlink "$link_path")"
      if [[ "$current" == "$skill_dir" ]]; then
        echo "  = ok ${name}"
      elif [[ "$current" == "${SKILLS_DIR}/"* ]]; then
        echo "  ~ update ${name} -> ${skill_dir}"
        run_cmd ln -sfn "$skill_dir" "$link_path"
      else
        echo "  ! skip ${name}: symlink points elsewhere (${current})" >&2
      fi
    elif [[ -e "$link_path" ]]; then
      echo "  ! skip ${name}: non-symlink already exists at ${link_path}" >&2
    else
      echo "  + link ${name} -> ${skill_dir}"
      run_cmd ln -s "$skill_dir" "$link_path"
    fi
  done
done
