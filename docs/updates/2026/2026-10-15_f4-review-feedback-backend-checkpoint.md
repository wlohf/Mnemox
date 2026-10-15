# F4 复习即时反馈后端 checkpoint

承接前端 F4，按学习反馈设计实现两个错题入口的一致契约。

- ReviewCompleteRequest / WrongQuestionReview 接受可选 user_answer（最多500字）；原文保存在规范 review.completed 的事件 payload，不新增数据库字段。
- 完成响应返回调度器真实 next_review_at，以及错题 mastery_status_before / mastery_status_after。
- 章节自评完成也返回真实 next_review_at；本模块不伪造章节掌握度变化。
- 幂等重放返回第一次完成的反馈，不重复计次、不用重放时的状态覆盖原反馈。

验证：临时SQLite，固定SECRET_KEY，test_f4_review_feedback.py + test_a03_review_activity.py + test_review_tasks_api.py，7 passed。覆盖500/501边界、可选输入、原文事件持久化、真实排程/状态变化、重试同一响应。

后续独立D5 review迁移移除既有章节直接赋分与无映射总分平摊。无部署、推送或线上数据修改。
