# COMPOSE.md 通用参考模板

初始化新仓库时按项目实际启动方式裁剪 `<...>` 占位符，确保 **CLI 方式**与 **Docker / Docker Compose 方式**均可直接照抄运行。若项目初期尚未编写 `Dockerfile` / `compose.yaml`，保留对应章节结构并标注“待补充”与预期服务拓扑，避免遗漏。

```markdown
# 启动与部署（COMPOSE.md）

> 一句话概括本项目的核心运行形态（例如：无状态 HTTP API 服务 / 常驻后台 Worker + 一次性前置迁移任务 / 命令行工具）。

## 1. 开发环境准备

安装 `<核心工具链，如 uv / pnpm / go / cargo>`、`pre-commit` 与 `Git`；运行时版本由 `<.python-version / .nvmrc / rust-toolchain.toml>` 锁定为 `<版本号>`。在项目根目录执行：

```sh
# 安装依赖与本地门禁
<依赖安装命令，如 uv sync --locked / pnpm install --frozen-lockfile>
pre-commit install
pre-commit run --all-files
```

> 提示：`pre-commit run --all-files` 仅覆盖 Git 已跟踪文件，新增未跟踪文件请补充执行 `pre-commit run --files <文件...>`。

---

## 2. 本地配置准备

```sh
cp .env.example .env
# 按需编辑 .env，填入必需的连接串、端口或凭据（严禁提交 .env）
```

| 环境变量 | 必填 | 默认值 | 说明 |
| :--- | :--- | :--- | :--- |
| `<APP_ENV>` | 否 | `development` | 运行环境标识 |
| `<DATABASE_URL>` | 是 | — | 数据源连接地址 |

---

## 3. CLI 启动方式

完成依赖安装与 `.env` 配置后，可通过以下 CLI 入口直接运行（约定退出码：`0` 成功，`1` 运行/连接失败，`2` 配置错误）：

| 入口 | 用途 |
| :--- | :--- |
| `<cli-cmd> --help` | 查看全部子命令与参数说明 |
| `<cli-cmd> validate-config` | 校验 `.env` / 配置文件合法性 |
| `<cli-cmd> check` | 外部依赖与基础设施连通性自检 |
| `<cli-cmd> serve` | 启动主服务 / 常驻进程 |

```sh
# 1. 校验配置与依赖连通性
<cli-cmd> validate-config
<cli-cmd> check

# 2. 启动服务（开发/前台运行）
<cli-cmd> serve
```

---

## 4. Docker / Docker Compose 部署方式

### 4.1 服务拓扑

基础 `compose.yaml` 包含以下服务（按项目实际增删）：

- `migrate`（可选，一次性前置任务）：`restart: "no"`，在业务服务启动前执行数据库迁移或初始化；失败以非零退出并阻断业务服务启动。
- `app`（核心服务）：挂载只读配置/环境变量，`depends_on: migrate (service_completed_successfully)`，`restart: unless-stopped`。

### 4.2 构建、启停与运维命令

```sh
# 1. 构建镜像
docker compose build

# 2. （可选）启动前校验配置与连通性
docker compose run --rm app validate-config
docker compose run --rm app check

# 3. 后台启动全部服务
docker compose up -d

# 4. 查看容器状态与实时日志
docker compose ps -a
docker compose logs -f --tail 100

# 5. 停止并清理容器（保留数据卷；如需一并清理数据卷加 -v）
docker compose down
```

### 4.3 升级与常见运维说明

- 升级镜像并重建：`docker compose up -d --build --remove-orphans`
- 手工执行一次性任务（如迁移/回填）：`docker compose run --rm migrate <subcommand>`

---

## 5. 隔离 Compose 验收（可选）

若项目提供 `compose.test.yaml`（使用隔离测试依赖、不读取真实 `.env`），可通过独立 project name 运行冒烟或集成验收：

```sh
docker compose -p <repo>-smoke -f compose.yaml -f compose.test.yaml up --build --abort-on-container-exit
docker compose -p <repo>-smoke -f compose.yaml -f compose.test.yaml down --volumes
```
```
