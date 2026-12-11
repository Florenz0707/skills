---
name: project-init
description: >-
  跨技术栈新项目标准化初始化工作流。当用户要求初始化新仓库、建立团队/Agent 开发规范、搭建文档体系与 pre-commit 门禁、适配 codex-delegation 并检索项目适用外部 skills 时激活。遵循“先对齐、后落盘、不擅自提交”原则，按项目技术栈（Python/Node/Go/Rust 等）生成 AGENTS.md、README.md、COMPOSE.md、CHANGE.md、docs/ 核心文档、.pre-commit-config.yaml 与 .agents/skills/codex-delegation/SKILL.md，并引导筛选安装外部优质 skills。
---

# Project Init — 跨技术栈项目标准化初始化规范

本 skill 固化一套可复用于任意代码仓库的初始化流程，确保项目从 Day 0 起具备清晰的 Agent 协作规则、文档体系、部署启动说明、自动化质量门禁与多代理协作配置。

## 核心原则

1. **先对齐、再落盘**：在写入文件前，先探测仓库现状并与用户简短确认关键边界（技术栈、文档初始清单、部署方式、`pre-commit` 钩子策略、是否需要 `codex-delegation` 与外部 skills）。
2. **禁止擅自 Git 写操作**：初始化产生的文件保持未提交状态交由用户审阅；**未经用户明确授权**，严禁执行 `git commit`、`git merge`、`git push` 或 `git tag`。
3. **Day-0 可验证**：初始化必须包含最小可运行的包入口与冒烟测试，并实际跑通 `pre-commit` 全套钩子（未提交仓库使用 `pre-commit run --files <全部文件>`，已跟踪仓库使用 `pre-commit run --all-files`），不留“配了但跑不通”的死配置。

---

## 标准 6 步初始化流程

### 第 1 步：现状探测与轻量对齐

先用只读命令探测仓库状态与本机工具链：
- 检查 `git status -sb`、`git branch -vv`、根目录现有文件与 `.agents/skills/`。
- 检查本机相关工具（如 `uv` / `pnpm` / `go` / `cargo` / `docker` / `pre-commit` / `codex` / `npx`）。

随后与用户确认以下最小必要决策（若用户已在首条需求中明确，跳过已定项）：
1. **项目定位与目标技术栈**（语言、锁定版本号、包管理工具）。
2. **`AGENTS.md` 约束强度**（默认采用标准严格版：分支前缀 `feat/`、`fix/`、`refactor/`、`test/`、`chore/`、`docs/`，禁 `codex/`；禁擅自提交合并；必跑 `pre-commit`；禁随意抑制告警）。
3. **文档初始清单**（默认根目录落盘 `AGENTS.md`、`README.md`、`COMPOSE.md`、`CHANGE.md`，`docs/` 落盘 `docs/architecture.md`、`docs/workflow.md`、`docs/roadmap.md`，中文编写、简洁英文命名）。
4. **`.pre-commit-config.yaml` 钩子策略**（默认基础文件检查 + 本地工具链驱动的格式化、Lint/语法、类型检查与快速单测）。
5. **是否适配 `codex-delegation`**（已安装全局 `codex-delegation` 时可直接复用；如需项目定制门禁/参数，再落盘项目级 `.agents/skills/codex-delegation/SKILL.md`）。
6. **是否检索外部适用 skills**（默认检索并输出带安装量与来源的候选清单，由用户挑选后决定安装到项目级或全局）。

---

### 第 2 步：搭建最小工程底座与 `.pre-commit-config.yaml`

根据确认的技术栈，参考 [references/pre-commit-stacks.md](references/pre-commit-stacks.md) 创建：
1. 版本锁定与忽略文件（如 `.python-version` / `.nvmrc` / `rust-toolchain.toml` 与 `.gitignore`）。
2. 最小可构建包配置与冒烟测试（确保格式化、Lint、类型检查、单测从 Day 0 即可实际运行并绿灯通过）。
3. `.pre-commit-config.yaml`：
   - 通用文件卫生钩子（`pre-commit-hooks`：YAML/TOML/JSON 校验、行尾换行与尾空格清理、大文件限制、私钥检测、合并冲突标记检查）；
   - 技术栈本地钩子（格式化 + Lint/语法 + 静态类型检查 + 快速单元测试，排除耗时/联网测试）。
4. 安装依赖并执行 `pre-commit install`。

---

### 第 3 步：创建根目录治理文档与 `docs/` 核心文档

1. **`AGENTS.md`**：参照 [references/agents-template.md](references/agents-template.md)，针对本项目填入：
   - 项目定位、技术栈与运行时硬约束；
   - Git 分支命名（`feat/`、`fix/`、`refactor/`、`test/`、`chore/`、`docs/`，禁 `codex/`）与禁止擅自提交/合并规则；
   - 每次改动必跑 `pre-commit`、架构分层单向依赖、禁止随意抑制告警/跳过测试；
   - 主代理与 Codex 分工约定（如启用 `codex-delegation`）；
   - `docs/`、`COMPOSE.md` 索引与同步更新规范、`CHANGE.md` 未发布记录规范。
2. **`README.md`**：面向人的项目简介、核心功能、目录概览、环境要求与快速开始命令、文档导航（链接到 `COMPOSE.md` 与 `docs/`）。
3. **`COMPOSE.md`**：参照 [references/compose-template.md](references/compose-template.md)，完整描述项目的部署与启动方式：
   - 开发环境准备与本地配置（`.env.example` → `.env`、配置校验与连通检查）；
   - **CLI 启动方式**：便利入口命令速查表、常用启动/调试/运维命令与退出码约定；
   - **Docker / Docker Compose 方式**：服务拓扑说明、镜像构建、前置初始化/迁移任务、启停与日志查看命令、清理方式；
   - （如适用）隔离 Compose 冒烟/集成验收流程。
4. **`CHANGE.md`**：参照 [references/change-template.md](references/change-template.md)：
   - 初始基线记为 **`## [v0.1.0] - 未发布`**；
   - 写明规则：每次改动均追加记录到未发布分区；**当且仅当用户明确宣布新版本发布时**，才汇总未发布改动并归档到正式版本号。
5. **`docs/` 核心文档**（**中文编写、简洁英文文件名**）：
   - `docs/architecture.md`：总体架构、技术栈、分层依赖与核心模块职责；
   - `docs/workflow.md`：核心业务流程、数据流与异常/边界处理；
   - `docs/roadmap.md`：按里程碑编排的执行计划与验收标准。

---

### 第 4 步：适配 `codex-delegation`（按需）

若项目启用双层协作：
- 若已安装全局通用 `codex-delegation` skill 且无特殊项目覆盖项，可直接复用，只需在 `AGENTS.md` 中声明项目专属门禁命令与边界约束；
- 若项目需要独立覆盖规则，参照 [references/codex-delegation-template.md](references/codex-delegation-template.md) 创建 `.agents/skills/codex-delegation/SKILL.md`，将 worktree 路径替换为 `/tmp/codex-wt/<repo>`，按真实技术栈替换环境准备命令、独立验证门禁、告警抑制禁止项与领域审校清单，**彻底清除任何其他技术栈的残留内容**。

---

### 第 5 步：全量门禁实测

运行全部自动化检查并确认 100% 通过：
- 若仓库尚无初始提交（unborn branch），显式传入全部新文件执行：`pre-commit run --files <全部初始化文件>`；
- 若仓库已有跟踪文件，执行：`pre-commit run --all-files`（对新增未跟踪文件补跑 `--files`）。
- 如有格式自动修复或检查报错，修复后复跑至全部 `Passed`。

---

### 第 6 步：检索并推荐项目适用外部 Skills

结合项目技术栈与领域特征，使用 `npx skills find <keyword>`（参考 `find-skills` 规范与 `skills.sh`）检索优质外部 skills：
1. **质量把关**：优先筛选安装量高（如 1K+ 或知名官方/权威组织维护）、内容与本项目强相关的技能，避免推荐来历不明或与技术栈无关的技能。
2. **呈现候选清单**：整理表格向用户汇报（技能名、来源仓库、安装量、适用场景、建议安装位置：项目级 `.agents/skills/` 或全局）。
3. **按用户勾选安装**：待用户挑选后再执行 `npx skills add ...` 安装（项目级默认不加 `-g`，全局加 `-g`）。

---

## 完成汇报清单

初始化完成后，向用户简明汇报：
1. 已创建/更新的文档（含 `COMPOSE.md`）、工程配置与 skill 文件清单；
2. `pre-commit` 与冒烟测试实测结果；
3. 外部 Skills 候选推荐表（等待用户勾选）；
4. Git 状态说明（所有改动未提交，等待用户审阅并授权首个基线提交；若后续使用 `codex-delegation`，提醒在首个基线提交后再初始化 `/tmp/codex-wt/<repo>` 的 `idle` worktree）。
