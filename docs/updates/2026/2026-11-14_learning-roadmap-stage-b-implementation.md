# 2026-11-14 启问学习路线图 Stage B 实施记录

> 对应设计：`2026-11-14_learning-roadmap-fixed-direction-adaptive-execution-design-v1.md`
>
> 范围：**Stage B｜真实时间驱动执行**。
>
> 状态：代码、迁移、单元/回归和隔离 Chromium 验收完成；**尚未部署生产**。生产仍是 Stage A + AI 配置修复版本 `8f632d3`，数据库仍为 `20261114_69`。
>
> 并行保护：未修改/提交/部署另一助手的 `backend/app/ai/prompts.py`、`backend/app/routers/chat.py`、`backend/tests/test_adaptive_teaching_prompts.py`、`docs/learning/`。

## 1. Stage B 的真值边界

Stage B 只解决“今天有多少时间、实际学了多久、未完成路线任务怎么排”。

它**不改变**：

- Stage A 已确认的 direction_key；
- 核心 stage/node；
- Task.status 的真实完成语义；
- LearnerEvidence / mastery；
- FSRS / SM-2 的 ReviewSchedule.scheduled_date。

核心公式继续分开：

`预算时间 != 实际投入 != 任务完成 != 知识掌握`

例如默认 120 分钟：

- 今天真实有效记录 60 分钟：显示投入 60、剩余可用 60；明天默认仍 120。
- 某天真实有效记录 240 分钟：当天显示 240；未来默认仍 120。
- 即使某任务 estimated_minutes=60 而实际已经 90/240，Task 也不会自动 completed；如果任务仍未完成，系统把剩余工时标为“待重估”并停止自动排后续路线节点。

## 2. Migration 70 与数据契约

新增 Alembic：

`20261114_70_adaptive_execution_stage_b.py`

父版本：`20261114_69`。

### learning_availability

每个 user + goal 一份长期执行预算：

- time_zone
- default_minutes，默认 120
- weekday_minutes JSON，0..6 对应周一到周日
- auto_shift_unlocked
- planning_mode：legacy / adaptive
- revision
- last_auto_shift_at

### learning_day_overrides

单日覆盖：

- local_date
- available_minutes
- revision

语义：

- 60 / 240 只覆盖那一天；
- 0 = 明确休息日；
- 没有 override = 沿用 weekday/default；
- 不允许从某一天反写 default_minutes。

### Task 增量字段

继续使用现有 Task 作为任务单一来源：

- roadmap_version_id
- roadmap_node_key
- estimated_minutes
- estimate_source
- planner_origin
- date_locked
- planning_idempotency_key

用户手工修改 planner-owned Task 的 planned_date 后，自动 date_locked=true；规划器以后不能再移动它。

### manual_study_time_entries

用户补记“没有开计时器但确实发生”的实际学习：

- goal/task/node
- local_date
- started_at / ended_at 或明确 minutes
- time_precision
- note
- client_record_id
- voided_at
- revision

client_record_id 做幂等；记录可撤销。

迁移已经在一次性 SQLite 完成：

- 69 → 70
- 70 → 69
- 再次 69 → 70
- alembic check

均通过；没有操作生产数据库。

## 3. 可靠实际学习时间

新增 `learning_time_aggregation_service.py`。

高可信 Pomodoro 必须同时满足：

- record_origin == recorded
- time_basis == utc
- ended_at 存在
- actual_duration 有效且 > 0
- 时间顺序合法

明确**不做**：

- planned_duration 不替代 actual_duration；
- legacy duration 不冒充实际时长；
- simulation/demo/offline_estimated 不进入高可信实际时间；
- 未绑定 Task 的 Pomodoro 不偷偷归到某个 Goal/node。

### 跨午夜

按用户 time_zone 切本地日期，保持总分钟数守恒。

例如 Asia/Shanghai：

- 23:30–01:30、actual=120
- 当天 30
- 次日 90
- 总计仍 120

### 手动补记防重复

- interval 模式会检查是否与已有可靠 Pomodoro / manual interval 重叠；
- date_total 模式如果**同一本地日期**已有计时，要求填写精确起止时间；
- 修复了“相邻本地日期的 Pomodoro 误阻挡本日补记”的边界；
- void 后不再计入聚合。

手动补记是 user_reported 时间事实，不生成技能掌握证据。

## 4. 工时估计

初始路线任务采用：

`roadmap_default_v1 = 60 min`

不会根据一次、两次偶然值立刻学习用户速度。

只有满足：

- planner_origin=roadmap
- Task.status=completed
- 同 task_type
- 有可靠 recorded Pomodoro.actual_duration
- 至少 3 个已完成任务样本

才启用：

`completed_task_median_v1:<task_type>:n<N>`

使用**每个已完成任务实际总分钟数的中位数**作为以后同类新任务的初始估计。

少于 3 个样本继续 60 分钟。

手动补记不用于这个高可信速度校准。

## 5. 7–14 天纯规则预览

新增 `adaptive_schedule_service.py`，不调用 LLM。

输入：

- Stage A active roadmap version
- 学习预算与单日覆盖
- 可靠 actual time
- 未完成 Task
- Task 锁定状态
- 当前 Goal 到期 ReviewSchedule
- 已完成同类任务的可靠工时样本

输出：

- 每天 capacity / actual / available-after-actual
- planned blocks / unallocated-after-plan
- 下一行动
- 预计完成日或“为什么不能精确预测”
- deadline risk
- create/move diff
- unknown estimate
- external/manual task
- route_blocked_by

### 路线顺序保护

如果当前路线任务：

- 实际时间已达到/超过原估时但仍未完成；
- 或日期被用户锁定；
- 或是用户/旧计划器拥有的任务；

规划器停止自动排后续路线节点，不猜剩余工时，也不跳过当前节点。

## 6. 到期复习优先

Stage B 只读取当前 Goal 所绑定 material 的 ReviewSchedule：

- chapter review
- wrong-question review

不会修改 scheduled_date/status。

由于当前系统没有可靠的“每条复习需要多少分钟”统计，Stage B 不编造 10/20 分钟：

- due review block 的 block_minutes=null；
- 显示“复习耗时待估”；
- 有当前 Goal 到期复习的那一天，不自动塞新的 roadmap learning block；
- ETA 暂停精确日期，明确原因是复习耗时未知；
- 完成复习后刷新，再用真实事实继续计算。

这比固定“复习占 30%”更保守，也符合设计边界。

## 7. 规划器互斥

首次确认自适应计划后：

`learning_availability.planning_mode = adaptive`

随后：

- 旧 `/plan/next-week` 不能再创建任务；
- 旧 StudyPlanProposal 不能再确认并写任务；
- 返回 `ADAPTIVE_PLANNER_OWNS_GOAL`；
- 旧手动/锁定任务保留，不删除。

防止两套规划器同时管理同一 Goal。

## 8. 首次确认与自动重排

预览 GET 不写 Task。

用户显式确认后：

- 再计算一次 preview；
- preview_hash 必须一致；
- 创建 roadmap-owned pending Task；
- 使用 planning_idempotency_key 防重复创建；
- 只移动 planner_origin=roadmap + incomplete + date_locked=false 的 planned_date；
- 不改 title/status/goal/node/mastery。

auto_shift_unlocked 是单独授权。

授权后新可靠时间事实写入：

- Pomodoro 提交成功后后台 best-effort 刷新；
- 手动时间新增/撤销后 best-effort 刷新；
- 30 秒 debounce；
- 自动刷新**只移动现有 planner Task**，不会偷偷创建新 Task。

失败只记录日志，不回滚已经成立的实际学习时间事实。

## 9. API

新增：

- GET/PUT `/api/goals/{goal_id}/availability`
- PUT `/api/goals/{goal_id}/availability/dates/{local_date}`
- GET `/api/goals/{goal_id}/adaptive-plan?from=&days=7`
- POST `/api/goals/{goal_id}/adaptive-plan/confirm`
- GET `/api/goals/{goal_id}/study-time?from=&to=`
- POST `/api/study-time/manual`
- DELETE `/api/study-time/manual/{entry_id}`

confirm 强制 Idempotency-Key。

## 10. 前端

`/roadmap` 新增「执行节奏」：

- 今日预算
- 实际投入
- 剩余可用 = budget - actual
- 计划后未分配
- 下一步
- 当前 Goal 到期复习
- ETA / 暂无法精确预测原因
- 7 天时间块

设置页支持：

- 默认每日分钟
- 时区
- 按星期预算
- 某天 60 / 240 / 0 分钟临时覆盖
- 补记没有开计时器的实际时间
- 是否允许后续自动移动未锁定路线任务

UI 明确说明：

“时间只影响排程，不会因为学了 60/240 分钟就自动完成任务，也不会改变知识掌握度。”

## 11. 验收

### Stage B 专项

`tests/test_adaptive_schedule_stage_b.py`

**13 passed**

覆盖：

- 默认 120 + 单日 60/240 不污染默认
- Stage A 未确认不能启动 B
- 预览不建 Task；确认后才建 planner-owned pending Task
- 60 / 240 实际时间不自动完成 Task
- planned-only legacy time 明确 unknown
- 跨午夜 30/90，分钟守恒
- manual time 幂等、撤销、重叠防重复
- 相邻本地日期不误判重叠
- 用户改日期后自动锁定
- 跨账号隔离
- <3 个完成样本不校准；第 3 个后使用中位数
- 到期复习为 first action、复习日不排新课、FSRS scheduled_date 不改
- 工时待重估时 route_blocked_by，不越过当前路线节点

### 后端相关回归

Stage A/B、M0/M2、Pomodoro transaction/UTC、旧 plan proposal：

**78 passed**

### Migration/runtime

`test_sqlite_alembic_runtime.py` + `test_schema_migration.py`：

**25 passed**

### 前端

全量：

**112 files / 661 tests passed**

另外：

- ESLint passed
- i18n audit passed
- TypeScript/Vite production build passed

### 真实 Chromium

临时 SQLite + 临时账号 + transient systemd scope。

最终成功运行：

**30 checkpoints passed**

Stage B 新增：

1. 单日 60 覆盖不改默认 120
2. 预览可见但不声称完成/掌握
3. 用户确认后才创建 pending planner Task
4. 390px 无横向溢出

最终隔离截图目录：

`output/stage7-browser/run-DL5k6d`

其中包含：

- roadmap-stage-b-adaptive-1440.png
- roadmap-stage-b-adaptive-390.png

## 12. 生产状态

Stage B **没有上线**。

当前生产仍为：

- backend/frontend：`8f632d3`
- database：`20261114_69`

Stage B 的下一步是代码审查 / 用户确认后，再单独执行：

备份 → 69→70 恢复演练 → clean Git archive build → migration 70 → rollout → Stage B API/auth/browser/postdeploy verification。
