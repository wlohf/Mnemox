# A02 / D5 实施 checkpoint

## Migration 57 — ready

Why：评估缺少原回答、评估依据、尝试标识与独立归属，无法安全重试或回看。
What：扩展 output_evaluations；用户直接归属非空；每用户 attempt 唯一；章节/学习会话 SET NULL；保留来源、模型、概念结论与可空真实投影值。

历史数据遵循 2026-10-14_learning-closure-technical-design.md §2.1、§2.7：优先 task→goal 回填，再 material；真正无法归属者删除并打印数量。跨用户归属冲突在任何清理前中止，不猜测归属。仅在隔离临时库验证，未运行线上迁移。

文件：
- backend/alembic/versions/20261015_57_output_evaluation_attempts.py
- backend/tests/test_a02_evaluation_migration.py

验证：SQLite upgrade56→57→56、归属回填、孤儿计数、旧字段可空、非空用户/用户attempt唯一约束、外键检查、冲突中止，2 tests passed；同次运行 LP1 completion 4 tests passed（6 total）。PostgreSQL使用可移植SQL/batch正常ALTER，尚无真实PG测试环境，不宣称已实际执行。

## A02 application — ready; D5 consumer migration follows

本次应用模块：评估模型快照/等待前rollback/写回版本、owner、会话重新验证/共用幂等回执/纯读历史/每任务最新评估聚合/有来源概念证据。D5只读统一章节诊断，参数未标定，章节百分比保留 null + reason，旧mastery列不用于新投影。

11个fake-provider专项后端测试已通过（并发重试、响应丢失、重复回答证据不双计、模型失败、等待期别的写入、任务改版、owner改变、session结束、纯读历史和D5多来源门槛）。

新增验证：前端evalAttempt/EvaluationHistory共6 tests passed（响应丢失原版本重放、修订新ID、账号隔离、历史反馈/原文/修订/旧记录缺答案），后端补旧客户端版本在模型前拒绝及每任务最新分聚合。tsc当前仅其他模块Today/Plans的invalidateToday导出集成缺口，A02自身无类型错误。

应用文件：backend/app/models/progress.py、routers/learning.py、services/evaluation_service.py、services/chapter_mastery_service.py、tests/test_a02_evaluation_attempts.py；frontend/src/features/learning/EvalDialog.tsx、EvaluationHistory.tsx及test、evalAttempt.ts及test、services/learningApi.ts、hooks/useOfflineGoalTasks.ts（root授权窄改版本映射）。

确切剩余：D5 §10.3正式消费者仍有旧Chapter.mastery_level，将按root新授权另模块迁移mastery-map/progress-engine及相关UI；root统一登记JSON/翻译/完成通知依赖，集成后tsc。PG真实执行未验证。

给root归属/导出登记：
- JSON_REDACT_COLUMNS: output_evaluations.source_ref / evaluator / concept_results / assessment_meta
- SAFE_SENSITIVE_COLUMNS: output_evaluations.request_fingerprint（若字段审计要求）

新增翻译（root统一整合 en-US.json）：
- 对照了「{0}」的原文 → Checked against the text of "{0}"
- 对照了「{0}」的要点 → Checked against the key points of "{0}"
- 没有对照资料原文，只看表达是否清楚、完整 → Not checked against your material — only clarity and completeness
- 这次评估没有保存对照范围 → This evaluation did not save its reference scope
- 上次评估：{0} 分 · {1} → Last evaluation: {0} · {1}
- 这次评估没有保存原回答 → This evaluation didn't save your answer
- 评估标准：{0} → Rubric: {0}
- 在上次的基础上改 → Revise from last time
- 暂时无法读取上次评估，请稍后重试 → Could not load your last evaluation. Try again later.
- 今天已完成 {0}/{1} 项任务 → Completed {0}/{1} tasks today
- 章节掌握情况仍待更多练习与复习验证 → Chapter mastery needs more practice and review to verify
- 讲清了 → Explained
- 部分讲到 → Partly covered
- 没讲到 → Not covered
- 有错误 → Has errors

后端新增错误：
- 任务与章节所属资料不一致 → The task and chapter belong to different materials
- 评估依据已更新，请重新提交 → The evaluation reference changed. Please submit again.

## D5 §10.3 正式消费者迁移 — ready

Why：只有新GET守门仍不足以满足D5。旧mastery-map、进度引擎、材料章节列表和计划优先级仍会把Chapter.mastery_level当正式掌握值。
What：所有正式章节API统一get_chapter_masteries批量只读投影；旧列仅保留不改，不返回为新掌握值。未知章节/资料均null，map不将未知算薄弱、章节列表显示待验证；有章节权重而章节证据未知时综合进度也null，不零填或悄悄把权重转给单一AI分数。用户显式将章节权重设0时其余真实活动统计保留原有语义。学习路径与计划排序可用真实错题数，不能用legacy章节分。报告ReportPage/reportModel、GoalsPage未直接消费章节数值，无需额外改动；资料章节选择器通过统一材料API得到相同新口径。

D5 consumer文件：
- backend/app/services/chapter_mastery_service.py（批量纯读）
- backend/app/routers/learning.py（mastery-map/progress-engine/material plan/seven-day proposal）
- backend/app/routers/materials.py（章节纯读serializer，不写ORM旧列）
- backend/app/services/progress_plan_proposals.py（不据旧值排序）
- backend/tests/test_d5_chapter_consumers.py
- frontend/src/services/learningApi.ts
- frontend/src/features/mastery/{masteryModel.ts,masteryModel.test.ts,MasteryPage.tsx}
- frontend/src/features/progress/{progressModel.ts,ProgressPage.tsx}
- frontend/src/features/materials/MaterialReader.tsx

验证：3个独立D5测试通过：跨map/progress/materials/plan统一null/model版本且旧列37保留不变、41章固定4次SELECT、撤销并重算后证据覆盖消失。A02/LP4联合回归通过（首次35含导入测试重复收集，随后清除重复并单跑D5为3）。前端mastery/progress模型15 tests passed；tsc --noEmit通过；git diff --check通过。与P02协作，learning.py提交时排除/tmp/p02-learning.patch，不混入性能模块。

确切剩余：章节显示阈值/多来源权重无已批准标定依据，仍明确calibration_pending/null，不宣称数学标定已完成；root统一翻译/导出登记与最终跨模块回归。PG迁移真实执行未验证。F3未通过评估转小测入口由本代理随后补小集成提交。

D5新增翻译供root整合：
- 平均 {0} → Average {0}
- 已验证 {0}/{1} 个知识点 → Verified {0}/{1} concepts
- 已验证 {0}/{1} 个知识点；概念置信度 {2}%；做题 {3}，复习 {4}，应用 {5}，讲解 {6} → Verified {0}/{1} concepts; concept confidence {2}%; quizzes {3}, reviews {4}, applications {5}, explanations {6}
- 章节证据不足，暂不合成总进度 → Chapter evidence is insufficient to calculate overall progress
- 掌握 {0}% → Mastery {0}%
- 待验证 → Needs verification

## A02 → F3 小集成 — ready

未通过的章节评估现在提供“出 3 道题考我”，临时隐藏评估弹窗打开现有ChapterQuizDialog，关闭小测回到评估反馈。不复用已因评估结束的StudySession，不改正式复习排期；无章节继续原有“先继续学”路径。
文件：frontend/src/features/learning/EvalDialog.tsx。
验证：tsc通过；评估attempt/history 6 tests passed；实际ChapterQuizDialog/chapterQuizApi 6 tests passed；diff检查通过。
剩余：root最终跨模块回归/翻译整合，章节数学标定与真实PG验证保持前述限制；本代理授权代码工作已完成。
