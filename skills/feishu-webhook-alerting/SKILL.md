---
name: feishu-webhook-alerting
description: >-
  跨项目通用的飞书自定义机器人 Webhook 告警与服务停滞巡检规范。在任何后端服务、数据同步任务、常驻 Worker 或批处理项目中接入飞书故障告警、持续重试提醒、宕机/假死兜底巡检及统一卡片消息格式时激活。
---

# 飞书自定义机器人告警与巡检规范（跨项目通用）

本 skill 沉淀后端服务与常驻任务接入飞书自定义机器人（Webhook）的架构分层、统一消息格式、安全脱敏、防刷屏状态机与测试门禁，适用于 Python、Go、TypeScript、Java 等任意技术栈。

## 1. 架构分层原则（禁止污染业务层）

服务告警必须拆分为**横切观察者层**与**外部兜底巡检层**，业务领域层、协议编解码层和数据访问层不得直接依赖飞书客户端：

1. **进程内告警（横切层）**：
   - 将通知器作为观察者挂接在统一的结构化日志/事件出口（如 `emit()` / logger sink），由进程入口层（CLI / `main` / 服务启动器）装配。
   - 覆盖场景：致命异常退出、启动前置迁移失败、外部依赖连续重试超阈值、业务捕获降级告警。
2. **外部宕机与假死巡检（独立只读任务层）**：
   - 进程被 OOM `SIGKILL`、宿主机断电或死锁卡死时，进程内来不及发通知。
   - 通过独立常驻 `monitor` 服务或外部探针周期检查：① 依赖基础设施连通性；② 业务进度水位新鲜度（如数据库游标/心跳时间戳滞后）。
   - 巡检任务必须使用**只读事务 / 只读探针**，且不因单轮探测失败而退出，才能发出“故障 + 恢复”闭环通知。

## 2. 统一消息格式规范（强约束）

统一使用飞书 **`interactive` 交互卡片**（`msg_type: "interactive"`），所有场景（致命失败、持续重试、降级警告、外部巡检、恢复通知、演练测试）必须遵守完全一致的简短标题与 6 行正文结构：

### 2.1 卡片标题与颜色映射

```text
[{ProjectName}] {中文主题}
```

级别通过卡片标题栏颜色（`header.template`）直观区分，不在标题中堆叠多层方括号：

| 场景类别 | `header.template` | 对应语义 | 示例标题 |
| :--- | :--- | :--- | :--- |
| 致命退出 / 迁移失败 / 外部巡检异常 | `red` | 严重 | `[MyService] 同步操作失败` |
| 持续重试超阈值 / 业务降级告警 | `orange` | 警告 | `[MyService] 外部服务持续重试` |
| 重试恢复 / 外部巡检恢复 | `green` | 恢复 | `[MyService] 外部服务已恢复` |
| 连通性演练测试（`test-alert`） | `blue` | 测试 | `[MyService] 飞书告警连通测试` |

### 2.2 卡片正文（固定 6 行）

```text
环境：{env_label}
来源：{source}
事件：{event}
摘要：{summary}
详情：{details}
时间：{YYYY-MM-DD HH:MM:SS CST (UTC+8)}
```

- **环境（`env_label`）**：标识运行环境或实例（如 `prod`、`staging`、`local`），固定置顶在正文第一行。
- **来源（`source`）**：标识发出方与作用域（如 `syncer (eth)`、`migration-upgrade`、`monitor`、`test-alert`）。
- **事件（`event`）**：稳定可检索的机器事件名或巡检键（如 `syncer_failed`、`stagnation:eth:confirmed`、`connectivity:postgres`、`alert_test`）。
- **摘要（`summary`）**：面向运维的一句话可读中文说明，优先复用项目统一摘要器。
- **详情（`details`）**：以 `, ` 连接的脱敏 `key=value` 诊断信息（如 `error=ReadTimeout, retry_count=5, sqlstate=08006, duration_seconds=960`）；无附加项时填 `-`。
- **时间**：统一转换为东八区（`UTC+8`），格式固定为 `YYYY-MM-DD HH:MM:SS CST (UTC+8)`，便于值班人员直接对照排查。

## 3. 安全、加签与脱敏约束

1. **Webhook URL 校验**：
   - 留空即静默禁用告警（零网络开销、零副作用），不阻塞本地开发与离线测试。
   - 仅允许 `https://`，禁止内嵌 `user:pass@` 或 `#fragment`；配置报错仅报键名，绝不回显 URL 或密钥。
   - 配置对象中 URL 与 Secret 字段禁用默认 `repr` / 序列化输出。
2. **飞书官方 HMAC-SHA256 加签**：
   - 配置 `FEISHU_WEBHOOK_SECRET` 时，在顶层 JSON 附加字符串 `timestamp`（秒级 Unix 时间戳）与 `sign`：
     - `string_to_sign = f"{timestamp}\n{secret}"`（UTF-8 编码作为 HMAC 密钥）
     - `sign = base64(HMAC-SHA256(key=string_to_sign, msg=b""))`
   - 若填写了 `FEISHU_WEBHOOK_SECRET` 但未填 `FEISHU_WEBHOOK_URL`，启动即报配置错误。
3. **双重内容脱敏**：
   - 所有进入卡片标题和正文的字段，先经过统一日志脱敏（屏蔽 URL、密码、Token、DSN 等敏感信息），再显式将任何意外出现的 `secret` 子串替换为 `[REDACTED]`。
   - 不直接序列化外部库原始异常文本，仅输出受控错误类型、状态码（HTTP / SQLSTATE / RPC code）和代码位置。
4. **网络隔离**：
   - HTTP 客户端显式关闭环境代理自动劫持（如 `httpx` 设置 `trust_env=False`），严格限制超时（默认 5 秒）。
   - 校验飞书响应：HTTP 2xx **且** JSON 体中 `code == 0` 或 `StatusCode == 0` 才视为投递成功。

## 4. 可靠性、降噪与防递归机制

1. **故障绝对隔离（禁止反噬主流程）**：
   - 日常告警发送必须捕获所有网络/超时/解析异常，失败时仅写一条本地 `WARNING` 日志（固定事件名如 `alert_delivery_failed`）。
   - 告警处理器入口必须**显式跳过 `alert_delivery_failed`**，彻底杜绝“发送失败 → 记日志 → 再次触发告警”的无限递归。
2. **同步与异步发送边界**：
   - **致命退出路径**（进程即将 `return 1/2` 或退出）：使用短超时**同步发送**，确保进程退出前消息可靠发出；常驻进程优雅停机前调用 `drain()` 等待在途异步通知完成（受超时上限保护）。
   - **运行期警告/恢复**：异步派发，设置并发上限（如最多 32 个在途任务防内存积压），并保证**同一告警键串行保序**（避免“恢复卡片”早于“故障卡片”到达群聊）。
3. **防刷屏与恢复闭环**：
   - **进程内重试**：仅当 `retry_count >= ALERT_RETRY_THRESHOLD`（默认 5）时触发橙色警告，并在 `ALERT_COOLDOWN_SECONDS`（默认 900s）内冷却去重；通道恢复正常后发送绿色恢复卡片并重置冷却。
   - **外部巡检双态状态机（`OK` ↔ `FIRING`）**：
     - 连续失败达到 `ALERT_CONSECUTIVE_FAILURES`（默认 2 次）才转 `FIRING` 发红色卡片（防单次抖动误报）。
     - 持续 `FIRING` 超过冷却时间重发提醒（附持续故障秒数 `duration_seconds`）。
     - 恢复后转 `OK` 立即发绿色恢复卡片（附总故障时长）。
   - **水位停滞阈值设定原则**：停滞阈值必须大于正常业务推进周期的 2 倍以上（例如慢 finality 链或定时任务周期），避免周期性假阳性。

## 5. 标准环境变量契约与演练命令

建议跨项目保持一致的环境变量命名：

| 变量名 | 默认值 | 说明 |
| :--- | :--- | :--- |
| `FEISHU_WEBHOOK_URL` | 空（禁用） | 飞书自定义机器人 `https://` Webhook URL |
| `FEISHU_WEBHOOK_SECRET` | 空（不加签） | 飞书机器人签名校验密钥 |
| `ALERT_ENV_LABEL` | `prod` | 环境/实例标签（`prod` / `staging` / `dev`） |
| `ALERT_COOLDOWN_SECONDS` | `900` | 同键告警冷却重发间隔（秒，`60..86400`） |
| `ALERT_RETRY_THRESHOLD` | `5` | 外部故障连续重试告警阈值（`1..100`） |
| `ALERT_CONSECUTIVE_FAILURES` | `2` | 外部巡检连续失败防抖次数（`1..10`） |
| `ALERT_TIMEOUT_SECONDS` | `5` | 单次飞书 HTTP 请求超时（秒，`1..30`） |

**必备演练命令（`test-alert`）**：
- 每个接入项目都应提供一条独立命令（如 `<cli> test-alert`）：未配 URL 时报配置错误（退出码 2）；发送一条蓝色测试卡片，失败时**显式返回非 0 退出码**并输出诊断原因，方便上线前一键验证 Webhook URL、加签密钥与容器出网连通性。

## 6. 最小测试核对清单

接入完成后，必须使用离线 HTTP Mock（如 `httpx.MockTransport`）覆盖以下测试：

- [ ] 配置校验：留空禁用、非 HTTPS / 内嵌凭据 / 仅配 Secret / 换行符 / 数值越界均报错且不泄露敏感值。
- [ ] 加签校验：验证 `sign_feishu_webhook(timestamp, secret)` 与标准 HMAC-SHA256 Base64 结果一致。
- [ ] 格式与脱敏：验证标题 `[Project] 主题`、固定 6 行正文（首行 `环境：...`）、`CST (UTC+8)` 时间格式，且 URL/密码/Secret 被彻底脱敏。
- [ ] 隔离与防递归：HTTP 500、飞书返回非 0 `code`、请求超时均不抛异常且不递归触发告警；`test-alert` 失败时正确返回非 0。
- [ ] 状态机：验证连续失败防抖、冷却去重、冷却到期重发、恢复通知及同 key 顺序性。
