# P01 同步聊天入口收尾

Why：同步聊天在累计摘要准备后还可能保留读事务或未提交的新摘要，再等待reply模型会占用连接；若一律rollback又会丢掉已生成摘要。摘要内部rollback也会使ORM User过期，后续读current_user.id会引发异步隐式I/O。

What：
- chat_send_sync在入口冻结user_id整数并沿调用链使用。
- prepare_context_window成功压缩后commit使摘要durable；无新摘要时rollback释放只读事务。
- reply provider.chat之前无活动事务；失败重试也只使用已经冻结的提示词/消息。
- 保留原有归属检查、历史源、摘要版本竞争规则和回复错误语义。

文件：
- backend/app/routers/chat.py（root编写的同步入口修复，由本模块验证并提交）
- backend/tests/test_p01_coach_compaction.py（新增3个真实路由case）

验证：
DATABASE_URL=临时SQLite，SECRET_KEY=测试值，mock外部模型；真实AsyncSession、真实ORM User、真实持久消息/prepare_context_window/finalize、单连接pool。
- 无摘要：reply等待无事务，真实User过期仍无需重新读。
- 有成功摘要：digest与reply等待均不占DB事务，独立session能使用唯一连接，reply开始前摘要已提交可见。
- 摘要成功但reply失败：返回500后模拟请求rollback，摘要仍存在，游标不丢。
- 现有慢模型并发/竞争摘要/删除owner回归保持通过。
- 命令：backend/venv/bin/python -m pytest tests/test_p01_coach_compaction.py tests/test_coach_history_s3.py tests/test_coach_cross_conversation_s5.py -q --disable-warnings --maxfail=1
- 结果：21 passed（5 warnings）。

确切剩余：本P01同步入口无剩余代码项；root最终集成回归。未调用真实模型、未部署/推送/操作生产数据。
