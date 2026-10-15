# A04 教练记忆 / 错题检索 checkpoint

已按 2026-10-13_product-closure-performance-cli-audit.md A04 实现。

- 教练记忆搜索复用 memory_context_service 的过期、生效区间、内部键、owner 与资料范围筛选；confirmed事实入口默认行为保持不变。
- 待确认推测使用独立 select_memory_candidates 分支，共享生命周期规则，仅取 staged 声明/候选；返回继续带 unconfirmed/status/confirmed_by。
- 关键词在数据库限量前筛选，移除最新500记忆及最新300错题的先截断后匹配。
- 错题搜索继续校验错题和题目双重owner，保留日期/掌握状态筛选，SQL匹配转义通配符。
- 教练记忆工具补充可选 material_ids 供明确资料范围查询；默认无范围保持跨资料检索。

验证（临时 SQLite，固定测试 SECRET_KEY，无付费模型）：
`backend/venv/bin/python -m pytest tests/test_a04_coach_memory_search.py tests/test_temporal_memory_lifecycle.py tests/test_memory_review_gate.py -q`
结果 16 passed。覆盖510条更新记忆后的旧匹配、311条更新错题后的旧匹配、SQL字面通配符、过期/未来/已失效声明、内部键、候选标记、资料范围、owner隔离、确认事实消费者不混入候选。

无迁移、无部署、无推送、无线上数据修改。
