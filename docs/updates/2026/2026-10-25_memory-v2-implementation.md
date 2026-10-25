# Memory V2：多粒度召回、快速决策与按需图谱

日期：2026-10-25。基于 main/ecf160b，在 feat/memory-v2-20261025 隔离实现。
本次交付为代码与回归验证，未修改线上配置、未部署。

## 目标与边界

在既有 SQL 原始记录、ConversationSummary、UserMemory、Experience、
BehavioralHypothesis、MemoryDeclaration 和 ContextBuilder 上增量改造。
不新增永久用户事实表，不把阶段性推断晋升为确定事实，不改变掌握度更新规则。

原始记录、摘要、事实、经历作为不同粒度的检索来源。已有摘要、假设和画像生成流程继续复用；
不强制每条信息都经过五层抽象，也不在每次查询时遍历全部层次。

## 实现

### 1. 统一来源与权威回读

memory_source_service.py 生成 MemoryDocument：source、kind、content、内容版本指纹、
conversation_id。版本覆盖实际内容及关键元数据，不仅依赖秒级 updated_at。

来源类型：

- memory：已确认、当前有效的用户事实，沿用声明审核、到期和资料范围过滤。
- history：生成的会话摘要，明确标记 generated_summary。
- raw：用户或助手原文，分别标记 user_report / assistant_output。
- experience：通过 live_experiences 核对当前来源与版本的经历，受理解功能与用户消费开关限制。

索引只返回来源 ID、版本和相似度。回答文本始终从 SQL 回读；
删除、撤回、过期、未生效声明、跨用户命中及过期索引版本不会进入回答。

### 2. 关键词与语义融合

memory_retrieval_service.py 将 SQL 关键词候选与语义候选按 RRF 融合。
语义命中经过生命周期校验，不再要求与查询存在关键词重合。
聊天、Coach、记忆查询工具和跨对话查询共用相关来源规则。

关键词路径仍使用现有 SQL 匹配，尚未引入新的 FTS5 / PostgreSQL FTS 迁移。
语义路径使用独立 Chroma 集合 maieutor_memory_<provider/model fingerprint>，
不与资料、知识对象集合混用。查询按 user_id 与 kind 过滤。
仅缓存最多 64 个按租户、模型指纹和查询哈希隔离的查询向量，不缓存事实有效性或回答文本。

长原文返回查询命中位置附近的片段，并保留消息 ID、摘录偏移和完整来源版本。
索引每个来源的文本输入默认最多 6000 字符；更长消息的尾部仍可通过 SQL 匹配与原文工具回查。
自动历史检索根据历史／延续／关联问题触发；需要深入处理时最多补查一轮。

### 3. Jev 只读决策

memory_decision_service.py 按 TypeSafe HTTP 契约调用 POST /v1/systemone。
一次请求批量询问候选相关性、是否与查询显式前提冲突，以及是否存在个人历史证据缺口。

- off：不调用外部决策模型。
- shadow：记录建议，不改变筛选结果或触发额外检索。
- active：相关项保留；极低相关项可排除；冲突、不确定、被截短候选保留并标记复核。
- 全部被排除时保留候选供复核。纠正、状态、完整假设及锁定事实不由此门控删除。
- 超时、缺少密钥、HTTP / schema / 概率异常时保留基础结果。
- 门控没有确认、覆盖、删除记忆或更新掌握度的权限。
- 相关性／冲突阈值为可调工程初值，不是对记忆任务已经校准的准确率保证。

外部判断结束后，共享上下文再次回源。若用户在等待时修正了记忆，
用最新内容并忽略旧内容的排除建议；已删除或已失效来源直接丢弃。
证据缺口交给当前配置的回答模型结合检索结果分析，不自动创建新的永久结论。

### 4. 后台投影同步

MemoryIndexWorker 随应用生命周期启动与停止，仅在启用语义功能且非测试环境时启动。
复用既有 RAG embedding 配置，不新增凭证存储或 embedding 依赖。

- 按用户轮转；每轮默认最多 32 次来源 embedding 更新。
- 各类整数来源按 ID 分页，经历按字符串 ID 分页，不限于最新 N 条。
- 未变更指纹跳过；已删除、失效或不再允许消费的来源从投影清理。
- SQL 会话在 embedding 调用前关闭；失败扫描不会执行破坏性全量清理。
- embedding 返回后再次检查账号是否激活及来源版本，避免账号停用或来源变更期间回写旧投影。
- 新消息即使尚未摘要、索引尚未同步，仍可由当前历史或 SQL 回查获得。
- 账号擦除覆盖所有已知命名模式的新旧记忆集合，保留其他用户内容；
  未知集合继续沿用原来的拒绝清理策略。

### 5. Graphiti 按需调用

保留既有 GRAPHITI_EPISODES_ENABLED 和用户 graph_enabled / consume_enabled 条件。
简单问题使用 SQL 及可选语义召回；关联、变化、跨经历比较或门控请求深入处理时尝试图谱。
图谱查询有独立超时，默认 0.8 秒，失败仍回退 SQL。
图上共同实体是召回线索，不证明因果，也不自动合并跨经历真值。
GraphitiTemporalService 的实验性时态声明接口继续保持原有边界。

### 6. 历史加载

load_coach_history 不再读取 covers_until_message_id 已经完整摘要覆盖的原文。
所有尚未摘要的消息仍完整保留，避免静默丢失。
read_conversation 使用 SQL count + 锚点定位 + 有界分页，避免为展开少量原文读取整段会话。
跨对话搜索在 SQL 按匹配度排序后限量，语义命中也进入同一结果，并保留原文邻近片段。

## 启用与回退

默认启用多粒度 SQL 召回；语义 embedding、Jev 和 Graphiti 均需各自显式配置。
本次没有改动线上环境。

1. 检查现有 RAG embedding 提供商配置，设置 MEMORY_SEMANTIC_ENABLED=true 并重启后端。
   后台同步逐步建立索引；未建完时继续使用 SQL。后台首次同步会消耗配置提供商的 embedding 配额。
2. 配置 TYPESAFE_API_KEY、TYPESAFE_MODEL、TYPESAFE_BASE_URL，先使用
   MEMORY_DECISION_MODE=shadow 检查诊断，再按需要切 active。
3. 对确需关联记忆的用户，沿既有部署流程启用 Graphiti 和用户图谱消费开关。
   MEMORY_GRAPH_ON_DEMAND=true 保持按需使用。

回退：将 MEMORY_DECISION_MODE=off、MEMORY_SEMANTIC_ENABLED=false，
并保持现有 Graphiti 开关关闭。若需关闭自动补充历史，设置 MEMORY_MULTIGRAIN_ENABLED=false。
基础 SQL 查询、原始记录、业务状态和原有审核规则继续可用；无数据库迁移需要回滚。
关闭功能不会自动删除索引；账号删除仍会清理所有记忆投影。

## 诊断与验证

context_manifest.sources 包含事实召回、语义命中及拒绝数、历史来源版本、
决策动作／降级类型／耗时和图谱回退信息。诊断不记录原文、密钥或提供商错误正文。
历史、事实、经历仍受总 Token 预算和种类预算约束。

新增测试：

- test_memory_v2.py：改写召回、过期索引、用户隔离、审核／时态、
  未完成摘要时的原文读取、长文本定位、并发纠错／删除、后台同步预算、按需图谱、
  Jev 的 typed API 契约、观察模式、异常和超时降级。
- test_memory_chroma_v2.py：真实持久化 Chroma 的租户过滤、查询向量复用、
  新旧模型集合的账号擦除；embedding 使用本地固定向量，不调用付费接口。

最终代码的合并专项回归：102 passed，8 subtests passed，包含新增 29 项记忆／真实 Chroma 测试。
覆盖记忆、检索质量、原文分页、隐私与生命周期、Coach 和聊天 HTTP 集成。
git diff --check、修改模块语法编译检查通过。

全量运行快照：1502 passed、55 skipped、16 failed、213 subtests passed。
全量收尾后，针对影子模式候选上限、索引故障停止和版本删除又完成了上述最终专项复验，
因此这里不把全量结果描述为“全部通过”。

将这 16 个失败节点在原始提交 ecf160b 的干净工作树、相同隔离 Python 环境中重放：
14 failed、2 passed。14 项既有失败分别为：

- SQLite／Alembic 升降级、外键差异、旧 users.username_key 写入及 PostgreSQL 离线 DDL：8 项。
- 计划生成旧确认契约、评估异常处理、已移除自动目标创建接口、复习重试状态：4 项。
- 投影 worker 生命周期测试缺少 users 表：1 项。
- 现有服务提交事务所有者登记不完整：1 项。

另外 2 项为检索质量测试在同时运行真实 Chroma 测试时触发线程资源不足；
受限线程后在基线与最终分支均复验通过。
最终专项使用 TOKIO_WORKER_THREADS=2、RAYON_NUM_THREADS=2、
OMP_NUM_THREADS=1、OPENBLAS_NUM_THREADS=1、TOKENIZERS_PARALLELISM=false。
测试环境补充的 MCP／本地 SMTP 依赖只安装到独立临时虚拟环境，没有改动线上或仓库依赖。

完整失败节点可用以下文件定位：
test_behavior_evidence_migration.py、test_dynamic_understanding.py、test_learning_reliability.py、
test_owner_scoping.py、test_projection_outbox_worker.py、test_remaining_reliability.py、
test_schema_migration.py、test_sqlite_alembic_runtime.py、test_transaction_ownership_architecture.py。
这些既有问题未混入本次记忆功能改动。

真实 Jev / embedding 提供商质量对比、真实 Neo4j / Graphiti 联调及线上 P95 延迟尚未实测。
0.8 / 1.5 秒是可配置的单个外部阶段等待预算。共享上下文还通过 MEMORY_CONTEXT_IO_BUDGET_SECONDS
为可选语义／Jev／图谱阶段提供默认 2.5 秒的共享时间预算，防止逐层累计超时。
预算耗尽仍执行 SQL 权限和生命周期校验；SQL、本地上下文构建和最终回答模型不受此预算约束，不能视为整次请求的延迟保证。

官方协议参考：
- https://docs.typesafe.ai/api/system-one
- https://docs.typesafe.ai/cookbooks/classifying_rag_passages
