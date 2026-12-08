# F1–F11 / A02 / D5 英文反馈验收 checkpoint

本次只更新英文映射、翻译测试和本记录，不修改业务组件或既定交互。

- 合并评估、评估历史、主动章节小测、逐题复习、专注完成、今日/昨日进展、完成弹窗、复习提醒及多来源掌握反馈的英文文案。
- 新增 109 项映射，调整 1 项已有反馈译文。保留全部插值参数，不翻译用户输入的资料标题。
- “记录本次练习”准确映射为 “Record this practice”。
- “勉强”纳入记住数量，并单列 with effort；评分与章节掌握估计继续区分。
- 无充分依据时，英文保持“需要更多练习和复习验证”，不把单次测验分数翻译成章节掌握度。
- 补全“复习类型 / 复习时间范围”的英文可访问标签。

## 验证

- npm run i18n:audit：通过，2584 条用户界面文本、85 条后端 API 错误字面量。
- npx tsc --noEmit --pretty false：通过。
- Vitest 定向 8 文件 / 24 测试通过（maxWorkers=1）：
  - 全局语言与插值参数保留、F4 数量语义、练习记录按钮、A02 对照范围与 D5 待验证语义；
  - EvaluationHistory、ChapterQuizDialog、reviewFeedback、PracticeFeedback、FocusCompletionDialog、MasteryDelta。
- 字典所有模板的参数集合一致，无缺失或新增占位符。

这是静态翻译覆盖与组件测试结果；不等同于第 7 步完整浏览器走查或第 8 步真实模型质量验证。未调用付费模型、未部署、未推送。
