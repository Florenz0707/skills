# Personal Agent Skills

个人 Agent Skills monorepo，遵循开放的 Agent Skills 目录规范（`skills/<name>/SKILL.md`），通过软链接分发到本机各类 AI Agent 工具，同时天然兼容 `npx skills` 生态。

## 目录结构

```text
.
├── Makefile                    # 常用命令入口
├── external-skills.txt         # 第三方 skills 安装清单（不囤源码）
├── templates/skill/            # 新建 skill 模板
├── scripts/
│   ├── sync.sh                 # 幂等软链分发到各 Agent 目录
│   ├── new-skill.py            # 从模板创建新 skill
│   ├── validate.py             # 校验 frontmatter、链接、路径与敏感信息
│   ├── gen-readme.py           # 自动更新下方技能索引表
│   └── install-external.sh     # 按清单安装第三方 skills
├── .github/workflows/          # CI 自动校验
└── skills/                     # 自研 skills 源码
```

## 快速开始（新机器恢复）

```bash
git clone <your-repo-url> ~/Github_Repos/skills
cd ~/Github_Repos/skills

# 1. 预览软链同步结果
make dry-sync

# 2. 同步自研 skills 到本机 Agent 目录
make sync

# 3. （可选）按清单安装第三方 skills
make install-external
```

也可以在不 clone 仓库的情况下，通过 `npx skills` 按需安装单个 skill：

```bash
npx skills add <your-github-user>/skills
```

## 常用命令

| 命令 | 说明 |
| :--- | :--- |
| `make sync` | 将 `skills/*` 逐个软链到本机已检测到的 Agent 目录，并清理断链 |
| `make dry-sync` | 仅预览 `make sync` 将执行的操作，不改动文件 |
| `make unsync` | 移除指向本仓库的所有软链（不影响第三方 skills） |
| `make new NAME=my-skill` | 基于模板创建新的 skill 骨架 |
| `make check` | 校验所有 skills 的结构、frontmatter、相对链接及硬编码路径/密钥 |
| `make docs` | 自动扫描 `skills/*/SKILL.md` 并刷新下方索引表 |
| `make install-external` | 执行 `external-skills.txt` 中记录的第三方 skill 安装命令 |

### 自定义同步目标目录

`scripts/sync.sh` 默认自动同步到：
- 始终启用：`~/.gemini/config/skills`（Antigravity）、`~/.agents/skills`（通用标准目录）
- 按需启用（仅当宿主目录存在时）：`~/.claude/skills`、`~/.codex/skills`、`~/.cursor/skills`

可通过环境变量覆盖目标目录（冒号分隔）：

```bash
SKILL_TARGETS="$HOME/.gemini/config/skills:$HOME/.claude/skills" make sync
```

## Skills 索引

<!-- SKILLS_TABLE_START -->
| Skill | 说明 |
| :--- | :--- |
| [`codex-delegation`](skills/codex-delegation/SKILL.md) | 跨项目通用的主代理与本机 Codex CLI 隔离 worktree 双层协作规范。当用户在任意 Git 仓库中沟通代码功能开发、缺陷修复、重构或自动化测试需求时激活：由主代理对齐需求与计划、派发 Codex 在独立 Git worktree 中修改代码，验收后切回 idle 并将主工作区切至含未提交改动的任务分支供预览；纯文档更新、简单配置和 Git 操作直接由主代理完成，不调用 Codex。 |
| [`feishu-webhook-alerting`](skills/feishu-webhook-alerting/SKILL.md) | 跨项目通用的飞书自定义机器人 Webhook 告警与服务停滞巡检规范。在任何后端服务、数据同步任务、常驻 Worker 或批处理项目中接入飞书故障告警、持续重试提醒、宕机/假死兜底巡检及统一卡片消息格式时激活。 |
| [`project-init`](skills/project-init/SKILL.md) | 跨技术栈新项目标准化初始化工作流。当用户要求初始化新仓库、建立团队/Agent 开发规范、搭建文档体系与 pre-commit 门禁、适配 codex-delegation 并检索项目适用外部 skills 时激活。遵循“先对齐、后落盘、不擅自提交”原则，按项目技术栈（Python/Node/Go/Rust 等）生成 AGENTS.md、README.md、COMPOSE.md、CHANGE.md、docs/ 核心文档、.pre-commit-config.yaml 与 .agents/skills/codex-delegation/SKILL.md，并引导筛选安装外部优质 skills。 |
<!-- SKILLS_TABLE_END -->
