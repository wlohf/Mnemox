# P03 隔离积压测量、只读观测与恢复边界

依据产品闭环审查P03和上线清单§6.6：先测量；未观察到本次规模的容量故障时不盲加配额、队列或新基础设施。

## 测量

复用 `backend/scripts/measure_p02_p03.py` 的假慢任务。asyncio事件闸门先阻塞正在执行的任务，再释放；无SQL生产连接、无网络或真实模型。只测runner及轻量闭包，内存不代表带完整聊天/资料payload的真实峰值。

原始基线见 `2026-10-15_p02-p03-capacity-results.json`；观测加入后的完整snapshot见 `2026-10-15_p03-observability-results.json`。

| 提交任务 | key模式 | 最大运行数 | 闸门关闭时pending | 释放后完成数 | 最后pending | 基线Python峰值 |
|---|---|---:|---:|---:|---:|---:|
| 100 | 不同key | 4 | 100 | 100 | 0 | 约0.18MiB |
| 1000 | 不同key | 4 | 1000 | 1000 | 0 | 约1.81MiB |
| 1000 | 相同key | 1 | 1000 | 1000 | 0 | 约1.48MiB |

新版snapshot直接显示1000不同key的queued=996/running=4；同key为queued=999/running=1。等待时间是monotonic时间，本轮观测中不同key最老排队约0.208s、同key约0.032s；含脚本分配/事件循环调度成本，不能当真实模型吞吐指标。

关闭模拟：20个任务，4个已经运行、16个仍排队；drain(timeout=0)取消全部20个，新runner待处理数0。**这验证的是进程内任务不持久化，不是自动恢复通过。**

## 本次小范围修改

`BackgroundTaskRunner.snapshot()` 提供只读进程内观测：
- submitted / started / completed / failed / cancelled；
- pending / queued / running / peak_pending；
- 最老排队时间、已开始任务的累计/最大/平均等待时间；
- skipped=0（当前没有丢弃/合并策略）、durable=false。

未新增HTTP端点、配额、拒绝策略、丢弃策略或消息中间件。现有同key顺序与全局执行并发不变。计数随进程/事件循环重建重置，不能充当审计回执。实现时发现“任务首次执行前立即取消”不会进入协程finally，原key引用会残留；清理改为任务done callback，专项测试证实该路径可清理且后续同key任务正常执行。

## 明确保留的边界

- **队列未变为有界**：1000个任务会全部入队；本次轻量样本没有OOM或容量拒绝，不能据此承诺任意积压安全。
- **聊天后处理仍为best-effort**：chat.py的摘要、压缩、错题候选、事件追踪各阶段独立try/rollback，但没有逐阶段持久完成回执；取消或重启不会由runner逐项恢复。原始核心消息另行持久化，不应把后处理边界描述成“所有对话/记忆必丢”。
- **资料恢复不是runner保证**：material_service说明pending资料投影可重建，knowledge_projection_service/worker使用SQL pending/failed及lease状态；这与聊天内存队列是不同机制。本轮未启动真实应用lifespan或执行完整进程重启后的资料外部索引恢复，不把源码核对标成端到端恢复验收。
- **不能宣称重试绝无重复候选**：本轮验证runner执行/取消计数，不新增聊天阶段重试，也未把真实候选生成流程的幂等性当作测量结论。
- **预算边界保留**：get_agent_kernel_daily_budget只聚合agent=kernel、scenario=agent_kernel_v1的终态AgentJob；摘要中的compute_budget是上下文窗口预算。本轮未发现证据证明这些入口共用统一用户货币预算，因此不把Agent限额宣传为Coach/摘要的统一成本上限。本轮无付费调用。

依主清单，当前未实测出1000轻量任务的容量故障，队列总界、可恢复聊天阶段、统一成本预算继续记为后续边界；不标成P03全部可靠性目标已解决。

## 验证

`test_background_runner.py + test_p03_runner_observability.py`：6 passed。
覆盖相同key顺序、全局运行上限、排队和等待可见、异常与取消区分、立即取消清理、重建runner不虚报恢复。

测量和6项测试完成后，服务器出现fork/pthread资源耗尽；按root通知停止新增容量/全量测试。最后的只读源码检索遇到fork失败及线程创建失败，未归因于runner测量或产品性能；既有已完成结果不受其覆盖。未部署、未推送、未操作线上数据。
