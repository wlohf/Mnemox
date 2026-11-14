# 2026-11-14 知识关联与迁移练习 P0：本地实现记录

> 来源：`docs/learning/2026-11-14_concept-connection-transfer-design-v1.md`、`docs/updates/2026/2026-11-14_memory-focus-and-concept-design-review.md`。
>
> **状态：P0 本地实现、隔离测试；不是线上发布授权或完整的跨场景迁移 P1/P2。** 生产站点当前版本仍是 `b7dbf6d`（长期记忆修复与番茄钟入口）。其他助手对 `backend/app/ai/prompts.py`、`backend/app/routers/chat.py` 及 `docs/learning/` 的未提交改动未被修改、提交或部署。

## 1. 本轮真实实现

- 入口：**教练工作台 → 知识联想**。先查找与当前学习文本相关的用户知识，再显式显示「练一次知识连接」。三种模式：**先看关联／自己解释关系／填空回忆**。每次只产生一条有来源关系题；**不在全局广度摸底聊天中强行插入**。
- 新服务：`backend/app/services/concept_connection_practice.py`。复用 `association_service.find_associations`，只选用户拥有且审核为 `confirmed` 的 `prerequisite_of`（先修）边，且必须有用户的先修笔记、错题或审核通过的关系来源。对没有依据、未确认或跨用户关系**拒绝出题**，不猜因果、不自动建边。来源返回类型、ID、标题及可用的站内路由。
- 新接口：
  - `POST /api/concepts/connection-practice/start`：只读取，参数 `text, mode`，返回关联卡或明确的无证据原因。
  - `POST /api/concepts/connection-practice/submit`：`edge_id, mode, answer, attempt_id(UUID), use_ai`；服务端每次重新验证用户归属、确认状态和来源。生成单条学习事件 `concept.connection_attempt`，记录来源、回答和反馈，**`count_for_mastery=false`**。
  - `DELETE /api/concepts/connection-practice/attempts/{attempt_id}`：只允许本人撤销；保留原事件审计，将 payload 标记为 `revoked`，重复提交原 attempt ID 不会变成第二条。
- 判断规则：填空时优先精确核对规范概念名和用户已有别名（可容忍两侧引号、空白），无需调用模型。用户明确点击「请 AI 判断」时，调用其已有的 coach provider 对“先修作用是否正确”做保守语义评估；仅接受合法 JSON 的 `correct/partial/incorrect/unverified`，18 秒超时/模型无配置/解析失败都返回 `unverified` 和参考关系，**不虚报正确率**。旁边始终提供「只对照参考答案」无模型通道。
- 交互：显示证据来源和可跳转记录；可回答、重试、撤销；遇到困惑可直接看已确认的核心关系，而不是不断追问。UI 不显示自动更新的掌握度，不增加图谱关系边。
- 学习模型安全：后端投影器对 mastery 的事件类型有白名单，`concept.connection_attempt` 不在白名单。新接口不会触发掌握度、关系级持久评分、复习调度或图谱写入。记录只证明**本次回答**，不证明独立掌握。

## 2. 目前明确不做

1. 不把 `related_to`（一般相关）当成因果、必要条件或先修；没有来源不联想。
2. 不对 A/B 节点或关系做永久“已掌握”认证。关系级掌握模型、跨天迁移复测及图谱点亮属于 P1/P2。
3. 不在每条 Coach 模型回复后自动插题，也不改另一个助手正在处理的自适应教学 Prompt；优先完成其既定全局摸底。
4. 不承诺 AI 评审完全正确：属于用户显式触发、可能消耗模型额度的辅助判断。当前自动填空只支持规范名/已有别名，复杂语义需显式选择模型。
5. P0 的「解释」是已确认图谱先修方向的谨慎说明，**不是自动生成未经验证的深层因果机制**。跨领域迁移（如精确设备型号与合同条款版本）将以具体来源和教学验收作为下一阶段条件。

## 3. 测试与质量门槛

- 纯本地 SQLite：无图谱／无来源不出题；确认的 B→A 且有来源才能出三种模式；已确认的 `ConceptSourceEvidence` 可以作为来源；关系变成 pending 后不出题。
- 正确别名和规范名的填空；无模型自连不假评判；mock 模型返回 partial；模型非 JSON 自动降级 unverified。
- 完成一次实际练习，稳定 UUID 重试不会创建第二条；撤销仅限本人；跨用户盗用边 ID、撤销他人练习均被拒绝；提交前后 `user_concept_state.mastery_estimate/attempt_count/correct_count` 不变。
- 前端用真实 React/DOM 测三种基本交互、无来源时不出题、模型选用与撤销。
- 后端 `test_concept_connection_p0.py`、原有 `test_association_engine.py`、`test_concept_graph.py`、`test_projection_outbox.py` **48 passed**；前端专项 **12 passed**，最终全量 **108 files / 645 passed**；ESLint、汉英 UI 审计 **2636 条**、生产构建全部通过。真实用户 Key、模型付费请求和线上数据库**没有用于 P0 测试**。
- **真实 Chromium 浏览器闭环已通过：16 checkpoints passed，0 JS error，0 HTTP 5xx**。新增 P0 4 项：无来源拒绝出题、有确认关系/本人笔记证据才生成、浏览器真实填空提交返回评价、不修改掌握度及 DELETE 200 撤销/前端恢复、390px 手机端截图。原 Stage7 的记忆、番茄钟、MCP 令牌及同步等 12 项原有检查继续通过。测试只用独立临时用户和 SQLite，最后自动删除。
- **此前阻塞的原因已确认并解决**：远程 devspace sidecar 的 cgroup `TasksMax=128`，E2E 同时启动 Python/Vite/Chromium 及 aiosqlite 工作线程时触发 `RuntimeError: can't start new thread`。测试现在放在测试期间才存在的独立 systemd transient scope 中（`TasksMax=320`），执行完成 scope 自动退出、生产服务设置未改。运行脚本：`systemd-run --scope --quiet --unit=mnemox-p0-browser-<唯一时间戳> --property=TasksMax=320 /bin/bash -c 'cd /home/cloudcli/projects/mnemox && MNEMOX_STAGE7_ALLOW_SYNTHETIC_WRITES=1 node frontend/scripts/selftest-stage7.mjs'`；不得设置外部测试 Base URL。原失败脚本结果不能计为通过，以最后真实验证记录为准。
- 验收证据：`output/stage7-browser/run-1BRlq0/summary.json`，`connection-p0-1440-zh-answered.png`、`connection-p0-390-zh.png`。以上是隔离开发环境视觉/交互验收，不等于真实付费模型质量或生产用户数据验证。

## 4. 上线前／下次体验

1. 先用临时用户数据在浏览器实际检查 Agent 工作台三种模式、来源链接、无数据状态、移动布局和撤销后即时反馈；再按发布标准选择生产镜像。
2. 用户真实账号需要已有的**已确认先修关系 + 旧笔记/错题或确认的关系来源**才能生成题。空知识库返回“缺乏依据”，不是系统故障。
3. 优先真实测试 3 组关系：RAG 的实体身份校验（须真正有先修关系来源，不能把相关性当先修）、Tool Calling 的参数校验/执行边界、Python async 的 I/O 等待与阻塞；如果这些关系不满足门槛，应先补来源或使用独立教学，不应强行伪造。
4. 检查付费模型预估费用和频率限制（当前只能用户主动点击触发，没有 P1 的日预算或模型质量真实验收）。生产上线需独立授权。

## 5. 已知限制和后续

- P0 没有引入额外数据库表/迁移；但新增学习事件会进入正常事件审计和轻量投影队列，不会进入 mastery 计分类型。
- 语义反馈是模型意见，**不是地面真值**；无模型或无法解析时明确回到人工自检。
- P1 再根据用户实测判断是否增加关系级复测、可解释评分依据与可撤销弱点记录；P2 进一步设计真正的**跨领域举一反三**、薄弱关系推荐和图谱交互，不能把一次填空误作迁移能力。

## 6. 2026-11-14 无证据入口可发现性热修复

生产只读汇总核查发现已有 20 个概念、11 条已确认先修边，但当时没有笔记/错题概念挂接或已确认的关系来源。因此原先 `AssociationRecall` 只在已有可返回联想时挂载 `ConceptConnectionPractice`，会让正常用户**完全看不见新功能**。这不是应当通过放宽证据门槛解决的问题。

- 改为在「教练工作台 → 知识联想」**始终显示**「练一次知识连接」，没有输入时生成按钮禁用，避免空请求。
- 没有可靠依据时，明确显示后端原始原因，并提供到 `/graph`（确认先修关系）和 `/notes`（创建包含先修概念名的学习笔记）的站内导航；**不创建假题目、不创建永久图谱边、不虚增掌握度**。
- 英文界面补齐无证据解释与导航文案；基本关联出题/提交/撤销逻辑不变。
- 新增前端回归测试，隔离真实 Chromium/HTTP 增加「无证据时入口仍可见」检查：**17/17 checkpoints passed**，无 JS 异常和 API 5xx，使用独立临时系统运行空间且 SQLite 数据已清除。
- 单 worker 全量前端 **108 files / 646 tests passed**，ESLint、i18n 文案审计及 TypeScript/Vite 构建通过；P0 后端未改动（之前 48 项回归和接口验收通过）。

此修复仅改变前端展示和可发现性。旧版后端 `c24540c` 可以继续运行，无需数据库迁移或重启后端；发布验证应分别记录前后端实际镜像版本。
