# F8 教练答题反馈与可撤销记录

## Why

落实 2026-10-13 learning-feedback-design F8/F9/F6、2026-10-14 prelaunch design gaps §7.5、learning-closure technical design §10。用户实际回答教练练习后，先看到正确/部分正确/不正确结论；结果自动记入学习记录并可撤销。普通聊天、用户提问、AI 自己的回答不得计作掌握。

## What

- 新增 coach_answer_feedback 服务及 learner-model 下的读取/撤销路由，复用 ChatTurn / LearningEvent / LearnerEvidence，不新增数据表或迁移。
- 工具绑定已持久化当前回合、当前用户原话、前一条明确练习提示及题目原文；不同调用 ID、重新点评、题目缩写和相同答案范围均不增加独立记录。PostgreSQL 锁回合；SQLite 在读取前获取写锁；事件唯一键兜底。
- 逐字核对当前用户的回答，核对章节所有权、概念所有权及章节关联。标准答案引用必须来自该章节原文、confidence=high，才写可靠度 0.5 的 answer 记录。未映射概念、来源不足或低信心仅记录本次练习事件。不会创建目标、任务或错题；错误提示保留既有 add_wrong_question 待确认草案流程。
- 工具参数增补可选 reference_answer/reference_quote/confidence，补足既定“可核对来源”要求。缺失时保守降级为事件，不凭模型高分更新章节。
- DELETE evidence/{id} 仅匹配本人的 coach_chat 事件及证据；event-only 可用 DELETE practice-events/{id} 撤销。删除对应证据、保留 revoked 墓碑、重新计算概念状态并读取统一章节结果；重复撤销/记录重试不恢复。撤销审计仅存记录 ID。
- 反馈组件与已有记忆标签一致，先给判定，再显示记录和撤销。无真实同模型前后值时不显示百分比。撤销失败保留重试，成功刷新 learner / learning / coach practice-feedback。
- 所有新增组件文字提供中英文，避免给学习者显示“证据/投影/归因/outbox”。

## Validation

- backend/venv/bin/python -m unittest tests.test_f8_coach_answer_feedback -q：12 项通过。独立临时 SQLite，真实概念及 D5 章节服务；工具经假模型 runtime 执行，无真实模型或网络调用。
- 覆盖真实回答、并发及改写重试去重、普通聊天/提问拒绝、AI 内容和伪造问题拒绝、跨用户章节/撤销/读取隔离、未知概念/低信心/缺来源降级、错误不写错题本、撤销重算/持久化/幂等、异步重放不恢复、已注册工具经 runtime 直接执行且不出草案。
- npm test -- src/features/coach/PracticeFeedback.test.tsx --maxWorkers=1：5 项通过。覆盖结论顺序、双语、不造百分比、两种撤销路径、刷新、失败重试。
- 对 PracticeFeedback.tsx、PracticeFeedback.test.tsx、Turns.tsx 专项 ESLint 通过。

## Integration

- sessions_focus 已在 3da28a4 接入 CoachPage / QuickChat 查询、按 turn_id 挂载、流完成刷新。
- root 提供 tool_registry 工具声明、chat runtime 分派、main 路由注册，已复验并纳入本模块提交。共享 prompt 构建函数统一追加 F8 指令，覆盖默认/自定义及 send-sync；无可用记录工具时不得宣称已记录。\n- 按 P01 集成要求，chat_send 入口冻结 user_id，学习会话 SSE 使用校验后的 body ID，避免上下文压缩 rollback 后访问已过期 ORM。history 使用既有 CoachHistoryMessage 值快照。
- 章节掌握度使用 evaluation_mastery 的 get_chapter_mastery，未标定章节显示阈值时保持 null，不擅自设阈值。
- 不部署、不 push、不触碰生产数据或使用真实付费模型。

## Copy inventory

组件内显式中英分支已实现：
练习反馈 / Practice feedback；正确 / Correct；部分正确 / Partly correct；不正确 / Not quite；
已记录一次练习 / Practice recorded；本章估计掌握度 / Estimated chapter mastery；
掌握情况待更多练习验证 / More practice will help check your mastery；
已撤销这次练习记录 / Practice record undone；正在撤销… / Undoing…；
暂时无法撤销这次记录，请重试。 / Could not undo this record. Please try again.
工具 registry 标签“记录本次练习” / Record this practice 由 root 加入共享 en-US.json。
