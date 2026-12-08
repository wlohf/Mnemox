# F7/F10/F11 每日反馈后端 checkpoint — 2026-10-15

依据：learning-feedback F7/F10/F11、prelaunch design gaps D3/§7.4/§7.6/§7.7，以及 learning-closure technical-design 的统一完成服务约定。

三项以同一后端模块提交：共享 day-progress、统一完成事实、独立展示认领及迁移59；不拆出引用缺失的路由或迁移。

## F7 日进展

- GET /api/learning/day-progress?day=today|yesterday 仅查询，使用用户当地自然日和UTC半开范围，包含DST边界。
- 专注使用已有真实专注证据口径；复习复用A03 review_activity；评估/小测读取已保存结果，按用户归属。
- 任务完成数读取当前任务事实，不按事件次数累加；返回真实目标进度、画像同口径streak、到期/明日复习及明日任务。
- 没有可信多源掌握度投影时 mastery_changes=[]，不从一次评分/时长生成百分比。
- 撤销的教练作答事件不作为当天学习活动。

## F10 每当地日跨设备最多一次

- complete_task 在短事务用户锁内检查当天最后任务，记录唯一 day.tasks_all_completed。
- 业务事件与 day_completion_acks 独立；POST /day-completion/claim 用(user_id,local_day)唯一键原子认领。
- INSERT 本身验证非空当日任务全完成且存在真实业务事件；客户端日期必须仍等于当前当地日。
- 刷新GET不写、不认领；第二设备、同日撤销再完成、旧日期重试均不重复。
- 两任务并发最后完成先串行化，不会相互漏看而丢失完成事件。

## F11 独立晚间复习提醒

- review_reminder_enabled 默认true，review_reminder_time默认20:00；不依赖主动教练。
- 独立扫描活跃用户（含尚无偏好记录），遵守用户时区、[提醒时刻,+60分钟)、quiet hours、统一到期数和当日复习条件。
- normal级别review铃铛通知，用户locale中英文，user+review_reminder:local_day数据库去重。
- “晚点提醒”持久化覆盖时刻：已过提醒时间推迟2小时；跨当地日或落入quiet hours则明确当天不再提醒。
- migration20261015_59继承58，新增认领表与偏好字段；用户归属FK CASCADE。

## 验证

- tests/test_daily_feedback.py + test_daily_feedback_migration.py + test_lp1_task_completion.py：17 passed，隔离SQLite/固定时间。
- 覆盖：GET无DML、跨日与DST、两设备并发claim仅一个成功、两个最后任务并发、业务事件/认领分离、撤销再完成、跨用户、提醒独立默认启用、quiet/关闭/窗口边界/复习阈值、英文文案、持久snooze覆盖与跨日抑制。
- 迁移59单独upgrade/downgrade、既有偏好默认回填、认领唯一约束通过。
- 补充跨午夜旧弹窗：snooze请求携带弹窗day；服务端日期已变化则明确不安排且不写偏好，防止昨日提醒被写到新日。新增测试后daily_feedback独立13项通过（关联合计18项）。
- 仅现有goals路由Pydantic .dict弃用警告，无测试失败。

## 剩余接线

- root已在工作树集成main路由、models注册、U3归属、worker独立300秒循环；另行integration提交。
- 前端认领/三态卡片/设置/已授权桌面接收在下一关联UI提交。
- 无部署、无push、无生产数据写入、无付费模型调用。
