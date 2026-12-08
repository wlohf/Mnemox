# 2026-11-14 启问学习路线图 Stage A 实施记录

> 对应设计：docs/updates/2026/2026-11-14_learning-roadmap-fixed-direction-adaptive-execution-design-v1.md
>
> 范围：阶段 A｜AI 摸底 → 候选路线草案 → 用户显式确认正式路线。
>
> 状态：本地实现与隔离验收完成，尚未部署生产。阶段 B（学习时间预算与动态日程）、C（复习视觉）、D（生产发布）均未实施。
>
> 并行保护：没有修改另一助手尚未提交的 backend/app/ai/prompts.py、backend/app/routers/chat.py、backend/tests/test_adaptive_teaching_prompts.py 和 docs/learning/。

## 1. 本阶段解决的问题

此前 M0/M2 已上线的 /roadmap 只能根据 Goal、概念、任务和学习证据实时投影一份只读候选路线。Stage A 新增真正的用户确认闭环：

1. 用户已有本人 Goal。
2. 路线页点击「AI 摸底并确认路线」。
3. 默认保持当前学习方向，也允许用户主动选择另一个方向。
4. 系统按验证过的技能模板逐题摸底，保留原题、原答、提示状态、AI 评价与来源。
5. 用户可中途结束；没测到的节点继续「待诊断」。
6. M0 证据 + 本轮低可信摸底结果形成候选草案。
7. AI 只负责解释经过规则校验的草案，不能新增节点或改变方向。
8. 草案展示与当前正式路线的差异。
9. 用户确认后才保存 active 路线版本。
10. 方向改变时必须额外确认；后端也会强制校验。
11. 确认后冻结 direction_key 和核心阶段/节点；真实新证据只更新节点状态。

Stage A 不创建学习 Task、不创建 ReviewSchedule，也不执行每日时间动态排程。

## 2. 数据模型和迁移

新增 Alembic revision：20261114_69_learning_roadmap_stage_a.py，父版本 20261113_68。

### diagnostic_runs

记录一次摸底运行：

- user_id / goal_id / optional conversation_id
- status / direction_key
- coverage JSON
- prompt_version / revision
- started_at / finished_at

约束：

- 同一个 user + goal 同时最多一个 active diagnostic。
- conversation_id 如传入，必须属于当前用户。
- 原始答案写入 LearningEvent，而不是只存在 coverage JSON。

### learning_roadmap_versions

保存正式路线的历史版本：

- user_id / goal_id
- diagnostic_run_id / base_version_id
- version / status
- direction_key / target_level / template_version
- input_snapshot / stages_nodes_snapshot
- content_hash / preview_hash
- ai_summary / decision
- auto_shift_unlocked
- revision / timestamps

约束：

- user + goal + version 唯一。
- 同一 user + goal 只能有一个 active version。
- 新 active 确认时旧 active 原子归档，不删除。
- preview_hash + revision + Goal.sync_version 防止确认过期草案。

迁移已经在一次性 SQLite 完成：68→69、69→68、再次 68→69 和 alembic check；均通过。没有操作生产数据库。

## 3. AI 摸底证据边界

新增 roadmap_diagnostic_service.py。

V1 题目来自已验证 roadmap template 的 assessment criteria，避免模型自由生成不存在的课程节点或错误先修。

AI 使用现有 Coach provider 做评价，输出 correct / partial / incorrect、0..1 score 和简短 feedback。模型不可用时原答照常保存，但评价为 unverified，不提升节点状态。

即使模型给出高分，roadmap diagnostic 证据 reliability 最高只允许 0.65。M0 的「已掌握」仍要求 reliability >= 0.80、跨天、不同 source_event_id、独立无提示；工程技能还要真实 application/debugging 证据。因此一次摸底绝不会直接认证 mastered。

节点已有本人确认 Concept 时复用 LearnerEvidence；没有 Concept 时不自动创建、不做模糊冒认。

原始回答使用 roadmap.diagnostic.answer LearningEvent + client UUID 幂等去重。

## 4. 草案、确认和方向冻结

新增 roadmap_version_service.py。

草案从当前 Goal、可选 diagnostic_run、已有个人证据和固定路线模板生成。AI summary 只解释规则输出，失败时回退规则文案。

草案 diff 包含：

- direction_changed
- from_direction / to_direction
- added_node_keys
- removed_node_keys
- order_changed

确认必须同时满足：

- draft 仍为待确认状态
- expected_revision 一致
- preview_hash 一致
- Goal.sync_version 未在预览后变化

不满足即返回 409。

如果已有 active route 且方向将变化，必须 direction_change_acknowledged=true；否则后端返回 DIRECTION_CHANGE_REQUIRES_ACK。

正式路线冻结方向、阶段/节点身份及顺序；实时仍允许刷新 mastery/status、review_due、证据、任务数和确认过的先修覆层。即使随后 Goal.title 被直接改成其他方向，active route 仍保持原 direction_key，并继续绑定原 Goal 的 Task。

## 5. API

扩展 GET /api/learning-roadmaps/current：有 active version 时读取确认路线，没有则继续兼容旧 M0/M2 只读候选。

新增：

- POST /api/learning-roadmaps/diagnostics
- GET /api/learning-roadmaps/diagnostics/{run_id}
- POST /api/learning-roadmaps/diagnostics/{run_id}/question
- POST /api/learning-roadmaps/diagnostics/{run_id}/answers
- POST /api/learning-roadmaps/diagnostics/{run_id}/complete
- POST /api/learning-roadmaps/drafts
- GET /api/learning-roadmaps/drafts/{draft_id}
- POST /api/learning-roadmaps/drafts/{draft_id}/confirm
- POST /api/learning-roadmaps/drafts/{draft_id}/dismiss

所有读取/写入继续做 current user 归属验证。

## 6. 前端

/roadmap 新增 RoadmapSetupPanel。

### 摸底前

- 未确认：显示「AI 摸底并确认路线」。
- 已确认：显示「重新摸底 / 调整路线」。
- 默认方向不变。
- 用户可以主动选 AI 应用开发、英语或通用方向。
- 选了与当前 active route 不同的方向时，在开始前就提示「不会自动切换」。

### 摸底对话

显示阶段、知识节点、问题、Textarea、是否看过提示/资料、评价反馈。界面明确写出：摸底证据不能单次认证「已掌握」。

用户答过至少一道题即可提前结束并生成草案；其他节点保持待诊断。

### 草案预览

显示：

- AI/规则路线说明
- 与当前正式路线的差异
- 阶段列表和验收条件
- 方向变化二次确认
- Stage B 未来是否允许自动移动未锁定日程的授权意图

只有「确认并保存正式路线」才会激活版本。

### 已确认路线

页头显示「已确认路线 vN」，并说明「方向已冻结；新证据只更新节点状态」。节点详情把「摸底回答」与真实练习证据分开展示。

## 7. 验收结果

### Stage A 后端专项

tests/test_learning_roadmap_stage_a.py：10 passed。

覆盖：

- 不知道回答被审计但不造掌握
- AI 高分可靠度仍封顶 0.65
- 确认路线不创建 Task
- Goal 标题变化后方向不漂移
- Goal 标题变化后原 Task 仍映射
- 换方向必须二次确认并归档旧版本
- 预览后 Goal 变化拒绝确认
- 跨账号 diagnostic/draft/conversation 隔离
- active diagnostic 不能静默换方向

### 相关后端回归

M0/M2、Stage A、Concept Graph、Association、Projection、Goal Context、Concept Connection：74 passed。

### Migration/runtime

- 手工 migration rehearsal：68→69→68→69 + alembic check 通过
- test_sqlite_alembic_runtime.py + test_schema_migration.py：25 passed

### 前端

- Stage A + RoadmapPage + nav 专项：29 passed
- 前端全量：110 files / 654 tests passed
- ESLint / i18n / TypeScript/Vite build：通过

### 真实 Chromium

临时 SQLite + 临时账号 + transient systemd scope：

26 checkpoints passed，0 browser JS error，0 API 5xx。

Stage A 新增检查：

1. 摸底回答有审计但不虚构 mastery
2. 草案不会创建 Task，也不会自行确认
3. 用户显式确认后生成 active v1 并冻结方向
4. 390px 已确认路线无横向溢出

截图：

- output/stage7-browser/run-jtl0D4/roadmap-stage-a-confirmed-1440.png
- output/stage7-browser/run-jtl0D4/roadmap-stage-a-confirmed-390.png

隔离数据库已删除。

补充说明：曾尝试一次后端单进程全量 pytest，但工具运行上限在约 36% 处终止了进程，截止终止时没有失败输出；该次结果不计为通过。本报告只记录实际完成的 74 项相关后端回归、25 项 migration/runtime 测试和 Stage A 10 项专项结果。

## 8. 明确未做

本阶段没有：

- 每日学习时间预算和 1h/4h 动态排程
- 修改 Pomodoro 统计口径
- 自动创建 Task
- 修改 ReviewSchedule / FSRS
- 绿色/金色/复习外圈视觉
- 合并另一助手的 adaptive teaching prompt
- 运行生产 migration 69
- 发布新前后端镜像

以上属于 Stage B/C 或单独的上线步骤。

## 9. 生产状态

Stage A 实施期间生产环境保持不变：

- frontend/backend：a63e1fb
- production database revision：20261113_68

只有用户另行明确要求部署后，才按备份 → migration 69 → clean Git archive build → rollout → API/auth/browser verification 的既有发布流程上线。
