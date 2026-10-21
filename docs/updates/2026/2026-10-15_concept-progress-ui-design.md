# 掌握度变化的前端设计：点亮知识点（2026-10-15）

> 修订学习反馈方案（`2026-10-13_learning-feedback-design.md`）里的 F6：「掌握度和进度的变化要看得见」。
> 依据两条已经定下的规则：
> - **D5**：章节掌握度要由多种真实学习证据综合推断，不能编百分比。
> - **用户 10-15**：变化一定要看得见，可以多用动画来表现。
>
> 动画原型：`assets/2026-10-15-concept-progress/prototype.html`。可以直接用浏览器打开，点「重播」看。下面的 GIF 都是从原型录下来的。

## 0. 结论

**现状。** 章节掌握度的读取函数 `chapter_mastery_service.get_chapter_masteries` 不论什么情况都返回 `estimate: null`。原因是章节掌握度怎么算（标定）还没做，按 D5 只能不显示。结果是：
- 小测、讲解、教练练习之后，「本章掌握度 X% → Y%」从来不会出现，只剩一句「掌握情况待更多练习验证」；
- 资料页的每一章永远显示「待验证」。

用户最在意的「变化看得见」，在这一块完全落空。

**改法。** 不显示章节百分比，改成显示两样**事实**，并让它们动起来：
1. **点亮了哪些知识点**：每个知识点是一个圆点，练得越多颜色越深，该复习的外面加一圈琥珀色。
2. **用过哪几种练习方式**：讲解、小测、复习、应用。

两样都直接来自学习记录，不需要标定，不违反 D5。以后标定做完了，可以在旁边加上百分比，组件不用重写（§2.4）。

**动画分三档：**
- **完成一个学习动作时**：中等。点亮的点弹出来，数字往上跳。
- **今天的任务全部完成时**：最强。点亮的知识点像星星一样逐个出现、连成星座。
- **平时浏览时**：最弱。只有「上次来过之后新点亮的」点轻轻发光两下。

## 1. 三个场景（原型录屏）

**A. 章节小测出结果**（讲解评估、复习结束、教练里答题，用的是同一个组件）

![小测结果](assets/2026-10-15-concept-progress/quiz-result.gif)

**B. 今天的任务全部完成**（F10 弹窗的最上面）

![今天全部完成](assets/2026-10-15-concept-progress/day-complete.gif)

**C. 资料的章节列表**（平时浏览：上次来过之后新点亮的点会发光）

![章节列表](assets/2026-10-15-concept-progress/chapter-list.gif)

## 2. 视觉语言

### 2.1 知识点圆点 `ConceptDot`

圆点的颜色只看一件事实：这个知识点**被几种练习方式练过**。

| 状态 | 条件 | 样式 |
| --- | --- | --- |
| 没练过 | 这个知识点还没有任何直接的学习证据 | 空心，描边 `--mx-border-strong` |
| 练过 1 种方式 | 讲解、小测、复习、应用里用过 1 种 | 填充 `--mx-m3` |
| 练过 2 种方式 | 用过 2 种 | 填充 `--mx-m4` |
| 练过 3 种或以上 | 用过 3 种及以上 | 填充 `--mx-m5` |
| **要再看看**（和上面四种叠加显示） | 该复习了（`next_review_at` 已到），或者最近一次直接证据的分数低于 0.5（答错或只对一部分） | 外面一圈琥珀色 `--mx-evidence`；悬停提示写明原因：「该复习了」或「上次没答好」 |

- 颜色都用现有的掌握度色阶 `--mx-m*`，深色主题会自动适配。**不用红色**：答错用琥珀色加文字说明，不让人有挫败感。
- 尺寸：
  - 对话框里直径 18px，间距 14px；
  - 列表里直径 10px，间距 5px。
- 每章最多 15 个知识点（`MAX_CONCEPTS_PER_CHAPTER`）。390 宽的对话框里排两行，**提前留好两行的高度**，动画过程中版面不跳动。
- 悬停或长按圆点，显示知识点名称、练过的方式、最近一次的时间。点击打开概念详情（`ConceptDetail`）。

### 2.2 四种练习方式 `PracticeWays`

小胶囊标签，依次是「讲解 · 小测 · 复习 · 应用」（英文：Explain · Quiz · Review · Apply），对应接口 `source_counts` 的 `explanation / quiz / review / application`。
- 用过：实线边框，`--mx-ink-soft` 底色，前面加 ✓。
- 没用过：虚线边框，灰字。

设计意图：直观地告诉用户「换一种方式练，才更可靠」，和 D5「要多种来源」的规则是一致的。

### 2.3 文案

- **标题行**：「已练过 5 / 8 个知识点」。数字用等宽数字（tabular-nums）。
- **总结行**（动画结束后出现）：
  - 有新点亮的：「这次新练到 数乘、向量加法」。最多列 3 个名字，再多就写「等 N 个」。
  - 只是又练了一遍：「这 3 个知识点又练了一遍」。
  - 有要再看看的，后面追加：「· 1 个要再看看：点积」。
- **永远不出现** `%`、「掌握度 X」、「估计」这类字样，除非 §2.4 的条件满足。

### 2.4 以后标定完成时

如果接口的 `estimate` 不再是 `null`（并且 `reason` 为空），在标题行右边追加一个「估计掌握 62%」。圆点、方式标签和动画都不变。**这次不实现。**

## 3. 组件和放置位置

### 3.1 新组件（放在 `frontend/src/ui/`）

| 组件 | 作用 |
| --- | --- |
| `ConceptDots` | 一排圆点。参数：`before?`、`after`、`size: 'dialog' \| 'mini'`、`playKey`、`glowIds?` |
| `PracticeWays` | 四个方式标签。参数：`before?`、`after` |
| `CountTicker` | 数字滚动，比如 3 → 5 |
| `ConceptProgress` | 把上面三个组合成「变化区」：标题行、圆点、方式标签、总结行 |
| `features/today/DayConstellation` | 今天全部完成时的星座 |

- 不引入任何新的依赖。仓库里没有动画库，用 CSS keyframes 加 SVG 就够了。
- `MasteryDelta` 只保留在**概念级**的地方（`ConceptDetail`）。章节级的地方一律换成 `ConceptProgress`。

### 3.2 每个界面放什么

| 界面 | 放什么 | 动画档位 |
| --- | --- | --- |
| 评估结果 `EvalDialog`（讲给我听之后） | `ConceptProgress`。「讲解」标签亮起；评估里判为讲到了的知识点被点亮 | 中 |
| 章节小测结果 `ChapterQuizDialog` | `ConceptProgress`。「小测」亮起；答错的题对应的知识点出现琥珀圈 | 中（场景 A） |
| 复习结束页 `ReviewPage`（复习的是章节时） | `ConceptProgress`。「复习」亮起 | 中 |
| 错题、记忆卡的复习结束页 | 不和章节挂钩。只在题目关联了知识点时，显示这些知识点的小圆点 | 弱 |
| 教练对话里的练习记录 `PracticeFeedback` | 迷你版：一个点弹出，加上「已记录一次练习」。点「撤销」时反向播放：颜色褪掉、数字倒数 | 中（迷你） |
| 今天的任务全部完成 `DayCompleteDialog` | 最上面放 `DayConstellation`，加上「今天点亮了 N 个知识点」；连续学习天数作为一个小标签弹出 | **强**（场景 B） |
| 今天页的进展卡 `DayProgressCard` | 一个小标签「今天点亮 N 个知识点」，后面跟最多 12 个迷你圆点 | 弱 |
| 资料页的章节列表、`/mastery`、今天页的学习任务卡（开始之前） | 迷你圆点，静态。上次来过之后新点亮的点发光两下，旁边加「新点亮 N」标签 | 弱（场景 C） |
| 专注结束 `FocusCompletionDialog` | **不显示圆点**。专注时长和阅读时长都不算学习证据（D5），不点亮任何知识点 | — |

## 4. 动画规格

### 4.1 「变化区」时间线（场景 A；时间从结果出现开始算）

| 时间 | 发生什么 | 写法 |
| --- | --- | --- |
| 0 | 结果行、按钮、所有**没变化**的圆点直接显示 | — |
| 250ms 起，每个点错开 70ms | **新点亮的点**：从 0.4 倍弹到 1.18 倍再回到 1（320ms，弹性曲线 `--ease-spring`），同时一圈波纹向外扩散并淡出（500ms） | `transform: scale` 加一个伪元素的 `scale` 和 `opacity` |
| 同上 | **练的方式变多的点**：新颜色从下往上涨满（360ms，`--ease-out`） | `clip-path: inset(100% 0 0 0)` → `inset(0)` |
| 460ms | 对应的方式标签：底色从左往右铺开（300ms），然后出现 ✓ | `transform: scaleX` |
| 650ms | 数字滚动 3 → 5（450ms），滚动时数字变成 `--mx-ink` 色 | `requestAnimationFrame`，只改文字 |
| 700ms | **要再看看的点**：琥珀圈从顶部顺时针画出来（420ms） | SVG `stroke-dashoffset` |
| 1150ms | 总结行淡入，同时上移 6px（240ms） | `opacity`、`transform` |

- 错开的总时长**不超过 900ms**。点太多时，把每个点的间隔压缩到总时长以内。
- **按钮从第 0ms 就可以点**，动画不能挡住任何操作。
- 只动 `transform`、`opacity`、`clip-path`、`stroke-dashoffset`，不动会引起重新布局的属性。

### 4.2 今天全部完成的星座（场景 B）

1. 布局：每个章节一簇。簇内的点按固定的种子算出位置（同样的数据，每次位置一样），各簇在宽度方向上平均分布。
2. 200ms 起，星星逐个出现：每颗间隔 110ms，总共不超过 1.6s。每颗星弹出时带一层光晕，光晕放大后淡出。
3. 1000ms 起：同一章节内的星星之间画出连线（每条 400ms），章节名和数量在簇下方淡入。
4. 1250ms：「今天点亮了 0 → 7 个知识点」数字滚动（500ms）。
5. 1550ms：**只播一次**。8 片琥珀色的小叶子从数字处呈扇形向上飘散、淡出（900ms）。叶子呼应 logo 里的琥珀叶。不用满屏彩带，保持安静、克制的调性。
6. 1850ms：「连续学习 N 天」小标签弹出（300ms）。

**今天没有点亮任何知识点**时（比如只做了复习错题），不显示星座，换成现在的进展标签，避免出现一片空白的星空。

### 4.3 平时浏览时的发光（场景 C）

- 在本地记下每一章最后一次看到时的状态：`localStorage['maieutor:concept-seen:{用户ID}:{章节ID}']` = `{知识点ID: 用过的方式数}`。
- 再次看到这一章时，比上次多点亮或方式变多的点：发光脉冲两次（1.4s），旁边加「新点亮 N」标签。动画结束后，更新记录。
- 第一次看到某一章（没有记录）时不发光，以免第一次打开页面就满屏发光。

### 4.4 通用规则

- **每个结果只播放一次**：用 `playKey`（评估、小测、练习的 attempt ID）作标识。重新渲染、切换标签页、刷新页面都不重播；刷新后直接显示最终状态。
- 组件进入视口时才开始播放（`IntersectionObserver`）。
- **减少动态效果**（`prefers-reduced-motion`）：直接显示最终状态，数字不滚动，发光改成静态描边。`base.css` 已经把动画时长压到 1ms，组件这边还要确保数字直接显示终值。
- **读屏**：整个变化区只播报一次 `aria-live="polite"` 的总结句，例如「已练过 5 / 8 个知识点，这次新练到数乘、向量加法，1 个要再看看：点积」。圆点本身标 `aria-hidden`。
- 没有声音。

## 5. 各种状态

| 状态（接口里的 `reason`） | 显示什么 |
| --- | --- |
| `no_concepts`：这一章还没拆出知识点（没有配 AI，或者用目录直接识别出的章节） | 不显示圆点，只显示方式标签，加一句「这一章还没拆出知识点」，后面是按钮「拆出知识点」，调用 `POST /api/concepts/materials/{id}/extract`。没有配置 AI 时，按钮换成「连接 AI 后可以拆出知识点」 |
| `evidence_insufficient`，并且一个点都没练过 | 全是空心点，加一句「还没练过这一章的知识点」，下一步给「讲给我听」和「出 3 道题」两个按钮 |
| `projection_pending`：学习证据还在后台汇总 | 圆点显示骨架闪烁，文字「正在更新…」，2 秒后重新请求一次。还是没好，就先显示已有的状态，不一直转圈 |
| 读取失败或离线 | 隐藏整个变化区，**只保留结果行和下一步**，反馈的主体不能因为它而缺失 |
| 撤销（教练里的练习记录） | 按 §3.2 反向播放，然后显示「已撤销这次练习记录」 |

## 6. 中英文对照

| 中文 | English |
| --- | --- |
| 已练过 {n} / {total} 个知识点 | {n} of {total} concepts practised |
| 这次新练到 {names} | New this time: {names} |
| 等 {n} 个 | and {n} more |
| 这 {n} 个知识点又练了一遍 | Practised {n} concepts again |
| {n} 个要再看看：{names} | {n} to revisit: {names} |
| 讲解 · 小测 · 复习 · 应用 | Explain · Quiz · Review · Apply |
| 今天点亮了 {n} 个知识点 | {n} concepts lit up today |
| 新点亮 {n} | {n} new |
| 这一章还没拆出知识点 | No concepts found in this chapter yet |
| 拆出知识点 | Find concepts |
| 还没练过这一章的知识点 | Nothing practised in this chapter yet |
| 该复习了 / 上次没答好 | Due for review / Missed last time |
| 正在更新… | Updating… |

## 7. 接口要补的数据（后端小改动，实施时一起做）

现有接口只返回汇总数字，画圆点需要每个知识点的状态，以及动作前后的两份快照。**不加新表**，读取逻辑仍然是只读的投影。

1. **`get_chapter_masteries` 的返回里加上 `concepts` 列表**，按章节里的顺序排，最多 15 个：

   ```json
   "concepts": [
     {"id": 12, "name": "数乘", "ways": ["quiz", "explanation"],
      "attention": "due" | "missed" | null, "last_evidence_at": "2026-10-15T08:00:00Z"}
   ]
   ```

   - `ways`：这个知识点有直接证据的来源分组，分组方式和 `_SOURCE_GROUPS` 一致。
   - `attention`：
     - `UserConceptState.next_review_at` 已经到了，填 `due`；
     - 不是 `due`，但最近一条直接证据的 `score < 0.5`，填 `missed`；
     - 两样都不是，填 `null`。
   - 已有的字段 `estimate` 仍然是 `null`，汇总数字保持不变。
2. **各个学习动作的返回里，加上同一章节的 `progress_before` 和 `progress_after`**，两者都是上面那个投影对象：
   - 评估：`POST /api/learning/evaluate-output`。`learning.py:1103` 已经在算 `before` 和 `after`，直接返回即可。
   - 章节小测提交、章节复习完成、教练练习记录及其撤销：同样处理。
   - **规则**：`progress_before` 必须在写入学习证据之前读取。不能在调用模型期间占着数据库事务（P01）。
3. **`GET /api/learning/day-progress`**：用 `concepts_lit` 取代一直为空的 `mastery_changes`：

   ```json
   "concepts_lit": [{"chapter_id": 3, "chapter_title": "向量运算",
                     "concepts": [{"id": 12, "name": "数乘", "new": true}]}]
   ```

   - 统计范围：今天（按用户当地的日期）有直接证据的知识点。
   - `new`：今天之前这个知识点从来没有直接证据。
   - 和 `day-progress` 的其他统计用同一套「今天」的口径。
4. 撤销教练练习记录时，返回撤销后的 `progress_after`，前端用它来反向播放。

## 8. 验收

- **单元测试（前端）**：
  - `ConceptDots` 的五种变化：新点亮、方式变多、出现琥珀圈、不变、撤销；
  - 同一个 `playKey` 不重播；
  - 减少动态效果时直接显示最终状态；
  - **任何情况下都不渲染 `%`**（`estimate` 为 `null` 时）；
  - `no_concepts` 和读取失败这两种状态。
- **单元测试（后端）**：
  - `concepts` 的 `ways` 和 `attention` 与证据一致；
  - 撤销的证据不计入；
  - `progress_before` 读取的是写入之前的状态；
  - `concepts_lit` 按当地日期统计，跨用户隔离。
- **浏览器**：`selftest-feedback.mjs` 的小测、评估、教练练习、今天全部完成这几个场景，要额外断言：
  - 圆点的数量；
  - 读屏总结句的内容；
  - 15 个点时在 390 宽度下不溢出；
  - 英文界面没有中文。
- **视觉**：和本文的三张 GIF 对照。同一个场景，变化区的总时长不超过 1.4s，星座不超过 2.2s。

## 9. 不做

- 章节百分比、雷达图、排行榜、声音、满屏彩带。
- 专注时长和阅读时长不点亮知识点。
- 把概念级的掌握度估计搬到章节级的界面上。概念级的估计只在概念详情里显示。

## 10. 实现情况（10-15，分支 `feat/concept-progress`，未提交）

代码在独立工作区 `/home/cloudcli/projects/mnemox-wt-concept-progress`，基于 `ecf160b`，没有混入主工作区里另一个实施方未提交的改动。

**后端**
- `chapter_mastery_service`：
  - 加了 `include_concepts` 参数，返回 `concepts[]`（`ways`、`attention`、`last_evidence_at`）。全库的总览图不带这一项。
  - 新增 `compact_progress()` 和 `concepts_lit_between()`。
- 评估、章节小测、章节复习（两个入口）、教练练习及其撤销，都返回 `progress_before` 和 `progress_after`。撤销时返回的两份快照是反过来的。
- `day-progress` 新增 `concepts_lit`。
- 测试：
  - 新增 `tests/test_concept_progress.py`（6 项）；
  - 在 `test_f8_coach_answer_feedback.py` 和 `e2e/test_learning_loop.py` 里补了断言。

**前端**
- 新增：
  - `ui/ConceptProgress.tsx`：`ConceptProgress`、`ConceptDotsMini`、`Odometer`、`useSinceLastVisit`；
  - `ui/conceptProgressModel.ts`；
  - `features/today/DayConstellation.tsx`。
- 接入了这些界面：
  - `EvalDialog`、`ChapterQuizDialog`、`ReviewPage` 结束页：只有返回了 `progress_after` 才显示，否则沿用原来的文案；
  - `PracticeFeedback`：改成卡片，图标代替表情符号；
  - `DayCompleteDialog`、`DayProgressCard`；
  - 资料目录。
- 比 §4 多做的交互：
  - 悬停某种练习方式时，没用过这种方式的知识点变淡；悬停圆点时，它用过的方式标签高亮；
  - 计数是滚动数字；
  - 动画播完后，面板右上角出现「重播变化」；
  - 星座里，悬停一颗星，同一章的星星高亮；第一次练到的知识点有缓慢闪烁。
- 和本文前面写的不一样的地方：
  - 有章节标题时，用标题代替「知识点进展」，因为窄屏放不下两个；
  - 资料目录里的标签是「新进展 N」，不是「新点亮 N」，因为其中也包括变深的点。
- 展示页：`frontend/scripts/showcase/`，构建命令是 `node scripts/showcase/build.mjs <输出目录>`。用的是真实组件，接口是页面内的模拟数据。

**还没做**
- `/mastery` 页的迷你圆点；
- 今天页学习任务卡上（开始之前）的圆点；
- 「拆出知识点」按钮接到真实接口（组件已经提供了 `emptyAction` 参数）。

**已知的已有问题（和这次改动无关）**
- 在 `ecf160b` 上，`EvaluationHistory.tsx:22`、`MasteryDelta.tsx:32` 有 2 条 lint 报错。
- `CardsPage.test.tsx` 和 `FocusPage.test.tsx` 在主工作区一样会时好时坏地失败。

**验证（10-16）**
- 前端：全部 567 项测试里 566 项通过。唯一的失败是 `CardsPage` / `FocusPage` 的偶发失败，主工作区也一样。tsc、`npm run build`、`i18n:audit`（2582 条）通过。lint 只剩 `ecf160b` 上原有的 2 条。
- 后端：完整测试 1483 项通过，14 项失败。逐项拿到主工作区（不含本改动）对照：
  - 其中 13 项在主工作区也失败，是**原来就有的问题**：
    - SQLite / Alembic 迁移相关：`test_schema_migration` 4 项、`test_sqlite_alembic_runtime` 3 项、`test_behavior_evidence_migration`，报错为降级时 `output_evaluations.user_id` 外键，以及 `users.username_key` 不能为空；
    - `test_transaction_ownership_architecture`；
    - `test_dynamic_understanding`、`test_learning_reliability`、`test_owner_scoping`、`test_remaining_reliability` 各 1 项。
  - 另外 1 项 `test_projection_outbox_worker` 的生命周期测试会读本地的 `backend/data/study.db`。新工作区没有这个库，所以失败，属于环境差异。
- 本次相关的测试：35 项通过（概念进度、今日进展、学习循环、教练练习、D5 章节消费方）。
- 「今天点亮的知识点」的查询改成了两段有界的读取：先读今天的证据，再只查今天亮起的这些知识点以前有没有证据。不会随着历史数据变多而变慢。
