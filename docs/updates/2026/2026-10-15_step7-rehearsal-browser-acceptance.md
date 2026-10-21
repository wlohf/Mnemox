# 第 7 步：迁移演练与浏览器验收（实施方案，2026-10-15）

> 取代上线清单 `2026-10-10_prelaunch-fix-plan.md` §6「第 7 步细节」里 10-13 写的清单。原清单的检查项全部保留，并入本文 §6。
> 10-13 以后新增了 11 个迁移和一批新页面，原清单没有覆盖；在线上数据副本上怎么安全地起实例，原清单也没写清楚。本文补齐这些，实施时照做即可。

## 0. 开工前提：6.7 的收尾（做完这三件再进第 7 步）

6.7 的设计（`2026-10-13_learning-feedback-design.md`、`2026-10-14_learning-closure-technical-design.md` §3.7、`2026-10-14_prelaunch-6_1-6_7-design-gaps.md` §7）已经在 `725769a`…`ecf160b` 中实现，**不需要重做**。还差：

1. **提交浏览器反馈自测。** 10-15 10:00 前后，工作区里另一个实施方未提交的文件：`frontend/scripts/selftest-feedback.mjs`、`feedback-harness.tsx`、3 处小修复、`2026-10-15_feedback-browser-checkpoint.md`。由它的作者提交，别人不要代提交。`frontend/.feedback-selftest-*/` 是临时目录，不要提交，应该加进 `.gitignore`。
2. **在同一个提交上，把 14 个场景完整跑一次。** 10-15 的检查点是分三轮拼出来的通过记录，不算数。
3. **学习反馈 §4 第 1 条里的「整站走一遍」还没人做。** `selftest-feedback.mjs` 用的是模拟接口，不经过整站导航，也不定位资料正文（它的检查点自己写明了这一点）。这一条由本文 §5.1 的新脚本完成。

另外，6.5 的验收要求「接口版循环测试按 14 步来」。现在的 `backend/tests/e2e/test_learning_loop.py` 直接往数据库插资料、目标和任务，从「开始学习」才开始测。前半段的接口没有串起来：注册 → 连接 AI → 上传 → 方案预览 → 确认 → 今天页 → 教练添加计划。由本文 §5.5 补上。

## 1. 安全边界（每一条都必须遵守）

- **线上只读。** 对 `mnemox-db-1` 只做 `pg_dump` 和只读 SQL，线上容器、卷和 Caddy 都不碰。
- **演练实例只监听 127.0.0.1。** 它不带 `docker-compose.public.yml`，因为那个文件会绑定线上正在用的 18181 端口。
- **不用真实 Key。** 真实 Key 留到第 8 步。恢复出来的副本里，在**后端启动之前**清空所有已保存的 Key（见 §4.3）。原因：PostgreSQL 下后台任务会自动运行（`main.py` 里的空闲摘要和主动教练调度只在非 SQLite 时启动），会用库里存的 Key 去调用真实模型，既花用户的钱，也会把真实数据发出去。
- **用固定版本。** 第 7 步全程用同一个提交，记作 `$SHA`，从 `git archive $SHA` 导出，不用工作区。中途修了 bug，就换新的 `$SHA`，受影响的部分重跑；如果改动涉及迁移，§3 整段重跑。
- **测试账号的密码只从环境变量读**（`MNEMOX_STEP7_TEST_PASSWORD`）。它不能出现在仓库、脚本、日志和截图文件名里。脚本里不要点「退出登录」。
- **产物放在 `output/step7-<日期>/`**，这个目录已被 git 忽略。线上数据的副本和截图里有用户的真实内容，验收结束后按 §8 删除，只保留 `results.json` 和检查点文档。
- **资源有限。** 这台机器的 Sidecar 限制 TasksMax=128，以前并行测试撞到过线程上限。所以全量测试、各个浏览器脚本**一个一个串行跑**，单个浏览器，`GOMAXPROCS=1`。
- 另一个实施方也在这个仓库工作。每次开工前看一遍 `git status` 和 `docker ps`，不是自己的改动不要碰。

## 2. 准备

```bash
SHA=$(git rev-parse HEAD)          # 6.7 收尾提交之后
OUT=output/step7-$(date -u +%Y%m%d)
mkdir -p $OUT && chmod 700 $OUT
git archive $SHA | tar -x -C $OUT/src
docker build -t maieutor-backend:step7-${SHA:0:12}  --build-arg MNEMOX_REVISION=$SHA $OUT/src/backend
docker build -t maieutor-frontend:step7-${SHA:0:12} --build-arg MNEMOX_REVISION=$SHA $OUT/src/frontend
```

## 3. 7A 迁移演练（线上 38 → `20261015_59`，共 21 个迁移）

### 3.1 备份和前置检查（线上，只读）

1. 备份：`docker exec mnemox-db-1 pg_dump -U postgres -Fc study_assistant > backups/step7-<UTC时间>.dump`，权限设为 600。
2. 前置检查。下面是会在迁移里报错中止的条件，先在线上查一遍：

| 迁移 | 中止条件 | 检查 SQL | 10-15 实测 |
| --- | --- | --- | --- |
| 49 账号基础 | 有只差大小写的重名用户 | `select count(*)-count(distinct lower(username)) from users` | 0 |
| 57 评估尝试 | `output_evaluations` 的归属跨用户冲突 | 照迁移里的冲突 SQL 只读跑一遍 | 表里 0 行 |
| — | 版本号不对 | `select version_num from alembic_version` | `20261007_38` |

3. **记录每张表的行数**：写成 `$OUT/rowcounts-before.json`，用 `information_schema.tables` 遍历 public schema，对每张表执行 `count(*)`。

### 3.2 恢复和升级

1. 起一个临时 `postgres:16-alpine`，只绑定 `127.0.0.1:15439`，`pg_restore` 恢复上面的备份。
2. 用导出代码 `$OUT/src/backend` 和仓库 venv 执行 `python run_migrations.py`，`DATABASE_URL` 指向 15439。**完整保存输出**：其中 57 的「A02: removed N orphan output evaluations」和 53 的归档数量都要记进检查点文档。
3. 检查漂移：用 `alembic.autogenerate.compare_metadata`，只允许 `modify_comment` 一类的差异。
4. 再记一次每张表的行数，写成 `rowcounts-after.json`，和升级前逐表对比。39–59 号迁移里，会写数据的只有下面这些（10-15 逐个文件核对过）：

| 表 | 迁移 | 允许的变化 |
| --- | --- | --- |
| `users` | 49 | 只改列，行数不变 |
| `system_settings` | 49 | 只允许新增行（注册方式等设置） |
| `review_schedule` | 53 | ① 把「从没学过的章节复习」**标记为归档，不删行**；② 给还没有排程的旧错题**补插**排程。所以行数只能增加，增加的数量 = 升级前「没有 question 排程的错题数」，这个数要先查好。被归档的每一行都必须满足迁移的条件：`repetitions=0`、没有评分、没有已完成的任务、没有学习时段 |
| `study_sessions` | 56 | 只改状态，把同一用户多余的进行中时段关闭；行数不变 |
| `output_evaluations` | 51、57 | 先补归属；无法归属的行会被删除，删除数量看迁移输出。10-15 线上这张表是 0 行 |

   - 允许出现新表。
   - 其他表的行数**必须完全一致**。有不一致就停下，记录下来报告。
5. 跑已有的升级演练测试：`POSTGRES_UPGRADE_REHEARSAL_DATABASE_URL=<15439 的库> python -m pytest -q tests/acceptance/test_postgres_upgrade_rehearsal.py`。
6. **全新安装**：再起一个空的 PostgreSQL 16 库，从零迁移到 59，并跑 `tests/acceptance/test_postgres_release_gate.py`。

升级后的这个库留着，§4 的演练实例要用。

## 4. 7B 演练实例：线上数据副本 + 正式容器（同时验证 O8）

### 4.1 compose

- 项目名用 `maieutor-step7`，这样卷和容器名都和线上的 `mnemox_*`、`mnemox-*-1` 分开。备份脚本只认 `mnemox-db-1`，不会受影响。
- 命令：`docker compose -p maieutor-step7 -f docker-compose.yml -f $OUT/step7.compose.yml …`，**不带** `docker-compose.public.yml`。`--env-file` 用根目录的 `.env`，只读取，不复制到 `$OUT`。这样 `SECRET_KEY` 和线上一致，旧数据里加密的字段才能正常解密。
- `step7.compose.yml` 里要有：
  - `backend` 和 `frontend` 的 `image:` 指向 §2 的 `step7-<sha>` 两个镜像；
  - `frontend` 加 `ports: ["127.0.0.1:18281:80"]`；
  - `backend.environment` 追加以下几项：
    - `PUBLIC_BASE_URL=http://127.0.0.1:18281`，`CORS_ORIGINS=["http://127.0.0.1:18281"]`；
    - `REGISTRATION_MODE=open`；
    - `MCP_ENABLED=true`，用来看授权页；
    - `SMTP_HOST=smtp-sink`、`SMTP_PORT=8025`、`SMTP_SECURITY=none`、`SMTP_FROM=step7@example.test`；
  - 两个新增服务，都只在 compose 内网，**不映射端口**：
    - `fake-llm`：用 step7 后端镜像，只读挂载 `scripts/e2e/fake_openai_server.py`（§4.4）；
    - `smtp-sink`：用 `requirements-dev.txt` 里的 aiosmtpd 起一个收件服务，邮件写到挂载的 `$OUT/mail/`。step7 后端镜像里没有 aiosmtpd，这个服务启动时先 `pip install` 锁文件里的版本。

### 4.2 数据

1. 数据库：在 `maieutor-step7` 的 db 卷里 `pg_restore` §3.1 的备份，然后在这个库上再跑一遍迁移。不要直接搬 15439 那个库，这样还能顺带验证容器里自动迁移的路径。
2. 文件：用只读挂载，把线上三个卷的内容复制到 step7 的卷里，`cp -a` 保留原来的所有者：
   `docker run --rm -v mnemox_uploads:/from:ro -v maieutor-step7_uploads:/to alpine cp -a /from/. /to/`
   `runtime_data`、`chromadb` 同样复制。复制过来的文件仍属于 root，正好用来验证 `backend-volume-init` 能不能把所有者改过来（O8 第 2 点）。`runtime_data` 里有 D4 的删除日志 `account_deletions.jsonl`，要一起复制过来。

### 4.3 后端启动前，先清空 Key（必须做）

在 step7 的库里执行：

```sql
UPDATE ai_provider_settings SET api_key = '';
UPDATE ai_search_settings SET tavily_api_key = '';
```

然后检查：`select count(*) from ai_provider_settings where api_key <> ''` 必须是 0（10-15 线上有 1 条）。没清空就不要启动后端。

### 4.4 假模型 `scripts/e2e/fake_openai_server.py`（新增，放在仓库根目录的 scripts 下，不进镜像）

- 一个 Starlette 服务，提供 OpenAI 兼容的 `GET /v1/models` 和 `POST /v1/chat/completions`，支持流式和非流式。写法参照 `backend/tests/strict_sdk_server.py`：它对参数的检查和真实厂商一样严格，不要放宽。
- 按请求内容返回固定结果，各类请求的应答取自 `tests/e2e/test_learning_loop.py` 里的假模型：
  - 学习评估：`output_evaluate`，85 分，通过；
  - 出 3 道题：`Create exactly THREE`；
  - 判 3 道题：`Assess these three answers`，结果依次是对、部分对、错；
  - 教练聊天：
    - 用户说「出题考我」时，返回一道题；
    - 用户作答后，第一轮调用 `record_practice_result` 工具，第二轮给出以「❌」开头的结论；
    - 用户说「把…加进今天的计划」时，调用 `add_daily_plan_items`。
  - 收到其他请求，返回 422，并记进日志。**跑完检查日志里有没有 422**，有就说明出现了没预料到的模型调用。
- 每个请求都记一行 JSON 到 `$OUT/fake-llm.jsonl`，包含 scenario、模型名、是否带 tools。不记请求正文。

### 4.5 启动后的检查

- `docker compose -p maieutor-step7 exec backend id -u` 输出 `10001`；`backend-volume-init` 正常退出（exit 0）；三个卷里的文件所有者都是 10001。
- 后端 `/health` 正常；`alembic_version` = `20261015_59`。
- `GET http://127.0.0.1:18281/api/system/public-config` 返回 200，里面的版本号等于 `$SHA`。
- 用 `test` 账号上传一份资料、上传一张图片、导出一次数据，三件事都要成功（O8 第 2 点）。

## 5. 7C 自动化脚本（新写或修改）

### 5.1 新增 `frontend/scripts/selftest-learning-loop.mjs`：整站学习循环，中英文各跑一次

- **两种模式：**
  - 默认模式：像 `selftest-english.mjs` 那样，自己起 SQLite 后端、假模型和 Vite，以后可以放进 CI；
  - 演练模式：`MNEMOX_LOOP_BASE_URL=http://127.0.0.1:18281`，只接受 127.0.0.1 的地址，开跑前检查 `public-config` 的版本号等于 `MNEMOX_LOOP_EXPECT_REVISION`。
- **每次运行都新注册一个账号**，不使用 `test` 账号。
- 浏览器宽度：中文跑 1440，英文跑 390。
- **步骤和断言**：每一步截图。凡是反馈界面，都必须找到 `data-feedback="result"`、`"change"`、`"next"` 三个部分，缺一个就失败。

| # | 动作 | 断言 |
| --- | --- | --- |
| 1 | 注册 → 首次引导 → 快速连接，粘贴假模型的地址和 Key | 连接测试通过；教练能回复 |
| 2 | 上传一份 3 章的 Markdown 资料 → 资料页 → 方案面板 → 改一个选项（每周几天或每次时长）→ 确认 | 确认前，接口里查到 Goal 和 Task 都是 0；确认后的任务和预览一致（D1） |
| 3 | 打开今天页 | 第一件事是学习任务，不是复习；`due-count` 为 0（LP1） |
| 4 | 今天页点「开始」 | 资料页定位到对应章节；学习条在计时（F1） |
| 5 | 「学完了，讲给我听」→ 输入讲解 → 评估 | 评估结果有分数和结论；任务完成；学习时段结束（F2、A06） |
| 6 | 「出 3 道题考我」→ 作答 → 提交 | 逐题给出结论；明确点击后错题才进错题本；到期复习数不变（F3、D2） |
| 7 | 专注 1 分钟，用 `page.clock` 推进到自然结束 | 标签页标题变化；总结卡片出现并关联了任务；没有自动开始休息（F5） |
| 8 | 教练：出题考我 → 答错 | 回复第一行是结论；出现「已记录一次练习」；点撤销后显示已撤销（F8） |
| 9 | 教练：把一项加进今天的计划 → 确认草案 | 今天页和计划页都出现这一项（LP2） |
| 10 | 错题复习选「勉强」 | 显示「下次：…」；结束页把这一项算作记住（F4） |
| 11 | 完成今天最后一件任务 | 弹出「今天的任务全部完成」；刷新后不再弹；另开一个浏览器上下文（模拟另一台设备）也不弹（F10、D3） |
| 12 | 用 `page.clock` 推进到第二天 | 今天页显示「昨天的成果」和到期复习（F7） |
| 13 | 用 `page.route` 让今天页的某一个接口返回 503 | 显示可以重试的错误，不显示「今天没有安排」（A08） |

- 英文那一次，每一步都用 `selftest-english.mjs` 的方法检查页面上有没有可见的中文。
- 390 宽度时，检查页面和对话框都没有横向溢出（判断方法和 `selftest-feedback.mjs` 相同）。
- 所有网络请求只能发往 127.0.0.1，发往其他地址就失败。

### 5.2 修改 `selftest-english.mjs`

现在只巡检 7 个路由。补上以下页面：

- `/review`、`/pomodoro`（专注页）、`/wrong-questions`、`/goals`、`/progress`、资料阅读页；
- 设置里的每个分区，以及通知铃铛；
- 方案面板的弹窗、评估弹窗、小测结果页、「今天的任务全部完成」弹窗。

这些弹窗可以借用 §5.1 的数据，通过 URL 或操作把它们打开。

### 5.3 其余脚本

- `selftest-feedback.mjs`：见 §0，在 `$SHA` 上完整跑 14 个场景。
- `selftest-core-loop.mjs`（10-07 写的）：跑一次。如果失败是 D1 等**有意的产品改动**造成的，就改脚本里的断言，**不要为了让脚本通过去改产品**；如果是真 bug，记下来。

### 5.4 全量回归（在 `$SHA` 上，串行）

- 后端：`python -m pytest -q`（SQLite 全量），然后加上 PostgreSQL 的 `tests/acceptance/`。
- 前端：`npm ci && npm run lint && npx tsc --noEmit && npm test && npm run build && npm run i18n:audit`。
- 把通过、跳过、失败的数量都记进检查点文档。和 10-13 的 1242 项相比，跳过的数量变多了，要逐条说明原因。

### 5.5 补全 `backend/tests/e2e/test_learning_loop.py` 的前半段

在现有用例之前，加上以下接口步骤，每一步都断言状态：

1. 注册；
2. 快速连接 AI；
3. 上传资料；
4. 分析资料，得到方案；
5. 预览方案（Goal 和 Task 都是 0）；
6. 确认方案（任务和预览一致）；
7. 今天页的「这一件事」是学习任务；
8. 教练的 `add_daily_plan_items` 草案确认后，生成 Task，并且在今天页和计划页都能看到。

后半段仍然复用现有用例。这个测试已经在 CI 里（`ci.yml:223`）。

## 6. 7D 浏览器检查清单（演练实例，人工加脚本截图）

用 `test` 账号（看真实的旧数据）和一个新注册的账号。宽度 1440 和 390，中文和英文界面都要看。

**原清单保留的部分**，来自上线清单 §6 第 7 步：

- 页面：
  - 登录、首次引导、今天、教练（发一条消息）；
  - 设置 → AI 模型、设置 → 系统、通知铃铛；
  - OAuth 授权页、隐私页（注销和备份的说明要和 D4 一致）。
- 旧代码清理后（账号方案 C5 第 4 条）：
  - 笔记编辑器：输入、贴图、任务勾选、公式、代码高亮；
  - 计划编辑器；
  - 侧栏专注计时：开始以后切换页面；
  - 教练输入框的模型选择。
- 账号：
  - 账号方案 U1.7 最后一段的完整流程：管理员 → 邀请注册 → 重置链接 → 用新密码登录；
  - 修改密码、修改邮箱；
  - 用户管理：390 宽度下是卡片列表；
  - U2 的邮件：去 `$OUT/mail/` 里取链接；
  - U3：导出并下载，注销账号（用新注册的账号）。
- 时间：在 Playwright 里设 `timezoneId`。
  - `Asia/Shanghai`，时间设到 07:30：检查基础审计「T 的验收」第 5 条；
  - `America/New_York`：检查第 6 条。
- 运行基础：
  - O4：无痕窗口打开首页，不弹「已过期」；
  - O5：切到别的标签页 10 分钟，后端日志里没有同步请求；
  - O8：见 §4.5。
- 其他：
  - 浏览器标签页的标题；
  - 老浏览器的本地草稿（P6）：先往 localStorage 写几个 `mnemox_*` 草稿，再打开页面，草稿要还在。

**10-14、10-15 新增**，原清单里没有：

- **方案面板的四个入口**：资料页、目标页的「排计划」、教练对话里的方案卡片、进度页的三个按钮。都要验证「不确认就不会建任务」。在进度页做「重新排期」时，显示旧日期 → 新日期。
- **学习条、评估弹窗、章节小测**：逐题结果和刷新后草稿还在；专注总结卡片；「今天的任务全部完成」；复习提醒「晚点提醒」；教练练习记录和撤销。
- **`test` 账号的旧数据**：
  - 旧资料、旧对话、旧目标都能正常打开；
  - 旧章节没有大纲时，资料页给出明确提示；
  - 掌握度显示「待验证」，不显示编造的百分比（D5）；
  - 被 53 号迁移归档的复习，不再出现在今天页。
- **A08**：让「今天」页的一个接口失败，显示可以重试的错误。

## 7. 7E 账号删除和 D4 演练（在 step7 实例上）

对应账号方案 U3.5 第 6–8 条。

1. 新注册账号 A，调用 `POST /api/system/demo-seed` 填充数据。记录每张表里每个用户的行数。
2. 注销 A。确认 A 在每张归属表里都是 0 行，其他用户（包括 `test` 和另外两个真实用户）**的行数完全不变**，A 的上传目录也不在了。
3. D4 恢复：
   - 把注销前导出的备份恢复到另一个临时库；
   - **在对外提供服务之前**，执行 `python -m app.cli.accounts reapply-deletions`，删除日志用 step7 的；
   - 确认 A 不在了，其他用户不变；
   - 再新建一个用户，让它的 user_id 和 A 相同、但 `created_at` 不同，确认它不会被误删。
4. 备份按日龄过期：在 `$OUT/backups-sim/` 里放几个伪造创建时间的备份文件，执行 `scripts/prune_backups.sh "$(realpath $OUT)/backups-sim" 14 14`。脚本只接受绝对路径，参数依次是目录、保留份数、最长天数。确认超过 14 天的被删掉，没超过的留下，不相关的文件不受影响。**不要对 `/var/backups/mnemox` 执行**。线上的清理定时器在第 9 步安装。

## 8. 通过标准、交付物和清理

**通过标准**（任何一条不满足，第 7 步就不算完成）：

- §3：没有漂移；行数对比只有允许的那些变化；升级测试和全新安装都通过。
- §4.5 的每一项都满足。
- §5：四个浏览器脚本都通过，中英文都跑过；全量回归 0 失败。
- §6、§7：每一项都有截图或命令输出作为证据。
- `fake-llm.jsonl` 里没有 422。整个过程中没有发往外部地址的请求，脚本有拦截日志可以证明。

**交付物：**

- `docs/updates/2026/2026-10-xx_step7-checkpoint.md`，写清楚：
  - `$SHA`；
  - 每条命令；
  - 迁移的输出和行数对比；
  - 脚本结果和测试数量；
  - 发现的问题和修复它的提交号。
- 脚本：`selftest-learning-loop.mjs`、`fake_openai_server.py`、修改过的 `selftest-english.mjs` 和 `test_learning_loop.py`，各自单独提交。

**清理：**

```bash
docker compose -p maieutor-step7 down -v
# 再删掉 15439 那个临时 PostgreSQL 容器
```

`$OUT` 里的数据库副本、复制出来的文件和截图都删掉，只保留 `results.json`、`fake-llm.jsonl` 和行数对比文件。

## 9. 不在第 7 步做的事

- 真实 Key 回归：第 8 步。
- 部署、Caddy、线上卷改所有者、线上备份清理定时器、`promote` 管理员：第 9 步。
- 推送新仓库：第 10 步。

第 9、10 步都要先得到用户的明确同意。
