# D5 review 入口迁移 checkpoint

按已确认章节证据投影方案，接入 evaluation_mastery 模块的 get_chapter_mastery 纯读helper。

- review.py章节自评不再按quality加减固定分，AI章节复习不再用总分加权写 Chapter.mastery_level。既有列保留历史数据但不作为新的展示依据。
- 章节完成响应返回chapter_mastery的证据说明，mastery_before/after取真实estimate；未标定时为null，并用next_review_at反馈真实排程。列表/创建响应不再把legacy章分映射成掌握状态或百分比。
- record_review_result_evidence对章节整体质量/总分不再平摊到所有ConceptLink。只有明确owned concept_id才记该概念的review_result；继续由record_evidence更新concept state。其他错题/卡片路径保留原有映射。
- AI总分仍保存在review.completed.normalized_score中，未映射证据不丢失，也不伪造掌握度。

验证（临时SQLite，无付费模型）：
1. test_d5_review_evidence.py + test_learner_model_service.py + test_f4_review_feedback.py + test_review_tasks_api.py：19 passed。
2. test_projection_outbox.py -k review_event：1 passed，保留明确错题概念投影。
覆盖章节自评/AI总分均不修改legacy章分或批量写concept证据、单一明确owner映射、跨owner拒绝、事件重放幂等和F4真实反馈。

依赖同轮chapter_mastery_service.py，由evaluation_mastery模块独立提交。无迁移、部署、推送或线上数据修改。
