# 2026-10-13 基础问题审计：时间、语言与运行基础

状态：**审计完成，方案已写好，未实施**。代码基线 `df74f87`（第 1 步和旧代码清理之后），下面的行号都按这个提交，动手前先核对。

**背景**：10-13 用户决定把这些基础问题都放在上线前解决，推广推迟。本文是继以下两份之后的第三份上线前工作文档：
- `2026-10-12_coach-memory-tools-plan.md` §17：教练对话；
- `2026-10-13_account-system-and-frontend-cleanup-plan.md`：账号体系与旧代码清理。

**在上线清单 §6 里的位置**（`2026-10-10_prelaunch-fix-plan.md`）：
- **5.5 = T（时间）**；
- **6 = L（语言）**，取代原来只管「前 3 分钟」的 Q3；
- **6.4 = O 里的代码部分**；
- O 里的运维部分（备份、自动重启）并进第 9 步的部署。

T 和 L 要排在账号体系（6.1–6.3）之前，这样新写的账号代码可以直接用上新的时间和语言工具。

**怎么查的**：
- 全量扫描后端的时钟调用；
- 用 Python AST 给后端的中文字符串分类，并找出拿中文字符串做相等比较的地方；
- 前端扫描 `new Date(...)`、写死的 `'zh-CN'` 和中文日期模板；
- 读了构建时的翻译插件 `frontend/scripts/uiI18nTransform.mjs`；
- 只读核对了线上容器的配置、重启策略和备份情况。

---

## 0. 结论速览

| # | 问题 | 影响 | 严重度 |
| --- | --- | --- | --- |
| T1 | 后端 54 处用服务器本地时间（`datetime.now()`、`date.today()`），19 处用已弃用的 `utcnow()` | Docker 里时区是 UTC，所以看不出来；**Windows 一键启动和桌面版**（本机时区）下，复习到期、记忆过期、搜索缓存、学习时段等会错 8 小时 | 高 |
| T2 | 部分功能的「今天」按 UTC 或服务器日期算，没用用户时区 | 国内用户每天 0–8 点之间，今天页的建议、教练查「今天的任务」、目标周计划、示例数据、统计都按「昨天」算 | 高 |
| T3 | 时区只在第一次登录时从浏览器同步一次 | 用户换了时区（出差、搬家）不会跟着变；手动设置和自动同步分不清 | 中 |
| T4 | 接口返回的时间格式有四种（带 Z、`+00:00`、不带时区、空格分隔） | 前端各处自己补 `Z`，有的没补：提示词页「上次修改」时间差 8 小时；后端一旦统一加 Z，今天页的「逾期」计数会因为变成 `ZZ` 而失效 | 中 |
| T5 | 前端两处用 UTC 日期当「今天」，一处把日期字符串按 UTC 解析 | 专注页：0–8 点完成的番茄钟算到前一天；复习结果页：美洲时区的用户，日期显示早一天 | 中 |
| T6 | 计划页「前一天 / 后一天」按 24 小时加减 | 有夏令时的地区，切换那天会跳不过去 | 低 |
| T7 | PostgreSQL 连接没有固定 UTC 时区 | 132 个 `func.now()` 默认值依赖数据库服务器的时区；自部署用户的数据库不是 UTC 时，时间就错 | 中 |
| L1 | 后端没有任何语言判断，生成给用户看的文字全是中文 | 英文界面里：今天页建议、通知、周报、计划任务、示例数据等都是中文 | 高 |
| L2 | 用户的界面语言只存在浏览器里 | 后台任务（通知、摘要、提醒、邮件）不知道该用哪种语言 | 高 |
| L3 | 给 AI 的提示词没有指定输出语言 | 英文用户的对话标题、摘要、记忆、草案都是中文 | 高 |
| L4 | 前端 14 处写死 `'zh-CN'`，17 处写死中文日期格式 | 英文界面显示「10Month13Day」这类拼接；时间按中文格式显示 | 高 |
| L5 | 中文字符串被当作判断依据 | **英文用户的对话永远叫「New chat」**，不会自动起标题；「明天」「错题」等关键词只认中文 | 高 |
| L6 | 默认数据和示例数据是中文 | 英文用户看到「未分类」「默认资料」；示例数据（最好的展示素材）全是中文 | 高 |
| L7 | 后端报错 288 处是中文 | 前端会先查翻译表，查不到就按状态码给一句通用英文，可读但不具体 | 中 |
| O1 | **线上没有自动备份**，最近一次手动备份是 10-07 | 数据库坏了只能回到 10-07 | 高 |
| O2 | **线上 3 个容器都不会自动重启**，日志没有大小上限 | 服务器重启或进程崩溃后网站一直挂着；日志会一直变大 | 高 |
| O3 | 后端依赖没有锁定版本（33 个 `>=`，0 个 `==`）；Docker 用 Python 3.11，开发环境用 3.12 | 同一份代码，不同时间构建出来的结果不一样。之前番茄钟卡住 30 秒，就是 FastAPI 升级改了依赖清理顺序造成的 | 高 |
| O4 | 新访客打开网站，先弹出「登录状态已过期，请重新登录」，然后整页刷新 | 10-13 浏览器实测：提示还没显示就被整页刷新冲掉了，用户只看到多了一次刷新 | 低（实测后下调） |
| O5 | 同步引擎每 30 秒全量拉取 5 类数据，标签页在后台也照拉 | 用户多了以后服务器负载高，也耗手机流量和电量 | 中 |
| O6 | 资料列表会把每份资料的全文都读出来 | 资料多、文件大时，列表接口又慢又占内存 | 中 |
| O7 | 上传文件的接口先判断文件在不在，再验证登录 | 不登录也能探测某个文件是否存在（文件名是随机的，实际风险低） | 低 |
| O8 | 后端容器以 root 运行 | 一旦被攻破，权限过大 | 中 |

---

## T. 时间与时区

### T0. 现状：已经有的规范（这次在它的基础上补齐）

- **后端**（`backend/app/utils/utc.py`）：
  - 数据库统一存**不带时区的 UTC**；
  - 工具函数：`utc_now_db()`、`to_db_utc()`、`to_utc()`、`to_utc_iso()`（带 `Z`）、`utc_today()`；
  - 已经有 71 个文件在用。
- **用户的「今天」**：
  - `services/user_today.py` 的 `user_today(db, user_id)`；
  - `services/coach_time_service.py` 的 `local_day_utc_bounds()`、`normalize_coach_time_zone()`；
  - 时区来自 `coach_preferences.time_zone`（`services/behavior_evidence_service.py:33`）。
- **前端**（`frontend/src/lib/dates.ts`）：
  - `localDay()`：本地日期；
  - `parseServerTime()`：不带时区的时间按 UTC 解析；
  - `toLocalDay()`、`dayDiff()`、`shortDate()`、`formatStamp()`。
- **时区同步**：登录后 `services/browserTimeZone.ts` 会在设置还是 `UTC` 时，把浏览器时区写进教练设置，每个浏览器只做一次（`stores/authStore.ts:92`、`:134`）。
- **请求头**：所有请求都带 `X-Mnemox-Time-Zone` 和 `X-Mnemox-Locale`（`services/apiClient.ts:134–135`；聊天接口在 `chatApi.ts:181–182`）。

### T1. 后端用服务器本地时间（54 处）和 `utcnow()`（30 处）

**为什么是问题**：`datetime.now()` 和 `date.today()` 返回的是**服务器所在时区**的时间。线上 Docker 的时区是 UTC，所以看不出来。但 Windows 一键启动和桌面版跑在用户自己的电脑上（例如 UTC+8），就会出错。

**举例**：
- `routers/review.py:228`、`:271`：到期判断是 `ReviewSchedule.scheduled_date <= now`，这里的 `now` 来自 `datetime.now()`（第 101、142、227、266、343、814 行），而 `scheduled_date` 存的是 UTC。在 UTC+8 的电脑上，复习会**提前 8 小时到期**。
- `routers/review.py:528` 的 `body.scheduled_date or datetime.now()`：又把本地时间当作 UTC 存了进去。

`datetime.utcnow()` 在 Python 3.12 里已经弃用，统一换掉。

**改法**：
1. 所有调用改成：
   - 「现在」（时刻）→ `utc_now_db()`；
   - 用户的「今天」（日期）→ `await user_today(db, user_id)`；没有数据库会话的地方，先取出时区，再用 `date_in_zone(utc_now_db(), zone)`；
   - 只用来生成去重键、轮换编号的时间戳（`notes.py:601`、`:758`，`goals.py:271`、`:282`、`:420`，`association_coach_service.py:32`，`motivation.py:402`）→ 也用 `utc_now_db()`，保证同一时刻在不同机器上算出同一个结果。
2. 完整清单见附录 T，逐条改。
3. **守护测试**（新增 `tests/test_clock_usage.py`）：用 AST 扫描 `backend/app`。除 `utils/utc.py` 外，出现以下调用就失败：
   - `datetime.now()`（不带参数）、`datetime.utcnow()`、`datetime.today()`、`date.today()`、`time.localtime()`。
   - `datetime.now(UTC)` 这种带 UTC 参数的调用允许。
   - 如果确实需要例外，在测试里显式列出，并写明理由。
4. **在非 UTC 时区下跑测试**：在 `tests/conftest.py` 里加一个 fixture。设置 `os.environ['TZ'] = 'Asia/Shanghai'`，调用 `time.tzset()`（Windows 上跳过），然后跑复习到期、番茄钟统计、计划这几组测试的一个子集，断言：
   - 写入数据库的时间是 UTC；
   - 到期判断不会提前或推后。

### T2. 「今天」没有按用户时区算的地方

下面这些地方要改成 `await user_today(db, user_id)`。需要一天的起止时间时，用 `local_day_utc_bounds(utc_now_db(), time_zone=…)`。

| 位置 | 现在 | 用户看到的问题 |
| --- | --- | --- |
| `services/agent_service.py:1383`（`build_agent_brief`）、`:1445`、`:1838`、`:1890`、`:1960`、`:2026`、`:2085` | `utc_today()` | 今天页「今天这一件事」、Agent 草案里的「今天 / 明天」，在 0–8 点之间按前一天算 |
| `services/coach_tools.py:165`（`get_today_tasks` 工具）、`:138`、`:146`、`:174` | `date.today()`、`utcnow()` | 教练查「今天的任务」时查到昨天的 |
| `routers/goals.py:683`、`:720` | `date.today()` | 目标的计划开始日期、下周一的计算差一天 |
| `routers/system.py:239`、`:360–361` | `date.today()`、`datetime.now()` | 示例数据的「今天的计划」日期不对 |
| `routers/understanding.py:59` | `utc_now_db().date()` | 理解分析的日期 |
| `services/goal_context_service.py:185` | `now.date()` | 目标剩余天数 |
| `services/agent_budget_service.py:116`、`:209` | UTC 日期 | AI 每日用量按 UTC 零点重置。**保持不变**：这是服务器端的配额，UTC 更简单；在代码注释里写明是有意为之 |
| `routers/analytics.py:282`、`:286`、`:345`、`:384`、`:444–445`、`:538` | `date.today()`、`datetime.now()` | 趋势图、预计完成日期、导出的时间范围按服务器日期算 |
| `routers/plans.py:222` | `datetime.now()` | 生成计划时的「现在」 |

**复习的到期规则不变**：仍然按时刻判断（`scheduled_date <= now`），只把 `now` 换成 UTC。不改成「今天之内到期都算」，那是产品行为的变化，这次不做。

### T3. 时区来源：分清自动和手动

现在的问题：
- `syncBrowserTimeZone` 只在设置是 `UTC` 时才写入，每个浏览器只做一次。用户出差、搬家后不会跟着变。
- 用户在「设置 → 教练与提醒」里手动选过时区的话，也区分不出来。

改法：
1. `coach_preferences` 新增字段 `time_zone_auto` Boolean，非空，默认 true。
   - 迁移时：已有记录如果 `time_zone != 'UTC'`，无法知道是手动设的还是自动同步的，一律按 true 处理，也就是允许以后跟随浏览器。
2. 前端 `syncBrowserTimeZone` 改为：
   - **每次登录和页面恢复时都检查**，去掉 localStorage 里「只做一次」的标记；
   - `time_zone_auto` 为 true，并且浏览器时区和设置不同时，更新设置；
   - 浏览器时区是 `UTC` 时不写（UTC 通常是没配置时区的环境）。
3. 用户在设置里手动改时区时，同时写 `time_zone_auto = false`。设置页时区下拉框的下方加一个开关「跟随浏览器时区」/ "Follow browser time zone"，对应这个字段。打开开关时，立刻同步一次。
4. 后端**只以 `coach_preferences.time_zone` 为准**，前台和后台任务用同一个来源，避免今天页和提醒算出不同的「今天」。
   - 请求头 `X-Mnemox-Time-Zone` 只在用户还没有设置记录时，作为兜底（§17.2 的聊天提示词已经这样做）。

### T4. 接口返回的时间统一带 `Z`

**现状**：

| 接口 | 现在的格式 | 前端的处理 |
| --- | --- | --- |
| 通知、笔记等 | `to_utc_iso` → `…Z` | 正确 |
| `routers/system.py:272` `_now_iso` | `…+00:00` | 正确 |
| `routers/review.py:162` `_to_iso` 等 10 个同名函数 | 不带时区的 `isoformat()` | `useTodayData.ts:279` 手动拼 `Z`。**后端一旦改成带 Z，这里就变成 `ZZ`，解析失败，「逾期」计数永远是 0** |
| `routers/conversations.py:169`、`:197`、`:309` | `str(datetime)`，空格分隔、不带时区 | `ConversationList.tsx:18` 补成 UTC |
| `routers/prompt_templates.py:95` | 不带时区的 `isoformat()` | `PromptsSection.tsx:108` 直接 `new Date()`，按本地时间解析，**差 8 小时** |

**改法**：
1. **后端**：
   - 新增 `utils/utc.py` 的 `UtcDateTime`：用 Pydantic 的 `Annotated` 加 `PlainSerializer(to_utc_iso)`，响应模型里的时间字段都用它；
   - 手写字典返回的地方，一律用 `to_utc_iso()`；
   - 删掉各处的 `_to_iso`、`_iso`，以及 `str(dt)`、`dt.isoformat()` 的用法：`review.py:162`、`learning_event_service.py:82`、`agent_service.py:67`、`projection_outbox_worker.py:33`、`learner_model_service.py:84`、`learning_snapshot_service.py:29`、`projection_outbox_service.py:49`、`goal_context_service.py:29`、`agent_memory_learning_service.py:48`、`note_retriever.py:35`，以及 `conversations.py`、`prompt_templates.py` 等。
   - **纯日期字段**（`YYYY-MM-DD`，例如计划日期、截止日期）保持纯日期，不加时间和 `Z`。
2. **后端守护测试**：在 `tests/conftest.py` 里给测试用的 HTTP 客户端加一个响应钩子，递归检查每个 JSON 响应。凡是匹配 `^\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}` 的字符串，必须以 `Z` 或 `±hh:mm` 结尾，否则测试失败，并打印接口路径和字段名。
   - 第一次打开时，可能有很多接口不合格，逐个改，**不要**加白名单绕过。
3. **前端**：
   - 所有服务器时间都用 `parseServerTime()` 解析；
   - 删掉手动拼 `Z` 的写法：`useTodayData.ts:279`、`ReviewPage.tsx:49`、`evidence.tsx:41`、`ConversationList.tsx:18`；
   - 以下直接 `new Date(服务器字符串)` 的地方改用 `parseServerTime`：`SystemSection.tsx:134`、`PromptsSection.tsx:108`、`NotificationBell.tsx:37`、`NotesPage.tsx:18`、`ConflictDialog.tsx:52`、`pomodoroStore.ts:165`、`:172`。
4. **前端守护**：ESLint 加 `no-restricted-syntax` 规则，禁止 `new Date(<变量、成员表达式或模板字符串>)`，`lib/dates.ts` 除外。以下写法允许：
   - `new Date()`、`new Date(Date.now())`；
   - `new Date(数字)`；
   - `new Date(y, m, d)` 这种多个参数的写法。

   报错信息写：「服务器时间请用 parseServerTime()，本地日期请用 lib/dates」。

### T5. 前端把 UTC 日期当「今天」

| 位置 | 问题 | 改法 |
| --- | --- | --- |
| `stores/pomodoroStore.ts:115` `getDateString` | `toISOString().split('T')[0]` 是 UTC 日期，番茄钟按 UTC 日期分组。国内 0–8 点完成的会算到前一天，「今日」统计不对 | 改成 `localDay(date)` |
| `features/focus/FocusPage.tsx:254` `todayIso` | 同上，周图里高亮的「今天」不对 | 改成 `localDay()` |
| `features/review/ReviewPage.tsx:569` | `new Date('2026-10-15')` 按 UTC 零点解析；美洲时区显示成 10 月 14 日。另外写死了 `'zh-CN'` | 改成 `shortDate(result.next_review_date)`（见 L4 的新格式化函数） |
| `features/today/TodayPage.tsx:60`、`FocusPage.tsx:490`、`PlansPage.tsx:502` | `new Date(\`${date}T00:00:00\`)` 按本地时间解析，结果正确，但写法容易被误改 | 统一用 `lib/dates` 新增的 `fromLocalDay(day)` |

### T6. 计划页的「前一天 / 后一天」

`features/plans/PlansPage.tsx:235`、`:238` 用 `Date.parse(\`${day}T00:00:00\`) ± 86_400_000`。夏令时切换那天一天只有 23 或 25 小时，加 24 小时可能还停在同一天，或者跳过一天。

改法：`lib/dates` 新增 `addDays(day: string, n: number): string`，用 `new Date(y, m-1, d+n)` 按日历计算，再用 `localDay()` 格式化。这两处，以及其他用 `86_400_000` 做日期加减的地方，都改用它。用 `grep -rn "86_400_000\|86400000"` 找全。

### T7. PostgreSQL 连接固定为 UTC 时区

`backend/app/database.py:29`：`create_async_engine` 只给 SQLite 传了 `connect_args`。PostgreSQL 的 `now()` 会按数据库会话的时区，转换成不带时区的时间再存进去，而模型里有 132 个 `server_default=func.now()` / `onupdate=func.now()`。线上 Docker 的数据库默认是 UTC，所以没事；自部署用户如果连的是非 UTC 时区的数据库，时间就会错。

改法：
- PostgreSQL 连接加上 `connect_args={"server_settings": {"timezone": "UTC"}}`（asyncpg）；
- Alembic 的 `env.py` 里的连接也加上；
- SQLite 的 `CURRENT_TIMESTAMP` 本来就是 UTC，不用改。

测试：用一个 `TZ=Asia/Shanghai` 的 PostgreSQL 容器跑一次迁移和一个写入测试，断言 `created_at` 和 `utc_now_db()` 相差不超过 5 秒。

### T 的验收

1. `test_clock_usage.py` 通过，后端没有不合规的时钟调用。
2. 时间格式钩子打开后，后端全量测试通过。
3. ESLint 规则打开后，前端 lint 通过。
4. `TZ=Asia/Shanghai` 的测试子集通过。
5. 浏览器（把系统时区设成 Asia/Shanghai，再把时间设到 07:30）：
   - 今天页的日期、今天的计划、「今天这一件事」都是当地的今天；
   - 专注页完成一个番茄钟后，算在今天；
   - 通知、对话列表、提示词页「上次修改」的时间都和本地时间一致。
6. 浏览器（时区设成 America/New_York）：复习结果页显示的「下次复习」日期正确。

---

## L. 语言

### L0. 现状

**前端的做法**：
- 代码里直接写中文。构建时，`frontend/scripts/uiI18nTransform.mjs` 把以下位置的中文自动包成 `tr()` / `trf()`：
  - JSX 文本；
  - 特定的属性和对象字段（`label`、`title`、`description` 等）；
  - 含中文的模板字符串；
  - `toast` 的参数。
- 英文写在 `src/i18n/en-US.json`，键就是中文原文。`npm run i18n:audit` 检查有没有漏翻。
- 界面语言存在浏览器 `localStorage` 的 `mx_locale` 里，默认中文。

**后端的现状**：
- 除了 §17.2 的「当前时间」那一行，没有任何地方看用户的语言；
- 后端生成的展示文字、默认数据、示例数据、给 AI 的提示词都是中文。

**报错的现状**：`services/apiClient.ts:8` 的 `localizeSystemError` 先查翻译表，查不到就按状态码给一句通用的英文。所以英文界面里不会出现中文报错，但提示比较笼统。

### L1、L2. 后端要知道用户的语言

**新增字段**：`users.locale`，String(10)，非空，默认 `'zh-CN'`，取值 `zh-CN` 或 `en-US`。

**怎么写入**：
- 新增接口 `PUT /api/auth/locale`，请求体 `{locale}`；
- 前端在切换语言时调用（`i18n/index.ts` 的 `toggleLocale`，在 `reload` 之前 `await`，失败不阻止切换）；
- 登录成功以及 `getMe` 之后，如果 `user.locale` 和本地设置不同，以**本地设置**为准，调用一次这个接口。原因：语言是在当前浏览器里选的；
- `/api/auth/me` 返回 `locale`。

**后端怎么取语言**：
- 新增 `app/i18n/__init__.py`，提供：
  - `request_locale(request) -> str`：先看请求头 `X-Mnemox-Locale`，没有就用 `zh-CN`；
  - `async user_locale(db, user_id) -> str`：读 `users.locale`，给后台任务用；
  - `t(source: str, locale: str, **params) -> str`：翻译后端的展示文字。
    - 目录文件是 `app/i18n/en-US.json`，键是中文原文，和前端的做法一样；
    - `{name}` 占位符用 `str.format_map` 填充；
    - 找不到翻译就返回中文原文，同时打一条 debug 日志。
- **后端翻译检查脚本** `backend/scripts/i18n_audit.py`：用 AST 找出所有 `t("中文", …)` 的第一个参数，检查 `en-US.json` 里有没有；缺了就返回非零退出码。加进 CI 的后端 job。

### L1. 哪些后端文字要翻译（按用户看到的先后排序）

**第一批（必须）**：英文用户在主要页面会看到的。

| 来源 | 位置 | 说明 |
| --- | --- | --- |
| 今天页「今天这一件事」、Agent 建议的标题和理由 | `services/agent_service.py`（约 370 处中文，例如 `:1089–1161` 一整组 `title`/`reason`） | 用 `t()` 包起来，带参数的改成占位符，例如 `t("先清理 {n} 条到期复习", locale, n=…)` |
| 通知（铃铛）的标题、正文、按钮文字 | 所有 `record_notification` 的调用（19 处），以及 `mcp/notify.py`、教练主动提醒（`coach_policy_engine.py`、`coach_skills/*`） | 通知是后台生成的，用 `user_locale()`。**已经存进数据库的旧通知不改** |
| 周报 | `services/weekly_learning_report_service.py`（约 54 处） | |
| 目标的周计划任务标题 | `routers/goals.py` 的 `_generate_weekly_tasks` | |
| 计划生成 | `routers/plans.py`（约 76 处中文，其中给 AI 的提示词见 L3） | |
| 画像和洞察的文字 | `services/profile_service.py`、`learning_recommendation_service.py`、`goal_context_service.py` | |
| 统计和报告的文字、CSV 表头 | `routers/analytics.py`（约 117 处，含 `:590` 的 `'是否完成'` 表头） | CSV 表头按语言出，判断逻辑改用内部的英文列名 |
| 示例数据 | `routers/system.py` 的 `demo-seed`（约 82 处） | 见 L6 |
| 激励语录 | `routers/motivation.py` | 默认语录分中英两组，按语言选。用户自己添加的语录不处理 |

**第二批（可以在第一批之后做，但也要在上线前做完）**：Agent 页、知识实验室、阶段性分析、掌握度、图谱里由后端生成的说明文字。做法相同。

**不翻译的**：
- 日志；
- `Column(comment=…)`、`Field(description=…)` 这类开发者看的说明；
- 给 AI 的提示词本身（但要加输出语言，见 L3）；
- 用户自己输入的内容。

**报错**（L7）：
- 不用 `t()`，仍然由前端的翻译表负责；
- 但要把**常见的、用户自己能解决的**报错补进前端的 `en-US.json`：认证、账号、AI 设置、聊天、资料上传、笔记、计划这几个路由里，状态码为 400、403、404、409、413、422、429 的 `detail`；
- 写一个提取脚本 `frontend/scripts/backend-errors-audit.mjs`：读取后端这几个路由文件里 `HTTPException(... detail="中文")` 的字面量，检查 `en-US.json` 里有没有，加进 `npm run i18n:audit`；
- 带变量的报错（f-string）改成固定文字，或者用 `{"code": "...", "message": "...", "params": {...}}` 的结构，由前端用 `trf` 拼接。

### L3. AI 输出的语言

新增 `app/i18n/__init__.py` 的 `language_instruction(locale) -> str`：
- 中文：`请使用简体中文回复，除非用户明确要求使用其他语言。`
- 英文：`Respond in English unless the user explicitly asks for another language.`

加在这些提示词的**末尾**（取语言的方式：前台请求用 `request_locale`，后台任务用 `user_locale`）：

| 提示词 | 位置 |
| --- | --- |
| 教练对话的系统提示词 | `routers/chat.py`，和 §17.2 的「当前时间」一起拼接；同时删掉 `chat.py:241` 兜底提示词里的「请用清晰、简洁的中文回答」 |
| 对话摘要、标题、记忆提取 | `services/conversation_digest_service.py`、`conversation_digest.py` |
| 错题检测（§17.3 的草案内容） | `routers/chat.py` 的 `_detect_and_create_wrong_questions` |
| Agent 写入草案 | `services/agent_service.py:1798`，把 `"简短中文摘要"` 改成按语言 |
| 联网搜索的总结 | `routers/chat.py:1224`，把「summary 请用中文简洁总结」改成按语言 |
| 周报、计划生成、学习建议等其他会把 AI 输出展示给用户的地方 | 实施时用 `grep -rn "provider.chat(\|chat_stream(" backend/app` 列出全部调用点，逐个判断：结果会展示给用户的，就加上 |

**不加的**：知识抽取（claims）、检索改写这类只在内部使用的调用，保持用原文的语言。

### L4. 前端写死的中文日期格式和 `'zh-CN'`

**根本原因**：像 `{m}月{d}日 星期{w}` 这样的 JSX，「月」「日」「星期」是夹在变量之间的零散文字，翻译插件会把它们分别翻成「Month」「Day」「weekday」，拼出来就是「10Month13Day weekday一」。这类日期格式**必须**交给 `Intl.DateTimeFormat` 处理，不能靠逐字翻译。

`lib/dates.ts` 新增以下函数，都按 `getLocale()` 输出：

| 函数 | 中文 | English |
| --- | --- | --- |
| `formatMonthDay(day)` | 10月13日 | Oct 13 |
| `formatWeekday(day, style: 'short' \| 'long')` | 周二 / 星期二 | Tue / Tuesday |
| `formatFullDay(day)` | 10月13日 星期二 | Tuesday, Oct 13 |
| `formatMonth(month)` | 2026年10月 | October 2026 |
| `formatDateTime(value)` | 10月13日 14:05 | Oct 13, 2:05 PM |
| `formatNumber(n)` | 12,345 | 12,345 |
| `fromLocalDay(day)` | 把 `YYYY-MM-DD` 转成本地零点的 `Date` | 同左 |
| `addDays(day, n)` | 见 T6 | 同左 |

要替换的地方（10-13 扫描结果，实施时再搜一遍）：
- `'zh-CN'` 用于**显示**格式化的：
  - `agent/Runtime.tsx:15`、`settings/sections/SystemSection.tsx:134`、`settings/sections/PromptsSection.tsx:108`、`materials/materialModel.ts:157`、`review/ReviewPage.tsx:569`、`sync/ConflictDialog.tsx:53`、`coach/CoachPage.tsx:192`。
  - 用于 `localeCompare` 排序的（`materialModel.ts:199`、`cardModel.ts:93`、`graphModel.ts:190`、`GraphInspector.tsx:163`、`useNotesEditor.ts:64`、`masteryModel.ts:70`、`memoryModel.ts:85`）可以保留：中文排序规则对英文同样适用。
- 中文日期模板：
  - `notes/NotesPage.tsx:24`、`report/reportModel.ts:116`（周一…周日）、`focus/FocusPage.tsx:490`；
  - `plans/planModel.ts:148`、`plans/PlansPage.tsx:434`、`:448`、`:510`；
  - `companion/QuickChat.tsx:32`、`today/useTodayData.ts:270`、`today/TodayPage.tsx:155`、`:167`、`today/evidence.tsx:43`、`lib/dates.ts:36`。

**检查脚本加一条规则**：`scripts/i18n-audit.mjs` 如果发现 `en-US.json` 里有**只有 1–2 个汉字**的键（例如「月」「日」「周」「星期」），报错，并提示「这通常是日期被拆碎翻译了，请改用 lib/dates 的格式化函数」。现有的这类条目在替换完之后删掉。

### L5. 被当作判断依据的中文字符串

**1. 对话默认标题（bug，必须修）**
- 前端 `features/coach/useChatController.ts:175` 发出的是 `title: '新对话'`。翻译插件会把它变成 `tr('新对话')`，英文界面下就是 **"New chat"**。
- 后端三处只认中文 `'新对话'`，才会自动起标题：`services/chat_progress.py:79`、`services/conversation_digest_service.py:238`、`routers/conversations.py:373`。
- 结果：**英文用户的每个对话都一直叫 "New chat"**。
- 改法：
  - 后端新增常量 `PLACEHOLDER_TITLES = {'', '新对话', 'New chat'}` 和函数 `is_placeholder_title(title)`，三处判断都改用它；
  - 前端新建对话时**不再传 `title`**，后端默认存空字符串：`models/chat.py:45` 的 `default` 改为 `""`，`routers/conversations.py:49` 的默认值改为 `None`，为 `None` 时存 `""`；
  - 前端显示对话标题时，`is_placeholder` 的标题显示成 `tr('新对话')`。在 `ConversationList` 和对话页标题两处处理；
  - 已有数据不用迁移：`'新对话'` 和 `'New chat'` 都会被当作占位标题。
- 随手问（`QuickChat.tsx:32`）的标题是「随手问 · 10月13日」，这是真实标题，但要改用 `trf('随手问 · {0}', [formatMonthDay(today)])`。

**2. 只认中文的关键词**（给英文补上同义词）
- `services/agent_service.py:174`、`:297–301`：识别「今天 / 今日 / 明天 / 明日 / 后天」，补上 `today`、`tomorrow`、`day after tomorrow`（不区分大小写）；
- `services/context_policy.py:68`：`'明天' in query`，补 `tomorrow`；
- `ai/turn_runtime.py:494–499`：不支持工具时的预检索按关键词选查询，补上 `mistake`、`wrong`、`note`、`notes`、`memory`、`remember`；
- `routers/chat.py:268` `_looks_like_read_materials_intent`：补英文说法；
- `frontend/src/features/coach/useChatController.ts:53` 的 `WRITE_TRIGGERS`：补英文触发词，例如 `add to`、`create a note`、`remind me`、`plan for`；
- `services/episode_recall_service.py:39`：已经包含英文，不用改。

**3. 内部判断用的中文报错**（`routers/chat.py:886–943`、`:1746`，`utils/ai_errors.py:99`）：
- 这些是后端拿自己生成的中文报错做匹配，不受界面语言影响，**不用改**；
- 但是将来把这些报错放进 `t()` 时，判断要改成比较错误码，不能比较文字。在代码注释里写明。

### L6. 默认数据和示例数据

**默认名称**：创建时按用户的语言（`user_locale`）取名。

| 位置 | 中文 | English |
| --- | --- | --- |
| `routers/wrong_questions.py`（`_ensure_default_chapter`）的默认资料 | 默认资料 / 系统自动创建的默认资料，用于承载未分类错题。 | Default material / Created automatically to hold uncategorized mistakes. |
| 同上的默认章节 | 未分类 | Uncategorized |
| `routers/chat_projects.py:133` 的默认项目 | 未分类 | Uncategorized |

- 查找已有记录时，**同时认两种名字**，避免英文用户再建一个；
- 前端用 `!== '未分类'` 做判断的地方（`WrongQuestionsPage.tsx:415`、`:444`），也同时认 `'Uncategorized'`；
- `review.py` 里 3 处 `'未分类'`，按同样方式处理。

**示例数据**（`POST /api/system/demo-seed`，`routers/system.py`）：
- 这是不配 Key 也能展示价值的最好素材，英文 README 的动图也要用它。英文用户应该看到**英文的示例数据**。
- 改法：
  - 把示例数据的全部文字（资料、目标、任务、笔记、错题、卡片、对话、记忆）抽到 `app/demo/seed_zh.py` 和 `seed_en.py`，两份结构完全相同，只有文字不同；
  - 按 `user_locale` 选择用哪一份；
  - 英文内容要自然，不要逐字翻译。资料可以换成英文读者熟悉的主题，例如学习 Python 或备考，但数量、关系、日期分布必须和中文版一致，保证今天页的展示效果相同。
- 判断「示例数据是否已经导入」的地方，同时认两种语言：
  - `routers/system.py:120` `_is_demo_seeded`、`:264` 的 `'Demo 引导'`；
  - `services/experience_service.py:54–55` 按中文目标标题查找；
  - `services/behavior_evidence_service.py:187` 的 `'Demo 专注记录'`。
  - 最好改成加一个标记字段或标签（例如 `source='demo'`）来识别，不再依赖文字。实施时看现有模型有没有合适的字段：有就用；没有就在 `dedupe_key` 或 `tags` 里加 `demo` 标记，不为此新建迁移。

### L 的验收

1. `npm run i18n:audit`（含 L4 的新规则和 L7 的后端报错检查）、`backend/scripts/i18n_audit.py` 都通过，并且都加进了 CI。
2. 后端测试：
   - `users.locale` 的读写；
   - 同一条通知，在 `en-US` 用户下生成的是英文；
   - 英文用户导入示例数据后，示例数据里没有中文；
   - 英文界面新建对话，发出第一条消息后，标题会自动更新。
3. **英文界面的自动巡检**（新增 `frontend/scripts/selftest-english.mjs`，加进 CI 的浏览器检查，或者至少在第 7 步跑一次）：
   - 新注册一个账号，切到英文，导入示例数据；
   - 逐个打开 6 个导航入口、各个设置分区和通知铃铛；
   - 收集页面上**可见的文字**，断言没有中文字符。用户自己的内容除外：给显示用户内容的容器加 `data-user-content` 属性，巡检时跳过；
   - 失败时打印页面路径和出现中文的那段文字。
4. 在英文界面问教练一个问题：回答是英文；对话标题自动更新成英文；记忆和摘要是英文。

---

## O. 运行与工程基础

### O1. 线上没有自动备份（**10-13 已完成**，见上线清单 §6「第四次更新」；下面是原始记录）

**现状**：
- 服务器上的定时任务里没有 mnemox 的备份（`systemctl list-timers` 和 `crontab -l` 都查过）；
- `backups/` 里最新的一份是 10-07 部署前手动备份的；
- 仓库里已经有 `scripts/backup_postgres.sh`、`scripts/verify_postgres_backup.sh` 和 `docs/daily-backup.md`（systemd timer 的写法），**只是没有装到线上**。

**改法**：第 9 步部署时，按 `docs/daily-backup.md` 安装 `mnemox-db-backup.service` 和 `.timer`：
- 每天 03:00（UTC）备份，保留 14 份；
- 备份完成后运行 `verify_postgres_backup.sh`，失败就写系统日志；
- 安装后手动触发一次，确认备份文件生成，并在一个临时 `postgres:16-alpine` 容器里恢复成功；
- 是否把备份同步到另一台机器或对象存储，由用户决定（记在上线清单 §5）。在那之前，备份只在这台服务器上，**服务器整机出问题时会丢**，要告诉用户。

### O2. 线上容器不会自动重启、日志没有上限（**重启策略 10-13 已完成**；日志上限随第 9 步重建 backend、frontend 时生效；数据库容器见 §5 第 13 项）

**现状**：
- `mnemox-db-1`、`mnemox-backend-1`、`mnemox-frontend-1` 三个容器的重启策略都是 `no`，日志驱动 `json-file` 也没有设置 `max-size`；
- 仓库里的 `docker-compose.yml` 已经改成 `restart: unless-stopped`、日志 10 MB × 3 个文件。但线上容器是旧配置创建的，没有生效。

**改法**：
- 第 9 步重建 backend 和 frontend 时，会自动用上新配置。部署后用 `docker inspect` 确认。
- **数据库容器不在 `--no-deps backend frontend` 的范围内**：
  1. 先执行 `docker update --restart unless-stopped mnemox-db-1`，不需要重建，马上生效；
  2. 日志上限要重建容器才能生效。可以在部署窗口里、做完备份之后执行 `docker compose … up -d --no-deps db`：卷名不变，数据都在，会有几秒钟的停机。是否这样做，由用户决定；不做的话，数据库的日志量很小，影响不大。

### O3. 锁定后端依赖版本

**现状**：
- `backend/requirements.txt` 有 49 行，33 个是 `>=`，没有一个 `==`，也没有锁文件；
- Docker 用 `python:3.11-slim`（`backend/Dockerfile:1`），开发环境的 venv 是 3.12，README 写的是 3.10+。

**改法**：
1. `requirements.txt` 保留，作为「直接依赖和最低版本」的说明。
2. 新增 `requirements.lock`：用 `uv pip compile requirements.txt --python-version 3.11 -o requirements.lock`（或 `pip-compile`）生成，带哈希（`--generate-hashes`）。
3. `Dockerfile` 和 CI 都改成从 `requirements.lock` 安装（`pip install --require-hashes -r requirements.lock`）。开发依赖也用同样的方法锁定。
4. 支持的 Python 版本写清楚：**3.11 和 3.12**。README 的徽章和「快速开始」同步改；CI 的后端 job 至少跑 3.11，也就是 Docker 用的版本。
5. 升级流程写进 `CONTRIBUTING.md`：改 `requirements.txt` → 重新生成锁文件 → 跑全量测试 → 一起提交。
6. 前端已经有 `package-lock.json`，CI 用 `npm ci`，不用改。

### O4. 新访客先看到「登录状态已过期」

**现状**：页面加载时，`stores/authStore.ts` 会调用 `getMe()`。没登录时，后端返回 401，触发 `services/apiClient.ts:172–183` 的统一处理：弹出 `notify.warning('登录状态已过期，请重新登录')`，并 `window.location.href = 登录页`，整页刷新。**第一次来的访客也会看到「已过期」**。（这是按代码判断的，第 7 步的浏览器检查要确认。）

**改法**：
- `apiFetch` 新增选项 `{ authRedirect?: boolean }`，默认 true。`getMe()` 传 `false`：401 时只返回 null，不弹提示，不跳转。
- 「已过期」的提示**只在用户之前确实登录过**时才显示：由 `authStore` 记录 `wasAuthenticated`，401 时再判断。没登录过的访客，由 `AuthGate` 用路由跳转（`navigate`）到 `/login`，不整页刷新。
- 公开页面在 401 时都不跳转：`/login`、`/privacy`、`/reset-password`、`/verify-email`（后两个见账号方案）。

### O5. 降低同步引擎的拉取频率

**现状**：`frontend/src/sync/SyncEngine.ts:80–82` 每 30 秒执行一次 `syncAll()`。每个适配器的 `pullAll()`（`sync/adapters/createCrudAdapter.ts:92`）会拉取**全量列表**：笔记（含正文）、目标、任务、错题、卡片。标签页在后台时也照拉。

**改法**（不改同步协议，只改什么时候拉）：
1. 标签页隐藏（`document.visibilityState === 'hidden'`）时暂停定时器；回到前台时立刻同步一次，再恢复定时器。
2. 定时间隔从 30 秒改成 **5 分钟**。另外在这些时机立刻同步：
   - 窗口获得焦点；
   - 网络恢复（`online` 事件）；
   - 本地有待推送的修改。现在入队时是否已经会触发同步，要核对，没有就补上。
3. 增量拉取（`updated_since` 游标）这次**不做**，记到上线后。
4. 测试：`SyncEngine.test.ts` 补上「隐藏时不拉取」「回到前台时立刻拉取」两个用例。

### O6. 资料列表不读全文

**现状**：`routers/materials.py:452` 的 `list_materials` 用 `select(Material)`，会把每份资料的 `content`（解析出来的全文，可能有几 MB）都读进内存，但列表并不需要全文。整个后端都没有用过 `defer` 或 `load_only`。

**改法**：
- 列表查询加 `.options(defer(Material.content))`。
- 实施时检查序列化函数：如果用到了 `content`（例如算字数、取摘要），改成用已有的摘要字段或长度字段；没有这类字段，就在查询里用 `func.length(Material.content)` 单独取长度。
- 再搜一遍 `select(Material)`，其他只需要元数据的地方同样处理。
- **笔记列表不改**：离线同步需要正文。

### O7. 上传文件接口先验证登录

`backend/app/main.py:637–650`：先检查文件是否存在（不存在返回 404），之后才调用 `get_user_from_token`（令牌无效返回 401）。所以不登录也能根据 401 还是 404，判断某个文件存不存在。

改法：先 `get_user_from_token`，再检查路径和文件。令牌无效一律返回 401，存在与否、是否属于本人一律返回 404。补一个测试：无效令牌访问存在和不存在的文件，都返回 401。

### O8. 后端容器不用 root 运行

**现状**：`backend/Dockerfile` 没有 `USER`，容器以 root 运行。

**改法**：
1. `Dockerfile` 新建用户：`RUN useradd --create-home --uid 10001 app`，应用目录和数据目录归它所有，最后 `USER app`。
2. **已有的数据卷**（`mnemox_uploads`、`mnemox_runtime_data`、`mnemox_chromadb`）里的文件现在属于 root，换用户后会写不进去。
   - 处理方法：在 compose 里加一个只运行一次的初始化服务，或者在部署步骤里执行一次 `docker run --rm -v mnemox_uploads:/d alpine chown -R 10001:10001 /d`（三个卷都执行）。
   - **必须在第 7 步的演练环境里先试**：上传一个资料、上传一张图片、导出数据（U3），都能成功写入。
3. 前端容器（nginx）如果也是 root 运行，可以换成 `nginx-unprivileged` 镜像。这一项可选，风险低就一起做。

### O 的验收

- O1、O2：第 9 步部署后，`docker inspect` 显示三个容器都是 `unless-stopped`；备份定时器存在，第一份备份能成功恢复。
- O3：用干净环境 `docker build` 两次，安装的包版本完全一致；CI 用锁文件安装。
- O4：在无痕窗口打开站点首页，不弹「已过期」，直接显示登录页。登录后让令牌过期（或执行「退出所有设备」），再操作一次，这次**会**提示「已过期」。
- O5：打开站点后切到别的标签页 10 分钟，后端日志里没有同步请求。
- O6：列表接口的耗时和内存，用一份 5 MB 的资料对比前后。
- O7：测试通过。
- O8：演练环境里，上传、图片、导出都正常；`docker exec mnemox-backend-1 id` 显示的不是 root。

---

## 附录 T：后端需要替换的时钟调用（10-13，`df74f87`）

**`datetime.now()` / `date.today()` / `datetime.today()`（54 处）**

```
services/coach_tools.py:165
services/event_tracker.py:267, 298
services/context_store.py:232, 331
services/note_quote_service.py:40, 119, 154
services/learner_model_service.py:67
services/learning_recommendation_service.py:23
services/association_coach_service.py:32
services/search_cache_service.py:137, 163
services/memory_service.py:203, 317, 357, 661, 742, 868, 1016
services/note_retriever.py:85, 177
routers/interventions.py:174
routers/study_sessions.py:82, 160
routers/learning.py:1373
routers/memory.py:280, 396
routers/system.py:239, 360, 361
routers/notes.py:601, 758
routers/plans.py:222
routers/review.py:101, 142, 227, 266, 343, 528, 814
routers/conversations.py:375
routers/goals.py:271, 282, 420, 583, 683, 720
routers/motivation.py:402
routers/analytics.py:282, 286, 345, 384, 444, 538
```

**`datetime.utcnow()` 和需要按用户时区的 `utc_today()`（30 处）**

```
agents/chat_agent.py:210
agents/study_plan_agent.py:20
services/agent_service.py:1383, 1445, 1838, 1890, 1960, 2026, 2085
services/coach_tools.py:138, 146, 174
services/agent_kernel_action_service.py:146, 247
services/coach_conversation_search.py:42
services/conversation_digest_service.py:120, 233
services/coach_drafts.py:99, 118
services/coach_idle_digest_worker.py:25
services/retrieval_projection_service.py:82, 511, 558, 683
auth.py:52
routers/interventions.py:200
routers/memory.py:338
routers/auth.py:54, 80, 227
```

对于每一处 `utc_today()`，判断它表示的是「用户的今天」还是「服务器端的 UTC 日期」：前者改成 `user_today`；后者保留，并加注释说明。
