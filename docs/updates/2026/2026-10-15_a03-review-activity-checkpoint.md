# A03 复习统计统一 checkpoint

已按 2026-10-14_learning-closure-technical-design.md §4 实现。

- 新增只读 review_activity(db,user_id,*,start_utc,end_utc)，仅从 review.completed 事件计算 done / items / remembered / by_type；区间为 [start,end)，quality >= 3 计记住。
- 教练与周报共用统计。days=7 明确为用户时区本自然周，days=30 为包含今天的近30自然日；工具描述和 period 一同更新。报告观察截止时刻沿用原有 inclusive 契约。
- 周报来源明细读取不可变事件 payload，最多8条不影响完整统计；报告摘要显示次数及项目数。
- 错题本复习保存更新前 scheduled_date，写规范完成事件及下一次排程事件；保留原 question.* 事件与 attempt 幂等。
- 不补历史缺失事件、不修改到期队列口径、不迁移数据库。

验证（临时 SQLite，固定测试 SECRET_KEY，无付费模型）：
`backend/venv/bin/python -m pytest tests/test_a03_review_activity.py tests/test_weekly_learning_report_service.py tests/test_review_tasks_api.py -q`
结果 7 passed。覆盖同项目多次、重试去重、owner隔离、当地00:30与半开日界、pending/archived排程不改历史统计、教练周报一致、超过8条来源仍完整统计、错题本完成+下一次排程幂等。

未部署、未推送、未操作线上数据。
