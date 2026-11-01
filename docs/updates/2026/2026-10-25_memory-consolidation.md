# 经验规则、上下文分层与空闲整理

## 目标与边界

在记忆 V2（5254db4）之上，把原始经历转为有条件、可被推翻的经验规则，并把整理工作移到空闲后台。本轮不按固定容量比例删除记忆，不把感受固化为用户特性，不改变已有事实审核流程。

本实现不新增数据库表或迁移。新增字段保存在 BehavioralHypothesis.details，沿用 HypothesisRevision、用户审核、反例、来源版本和预算机制。

## 有来源的经验规则

Candidate 可选 experience_rule，旧模型输出仍然有效：

- when：适用情境。
- attempted_action：原记录中的尝试。
- observed_result：观察结果，不能把相关性写成因果。
- core：核心片段，包含 id/version/quote。
- reported_feelings：可选的用户感受原话，包含 EvidenceRef 和原字段 note/text。

核心及感受的来源必须同时出现在 support/counter/context_refs 中，来源版本和逐字引用必须有效；Coach 派生建议不能成为核心原始证据。感受只能来自 pomodoro.note 或 reflection.text，不接受模型创造的情绪标签。模型负责识别是否为明确感受自述，代码负责校验原文和来源；这不能证明自由文本中的推断一定正确。

规则仍是 conditional_experience_rule，confirmed_fact=false。未知条件或缺少可操作验证时仅供回顾；不自动调整计划、确认为事实或推断掌握度。现有用户纠正和撤回优先，来源变化/删除后读取时立即失效，无需等待整理任务。来源失效时已有历史接口也会隐藏旧证据内容。

## 可逆的分层上下文

MEMORY_TIERS_ENABLED 开启后，对进入连续经历上下文的记录作投影：

| 层 | 默认年龄 | 提供给模型的文本 |
| --- | --- | --- |
| 热 | 7 天内、日期未知或未结束 | 保留现有详细内容 |
| 温 | 7 至 90 天 | 长文本字段最多 700 字符，围绕查询截取 |
| 冷 | 超过 90 天 | 长文本字段最多 240 字符，保留有效规则的核心引用 |

保留事件结果、停止原因、时间、质量标记和来源版本等结构化字段；被当前规则引用的反例保持详细。规则本身的适用条件、反例、未知项和验证信息不经过年龄裁剪。明确的历史回忆请求可展开所有层的原文。

这是上下文文本压缩与来源归档，不是数据库容量管理或语义重写摘要。retention.shortened_fields 明示哪些字段为片段。原始 SQL、索引源文档和其版本哈希不变，层级随时间变化不会触发重新 embedding。关闭开关即可恢复原有上下文。既有事实、锁定记忆和用户纠正走原权威路径。

## 空闲增量整理

复用 AgentJobRecoveryWorker 和 understanding 队列，新增 consolidate 任务：

1. 默认关闭；同时要求 UNDERSTANDING_ENABLED 和用户 analysis_enabled。
2. 用户空闲至少 30 分钟，且无未结束学习会话、活动聊天轮次或流式消息。会话更新时间、学习事件和近期新经历都会推迟调度。
3. 每个用户默认至少间隔 12 小时。每轮最多扫描 8 个用户，按 ID 轮转。
4. 共享最多 60 条、20,000 字符的原始经历窗口。按来源 ID/版本、偏好版本和提示版本生成持久去重键；输入未变不重复抽取。
5. 使用现有模型调用/Token 日预算、任务租约、重试及 Graphiti 处理检查点。摘要、模型旧判断和 Coach 建议不是新的独立支持。
6. 调用前和发布前重新检查空闲、用户状态、偏好及来源；恢复活动则暂停且不增加失败次数，输入或偏好变化则取消旧任务。
7. 自动整理不发分析完成通知。调度失败会记录安全错误摘要，现有任务队列继续执行。

这不是固定钟点的“睡眠”，也不会中断聊天。Jev 和 Graphiti 保持记忆 V2 中各自的可选职责；本轮没有额外模型服务依赖。

## 配置

两个 env 示例已同步：

```dotenv
MEMORY_TIERS_ENABLED=false
MEMORY_HOT_DAYS=7
MEMORY_COLD_DAYS=90
MEMORY_CONSOLIDATION_ENABLED=false
MEMORY_CONSOLIDATION_IDLE_SECONDS=1800
MEMORY_CONSOLIDATION_INTERVAL_SECONDS=43200
```

启用自动抽取还需用户开启阶段性分析；在聊天中使用这些理解还需 consume_enabled。分析使用已有 Coach 提供商设置及 UNDERSTANDING_DAILY_MODEL_CALLS / UNDERSTANDING_DAILY_TOKENS。没有修改服务器运行配置，也未部署。

## 验证

- 新增 test_memory_consolidation.py 共 18 项测试，覆盖引用与感受校验、旧契约兼容、版本历史、纠正、原始记录变化/删除、空闲/活动/租户开关、去重、预算、调度异常隔离及真实上下文中的冷热展开。
- 相关套件回归：119 passed、18 subtests passed；排除 1 项此前在基线确认失败的计划生成测试 plan_generation_preserves_content_and_linked_tasks_use_ids。
- 最终加固后复测新增测试、动态理解、上下文和任务恢复：54 passed、10 subtests passed，同样排除上述基线用例。
- compileall 和 git diff --check 通过。SQLite 与真实本地 Chroma 测试使用受限线程；模型输出用替身，不调用付费服务。
- 这些测试验证行为约束，不代表已经测得真实回答质量或检索延迟的提升；后续应以实际数据的回答质量、证据正确率和延迟对比评估。
