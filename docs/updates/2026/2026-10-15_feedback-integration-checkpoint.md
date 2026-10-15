# 学习反馈接入与归属验收

## 接入

- 注册独立章节小测与每日反馈路由；修正小测重复 `/api/quiz` 前缀。使用实际应用 OpenAPI 与 HTTP 最小学习环检查，避免仅测孤立 router。
- 登记 ChapterQuizAttempt、DayCompletionAck，并要求评估/小测/每日确认新记录显式提供用户归属。
- 补全评估与小测 JSON 的导出脱敏策略；临时 lease_token 永不导出。跨用户章节引用按原 U3 规则阻断。
- 晚间提醒在主动教练筛选之前独立运行，每 300 秒一次。
- 全局壳挂载每日完成反馈；离线任务只在成功收到服务器 completed 回执后触发 claim 检查，缓存刷新含 day-progress。
- 今天页增加经过关键查询状态验证的 tasksAllDone / reviewsDone，不把请求失败当作全部完成。

## 验证记录

- 首轮账号归属/导出/删除/小测/每日反馈：37 passed，1 个旧测试因新增 NOT NULL/owner guard 在插入前拒绝而失败。已将其更新为验证新记录立即拒绝，旧孤儿迁移仍由 A02 迁移测试覆盖。
- 修正后归属专项：9 passed，包含新表隔离与跨用户章节引用。
- 离线同步与今天页失败态：18 passed；新增两个服务器回执边界测试后 SyncEngine 6 passed。
- F10/UI 与独立提醒服务的更详细验证见对应模块 checkpoint；最终全量结果在汇总记录。

## 隔离 PostgreSQL 16

完整空库升级到 20261015_59；D1 索引命名问题修复后 `alembic check` 无差异。历史基线 seed → pg_dump → pg_restore → 最新迁移 → 验收 → schema check 全通过；独立 PostgreSQL 发布门禁 10 passed。

使用仅绑定本机的临时容器与测试凭据，不连接生产库；这不替代正式部署前的生产备份恢复副本演练。
