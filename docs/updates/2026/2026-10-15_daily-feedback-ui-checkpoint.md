# F2/F7/F10/F11 每日反馈UI checkpoint — 2026-10-15

与后端bff1907配套；F2独立计划/Markdown入口已在bc8748b提交。TodayPage和根级完成监听承载共同闭环，因此相关UI在同一模块提交。

## 已实现

- F2：Today任务勾选先打开共享EvalDialog；明确skip才完成。保留服务端任务版本，评估结果不再次用旧版本提交。
- F7：今天有动作时显示今天进展，否则仅在today成功为空后查询昨天成果；失败显示独立重试，不把失败当0。只显示真实存在的专注/复习/评估/小测标签，无可验证掌握度变化则不显示。
- F10：根级监听只响应成功完成事件；先读取真实day-progress，再调用服务端claim，claimed才展示。mount/刷新不认领；飞行中第二个完成事件会合并重查；迟到响应/账户变化不串用户。
- 完成对话框提供result/change/next三部分，真实目标进度、streak、到期复习主按钮、服务器晚点提醒、明日复习/预习和教练总结入口。动画450ms且支持减少动态效果，无彩带音效。
- Today卡片区分任务未完成、任务完成还有复习、全部完成；依赖critical数据ready及真实进展，不在读取失败时宣布全部完成。
- F11：教练设置有独立默认开启的晚间复习开关/时间；铃铛review类型标签。应用可接收且已有系统许可时交付桌面/浏览器通知，不调用requestPermission，不依赖proactive_enabled；当前quiet hours再次检查。
- 桌面交付按用户+持久化通知ID缓存防reload重复；这仅是设备交付缓存，F10展示权仍完全依赖服务端原子claim。没有Web Push不承诺关闭浏览器后的系统通知。

## 验证

- 前端五个定点文件22 passed（maxWorkers=1）：
  - taskEvaluation / planTaskSource：评估类型、server version、日任务来源。
  - DayCompletionFeedback：mount不claim、其他设备已claim不展示、响应丢失不随rerender重试、快速完成不丢事件、账户切换不显示迟到结果。
  - dailyFeedbackViews：真实Dialog三要素/目标进度/复习按钮、snooze失败保留对话框、明日提醒、昨天回退/读取错误。
  - ReviewReminderDelivery：已授权交付、独立于主动教练、quiet/禁用/旧通知/无许可、不重复、桌面bridge。
- npx tsc --noEmit --pretty false 与git diff --check通过。
- 无付费模型调用，无部署或push。

## 集成与验收边界

- root维护AppShell、main/models、worker、SyncEngine/goalApi、queryClient失效等共同接线，另行integration提交。
- 英文新增映射已交统一字典维护者；本模块所有动态句用trf，静态UI沿用项目翻译机制。
- 此处记录的是隔离服务/DOM/类型验证；完整浏览器最小工作流和真实模型验收属于后续统一验收，不宣称已运行。
