# F2 任务完成评估 checkpoint — 2026-10-15

依据：2026-10-13 learning-feedback F2、2026-10-14 prelaunch design gaps §7.1、A02 已确认评估契约。

## 本模块完成

- 计划页学习任务勾选复用共享 EvalDialog；允许明确“跳过评估，直接完成”。
- 学习、练习、总结及未知类型均先评估；里程碑/复习任务保留直接完成任务的行为，不伪造 review.completed。
- 目标页同步复习任务豁免，并使评估后的真实日进展查询失效。
- 原始 Markdown 中的绑定学习任务 checkbox 在服务器返回 TASK_EVALUATION_REQUIRED，不能绕过评估；非任务个人备忘继续正常保存。
- 尚未同步到本地的绑定计划任务先要求同步，不能走 Markdown 完成的旁路。
- today HTTP task → EvalDialog 适配保留 server id/version，避免失去 A02 并发保护。

## 验证

- backend/venv/bin/python -m pytest -q tests/test_f2_plan_evaluation.py：3 passed，独立临时 SQLite。
- 前端 taskEvaluation.test.ts 与 planTaskSource.test.ts：7 passed（与 F10 一并运行的13项全部通过）。
- TypeScript 无报错；未调用付费模型、未使用生产数据库。

## 剩余集成

- TodayPage 的 F2 勾选接入已随“每日反馈 UI”关联提交；该文件同时承载 F7/F10，验证见对应UI checkpoint。
- 共享 EvalDialog 的历史/评估/quiz 由 A02/F3 模块维护；本模块不重复实现。
- 新文案英文映射由统一字典集成维护。
