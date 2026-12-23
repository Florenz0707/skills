# `codex-delegation` 多技术栈适配参考模板

当目标仓库需要**项目级覆盖版** `.agents/skills/codex-delegation/SKILL.md` 时，按以下骨架替换 `<repo>`、`<stack>`、环境准备命令、验证门禁与领域审校清单，不保留任何无关技术栈残留。（若项目无特殊覆盖项，直接复用全局通用 `codex-delegation` skill 即可。）

## 默认模型与推理参数

- `-m gpt-6.2-sol -c model_reasoning_effort=medium`（复杂架构/疑难问题可按项目约定提升为 `high`）

## 各技术栈 Worktree 环境准备与门禁速查

| 技术栈 | Worktree 环境准备 | 独立验证门禁 | 禁止滥用的抑制注解 |
| :--- | :--- | :--- | :--- |
| **Python (`uv`)** | `uv --directory /tmp/codex-wt/<repo> sync --locked`（改依赖时 `uv lock && uv sync`）；**不要软链 `.venv`** | `ruff check` + `ruff format --check` + `mypy src` + `pytest -m "not slow and not llm"` + `pre-commit run --all-files` | `# noqa` / `# type: ignore` / `pytest.mark.skip` |
| **Node / TS (`pnpm`/`npm`)** | 依赖未改可 `pnpm install --frozen-lockfile`；改依赖则独立安装；交接前清理临时产物 | `lint` + `typecheck` + `test` + `pre-commit run --all-files` | `eslint-disable` / `@ts-ignore` / `.skip` |
| **Go** | 共享本机 `GOMODCACHE`，无需额外复制 | `gofmt` + `go vet ./...` + `go test -short ./...` + `pre-commit run --all-files` | `//nolint` |
| **Rust** | 可复用共享 `CARGO_HOME`，构建在 worktree 独立 `target/` | `cargo fmt --check` + `cargo clippy -- -D warnings` + `cargo test` + `pre-commit run --all-files` | `#[allow(...)]` |

---

## `.agents/skills/codex-delegation/SKILL.md` 骨架

```markdown
---
name: codex-delegation
description: >-
  协调主代理与本机 Codex CLI 在 <ProjectName> 中的隔离 worktree 协作流程。当用户沟通代码功能开发、缺陷修复、重构或自动化测试需求时激活：由主代理对齐需求与计划、派发 Codex 在独立 Git worktree 中修改代码，验收后切回 idle 并将主工作区切至含未提交改动的任务分支供预览；纯文档更新、简单配置和 Git 操作直接由主代理完成，不调用 Codex。
---

# Codex 隔离 Worktree 协作规范（<ProjectName> / <Stack>）

## 1. 职责分工
- **主代理**：需求对齐、方案拆解、实时核对 Git/worktree 状态、纯文档与 `CHANGE.md` 更新、轻量配置、Git 分支管理、最终代码审校与独立门禁验证、授权后提交合并。
- **Codex CLI**：仅在隔离 worktree `/tmp/codex-wt/<repo>` 中执行实质性代码与自动化测试改动，禁止改动主工作区及执行任何 Git 写操作。

## 2. Codex 调用约定与硬限制
- **模型与推理强度**：默认 `-m gpt-6.2-sol -c model_reasoning_effort=medium`（按项目或任务复杂度调整）。
- **常驻隔离 worktree + `idle` 停泊**：`/tmp/codex-wt/<repo>` 在任务前后均保持干净并停泊在本地占位分支 `idle`（严禁向 `idle` 提交/合并/推送）。
- **沙箱模式**：只读 `-s read-only`；实施 `-s workspace-write`。
- **禁止并发拉起多个 Codex 子代理**：同一时间仅运行 1 个 Codex CLI，尽量改为串行单任务依次执行与验收。
- **禁止子代理自行启动常驻服务（`dev` / `watch`）**：Codex 严禁启动 `dev` / `watch` / `serve` 等无自动退出进程，仅允许一次性可终止的检查、构建与测试命令。
- **禁止 Git 写操作**：Codex 不执行 `commit` / `merge` / `rebase` / `push` / `tag` / 切分支。
- **遵守根目录 [AGENTS.md](../../../AGENTS.md)**：分支前缀 `feat/`、`fix/`、`refactor/`、`test/`、`chore/`、`docs/`（禁 `codex/`），禁滥用告警抑制，不触碰无关文件，不泄露凭据。

## 3. 标准执行流程
- **阶段 A（主代理）**：`git status -sb && git branch -vv && git worktree list`；读文档与源码；对齐范围与验收标准。
- **阶段 B（主代理）**：确保 `/tmp/codex-wt/<repo>` 停泊在 `idle`（首次 `git worktree add -b idle /tmp/codex-wt/<repo> <base-ref>`），切出任务分支 `<prefix>/<task-slug>`，按技术栈准备 worktree 运行环境（不复制真实 `.env`）。
- **阶段 C（派发 Codex）**：
  - 首轮：`codex exec -C /tmp/codex-wt/<repo> -s workspace-write -m gpt-6.2-sol -c model_reasoning_effort=medium -o /tmp/codex-wt/<repo>-<task-slug>.last.md "<5要素任务单>"`
  - 返工：`codex exec resume <session_id> -m gpt-6.2-sol -c model_reasoning_effort=medium -o /tmp/codex-wt/<repo>-<task-slug>.last.md "<精准审校反馈>"`（超过 2 轮未收敛或跑偏则重置会话）
- **阶段 D（主代理独立审校与交接）**：
  1. 逐文件审阅 `git diff` 与架构边界、领域关键边界及测试有效性；
  2. 主代理同步更新 `CHANGE.md` 与 `docs/` / `COMPOSE.md` / `README.md`，并在 worktree 独立跑完本技术栈全套门禁与 `pre-commit run --all-files`；
  3. 确认主工作区干净后，在 worktree 执行 `git stash push -u -m "codex-handoff:<task-branch>"` 并切回 `idle`；在主工作区 `git checkout <task-branch>` 并 `git stash pop stash@{0}` 供用户预览；
  4. 清晰汇报验证结果与本轮每次 Codex 调用的 Token / 5h·7d 配额消耗报告（并发执行时标注账户级共享快照），**仅在用户明确授权后**在主工作区执行提交与合并。
```
