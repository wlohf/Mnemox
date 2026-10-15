# D1 迁移索引命名一致性

PostgreSQL 16 独立临时库完整升级到 20261015_59 后，`alembic check` 发现 D1 的 ORM 自动索引名 `ix_study_plan_proposals_user_id` 与迁移 55 已创建的 `ix_study_plan_proposals_user` 不一致。

已在模型声明既有索引名并移除自动命名，保持索引列、用户数据与历史迁移不变。复验 `alembic check` 返回 No new upgrade operations detected。

此修复由文档要求的迁移验收发现；未连接或修改生产数据库。
