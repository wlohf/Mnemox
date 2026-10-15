# 2026-10-14 学习闭环技术方案：A01/A02/A06、A03 口径、LP4/A07、U3 归属核对

状态：**方案已写好，未实施**。
- 代码基线 `8e2cebb`。文中行号是 10-14 核对时的位置，动手前再核一遍。
- 这份方案补的是上线清单 §6 里「需要单独设计」的部分：
  - 6.6 的 A02、A06（原来写的是「先由实施方写方案，给用户确认后再做」，现在由本文代替）；
  - A01 和 A02 的幂等、A03 的统计口径、LP4/A07 的章节识别、U3 的数据归属核对。
- 依据的文档：`2026-10-13_product-closure-performance-cli-audit.md`（A01–A08、P01）、`2026-10-13_core-loop-e2e-findings.md`（LP1–LP5）、`2026-10-13_learning-feedback-design.md`（F1–F11）、`2026-10-13_account-system-and-frontend-cleanup-plan.md`（U3）。
- **10-14 用户已决定**（§8）：
  - 「开始学这份资料」以及其他会新建目标、批量建任务的地方，一律**先出方案，用户选好、确认后才建**。完整设计见新增的 §9；
  - 隐私说明写明备份里的副本 14 天内删除（§6.3）。

## 0. 对「哪些需要单独设计」那份评估的核对结论

那份评估的大方向是对的：6.1–6.4 可以直接开工，不需要整体重新设计。逐条核对如下：

| 评估里的判断 | 核对结果 | 处理 |
| --- | --- | --- |
| 6.1、6.2、6.4 可以直接开发 | 同意 | 不改 |
| A02、A06 必须先补设计 | 同意，§6 本来就这么要求 | 本文 §2、§3 |
| A01 和 A02 的幂等要一起定 | 同意，而且 A01 的范围比审查写的更大：后端有 **3 个**把任务标为完成的入口，只有 1 个记了完成事件；「开始学习」也会和自己的离线同步冲突 | 本文 §1 |
| U3 有些表的归属没确认，要做专项审计 | 已经用数据库元数据核对完，15 张待确认的表都有了结论。真正的缺口只有 2 处：`output_evaluations` 会变成无主数据，`review_schedule_merge_audit` 要专门处理。**不需要再做专项审计** | 本文 §6 |
| 备份里的数据不会马上删 | 同意。另外还有一个更实际的问题：从备份恢复会把已经注销的账号恢复回来 | 本文 §6.3 |
| LP4 的章节识别要细化 | 同意 | 本文 §5 |
| A03 要先统一口径 | 同意，而且范围更大：周报用了同样错误的条件，也会统计成 0；在错题本里直接复习，根本不发「复习完成」事件 | 本文 §4 |
| A07 是否直接建任务，要用户决定 | 同意 | **10-14 用户决定：先出方案，确认后再建**，见 §9 |

另外，那份评估提醒「正式编码前先保护好方案文件」，这一点也对：四份 10-13 的文档和本文还没有提交，总清单和账号方案有未提交的修改。按 §6 的通用规则，6.1 开工前先单独做一个 `docs:` 提交。

### 0.1 改完以后，用户看到的变化

| 项目 | 现在 | 改完以后 |
| --- | --- | --- |
| A01 完成任务 | 在目标页点「开始学习」，或者评估及格以后，可能弹出「资源已被其他设备修改」，其实只有你一个人在用。评估通过、学习时段结束这两种完成，不计入完成事件，教练建议和统计都看不到 | 不再弹这个提示。不管从哪里完成（打勾、评估通过、学习结束时标记完成），效果都一样：计入今天的进度，第二天安排这一章的复习，最后一件完成时触发 F10 的「今天全部完成」 |
| A02 评估 | 讲完一章拿到 72 分，关掉弹窗以后，再也看不到当时写了什么、为什么是 72 分。网络不好时重复提交，会多存一次分数 | 再打开能看到上次的回答、分数和理由，可以「在上次的基础上改」。会写明这次对照的是资料原文、只有要点，还是没有对照资料。讲清楚了哪些知识点，会进入这些知识点的掌握度。重试不会重复记分 |
| A06 学习时段 | 在目标页点「开始学习」后去问教练，对话和这次学习没有关系，教练也不知道你在学什么 | 教练页顶部显示「正在学：第一章 向量 · 12 分钟」，教练会结合这一章回答，默认引用这份资料。学完后，目标页的「学习记录」显示「32 分钟 · 专注 1 个 · 和教练聊了 3 轮 · 讲清 72 分」，可以打开当时的对话。不想算进去，点 ×。开始学别的任务，上一段自动结束；忘了结束，3 小时没有动静也会自动结束 |
| A03 复习统计 | 问教练「这周复习了多少」，回答是 0；周报里的复习也是 0；在错题本里复习的根本没算 | 教练、周报、今天页说的是同一个数：复习了几次、几个项目，按章节、错题、记忆卡分开 |
| LP4 章节识别 | 只看资料开头 6000 字，几百页的书，后面的章节识别不到。AI 失败时什么都不说，建出一个空目标 | 按 Markdown 标题、Word 标题样式、PDF 书签把章节找全；没配 AI 也能分章。识别不出来时明确说原因，并给「重试」 |
| 学习方案（§9） | 点「开始学这份资料」，直接建好目标，每章一个任务，从今天起每天一个，周末也排 | 先给 2–3 个方案，例如「稳步：每周一到五，每次 1 章，约 6 周」。可以调整学习日、每次几章、从哪天开始、学哪些章，能看到全部任务和日期，确认后才建。想按自己的情况商量，可以去问教练，教练给出方案卡片，同样选好、确认后才建 |

## 1. 共用基础：「完成任务」只走一个服务，服务器改过的任务直接回写本地（A01）

### 1.1 现状

后端把任务标为完成的地方有 3 处，只有第 1 处记了 `task.completed` 事件：

| 入口 | 位置 | 记事件 |
| --- | --- | --- |
| 普通更新任务 | `routers/goals.py:252` `update_task`。今天页、计划页、目标页的打勾，以及计划文档勾选（`services/plan_integrity_service.py:68`）都走这里 | 记 |
| 产出评估通过 | `routers/learning.py:1372` `evaluate_output` | **不记** |
| 学习时段结束 | `routers/study_sessions.py:185` `complete_session`，而且 `mark_task_completed` 默认是 `true` | **不记** |

前端有两处「服务器刚改过任务，前端又拿旧版本再改一次」，必然 409：
- **评估**：评估接口已经把任务标为完成（版本号 +1），`GoalsPage.tsx:358` 的 `onEvaluated` 又通过离线队列 `updateGoalTask` 改一次，带的是旧的 `If-Match`。
- **开始学习**：`start_session`（`study_sessions.py:94`）把任务从 `pending` 改成 `in_progress`（版本号 +1），`GoalsPage.tsx:179` 接着又用旧版本 `updateGoalTask({status: 'in_progress'})`。审查没有提到这一处，但原因完全一样。
  - **10-14 实测**（隔离的临时 SQLite，调用真实路由）：新建任务 `sync_version=1` → `POST /api/study-sessions/start` 后服务器上是 `in_progress`、`sync_version=2` → 前端随后发的 `PUT /api/goals/tasks/{id}`（`If-Match: "1"`）返回 `409 SYNC_CONFLICT「资源已被其他设备修改」`。

这不是旧代码没删干净，是现在正在用的代码里的逻辑问题。离线同步的规则是：浏览器本地记着每个任务的版本号，提交修改时带上它，服务器发现版本号对不上就拒绝，防止两台设备互相覆盖。问题在于：服务器自己改了任务（版本号 +1），却没有把新版本号告诉浏览器，浏览器还拿着旧的版本号去提交，于是被当成了「别的设备改过」。

### 1.2 后端：新建 `services/task_completion.py`

```python
@dataclass
class TaskCompletion:
    task: Task
    newly_completed: bool    # 这一次才从「未完成」变成「完成」
    day_done: int            # 用户当地今天计划的任务里，已完成的数量
    day_total: int           # 用户当地今天计划的任务数
    day_all_done_now: bool   # 这一次完成让今天的任务清零（F10 用）

async def complete_task(db, user_id: int, task: Task, *, source: str,
                        completed_at: datetime | None = None) -> TaskCompletion: ...
```

在调用方的事务里依次做：
1. 任务已经是 `completed`：什么都不改，`newly_completed=False`，今天的计数照常算。
2. 否则设 `status='completed'`、`completed_at`，然后 `flush_sync_mutation`。
3. 记 `task.completed` 事件：payload 和 dedupe_key 沿用 `goals.py:266` 现在的写法；`source` 写入口：`goals_router`、`evaluation`、`study_session`。
4. **LP1**：`task.chapter_id` 不为空时，调用 `ensure_review_schedule(item_type='chapter', scheduled_date=completed_at + 1 天, interval_days=1, ...)`。和 `study_sessions.py:195` 用同一个函数，已经存在的复习记录不动。
5. 算用户当地今天（`user_today`）`planned_date` 等于今天的任务的完成数和总数；`day_all_done_now = newly_completed and day_total >= 1 and day_done == day_total`。
6. 6.7 做 F10 时，`day.tasks_all_completed` 事件就加在这里（dedupe `day.tasks_all_completed:{当地日期}`），不用在各个入口分别加。

调用方：
- `goals.update_task`：`body.status == 'completed'` 时改为调用 `complete_task(source='goals_router')`，其余字段的处理不变。改回未完成的逻辑不变。响应在 `_task_item` 之外加 `day_progress: {done, total, all_done_now}`，供 F10 使用。
- `learning.evaluate_output`：见 §2.2。
- `study_sessions.complete_session`：`mark_task_completed` 默认值改为 `false`；为 `true` 时调用 `complete_task(source='study_session')`。
- `study_sessions.start_session`：仍然把 `pending` 改成 `in_progress`，响应里加 `task: _task_item(task)`。

### 1.3 前端：服务器改过的任务，直接回写本地

在 `hooks/useOfflineGoalTasks.ts` 旁边（或 `sync/syncProtocol.ts`）新增：

```ts
/** Adopt a task state the server already wrote (evaluation, study start).
 *  Never queues a write; skipped while the user has unsynced edits for it. */
export async function adoptServerTask(server: ServerEntity, db = activeDb): Promise<boolean>
```
- 按 `_serverId == server.id` 找本地记录；找不到就返回 false，下次拉取时自然会同步下来。
- 在一个 `db.transaction('rw', …)` 里：
  - `opQueue` 里还有这条任务的待同步操作：不覆盖，返回 false。那些是用户自己的修改，如果真的和服务器冲突，就是真实的冲突，交给现有的冲突处理；
  - 否则：`table.update(localId, {...mapServer(server), ...serverMeta(server), _serverId: server.id, _syncStatus: 'synced'})`。`mapServer` 用目标任务同步适配器现有的那个，不另写一份。

使用的地方：
- `EvalDialog` 评估成功后，对响应里的 `task` 调用一次。放在弹窗内部，F2 以后所有入口共用这个弹窗，就都不会再冲突。
- `GoalsPage.startSession`：删掉 `updateGoalTask(..., {status: 'in_progress'})`，改为对 `start` 响应里的 `task` 调用。
- `GoalsPage` 的 `onEvaluated` 删掉 `updateGoalTask`，只保留 `invalidateToday(qc)`。

不变：「跳过评估，直接完成」和普通打勾仍然走离线队列，它们本来就没有冲突。

### 1.4 验收

1. 全新任务评估及格：任务只完成一次；`task.completed` 事件只有 1 条（`source=evaluation`）；本地 `_serverVersion` 和服务器一致；`opQueue` 为空；没有冲突提示。
2. 评估不及格：任务不完成；原来是 `pending` 的变成 `in_progress`。
3. 点「开始学习」后，马上在同一页改这个任务的标题：不冲突。
4. 本地有这条任务的旧版本待同步修改时评估：仍然正确报冲突（不能为了消除冲突关掉版本校验）。
5. 三个入口（目标页打勾、评估通过、学习时段结束并标记完成）各完成一个章节任务：`task.completed` 各 1 条；第二天都出现这一章的复习（LP1）。
6. 评估响应丢失后重试：见 §2.7 第 2 条。

## 2. A02：评估是一次「尝试」，能回看、能重试、接入学习证据

### 2.1 数据库：扩展 `output_evaluations`（一个迁移）

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `user_id` | Integer，外键 `users` `CASCADE`，NOT NULL，有索引 | 归属。原来只能经两个 `SET NULL` 的外键推出归属，任务和资料删掉后就成了无主数据（见 §6） |
| `attempt_id` | String(36) | 前端生成的 UUID；唯一索引 `(user_id, attempt_id)`；老数据为空 |
| `chapter_id` | Integer，外键 `chapters` `SET NULL` | 评估时任务关联的章节 |
| `study_session_id` | Integer，外键 `study_sessions` `SET NULL` | 见 §3 |
| `output_text` | Text | 用户的回答，存送给模型的同一段（≤ 5000 字） |
| `rubric` | String(1000) | 实际使用的评估标准 |
| `grounding` | String(20) | 这次对照了什么：`chapter_text`（章节原文）、`key_points`（只有章节要点）、`task_only`（都没有） |
| `source_ref` | JSON | 对照原文时：`{"material_id", "chapter_id", "content_hash", "start", "end"}`；`content_hash` 用 `materials.content_hash` |
| `evaluator` | JSON | `{"provider", "model", "prompt_version": "task-eval-v2"}` |
| `passed` | Boolean | `score >= 80` |
| `completed_task` | Boolean | 这一次是否让任务变成完成 |
| `concept_results` | JSON | `[{"concept_id", "name", "verdict"}]`，见 2.4 |
| `mastery_before`、`mastery_after` | Float | 仅在统一多来源证据投影实际重算且满足可信度门槛时提供（F6）；否则为空并附原因，不能从一次 AI 总分计算 |

老数据：
- `user_id` 回填：先经 `task → goal.user_id`，找不到再经 `material.user_id`；都找不到的是无主数据，删除，迁移日志里打印删了几行。
- `passed` 按 `score >= 80` 回填；其余新字段老数据为空。
- SQLite 用 `batch_alter_table` 设 NOT NULL。
- 如果 6.3（U3）先于 6.6 实施，`user_id` 这一列和回填在 6.3 先做，A02 的迁移再加其余字段（见 §6.1）。

### 2.2 接口流程：`POST /api/learning/evaluate-output`

请求新增两个可选字段：`attempt_id`（UUID）、`study_session_id`。老版本前端不传 `attempt_id` 时照常评估，只是没有重试保护。

照 `review.py:704` `submit_review_answers` 现在的写法：
1. `replay_review_attempt(db, uid, path, body)`：同一个 attempt 已经完成，直接返回原来的响应；同一个 attempt、内容不同，409。
   - 这两个函数在 `services/review_attempts.py`，和路径无关，可以直接用。嫌名字误导，可以加别名 `replay_attempt` / `reserve_attempt`，不要复制一份。
2. 校验任务归属（现有逻辑），读出评估需要的全部快照：
   - 任务标题、类型；章节标题；
   - 章节原文：用 §5 新增的 `chapters.source_start/source_end` 从 `material.content` 截取；超过 6000 字时取前 4000 字加后 2000 字；
   - 章节要点：`Chapter.content`；
   - 这一章关联的概念名：`ConceptLink(target_type='chapter', target_id=chapter_id)`，最多 8 个；
   - 用户语言、模型 provider。
3. `await db.rollback()`，然后调用模型。**等待模型时不占数据库事务**（顺带解决 P01 里的这一条路径）。
4. 模型失败或返回不合格：503，什么都不写（现有行为，保留）。
5. `reserve_review_attempt(...)`：写回执，并加用户级写锁。然后重新读任务（`populate_existing`）；任务已经删了，404。
6. 在同一个事务里：
   - 写 `OutputEvaluation`，2.1 的字段全部填上；
   - **不要直接更新章节掌握度**：评估总分只描述本次产出质量；确有归属、概念映射和来源证据时按 §2.4 记录 LearnerEvidence，经 §10 的 UserConceptState/章节多源投影重算。没有有效证据或投影未完成时，mastery_before/after 留空并注明原因，不套 0.7/0.3 或 0.85/0.15 的旧公式；
   - 记事件 `task.evaluated`：`event_category=PRACTICE`，dedupe `task.evaluated:{attempt_id}`，payload 带 `evaluation_id`、`score`、`passed`、`grounding`；
   - 学习证据，见 2.4，`source_event_id` 用上面这个事件；
   - 通过并且 `mark_task_completed`：`complete_task(source='evaluation')`；没通过、任务还是 `pending`：改成 `in_progress`；
   - 带了 `study_session_id`，并且是本人进行中的时段：记录关联，并按 §3 结束这个时段（`end_reason='evaluated'`）。
7. `finish_review_attempt` 保存响应并返回。

同一个 attempt 的两个请求同时到达时，两边都会调用一次模型，但只有一个能写入（回执的唯一索引）。章节小测现在也是这样，可以接受。

### 2.3 提示词和返回

提示词（`prompt_version = "task-eval-v2"`）：
- 有章节原文：「对照下面的资料原文判断准确性；资料里没有的内容不算错，但也不算覆盖。」
- 只有要点：对照要点判断。
- 都没有：只评估表达是否清楚、完整、有没有明显错误。
- 有概念名时，要求额外返回 `concepts: [{"name": "...", "verdict": "covered|partial|missing|wrong"}]`，只能用给出的概念名。
- `OutputAssessment` 加 `concepts: list = []`。不合格的项直接丢掉，不让整个评估失败。
- 语言：沿用现有的 `language_instruction`。

返回（在现有字段之外新增）：
```json
{"evaluation_id": 12, "attempt_id": "…", "task_id": 3, "task_title": "学习：第一章 向量",
 "score": 72, "verdict": "接近通过", "passed": false,
 "strengths": ["…"], "gaps": ["…"], "next_actions": ["…"],
 "grounding": "chapter_text", "chapter_title": "第一章 向量",
 "concepts": [{"concept_id": 5, "name": "点积", "verdict": "partial"}],
 "mastery_before": null, "mastery_after": null, "mastery_reason": "evidence_insufficient",
 "task": {"…": "_task_item，含 sync_version"},
 "task_completed_now": false,
 "day_progress": {"done": 1, "total": 2, "all_done_now": false}}
```
**本例没有足够的全章验证依据**，所以掌握度留空；仅在投影返回真实、可比较的前后状态时才把数字取整展示。评分 72 分不等于“掌握度 72%”。

### 2.4 学习证据怎么写

- 只给「模型给了判断、并且确实挂在这一章上（`ConceptLink`）」的概念写证据。**没给判断的概念不写**：讲解里没提到，不等于不会。
- 不把总分平摊给这一章的所有概念。
- 调用 `record_evidence(evidence_type='explanation', dimension='explanation', source_type='task_evaluation', source_id=f'evaluation:{id}')`：

  | verdict | score |
  | --- | --- |
  | covered | 0.85 |
  | partial | 0.55 |
  | wrong | 0.15 |
  | missing | 不写 |

- 可靠度：`chapter_text` 0.6、`key_points` 0.5；`task_only` 不写证据。作为参照：结构化练习是 0.6，F8 教练对话里的判断是 0.5。

### 2.5 读取和统计

- 新接口 `GET /api/learning/evaluations?task_id={id}`：本人这个任务的评估记录，新的在前，最多 20 条，返回 2.1 的字段。
- 进度引擎（`learning.py:900`）的材料平均分：**每个任务只取最近一次评估**再平均。「改一改再评」以最后一次为准；重复提交不再影响平均分。
- F7 的 `day-progress.evaluations`：按 `user_id`，取用户当地今天创建的记录。

### 2.6 前端

- 新文件 `features/learning/evalAttempt.ts`，管理评估的 attempt：
  - 本地存 `mnemox.eval-attempt:{userId}:{taskServerId}` = `{id, hash, done}`，`hash` 由回答和评估标准算出；
  - 提交时：有记录、没完成、`hash` 相同，用原来的 `id`（这是重试）；否则生成新的 UUID。成功后 `done = true`。
  - 和 `services/reviewAttempt.ts` 的区别：复习改了答案要拦下来；评估改了回答就是新的一次，不拦。
- `EvalDialog`（F2 把它搬到 `features/learning/EvalDialog.tsx` 时一起改）：
  - 评估成功后对响应里的 `task` 调用 `adoptServerTask`（§1.3）；
  - 结果里加一行「这次对照了什么」：

    | grounding | 中文 | English |
    | --- | --- | --- |
    | chapter_text | 对照了「{0}」的原文 | Checked against the text of "{0}" |
    | key_points | 对照了「{0}」的要点 | Checked against the key points of "{0}" |
    | task_only | 没有对照资料原文，只看表达是否清楚、完整 | Not checked against your material — only clarity and completeness |

  - `concepts` 不为空时，显示一行标签，例如「点积 · 部分讲到」：
    - 讲清了 / Explained
    - 部分讲到 / Partly covered
    - 没讲到 / Not covered
    - 有错误 / Has errors
  - 打开弹窗时，如果这个任务有评估记录，顶部显示一个折叠区「上次评估：72 分 · 10月13日 14:20」/ "Last evaluation: 72 · Oct 13, 14:20"：
    - 展开后是原回答、三组反馈、对照范围；
    - 按钮「在上次的基础上改」/ "Revise from last time"：把原回答填进输入框，提交时就是新的一次；
    - 老记录没有原回答时显示「这次评估没有保存原回答」/ "This evaluation didn't save your answer"。

### 2.7 验收

1. 刷新后再打开这个任务的评估弹窗，能看到上次的原回答、分数、三组反馈和对照范围。
2. 同一个 attempt 重试（模拟响应丢失）：评估记录、`task.evaluated` 事件、学习证据都只有 1 份，返回和第一次一样。
3. 改了回答再评：新增一条记录；进度引擎的平均分只算这个任务最近的一次。
4. 模型失败：503；评估、事件、证据、回执都没有新行。
5. 没有章节原文时：`grounding` 不是 `chapter_text`，界面显示对应的说明。
6. 用可控的慢假模型：评估等待模型期间，另一个请求能正常写数据库，SQLite 下不被锁住。
7. 迁移：老数据的 `user_id` 全部回填，无主的行被删掉并打印数量；SQLite 和 PostgreSQL 都跑。
8. U3 的 `test_every_table_is_classified` 仍然通过（`output_evaluations` 现在是直接归属）。

## 3. A06：学习时段把任务、专注和教练对话连起来

### 3.1 关系

```
任务 Task
 └─ 学习时段 StudySession（同一个用户同时最多 1 个进行中）
     ├─ 专注 Pomodoro           pomodoros.session_id（字段已有，现在没人写）
     ├─ 教练对话的轮次 ChatTurn  chat_turns.study_session_id（字段已有）
     └─ 评估 OutputEvaluation    output_evaluations.study_session_id（§2 新增）
```

「正在学什么」只有一个来源：**服务器上这个用户进行中的学习时段**。不再用 localStorage 存（`useChatController.ts:58` 读的 `study_active_session_id` 全前端没有地方写，而且不分用户）。

### 3.2 数据库（一个迁移）

`study_sessions` 新增：
- `last_active_at`（DateTime）：最近一次活动。开始、心跳、教练对话、专注开始和结束都会更新它。
- `end_reason`（String(20)）：
  - `evaluated`：评估后结束；
  - `completed`：直接标记完成；
  - `paused`：先放一放；
  - `switched`：开始学别的任务；
  - `timeout`：长时间没有活动；
  - `task_deleted`：任务被删除。
- 部分唯一索引 `uq_study_session_active_user`：`(user_id) WHERE ended_at IS NULL`。SQLite 和 PostgreSQL 都支持，SQLAlchemy 写成 `Index(..., unique=True, sqlite_where=..., postgresql_where=...)`。

老数据，在建索引之前处理：
- 所有行 `last_active_at = started_at`；
- 同一个用户有多个进行中的时段：保留 `started_at` 最新的一个，其余 `ended_at = started_at`、`end_reason = 'switched'`；
- `started_at` 早于 3 小时前、还没结束的：`ended_at = started_at`、`end_reason = 'timeout'`。

### 3.3 规则

| 情况 | 结果 |
| --- | --- |
| 开始学任务 A，当前没有进行中的时段 | 新建 A 的时段；任务 `pending` → `in_progress` |
| 开始学 A，A 已经在进行中 | 返回原来的时段，更新 `last_active_at` |
| 开始学 B，A 在进行中 | 先结束 A（`switched`，A 不算完成），再新建 B；返回里带上被结束的 A，前端提示「已结束「A」，开始学「B」」 |
| 3 小时没有任何活动 | 读取时不再算「进行中」。后台每 5 分钟（`agent_runtime_worker` 的轮询，和 F11 同一个循环）把它关掉：`ended_at = last_active_at`、`timeout` |
| 评估（不管通没通过，带了 `study_session_id`） | 结束时段，`evaluated`；任务按 §2 处理 |
| 「先放一放」 | 结束时段，`paused`；任务保持 `in_progress` |
| 专注总结卡片里的「标记任务完成」 | 结束时段，`completed`，并调用 `complete_task` |
| 删除任务 | 时段的 `task_id` 置空（已有），并结束，`task_deleted` |
| 退出登录、切换账号 | 服务器上的时段不动，之后按超时关闭；前端的查询缓存随账号清空，不会串到别的账号 |
| 刷新页面、换一台设备 | 从服务器读进行中的时段，计时和标签照常恢复 |

- **章节复习（LP1）**：时段结束时排复习，只限两种情况：
  - `end_reason` 是 `evaluated` 或 `completed`；
  - 或者这个时段实际学了 ≥ 5 分钟。
  点了「开始」马上离开的，不排。
- **实际时长** = `ended_at - started_at`。超时关闭的，`ended_at` 用 `last_active_at`，离开的那 3 小时不算进去。

### 3.4 接口

- `POST /api/study-sessions/start`，请求 `{task_id, source}`，`source` 是 `today`、`materials`、`goals`、`plans`、`focus` 之一。
  - 返回 `{session, task, ended_session}`：`task` 给 §1.3 回写本地；`ended_session` 是 `{id, task_title}` 或 `null`。
  - 两个不同任务的 `start` 同时到达时，唯一索引保证只留一个；冲突的一方在事务里重试一次（这时会看到另一个，按「开始学 B」处理）。
- `GET /api/study-sessions/current`：返回 `{session, task: {id, title, chapter_id, chapter_title, material_id}, elapsed_seconds}`，没有就返回 `{session: null}`。**只读**，不在这里关闭超时的时段（LP3 的规则）。
- `POST /api/study-sessions/{id}/heartbeat`：更新 `last_active_at`；时段已经结束，返回 409 `STUDY_SESSION_ENDED`。前端的学习条在页面可见时每 5 分钟发一次。
- `POST /api/study-sessions/{id}/complete`，请求 `{reason: 'paused' | 'completed', mark_task_completed: false}`。原有的 `summary`、`ai_feedback` 字段保留。
  - 已经结束：直接返回（幂等）；
  - `completed`：调用 `complete_task`；
  - 返回 `{session, recap, task}`。
  - `evaluated` 只由评估接口设置，这里不接受。
- `GET /api/study-sessions/task/{task_id}`：每一项加 `recap`。
- `recap` 的结构，由关联的数据算出来：
  ```json
  {"minutes": 32, "focus_minutes": 25, "pomodoros": 1, "chat_turns": 3,
   "conversation_id": 41, "evaluation": {"score": 72, "verdict": "接近通过"},
   "end_reason": "evaluated"}
  ```
  - `conversation_id`：最近一个关联轮次所在的对话；
  - `evaluation`：关联的最近一次评估。
- `POST /api/pomodoro/start` 带 `task_id` 时：按 3.3「开始学」的规则拿到时段（`source='focus'`），写进 `pomodoro.session_id`。**不带 `task_id` 的专注不影响时段**。专注完成时更新 `last_active_at`。

### 3.5 教练对话

前端：
- 删掉 `useChatController.ts:58` 的 `studySessionId()`，改为从 `GET /current` 的查询结果拿时段编号。
- 用户在这个对话里点了「不计入」，就不传。

后端（`routers/chat.py` 组装上下文的地方，以及 `services/chat_progress.py`）：
- 只在时段属于本人、并且进行中时才关联。
- 时段已经结束、超时，或者不是本人的：**不报错**，当作没传。并且在流的第一批事件里发 `{"type": "study_session", "session": null}`，前端据此去掉标签。现在是 404，会让整条消息发不出去。
- 关联时：
  - `ChatTurn` 和旧表 `conversations` 的双写保持现状；
  - 更新 `last_active_at`；
  - 系统提示里加一段当前的学习上下文，按 `users.locale` 取中英文：
    - 中文：「用户正在学习任务「{任务}」（章节「{章节}」，资料「{资料}」），已经学了 {n} 分钟。相关时优先结合这一章回答；用户问别的，也照常回答。」
    - 英文："The user is studying "{task}" (chapter "{chapter}", material "{material}") and has spent {n} min on it. Prefer this chapter when relevant; answer other questions normally."
  - 请求里没有 `material_ids` 时，用这个任务的资料作为默认资料（显式的资料 ID，和 A05 的做法一致）；请求里有，就用请求里的。

界面：
- 教练页和随手问的输入框上方，显示标签「正在学：{任务} · {n} 分钟」/ "Studying: {0} · {1} min"，旁边一个「×」，提示文字「这次对话不计入这段学习」/ "Don't count this chat toward this session"。
- 点「×」后，这个对话不再关联；状态存在 sessionStorage `mnemox.study-detach:{userId}:{sessionId}:{conversationId}`。新开的对话仍然显示标签。
- 时段结束后，标签自动消失。

### 3.6 前端的其他部分

- 新的查询 `qk.currentStudySession`，请求 `GET /current`：窗口获得焦点时刷新；开始、结束、评估之后让它失效。
- 目标页的开始和结束、F1 的学习条、F5 的专注，都只用这一份数据，不各自记状态。
- 目标页任务展开后，加一组「学习记录」/ "Study log"，显示最近 5 次：
  - 一行一次：「10月13日 14:02 · 32 分钟 · 专注 1 个 · 和教练聊了 3 轮 · 讲清 72 分」/ "Oct 13, 14:02 · 32 min · 1 focus · 3 coach turns · explained 72"，没有的项不显示；
  - 有对话的，给一个「打开对话」/ "Open chat"，跳到 `/conversations/{conversation_id}`。
- 「先放一放」之后的提示用 `recap`：「已暂停。这次学了 {0} 分钟，和教练聊了 {1} 轮。」/ "Paused. You studied {0} min and had {1} coach turns."
- 「开始学 B」结束了 A 时的提示：「已结束「{0}」，开始学「{1}」」/ "Ended "{0}". Now studying "{1}"."

### 3.7 对 6.7（学习反馈方案）的修订

- **F1 第 2 点**原来写的是「学完了，讲给我听：结束学习时段，打开评估弹窗」。改为：**先打开评估弹窗，时段继续；评估保存时，由评估接口结束时段**（`evaluated`）。关掉弹窗、不评估，时段照常继续。这样评估能关联到时段，取消也不会丢掉计时。
- **F1** 的「进入时自动开始一次学习时段」，用 3.4 的 `start`（`source='materials'`）。学习条的计时用 `GET /current` 返回的 `started_at` 算，不在前端单独计时。
- **F5**：专注页带 `task_id` 开始时，后端按 3.4 自动挂到时段上；专注总结卡片的「讲讲学到了什么」打开评估弹窗时，传 `study_session_id`。

### 3.8 验收

1. 开始任务 A → 和教练聊 2 轮 → 评估：目标页 A 的「学习记录」显示 2 轮对话和评估分数；「打开对话」能打开那段对话。
2. A 进行中时开始 B：A 结束（`switched`）；之后的教练对话只关联到 B。
3. 刷新页面，或者在另一个浏览器登录同一个账号：学习条和教练页的标签都恢复，计时连续。
4. 时段结束后（任何一种方式）再发消息：不关联任何时段。直接用一个已经结束的 `study_session_id` 调接口：消息正常发出，不报错，不关联。
5. 点「×」之后，这个对话里后面的消息都不关联；新开一个对话，仍然显示标签。
6. 用户 X 传了用户 Y 的时段编号：不关联，表现和没传一样，不透露这个编号存不存在。
7. 并发两个不同任务的 `start`：最后只有一个进行中的时段。
8. 3 小时没有活动：`GET /current` 返回空；后台轮询之后，`ended_at = last_active_at`。
9. 「开始」后 1 分钟就「先放一放」：不排章节复习。学了 10 分钟再放：第二天出现这一章的复习。

## 4. A03：复习统计的口径

### 4.1 决定

- **复习次数**：每完成一次复习算 1 次，以 `review.completed` 事件为准。同一次提交重试不重复算，事件的 dedupe 已经保证了这一点。
- **复习项目数**：同一时间范围内，不重复的 `review_key` 数。
- **算哪些**：章节复习（含章节小测）、错题、记忆卡，三类都算，并且分类给出。
- **「记住了」**：quality ≥ 3，和 F4 修好以后复习结束页的算法一致。
- **时间范围**：按用户时区的自然日、自然周（T2）。
- 对用户和教练默认说「次数」，需要时同时给「项目数」。

### 4.2 补上缺的事件

`routers/wrong_questions.py:358` 的 `review_wrong_question`（在错题本里直接复习）现在只记 `question.correct / answered / wrong`，**不记 `review.completed`**。所以这条路径上的复习，在所有基于事件的统计（北极星指标、F7、F11）里都不存在。

改法：和 `review.py:446` 一样，调用
`record_review_completed_event(entity_type='review_schedule', entity_id=review_task.id, scheduled_for=<更新前的 scheduled_date>, ...)`，
再调用 `record_review_scheduled_event` 记下一次。原来的 `question.*` 事件保留。

历史数据不补：以前从错题本复习的记录没有这个事件，统计从这次上线以后开始准确。周报和教练工具原来的统计本来就是 0（见 4.3），不会因此变少。

### 4.3 一个统一的统计函数

新文件 `services/review_stats.py`：

```python
async def review_activity(db, user_id: int, *, start_utc: datetime, end_utc: datetime) -> dict:
    """{"done": 5, "items": 3, "remembered": 4,
        "by_type": {"chapter": 2, "question": 2, "card": 1}}"""
```
- 数据来源只有 `learning_events` 里的 `review.completed`；`item_type` 按 `chapter`、`question`、`anki_card`（显示为 `card`）分组。
- 用这个函数的地方：
  - **教练工具** `get_study_stats`（`coach_tools.py:182`）：现在是 `ReviewSchedule.status == 'completed'`，而完成复习后状态会被设回 `pending`，所以总是 0。`reviews_completed` 改为 `done`，另外加 `reviews_items`、`reviews_by_type`；`note` 里写明口径。
  - **周报** `weekly_learning_report_service.py:108`：用的是同一个错误条件，同样统计成 0。改用这个函数；周报里列复习明细的部分（`:161` 一带）改为读这些事件的 payload。
  - F7 `day-progress` 的 `reviews.done`、`reviews.remembered`。
  - F11 判断「今天复习过没有」。
- 不改：**到期的复习数**（还剩多少要复习）由 LP3 的 `count_due_reviews` 负责，和这里是两件事，不要混用。

### 4.4 验收

1. 同一张卡一周内复习两次：`done = 2`，`items = 1`。
2. 同一次提交重试：次数不增加。
3. 在错题本里复习一道题：教练工具和周报都能看到这一次。
4. 教练的 `get_study_stats(days=7)` 和本周周报的复习次数一致。
5. 中国时区 00:30 完成的复习，算在当地的当天（T2）。

## 5. LP4 / A07：资料章节识别

### 5.1 流程

```
分析资料（/analyze、/start-learning、/batch-start-learning 共用）
 ├─ 1. 正文为空 → no_text，不调用 AI，不建目标
 ├─ 2. 已经有章节 → 不新建章节，只补位置和要点（重复分析不会重复建）
 ├─ 3. 用确定的方法找章节（不用 AI）：
 │      Markdown/txt 标题 → Word 标题样式 → PDF 书签 → 正文里的「第 X 章 / Chapter N」
 ├─ 4. 还没找到 → AI 看「目录页 + 均匀抽样」，只给章节标题
 ├─ 5. 有章节了 → AI 按章分批补「要点、题型」（失败不影响章节本身）
 ├─ 6. 还是 0 章 → no_chapters，不建空目标
 └─ 7. 有章节 → 生成学习方案（§9），返回给前端让用户选；这一步不建目标，也不建任务
```

章节是资料本身的结构（资料页的目录、章节小测、评估对照原文都要用），识别出来就保存；**目标和任务只在用户确认方案后才建**（§9）。

调用 AI 前后都不占数据库事务：先读出正文和已有章节，`rollback`，调用模型，最后在一个短事务里写入。写入时加 `lock_user_mutation`，写之前重新查一次已有章节，防止双击时建两遍。

### 5.2 确定的方法

新文件 `services/material_outline.py`，函数 `find_chapters(material) -> list[OutlineChapter]`，每项是 `(title, level, start, end)`，`start`、`end` 是章节在 `material.content` 里的字符位置。

1. **Markdown、txt**：规则和前端 `features/materials/materialModel.ts` 的 `outlineOf` 完全一样：`#` 到 `####` 的标题，跳过代码块；「第X章/节/篇/部分」开头的行。这样资料页的目录和建出来的章节一一对应。加一个对照测试：同一段文本，前后端得到同样的标题列表。
2. **Word**：重新打开 `file_path`。标题段落的判断：样式名以 `Heading` 或 `标题` 开头，或者段落的大纲级别是 0–1。
3. **PDF**：`PdfReader(file_path).outline`，取前两级；用 `get_destination_page_number` 拿到页码。
4. 第 2、3 种拿到的是标题，位置要**按标题文字在 `material.content` 里找**：从上一个标题的位置往后找，忽略空白的差异。找不到时，用那一页开头的位置（按 `utils/file_extract.py` 拼接页面的方式累加长度）；还是找不到，就丢掉这一条。不要假设重新提取的文本和入库时完全一样。
5. **正文模式**（以上都没有时）：行首匹配 `第[一二三四五六七八九十百零\d]+[章篇部分]`、`Chapter \d+`、`\d+\s+\S`（只认一级编号）。要求至少 3 条，并且编号递增。同一个标题出现两次时，取后一个（前一个通常在目录里）。
6. **选哪一层**：取条目数在 3–60 之间的最浅的一层；只有一个一级标题（通常是书名）时，用下一层。超过 60 条只取前 60 条，返回里 `truncated: true`。只建一层章节，不建子章节。
7. 每一章的范围：从这一章的 `start` 到下一章的 `start`；最后一章到正文结尾。
8. PDF、Word 的解析放进 `run_in_killable_subprocess`（`file_extract.py:91`），超过 20 秒按「没找到」处理。
9. 不做：按字号识别标题（pypdf 拿不到可靠的字号）、OCR。

### 5.3 AI 的部分和成本

- **没找到章节时**（第 4 步），发给 AI 的是「目录页 + 均匀抽样」，一次请求，合计不超过 12000 字：
  - 目录页：正文前 15% 里，连续 5 行以上以页码结尾（`\.{2,}\s*\d+$` 或 `\s\d{1,4}$`）的那一段，最多 4000 字；
  - 抽样：全文均匀取 8 段，每段 800 字。
  - AI 只返回章节标题，然后按 5.2 第 4 点在正文里找位置；找不到位置的标题丢掉。
- **补要点**（第 5 步）：每章取开头 1500 字，凑满 12000 字一批，整份资料最多 4 批（约 4.8 万字）。
  - 超出的章节先只有标题，要点留空，之后重新分析可以补上；
  - 某一批失败只影响这一批，状态记为 `partial`。
  - **成本**：一本 30 章的书，大约 4 次请求、输入约 4.5 万字。原来是 1 次、6000 字，但只能识别开头的几章。
- **章节写入**：`chapters` 新增 `source_start`、`source_end`（Integer，可以为空）。`Chapter.content` 仍然放要点和题型，章节小测和复习内容在用它，不改含义。A02 的评估用 `source_start/end` 截取原文。
- `ingest_structure_concepts` 照旧用要点建概念和 `ConceptLink`。A02 的概念映射依赖它。
- 资料画像的 `source`：只用了确定方法的写 `structure`，确定方法加 AI 补要点的写 `structure+ai`，第 4 步由 AI 给标题的写 `ai`。**AI 失败时不再写 `ai`**。
- `is_textbook` 不再决定建不建章节：用户点了「开始学这份资料」，就是要学。这个字段保留作展示。

### 5.4 返回

`/analyze`、`/start-learning` 在现有字段之外新增：
```json
{"status": "ok | partial | no_chapters | no_text",
 "chapter_source": "headings | docx_styles | pdf_outline | text_patterns | ai | existing",
 "ai": "ok | failed | not_configured | skipped",
 "coverage": {"chapters": 30, "chapters_with_points": 24, "truncated": false}}
```
- `ok`：找到了章节，每章都补上了要点；
- `partial`：找到了章节，但 AI 没配、失败了或预算不够，有的章节没有要点；
- `no_chapters`：0 章，不建目标和任务（LP4）；
- `no_text`：正文为空（扫描版 PDF、提取失败），不调用 AI，不建目标；
- `already_planned`：这份资料已经有进行中的目标，每一章都有任务了。返回 `goal_id` 和 `next_task`（下一件没完成的任务），按钮变成「继续学习」，不再出方案。

`ok`、`partial` 时，返回里还有 `proposal`（§9.4）。原来返回的 `goal_id`、`auto_created_tasks` 去掉，因为这一步不再建目标和任务。

`/batch-start-learning`（前端没有地方调用）：每一份资料各自识别章节、生成方案，返回上面的状态，**不建目标**。

### 5.5 前端（`MaterialReader.tsx:74` 的提示）

`ok`、`partial` 时直接打开 §9 的「选一个学习方案」。`partial` 的说明放在方案面板顶部，作为一行提示：

| 状态 | 中文 | English | 按钮 |
| --- | --- | --- | --- |
| `ok` | 不另外提示，直接打开方案面板 | — | — |
| `partial`，`ai=not_configured` | 按标题分出了 {0} 章。连上 AI 后，重新分析就能补上每章的要点。 | Found {0} chapters by headings. Connect an AI and re-analyze to add key points. | 去连接 AI |
| `partial`，其他 | 分出了 {0} 章，有 {1} 章的要点没能生成，可以稍后重新分析。 | Found {0} chapters. Key points for {1} chapters couldn't be generated — re-analyze later. | 重新分析 |
| `no_chapters` | 用 LP4 已经写好的文案 | 用 LP4 已经写好的文案 | 重试 |
| `no_text` | 这份资料里没有能识别的文字（可能是扫描版 PDF）。换一个带文字的版本再试。 | We couldn't find any text in this material (it may be a scanned PDF). Try a version with selectable text. | — |
| `already_planned` | 不提示。按钮文字从「开始学这份资料」变成「继续学习」，点了进入 `next_task`（F1 的路线） | Button: "Continue studying" | — |

按钮文案：去连接 AI / Connect an AI；重新分析 / Re-analyze；继续学习 / Continue studying。

### 5.6 A07：建目标和任务要先出方案（10-14 用户已决定）

用户的原话：「肯定是先出草案和我确认呀。用户在讨论学习方向和思路时，要等到最终能确认；AI 可以给出几个方案，或者像卡片那样让用户自己选，最后没有问题、用户确认无误，才建立目标和任务。不然任务建得不合理怎么办。」

原来推荐的「直接创建 + 撤销」**作废**。`_auto_create_goal_and_tasks`（`learning.py:177`）不再被分析流程调用；完整设计见 §9。

### 5.7 验收

1. 30 章、10 万字的 Markdown：识别出 30 章，每章的 `source_start/end` 正确，章节标题和资料页的目录一致。
2. AI 返回无效 JSON：Markdown 仍然按标题拆出章节，`status=partial`、`ai=failed`。
3. 没配 AI：Markdown 资料照样拆出章节，`ai=not_configured`。
4. 带书签的 PDF（测试里用 pypdf 生成一份 3 章、带 outline 的 PDF）：按书签拆出 3 章，位于文件后半段的第 3 章也能识别。
5. Word（用 python-docx 生成，3 个 Heading 1）：3 章。
6. 纯文字、没有结构，AI 也失败：`no_chapters`，没有建出新目标。
7. 扫描版（正文为空）：`no_text`，假模型收到的请求数为 0。
8. 同一份资料分析两次，包括并发两次：章节不重复，待确认的方案也只有一个（§9.4 的唯一索引）。
8a. 不管哪种状态，分析这一步结束时 `goals`、`tasks` 两张表的行数都不变。
9. 等待模型期间不占事务，测法同 §2.7 第 6 条。

## 6. U3：数据归属核对结果，以及备份

### 6.1 核对结果（10-14，`8e2cebb`，从 `Base.metadata` 推出）

共 92 张表。**这一节替换账号方案 U3.1 的第 3、4 点**；6.3 不需要再做专项归属审计，按这张表写 `services/account_data_graph.py`，守护测试 `test_every_table_is_classified` 防止以后新加的表漏掉。

- **76 张直接有 `user_id`**：
  - 其中 5 张没有指向 `users` 的外键：`agent_action_confirmations`、`agent_execution_logs`、`agent_jobs`、`learning_events`、`user_profiles`，按 `user_id` 删就行；
  - `learning_events.user_id`、`oauth_authorizations.user_id` 可以为空。为空的行不属于任何用户：删除时不动，导出时不包含。
- **11 张经父表归属**，都能自动推出：

  | 表 | 经过 | 外键的删除行为 | 备注 |
  | --- | --- | --- | --- |
  | `chapters` | `material_id → materials` | 无 | 自引用 `parent_id`，先置空 |
  | `chat_messages` | `conversation_id → chat_conversations` | CASCADE | |
  | `chat_project_materials` | `material_id → materials`（另有 `project_id → chat_projects`） | CASCADE | 两个父表属于同一个用户 |
  | `conversations` | `session_id → study_sessions` | 无 | 旧的学习时段消息表 |
  | `external_chat_turns` | `external_session_row_id → external_chat_sessions` | CASCADE | |
  | `material_profiles` | `material_id → materials` | CASCADE | |
  | `note_links` | `note_id → notes` | CASCADE | |
  | `oauth_tokens` | `grant_id → oauth_grants` | CASCADE | |
  | `quiz_records` | `question_id → questions` | 无 | |
  | `tasks` | `goal_id → goals` | 无 | 自引用 `parent_task_id`，先置空 |
  | `output_evaluations` | `task_id`、`material_id`，**两个都是 SET NULL** | — | **缺口**：任务和资料删掉以后，这一行就没有归属了。由 A02 加 `user_id` 解决（§2.1）；6.3 先实施的话，6.3 先单独加这一列并回填 |

- **全局表**：`ai_model_capabilities`、`projection_outbox_retry_policy`、`projection_outbox_worker_heartbeats`，以及 U1 新增的 `system_settings`、`invite_codes`（须审查确认不含私有信息）。**`users` 不是可保留全局表，而是被注销账号的根节点**，只能作为数据归属算法和“最后删除此用户行”的特殊处理，不能白名单跳过。
- **本文新增的表**：§9 的 `study_plan_proposals` 直接有 `user_id`（`CASCADE`），不用特殊处理；导出时包含。
- **特殊的 1 张**：`review_schedule_merge_audit`，字段只有 `original_id`、`kept_id`、`snapshot`。这是 2026-09-25 合并重复复习记录时留下的审计（`alembic/versions/20260925_27_unique_review_schedule.py`），`snapshot` 是整行 `review_schedule`，里面有 `user_id`。
  - 删除：删掉 `kept_id` 属于这个用户的复习记录的行；`kept_id` 已经不存在的，读 `snapshot['user_id']` 判断。
  - 导出：不包含，这是内部审计。

### 6.2 删除顺序

按 `Base.metadata.sorted_tables` 倒序删，先删子表。删除行为是「无」的外键（`tasks → goals`、`tasks → chapters`、`chapters → materials`、`conversations → study_sessions`、`quiz_records → questions`，以及 `pomodoros` 指向时段、任务、章节的外键），靠这个顺序保证不出错。两个自引用外键先置空再删。

### 6.3 备份和「立即删除」

**问题一：备份里还有。** 目前每日备份保留 14 份（`/var/backups/mnemox`），**只限份数不等于保证至多存 14 天**。实施 D4 时必须额外按文件真实创建日龄清理，并监控/验证：注销前产生的含用户信息的备份要在 14 天内到期；期间仅用于整站故障恢复，且恢复后按删除日志重放清理。
- 隐私说明（账号方案 U3.4 最后那段）改成下面的文字（**10-14 用户已同意**）：
  - 中文：「你可以在 设置 → 账号 里导出数据或注销账号。确认注销后，账号会立即停用并停止登录，系统随后清理在线学习记录、资料与关联存储。若清理中断，会继续重试；全部在线数据清理完成后才显示删除成功。此前的每日备份副本最多保留 14 天，仅用于灾难恢复，过期后按日期清理。」
  - 英文: "You can export your data or delete your account in Settings → Account. Deleting your account disables access immediately. Your learning records, files, and related online data are then removed; interrupted cleanup is retried, and deletion is marked complete only after online cleanup succeeds. Previous daily backups are retained for no more than 14 days by age and used only for disaster recovery."
- 注销对话框明确说明：请求成功会立即停用账号，**只有 Chroma/图、SQL、资料文件都实际清理完成时才宣称在线数据删除成功**；失败显示可重试的清理中状态（D4）。
- `docs/daily-backup.md` 写明：**份数上限不能代替 14 天时间上限**，须同时按日期清理已过期备份，并在监控中验证定时清理生效；停机或备份任务失败时不能承诺仅凭轮换就必然 14 天删除。

**问题二：从备份恢复，会让已经注销的账号回来。** 恢复的是注销之前的数据库。
- **删除用户数据库记录之前**先持久化注销意图及阶段到与数据库快照独立的删除日志（可使用 `account_deletions.jsonl`，逐条 fsync、审计和幂等；字段包括 user_id、账户 created_at、内部删除 ID、阶段与时间，不写用户名和邮箱）。同时持久化外部/文件清理失败的待重试步骤。全部清理完成后标 completed。不能等 SQL 已删除之后才第一次记录日志，否则这期间崩溃会在旧备份恢复时漏掉注销意图。
- 新命令 `python -m app.cli.accounts reapply-deletions`：读这个文件，对 `user_id` 和 `created_at` **都对得上**的用户，再执行一次 `delete_account`。只比 `user_id` 不够：恢复以后新注册的用户，可能拿到同一个编号。
- `docs/daily-backup.md` 的恢复步骤最后加一步：运行这个命令。
- 加进账号方案 U3.5 的验收：注销用户 A → 用注销之前的备份恢复到临时库 → 运行这个命令 → A 不在了，其他用户的数据不变。

## 7. 对上线清单 §6 顺序的调整

- **6.3**：归属按本文 §6.1 实现，不再单独做归属审计；`output_evaluations.user_id` 在 6.3 加；备份相关按 §6.3。
- **6.5**：
  1. 开头先做 §1.2 的 `complete_task` 服务（LP1 第 1 点「任务完成时排章节复习」正好放进这个服务）；
  2. LP1、LP2、LP3、LP5；
  3. LP4 按本文 §5；
  4. 紧接着做 §9 学习方案（依赖 LP4 的章节和 `source_start/end`）。§9 改变了「开始学习」的行为，所以 6.5 的循环测试第 4 步要改成「开始学习 → 确认方案」，见 §9.10 第 9 条。
- **6.6** 内部的顺序：
  1. A01：§1 剩下的部分（评估、学习时段、前端回写本地）；
  2. A02：§2；
  3. A03：§4；
  4. A04、A05、A08、P01（审查里的方案已经够具体，不用另外设计）；
  5. A06：§3。
  - A02、A06 不再需要实施方另写方案；用户确认本文后照做。
- **6.7**：F1、F5 按 §3.7 修订；F6 仅在 §10 多源投影真实重算时提供可展示的 mastery_before/after（否则显示任务进度和证据不足）；F3 主动小测与正式复习分离（D2）；F7、F11 的复习数用 §4 的函数；F10 除 `day.tasks_all_completed` 外，还必须有跨设备服务端展示认领（D3）。

## 8. 用户的决定

1. ~~「开始学这份资料」直接建目标和任务，还是先出草案~~（上线清单 §5 第 14 项）：**10-14 用户决定先出方案，用户选好、确认后才建**。不只是这个按钮：所有会新建目标、批量建任务、批量改日期的地方，都按这个原则改，见 §9。
2. ~~隐私说明里写明「备份里的副本 14 天内删除」~~（§6.3）：**10-14 用户同意**，按 §6.3 的文字写。

下面这些是我直接定下的默认值，不需要用户决定，实施时照做；用户有不同意见可以改：
- 学习时段 3 小时没有活动就算结束；学了不到 5 分钟就结束的时段不排章节复习（§3.3）。
- 评估通过线仍为 80 分（仅影响本次任务评估通过）；**AI 评估分不直接加权写章节掌握度**，章节估计由多种独立证据和覆盖度共同决定，见 §10（D5 已确认）。
- 复习统计默认说「次数」，同时给出「项目数」（§4.1）。
- 资料分析每份最多 4 批补要点，约 4.8 万字的输入（§5.3）。
- 资料页的方案由程序直接算，不调用 AI，打开就有、不花钱；想让 AI 按你的情况给方案，点「和教练商量」（§9.2）。
- 没确认的方案保留 7 天；方案确认后不提供「撤销」，因为确认前已经能看到全部任务和日期，之后可以在目标页修改或删除（§9.4）。

## 9. 学习方案：先出方案，用户选好、确认后才建目标和任务（10-14 用户决定）

### 9.1 原则

- 会**新建目标**、**一次建多个任务**、**批量改任务日期**的操作，一律先生成「方案」：用户能看到完整的任务列表和日期，可以调整，确认后才写入。
- 方案本身不写目标和任务。确认时只写方案里列出的内容：看到什么，就建什么。
- 不受影响的：
  - 用户自己手动加一条任务；
  - 已经是「草案 → 确认」的教练写入（`create_goal_tasks`、`add_daily_plan_items` 等）；
  - 今天页的建议草案。

### 9.2 两个入口，同一张方案卡片

| 入口 | 方案从哪里来 | 费用 |
| --- | --- | --- |
| 资料页「开始学这份资料」 | 识别出章节后，程序按章节数直接算出 2–3 个方案（§9.3） | 不调用 AI，打开就有 |
| 教练对话：讨论学习方向，或者点资料页的「排学习计划」 | 教练先问清目标和时间，再用新工具 `propose_study_plan` 给 2–3 个方案（§9.5） | 正常的对话费用 |

- 资料页的方案面板里有「和教练商量」：带着这份资料进入教练对话，预填「我想学《{资料}》，帮我一起定一个学习方案。」
- 两个入口用同一个组件，选择、调整、预览、确认的规则完全一样。

### 9.3 程序算出来的方案（资料页）

新文件 `services/study_plan_builder.py`：

```python
@dataclass
class PlanParams:
    weekdays: list[int]        # 0 = 周一 … 6 = 周日
    per_session: int           # 每次学几章，1–3
    start_date: date
    chapter_ids: list[int]     # 要学的章节，按资料里的顺序
    deadline: date | None = None

def build_schedule(chapters, params) -> list[PlannedTask]: ...   # 每章一个任务
def default_options(chapters, today, deadline=None) -> list[PlanOption]: ...
```

`build_schedule` 的规则：
- 从 `start_date` 往后逐天走，落在 `weekdays` 里的日子，按顺序排 `per_session` 章，章节排完就停。
- **每章一个任务**：一天学 2 章，就是当天 2 个任务。这样每章学完都能单独安排复习（LP1）。
- 任务标题「学习：{章节}」/ "Study: {chapter}"，按 `users.locale`；`task_type='learn'`；带 `chapter_id`。
- **不排复习任务**：每章完成后，系统会按记忆曲线自动安排复习（LP1）。面板上写明这一点。
- 一年内排不完：报错「这个节奏一年内学不完，多选几天，或者每次多学几章。」/ "This pace won't finish within a year. Pick more days or more chapters per session."
- 每次大约多少分钟：用 §5 的 `source_start/end` 估算，每章「字数 ÷ 500 + 10」分钟，限制在 15–90 分钟；同一天的几章相加。没有字数时不显示。

`default_options` 给出的方案：

| key | 名称 | 学习日 | 每次 | 说明 |
| --- | --- | --- | --- | --- |
| `steady` | 稳步 / Steady | 周一到周五 | 1 章 | 没填截止日期时推荐它 |
| `relaxed` | 轻松 / Relaxed | 周一、三、五 | 1 章 | 时间少的时候 |
| `intensive` | 集中 / Intensive | 每天 | 2 章；资料不超过 5 章时用 1 章 | 想快点学完 |
| `deadline` | 按截止日期 / By deadline | 周一到周五，不够就每天 | 按需要 1–3 章 | 只在填了截止日期时出现 |

- 两个方案排出来的日期完全一样时，只留一个（例如资料只有 2 章）。
- 开始日期默认是用户当地的今天；今天不是这个方案的学习日，就从下一个学习日开始。
- 推荐哪一个：
  - 没填截止日期：推荐「稳步」；
  - 填了截止日期：在能按时学完的方案里，推荐最轻松的那个；都来不及，推荐「按截止日期」。
- 「按截止日期」的算法：可用的学习日 = 从开始日期到截止日期之间的周一到周五；每次章数 = 向上取整（章数 ÷ 天数）。超过 3 章，改成每天都学再算一次；还是超过 3 章，就按每次 3 章排，并标明「截止日前学不完」。

### 9.4 数据库与接口

新表 `study_plan_proposals`：

| 字段 | 说明 |
| --- | --- |
| `id` | |
| `user_id` | 外键 `users` `CASCADE`，NOT NULL，有索引 |
| `source` | `material_start`（资料页）、`coach`（教练）、`goal_replan`（目标页重新排）、`training_tasks`、`seven_day`、`replan`（进度页三个按钮，见 §9.7） |
| `material_id` | 外键 `materials` `SET NULL` |
| `goal_id` | 外键 `goals` `SET NULL`；加到已有目标、或者调整已有目标时才有 |
| `conversation_id`、`turn_id`、`tool_call_id` | 只有教练生成的方案才有；`conversation_id` 外键 `chat_conversations` `SET NULL` |
| `status` | `pending`（待确认）、`confirmed`、`dismissed`（不用了）、`superseded`（被新方案替换）、`expired`、`stale`（资料或目标版本已变化） |
| `revision`、`preview_hash` | 每次选方案或编辑预览后版本递增，确认只能提交已看过的最新预览摘要 |
| `material_content_hash`、`outline_revision`、`goal_sync_version` | 生成方案时记录资料/章节或既有目标快照，确认时必须比对 |
| `payload` | JSON：目标名；可选方案（key、名称、说明、参数或任务列表）、推荐 key、章节列表（id、标题、估计分钟）；如提供章节掌握情况，只能使用 §10 的可空 `estimate/coverage/confidence`，证据不足时展示“待验证”，**不得用旧 `Chapter.mastery_level` 伪装已确认的掌握度** |
| `decision` | JSON：用户最后选的 key、调整后的参数、学哪些章、目标名 |
| `result` | JSON：`goal_id`、`task_ids`；重排时是改了哪些任务的日期 |
| `created_at`、`decided_at`、`expires_at` | `expires_at` = 创建后 7 天 |

- 部分唯一索引：同一个用户、同一份资料，`source='material_start'` 并且 `status='pending'` 的方案只能有 1 个。SQLite 和 PostgreSQL 都用 `WHERE status = 'pending' AND source = 'material_start'`。
- 唯一索引 `(user_id, conversation_id, turn_id, tool_call_id)`：和教练草案一样，防止同一次工具调用建出两个方案。
- 过期：后台轮询（`agent_runtime_worker`，和 §3.3 同一个循环）把过期的 `pending` 改成 `expired`；读取时 `expires_at` 已经过了的，也按过期显示。

接口：
- `POST /api/learning/materials/{id}/start-learning`：先按 §5 识别章节，然后：
  - 这份资料已经有待确认的方案：返回它；章节有变化时，用最新的章节重新算一遍 payload；
  - 已经有进行中的目标，每一章都有任务：返回 `already_planned`；
  - 已经有进行中的目标，但有的章还没有任务（例如重新识别后多出来的章）：方案只排这些章，`goal_id` 指向这个目标，面板上写「加到已有目标「{0}」」；
  - 其他情况：新建一个方案；
  - **这个接口不建目标，也不建任务。**
- `GET /api/plan-proposals/{id}`：读取本人的方案。
- 对话的消息列表接口：每条助手消息带上它生成的方案，和草案的 `get_drafts_for_messages` 同样的做法。
- `POST /api/plan-proposals/{id}/preview`，请求 `{option_key, adjustments, revision}`：按 §9.3 算出完整任务列表，**不写 Goal/Task**；但保存本次用户已看到的标准化 decision、全部任务预览、preview_hash，并使 revision 递增。返回新 revision、preview_hash 供最终确认。
  - `adjustments` = `{weekdays, per_session, start_date, chapter_ids, deadline, goal_title}`，都是可选的，不传就用这个方案原来的。
  - 校验：`weekdays` 至少 1 天；`per_session` 1–3；`start_date` 不早于用户当地的今天；`chapter_ids` 必须属于这份资料。
  - 返回：
    ```json
    {"tasks": [{"chapter_id": 11, "title": "学习：第一章 向量", "planned_date": "2026-10-14", "minutes": 25}],
     "sessions": 30, "finish_date": "2026-11-25", "minutes_per_session": 25,
     "deadline": {"date": "2026-11-20", "on_time": false, "late_days": 5},
     "warnings": []}
    ```
  - 教练给的 `custom_tasks` 方案（§9.5）是一份明确的任务列表，只能改目标名，不能用「调整」。
- `POST /api/plan-proposals/{id}/confirm`，仅请求 `{revision, preview_hash}`，并带由用户明确确认动作产生的 `Idempotency-Key`。**不接受确认请求临时附带一套未预览的 adjustments/任务列表**：
  1. 加用户级写锁。方案必须是 `pending`，并且没过期：
     - 已经是 `confirmed`：返回保存的结果。重复点确认、网络重试，都只建一次；
     - `dismissed`、`superseded`、`expired`：409 `PROPOSAL_NOT_PENDING`，带上当前状态。
  2. 服务器比对 revision、preview_hash、原资料的 content_hash/章节版本、已有目标 sync_version，**从已保存的最终 decision 重新算一遍**任务列表，不信任前端拼出的结果。若重新计算结果或归属变化、章节消失、与已预览任务不一致，返回 409 让用户重新预览；不能悄悄跳过一条任务后还说创建成功。
  3. 在一个事务里：
     - 建目标，或者用 `goal_id` 指向的已有目标；
     - 按列表建任务；
     - 在目标上记下这次的节奏：新增 `goals.plan_weekdays`（String(20)，例如 `"0,1,2,3,4"`）和 `goals.plan_per_session`（Integer）；另外写 `plan_start_date`、`plan_study_days_per_week`（学习日的天数）、`plan_total_days`；
     - 记 `goal.created`、`task.created` 事件，payload 和 dedupe 与 `goals.py` 现在的写法一样；
     - 方案改成 `confirmed`，写上 `decision` 和 `result`；
     - 同一份资料其他待确认的方案改成 `superseded`。
  4. 返回 `{goal, tasks, first_task}`，`first_task` 是日期最早的任务。
- `POST /api/plan-proposals/{id}/dismiss`：改成 `dismissed`。只有对话里的卡片有「不用这个方案」；资料页面板的「先不建」只是关掉面板，方案保留。

### 9.5 教练：讨论学习方向时，给方案卡片

新工具 `propose_study_plan`，加进 `services/tool_registry.py` 的 `COACH_DRAFT_TOOLS`（`kind='write_draft'`、`requires_confirmation=True`、`label='准备学习方案'`）：

```python
class PlanOptionArgs(ToolArguments):
    key: Literal['a', 'b', 'c']
    label: str = Field(min_length=1, max_length=20)      # 例如「先打基础」
    summary: str = Field(min_length=1, max_length=200)   # 为什么适合这个用户，一两句话
    kind: Literal['chapter_schedule', 'custom_tasks']
    weekdays: list[int] | None = None                    # chapter_schedule 用
    per_session: int | None = Field(default=None, ge=1, le=3)
    start_date: str | None = Field(default=None, max_length=10)
    chapter_ids: list[int] | None = Field(default=None, max_length=60)
    tasks: list[DraftTask] | None = Field(default=None, max_length=30)   # custom_tasks 用，每项必须有 planned_date

class ProposeStudyPlanArguments(ToolArguments):
    goal_title: str = Field(min_length=1, max_length=120)
    goal_description: str = Field(default='', max_length=1000)
    material_id: int | None = Field(default=None, gt=0)
    existing_goal_id: int | None = Field(default=None, gt=0)
    options: list[PlanOptionArgs] = Field(min_length=1, max_length=3)
    recommended_key: Literal['a', 'b', 'c']
```

- `chapter_schedule`：按章节排，和资料页的方案一样，用 §9.3 的 `build_schedule`，必须有 `material_id`；
- `custom_tasks`：不按章节的计划（例如「先做 3 个小项目」），是一份明确的任务列表。

执行：
- 校验：资料、目标、章节都属于本人；`custom_tasks` 的日期不早于用户当地的今天。
- 建方案：`source='coach'`，记下 `conversation_id`、`turn_id`、`tool_call_id`。同一个对话里，同一份资料（没有资料时按同一个目标名）之前待确认的教练方案，改成 `superseded`。
- 返回给模型：`{"proposal_id", "status": "waiting_for_user", "options": [{"key", "label", "sessions", "finish_date"}]}`。模型用一两句话说明各方案的取舍就够了，**不要在文字里再把任务列表抄一遍**。

提示词规则（加在 §3.5 同一段工具说明里）：
- 中文：「用户想定学习计划、讨论学习方向时：信息不够就先问，最多问 2 个问题（想达到什么、每周大概有几天、有没有截止日期）；然后用 propose_study_plan 给 2–3 个取舍不同的方案，说明各自适合什么情况。用户想改，就按要求再调用一次 propose_study_plan。不要用 create_goal_tasks 建长期计划，create_goal_tasks 只用于用户已经说清楚要做哪几件事的少量任务。方案要用户确认后才会建立，不要说『已经帮你建好了』。」
- 英文："When the user wants a study plan or is discussing what to study: if you lack information, ask at most 2 questions (what they want to achieve, roughly how many days a week, any deadline). Then call propose_study_plan with 2–3 options that make different trade-offs, and say what each suits. If the user wants changes, call propose_study_plan again. Don't use create_goal_tasks for long-term plans; use it only for a few tasks the user has spelled out. Nothing is created until the user confirms, so never say it's already set up."

其他：
- 资料页的「排学习计划」：改成带资料 ID（A05 的做法）进入教练，预填「我想学《{0}》，帮我一起定一个学习方案。」/ "I want to study "{0}". Help me work out a study plan."。原来那句「先给我草案」去掉。
- 用户在卡片上确认后，不需要再在对话里发消息；教练下一轮用已有的 `get_goals_and_plans` 就能看到新目标。

### 9.6 方案面板（前端设计）

新组件：
- `features/learning/PlanProposalSheet.tsx`：完整面板；
- `features/learning/PlanProposalCard.tsx`：对话里的紧凑卡片；
- 两者共用 `usePlanProposal(id)`。

尺寸：
- 桌面（≥ 960px）：居中对话框，宽 760px；
- 手机（390px）：全屏面板，主按钮固定在底部。

从上到下：

1. **标题**「选一个学习方案」/ "Choose a study plan"。
   - 副标题「《{0}》· {1} 章 · 每章学完后会自动安排复习」/ "{0} · {1} chapters · reviews are scheduled automatically after each chapter"；
   - 加到已有目标时，副标题后面加「· 加到「{0}」」/ "· adding to "{0}""；
   - §5.5 的 `partial` 提示放在这里，一行，带按钮。
2. **「我有截止日期」/ "I have a deadline"**：一个小开关，打开后出现日期框。填了以后，每个方案卡片都显示能不能按时学完，并且多出「按截止日期」方案。
3. **方案卡片**：单选（`role="radiogroup"`，方向键切换）；桌面三列，手机竖排。每张卡片：
   - 名称，推荐的那张加「推荐」/ "Recommended" 标签；
   - 节奏：「每周一到五 · 每次 1 章」/ "Mon–Fri · 1 chapter a session"；
   - 大字「约 6 周」/ "About 6 weeks"，旁边小字「11月25日学完」/ "Done by Nov 25"；
   - 「每次约 25 分钟」/ "~25 min a session"，没有估计时不显示；
   - 教练给的方案，多一行灰色小字的 summary；
   - 填了截止日期时：「✓ 截止日前能学完」/ "✓ Done before the deadline"，或者「⚠ 比截止日晚 {0} 天」/ "⚠ {0} days past the deadline"。图标配文字，不能只靠颜色区分；
   - 手机上，没选中的卡片只显示一行：名称 · 节奏 · 学完日期。
4. **选中方案的预览**「前 3 次」/ "First 3 sessions"：
   - 一行一次：「今天 · 学习：第一章 向量」「10月15日 周三 · 学习：第二章 矩阵」，日期按用户的语言格式化（L 的规则）；
   - 「查看全部 {0} 个任务」/ "See all {0} tasks"：展开按周分组的完整列表，组标题「第 1 周 · 10月14日–10月20日」/ "Week 1 · Oct 14–20"；
   - 预览区域加 `aria-live="polite"`，调整后读屏能听到更新。
5. **「调整」/ "Adjust"**，默认收起：
   - 学习日：7 个可以切换的小按钮「一 二 三 四 五 六 日」/ "M T W T F S S"，至少要留 1 个；
   - 每次学：分段按钮「1 章 / 2 章 / 3 章」/ "1 / 2 / 3 chapters"；
   - 从哪天开始：日期框，不能早于今天；
   - 学哪些章：章节清单，默认全选；上面有「全选」/ "Select all" 和「跳过已掌握的」/ "Skip mastered"，掌握度 ≥ 80 的章节旁边显示「已掌握」/ "Mastered"；
   - 目标名称：输入框，默认「学习：{资料}」/ "Study: {material}"；
   - 改了任何一项，卡片名称变成「{0} · 已调整」/ "{0} · adjusted"；300ms 防抖后调用 preview 接口刷新预览；
   - 教练给的 `custom_tasks` 方案不显示「调整」，只能改目标名称。
6. **底部**：
   - 一行说明「确认后才会建立。之后可以在目标页修改或删除。」/ "Nothing is created until you confirm. You can change or delete it later on the Goals page."；
   - 文字按钮「和教练商量」/ "Discuss with the coach"，只在资料页打开的面板里有；
   - 次按钮「先不建」/ "Not now"：关掉面板，方案保留 7 天。下次点「开始学这份资料」回到这里，调整也还在：调整过的内容存在 sessionStorage `mnemox.plan-draft:{userId}:{proposalId}`；
   - 主按钮「建立目标和 {0} 个任务」/ "Create goal and {0} tasks"；加到已有目标时是「加入 {0} 个任务」/ "Add {0} tasks"。没有选章节时不能点；点了显示「正在建立…」/ "Creating…"。
7. **建立以后**，在同一个面板里切换显示：
   - 对勾图标，加「已建立目标「{0}」和 {1} 个学习任务」/ "Created "{0}" with {1} study tasks"；
   - 「第一件：{0} · {1}」/ "First: {0} · {1}"，第二个参数是「今天」或日期；
   - 主按钮：第一件是今天的，就是「现在开始」/ "Start now"，走 F1 的路线进入资料页的学习条；否则是「去今天」/ "Go to Today"。次按钮「查看目标」/ "View goal"；
   - 建立后调用 `syncEngine.syncAll()`，并让今天页的数据失效。
8. **对话里的紧凑卡片**（`PlanProposalCard`）：
   - 标题「学习方案 · {0}」/ "Study plan · {0}"；
   - 2–3 个方案并排的小卡片：名称、节奏、学完日期、推荐标签；
   - 「查看完整方案」/ "Open full plan"：打开上面第 1–7 点的面板；「不用这个方案」/ "Not this one"：dismiss；
   - 其他状态，都不能再确认：
     - 已建立：「已建立：{0} · {1} 个任务」/ "Created: {0} · {1} tasks"，带「查看目标」；
     - 被替换：「这个方案已被新方案替换」/ "Replaced by a newer plan"；
     - 过期：「这个方案已过期」/ "This plan has expired"；
     - 不用了：「已放弃这个方案」/ "Plan dismissed"。

### 9.7 同一个原则下，要一起改的其他入口

| 入口 | 现在 | 改为 |
| --- | --- | --- |
| 资料页「开始学这份资料」 | 直接建目标，每章一个任务，从今天起每天一个，周末也排 | §9.6 的方案面板 |
| 资料页「排学习计划」 | 发一句话给教练；教练可能用 `create_goal_tasks` 出一个最多 12 个任务的草案，排不下整本书 | 带资料 ID 进教练，教练用 `propose_study_plan`（§9.5） |
| 目标页「设定学习计划」（有资料的目标：`GoalDialogs.tsx` 的 `PlanDialog` → `POST /api/goals/{id}/plan`） | 填天数后直接生成本周任务 | 打开同一个方案面板：`source='goal_replan'`，`goal_id` 是这个目标，只排这个目标里还没有任务的章节。没有资料的目标（手动写几条任务）不变 |
| 目标页「生成下周任务」（`POST /api/goals/{id}/plan/next-week`） | 直接生成；去重只看这一周，已经排在别的周的章节会被重复建；写死了跳过周末 | 保留，这是按已经确认的计划往下排。但去重改成看整个目标：这一章在这个目标里已经有任务就跳过；学习日按 `plan_weekdays`，不再写死跳过周末 |
| 进度页「生成训练任务」「生成 7 天计划」（`learning.py:1115`、`:1151`） | 直接建 | 点了先建一个只有 1 个选项的方案（`training_tasks`、`seven_day`），用同一个面板预览，「调整」里不适用的项隐藏；确认后才建 |
| 进度页「自适应重排」（`learning.py:1198`） | 直接改任务日期 | 先出方案，一行一个「{任务}：10月14日 → 10月16日」；确认时只改版本号没变过的任务，变过的跳过，并在结果里说明 |
| `/batch-start-learning`（前端没有调用） | 批量建目标 | 只识别章节、生成方案（§5.4） |
| 教练的 `create_goal_tasks`、`add_daily_plan_items`，今天页的建议草案 | 已经是确认后才写入 | 不变 |
| 用户自己手动加一条任务 | 直接加 | 不变：这是用户自己写的，不是替用户安排 |
| 示例数据（`routers/system.py` 的 demo-seed） | 直接建 | 不变：这是示例 |

### 9.8 对其他步骤的影响

- LP1 的验收「新用户导入资料并开始学习后，今天页没有到期复习，『今天这一件事』是学习任务」：改成在「确认方案」之后检查。
- LP2：确认方案建出的任务和其他任务一样，今天页、计划页都能看到。
- F1：方案建立后的「现在开始」，就是 F1 的入口。
- F7、F10 不受影响。

### 9.9 这次不做

- 方案确认后的「撤销」：确认前已经能看到全部任务和日期，之后可以在目标页删除。
- 在方案里拖动单个任务改日期：确认后在目标页、计划页改。
- 根据用户过去的学习时间，自动推荐学习日：以后可以接画像。

### 9.10 验收

1. 新用户导入资料 → 点「开始学这份资料」→ 看到 3 个方案；这时 `goals`、`tasks` 的行数不变。
2. 选「稳步」→ 学习日改成周二、周四 → 预览的日期都落在周二、周四 → 确认 → 任务数等于选中的章节数，日期和预览完全一样。
3. 连点两次确认，或者用同一个 `Idempotency-Key` 重试：只建一次。
4. 点「先不建」，再点「开始学这份资料」：回到同一个方案，调整还在。确认以后再点：按钮变成「继续学习」。
5. 教练对话：说「我想 3 周学完这本书，周末有空」→ 教练给出 2–3 个方案卡片 → 说「把第二个改成每周 4 天」→ 出现新卡片，旧卡片显示「已被新方案替换」→ 确认新卡片，建立目标和任务；再用接口确认旧方案，返回 409。
6. 截止日期：填一个来不及的日期，卡片显示「比截止日晚 N 天」；「按截止日期」方案每次 3 章仍然来不及时，有对应的提示。
7. 进度页三个按钮：点了只出预览，数据库不变；确认后才写。「自适应重排」确认前，另一台设备改了其中一个任务：这个任务被跳过，并且有说明。
8. 在已经全部排好的目标上点「生成下周任务」：不产生重复任务。
9. 6.5 的循环测试（`backend/tests/e2e/test_learning_loop.py`）第 4 步改成：开始学习 → 确认方案 → 今天页有学习任务、没有到期复习。
10. 英文界面全是英文；390px 下卡片竖排，主按钮固定在底部；键盘能用方向键切换方案，用 Tab 走到「调整」和确认按钮。
11. 别的用户的方案编号：读取、预览、确认都返回 404。


## 10. D5 已确认：章节掌握度由多种学习证据综合推断

> **不能**使用旧 §2.2 的“旧掌握度 × 0.7 + 本次 AI 总分 × 0.3”，也不能用 task_only 评分按 0.15 权重提高章节掌握度。AI 对本次讲解的评分仅为一种能力信号，不等于对整章知识的证明。

### 10.1 明确区分评分和掌握度

| 来源 | 提供的证据 | 对掌握度的作用 |
| --- | --- | --- |
| 结构化主动小测与独立做题 | 逐题对错、题目/概念、难度、解析和提示情况 | 直接证据，必须能定位到具体概念 |
| 隔日或间隔复习 | 延迟回忆、正确度、记忆稳定性与遗忘情况 | 直接证据，校验“过一段时间还会不会” |
| 应用题与实际任务 | 独立应用、推理正确性、完成条件 | 直接证据，区分知道与能用 |
| 费曼复述/AI 产出评估 | 讲解覆盖、具体错漏、rubric 和来源引用 | **辅助直接证据**；只有映射概念且有可靠依据时纳入 |
| 学习时长、频率、自评、提示数 | 行为/自信、难度及完成过程 | 弱间接信号，可影响信心、遗忘风险和复习建议；不凭时间直接涨分 |

“本次评估得了 85 分”可触发原任务通过阈值，但不意味着“这一章掌握度变成 85%”或“本次增加 25%”。

### 10.2 统一证据与投影链

LearningEvent → LearnerEvidence（concept_id、evidence_type、score、reliability、source_event_id、时间、证据出处） → 现有 recompute_concept_state → UserConceptState（mastery_estimate、confidence、forgetting_risk） → **统一章节聚合服务**。

- 复用现有 LearnerEvidence / UserConceptState 和 learner_model_service，不新增一套互相竞争的学习分数。每次 AI 评估保存原回答、rubric、模型/版本及依据；只有明确概念映射与可验证评估结论，才写对应概念的 explanation 证据。task_only 仅记任务分数。
- 一份答案无论重试、切设备还是被 AI 多次点评，都不能伪装成多份独立学习证据；使用尝试 ID、source_event_id 和统一去重。错误、遗忘、提示和用户撤销都允许估计下降，不强制只涨不跌。
- 章节聚合依赖 **章节已关联的概念集**；计算“有直接有效证据的概念覆盖度 / 全部应学概念”与各概念估计、来源独立性、置信度和时效。未知概念不可直接按 0 算，但也不能只考会的一道题就宣称整章 100%；低覆盖/少来源时 **estimate=null、evidence_insufficient=true**，显示“掌握情况待更多练习验证”。
- 覆盖度阈值、不同来源的 reliability、遗忘衰减是**版本化待标定参数**，按既有学习者模型规则和模拟/真实标注样本校准，不能未经验证凭一次 AI 评分设死整章权重。达到可显示门槛时仍展示覆盖度、置信度以及主要证据。
- 任何 mastery_delta 均由统一投影**真实重算前后状态**得到。异步尚未更新、来源不清、证据不足时返回 null + reason；UI 用“完成任务 2/3”“新做了 3 道题”等真实变化替代假掌握百分比。

### 10.3 迁移现有章节直接赋分路径

当前 review.py 有两种独立写 Chapter.mastery_level 的规则：手动复习按 quality 加减，AI 复习使用 0.7/0.3 平滑。若再让任务评估直接写一次，会形成三个分数来源，与 UserConceptState 证据投影不一致。

**迁移契约**：建立统一 get_chapter_mastery(user_id, chapter_id) 汇总服务，正式展示以多证据投影为单一事实源；旧 Chapter.mastery_level 列临时作为只读兼容缓存或标为“历史旧口径”，逐步移除复习/评估的直接写值操作。旧数据保留且区分 legacy 来源，不回填伪造的逐题证据。复习的 FSRS/SM-2 下次日期仍独立按真实复习结果更新，掌握度新算法不改变排期语义。

### 10.4 接口与强制测试

GET /api/learning/chapters/{id}/mastery（拟议）：estimate(number|null)、confidence、coverage、observed_concepts、total_concepts、forgetting_risk、source_counts(quiz/review/application/explanation)、model_version、evidence_insufficient、as_of；个人章节才可查。历史旧数值不得冒充新投影。

验收覆盖：只阅读/学了 90 分钟不涨掌握度；AI 只给一次高分也不直接影响全章；多次独立做题、隔日回忆、应用与复述让概念/章节估计有可解释变化；错题和遗忘可以下降；重复评估不双计；F8 撤销后重算而非简单减 delta；无关联概念、单来源或低覆盖显示“待验证”；报告和前端引用同一数值，不跨用户泄露。

## 11. D2–D4 的跨阶段确认规则

- **D2**：主动小测与间隔复习完全分离，新增独立 quiz attempt；主动打开/取消小测不得触发原有章节复习入队，不得提前修改下一次复习日期。真实学后复习、正式复习仍走 ReviewSchedule（见补充设计 §7.2）。
- **D3**：F10 今日任务全部完成弹窗必须每账号每当地日跨设备最多一次；后端原子 completion_ack 认领与业务完成事件分离。浏览器 localStorage 不承担跨端保证（见补充设计 §7.6）。
- **D4**：注销时外部存储/SQL/文件清理如果有残留，必须持久化可恢复的 deletion job（含清理阶段），用户端不能宣称“全部删除成功”；后台或管理员 CLI 重试直至完成。每日备份要有**时间上的 14 天过期界限**：只保留 14 份不能严格保证停机后的清理期限。恢复旧快照时先重放注销记录防止已注销账号复活（见 §6.3、账号方案 U3）。

