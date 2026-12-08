# F1–F11 / A08 移动浏览器验收

## Why

把 learning-feedback-design §4 的“结果 / 变化 / 下一步”、中英界面、390px 与 AI 失败可恢复要求变成可重复执行的浏览器验收。复用现有 Playwright 与 Vite/i18n 构建流程，不使用生产账号、数据或付费模型。

## What

- 新增 frontend/scripts/selftest-feedback.mjs 和 test-only feedback-harness.tsx。
- 将实际组件通过项目 Vite 配置构建到 output/feedback-browser/run-*/build，只监听自动分配的 127.0.0.1 端口。
- 每个用例创建独立 Chromium context / IndexedDB；全部 API 由内存 HTTP mock 拦截。拒绝任何外部来源，未声明 API 请求即失败。无后端服务、真实账号或模型调用。
- 单浏览器、顺序用例；GOMAXPROCS/RAYON_NUM_THREADS 默认 1，浏览器 renderer-process-limit=2。自动关闭自建 browser/server 并删除临时入口。
- 用例失败保留 HTML、截图、API 请求/答案/attempt ID 和诊断 JSON，成功也保存截图。英文检查可见中文，不依赖 HTML lang，避免漏检；检查文档和对话框是否超出 390px。

## Coverage

| 范围 | 浏览器验证 |
| --- | --- |
| F1/F2 | 复用 studyTaskRoute，真实 StudyBar 开始→计时→EvalDialog；503 保留原答/attempt，72 保持进行中→修订→85 完成 |
| F3/A08 | 生成503可重试、三题逐题作答、刷新恢复草稿、判分503保留原答、成功逐题结论、显式批量加入错题；不调用正式复习接口 |
| F4 | 错题质量3（勉强）失败后重试、显示真实下次日期、结束页将其计入记住；attempt ID 不变 |
| F5 | 实际 Pomodoro store + PomodoroTicker，虚拟时钟推进1分钟自然结束；标题、总结三部分、关联任务；专注本身不完成学习任务 |
| F6 | 无足够掌握信息时，评估/小测/教练不显示编造百分比 |
| F7/F10 | 今日进展三部分；completion claim=true显示、下一次false不重复；有到期主按钮、无到期显示明日复习 |
| F8/F9 | 部分正确先于记录、撤销成功、同页中英切换；所有重点页面英文检查与390px布局检查 |
| F11 | “晚点提醒”503保留弹窗重试，成功后关闭；后台候选扫描由后端专项验证 |

这里是实际组件构建后的隔离浏览器交互验收。跨设备原子认领、数据库幂等、真实复习排期、后台提醒扫描和章节投影真实性由后端测试覆盖；整站 Today/Material 导航外壳与资料正文定位不是该组件 harness 的验证结论。

## Findings and changes

- 教练流结束漏失效独立 ['day-progress'] key，已补到 useChatController.finish；CoachPage 和 QuickChat 共用此回调。
- F8 标签补上 data-feedback=result/change/next，不改变展示或写入规则。
- 英文真实浏览器发现 ReviewPage 结束页仍显示“未掌握 → 部分掌握”，原因是模板字符串直接拼中文 mastery label。经 root 协调授权，只对这两端 label 增加 tr()。
- 小测刷新后跳到第一道未填题（第3题）属于当前恢复行为；验收退回第2题验证保留答案，不为迁就脚本改产品。

## Runs

1. output/feedback-browser/run-mTVluN：12场景，11通过；英文review已有正确“got 1 of 1”文案，但旧测试只接受remember/correct，修正合法文案断言。
2. output/feedback-browser/run-07Ssp2：14场景，11通过；双语quiz刷新定位断言需按恢复契约修正；英文review暴露实际漏翻。其余场景通过，截图和 results.json 保留。
3. output/feedback-browser/run-qe6mUp：按 root 的资源调度只复验 en-US:quiz、en-US:review，2/2通过。确认刷新后回到第2题仍保留答案、真实英文漏翻修复。其余11个场景沿用上一轮通过证据，中文quiz基本流程沿用run-mTVluN通过证据；没有把这些分轮结果宣称成最后一次完整14/14运行。\n4. 服务环境Sidecar TasksMax=128，原全量并行测试期间触发线程限制。恢复后浏览器仅单独执行，8秒完成，退出已关闭所有本脚本自建资源；未修改系统或Sidecar配额。

## Commands

完整14场景：
node frontend/scripts/selftest-feedback.mjs

按失败点复验：
MNEMOX_FEEDBACK_CASES=en-US:quiz,en-US:review GOMAXPROCS=1 RAYON_NUM_THREADS=1 UV_THREADPOOL_SIZE=1 node frontend/scripts/selftest-feedback.mjs

支持 MNEMOX_FEEDBACK_CHROME_PATH 指定本机 Chromium；禁止现有应用 base URL。截图/诊断仅保存在本地 output 目录；未部署、未 push。
