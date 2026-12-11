# AGENTS.md 通用参考模板

生成目标项目 `AGENTS.md` 时，按项目真实技术栈与模块边界替换 `<...>` 占位符，并删除无关技术栈示例。

```markdown
# AGENTS.md — <ProjectName> 项目代理开发规范

本文档面向在本仓库协作的 AI Agent，定义项目定位、Git 纪律、工程质量红线、架构边界与文档同步规范。

---

## 1. 项目定位与运行时约束

- **项目目标**：<一句话明确项目目标与核心价值>
- **边界与非目标**：<明确范围边界与暂不覆盖项>
- **锁定运行时与工具链**：<例如：严格通过 `uv run` 使用 `.python-version` 锁定的 Python 3.12 / 严格使用 `pnpm` 与 `.nvmrc` 锁定的 Node 22>

---

## 2. Git 与分支协作纪律

1. **独立任务独立分支**：
   - 每个独立需求、缺陷修复或重构必须新建功能分支，禁止在同一分支混杂无关改动。
   - 分支命名必须使用语义前缀：`feat/`、`fix/`、`refactor/`、`test/`、`chore/`、`docs/`。
   - **禁止**使用 `codex/` 前缀；`idle` 仅用于隔离 worktree 停泊，严禁向 `idle` 提交、合并或推送。
2. **禁止擅自 Git 写操作**：
   - **未经用户明确授权**，严禁执行 `git commit`、`git merge`、`git rebase`、`git push`、`git tag` 或覆盖/丢弃用户未提交改动。
   - 每次任务开始必须实时核对 `git status -sb && git branch -vv && git worktree list`。
3. **多代理分工（如启用）**：
   - 遵循 `codex-delegation` skill（全局或项目级 `.agents/skills/codex-delegation/SKILL.md`）：主代理负责规划、纯文档、Git 管理与独立审校；Codex CLI 仅在隔离 worktree 内实施实质性代码与测试改动。

---

## 3. 代码质量与架构红线

1. **必跑 `pre-commit`**：
   - 每次改动完毕必须执行 `pre-commit run --all-files` 并确保全部钩子通过；严禁 `--no-verify`。
2. **禁止掩盖缺陷**：
   - 禁止随意添加告警抑制或跳过测试注释（Python：`# noqa` / `# type: ignore` / `pytest.mark.skip`；TS：`eslint-disable` / `@ts-ignore`；Go：`//nolint`；Rust：`#[allow(...)]`）。
   - 不触碰无关文件，不提交 `.env`、密钥或大体积临时产物。
3. **架构分层与模块边界**：
   - <列出核心分层目录与单向依赖规则，严禁循环依赖>
   - <列出关键数据契约、错误降级与单测覆盖要求>

---

## 4. 文档与 `CHANGE.md` 同步规范

### 4.1 根目录与 `docs/` 文档规范
- `COMPOSE.md` 维护本项目的部署与启动方式（CLI 与 Docker / Docker Compose）；涉及启动命令、环境变量、端口或容器服务变更时必须同步更新。
- `docs/` 存放具体代码实现架构、业务流程与里程碑计划。
- **使用中文编写，使用简洁的英文文件名**（小写加连字符，如 `architecture.md`）。
- 涉及架构、契约或核心业务流程的改动必须同步更新对应文档。
- 当前文档索引：
  - [COMPOSE.md](COMPOSE.md) — 部署与启动指南（CLI / Docker）
  - [docs/architecture.md](docs/architecture.md) — 系统总体架构与模块边界
  - [docs/workflow.md](docs/workflow.md) — 核心业务流程与数据流
  - [docs/roadmap.md](docs/roadmap.md) — 里程碑执行计划

### 4.2 `CHANGE.md` 更新规范
- 当前目标版本为 **`v0.1.0`**，状态为 **`未发布`**。
- 每次改动必须追加记录到 `CHANGE.md` 顶部的未发布分区（按 `新增 / 变更 / 修复 / 文档` 分类）。
- **当且仅当用户明确宣布发布新版本时**，才汇总未发布改动归档到正式版本号章节，并开启下一版本的未发布分区。
```
