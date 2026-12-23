---
name: codex-delegation
description: >-
  跨项目通用的主代理与本机 Codex CLI 隔离 worktree 双层协作规范。当用户在任意 Git 仓库中沟通代码功能开发、缺陷修复、重构或自动化测试需求时激活：由主代理对齐需求与计划、派发 Codex 在独立 Git worktree 中修改代码，验收后切回 idle 并将主工作区切至含未提交改动的任务分支供预览；纯文档更新、简单配置和 Git 操作直接由主代理完成，不调用 Codex。
---

# Codex 隔离 Worktree 协作规范（通用多技术栈版）

本 skill 固化“主代理规划/审校 + 本机 Codex CLI 执行代码改动”的双层协作流程，适用于任意 Git 代码仓库（Python、Node.js/TypeScript、Go、Rust 等）。执行时先读取目标仓库根目录的 `AGENTS.md`（若存在）与构建配置，按实际技术栈套用对应环境准备与验证门禁。

## 1. 职责分工

| 工作类型 | 执行方 | 说明 |
| :--- | :--- | :--- |
| 需求沟通、方案拆解、验收标准定义 | 主代理 | 与用户对齐目标、非目标、边界条件和验收口径 |
| 实时核对 Git 分支、工作区、worktree 与 stash | 主代理 | 每次任务开始必须重新执行 `git status -sb` 与 `git worktree list`，禁止沿用历史记忆 |
| 简单操作：纯文档更新、`CHANGE.md`、轻量配置、Git 分支/worktree 管理、经授权后的提交/合并/清理 | 主代理 | 直接完成，不启动 Codex |
| 实质性代码改动：功能开发、Bug 修复、重构、配套自动化测试 | Codex CLI | 仅在隔离 Git worktree 中实施，禁止直接改动主工作区 |
| 最终代码审校、独立验证（Lint / 类型检查 / 测试 / `pre-commit`）、交接预览与交付汇报 | 主代理 | 不轻信 Codex 自述，所有验证由主代理独立复核 |

## 2. Codex 调用约定与硬限制

- **模型与推理强度**：默认使用 `-m gpt-6.2-sol -c model_reasoning_effort=medium`（若目标项目 `AGENTS.md` 或用户明确指定其他模型/强度，如 `high`，按其覆盖）。
- **常驻隔离 worktree + `idle` 停泊（强约束）**：
  - 仓库名 `<repo>` 由 `basename "$(git rev-parse --show-toplevel)"` 确定，隔离目录固定为 `/tmp/codex-wt/<repo>`，绝不在主工作区直接写入代码。
  - **改动前和改动后**，Codex worktree 必须保持干净并停泊在本地占位分支 `idle`（`idle` 仅用于停泊 worktree，严禁向 `idle` 提交、合并或推送）。
  - 仅在执行具体任务期间，将 Codex worktree 从 `idle` 切换到任务专用分支；完成后无损交接未提交改动至主工作区预览，并将 Codex worktree 切回 `idle`。
- **沙箱模式**：
  - 调研/只读核查：`-s read-only`
  - 代码实施与单测：`-s workspace-write`
- **禁止并发拉起多个 Codex 子代理（串行单任务）**：同一时间仅允许运行 1 个 Codex CLI 子代理，严禁并发派发多个 `codex exec` / `resume`；多步骤或多模块需求须尽量拆解为串行单任务依次执行与验收，避免 worktree 竞争、资源争抢及账户配额归因失真。
- **禁止子代理自行启动常驻服务（`dev` / `watch`）**：Codex 子代理严禁启动任何常驻或文件监听类长生命周期进程（如 `dev`、`watch`、`serve`、`vite`、`next dev`、`nodemon`、`pytest --looponfail`、`docker compose up` 等无自动退出命令）；验证仅允许运行一次性可终止的构建、Lint、类型检查与测试命令。如需启动开发服务，由主代理或用户显式控制。
- **禁止 Codex 执行 Git 写操作**：不在 worktree 内执行 `git commit`、`git merge`、`git rebase`、`git push`、`git tag` 或切分支；Git 写操作全部由主代理在获得用户明确授权后执行。
- **保留会话日志用于返工与配额统计**：禁止使用 `--ephemeral`，确保每次调用均落盘到 `$CODEX_HOME/sessions/`，并由主代理记录本轮任务涉及的全部 `session_id`（含首轮 `exec`、各次 `resume` 及重置后新开的会话）。
- **遵守目标仓库约束**：遵循目标仓库根目录的 `AGENTS.md`（若有）；任务分支默认使用语义前缀 `feat/`、`fix/`、`refactor/`、`test/`、`chore/`、`docs/`（禁止 `codex/`）；禁止滥用告警抑制或跳过测试；不触碰无关文件；不复制或泄露 `.env` 与密钥凭据。

## 3. 多技术栈环境准备与验证门禁速查

在阶段 B（准备环境）与阶段 D（独立验证）按目标仓库技术栈选取对应命令（若仓库定义了 `Makefile` / `justfile` / `.pre-commit-config.yaml`，优先与其保持一致）：

| 技术栈 | Worktree 环境准备（阶段 B） | 独立验证门禁（阶段 D） | 禁止滥用的抑制注解 |
| :--- | :--- | :--- | :--- |
| **Python (`uv`)** | 未改依赖：`uv --directory /tmp/codex-wt/<repo> sync --locked`；改依赖：在 worktree 内 `uv lock && uv sync`（**不软链 `.venv`**） | `uv run ruff check .`、`ruff format --check`、`mypy`（若配置）、`uv run pytest`、`pre-commit run --all-files` | `# noqa` / `# type: ignore` / `pytest.mark.skip` |
| **Node / TS (`pnpm`/`npm`)** | 未改依赖：`pnpm --dir /tmp/codex-wt/<repo> install --frozen-lockfile`（或 `npm ci`）；改依赖则独立安装 | `lint` + `typecheck` + `test` + `pre-commit run --all-files` | `eslint-disable` / `@ts-ignore` / `.skip` |
| **Go** | 共享本机 `GOMODCACHE`，通常无需额外复制 | `gofmt` + `go vet ./...` + `go test -short ./...` + `pre-commit run --all-files` | `//nolint` |
| **Rust** | 共享本机 `CARGO_HOME`，构建产出留在 worktree 独立 `target/` | `cargo fmt --all -- --check` + `cargo clippy --all-targets -- -D warnings` + `cargo test` + `pre-commit run --all-files` | `#[allow(...)]` |
| **其他 / 通用** | 按仓库 `README.md` / `COMPOSE.md` / `Makefile` 在 worktree 内准备独立依赖 | 按仓库 CI / `Makefile` / `pre-commit` 执行全套静态检查与单元测试 | 对应语言的 lint 抑制与测试跳过标记 |

> 任何技术栈均**严禁**将主工作区的真实 `.env` 或生产凭据复制到 worktree，并需在交接前确认构建/缓存产物（如 `.venv/`、`node_modules/`、`target/`、`__pycache__/` 等）未被纳入未跟踪文件列表。

## 4. 标准执行流程

### 阶段 A：现状核查与计划对齐（主代理）

1. 执行 `git status -sb && git branch -vv && git worktree list` 确认主工作区当前分支、基线提交及 Codex worktree 状态。
2. 阅读目标仓库的 `AGENTS.md`、相关 `docs/` 与源码入口，定位受影响模块、数据契约及既有测试。
3. 与用户确认需求、范围边界、不做的事项和可验证的完成标准（复杂改动先出分步计划）。

### 阶段 B：准备 Codex 隔离 Worktree（主代理）

1. 确认常驻 Codex worktree `/tmp/codex-wt/<repo>` 存在、干净且位于 `idle` 分支；若尚未初始化，先创建并停泊在 `idle`：

   ```bash
   REPO="$(basename "$(git rev-parse --show-toplevel)")"
   mkdir -p /tmp/codex-wt
   git worktree add -b idle "/tmp/codex-wt/${REPO}" <base-ref>
   ```

2. 将 Codex worktree 从 `idle` 切出本次任务分支（按语义前缀命名）：

   ```bash
   git -C "/tmp/codex-wt/${REPO}" checkout -b <feat|fix|refactor|test|chore>/<task-slug> <base-ref>
   ```

3. 按第 3 节为 worktree 准备对应技术栈的运行与测试环境，确认 `git -C "/tmp/codex-wt/${REPO}" status --short` 干净。

### 阶段 C：派发 Codex 执行（主代理 → Codex）

1. 首轮派发（不加 `--ephemeral`，保留 `session_id` 以便返工复用；使用 `-o` 捕获最终结果摘要）：

   ```bash
   codex exec \
     -C "/tmp/codex-wt/${REPO}" \
     -s workspace-write \
     -m gpt-6.2-sol \
     -c model_reasoning_effort=medium \
     -o "/tmp/codex-wt/${REPO}-<task-slug>.last.md" \
     "<任务单>"
   ```

2. **任务单（Task Brief）必须包含的 5 项最小完备信息**：
   - **目标与非目标**：明确要解决的问题、明确禁止触碰的范围与文件（如已应用数据库迁移、公共契约、无关模块）。
   - **代码入口与现状**：给出已核实的文件路径、关键符号/行号与现有契约（不贴整段聊天记录）。
   - **硬性约束**：列出目标仓库 `AGENTS.md` / 相关专题约束（分层边界、禁止 `git commit`、禁止自行启动 `dev` / `watch` 等常驻服务、禁止抑制告警/跳过测试、不可泄露凭据）。
   - **实现要求与测试要求**：要求为行为修复建立可复现失败的自动化测试用例，断言面向真实行为，空测试集视为失败。
   - **验收标准与汇报格式**：要求 Codex 在 worktree 内跑完本项目指定的 Lint/类型检查/单测命令，并在最终回复列出修改文件、核心逻辑、执行的测试命令与剩余风险。

3. **多轮返工与上下文管理**：
   - **优先增量 `resume`**：同一任务发现缺漏、边界 Bug 或测试失败时，用首轮返回的 `session_id` 精准追问，**不要**在 `resume` 中再加 `--worktree`（`--worktree` 会新开空目录）：

     ```bash
     codex exec resume <session_id> \
       -m gpt-6.2-sol \
       -c model_reasoning_effort=medium \
       -o "/tmp/codex-wt/${REPO}-<task-slug>.last.md" \
       "<具体审校问题与预期修复>"
     ```

   - **及时重置会话**：满足以下任一条件时，放弃旧 `session_id`，基于当前 worktree 状态新开一次 `codex exec` 并提供精炼任务单：
     - 切换到不相关的新任务或独立模块；
     - 同一会话返工超过 2 轮仍未收敛、上下文明显膨胀；
     - Codex 出现方向性理解偏差或反复原地打转。

### 阶段 D：独立审校、验证与切回主工作区预览（主代理）

Codex 返回后，主代理按以下门禁独立把关，**全部通过才判定任务完成**：

1. **方向与范围审查**：
   - 运行 `git -C "/tmp/codex-wt/${REPO}" status --short` 与 `git -C "/tmp/codex-wt/${REPO}" diff`，逐文件核对是否严格对齐已确认方案。
   - 检查是否存在范围漂移、无关格式抖动、死代码、硬编码绕过、滥用抑制注解或破坏公共数据契约。
2. **完备性与边界审查**：
   - 核对关键边界：并发/取消/竞态、资源与连接/锁释放、空值与异常降级、数值精度/时区边界、配置对称性等项目关键不变量。
   - 核对新增测试是否真正覆盖行为与回归条件，而不是弱断言或静默跳过。
3. **文档同步与独立自动化验证**：
   - 由主代理同步更新 `CHANGE.md`（未发布小节）及受影响文档（`docs/`、`COMPOSE.md`、`README.md`）。
   - 在 Codex worktree 内独立运行第 3 节对应技术栈的全套验证门禁与 `pre-commit run --all-files`（新增未跟踪文件额外执行 `pre-commit run --files <新增文件列表>`）。涉及数据库或容器编排变化时按需运行隔离集成验收。
   - 验证全部通过后，确认 `git -C "/tmp/codex-wt/${REPO}" status --short` 仅含真实任务改动。
4. **交接至主工作区预览并复位 `idle`**：
   - 先核对主工作区 `git status --short` 干净；若主工作区已有未提交改动，停止并向用户确认，绝不覆盖。
   - 在 Codex worktree 将未提交改动（含未跟踪新文件）临时打包到带标记的 stash，并将 Codex worktree 切回 `idle`：

     ```bash
     git -C "/tmp/codex-wt/${REPO}" stash push -u -m "codex-handoff:<task-branch>"
     git -C "/tmp/codex-wt/${REPO}" checkout idle
     ```

   - 在主工作区切到 `<task-branch>`，核对 `stash@{0}` 确为本次 `codex-handoff:<task-branch>` 后弹出恢复（不触碰用户原有 stash）：

     ```bash
     git checkout <task-branch>
     git stash pop stash@{0}
     ```

   - 此时用户可直接在主工作区检视 diff、运行本地单测或隔离集成验收，而 Codex worktree 已干净停泊在 `idle` 分支。
   - 若用户预览后需要由 Codex 继续修改同一任务：按相反顺序将主工作区未提交改动暂存交回 Codex worktree（主工作区暂存并切回基线分支 → Codex worktree 切到 `<task-branch>` 并恢复暂存 → `codex exec resume` → 验证后再交回主工作区并复位 `idle`）。
5. **配额与用量统计、交付汇报与后续提交**：
   - **每轮任务结束必报配额**：任务收尾汇报前，主代理运行本 skill 附带的统计脚本 [scripts/codex-usage.py](scripts/codex-usage.py)，传入本轮任务涉及的全部 `session_id`（如复用已有会话则加 `:起始轮-结束轮` 切片）：

     ```bash
     python3 <skill-dir>/scripts/codex-usage.py <session_id_1> [<session_id_2> ...]
     ```

   - 报告必须包含**每次 Codex 调用的明细**（非缓存输入 / 缓存输入 / 输出含推理 Token、以及 5h / 7d 配额窗口变化）与**本轮任务汇总 + 当前账户配额快照**：
     - **串行单任务**：直接汇报每次调用的精确 Token 消耗与 5h/7d 窗口百分比变化（`前%→后%，+Δ%`；跨重置窗口时标注“窗口已重置”）。
     - **检测到并发 Codex 会话**：脚本会自动扫描同期其他活跃会话并标注并发告警——此时 Token 明细依然精确归属本任务，而 5h/7d 百分比必须明确标注为**账号级共享快照（含并发消耗）**，严禁将其冒充为本任务独占扣减。
   - 向用户清晰汇报：主工作区当前预览分支、Codex worktree 已停泊在 `idle`、改动摘要、审校与实测结果、**Codex 配额与用量报告**、未验证外部服务或限制。
   - **仅在用户明确授权后**，由主代理在主工作区执行提交与合并。
