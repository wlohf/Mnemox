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
