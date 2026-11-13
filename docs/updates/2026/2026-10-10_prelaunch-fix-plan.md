# 2026-10-10 上线前问题清单与修复方案

状态：**A–O、Q0、S 已在本地提交（`9fbdcfc` 及之前），都还没有上线。剩下的工作见 §6（10-13）。**
- 第一版 10-10 上午（检查结果）；第二版 10-10 下午（写入用户决定，细化联网和模型参数方案）。
- 10-13：用户确定新仓库为 `wlohf/Maieutor`、用 deploy key 推送、DNS 由用户自己加、错题自动检测改为待确认（见 §5）；新增 §6 剩余工作清单。
- 10-13 晚些时候：用户决定旧代码清理和完整的账号体系都在上线前做，**推广推迟**到 §6 全部完成以后（§6 插入第 1.5、6.1–6.3 步）。
- 第三版 10-11：项目改名为 **启问 · Maieutor**（新增 P）；许可证一度改为 AGPL-3.0，当天用户**最终定回 MIT**（见 O）；D 第 2–4 步、§4、§5 同步更新。同日新增：Q（从零安装和新账号的验收发现）、R（推广素材与 README 首屏）、A 的前端设计（粘贴即用）、§3.4 学习方法库、§3.5 一页纸背单词。
- 实施方式：按 §4 的顺序逐项做；每项先对照本文核实代码，再动手。
- 部署：照旧备份数据库、固定镜像版本、保留回滚。

## 0. 背景

**检查方式**
- 后端全量测试 `1079 passed, 55 skipped`；前端类型检查、lint、478 项测试全部通过。
- 用线上镜像加线上数据副本，在本机起了一个隔离实例，注册全新账号，在浏览器里走了桌面和手机（390px）两种尺寸。
- 核对了线上配置、响应头和运维状态。

**线上状态**：10-10 01:40（UTC）线上被直接用 `docker compose up --build` 重建过（镜像 `:latest`，版本标签 "unknown"）。核对后代码与 `e95d5e1` 一致，没有带来回退，但绕过了固定版本的部署流程。

**定位（用户 10-10 确认）**
- 以开源、自部署为主，用户量不大；
- 许可证：**MIT**（10-11 最终决定，见 O）；
- 项目名：**启问 · Maieutor**，口号「不替你学，教你会学」（10-11 定，见 P）；
- 用户**自带 API Key**，服务器不提供 Key；
- 引导用户去作者的中转站 YunRelay：`https://api.xyleisure.site/`。

## 1. 决定摘要

| # | 问题 | 决定 | 优先级 |
| --- | --- | --- | --- |
| A | 新用户没配 AI，第一条消息就失败，看不到原因 | 首次登录加「连接 AI」引导；AI 设置页加中转站卡片（YunRelay） | P0 |
| B | 限流太紧，一个人正常使用都会被拦 | 改为登录后按用户计数，`/me` 不再算登录类请求 | P0 |
| C | 容器不会自动重启、没有自动备份、日志不限大小 | 改仓库默认配置（开源自部署都受益） | P1 |
| D | GitHub 历史里有两把 Key | 两把都是第三方中转站的，不在你的中转站；删掉仓库用干净历史重新发布 | P0 |
| E | 联网 | 去掉对话框的「联网」开关；默认开启；**是否搜索由 AI 自己判断** | P1 |
| F | 模型参数和默认模型 | **按模型决定是否发送 temperature 等参数**（重点）；不再写死旧型号；输出上限和截断提示；修 Claude 流式报错 | P0 |
| G | 新用户界面上的干扰和误导 | 修 | P1 |
| H | 「本地优先 / 保存在本地」等文案 | 不再写数据存放位置；部署不支持的功能就隐藏 | P1 |
| I | 账号体系（忘记密码等）、手机端 | 以后再做 | 后续 |
| J | 隐私说明 | 加一页，简短；不留联系方式，联系入口是中转站卡片和交流群（群号待定） | P1 |
| K | 前端没有错误兜底（白屏） | 做 | P1 |
| L | 服务器按 UTC 算「今天」 | 按用户时区（思路已认可） | 上线后 |
| M | 学习报告免责说明太多 | 精简 | P2 |
| N | 首屏体积、缓存头、旧代码等 | 上线后 | P2 |
| O | 许可证 | **MIT**（10-11 最终决定；中间一度改为 AGPL，已撤回） | P1（随 D 一起） |
| P | 项目名 Mnemox 撞名多，也体现不出「教练」 | 改名 **启问 · Maieutor**；只改用户看得到的名字，内部标识不动 | P0（推广前） |
| Q | 全新安装验收发现：CI 首推会全红、README 让人往 `.env` 填没用的 Key、英文界面、10-10 遗留 5 项 | 修，详见 Q | P0（推广前） |
| R | 推广素材：README 首屏、英文 README、动图 | 按 R 做；不送试用额度 | P0（推广当天） |
| S | 教练对话的多轮记忆、按需工具调用、模型适配层（10-12 新增） | 摘要改由 AI 提炼；历史从数据库读；跨对话记忆；模型自己调工具查数据，最多 30 轮；写入工具出草案；上下文默认 258k、到 80% 自动压缩，输出默认 128k。方案见 `2026-10-12_coach-memory-tools-plan.md` | P0（推广前，用户 10-12 决定） |

## 2. 逐项说明

### A. 首次使用的 AI 引导（P0）

**现状**
- 登录用户永远不会用到服务器上的 Key（`backend/app/ai/factory.py`：`user_id` 不为空时直接抛出「请先在 AI 设置中配置自己的提供商和 API Key」）。这符合「自带 Key」的决定，不改。
- 新账号预置的 5 个供应商都没有 Key。第一条消息 `POST /api/chat/send` 返回 500，界面只显示：
  > 这次回复未能生成正文。未完成的回复 · 已保留收到的内容，可以重新生成。

  真正的原因只在几秒就消失的提示里，而且写的是「请**重新**填写」，也没有去设置的入口。
- 不配 AI 也能用的：「用示例数据体验一遍」、复习、记忆卡、专注、计划（已验证）。

**方案**
1. **首次登录引导**：在 `frontend/src/features/onboarding/OnboardingDialog.tsx` 加一步「连接 AI」，三个选项：
   - **我有 Key**：选供应商 → 粘贴 Key → 验证连接 → 拉取该 Key 可用的模型列表 → 选一个设为默认。复用 `/api/ai-settings/probe/test` 和 `/probe/models`。
   - **去 YunRelay 获取**：打开中转站，拿到 Key 后回来用「一键填入」（见第 3 点）。
   - **先跳过**：继续用示例数据、复习、专注等不需要 AI 的功能。
2. **没配 AI 时不让用户「发出去才失败」**：
   - 教练对话页和小球的快捷对话检测到没有可用供应商时，输入框上方显示「还没连接 AI · 去设置」。
   - 万一发出去失败，聊天里显示「需要先连接 AI」卡片和「去设置」按钮，不再显示「已保留收到的内容，可以重新生成」。
   - 后端给这类错误返回明确的错误码（例如 `ai_not_configured`，HTTP 400/409 而不是 500），前端按错误码渲染；「重新填写」改为「填写」。
3. **AI 设置页的中转站卡片**：在「AI 模型」页顶部放一张卡片：
   - 「去 YunRelay 获取 Key」，链接 `https://api.xyleisure.site/`；
   - 「一键填入」：新建一个供应商，自动填好 Base URL `https://api.xyleisure.site/v1`，用户只需粘贴 Key，然后拉取模型列表选择；
   - 交流群入口（群号待定，见 J）。
4. **卡片做成部署配置**：链接、名称、Base URL、群号都放进部署配置，例如 `AI_SETUP_GUIDE_URL`、`AI_SETUP_GUIDE_NAME`、`AI_SETUP_GUIDE_BASE_URL`、`COMMUNITY_GROUP_TEXT`。没配置就不显示，别人自部署时不会出现你的中转站；你的线上实例配上即可。
5. **中转站的接入协议实施时实测**：YunRelay（sub2api）同时提供 `/v1/chat/completions`、`/v1/responses`、`/v1/messages`（无 Key 时都返回 401，确认存在）。需要用一把测试 Key 实测三件事，再决定「一键填入」默认用哪种协议：
   - 模型列表能不能拉到；
   - 流式回复是否正常；
   - 工具调用（E 的联网要用）是否支持。

   推荐顺序：先试 Chat Completions，这个协议对 GPT、Claude、DeepSeek 通用。
6. 顺带检查：错题检测、记忆提炼、阶段性理解等后台功能在没有 AI 时要安静降级，不报错、不弹窗。

**验收**
- 新账号注册后，能在引导里完成「填 Key → 选模型 → 发出第一条消息并得到回复」。
- 跳过引导后发消息，看到的是「去设置」卡片。
- 没有配置引导项的部署里，不出现中转站卡片。

#### A 的前端设计（10-11 补充：做成「粘贴即用」）

**目标**：用户只做一件事，就是粘贴 Key。识别供应商、验证连接、选模型都自动完成。上面第 1 点里的「选供应商」步骤由自动识别代替，识别不出来时才让用户手选。

**1. 一个面板，三处复用**：新建组件 `ConnectAIPanel`，用在三个地方：
- 首次引导的第一步；
- 教练页「还没连接 AI」时弹出的对话框；
- 设置 → AI 模型顶部的「粘贴 Key 添加」。

不再各写一套。

**2. 面板内容（从上到下）**
- 标题「先连上一个 AI」；说明「启问用你自己的 Key 调用模型，Key 加密保存。」
- 一个大输入框，占位文字「粘贴 API Key」。下面有一个折叠的「高级」，里面只有一项 Base URL，用中转站时才需要填。
- 输入框下方是一行进度。粘贴后自动开始，不需要再点按钮。每一步完成就打一个勾：
  > ✓ 识别为 Anthropic　✓ 连接成功　✓ 找到 23 个模型，已选推荐：claude-sonnet-5（可更换）
- 成功后显示主按钮「完成，问教练第一个问题」。点击后跳到教练页，输入框里预填一句示例问题（例如「我想在 4 周内学完线性代数，帮我定个计划」），**不自动发送**。
- 面板底部有三个次要入口（小号文字按钮，横排）：
  - 「没有 Key？去 {AI_SETUP_GUIDE_NAME} 获取」：只在部署配置了时显示，链接到 YunRelay，并带上「一键填入」它的 Base URL；
  - 「我主要在 ChatGPT 里学（不需要 Key）」：展开连接 ChatGPT 的三步说明，MCP 地址可以一键复制；
  - 「先跳过」。
- **不出现的东西**：协议、temperature、上下文长度等参数，都放在 设置 → AI 模型 → 高级。

**3. 按 Key 前缀自动识别（规则放在后端，实施时以各家官方文档为准）**

| Key 前缀 | 识别为 | 协议 |
| --- | --- | --- |
| `sk-ant-` | Anthropic | Messages |
| `sk-or-` | OpenRouter | Chat Completions |
| `AIza` | Google Gemini | Gemini |
| `gsk_` | Groq | Chat Completions |
| `xai-` | xAI | Chat Completions |
| `sk-proj-` | OpenAI | Responses |
| 其他 `sk-` | 按顺序探测：部署配置的中转站（如果有）→ OpenAI → DeepSeek → 通义千问，用第一个 `/models` 能通的 | — |
| 填了 Base URL | 直接用它，按 Chat Completions 探测；不通再试 Messages、Responses | — |

都识别不出来时，进度行显示「没认出这是哪家的 Key」，并展开供应商下拉，让用户手选。

**4. 失败时一句人话加一个下一步**（复用 F4 的错误解析）
- Key 无效：「这个 Key 无效，检查一下是否复制完整」；
- 余额不足：「Key 有效，但账户余额不足」；
- 网络不通：「连不上 {host}。如果你用中转站，请在“高级”里填 Base URL」；
- 拉不到模型列表：显示一个模型名输入框，让用户手动填。

**5. 选哪个模型**：用 F2 的推荐列表。列表里一个都没有命中时，选第一个聊天模型（排除 embedding、图像、语音模型）。用户可以在下拉里改。

**6. 后端**：新增 `POST /api/ai-settings/quick-connect`，参数 `{api_key, base_url?}`。
- 在一次请求里完成：识别 → 创建供应商 → 验证连接 → 拉取模型 → 选推荐 → 设为默认；
- 返回每一步的结果，前端按结果画进度行；
- 返回内容里永远不回显 Key；
- 识别规则和探测顺序只放在后端，前端不重复写一份。

**7. 没连接时的教练页**：输入框上方显示一条细横幅「还没连接 AI」，右侧按钮「粘贴 Key 连接」。点击后弹出 `ConnectAIPanel` 对话框，不离开当前页面；连好后横幅消失，用户刚输入的内容保留。

**补充验收**
- 粘贴一把有效的 Key 后，不再点任何按钮，10 秒内出现三个勾。
- 从粘贴到收到第一条回复，只需要点两次：「完成」和「发送」。

### B. 限流（P0）

**2026-10-11 实施状态：** 代码已实现：登录注册独立限流、签名账号桶、429 保护；专项测试通过；尚未部署。


**这是什么**：后端自带的防刷机制，按 **IP** 计数（`backend/app/middleware/security.py` 的 `RateLimitMiddleware`，2026-05 的安全加固加入，提交 `673384e`）。它不针对账号，也没有单独配置过。
- 生产模式下自动开启：`ENVIRONMENT=production`，或者只要设置了 `DB_PASSWORD` 也算（所以用 Docker 自部署的人都会开启）。
- 普通接口：同一 IP 每分钟最多 120 次请求。
- `/api/auth/*`（登录、注册，**也包括检查登录状态的 `/me`**）：同一 IP 每分钟最多 10 次。

**问题**
- 完整打开一个页面会发 23–27 个请求，所以**哪怕只有一个人用**，一分钟刷新 5 次左右就会被拦。
- 被拦后页面显示「资料没能加载，确认本地学习服务已经启动」；如果被拦的是 `/me`，用户会直接被踢回登录页。
- 校园网、公司网络、手机网络下多人共用一个 IP，会更早触发。

**方案**
1. 严格的每分钟 10 次只用于真正的登录类接口：登录、注册、OAuth token。`/me` 移出去。
2. 已登录的请求按**用户**计数，额度调高（例如每分钟 600 次）；未登录的请求仍按 IP 计数。
3. 前端：`/me` 返回 429 时不要当成「已退出登录」；后台同步遇到 429 时退避重试。
4. （以后）把页面外壳的多个计数请求合并成一个，减少每次打开页面的请求数。

**验收**
- 同一账号一分钟内连续刷新 10 次，不出现 429，也不会被踢回登录页。
- 连续输错密码仍会被锁定。

### C. 运维兜底（P1）

**2026-10-11 实施状态：** 仓库配置、备份及保留脚本已就绪；实际 systemd 激活与恢复演练留待审批部署时完成。


改在仓库默认配置里，每个自部署的人都受益：
1. `docker-compose.yml` 给 db / backend / frontend 加 `restart: unless-stopped`。现在是不自动重启：进程崩溃或 Docker 重启后，网站会一直挂着。
2. 日志加大小上限（`json-file` 的 `max-size` / `max-file`）。
3. 提供 `scripts/backup_db.sh` 和一段文档：按天 `pg_dump`，保留 N 份。你自己的服务器加一个 systemd 定时器。
4. 以后部署一律走固定版本，不再直接 `up --build`（见 §0）。

### D. GitHub 上泄露的 Key 与重新发布仓库（P0）

**2026-10-11 实施状态：** 本地代码/配置清理与密钥扫描 CI 已准备；**历史密钥吊销、GitHub 仓库删除重建、新无历史推送均未执行，必须由用户确认**。


**这两把 Key 不是你中转站的**
- 第一把在 `de74f57` 和 `12347c6` 的 `快速配置说明.txt` 里。属于第三方中转站 `api.224442.xyz`（模型 glm-4.7）。从这台服务器连不上这个站点（超时），无法验证是否还有效。
- 第二把在 `897f1c9` 的 `SETUP.md` 等文件里（只在 `archive/vk-2ba2-2026-02-09` 分支）。属于第三方中转站 `wzw.pp.ua`（Claude）。实测返回 401，**已经失效**。
- 两把在你的 YunRelay 上都是 401，所以你的中转站上**没有可删的 Key**。
- 唯一要你做的：如果你在 `224442.xyz` 上还有账号，登录后台把那把 Key 删掉；没有账号就不用管。
- 本机查看命令（会打印出 Key 本身，只在本机看）：`git log --all -G 'sk-[A-Za-z0-9_-]{24,}' --oneline`。

**仓库：删掉重建（用户选择「哪种方便用哪种」）**

理由：
- 仓库 0 star、0 fork、0 关注、0 个 issue；
- 看板用的是另一个私有仓库 `wlohf/menmox`，删 Mnemox 不影响看板；
- 删掉重建最彻底，也最省事。用 `git filter-repo` 改写历史要处理 21 个分支、13 个标签，GitHub 上旧提交的缓存还可能要找客服清除。

步骤：
1. **发布前清理工作区**：
   - 取消跟踪 `.claude/settings.local.json`、`.mcp.json`、`oh-my-opencode.json`、`tools/fast-search-mcp/`（个人工具配置，含本机路径），并加入 `.gitignore`；
   - `.GitHubBoard/`（里面有 token）加入 `.gitignore`；
   - `backend/generate_showcase_report.py`、`backend/seed_data.py` 里写死的 `E:/xyleisure/...` 路径改成相对路径或环境变量；
   - `docs/updates/2026/2026-10-07_core-beta-release.md` 里的本机路径改成相对描述；
   - 再跑一遍密钥扫描：当前代码里没有 `sk-` Key、测试账号密码、邮箱和服务器 IP（已扫）。
2. **改名**（见 P）、**许可证用 MIT**（见 O），和清理一起提交。
3. **新仓库（10-11 更新，替代「删掉后新建同名仓库」）**：用户在 GitHub 网页上新建一个**空的私有仓库**，名称见 P5。
   - 「Choose a license」选 **No license**，README、.gitignore 都不勾。仓库里必须一个提交都没有，否则第 4 步的推送会因为历史对不上被拒绝。
   - 许可证由仓库里的 `LICENSE` 文件决定，GitHub 会自动识别，不需要在网页上设置。
   - 这台机器没有装 `gh`，也没有推送凭据。**推送方式（10-13 用户决定）：deploy key**。在服务器上生成一对 SSH 密钥，用户把公钥加到新仓库的 Settings → Deploy keys，并勾选 Allow write access，用完可删。
4. 用当前 main 生成一个**没有历史的初始提交**（orphan），只推送这一个 main 分支到新仓库；旧的 `agent/*`、`archive/*`、`backup/*` 分支和旧标签都不再推送。本地仓库的完整历史保留不动，以后照常开发。
   - 私有状态下检查：仓库主页右侧显示「MIT license」；gitleaks 扫描干净；第 1 步清单里的个人文件都不在。
   - **推广当天**由用户在 Settings → Danger Zone → Change visibility 改为 Public。公开后所有提交都能被人看到和克隆，所以推上去的那个提交本身必须是干净的。
   - 新仓库公开后，删除旧的 `wlohf/Mnemox`，它的历史里有那两把 Key。删之前确认 P5 已经把更新清单地址指向新仓库。
5. CI 里加密钥扫描（例如 gitleaks），防止以后再把 Key 提交进去。

### E. 联网搜索：默认开启，由 AI 自己判断（P1）

**2026-10-11 实施状态：** 三协议按需工具调用、全局权限和前端改动已实现；专项测试通过。新增 Alembic 迁移，真实 API Key 端到端验收、迁移副本演练和部署待确认。


**决定**：去掉对话框里的「联网」开关；联网默认开启；**每条消息要不要搜，由模型自己判断**（工具调用），不再按关键词或开关强制。

**现状**
- 对话框的「联网」开关默认开着（`frontend/src/features/coach/Composer.tsx`），请求里带 `web_search_enabled`。
- 设置里的「允许联网搜索」只控制 Tavily，DuckDuckGo / Bing 兜底照样会搜（`backend/app/services/web_search.py` 的 `search_web`）。
- 不同协议现在的做法不一样（`backend/app/routers/chat.py` 约 1470–1530 行，`backend/app/ai/openai_provider.py`、`protocol_adapters.py`）：
  - **Chat Completions**（DeepSeek、通义、中转站等）：已经有「把 `web_search` 函数工具交给模型、由 Mnemox 本地执行搜索」的实现（`_chat_stream_with_local_web_search`），但有两个问题：
    - 消息里出现「当前、最近、版本、更新、现在」等词就**强制搜索**（`_should_force_local_web_search`），学习类问题很容易误触发；
    - 模型不搜的时候，回复也要等整段生成完才一次性出来，没有逐字流式。
  - **Responses**（官方 OpenAI）：用 OpenAI 自带的搜索工具，按次另外收费，费用算在用户自己的 Key 上；同样有关键词强制搜索。
  - **Messages**（Claude）和 Gemini：不支持工具调用（`MessagesAdapter.supports_tool_calling()` 返回 False），只能每条消息都先搜一遍网页，把结果塞进提示词。
- 本地搜索工具没有使用用户在设置里填的 Tavily Key（`_run_local_web_search_tool` 直接调用 `search_web(query, limit)`）。
- 搜索来源只在「每条都搜」那条路径里推送给前端；走工具调用时，界面看不到来源卡片。

**方案**
1. **前端**：删除「联网」开关和对应的 `localStorage` 项；小球快捷对话同样处理；有搜索发生时，在回答上方显示「正在搜索…」和来源列表。
2. **设置**：把总开关和 Tavily 设置分开。总开关「允许教练联网搜索」默认**开**，关掉后任何搜索都不发生。Tavily Key 只决定用哪个搜索服务：有 Key 用 Tavily，没有就用 DuckDuckGo / Bing。现有的 `enabled` 字段语义要调整，可能需要一次数据迁移（实施时定）。
3. **统一成「工具调用、模型自己决定」**：
   - **Chat Completions**：每条消息都带上 `web_search` 函数工具，`tool_choice: "auto"`。删除关键词强制。模型不调用工具时，**边生成边推送**，不再等整段。最多 3 轮搜索。
   - **Responses**：默认也用 Mnemox 自己的 `web_search` 函数工具（不额外收费）。OpenAI 自带搜索保留为设置里的可选项，并注明「按次计费，计入你的 Key」。
   - **Messages（Claude）**：给 `MessagesAdapter` 补上 Anthropic 的工具调用（客户端 `web_search` 工具，流式解析 `tool_use`，回传 `tool_result`），搜索由 Mnemox 本地执行。不用 Anthropic 自带的搜索工具，因为它按次收费，经中转站也不一定可用。
   - **Gemini**：现在的实现把对话拼成一段文本，接工具调用的改动较大。这一期先**不联网**（不再每条都搜），以后再补。经中转站用 Gemini 的，走 Chat Completions，照样能联网。
   - 端点不支持工具调用时（报错能识别出来）：记住这个供应商和模型，之后**不搜**，不退回「每条都搜」。
4. **后端统一**：
   - 本地搜索工具使用用户的搜索设置（含 Tavily Key）；
   - 搜索结果仍标注为「不可信外部内容」（现有提示词保留）；
   - 工具执行时通过回调把来源推送给前端（复用现有的 `web_search_results` 事件）。
5. **费用和时延**：
   - 每条消息多带一个工具定义，约 100 个 token；
   - 真正搜索时多一次模型调用加搜索耗时（约 1–8 秒）；
   - 不搜索时与普通对话相同。
6. **以后**：可以把「要不要搜」交给 Jev 来判断（§3.1），适用于不支持工具调用的模型。

**验收**
- 问「费曼学习法是什么」不触发搜索，并且逐字流式输出。
- 问「今天的新闻」「某软件最新版本」会搜索，回答带来源。
- 设置里关掉总开关后，任何搜索都不发生。
- Chat Completions、Responses、Claude 三种协议各有测试覆盖。

### F. 模型参数与默认模型（P0，用户要求重点改）

#### F1. 按模型决定是否发送 temperature 等参数

实施状态：**代码已完成，已通过专项测试；全量回归验收中，尚未部署**（详见 `2026-10-10_ai-request-parameter-compatibility.md`）。

**为什么必须改**：Mnemox 每次请求都会发 `temperature`；Chat Completions 还会发 `max_tokens`。现在的新模型对这两个参数的要求变了：

| 模型 | temperature / top_p | 输出上限参数 | 依据 |
| --- | --- | --- | --- |
| Claude Opus 4.7、4.8、Opus 5、Opus 5.5、Sonnet 5、Fable 5 / 5.1 | **不接受**，带了直接 400（Sonnet 5 不接受非默认值） | `max_tokens`（必填） | Anthropic 官方迁移文档 |
| Claude Opus 4.6、Sonnet 4.6、Haiku 4.5 及更早 | 接受（temperature 和 top_p 只能二选一） | `max_tokens` | 同上 |
| OpenAI o1 / o3 / o4 系列、gpt-5 全系 | **不接受**自定义值（gpt-5-chat 只接受默认值 1） | Chat Completions 要用 `max_completion_tokens`，不能用 `max_tokens`；Responses 用 `max_output_tokens` | OpenAI 社区与多家 SDK 的兼容说明 |
| gpt-4o、gpt-4.1 等非推理模型 | 接受 | `max_tokens` 或 `max_completion_tokens` | — |
| Gemini 3 系列 | 接受，但 Google **强烈建议保持默认 1.0**（调低可能循环、推理变差） | `max_output_tokens` | Gemini 3 开发者指南 |
| DeepSeek、通义千问、其他 OpenAI 兼容模型 | 接受 | `max_tokens` | — |

**直接后果**
- 用户选 Claude 现行旗舰（Opus 5、Sonnet 5 等）或 gpt-5、o 系列：**每次对话都 400**。
- 连「验证连接」也会失败：`backend/app/routers/ai_settings.py` 约 731 行和 1044 行的测试请求带了 `temperature=0.0`。也就是说 A 的引导里，「验证连接」这一步用最新模型时必然失败。

**中转站不会帮你挡掉这个错误**：YunRelay（sub2api）只在把请求转成 OpenAI 推理模型格式时，对 `gpt-5*` 去掉 temperature（`pkg/apicompat/anthropic_to_responses.go` 的 `isReasoningModel`）。走 Claude 通道时，客户端传什么它就转什么（`service/gateway_claude_oauth_body.go`）。所以 Mnemox 必须自己处理。

**涉及的代码（实际把参数写进请求的地方，一共 13 处）**

| 文件 | 行（约） | 函数 |
| --- | --- | --- |
| `backend/app/ai/claude_provider.py` | 120 | `chat` |
| 同上 | 160 | `chat_stream` |
| `backend/app/ai/gemini_provider.py` | 60 | `_chat_config`（`chat` 用） |
| 同上 | 107 | `chat_stream`（单独写了一份配置） |
| `backend/app/ai/openai_provider.py` | 133 | `chat_structured`（Chat Completions，结构化输出） |
| 同上 | 548 | `_collect_responses_tool_stream` |
| 同上 | 618 | `_stream_responses_content` |
| 同上 | 643 | `_stream_responses_hosted_web_search` |
| 同上 | 713 | `_collect_chat_completion_tool_stream` |
| 同上 | 743 | `_stream_chat_completion_content` |
| 同上 | 774 | `chat` |
| 同上 | 809 | `chat_stream` |
| `backend/app/ai/protocol_adapters.py` | 97 | `ResponsesAdapter.chat` |

另外有 26 处业务代码传入了具体的温度值（0.0–0.8），例如摘要、出卡、计划、激励语录、连接测试。**这些不用改**：它们表达的是「希望多稳定 / 多发散」，由新的参数规则决定最终发不发。

**方案**
1. **新增一个统一的参数规则模块**（暂定 `backend/app/ai/request_params.py`），输入协议、模型名、希望的温度、输出上限，输出最终要发送的参数：
   - **不发温度**：Claude 4.7 及以后（包括 5.x、Fable、Mythos）；OpenAI 推理模型（`o1`、`o3`、`o4`、`gpt-5` 开头）；Gemini 3 及以后（保持默认）。
   - **照常发温度**：其余模型。
   - **模型名识别要宽松**：中转站常给模型名加前缀或后缀，例如 `anthropic/claude-opus-4-7`、`claude-opus-4-6-thinking`、`gpt-5.1-codex`、带 `[1m]` 的名字，按包含关系和版本号判断。
   - **输出上限参数**：Chat Completions 对 OpenAI 推理模型改用 `max_completion_tokens`，其他保持 `max_tokens`（DeepSeek、通义、vLLM 等兼容服务只认 `max_tokens`）。
   - 以后新模型出来只需要改这一个模块。
2. **13 处调用全部改成用这个模块拼参数**，不再各自写 `temperature=temperature`。
3. **自动兜底，防止规则没覆盖到的新模型**：请求返回 400，且错误信息指向某个参数不被支持（例如 `temperature`、`top_p`、`max_tokens`，或 "Unsupported parameter"、"not supported with this model" 等字样）时：
   - 去掉这个参数（或把 `max_tokens` 换成 `max_completion_tokens`），**自动重试一次**；
   - 把「这个 Base URL + 模型不支持该参数」记在进程内缓存里，之后的请求直接不发；
   - 只在还没输出任何内容之前重试（400 都发生在开始阶段），不会重复输出；
   - 日志记一条，便于以后把这个模型补进规则。
4. **测试**：
   - 规则模块按上表逐个模型断言；
   - 4 种协议各断言一次实际发出的请求体：新 Claude、gpt-5、o4-mini 不带 temperature；DeepSeek、gpt-4o、Claude Haiku 4.5 带 temperature；
   - 模拟一个「Unsupported parameter: temperature」的 400，确认会去掉参数重试一次，并记住这个模型；
   - 用 `claude-opus-5` 和 `gpt-5` 跑一遍「验证连接」的测试；
   - 更新现有断言了 temperature 的测试：`test_provider_protocol_adapters.py`、`test_openai_provider_web_search.py` 等。

#### F2. 不再写死旧型号的默认模型

实施状态：**代码已完成，已通过专项测试；全量回归验收中，尚未部署**。新账号预置模型清空；已有账号不改；原有模型搜索与手动输入继续使用，新增按实际模型列表标注的推荐项。

**现状**：新账号预置的默认模型在 `backend/app/routers/ai_settings.py` 约 480–515 行和 `config.py` 里：

| 供应商 | 默认模型 | 状态 |
| --- | --- | --- |
| DeepSeek | `deepseek-chat` | 据多方报道，DeepSeek 已于 2026-07-24 停用这个旧别名（现为 V4 系列名称） |
| OpenAI | `gpt-4` | 旧型号且贵 |
| Claude | `claude-sonnet-4-20250514` | 上一代 |
| Gemini | `gemini-1.5-flash` | 已下线 |
| 通义千问 | `qwen-turbo` | 旧型号 |

**方案**
1. 预置供应商时**不带模型**。用户填好 Key 后拉取该 Key 能用的模型列表，再选择（和 A 的引导合在一起）。拉不到列表时（有些中转站不提供）允许手动输入。
2. 另外维护一个小的「推荐模型」列表，集中放在一处配置里，在选择列表里标「推荐」。具体型号在**实施当天**用各家 `/models` 接口和官方文档确认，不写死在本文档里。Claude 方面可参考 Anthropic 当前在售的 `claude-opus-5`、`claude-sonnet-5`、`claude-haiku-4-5`。
3. 已有账号里存着的旧默认模型不自动改。用户使用时如果报「模型不存在」，提示语引导他去重新选择。

#### F3. 输出上限与「被截断」提示

实施状态：**代码已完成，已通过专项测试；全量回归验收中，尚未部署**。推理模型未显式设置时上限 16000；流式/非流式截断提示已接入。

- 现在默认输出上限只有 4096（`backend/app/ai/base.py` 第 24 行）。新一代模型会先「思考」再回答，思考也计入这个上限：
  - Claude Opus 5 默认开启思考；
  - OpenAI 推理模型的推理 token 也算在输出上限里；
  - DeepSeek V4 有思考模式。

  结果是回答可能被截断，甚至是空的。
- **方案**：
  - 对会思考的模型，用户没有自己设置上限时，默认提高（例如 16000）；
  - 识别「被截断」的结束原因（Claude `stop_reason: max_tokens`、OpenAI `finish_reason: length` 或 `incomplete`），在回答末尾提示「回答被截断，可以说"继续"」；
  - Claude Opus 5 默认不返回思考内容，首字前会停顿较久，界面显示「思考中…」。

#### F4. Claude 流式出错时看不到原因

实施状态：**代码已完成，已通过专项测试；全量回归验收中，尚未部署**。流式失败先读取响应体，错误解析安全降级。

- `backend/app/ai/claude_provider.py` 第 174 行在流式响应上直接 `raise_for_status()`。随后 `backend/app/utils/ai_errors.py` 的 `_extract_error_message` 去读一个还没读出的流式响应，抛出 `httpx.ResponseNotRead`（已复现）。Key 错、额度用完、模型名错、上面的 temperature 400，最后用户都只看到「连接中断」。
- **方案**：
  - 出错时先 `await response.aread()` 读出响应体，再抛出；
  - `_extract_error_message` 读不到正文时安全降级，不能自己再报错；
  - 补一个用「未读出的流式 400」复现的测试。

### G. 新用户界面上的干扰（P1）

**2026-10-11 实施状态：** 代码已修改：无数据通知、候选列表和今天页；专项测试通过，浏览器新账号体验待验证。


都是在全新账号上实际看到的：
1. **无意义的进度提醒**：注册几分钟后铃铛里就有一条「进度提醒：再完成一个专注块会更稳 —— 你已启动学习，建议补 1 个专注块并处理到期复习」，可这个用户什么都没做（模板在 `backend/app/routers/interventions.py`）。改为：没有任何学习记录时，或账号的前几天，不生成这类提醒；文案按真实状态生成。
2. **「洞察」一注册就出现并带红点「1」**，点进「长期记忆」却显示待确认 0。原因是注册时生成的系统内部记忆 `agent_learning_profile`（状态 staged）被 `/api/agent/memory/candidates` 返回，侧栏把它算作「有数据」和「待确认」（`frontend/src/app/shell/Sidebar.tsx`）。改为：后端的候选列表排除系统内部记忆。
3. **今天页文案**：「Agent 需要一个目标……」改成「教练」。「先创建一个学习目标」旁边的「专注 25 分钟」按钮不相关，只有学习类事项才显示专注按钮。
4. **语言混用**：中文界面里出现英文语录「Keep showing up; the results will follow. — Anonymous」，语录要跟随界面语言。
5. **含义不明的数字**：今天页右上角圆环里的「33」看不出是什么，改成「33%」或加说明。

### H. 数据存放位置相关文案（P1）

**2026-10-11 实施状态：** 中性文案与 Vault 服务器能力检测已实现；浏览器与真实部署核验待完成。


**决定**：开源后谁都能自己部署，界面不再说明数据存在哪里。

1. **删除或改写**：
   - 登录页「AI 学习教练 · 本地优先」「学习数据保存在你自己的设备与服务里」（`features/auth/LoginPage.tsx`）；
   - 系统设置里的同一句话（`features/settings/sections/SystemSection.tsx`）；
   - AI 设置「API Key 加密保存在本地」「只保存在本地数据库」（`features/settings/SettingsDialog.tsx`、`sections/AISection.tsx`）改为「API Key 加密保存」。
2. **中性的报错提示**：「确认本地学习服务已经启动」（资料库、资料阅读、学习报告）改成「暂时连不上服务器，请稍后重试」。
3. **按部署能力显示功能**：笔记页的「从本机 Vault 目录拉取」在服务器没有配置 `OBSIDIAN_VAULT_ROOT` 时会被拒绝。改为后端告诉前端这个部署是否支持（能力开关），不支持就不显示；本机自部署的人照常能用。单文件导入不受影响。

### I. 账号体系（后续）

**2026-10-11 实施状态：** **部分实现**：7 天默认会话、当前设备与所有设备退出（含迁移）；密码重置/邮件验证/注销/导出/邮箱登录/手机端仍为后续。


以后再做：
- 修改密码、忘记密码（邮件或管理员重置）、邮箱验证；
- 注销账号、导出数据；
- 用邮箱登录、用户名不区分大小写；
- 手机端。

两个顺手可做的小改动（可选）：
- 登录有效期从 12 小时改为可配置、默认 7 天。现在自部署的人也会每天被登出一次。
- 退出登录只退出当前设备，另加一个「退出所有设备」。

### J. 隐私说明（P1）

**2026-10-11 实施状态：** 简短公开页面、登录及设置入口、可覆盖的 Markdown 已实现；自部署者需按实际情况修订。


- 一页简短的 `/privacy`，登录页底部和设置里放链接。
- 内容只写事实，不写长篇免责：
  - 保存哪些数据：账号、学习记录、对话、资料；
  - AI 请求用你自己的 Key，发给你自己选的供应商；
  - API Key 加密保存；
  - 连接 ChatGPT 需要你授权，可以随时断开。
- **不留联系方式**。联系入口是 AI 设置页的中转站卡片和交流群（群号由用户之后提供，做成部署配置 `COMMUNITY_GROUP_TEXT`，没填就不显示）。
- 开源版附带模板，自部署的人可以用配置或一个 markdown 文件替换成自己的内容。

### K. 前端错误兜底（P1）

**2026-10-11 实施状态：** 应用根级、页面级错误边界与旧分块单次刷新机制已实现；真实异常注入验收待做。


现在前端没有任何错误兜底组件（ErrorBoundary），任何一个渲染错误都会整页白屏。
- 应用根部和每个页面各加一层：页面出错时外壳照常可用，显示「这个页面出了点问题 · 刷新 / 回到今天」。
- 部署新版本后，旧标签页加载旧代码分块会失败，这种情况自动刷新一次。
- （以后）把前端错误上报到后端日志。

### L. 时区（上线后，思路已认可）

**2026-10-11 实施状态：** **部分实现**：浏览器首次记录时区、用户本地日期函数，学习排期/日报等已接入；其他日期统计路径尚待逐项迁移。


- 服务器按 UTC 运行，约 60 处用 `date.today()` / `datetime.now()` 计算「今天」；学习报告里写着「统计时区：UTC」。国内用户北京时间早上 8 点前的学习会算到「昨天」。
- **不直接改容器时区**：存储的时间戳是 UTC，改了反而会错乱。
- 做法：
  - 登录时记下浏览器时区（`coach` 偏好表已有 `time_zone` 字段，默认 UTC）；
  - 新增「用户的今天」工具函数，先替换今天页、计划、到期复习、专注统计、学习报告、每日提醒；
  - 时间戳继续存 UTC。

### M. 学习报告精简（P2）

**2026-10-11 实施状态：** 报告中重复限制说明已精简，前端测试通过；视觉检查待完成。


学习报告页「不同记录分组的数量不能证明彼此独立」「记录最多不代表效率最高」这类说明，删到最多保留一行。

### N. 其他（P2，上线后）

**2026-10-11 实施状态：** **部分实现**：指纹资源缓存头、首页禁缓存、精简 /health；字体子集、遗留页面/E2E、容器非 root 与 worker 配置留后续。


- **首屏体积**：登录页就预加载了 markdown 相关的大包（压缩后约 360KB，原始 1.1MB）和约 590KB 字体。改成按需加载，字体做子集。
- **缓存头**：带哈希的静态文件加长期缓存（`immutable`），`index.html` 加 `no-cache`。
- **旧代码**：约 2.4 万行旧页面代码和只被它们使用的依赖；CI 的 `test:e2e` 还在找旧页面的元素，跑不通；知识图谱页缺英文翻译（来自 09-28 的记录，本次未重新核对）。
  - **10-11 用户同意提前到上线前删除。** O 第 6 点已删掉 `ObsidianLayout`、`HomeWelcome`、`ClickSpark`。
  - 剩下的范围：10-11 以 `src/main.tsx` 为入口按 import 关系估算，还有约 64 个文件、1.9 万行引用不到，集中在 `components/Layout`、`components/agent`、`pages/*`、`prototype/*`、`components/SettingsModal.tsx` 等；另有 9 个只测这些旧代码的测试，约 1000 行。
  - 做法：
    - 用工具重新做一遍可达分析，不要靠这份估算；
    - 删掉不可达的文件和只测它们的测试；
    - 再逐个检查 `package.json` 的依赖还有没有引用，没有的就移除；
    - 指向旧页面的 `test:e2e`（`scripts/selftest-ui.mjs`）删除，或者改成测新页面；
    - 删完跑类型检查、lint、测试、构建，并在浏览器里把各页面过一遍。
- **小问题**：后端只有一个进程，容器内用 root 运行；`/health` 对外暴露后台任务的内部状态。

### O. 许可证：最终用 MIT（P1，随 D 一起；10-11 晚些时候用户最终决定）

**决定变化**：10-10 定 MIT → 10-11 上午改为 AGPL-3.0 → **10-11 用户最终决定用 MIT**。理由（用户原话大意）：真要做大了，别人想抄有的是办法，AI 时代更是如此；现在要紧的是有人用。商标也暂不考虑。

**2026-10-11 实施状态：** 提交 `44c3819`（未推送）已经是 MIT。之后另一个 AI 按上一版本节开始改 AGPL（工作区里改了 `LICENSE`、两个 `package.json`、新增 `CONTRIBUTING.md`、源代码入口等）。**按本节收尾，以本节为准。**

**改什么**
1. **`LICENSE`**：MIT 全文，版权行 `Copyright (c) 2026 xyleisure and contributors`，与 `44c3819` 里的一致。工作区里如果已经换成 AGPL 原文，就换回来。
2. **许可证标识**：`frontend/package.json`、`desktop/package.json` 的 `"license"` 用 `"MIT"`。
3. **`README.md`**：徽章 `[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)`；「License」一节写：「本项目采用 MIT License（链接到仓库根目录的 `LICENSE`）。在保留版权声明与许可声明的前提下，可以使用、修改及分发本项目，包括商业用途。」
4. **`CONTRIBUTING.md`**：保留，内容简短（怎么跑测试、PR 要求），贡献条款只写一句「提交贡献即表示你同意以本项目的 MIT 许可证授权你的贡献」。不需要「再授权」条款。
5. **源代码入口**：MIT 不要求，但对开源推广有用，**已实现的保留**。
   - `SOURCE_CODE_URL` 和 `GET /api/system/public-config` 保留，`license` 字段返回 `"MIT"`。
   - 设置页那一行的说明改为「以 MIT 许可证开源。」（见 P2 第 4 点）。
   - 删掉「修改后对外提供服务需要公开源代码」这类 AGPL 说法，包括 `.env.example` 和 README 里加的那一行。
6. **第三方代码（不管什么许可证都要处理）**：
   - **ClickSpark** 改编自 React Bits，许可证是「MIT + Commons Clause」，禁止再分发组件本身，放进公开仓库就算再分发。它只被没人引用的旧布局使用：删掉 `ObsidianLayout.tsx`、`HomeWelcome.tsx`、`ClickSpark.tsx`、`components/ui/licenses/react-bits-LICENSE.md`，并更新 `components/ui/THIRD_PARTY_NOTICES.md`。
   - **GSAP** 在 MIT 下没有许可证问题，但只有 `HomeWelcome` 在用，随旧代码一起移除 `gsap`、`@gsap/react`。
   - 其他依赖 10-11 已查过：后端 162 个 Python 包里没有 GPL 类许可证；前端除字体（OFL-1.1）外都是 MIT、ISC、Apache、BSD。
7. **验收**
   - 新仓库在私有状态下，主页右侧显示「MIT license」。
   - 仓库里不再出现 AGPL 字样，第三方许可证文件除外。
   - `npm ls gsap` 为空；前端类型检查、lint、测试、构建都通过。

### P. 改名为 启问 · Maieutor（P0，推广前；10-11 新增）

**决定（用户 10-11 确认）**
- 中文名 **启问**，英文名 **Maieutor**；口号 **不替你学，教你会学** / *Learn how to learn*。
- 中文界面只显示「启问」，英文界面只显示「Maieutor」。两个名字只在登录页品牌区和 README 里并列出现。
- **名字的由来**（README 和登录页使用）：
  - 「启」出自《论语·述而》「不愤不启，不悱不发」：等学生自己想得着急了才点拨，并且要求举一反三；
  - Maieutor 来自苏格拉底的「产婆术」（maieutics）：不把答案塞给你，而是用提问帮你自己把理解「生」出来；
  - 两者讲的是同一件事：不替你学，教你会学。
- **为什么改**：Mnemox 撞名多，GitHub 上有 30 个同名仓库，还有一个 `mnemox-ai` 组织；而且这个名字只表达「记忆」，体现不出「教练」。
- **10-11 查过的占用情况**：
  - `maieutor.com`、`.ai`、`.app`、`.io` 都没人注册；
  - GitHub 用户名和组织名 `maieutor` 没被占用，同名仓库为 0；
  - 网上没有同名产品；
  - 商标暂不考虑（10-11 用户决定）。

**原则：只改用户看得到的名字，内部标识一律不动。**
内部标识改了，用户看不到任何区别，却可能导致丢数据、被登出，或者已连接的 ChatGPT 失效。

#### P1. 不改的部分（兼容性，代码审查时对照）

| 类别 | 例子 | 不改的原因 |
| --- | --- | --- |
| CSS 类名，组件、模块、函数名，注释和 docstring，测试名 | `.mnemox-*`、`MnemoxLogo`、`mnemox_kind` | 用户看不到；大面积改动只会制造冲突 |
| 浏览器本地存储的键 | `mnemox_note_draft:*`、`mnemox_pomodoro_*`、`mnemox_onboarding_dismissed_*`、`mnemox.session-change` | 改了会丢掉还没保存的笔记草稿、专注任务和引导状态 |
| HTTP 请求头 | `X-Mnemox-User-Id`、`X-Mnemox-Locale` | 属于前后端协议，旧标签页和桌面版还在发 |
| OAuth 权限名 | `mnemox.read`、`mnemox.sync` | 已授权的连接按这个名字校验；授权页上显示的是中文说明，不是权限名 |
| 环境变量 | `MNEMOX_DATA_DIR`、`MNEMOX_REVISION`、`MNEMOX_DEV_HOST`、`MNEMOX_DEV_ALLOWED_HOSTS`、`MNEMOX_API_PROXY_TARGET`、测试用的 `MNEMOX_TEST_*` | `MNEMOX_DATA_DIR` 一旦读不到就会换数据目录，看起来像数据丢了。以后要改，就做成「新名字优先、旧名字兜底」 |
| 数据库和存储里的名字 | 数据库 `study_assistant`、表 `mnemox_lightweight_migrations`、Chroma 集合 `mnemox_knowledge`、Neo4j 默认密码 | 已有数据 |
| Docker Compose 项目名和卷 | 线上项目名是 `mnemox`，对应卷 `mnemox_pgdata`、`mnemox_uploads`、`mnemox_runtime_data`、`mnemox_chromadb`；容器 `mnemox-frontend-1`、`mnemox-backend-1` | **项目名一变，Compose 会新建一组空卷，网站看起来数据全没了。** 线上部署必须继续用项目名 `mnemox`（`-p mnemox` 或 `COMPOSE_PROJECT_NAME=mnemox`），`up` 之前用 `docker volume ls` 核对卷名。宿主机 Caddy 反向代理用的容器名也不变 |
| 桌面版 | `appId: app.mnemox.desktop`、`productName: Mnemox`、安装包文件名 | `productName` 决定桌面版的本地数据目录，改了会丢本地设置；`appId` 改了，Windows 会当成另一个应用。桌面版改名以后单独做 |
| 数据库里已有的内容 | 已导入的示例数据、用户保存过的自定义提示词、已发出的通知 | 不做数据迁移，只改新生成的内容 |

#### P2. 前端设计

**1. 品牌字标（`frontend/src/ui/brand.tsx` 的 `Wordmark`）**
- 文字随界面语言变化：中文界面显示 `tr('启问')`，`en-US.json` 里对应 `"Maieutor"`。
- 字形和字号：
  - 中文：字重 600，字距 `0.06em`。两个汉字稍微拉开才像字标；现在的 660 字重对汉字偏重。
  - 英文：保持现在的 660 和 `-0.02em`。
  - 字号不变，都是 `0.9375rem`。
- 图形标志不变：「翻开的书」读起来像字母 M，正好是 Maieutor 的首字母。`favicon.svg` 不变，只更新 `brand.tsx` 顶部的注释。
- 新增 `variant="lockup"`，只给登录页品牌区用：
  - 字标下面多一行小字：中文界面显示「Maieutor」，英文界面显示「启问」；
  - 样式：`0.6875rem`，字距 `0.12em`，颜色 `--mx-text-3`；
  - 侧栏和启动画面（`AuthGate`）不显示这行小字。

**2. 文案（`en-US.json` 的键是中文原文：改中文文案时要同步改键，英文值里的 Mnemox 改为 Maieutor）**

| 位置 | 中文 | English |
| --- | --- | --- |
| 浏览器标签标题（`index.html`、`public/theme-init.js`） | 启问 · AI 学习教练 | Maieutor · AI Learning Coach |
| `index.html` 新增 `<meta name="description">` | 启问：不替你学，教你会学。开源、可自部署的 AI 学习教练。 | （只放中文这一条） |
| 侧栏品牌按钮的 `aria-label`（`app/shell/Sidebar.tsx`） | 启问首页 | Maieutor home |
| 页面标题的兜底文字（`app/shell/AppShell.tsx` 第 79 行） | 启问 | Maieutor |
| 注册成功提示 | 注册成功，欢迎来到启问 | Registration successful. Welcome to Maieutor. |
| 新版本提示（`useNewVersionPrompt.ts`、`globalBehaviours.ts` 的桌面通知） | 启问有新版本 / 启问发现新版本 | A new version of Maieutor is available |
| OAuth 授权页标题 | {0} 想连接你的启问 | {0} wants to connect to your Maieutor account |
| 应用连接：未开启 | 这个启问部署还没开启应用连接 | App connections are not enabled on this Maieutor deployment |
| 应用连接：断开说明 | 断开后，它立即无法再读取或同步你在启问里的数据。需要时可以在它那里重新连接。 | Once disconnected, it immediately loses access to your Maieutor data. You can connect it again from there whenever you need. |
| `services/apiClient.ts` 连不上后端 | 暂时连不上服务器，请稍后重试（与 H 一致） | Can't reach the server right now. Please try again later. |
| 其余含 Mnemox 的文案：通知铃铛、首次引导、授权页其他文字、应用连接、隐私页 `PrivacyPage.tsx` 和 `public/privacy.md`、笔记冲突提示、教练设置等 | Mnemox 直接换成「启问」 | Mnemox 直接换成「Maieutor」 |

只改当前路由用得到的页面，也就是 `App.tsx` 引用的 `features/*`、`app/*`、`ui/*`。`components/`、`pages/`、`prototype/` 下没人引用的旧代码不改，它们会在 N 里删掉。O 第 6 点要删的文件除外。

**3. 登录页（`features/auth/LoginPage.tsx`、`login.module.css`）**
- **左侧品牌区（folio，960px 以上才显示）**：
  - `folioBrand`：改成 `<Wordmark tile={30} variant="lockup" />`。
  - `folioKicker`：「AI 学习教练」，不变。
  - `folioTitle`：改为口号。中文「不替你学，<br/>教你<mark>会学</mark>。」；英文 "Learn <mark>how to learn</mark>."（10-11 定：英文只用这一句，短而好记）
  - `folioLead`：原标题里「每条建议都能追溯」的承诺并进这里；英文版第一句补上「不替你学」的意思。
    - 中文：「启问把资料、计划、专注、复习与复盘连成一个闭环。它记得你在哪里卡住，每一条建议都能追溯到你自己的学习记录。」
    - 英文："Maieutor won't do the learning for you. It helps you get better at it: materials, planning, focus, review, and reflection in one loop, with every suggestion traced back to your own learning records."
  - 三条原则：不变。
  - `folioFoot`：原来的「把学习资料、计划、复习与记忆连接起来。」换成名字的由来，样式不变（caption、`--mx-text-3`）。
    - 中文：「名字取自《论语》"不愤不启"与苏格拉底的"产婆术"：不直接给答案，用提问帮你自己想明白。」
    - 英文："The name draws on Confucius ("I do not enlighten those who are not eager") and Socrates' maieutics: no ready-made answers, only questions that help you think it through yourself."
- **手机和窄屏（960px 以下，现在 folio 整块隐藏，用户看不到品牌和口号）**：
  - 在登录卡片上方加 `.mobileBrand`，只在 960px 以下显示：`<Wordmark tile={26} />` 加一行口号「不替你学，教你会学」（caption、`--mx-text-2`），与卡片标题间距 `2rem`。
- **页脚**：现在的「隐私说明」改为「隐私说明 · 源代码」。
  - 「源代码」打开 `public-config.source_code_url`，新标签页，`rel="noopener noreferrer"`。
  - 没配置时只显示「隐私说明」。

**4. 设置 → 系统 → 版本（`features/settings/sections/SystemSection.tsx`）**
- 第一行：标签「启问 v{版本}」，说明「不替你学，教你会学。」，「检查更新」按钮不变。
- 新增第二行：
  - 标签「源代码」；
  - 说明「以 MIT 许可证开源。」；
  - 右侧一个小号按钮「查看」，带外链图标，打开 `source_code_url`；
  - 没配置时整行不显示。
- 数据来源：新增 `usePublicConfig()` 查询 `GET /api/system/public-config`（React Query，`staleTime` 设长一些），登录页和设置页共用。

**5. 教练的自称**：提示词里的名字改成「启问」（见 P3），教练的行为不改。

#### P3. 后端（只改用户或 AI 看得到的文字）
- **提示词**：
  - `routers/prompt_templates.py` 第 21 行改为「你是用户的专属 AI 学习教练「启问」」；
  - 同样只换名字的还有 `agents/agent_kernel.py` 第 77 行、`routers/plans.py` 第 366 行、`routers/chat.py` 第 1246 行、`services/note_context_service.py` 第 125 行。
- **MCP（ChatGPT 能看到）**：
  - `mcp/server.py` 第 44–79、100 行的说明和报错，以及 `services/external_chat_service.py`、`services/external_chat_checkpoint_service.py` 的提示里，Mnemox 都改为 Maieutor；
  - 说明的第一句改为 "Maieutor (启问, formerly Mnemox) is the user's learning memory."；
  - 「只在提到它时才调用」那条规则写明：用户说 启问、Maieutor 或 Mnemox 都算；
  - `mcp/server.py` 第 314 行的服务名改为 "Maieutor learning bridge"；`mcp/oauth.py` 第 69 行的 `resource_name` 改为 "Maieutor (启问)"。
- **OAuth**：
  - `services/oauth_service.py` 的权限中文说明（第 28 行等）改为「启问」；
  - 同一文件里的英文报错 "Mnemox account" 改为 "Maieutor account"；
  - `routers/oauth.py` 第 23 行改为「启问」。
- **其他**：
  - `main.py` 第 389、450 行改为 "Maieutor API"；
  - `routers/system.py`：第 573 行 `app_name="启问"`；第 626 行通知标题改为 f"启问 v… 已发布"；示例数据文案（第 216、364、409、530、537 行）里的 Mnemox 改为「启问」，作者「启问 Demo」；
  - `services/obsidian_sync_service.py` 第 76 行改为「启问」；
  - `routers/ai_settings.py` 连接测试的查询串改为 "Maieutor connectivity test"（用户看不到，顺手改）。
- 不改：Graphiti、claims 等已冻结的基础设施里的字符串。
- 同步更新断言了这些文案的测试。

#### P4. 文档和仓库文件
- **`README.md` 开头**：
  - 标题 `# 启问 Maieutor`；
  - 下一行「**不替你学，教你会学** · Learn how to learn」；
  - 一句话介绍「开源、可自部署的 AI 学习教练」，并注明「原名 Mnemox」，方便搜旧名字的人找到；
  - 加一段「名字的由来」（文字见本节开头）；
  - 正文里的项目名换成「启问」。
- **其他文档**：
  - `PRODUCT.md`、`DESIGN.md`（标题改为「启问 Maieutor 界面约定」）、`frontend/README.md`、`backend/README.md`、`启动指南.md`：项目名换掉；
  - `start.bat`、`start.ps1`、`stop.bat`、`一键启动.bat`：只改显示给用户的提示文字，脚本和文件名不改；
  - `.env.example` 的注释；
  - `docker-compose.public.yml` 的文件头注释。
- **不改**：
  - `docs/` 下的历史文档，只在 `docs/README.md` 加一句「2026-10-11 起项目更名为启问 Maieutor；此前文档中的 Mnemox 指同一项目」；
  - `release-notes-v1.3.0.md`。

#### P5. GitHub 仓库、更新清单、域名、ChatGPT 连接
- **仓库名**：**`wlohf/Maieutor`**（10-13 用户决定，不注册组织）。以后要转到组织下，可以用 Transfer，GitHub 会自动重定向。
- **仓库简介（About）**：「启问 Maieutor — 不替你学，教你会学。开源、可自部署的 AI 学习教练 · An open-source, self-hosted AI learning coach that teaches you how to learn.」
  - Topics：`ai-coach`、`learning`、`spaced-repetition`、`fsrs`、`metacognition`、`self-hosted`、`mcp`、`chatgpt`、`education`。
- **更新清单地址**：
  - 要改的位置：`backend/app/config.py` 第 16 行、`.env.example` 第 68 行、`desktop/package.json` 的 `publish.repo`；都改成新仓库的 `release-manifest/latest.json`，等仓库名定了再填。
  - 要核实：这个地址返回 404 时（新仓库还是私有，或旧仓库已删），「检查更新」要安静失败，不弹错误，也不发通知。
- **域名**：
  - 新增 `maieutor.wlohf.com` 作为主域名（用户已有 `wlohf.com`，不花钱，马上能用）；
  - `mnemox.wlohf.com` 整站 308 跳转到新域名；
  - `docker-compose.public.yml` 的 `PUBLIC_BASE_URL`、`CORS_ORIGINS` 改成新域名；
  - 宿主机 Caddy：照抄现有的 `mnemox.wlohf.com` 站点块，新建一个 `maieutor.wlohf.com`；旧的站点块改成 `redir https://maieutor.wlohf.com{uri} 308`。
- **影响：已连接的 ChatGPT 会失效**，因为 OAuth 的 issuer 和 resource 跟着 `PUBLIC_BASE_URL` 变。
  - 部署后，用户在 ChatGPT 里删掉旧连接，用新地址重新添加一次；
  - 连接名称建议填「启问」；
  - 现在只有作者自己的 `test` 账号连着，影响很小。
- **以后**：如果买了 `maieutor.com`，照同样步骤再换一次。

#### P6. 验收
- **文案搜索**：在 `frontend/src`、`frontend/index.html`、`frontend/public`、`backend/app` 里搜 `\bMnemox\b`，排除 CSS 和测试。
  - 允许剩下的：注释、docstring、组件名和类名，以及 MCP 说明里的 "formerly Mnemox"；
  - 不允许出现在：JSX 文本、toast、i18n、提示词、报错信息里。
- **界面检查**：中文、英文两种界面各过一遍：
  - 登录页，桌面和 390px 手机都看；
  - 侧栏、启动画面、设置 → 系统、通知铃铛、OAuth 授权页、隐私页、浏览器标签标题。
- **本地存储兼容**：新浏览器（没有本地存储）能正常打开；有 `mnemox_*` 草稿的老浏览器也能正常打开，草稿还在。
- **线上部署后**：
  - `docker volume ls` 卷名不变，数据都在；
  - `mnemox.wlohf.com` 会跳到新域名；
  - ChatGPT 重新连接后，同步一轮成功。
- **测试**：前后端全量测试和构建通过。

### Q. 全新安装验收发现（10-11 新增，上线前必须处理）

**怎么查的**：
- 用 `git archive HEAD`（`44c3819`）在临时目录里，按 README 的 Docker 方式从零安装：独立项目名、独立端口，没碰线上；查完已删除。
- 用浏览器注册新账号，走了中文桌面、英文桌面、中文手机（390px）三遍：17 个页面、首次引导、示例数据、第一条教练消息。
- 另外在本地模拟了 GitHub CI 在 orphan 首次推送时的检查。

**Q0. 10-10 检查遗留的 5 个问题（P0；10-11 另一个 AI 正在工作区修，尚未提交，提交前逐条核实）**
1. Claude 的工具调用循环会丢掉 thinking 块。Opus 5、Sonnet 5 默认开启思考，联网搜索一次之后很可能 400。修改在 `backend/app/ai/protocol_adapters.py`。
2. Responses 的工具调用循环回传 function_call 时，没带上对应的 reasoning 项。在 gpt-5 和 o 系列上是已知的 400。修改在 `backend/app/ai/openai_provider.py`。
3. 模型版本正则把 Claude 3.x 名字里的日期后缀当成版本号，结果给它发了 `max_tokens` 16000。修改在 `backend/app/ai/request_params.py`。
4. 今天页「先创建一个当前学习目标」旁边仍然有「专注 25 分钟」按钮（G 第 3 点）。10-11 在全新账号上仍然能看到。修改在 `features/today/*`。
5. 部署前签发的、没有 `jti` 的旧令牌，点退出登录会返回 400，Cookie 也不会清掉。修改在 `backend/app/routers/auth.py`。

**Q1. GitHub 首次推送后 CI 会是红的（P0，D 发布前修）**
CI 对 orphan 首次推送会把整个仓库当成「改动」来检查（`.github/workflows/ci.yml` 的 `DIFF_RANGE` 从空树开始）。下面四项会失败：
1. **空白检查**：`git diff --check` 在整个仓库里报 202 处行尾空格，主要在 `backend/app/services/event_tracker.py`、`models/user_profile.py`、`routers/goals.py`、`routers/review.py` 等旧文件里。
   - 做法：CI 里，比较范围从空树开始时跳过这一步；
   - 同时清理代码文件里的行尾空格。Markdown 不要动：Markdown 里行尾两个空格表示换行。
2. **Markdown 链接检查**：`docs/project-functional-assessment-2026-09-28.md` 链接到已删除的 `ObsidianLayout.tsx`。改成纯文字说明即可。（本文档里原来有一处坏链接，10-11 已修。）
3. **浏览器验收** `npm run test:e2e`（`scripts/selftest-ui.mjs`）：还在找旧页面的元素，09-28 起就跑不通。
   - 做法：删除这个 job，或者改成测新页面的冒烟测试（登录 → 今天 → 教练 → 设置）；
   - 和 N 的旧代码清理一起做。
4. **密钥扫描**：`gitleaks/gitleaks-action@v2` 用在**组织**名下的仓库时，需要 `GITLEAKS_LICENSE`。10-13 定了仓库放在个人账号下（`wlohf/Maieutor`），所以**不需要改**。
- **验收**：推到新的私有仓库后，GitHub Actions 全部变绿，才能改成公开。

**Q2. README 让用户把 Key 填进 `.env`，但代码根本不用（P0，随 P4 一起改）**
- 已登录用户永远不会用到服务器上的 Key：`backend/app/ai/factory.py` 第 188–189 行，`user_id` 不为空时直接报「请先在 AI 设置中配置……」。
- README 里有三处还在教人往 `.env` 填 Key：Docker 快速开始（第 451–455 行）、「首次使用建议流程」第 2 步、常见问题「AI 测试提示 API Key 未配置？」（第 566–575 行）。照着做的人会得到一个必然失败的教练，常见问题还会把他引到错误的方向。
- 做法：
  - 删掉这些 `.env` 里的 AI Key 行；
  - 统一写成「AI 在网页里配置：首次登录引导，或 设置 → AI 模型」；
  - `.env.example` 的 AI 部分注明「登录用户不会使用这些 Key」，或者干脆删掉；
  - 顺带去掉 `deepseek-chat` 这类旧型号（见 F2）。

**Q3. 英文界面（发 X 时第一眼会看到，P0 范围只限前 3 分钟会经过的页面）**
在全新账号上实际看到的：
- **登录页**：
  - 标题是逐词机翻："All traceable toYour own learning records。"——少空格、大写 Y、中文句号。这一句会被 P2 的新口号 "Learn how to learn." 替换。
  - 三条原则左侧圆圈里的 "One / Two / Three" 溢出了圆圈，"Three" 和正文叠在一起。改成阿拉伯数字 1/2/3。
  - 「AI 学习教练」、底部一句话、「隐私说明」没有翻译。
- **今天页**：
  - 日期显示成 "10Month11Day · weekday日"，要按语言格式化日期；
  - 「今天这一件事」的标题和理由、「开始」「专注 25 分钟」按钮、每日语录都是中文。这些是后端生成的，请求头已经带了 `X-Mnemox-Locale`，后端要据此出英文；G4 的「语录跟随界面语言」在新账号上没有生效。
- **教练页**：新对话的默认标题「新对话」、「自动选择模型」没有翻译。
- **其他页面**：计划（日期、占位文字）、专注（星期）、报告、Agent、知识实验室里，后端返回的文字都是中文。
- 前端 `npm run i18n:audit` 报了 27 条缺失翻译，都是 10-10、10-11 新加的文字。
- **做法**：
  - 上线前必须英文干净的：登录、注册、首次引导、今天、教练、设置 → AI 模型；
  - 其余页面可以留到上线后；
  - 把 `i18n:audit` 加进 CI，缺失数大于 0 就失败。

**Q4. 小问题（P2）**
- 中文登录页标题「……学习记 / 录。」把「记录」拆到了两行。会被 P2 的新口号替换；新标题加上 `text-wrap: balance`，避免孤字。
- 用示例数据初始化时，`GET /api/agent/actions/maintain_rhythm/draft` 偶尔会返回一次 400（数据还在写入），只出现在控制台。前端遇到这种情况安静重试即可。

**Q5. 确认没问题的（10-11 全新安装）**
- 从零 `docker compose up --build`：镜像构建成功，空 PostgreSQL 自动迁移到最新（`20261011_40`），站点可以访问。
- 新账号在 17 个页面上，除教练发消息（A）外没有任何接口报错；390px 手机宽度正常；问候语按浏览器时区显示。
- **「用示例数据体验一遍」约 15 秒完成，今天页立刻变成「用了一段时间」的样子**：待复习、今日安排、带证据编号的教练草案。这是不配 Key 也能展示价值的最好素材，README 截图和推广动图建议用它。

**Q6. 还没验证、上线前要补的**
- 用真实 Key 走一遍：A 的粘贴识别；教练对话，含联网搜索和工具调用；新模型（Claude Opus 5 / Sonnet 5、gpt-5）上 Q0 第 1、2 点的修复。需要一把 YunRelay 测试 Key（§5 第 2 项）。
- 在全新安装的实例上连接 ChatGPT（MCP 与 OAuth）：从添加连接到同步一轮。
- Windows 一键启动包（`start.bat`，SQLite 模式）：从零启动、注册、示例数据。
- 线上部署时，在恢复出来的生产数据副本上演练迁移 39、40（10-10 已演练过一次；之后如果又新增迁移，要重做）。

### R. 推广素材与 README 首屏（10-11 新增，P0：推广当天要有）

**用户群和渠道（用户 10-11 确认）**
- 用户是大学生和已经工作的人，推广发在 X 和程序员论坛。他们会自己配 Key，但配置要尽量一步到位（见 A 的前端设计）。
- **不送试用额度**：连接 ChatGPT（MCP）几乎没有额外成本，可以作为不需要 Key 的入口。

**定位（对外只讲这一层；「适配层」是内部怎么实现，不写进宣传）**
- 中文：「启问接入你已有的资料和工具，看懂你是怎么学的，再给你配最适合你的学习方法。」
- 英文："Maieutor plugs into the notes and tools you already use, learns how you study, and coaches you with the methods that actually work for you."
- 口号：不替你学，教你会学 / *Learn how to learn*。

**README 首屏（从上到下，一屏以内）**
1. 图标 + 「启问 Maieutor」+ 口号。顶部放语言切换链接「English | 中文」。
2. 一句话定位（见上）。
3. 动图 1（脚本见下），宽度 100%，不超过 20 秒。
4. 三个亮点，每个一行、配一张小截图：
   - 会追问，不直接给答案（苏格拉底式追问、费曼复述）；
   - 记得你卡在哪，第二天主动提醒（到期复习、今天这一件事）；
   - 每条建议都能点开看依据，写入任何东西之前先问你；

   另外加一行：「也能和 ChatGPT 一起用：在 ChatGPT 里学，启问帮你记、帮你排复习（MCP）」。
5. 「5 分钟自己部署」：三行命令（clone → 复制 `.env` 并填 `DB_PASSWORD`、`SECRET_KEY` → `docker compose up`），然后一句「AI 在网页里配置：粘贴 Key 即可」，不再让人往 `.env` 里填 Key（见 Q2）。
6. 「在线体验」链接，指向线上实例。

首屏以下：
- 只保留「功能一览」（每项一行）、「常见问题」、「许可证」，以及指向 `docs/` 的链接。
- 架构、技术栈、项目结构、「此次更新说明」都移到 `docs/`。现在 README 第一段讲的是 Claim、SQL、图投影，大量篇幅都在讲内部实现。
- 新增 `README.en.md`，首屏结构相同。X 上的读者会先看英文版。

**动图脚本**
- **动图 1（首发用，不需要 Key）**：注册 → 引导里点「用示例数据体验一遍」→ 今天页出现「复习 2 项到期内容」→ 点证据编号「2」看到来源 → 「开始复习」→ 答一张卡。用 1440×900 录制，界面用中文；英文版 README 用英文界面再录一份。
- **动图 2（A 做完以后）**：粘贴 Key → 三个勾依次出现 → 「完成，问教练第一个问题」→ 教练先追问一句，而不是直接给出答案。
- **动图 3（之后）**：一页纸背单词（§3.5）。

**发帖顺序**
1. 首发：定位 + 动图 1 + 仓库链接 + 在线体验链接。
2. 第二条：一键配置 AI 和 ChatGPT 连接（动图 2）。
3. 第三条：一页纸背单词（动图 3）。

**可选：漏斗统计**
- 只写一个后台查询脚本（`scripts/` 下），不加界面。
- 统计五步：注册 → 连上 AI → 收到第一条教练回复 → 第一次复习 → 第二天回来。
- 推广后每天跑一次，看人卡在哪一步。

### S. 教练对话：多轮记忆、按需工具调用与模型适配层（P0，10-12 新增）

完整方案单独成文：`docs/updates/2026/2026-10-12_coach-memory-tools-plan.md`。这里只记要点：
- **为什么**：
  - 对话「摘要」是截断拼接的占位实现；
  - 上下文上限默认为空，不裁剪；
  - 历史由前端带上来；
  - 跨对话找不回以前的内容；
  - 模型只能联网，查不到用户自己的数据；
  - 工具循环在三种协议里各写一份，已出过 3 个 400。其中一个是 10-12 新发现的：Claude 搜索 3 轮后，第 4 轮请求没带 `tools`，Anthropic 会拒绝，见方案 §1 第 9 个问题。
- **用户 10-12 的决定**：
  - 摘要由 AI 提炼；
  - 上下文默认 258k，用到 80% 时自动压缩（较早内容进摘要，保留最新消息）；输出默认 128k（只是上限）；都可手动修改；不另设单次回复 token 上限；
  - 历史从数据库读；
  - 补上跨对话记忆；
  - 简短的事实自动记住，大结论要点击确认；未确认的也能用，但标注出来；
  - 上一轮查到的东西后面能继续用；
  - 模型自己决定查什么，最多 30 轮；
  - 写入工具也做，出草案、点确认才写入，本期只新建；
  - 先兼容 Chat Completions、Responses、Anthropic Messages 三种协议；
  - **推广前完成**，先做适配层（S1），再做 A。
- **怎么做**：
  - 五层结构：协议编解码、模型能力档案、统一的工具循环、工具注册表、对话状态；
  - 分 S1–S7 七批实施；
  - 带契约测试和真实 Key 验收；
  - 一个数据库迁移。
- **待确认**：无。方案 §14 的 6 项已在 10-12 全部确认。

### 已确认没问题的

- 安全响应头（CSP、HSTS 等）齐全；后端 API 文档没有对外暴露。
- 自定义 AI 地址拦得住内网和 http 地址（试了 13 种写法，包括 nip.io、localtest.me）。YunRelay 是公网 HTTPS，不受影响。
- 登录失败锁定正常；资料解析在后台线程执行，不会卡住其他用户。
- 手机 390px 宽度下，今天、对话、复习、资料、计划、专注页都没有横向溢出。

## 3. 后续想法（不在本次范围）

### 3.1 用 Jev 做模型路由和决策

**Jev 是什么**：TypeSafe 的判断模型（`jev-chat-jarvis` 项目里用过）。它只回答选择题、打分、是非题，约 1 秒出结果并带把握度，不生成正文。可以通过 TypeSafe 官方接口或 OpenRouter 调用。

**在 Mnemox 里能做的**
- 判断这条消息要不要联网：给不支持工具调用的模型补上「按需搜索」，见 E 第 6 点；
- 选模型档位：简单问答用便宜模型，难题用强模型。现在对话框里的「自动选择模型」只是按场景固定路由；
- 判断是否要生成写入草案（记笔记、排计划）。现在用的是关键词规则 `shouldCheckAgentWrite`；
- 给简答题按评分要点打分（配合 3.2）。

**前提**
- 必须可选：自部署的人可能没有 Jev 的 Key，没配置时回落到现有逻辑；
- 每条消息多约 1 秒和一次调用费用；
- 消息内容会多发给一个供应商，隐私页要写上。

**建议**：等 A、E、F 做完以后，先用在「要不要联网」这一个决策上，量过效果再扩展。

### 3.2 卡片式提问（参考 ChatGPT 网页端）

**你在 ChatGPT 里看到的形式**
- 单选题（A/B/C 圆点）；
- 带 JSON 代码块的情境题，标注考查类型（如「应用理解」）；
- 一个写自己答案的文本框；
- 底部「提交摸底答案」按钮。

**融入 Mnemox 的思路**
1. 教练在对话里输出结构化的题目块（JSON：题目列表，每题包含题型〔单选 / 多选 / 简答〕、选项、参考答案、评分要点、知识点标签），前端渲染成可作答的卡片。
2. 提交后：选择题直接判分；简答题由 AI 或 Jev 按评分要点打分并点评。
3. 结果写回已有的学习闭环：学习事件、掌握度、错题本、间隔复习（FSRS）、记忆卡。
4. 适合的场景：新目标开始时的**摸底测试**、每日复习、费曼复述后的追问、读完一章资料后的小测。
5. 可以复用：复习、错题、卡片的数据模型，写入草案的确认流程，聊天消息渲染（`features/coach/Turns.tsx`）。

### 3.3 账号体系与手机端

见 I。

### 3.4 学习方法库与个性化推荐（10-11 用户提出，认为是核心；首发之后做）

**想法**：没有一种学习方法适合所有人。系统支持多种学习方法；越了解用户，就越能推荐，或者潜移默化地引导用户用科学、适合自己的方法去学。不讲大道理，直击痛点。

**为什么它是核心**：
- 现有的记忆卡（FSRS 间隔复习）、费曼复述、苏格拉底追问、番茄钟、错题本、计划，本来就是一种种学习方法；
- 把它们组织成「方法库」，产品就不再是缝合怪，而是有一条主线：**教练为这个人、这份内容、这个时刻挑选合适的方法，并说明理由**；
- 这也就是「不替你学，教你会学」。

**三条原则**
1. **按效果配，不按「类型」配**：不使用「视觉型 / 听觉型学习者」这类已被研究否定的说法。依据是这个人的实际数据，例如复习的记住率（FSRS）、任务完成率、坚持天数、什么时段学，以及内容类型（单词、概念、解题）。
2. **方法要有出处**：按 Dunlosky 等人 2013 年的综述打底。自我测验和间隔复习效果最好；精细提问、自我解释、交错练习中等；重读、划线、总结效果最差。每个方法附一句依据。
3. **可解释、可更换**：每次推荐都附一句理由，例如「你用一页纸记的词，七天后还记得 8 成，比列表背法高」，用户随时可以换。潜移默化只体现在默认选项和提醒的措辞上，不偷偷替用户做决定。

**分两期**
- **v1（规则推荐）**：
  - 新建方法注册表：每个方法写清名称、适合什么内容、一句依据、入口页面、产生哪些数据、怎么衡量效果；
  - 今天页的「今天这一件事」加一行「用什么方法 · 为什么」；
  - 按内容类型和用户目标，用规则来推荐。
- **v2（按效果推荐）**：每张卡、每个任务都记下用的是哪种方法。数据够了以后，比较同一个人在不同方法下的记住率和坚持度，据此调整推荐。

### 3.5 一页纸背单词（10-11 用户提出；方法库的第一个新方法，首发之后做）

**原理**：单词固定在书页上的某个位置，人会靠「它在第几行」伪回忆，产生「记住了」的错觉。把词随机散开写，就能破除这种错觉。

现在已经有独立 App 在做这个方法（AceWord「A4纸背单词法」、「纸背单词」）。我们的优势在于和 FSRS 复习打通，并且能和其他方法比较效果。

**交互设计**
- **入口**：复习页里多一个「一页纸」模式，以后放进方法库。
- **画面**：
  - 一张空白的「纸」：桌面是 A4 比例，手机占满宽度；
  - 顶部只有页名和计数（例如 12/30），以及「复习这一页」按钮；
  - 极简，没有其他装饰。
- **书写**：
  - 按 Tab，光标跳到一个随机空位，输入 `单词 释义`（释义可以不写，以小字显示在单词下方），再按 Tab 跳到下一个位置；
  - Shift+Tab 回到上一个词修改；
  - Esc 退出输入；单词为空时按退格，删掉这个位置；
  - 随机位置的取法：在带抖动的网格（例如 6×8）里随机挑一个空格子，避免重叠和扎堆，也避免挨着上一个词；
  - 一页大约 30 个词，写满后提示「这一页满了」，再按 Tab 自动开新的一页。
- **复习**：
  - 释义默认隐藏，按空格或点击显示；
  - 按 1/2/3 标「记得 / 模糊 / 忘了」，结果写入 FSRS；
  - **每次复习，单词都换到新的随机位置**。这一点纸做不到，能彻底消掉位置记忆。
  - 到期的页面会出现在今天页和复习页。
- **手机**：没有 Tab 键，用右下角的悬浮按钮「下一个」代替，其余一样。
- **无障碍**：DOM 里按书写顺序排列，读屏软件可以按顺序朗读。
- **数据**：
  - 每个词就是一张现有的复习卡，带方法标记 `one_page`、所属页和本次复习的位置；
  - 方法标记供 3.4 v2 比较效果。
- **验收**：只用键盘就能写满一页并复习一遍；刷新页面后位置和内容都还在；复习结果出现在 FSRS 排期里。

## 4. 执行顺序

**10-13 起，剩下的工作以 §6 的清单为准。** 下面的表是 10-10 到 10-12 的原始顺序，留作记录。

**2026-10-11 非 A 批次自动化验收：** 后端全量 `1105 passed, 55 skipped`（另 202 subtests passed），前端 `478 passed`，TypeScript/ESLint/生产构建及隔离 Nginx 语法检查通过。仅代表代码测试通过，**不是上线完成**：真实上游 API、恢复的 PostgreSQL 副本迁移、浏览器新账号与线上回归待批准后验证。详见 `2026-10-11_non-a-implementation.md`。


| 批次 | 内容 | 说明 |
| --- | --- | --- |
| 1 | **F**（F1 参数规则 → F4 Claude 报错 → F3 输出上限 → F2 默认模型） | 先做：新模型现在连「验证连接」都会失败，A 的引导依赖它 |
| 2 | **A** 首次 AI 引导 + YunRelay 卡片 | 需要一把 YunRelay 测试 Key，实测协议和工具调用 |
| 3 | **E** 联网默认开启、AI 自己判断 | 依赖 F1（工具调用请求也要走参数规则） |
| 4 | **B** 限流、**G** 新用户干扰、**H** 文案、**K** 错误兜底 | 都是小改动，可以并行 |
| 5 | **C** 运维默认配置、**J** 隐私页、**M** 报告精简 | — |
| 5.5 | **Q** 全新安装验收发现：Q0 先核实另一个 AI 正在做的修复并提交；Q2 README 和 Q3 英文和 P 一起改；Q1 CI 在 D 推送前修好；Q6 用真实 Key 补测 | 10-11 新增。英文只要求前 3 分钟的页面干净 |
| 5.6 | **R** README 首屏、英文 README、动图 1 | 10-11 新增，推广当天要有；动图 2 等 A 做完再录 |
| 5.7 | **S** 教练对话多轮记忆、工具调用、适配层（S1–S7，见 `2026-10-12_coach-memory-tools-plan.md` §13） | 10-12 新增，推广前完成。S1 排在批次 2（A）之前，A 的「粘贴即用」要用模型能力档案；E、F 里各协议的工具循环由 S1、S2 取代；整个 S 在批次 6（P、O、D）发布之前完成 |
| 6 | **P 改名 → O 许可证 MIT → D 清理与发布**，按这个顺序 | 放在代码改完之后，一次发布干净版本。① P、O 在本地改完、测完，连同新域名一起部署上线（项目名保持 `mnemox`，见 P1）；② 用户在 ChatGPT 里用新地址重新连接；③ D：用户新建空的私有仓库并给推送方式，推送 orphan 提交，私有状态下检查；④ 推广当天用户把仓库改为公开，然后删除旧的 `wlohf/Mnemox` |
| 上线后 | L 时区、N 性能与清理（含旧代码删除，用户已同意可以提前做）、I 账号体系、§3 后续想法（3.5 一页纸背单词 → 3.4 方法库 v1 → v2） | 推广前不加新功能（10-11 约定） |

每批做完：
- 后端全量测试、前端测试、构建；
- 在线上数据副本上用 `test` 账号做浏览器检查；
- 按部署流程上线。

## 5. 待确认

1. 交流群群号（以后给，做成配置，没填就不显示）。
2. ~~YunRelay 测试 Key~~：10-12 用户提供过一把，真实 Key 验收已做（教练方案 §16）。§6 里的回归测试还要再用一次，由用户临时提供，只通过环境变量传入。
3. ~~推送方式~~：**10-13 定为 deploy key**。新仓库仍由用户在网页上新建（空、私有，见 D 第 3 步）。
4. 第一把 Key 对应的 `api.224442.xyz`：你在那边还有账号吗？有的话登录后台删掉那把 Key。
5. ~~新仓库的名称~~：**10-13 定为 `wlohf/Maieutor`**，不注册组织。所以 gitleaks 不需要许可证（Q1 第 4 点）。
6. ~~DNS~~：**10-13 用户自己加** `maieutor.wlohf.com` 的解析。实现方在部署前确认它已经生效（P5）。
7. 商标：**暂不考虑**（10-11 用户决定）。
8. 可选：注册 `maieutor.com`（10-11 查过，还没人注册）。
9. ~~后台错题自动检测~~：**10-13 定为改成「待确认」**，见教练方案 §17.3。
10. **线上要不要配邮件（SMTP）？** 不配也能完整使用：忘记密码由管理员生成重置链接。要配的话，需要一个发信账号，例如域名邮箱或第三方发信服务的 SMTP，第 9 步之前把主机、端口、用户名、密码、发件地址交给实施方，只写进服务器的 `.env`。
11. **线上的管理员账号**：第 9 步部署后，用哪个用户名运行 `promote`。
12. **备份要不要存到别的地方**（基础审计 O1）：每日备份默认只存在这台服务器上，整机出问题时会一起丢。要异地保存的话，告诉实施方存到哪里（另一台服务器，或者对象存储的桶和凭据）。
13. **数据库容器要不要重建**（基础审计 O2）：重建后日志上限才生效，会有几秒钟停机。数据库日志很小，不重建也可以；重启策略不重建也能改。
14. ~~「开始学这份资料」能不能直接建目标和任务~~：**10-14 用户最终决定：先讨论与多方案草案，选择/反复修改，确认完整计划后才创建**。
    - 仅分析资料、点击开始学、与教练讨论、选中方案卡片、编辑草案，均不等于授权创建 Goal/Task；必须展示最终章节/任务/日期清单，让用户明确按“确认创建目标与任务”。
    - 保留可恢复的草案和版本；确认时验证最后一次预览、资料哈希、本人归属和幂等，同一授权最多写一次。原“直接创建 + 事后撤销”建议**作废**。
    - 详细流程见 `2026-10-14_learning-closure-technical-design.md` §9 与 `2026-10-14_prelaunch-6_1-6_7-design-gaps.md` §4.4。用户手动填表并亲自保存单条任务不受此限制。

15. ~~教练聊天里的答题结果要不要自动记录~~（学习反馈 F8）：**10-13 用户同意，自动记录、可以撤销**，不出草案。F8 整条照做。
16. ~~隐私说明是否披露备份期限~~：**10-14 用户已确认**。注销立即停用账号，在线 Chroma/图/SQL/文件清理有残留则保持“清理中/失败可重试”，不能宣称“全部删除成功”；删除进度持久化并可从旧备份恢复后重放。备份只用于灾难恢复，按实际日龄不超过 14 天到期并公开说明。见技术方案 §6.3、§11 与账号方案 U3。


## 6. 10-13 剩余工作清单（交给实现的 AI，按顺序做）

> **11-13 顺序覆盖说明**：本节第 7–10 步仍是最终验收/发布的历史任务范围，但当前实际开工顺序以 `2026-11-01_memory-proactive-persona-dsh-plan.md` §8 的 11-13 更新为准：先收口第 9 步 P1/P3/P5 → 第 10 步 P2/P4 → 第 11 步 M6/M7 → 第 12 步 DSH D1–D4 上线前开发与本地验收 → 第 13 步执行本节余下的迁移、真实模型/浏览器回归、部署和获授权的同步发布。DSH 不再是上线后任务；未经用户同意不碰线上与 GitHub。

**10-13 核对结果**：
- 代码停在 `9fbdcfc`，有 41 个本地提交没推送。
- 线上还是 10-10 01:40 构建的版本：迁移停在 `20261007_38`，代码已经到 `20261012_46`；`/api/system/public-config` 返回 404。
- 已提交、但都还没上线的：Q0、A、S1–S7、MIT。
- 下面是剩下的全部工作。

**10-13 第二次更新（用户决定）**：前端旧代码清理（C）和账号体系三批（U1–U3）**全部在上线前做**，推广推迟到这些都完成以后。
- 设计都在 `2026-10-13_account-system-and-frontend-cleanup-plan.md`。
- 表格里插入了第 1.5、6.1、6.2、6.3 步。**原来第 7–10 步的编号不变**。

**10-13 第三次更新（用户决定）**：时间、语言和运行基础的问题也都在上线前解决。审计和方案见 `2026-10-13_foundation-audit-time-language-ops.md`。
- 新增第 5.5 步（T 时间）；
- 第 6 步从「Q3 前 3 分钟的英文」扩大为完整的 L（语言）；
- 新增第 6.4 步（O3–O8）；
- O1（备份）、O2（自动重启）并进第 9 步；
- 第 7–10 步编号仍然不变。

**10-13 第五次更新**：用户强调「最小工作流要跑通，反馈要明显，这是学习过程中最大的问题」。
- 我在浏览器里实测了每个学习动作结束后的反馈，结论和方案见 `2026-10-13_learning-feedback-design.md`，作为**第 6.7 步**。
- 实测发现：
  - 今天页打勾、专注结束、出题考我、章节小测都缺少学习上的反馈；
  - 复习结束页把「勉强」算成没想起来；
  - 专注计时从不关联任务；
  - 学习任务的「开始」只是跳到目标页。

**10-13 第四次更新**：用户问「最小循环能不能跑通」。
- 我在 `251cb19` 上做了实测：接口层面 14 步都能走通，但发现了两个 P0 的产品逻辑断点：还没学就让复习，以及今天的待办分散在三处、彼此不通。见 `2026-10-13_core-loop-e2e-findings.md`，作为**第 6.5 步**。
- 另一份当天的审查 `2026-10-13_product-closure-performance-cli-audit.md`（A01–A08、P01–P03）原本没有排期，按用户「基础问题上线前都解决」的要求，并入**第 6.6 步**。
- **O1（每日备份）和 O2 的重启策略已于 10-13 在线上完成**（经用户同意）：
  - 三个容器都设成了 `unless-stopped`，没有重建容器，也没有停机；
  - 备份脚本是独立的 `/opt/mnemox-backup/backup.sh`，按容器名 `mnemox-db-1` 备份，不依赖仓库的工作区；
  - systemd 定时器 `mnemox-db-backup.timer` 每天北京时间 03:00 运行，备份保留 14 份，放在 `/var/backups/mnemox`；
  - 第一份备份已经在临时容器里恢复成功：3 个用户、88 张表、迁移版本 38。
  - 第 9 步部署时只需要核对：备份脚本依赖容器名，部署后容器名仍然是 `mnemox-db-1` 就行；重建后的 backend、frontend 会自动带上日志上限。

**10-14 更新**：6.1–6.7 里需要单独设计的部分已经写好，见 `2026-10-14_learning-closure-technical-design.md`：
- A01 扩大为「完成任务只走一个服务」（后端 3 个完成入口只有 1 个记事件；「开始学习」也会和自己的离线同步冲突）；
- A02 评估尝试、A06 学习时段的数据结构和规则；
- A03 复习统计口径（周报也统计成 0；错题本里复习不发「复习完成」事件）；
- LP4/A07 章节识别；U3 的表归属核对结果和备份问题。
- **用户 D1–D5 已确认**（最终决策汇总见 `2026-10-14_prelaunch-6_1-6_7-design-gaps.md` §9）：D1 方案卡片供讨论/选改后最终确认才建；D2 主动章节小测与正式复习分离；D3 今日完成弹窗跨设备同一当地日只出现一次（服务器认领）；D4 删除异常恢复、备份按实际日龄 14 天到期并恢复删除记录；D5 章节掌握度综合多源学习证据，不用 AI 总分直接改写。

**通用规则**
- 每一步动手前，先对照本文和教练方案核对代码和行号。
- 每一步单独提交，只提交自己改的文件，不用 `git add -A`。
- 不要提交 `scripts/import_jh_study_roadmap.py`：它是给某个账号导入个人学习路线的一次性脚本，里面有真实邮箱。把它移到已被 git 忽略的 `output/personal-scripts/` 下，**不要删除**。
- 第 1 步顺带提交本文和 `2026-10-12_coach-memory-tools-plan.md` 在工作区里的改动，单独一个 `docs:` 提交。
- 第 1.5 步开始前，把 `2026-10-13_account-system-and-frontend-cleanup-plan.md` 和本文的最新改动单独提交为一个 `docs:` 提交。
- 有另一个看不见的 AI 也会在这里提交和部署。提交和部署之前先看 `git log`、`git status` 和 `docker ps`，发现不是自己做的改动就停下来问用户。
- **第 9、10 步会动线上和 GitHub，必须先向用户报告，得到明确同意后再做。**

| 步骤 | 内容 | 依据 | 完成标准 |
| --- | --- | --- | --- |
| 1 | 教练对话三个问题：上下文预算统一（P0）、提示词加当前时间、错题改为待确认 | 教练方案 §17.1–§17.3 | 教练方案 §17.4 的自动化测试全部通过（真实 Key 部分放在第 8 步） |
| 1.5 | **C：前端旧代码清理**（10-13 新增）。放在改名之前，改名和英文检查要处理的文件会少很多 | 账号方案 C1–C4 | 账号方案 C5 第 1–3 条通过（浏览器部分放在第 7 步） |
| 2 | **P 改名为 启问 · Maieutor** | 本文 P1–P6；仓库名按 §5 第 5 项填 `wlohf/Maieutor` | P6 的文案搜索和测试通过（浏览器检查放在第 7 步） |
| 3 | 仓库地址统一指向 `wlohf/Maieutor` | 见下面「第 3 步细节」 | 搜索 `wlohf/Mnemox`，只剩 `docs/` 下的历史文档 |
| 4 | **README（Q2 + R）**：中文首屏重写，新增 `README.en.md`，删掉教人往 `.env` 填 AI Key 的内容 | 本文 Q2、R | 见下面「第 4 步细节」 |
| 5 | **CI（Q1）**：保证 orphan 首次推送时全绿 | 本文 Q1；见下面「第 5 步细节」 | 本地模拟首推，四项检查都通过 |
| 5.5 | **T：时间与时区**（10-13 新增）：去掉服务器本地时间，「今天」按用户时区算，接口时间统一带 Z，前端日期修正，PostgreSQL 固定 UTC | 基础审计 T1–T7 | 基础审计「T 的验收」第 1–4 条通过（浏览器部分放在第 7 步） |
| 6 | **L：语言**（10-13 扩大，取代原来的 Q3）：后端记住用户语言，展示文字和通知按语言生成，AI 按语言输出，前端日期格式化，对话标题 bug，默认数据和英文示例数据 | 基础审计 L1–L7；Q3 的原始发现仍然有效 | 基础审计「L 的验收」第 1、2 条通过；第 3 条英文巡检放在第 7 步 |
| 6.1 | **U1：账号第 1 批**（10-13 新增）：用户名不区分大小写、邮箱登录、修改密码、管理员、注册方式与邀请码、管理员重置链接、用户管理、命令行 | 账号方案 U1 | 账号方案 U1.7 的后端和前端测试通过 |
| 6.2 | **U2：账号第 2 批**：邮件找回密码、邮箱验证、修改邮箱、安全提醒（SMTP 可选，不配就隐藏） | 账号方案 U2 | 账号方案 U2.5 通过 |
| 6.3 | **U3：账号第 3 批**：导出全部数据、注销账号（立即停用、外部/SQL/文件逐步清理并可恢复） | 账号方案 U3；**逐表归属与 D4 删除/备份恢复**见 `2026-10-14_learning-closure-technical-design.md` §6、§11（含 `output_evaluations.user_id`、删除日志、14 天日龄清理）；归属守护测试不可省 | 账号方案 U3.5 通过 |
| 6.4 | **O：运行与工程基础**（10-13 新增）：锁定依赖版本、新访客误报「已过期」、同步频率、资料列表不读全文、上传接口先验登录、容器不用 root | 基础审计 O3–O8 | 基础审计「O 的验收」里 O3–O8 的各条通过（O8 在第 7 步的演练环境里验证） |
| 6.5 | **LP：最小学习循环的断点**（10-13 实测发现）：还没学就让复习；「今天要做的事」只保留任务一个来源；读取接口不写数据、复习数字统一；资料章节识别；专注页语录。另外把这个循环做成回归测试 | `2026-10-13_core-loop-e2e-findings.md` §3、§4；**开头先做 10-14 方案 §1.2 的 `complete_task` 服务（LP1 的「完成时排章节复习」放在里面）；LP4 按 10-14 方案 §5 实现；LP4 之后做 10-14 方案 §9「学习方案：先出方案、确认后才建」** | LP1–LP5 各条验收通过，LP4 另加 10-14 方案 §5.7，§9 按 §9.10；接口版的循环测试 `backend/tests/e2e/test_learning_loop.py` 进 CI 并通过 |
| 6.6 | **A：功能闭环一致性**（10-13 另一份审查）：A01 任务评估和离线同步冲突、A02 评估可回看和幂等、A03 复习统计成 0、A04 记忆工具漏筛、A05 资料身份、A06 学习时段和教练对话的关联、A07（与 LP4 合并）、A08 今天页局部失败显示成「没有安排」；P01 调用模型时不占着数据库事务 | `2026-10-13_product-closure-performance-cli-audit.md` §5、§6；**A01、A02、A03、A06 的具体做法以 `2026-10-14_learning-closure-technical-design.md` §1–§4 为准；D5/§10 的多来源投影覆盖任何旧的 AI 分数直写章节掌握度公式** | 各条「验收」和 10-14 方案里对应的验收通过。内部顺序按 10-14 方案 §7：A01 → A02 → A03 → A04、A05、A08、P01 → A06。**A02、A06 的方案 10-14 已写好，用户确认后照做，不需要实施方另写**。P02、P03 先测量，没有实际问题就放到上线后 |
| 6.7 | **F：学习反馈**（10-13 新增，用户重点要求）：学习任务的「开始」进入学习；完成一律先评估；「出题考我」改为章节小测、逐题反馈；专注关联任务，结束时有信号和总结；复习每题都有反馈；掌握度变化看得见；今天页「今天的进展」；教练答题给结论并自动记录；**完成今天最后一件任务时弹出「今天的任务全部完成」，总结成果并提醒复习（F10，用户点名要求）；晚上还有复习没做时提醒一次（F11）** | `2026-10-13_learning-feedback-design.md` §3 | §4 验收：每个反馈界面都有「结果、变化、下一步」三部分；`selftest-feedback.mjs` 中英文都通过。**依赖 6.5 的 LP1、LP2 和 6.6 的 A01，所以放在 6.6 之后**。F1、F5 按 10-14 方案 §3.7 修订（评估保存时才结束学习时段）；F3 按 D2 分离主动小测；F6 按 D5 仅展示真实多证据投影产生的变化；F7/F11 复用统一复习统计；F10 除 `complete_task` 事件外按 D3 使用服务端跨设备展示认领 |
| 7 | 迁移演练和浏览器检查 | **10-15 起以 `2026-10-15_step7-rehearsal-browser-acceptance.md` 为准**（含 6.7 收尾前提、38→59 行数对比、恢复副本先清空 Key、假模型、整站学习循环脚本）；下面「第 7 步细节」的检查项已全部并入该文 §6 | 该文 §8 的通过标准 |
| 8 | 真实 Key 回归 | 教练方案 §17.4「真实 Key」三条；§16 表格里的场景各跑一遍；**用真实模型把最小学习循环跑一遍**（循环实测 §4「真实模型」） | 全部通过；Key 不落盘 |
| 9 | **部署上线**（先得到用户同意） | 记忆里的部署流程；本文 P5 | 见下面「第 9 步细节」 |
| 10 | **D：发布到新仓库**（先得到用户同意） | 本文 D；见下面「第 10 步细节」 | 私有仓库的 Actions 全绿，主页显示 MIT license |

**第 3 步细节**
- `backend/app/config.py:16` 和 `.env.example:75` 的更新清单地址，改为 `https://raw.githubusercontent.com/wlohf/Maieutor/main/release-manifest/latest.json`。
- `desktop/package.json` 的 `publish.repo` 改为 `Maieutor`，`owner` 不变。`productName`、`appId` 不改（见 P1）。
- `README.md` 里 3 处 `wlohf/Mnemox` 改掉。`desktop/src/runtimePaths.js` 和它的测试里如果是更新地址，也一起改。
- `SOURCE_CODE_URL` 已经是 `https://github.com/wlohf/Maieutor`，不用改。
- 核实：新仓库还是私有时，更新清单地址会返回 404，这时「检查更新」要安静失败，不弹错误，也不发通知（P5）。

**第 4 步细节**
- 按 R 的「README 首屏」从上到下重写 `README.md` 的开头。架构、技术栈、项目结构、「此次更新说明」移到 `docs/`，README 里留链接。
- 新增 `README.en.md`，首屏结构相同。两个文件顶部互相链接（English | 中文）。
- 删掉 README 里教人往 `.env` 填 AI Key 的内容：
  - 第 451–455 行、第 506–507 行的 `DEEPSEEK_API_KEY` / `DEEPSEEK_MODEL=deepseek-chat`；
  - 「首次使用建议流程」第 2 步；
  - 常见问题「AI 测试提示 API Key 未配置？」（约第 566–575 行）。
  - 统一改成一句：「AI 在网页里配置：首次登录引导，或 设置 → AI 模型，粘贴 Key 即可。」
- `.env.example` 的 AI 部分注明「登录用户不会使用这些 Key」，或者干脆删掉。
- 「在线体验」链接指向 `https://maieutor.wlohf.com`。
- 动图 1 按 R 的脚本，用 Playwright 在隔离实例上录：新账号 → 示例数据 → 今天页 → 证据 → 复习一张卡。截帧后用 ffmpeg 合成 GIF，不超过 20 秒、5 MB，放在 `docs/assets/`。
  - 录不出来就先放两张静态截图，并告诉用户。
  - 不要用线上的 `test` 账号录。

**第 5 步细节**（Q1 的四项，10-13 已核对，都还在）
1. 空白检查：
   - `.github/workflows/ci.yml:54` 的 `git diff --check "$DIFF_RANGE"`，在 `DIFF_RANGE` 从空树开始时跳过（第 36–38 行已经能判断出这种情况）；
   - 同时清理代码文件里的行尾空格（10-13 从空树算是 188 行，不含 `.md`）。**Markdown 不要动**。
2. 坏链接：`docs/project-functional-assessment-2026-09-28.md:42` 指向已删除的 `ObsidianLayout.tsx`，改成纯文字。
3. 浏览器验收：`ci.yml:370` 的 `npm run test:e2e`（`frontend/scripts/selftest-ui.mjs`）还在找旧页面的元素。二选一：
   - 改成测新页面的冒烟测试：登录 → 今天 → 教练 → 设置；
   - 或者先删掉这个 job，在本文 N 里记下以后补。
4. 密钥扫描：仓库放在个人账号 `wlohf` 下，`gitleaks/gitleaks-action@v2` 不需要 `GITLEAKS_LICENSE`，保持不变。
- 另外：`docs/daily-backup.md` 第 26、29 行的 `/home/cloudcli/projects/mnemox` 改成占位路径，例如 `/opt/maieutor`。
- 验收：在一个临时目录里 `git init` 并做一个 orphan 提交，按 CI 的空树范围逐项跑一遍，全部通过。

**第 7 步细节**
- 迁移演练：
  - 先用 `docker exec mnemox-db-1 pg_dump -U postgres -Fc study_assistant` 备份线上数据库，放到 `backups/`；
  - 恢复到一个临时的 `postgres:16-alpine` 容器（只绑定 127.0.0.1）；
  - 用 `git archive` 导出的代码跑 `run_migrations.py`，从 38 升到最新：46，加上 U1–U3 新增的迁移；
  - 用 `alembic.autogenerate.compare_metadata` 检查漂移：只有 `modify_comment` 类差异算正常；
  - 在这个副本上再跑一次 U3 的删除演练：删一个新建的测试用户，确认其他用户的数据行数不变（账号方案 U3.5 第 6 条）；
  - 测完删掉临时容器。
- 浏览器检查：在恢复出来的数据副本上起一个隔离实例，用 `test` 账号，加一个新注册的账号：
  - 桌面 1440 和手机 390px 两种宽度，中文、英文两种界面；
  - 页面：登录、首次引导、今天、教练（发一条消息）、设置 → AI 模型、设置 → 系统、通知铃铛、OAuth 授权页、隐私页；
  - 旧代码清理后的几处：账号方案 C5 第 4 条（笔记和计划的编辑器、侧栏专注计时、教练的模型选择）；
  - 账号功能：
    - 账号方案 U1.7 最后一段的完整流程：第一个账号成为管理员 → 邀请注册 → 重置链接 → 用新密码登录；
    - 修改密码、修改邮箱；
    - 用户管理的各个菜单项，390px 下是卡片列表；
    - U2 的邮件流程，用本机的假收件服务器；
    - U3 的导出下载、注销账号；
  - 时间：基础审计「T 的验收」第 5、6 条（把系统时区分别设成 Asia/Shanghai 07:30 和 America/New_York）；
  - 语言：基础审计「L 的验收」第 3 条，英文巡检脚本 `selftest-english.mjs` 跑通；第 4 条，英文提问；
  - 学习循环：跑浏览器版的循环脚本 `frontend/scripts/selftest-learning-loop.mjs`，中英文各一次（循环实测 §4）；
  - 学习反馈：跑 `frontend/scripts/selftest-feedback.mjs`，中英文各一次（学习反馈 §4）；在 390px 手机宽度下看一遍学习条、评估结果、章节小测的逐题结果、专注总结卡片；
  - 运行基础：
    - 无痕窗口打开首页，不弹「已过期」（O4）；
    - 切到别的标签页 10 分钟，没有同步请求（O5）；
    - 后端容器不是 root 运行，上传、图片、导出都正常（O8）；
  - 还要检查：浏览器标签标题；有 `mnemox_*` 本地草稿的老浏览器能正常打开，草稿还在（P6）。

**第 9 步细节**（先得到用户同意）
- 用户已经加了 `maieutor.wlohf.com` 的解析。部署前用 `dig` 确认它指向这台服务器。
- 部署：
  - 按固定版本流程：备份、给当前镜像打回滚标签、`git archive` 导出、带 `MNEMOX_REVISION` 构建；
  - 写 `output/<名字>/release.compose.yml` 和 `rollback.compose.yml`；
  - 执行 `up -d --no-deps --no-build`。**不要直接用 `:latest` 执行 `up`**。
  - Compose 项目名必须保持 `mnemox`，`up` 之前用 `docker volume ls` 核对卷名（P1）。
- 新增的配置项要核对 compose 的 `environment:` 列表有没有带上：例如 `SOURCE_CODE_URL`，以及账号方案新增的 `REGISTRATION_MODE`、`ADMIN_*`、`SMTP_*`、`EMAIL_*`、`ACCOUNT_EXPORT_RETENTION_HOURS`。`docker-compose.public.yml` 的 `PUBLIC_BASE_URL`、`CORS_ORIGINS` 改成新域名。
- 运维（基础审计 O1、O2）：
  - 部署后用 `docker inspect` 确认 backend、frontend 的重启策略是 `unless-stopped`，日志有上限；
  - 数据库容器执行 `docker update --restart unless-stopped mnemox-db-1`；要不要重建数据库容器让日志上限也生效，按 §5 第 13 项；
  - 按 `docs/daily-backup.md` 安装每日备份定时器（保留 14 份），手动触发一次，并在临时容器里恢复成功；
  - 如果做了 O8（不用 root 运行），先给三个数据卷改所有者，见基础审计 O8 第 2 点。
- 账号相关：
  - `REGISTRATION_MODE` 保持 `open`，推广时要让人能直接注册；
  - SMTP 按 §5 第 10 项：用户给了发信账号就写进根目录 `.env`，没给就不配，邮件相关入口会自动隐藏；
  - 部署完成后，运行 `docker compose exec backend python -m app.cli.accounts promote <用户名>` 指定管理员，用户名按 §5 第 11 项。
- 宿主机 Caddy：新建 `maieutor.wlohf.com` 站点块，照抄现有的；旧的 `mnemox.wlohf.com` 改成 `redir https://maieutor.wlohf.com{uri} 308`。改之前先备份 Caddyfile。
- 部署后验证：
  - 后端 `/health` 正常，迁移到最新；
  - 管理员能在 设置 → 用户管理 里看到 3 个已有用户；
  - 新旧两个域名都能访问，旧域名会跳转；
  - 前端的新 bundle 已经生效，`/api/system/public-config` 返回 200；
  - 卷名不变，数据都在。
- 最后提醒用户：在 ChatGPT 里删掉旧连接，用新地址重新添加一次（P5）。

**第 10 步细节**（先得到用户同意）
- 在服务器上生成一对只给这个仓库用的 SSH 密钥（ed25519），把公钥给用户。用户把它加到 `wlohf/Maieutor` 的 Settings → Deploy keys，并勾选 Allow write access。
- 用户在网页上新建空的私有仓库 `wlohf/Maieutor`：license 选 No license，README 和 .gitignore 都不勾。
- 按 D 第 1 步清单再检查一遍：个人文件不在，`sk-` 等密钥扫描干净。然后用当前 main 做一个 orphan 提交，只推送这一个 `main` 分支。本地仓库的完整历史不动。
- 私有状态下检查：Actions 全绿，主页显示「MIT license」。
- 推广当天：
  - 用户把仓库改为 Public；
  - 确认新仓库的更新清单地址能访问后，用户删除旧的 `wlohf/Mnemox`；
  - 用户随后可以删掉这把 deploy key。

**上线后再做（不在这次范围）**：
- 同步引擎的增量拉取（`updated_since` 游标，基础审计 O5 第 3 点）；
- 产品闭环审查的 P02、P03（第 6.6 步测量后没有实际问题的话），以及 §9「让 AI 通过命令行操作启问」；
- 复习改成「今天之内到期都算」这类产品规则的变化（基础审计 T2 末尾）；
- N 里的性能部分（首屏体积、字体子集），以及 `index.css` 旧样式清理（账号方案 C4）。旧代码清理已经挪到上线前的第 1.5 步；
- I 里的手机端；账号方案 §3 第 5 项列出的「不做」的内容；
- 教练设置里的「推理强度」选项（教练方案 §16「延迟」）；
- Q4 小问题；
- §3 的后续想法。
