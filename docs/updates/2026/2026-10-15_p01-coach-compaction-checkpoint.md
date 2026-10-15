# P01 对话压缩事务边界

依据：2026-10-13_product-closure-performance-cli-audit.md P01。

## 已完成

- 模型调用前读取归属、摘要版本、时区与语言的普通值快照，再 rollback 释放读事务。
- 模型返回后在短事务内重新检查对话归属，并按摘要 id / 覆盖游标 / 内容检测并发变化。
- 写入阶段锁定对话；SQLite 使用写预留，PostgreSQL 使用行锁。并发摘要不覆盖已提交的新摘要，不重复创建摘要。
- 对话被删除返回 404；模型失败不推进游标，保留原有裁剪降级。
- 主动压缩的工具 token 预算包含新增练习记录工具。

## 验证

`tests/test_p01_coach_compaction.py tests/test_coach_history_s3.py`：7 passed。

隔离 SQLite 单连接池、4 个可控慢模型同时等待、20 次只读请求：本次读请求 P95 0.81 ms；模型等待期间所有请求 session 均无活动事务；只有一个并发摘要落库。覆盖并发删除、并发更新、模型失败与原历史压缩行为。

此数字仅是隔离 fixture 结果，不是线上性能承诺。评估路径 P01 由 A02 实现；正式 PostgreSQL 集成验证在总验收阶段记录。
