# 2026-10-13 账号体系与前端旧代码清理方案

状态：**方案已写好，未实施**。代码基线 `4001b9e`，下面的行号都按这个提交；动手前先核对。

**10-13 用户决定：C 和 U1、U2、U3 全部在上线前做，推广推迟到这些完成以后。** 在上线清单（`2026-10-10_prelaunch-fix-plan.md` §6）里的位置：
- C 是第 1.5 步，排在改名之前；
- U1、U2、U3 分别是第 6.1、6.2、6.3 步，排在第 7 步的迁移演练和浏览器检查之前。

这份文档分两部分：
- **C：前端旧代码清理**。
- **U：账号体系**。分三批：
  - U1：不依赖邮件的基础能力；
  - U2：邮件；
  - U3：数据导出与注销。

实施方式和以前一样：
- 每一步动手前先核对代码；
- 每一步单独提交，只 add 自己改的文件；
- 测试和 LLM 无关，但涉及数据库的测试，SQLite 和 PostgreSQL 都要跑；
- 动线上、推送仓库之前，先得到用户同意。

---

## C. 前端旧代码清理

### C0. 现状（10-13 用工具核对）

**核对方法**：在 `git archive HEAD` 的快照上，用 TypeScript 编译器从 `src/main.tsx` 出发，列出所有被引用到的文件（脚本见附录 C）。这比按文件名搜索准确：动态 `import()` 也算在内，同名文件也不会混淆。

**结果**
- `src/` 下共有 326 个 TS/TSX 文件，从入口能追到 188 个。
- 旧目录 `components/`、`pages/`、`prototype/` 里，**只有 3 个文件还在用**：

  | 文件 | 谁在用 | 附带的文件 |
  | --- | --- | --- |
  | `components/MarkdownLiveEditor.tsx`（228 行） | `features/notes/NotesPage.tsx`、`NotePanels.tsx`，`features/plans/PlansPage.tsx`（懒加载 + 类型引用） | `components/MarkdownLiveEditor.css`、`components/MarkdownLiveEditor.test.tsx` |
  | `components/PomodoroTicker.tsx`（31 行） | `App.tsx:18` | 无测试 |
  | `components/Layout/chatModelOptions.ts`（9 行） | `features/coach/Composer.tsx:6` | `components/Layout/chatModelOptions.test.ts` |

- **没人引用的代码**：58 个文件，约 1.76 万行，清单见附录 A。
- **只测这些死代码的测试**：12 个，清单见附录 B。逐个用编译器核对过，它们全都在旧目录里（加上 `services/noteDraftBuffer.test.ts`），删掉不影响任何现有页面的测试。
- **只给原型用的入口**：`frontend/prototype.html` 指向 `src/prototype/main.tsx`，只在开发时能打开，不进生产构建；配套的截图脚本是 `frontend/scripts/shoot-prototype.mjs`。
- **只有死代码在用、或者谁都没用的依赖**（`frontend/package.json` 的 `dependencies`）：
  - 只有死代码在用：`antd`、`@ant-design/icons`、`dayjs`、`echarts-for-react`；
  - 源码里谁都没用：`echarts`、`@uiw/react-md-editor`、`react-grid-layout`、`@types/react-grid-layout`、`axios`、`follow-redirects`。
- `frontend/vite.config.ts` 里还留着 antd 的分包函数和集合（第 25–100 行左右），`vendor-charts`（`echarts`、`echarts-for-react`），以及 `vendor-markdown` 里的 `@uiw/react-md-editor`。

**为什么值得删**：这些代码不会打包给用户，所以不拖慢网站。代价都在仓库这边：
- 开源后开发者看到两套页面，分不清哪套在用；
- `npm install` 多装一批依赖，还要处理它们的安全告警；
- 人和 AI 都容易改错文件。例如旧的 `components/SettingsModal.tsx` 和现在的 `features/settings` 功能重叠。

### C1. 把 3 个还在用的文件搬到正确的位置

| 原位置 | 新位置 | 说明 |
| --- | --- | --- |
| `components/MarkdownLiveEditor.tsx`、`.css`、`.test.tsx` | `ui/MarkdownLiveEditor.tsx`、`ui/MarkdownLiveEditor.css`、`ui/MarkdownLiveEditor.test.tsx` | 笔记和计划共用，所以放进 `ui/` |
| `components/PomodoroTicker.tsx` | `features/focus/PomodoroTicker.tsx` | 属于专注功能 |
| `components/Layout/chatModelOptions.ts`、`.test.ts` | `features/coach/chatModelOptions.ts`、`.test.ts` | 只有教练输入框在用 |

关于编辑器：
- **不要**把它加进 `ui/index.tsx` 的统一导出。它引入了 Toast UI 编辑器、KaTeX、highlight.js 的样式，体积很大；加进统一导出后，所有 `import … from '../../ui'` 的页面都会把它打包进去。
- 继续按路径单独引用，并**保持懒加载**：`NotesPage.tsx:14` 和 `PlansPage.tsx:44` 现在都是 `lazy(() => import(...))`，只改路径。
- 类型引用（`import type { MarkdownLiveEditorHandle … }`）也改成新路径。
- 文件里的相对引用要跟着改：`'../lib/editorTaskMarkers'` → `'../lib/editorTaskMarkers'`（`ui/` 和 `components/` 同级，不变）；`'../ui/markdownEditor.css'` → `'./markdownEditor.css'`。

用 `git mv` 搬，保留文件历史。

### C2. 删除

1. 附录 A 的 58 个文件，附录 B 的 12 个测试。
2. 旧目录里的非代码文件：
   - `components/ChatMessageBubble.css`、`components/Layout/HomeWorkspace.css`；
   - `prototype/prototype.css`、`prototype/home/home.module.css`、`prototype/shell/panels.module.css`、`prototype/shell/shell.module.css`；
   - `components/ui/THIRD_PARTY_NOTICES.md`：它只说明 `ActionButton`、`FoldPanel` 两个组件的来源，这两个组件都在附录 A 里，一起删掉；
   - 注意：`app/shell/shell.module.css` 是**现在在用**的同名文件，不要删。
3. `frontend/prototype.html`、`frontend/scripts/shoot-prototype.mjs`。
4. 删完后，`src/components/`、`src/pages/`、`src/prototype/` 三个目录应该都空了，整个删除。
5. `scripts/selftest-ui.mjs`、`scripts/selftest-home.mjs` 找的是旧页面的元素。上线清单 §6 第 5 步会处理 CI 的 `test:e2e`：
   - 如果第 5 步已经改成新页面的冒烟测试，这里只删 `selftest-home.mjs`，以及 `package.json` 里的 `test:e2e:home`；
   - 如果第 5 步是删掉了那个 job，这里把两个脚本和 `package.json` 里对应的两条命令都删掉。
   - `selftest-core-loop.mjs`、`selftest-sync.mjs` 这次不动。实施时看一眼它们找的是不是旧页面元素，结论记在提交说明里。
6. 文档里指向这些文件的链接（例如 `docs/` 下提到 `pages/NotesPage.tsx`）：
   - 历史文档不改；
   - 只要 CI 的 Markdown 链接检查（只查本次改动的文件）不报错就行；
   - 在 `frontend/README.md` 里，如果提到了旧目录，改成现在的结构：`app/`、`features/`、`ui/`、`services/`、`stores/`、`lib/`。

### C3. 移除依赖，清理构建配置

1. 删完代码后，**重新**对每个候选依赖搜一遍 `frontend/src`、`frontend/scripts`、`frontend/vite.config.ts`、`frontend/index.html`，确认确实没人引用，再执行：
   `npm uninstall antd @ant-design/icons dayjs echarts echarts-for-react @uiw/react-md-editor react-grid-layout @types/react-grid-layout axios follow-redirects`
   - 有任何一个还被引用，就把它留下，并在提交说明里写明谁在用。
   - `package-lock.json` 由 npm 重新生成，一起提交。
2. `vite.config.ts`：
   - 删掉 antd 分包相关的全部代码：`antdOverlayModules`、`antdDataEntryModules`、`antdDataDisplayModules` 等集合，`getAntdChunk` 函数，以及 `manualChunks` 里调用它的那几行；
   - 删掉 `vendorChunks` 里的 `'vendor-charts'`；
   - `'vendor-markdown'` 里去掉 `'@uiw/react-md-editor'`。
3. `desktop/` 不受影响，不用改。

### C4. 这次不做

- `src/index.css`（3078 行）里有大量「旧组件兼容样式」，其中一部分新页面可能还在用。清理它需要逐页对比截图，风险比删代码大，**放到上线后**单独做。
- `main.tsx` 第 9 行的注释「Compatibility styles and token aliases for shared legacy components」先不改。

### C5. 验收

1. 用附录 C 的脚本重新做一遍可达分析：`components/`、`pages/`、`prototype/` 已经不存在；除测试文件和 `.d.ts` 外，没有引用不到的文件。如果还有，逐个说明原因，例如专门给某个脚本用的。
2. 在干净目录里 `npm ci` 成功；`npm run lint`、`npx tsc --noEmit`、`npm test`、`npm run build`、`npm run i18n:audit` 全部通过。
3. 对比删除前后 `npm run build` 的产物：`dist/assets` 的文件数和总大小应该不变或变小。变大就说明有东西被错误地打包进来了。
4. 浏览器检查（并入 §6 第 7 步）：
   - 笔记页的编辑器：输入、粘贴图片、任务勾选标记、数学公式、代码高亮；
   - 计划页的编辑器；
   - 侧栏的专注计时（开始一个番茄钟，再切换页面）；
   - 教练输入框的模型选择；
   - 再切到英文界面，把这几处看一遍。

---

## U. 账号体系

### U0. 现状（10-13 核对）

后端账号接口只有 5 个（`backend/app/routers/auth.py`）：注册、登录、退出、退出所有设备、`/me`。

**已经做好、这次不改的**：
- 密码用 bcrypt 存储，最少 12 位，不能包含用户名；
- 登录失败计数，连续失败会锁定账号，锁定状态存在数据库里；
- 登录接口限流（`middleware/security.py:20` 的 `_AUTH_CREDENTIAL_PATHS`）；
- 登录有效期 7 天，按设备退出（`jti` 加 `revoked_session_tokens`），退出所有设备用 `token_version`；
- 用户的 AI Key 在数据库里加密保存（`utils/secret_crypto.py`）；
- ChatGPT 连接（MCP、OAuth）校验 `users.is_active`（`mcp/auth.py:24`、`services/oauth_service.py:251`）。

**问题**

| # | 问题 | 位置 |
| --- | --- | --- |
| 1 | **忘记密码没有任何办法**：没有邮件找回，没有管理员，也没有重置脚本。自部署的人只能手动改数据库；在线体验的用户忘了密码，账号和数据都找不回来 | — |
| 2 | 不能修改密码，也不能修改邮箱 | — |
| 3 | 注册永远开放，没有关闭注册或邀请码的开关；也没有管理员角色。自部署到公网的人，任何人都能注册、占用他的存储 | `auth.py:132` |
| 4 | 邮箱只是摆设：必填、不能重复，但从不验证。别人可以先用你的邮箱注册，你自己反而注册不了；登录也只能用用户名 | `auth.py:149–153`、`:183` |
| 5 | 用户名区分大小写：`Test` 和 `test` 是两个账号（注册查重和登录都是精确匹配） | `auth.py:150`、`:183` |
| 6 | 不能注销账号，不能导出全部数据。`/api/analytics/export` 只导出学习报告的 CSV | `routers/analytics.py:520` |
| 7 | 数据删除没有基础：92 张表里，71 张有指向 `users` 的外键，其中 31 个外键**没有**设置删除行为；另有 5 张表有 `user_id` 字段但没有外键（`agent_action_confirmations`、`agent_execution_logs`、`agent_jobs`、`learning_events`、`user_profiles`）。直接删除用户会失败，或者留下孤儿数据 | `models/*` |

前端（`features/auth/LoginPage.tsx`）只有「登录 / 注册」两个模式。`shellStore.ts:13` 的 `SettingsSection` 类型里已经有 `'account'`，但设置对话框里没有对应的分区。

**线上数据**（10-13）：3 个用户，用户名和邮箱忽略大小写后都没有重复，所以 U1 的迁移可以直接执行。

### U-原则

1. **不配邮件服务也能完整使用**。大多数自部署的人不会配 SMTP：
   - 找回密码的兜底方式是**管理员生成的一次性重置链接**（网页上或命令行），管理员通过任何方式发给对方；
   - 配了 SMTP 和 `PUBLIC_BASE_URL` 后，才显示邮件相关的入口。
2. **一次性令牌只存哈希**：生成用 `secrets.token_urlsafe(32)`，数据库只存 SHA-256；一次性使用，有有效期。日志里不写令牌、邀请码和密码。
3. **敏感操作都要求输入当前密码**：修改密码、修改邮箱、注销账号、管理员删除用户。输错计入账号的登录失败次数，和登录共用锁定机制。
4. **不泄露账号是否存在**：登录、找回密码、注册的报错保持笼统。注册沿用「注册信息无法使用，请检查后重试」。
5. **一套密码规则**：新增 `validate_new_password(password, username)`，注册、修改、重置和命令行都用它。现有规则不变：长度 ≥ `AUTH_PASSWORD_MIN_LENGTH`、bcrypt 72 字节以内、不能包含用户名。修改密码时，还要求新密码和当前密码不同。
6. 不改：JWT 和 Cookie 机制、`token_version`/`jti` 吊销机制、bcrypt、登录锁定逻辑、用户名字符规则（`_USERNAME_RE`，2–50 位）。
7. 新文案中英文都给出。项目的做法是界面里直接写中文，英文写在 `en-US.json`，键就是中文原文。

### U1. 第 1 批：不依赖邮件的基础能力

#### U1.1 数据库（一个迁移，编号接在当时最新的之后）

`users` 表新增：

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `username_key` | String(50)，非空，唯一索引 | `username.strip().casefold()`，用于查重和登录。显示仍用 `username` 原样 |
| `is_admin` | Boolean，非空，默认 false | 管理员 |
| `last_login_at` | DateTime，可空 | 最近一次登录成功的时间（UTC） |
| `password_changed_at` | DateTime，可空 | |
| `invite_code_id` | Integer，可空，外键 `invite_codes.id`，`ON DELETE SET NULL` | 用哪个邀请码注册的 |

新建表：
- **`system_settings`**：站点级设置。
  - `key` String(64) 主键；`value` Text；`updated_at`；`updated_by_user_id` 外键 users，`ON DELETE SET NULL`。
  - 本批只用一个键：`registration_mode`。
- **`invite_codes`**：
  - `id`；`code_hash` String(64)，唯一；`code_hint` String(4)，邀请码末 4 位，用于列表显示；
  - `note` String(100)；`max_uses` Integer，默认 1；`used_count` Integer，默认 0；
  - `expires_at`；`revoked_at` 可空；`created_by_user_id` 外键，`SET NULL`；`created_at`。
- **`account_tokens`**：重置密码、邮箱验证等一次性令牌，U2 也用这张表。
  - `id`；`user_id` 外键，`CASCADE`；
  - `purpose` String(20)：取值 `password_reset`、`email_verify`、`email_change`；
  - `token_hash` String(64)，唯一；`target_email` String(200) 可空，U2 用；
  - `created_by_user_id` 外键，`SET NULL`，管理员生成时记录是谁；
  - `request_ip` String(64) 可空；`expires_at`；`used_at` 可空；`created_at`。
- **`account_events`**：账号安全和管理操作的记录。
  - `id`；`actor_user_id` 外键，`SET NULL`；`target_user_id` 外键，`SET NULL`；
  - `action` String(40)，取值见 U1.6；`detail` JSON（不写密码、令牌、邀请码原文）；`ip` String(64)；`created_at`。

迁移步骤：
1. 加字段，用 `username.strip().casefold()` 回填 `username_key`。
2. 检查 `username_key` 有没有重复：有就**停止迁移**，报错列出冲突的用户 ID，让管理员手动改名后重跑。不能自动改名。
3. 邮箱统一转小写回填，再检查重复，处理方式同上。
4. 建唯一索引，建新表。
5. SQLite 和 PostgreSQL 都要能跑。这个项目两种数据库共用一套表结构，迁移要在两种库上各测一次。
6. **已有的部署不会自动产生管理员**。部署后运行 `python -m app.cli.accounts promote <用户名>` 指定一个，见 U1.4。
   - 启动时如果有用户但没有管理员，打一条 warning：「还没有管理员账号。运行 python -m app.cli.accounts promote <用户名> 指定一个。」

#### U1.2 配置

`config.py` 新增以下配置，同时写进 `.env.example`（带注释），并核对 `docker-compose.yml` 的 `environment:` 列表有没有带上：
- `REGISTRATION_MODE: Literal['open', 'invite', 'closed'] = 'open'`：默认值。管理员在网页上改过以后，以数据库 `system_settings` 为准。
- `ADMIN_RESET_LINK_HOURS: int = 24`（范围 1–168）：管理员生成的重置链接的有效期。
- `ADMIN_SETUP_LINK_DAYS: int = 7`（范围 1–30）：管理员新建用户时，「设置密码」链接的有效期。

`GET /api/system/public-config`（`routers/system.py:48`）新增两个字段：
- `registration_mode`：当前**实际生效**的模式；
- `first_user`：`users` 表为空时为 true。

#### U1.3 接口

所有新接口的报错都用 `HTTPException(status, detail=中文)`，英文写在前端的 `en-US.json` 里。

**修改的接口**

1. `POST /api/auth/login`：
   - `username` 字段可以填用户名，也可以填邮箱：含 `@` 时按 `lower(email)` 查，否则按 `username_key` 查。
   - 失败的报错和限流不变。限流的键用输入值的 casefold。
   - 成功后写 `last_login_at`。
2. `POST /api/auth/register`：请求体新增可选字段 `invite_code`。处理顺序：
   1. `users` 表为空：直接允许，并且这个用户 `is_admin = true`，不管当前是什么注册模式。这样全新安装时，不会因为设成「关闭注册」而进不去。
   2. 模式为 `closed`：403「这个站点暂未开放注册，请联系管理员」。
   3. 模式为 `invite`：校验邀请码。规整方式：去掉空格和横线、转大写，再算哈希查表。必须存在、没有撤销、没有过期、`used_count < max_uses`。不满足就返回 400「邀请码无效或已用完」。
      - 校验和 `used_count + 1` 在同一个事务里完成。PostgreSQL 用 `SELECT … FOR UPDATE`，防止并发时超用。
      - 新用户记下 `invite_code_id`。
   4. 查重改用 `username_key` 和 `lower(email)`，报错保持笼统。
   5. 写一条 `account_events`：`user_registered`。
3. `GET /api/auth/me`：返回值新增 `is_admin`、`last_login_at`。U2 再加 `email_verified`、`pending_email`。

**新增：修改密码**

`POST /api/auth/password`，需要登录：
- 请求体：`{current_password, new_password}`；
- 当前密码错误：400「当前密码不正确」，计入登录失败次数，可能触发锁定；
- 新密码不符合规则：400，沿用注册时的报错；和当前密码相同：400「新密码不能和当前密码相同」；
- 成功：
  - 更新密码哈希和 `password_changed_at`；
  - `token_version + 1`，让其他所有设备退出；
  - **给当前设备签发新令牌并写入 Cookie**，当前设备保持登录；
  - 写 `account_events`：`password_changed`；
  - 返回 `{ok: true}`。

**新增：用重置链接设置新密码**（不需要登录）

- `GET /api/auth/password-reset/check?token=…`
  - 有效：返回 `{valid: true, username}`；
  - 无效：`{valid: false}`。不区分「不存在」「已用过」「已过期」。
- `POST /api/auth/password-reset/confirm`，请求体 `{token, new_password}`：
  - 令牌无效：400「链接无效或已过期，请重新获取」；
  - 密码不符合规则：400；
  - 成功：
    - 更新密码；
    - 当前令牌的 `used_at` 设为现在；**同一用户其他未使用的 `password_reset` 令牌全部作废**；
    - `token_version + 1`，所有设备退出；
    - 清空登录失败计数和锁定；
    - 写 `account_events`：`password_reset`；
    - 返回 `{ok: true}`。**不自动登录**。
- 这两个路径都加进 `middleware/security.py:20` 的 `_AUTH_CREDENTIAL_PATHS`，按登录接口的标准限流。

**新增：管理员接口**（新建 `routers/admin.py`，前缀 `/api/admin`）

- 新增依赖 `get_current_admin`：在 `get_current_user` 的基础上要求 `is_admin`，否则 403「需要管理员权限」。

| 接口 | 作用 | 规则 |
| --- | --- | --- |
| `GET /users?query=&page=1&page_size=50` | 用户列表 | 按用户名或邮箱模糊搜索。返回 `id, username, email, is_admin, is_active, created_at, last_login_at` 和 `total` |
| `POST /users`，请求体 `{username, email}` | 新建用户（主要给「关闭注册」模式用） | 用户名和邮箱规则同注册；密码设为一个随机且无法登录的哈希（随机 32 字节）；同时生成一个有效期 `ADMIN_SETUP_LINK_DAYS` 的 `password_reset` 令牌。返回 `{user, token, expires_at}`。事件 `user_created_by_admin` |
| `POST /users/{id}/reset-link` | 生成重置密码链接 | 作废这个用户之前未使用的重置令牌，再生成一个有效期 `ADMIN_RESET_LINK_HOURS` 的新令牌。返回 `{token, expires_at}`。完整链接由前端用 `window.location.origin` 拼接，后端不拼，也就不依赖 `PUBLIC_BASE_URL`。事件 `reset_link_created` |
| `PATCH /users/{id}`，请求体 `{is_active?, is_admin?}` | 停用、恢复、设为或取消管理员 | 不能停用或降级自己：400「不能停用或降级你自己」。降级或停用后如果一个有效的管理员都不剩：400「至少要保留一个管理员」。停用时 `token_version + 1`；ChatGPT 连接由 `is_active` 校验自动失效。事件 `user_disabled`、`user_enabled`、`admin_granted`、`admin_revoked` |
| `GET /settings` | 站点设置 | 返回 `{registration_mode, registration_mode_source: 'env' 或 'admin'}`，U2 再加邮件状态 |
| `PUT /settings`，请求体 `{registration_mode}` | 修改注册方式 | 写入 `system_settings`。事件 `registration_mode_changed`，`detail` 里记录新旧值 |
| `GET /invites` | 邀请码列表 | 返回 `id, note, code_hint, max_uses, used_count, expires_at, revoked_at, created_at`，以及计算出的 `status`：`active`、`used_up`、`expired`、`revoked` |
| `POST /invites`，请求体 `{note?, max_uses: 1–100，默认 1, expires_in_days: 1–90，默认 7}` | 生成邀请码 | 邀请码是 12 个字符，取自去掉了易混字符的字母表（不含 0、O、1、I、L），显示成 `ABCD-EFGH-JKMN` 的样子。**原文只在这次响应里返回一次**，返回 `{invite, code}`。事件 `invite_created` |
| `DELETE /invites/{id}` | 撤销邀请码 | 设置 `revoked_at`。事件 `invite_revoked` |
| `GET /events?limit=50` | 最近的账号操作 | 按时间倒序，返回操作者和目标的用户名（用户已删除时为 null） |

#### U1.4 命令行（服务器上的兜底）

新建 `backend/app/cli/accounts.py`，用 `python -m app.cli.accounts <子命令>` 运行，用标准库 `argparse` 写。
- 数据库连接复用 `app.database`；
- 每条命令执行完都写 `account_events`，`actor_user_id` 为 null，`detail` 里记 `{"via": "cli"}`。

| 子命令 | 作用 |
| --- | --- |
| `list` | 列出用户：ID、用户名、邮箱、管理员、停用、最近登录 |
| `promote <用户名>` / `demote <用户名>` | 设为或取消管理员。`demote` 同样不能去掉最后一个管理员 |
| `reset-link <用户名>` | 生成重置链接（有效期 `ADMIN_RESET_LINK_HOURS`）。配了 `PUBLIC_BASE_URL` 时打印完整链接；没配时打印 `/reset-password?token=…`，并提示「在前面加上你的站点地址」 |
| `set-password <用户名>` | 用 `getpass` 输入两次新密码，按 `validate_new_password` 校验；成功后 `token_version + 1` 并清空锁定 |
| `set-registration <open\|invite\|closed>` | 修改注册方式，写入 `system_settings` |
| `delete <用户名> --yes`（U3） | 删除用户和全部数据，见 U3.3 |

用户名查找一律用 `username_key`，不区分大小写。

README「常见问题」新增一条「忘记密码怎么办？」，写清两种方式：
- 让管理员在「设置 → 用户管理」里生成重置链接；
- 自己是管理员时，在服务器上运行：
  - Docker：`docker compose exec backend python -m app.cli.accounts reset-link <用户名>`；
  - Windows 一键启动：在 `backend` 目录用项目自带的 Python 运行同一条命令。

`README.en.md` 写同样的内容。

#### U1.5 前端

**1）登录页**（`features/auth/LoginPage.tsx`）
- 新增 `usePublicConfig()` 读取 `registration_mode`、`first_user`。上线清单 P 里已经计划了这个 hook；如果那时已经有了，就复用。
- 登录模式：
  - 第一个输入框的标签从「用户名」改为「用户名或邮箱」，`autoComplete="username"`。
  - 密码框下方右侧加一个文字按钮「忘记密码？」，点开后在卡片内切换成「找回密码」视图。下面是 U1 时的内容；U2 配了邮件以后，见 U2.4。
    - 标题：「找回密码」
    - 正文：「请联系这个站点的管理员，为你生成一个重置密码的链接。」
    - 第二段：「如果你就是管理员，在服务器上运行：」，下面是一个代码块 `python -m app.cli.accounts reset-link <你的用户名>`，加一个复制按钮。
    - 底部按钮「返回登录」。
- 注册模式：
  - `registration_mode === 'closed'` 且 `first_user` 为 false 时，「登录 / 注册」切换里**隐藏「注册」**，表单下方加一行说明文字「这个站点暂未开放注册。」；
  - `registration_mode === 'invite'` 时，在邮箱下面加一个字段「邀请码」，必填，提示「向站点管理员索取。」，`autoComplete="off"`；
  - `first_user` 为 true 时，表单上方显示 `Notice`（info）：「这是这个站点的第一个账号，它会成为管理员。」
  - URL 带 `?invite=XXXX` 时，自动切到注册模式并填好邀请码。
- 前端校验和后端规则保持一致。

**2）新页面 `/reset-password`**
- 新建 `features/auth/ResetPasswordPage.tsx`，复用 `login.module.css` 的卡片布局。
- 在 `App.tsx` 里和 `/login`、`/privacy` 并列，作为**公开路由**，不包在 `AuthGate` 里。
- 打开时：从 URL 读出 `token` 放进组件状态，**立即**用 `history.replaceState` 把 URL 里的 `token` 去掉，避免它留在浏览器历史里或被带进 Referer。然后调用 `check`。
- 链接无效：
  - `Notice`（error）：「链接无效或已过期。请重新获取。」
  - 按钮「返回登录」。
- 链接有效：
  - 标题「设置新密码」；
  - 引导语「为 {username} 设置一个新密码。保存后，所有设备都需要重新登录。」；
  - 字段「新密码」（提示「至少 12 位，不要包含用户名。」，`autoComplete="new-password"`）、「确认新密码」；
  - 按钮「保存新密码」；
  - 成功后 toast「密码已更新，请用新密码登录。」，跳转到 `/login`，并预填用户名。
- 已登录的用户打开这个页面也照常处理，不自动跳走。

**3）设置 → 新分区「账号」**（`features/settings/sections/AccountSection.tsx`）
- 在 `SettingsDialog.tsx:17` 的 `SECTIONS` **最前面**加一项：
  `{ key: 'account', label: '账号', icon: <UserRound />, title: '账号', desc: '登录信息、密码，以及你的数据。' }`
  并在第 82 行附近渲染 `<AccountSection />`。
- 内容按 `Group` 分组，沿用其他分区的 `Group`、`Rows`、`Row` 组件：
  1. **基本信息**
     - 「用户名」：显示文字，下方说明「用户名用于登录，暂不支持修改。」
     - 「邮箱」：显示文字，右侧按钮「修改」，打开下面的「修改邮箱」对话框。
       - U1 的对话框：字段「新邮箱」「当前密码」，按钮「保存」；成功后 toast「邮箱已修改」。
       - 对应的后端接口在 U2.3：没配邮件时直接生效。如果 U1 先上线，可以先用 U2.3 里「未配置邮件」的那个分支。
     - 「注册时间」：按界面语言格式化。
     - 是管理员时，用户名旁边显示 `Badge`「管理员」。
  2. **密码**
     - Row「修改密码」，说明「修改后其他设备需要重新登录，当前设备保持登录。」，按钮「修改密码」。
     - 对话框字段：「当前密码」「新密码」（提示同注册）「确认新密码」，按钮「保存」。
     - 成功：toast「密码已修改」。桌面版如果保存过登录信息，调用 `clearSavedLogin()` 清掉旧密码。
  3. **登录设备**
     - 把 `SystemSection.tsx:143–149` 的「退出所有设备」整行**移到这里**，文案不变，并从「系统与更新」里删掉。
  4. U3 再加「你的数据」和「危险操作」两组，见 U3.4。
- 侧栏账户菜单（`app/shell/Sidebar.tsx:168`）在「设置」上面加一项：
  `{ key: 'account', label: '账号', icon: <UserRound />, onSelect: () => openSettings('account') }`

**4）设置 → 新分区「用户管理」**（`features/settings/sections/AdminSection.tsx`，**只有 `user.is_admin` 时才显示**）
- `SECTIONS` 里加在「系统与更新」前面：
  `{ key: 'admin', label: '用户管理', icon: <ShieldCheck />, title: '用户管理', desc: '这个站点的注册方式和用户。只有管理员能看到。' }`
- `shellStore.ts:13` 的 `SettingsSection` 类型加上 `'admin'`。
- 不是管理员的人，就算通过 `openSettings('admin')` 进来，也显示第一个分区。
- 分组：
  1. **注册方式**：用 `RadioCards` 三选一，选中后立即保存，成功后 toast「已保存」。
     - 「开放注册」：「任何人都可以注册。」
     - 「仅限邀请」：「需要邀请码才能注册。」
     - 「关闭注册」：「只能由管理员新建账号。」
     - `registration_mode_source === 'env'` 时，下方加一行说明：「当前使用的是环境变量 REGISTRATION_MODE 的设置；在这里修改后，以这里为准。」
  2. **邀请码**：
     - 按钮「生成邀请码」，打开对话框：
       - 字段「备注（可选）」「可用次数」（1–100，默认 1）「有效期（天）」（1–90，默认 7），按钮「生成」；
       - 生成后，对话框里显示邀请码（等宽字体）和「复制」按钮；再显示邀请链接 `${origin}/login?invite=CODE` 和「复制链接」按钮；
       - 底部说明「邀请码只显示这一次，关掉后就看不到了。」
     - 列表：备注、`····ABCD`、已用 / 次数、到期时间、状态。状态用 Badge：有效、已用完、已过期、已撤销。有效的那一行末尾有按钮「撤销」，点了先弹 `Confirm`「撤销后这个邀请码就不能再用了。」
     - 注册方式不是「仅限邀请」时，这一组照常显示，顶部加一行说明「当前注册方式不需要邀请码。」
  3. **用户**：
     - 顶部：搜索框「搜索用户名或邮箱」，右侧按钮「新建用户」。
     - 表格列：用户名（后面跟 Badge「管理员」或「已停用」）、邮箱、注册时间、最近登录（没有就显示「从未登录」）。
     - 每行末尾一个「⋯」菜单（`Menu`）：
       - 「生成重置密码链接」
       - 「设为管理员」或「取消管理员」
       - 「停用账号」或「恢复账号」
       - 「删除账号」（U3）
     - 「新建用户」对话框：字段「用户名」「邮箱」，按钮「创建」。成功后显示：
       - 「账号已创建。把下面的链接发给对方，用来设置密码（{n} 天内有效）：」
       - 链接，加一个「复制」按钮。
     - 「生成重置密码链接」的结果对话框：
       - 「把这个链接发给 {username}，对方打开后可以设置新密码。链接 {n} 小时内有效，只能用一次。」
       - 链接，加一个「复制」按钮；
       - 说明「生成新链接后，之前的链接会失效。」
     - 「停用账号」先弹 `Confirm`：「停用后，{username} 会立即在所有设备上退出，并且无法再登录。数据会保留，可以随时恢复。」
     - 后端返回的保护性错误（不能停用自己、至少保留一个管理员）直接用 toast 显示。
  4. **最近操作**：显示最近 20 条，每条格式是「时间 · 操作者 · 动作」。动作文案见 U1.6；操作者为 null 时显示「服务器命令行」。
- 手机宽度（390px）：表格改成卡片列表，每张卡片显示用户名、邮箱、两个时间，右上角是「⋯」菜单。

**5）类型和状态**
- `services/authApi.ts` 的 `UserInfo` 加上 `is_admin: boolean`、`last_login_at: string | null`。
- 新建 `services/adminApi.ts`，封装 U1.3 的管理员接口，全部走 `apiFetch`。

#### U1.6 文案（中文 → 英文，写进 `en-US.json`）

| 中文 | English |
| --- | --- |
| 用户名或邮箱 | Username or email |
| 忘记密码？ | Forgot password? |
| 找回密码 | Reset your password |
| 请联系这个站点的管理员，为你生成一个重置密码的链接。 | Ask the admin of this site to create a password reset link for you. |
| 如果你就是管理员，在服务器上运行： | If you're the admin, run this on the server: |
| 返回登录 | Back to sign in |
| 这个站点暂未开放注册。 | Sign-ups are closed on this site. |
| 邀请码 | Invite code |
| 向站点管理员索取。 | Ask the site admin for one. |
| 这是这个站点的第一个账号，它会成为管理员。 | This is the first account on this site. It will be the admin. |
| 链接无效或已过期。请重新获取。 | This link is invalid or has expired. Please request a new one. |
| 设置新密码 | Set a new password |
| 为 {0} 设置一个新密码。保存后，所有设备都需要重新登录。 | Set a new password for {0}. You'll be signed out on all devices. |
| 确认新密码 | Confirm new password |
| 保存新密码 | Save new password |
| 密码已更新，请用新密码登录。 | Password updated. Sign in with your new password. |
| 账号 | Account |
| 登录信息、密码，以及你的数据。 | Sign-in details, password, and your data. |
| 用户名用于登录，暂不支持修改。 | Your username is used to sign in and can't be changed yet. |
| 修改邮箱 | Change email |
| 新邮箱 | New email |
| 当前密码 | Current password |
| 邮箱已修改 | Email updated |
| 修改密码 | Change password |
| 修改后其他设备需要重新登录，当前设备保持登录。 | Other devices will be signed out. This one stays signed in. |
| 新密码 | New password |
| 密码已修改 | Password changed |
| 管理员 | Admin |
| 用户管理 | Users & access |
| 这个站点的注册方式和用户。只有管理员能看到。 | Sign-up settings and users for this site. Only admins can see this. |
| 注册方式 | Sign-ups |
| 开放注册 | Open |
| 任何人都可以注册。 | Anyone can sign up. |
| 仅限邀请 | Invite only |
| 需要邀请码才能注册。 | An invite code is required to sign up. |
| 关闭注册 | Closed |
| 只能由管理员新建账号。 | Only admins can create accounts. |
| 当前使用的是环境变量 REGISTRATION_MODE 的设置；在这里修改后，以这里为准。 | Currently using the REGISTRATION_MODE environment variable. Changes made here take precedence. |
| 生成邀请码 | Create invite code |
| 备注（可选） | Note (optional) |
| 可用次数 | Uses |
| 有效期（天） | Valid for (days) |
| 邀请码只显示这一次，关掉后就看不到了。 | This code is shown only once. |
| 复制链接 | Copy link |
| 当前注册方式不需要邀请码。 | Invite codes aren't required with the current sign-up setting. |
| 撤销 | Revoke |
| 撤销后这个邀请码就不能再用了。 | Once revoked, this code can't be used. |
| 有效 / 已用完 / 已过期 / 已撤销 | Active / Used up / Expired / Revoked |
| 搜索用户名或邮箱 | Search username or email |
| 新建用户 | New user |
| 从未登录 | Never |
| 最近登录 | Last sign-in |
| 生成重置密码链接 | Create password reset link |
| 设为管理员 / 取消管理员 | Make admin / Remove admin |
| 停用账号 / 恢复账号 | Disable account / Enable account |
| 账号已创建。把下面的链接发给对方，用来设置密码（{0} 天内有效）： | Account created. Send this link so they can set a password (valid for {0} days): |
| 把这个链接发给 {0}，对方打开后可以设置新密码。链接 {1} 小时内有效，只能用一次。 | Send this link to {0} to set a new password. It works once and expires in {1} hours. |
| 生成新链接后，之前的链接会失效。 | Creating a new link invalidates earlier ones. |
| 停用后，{0} 会立即在所有设备上退出，并且无法再登录。数据会保留，可以随时恢复。 | {0} will be signed out everywhere and can't sign in. Their data is kept, and you can enable the account again anytime. |
| 最近操作 | Recent activity |
| 服务器命令行 | Server command line |
| 需要管理员权限 | Admin access required |
| 不能停用或降级你自己 | You can't disable or demote yourself |
| 至少要保留一个管理员 | At least one admin is required |
| 这个站点暂未开放注册，请联系管理员 | Sign-ups are closed on this site. Contact the admin. |
| 邀请码无效或已用完 | Invalid or used-up invite code |
| 当前密码不正确 | Current password is incorrect |
| 新密码不能和当前密码相同 | The new password must be different from the current one |
| 链接无效或已过期，请重新获取 | This link is invalid or has expired. Please request a new one. |

后端报错是中文字符串，前端显示时会经过翻译表；上面已经把它们列进来了。带 `{0}`、`{1}` 的文案用 `src/i18n/index.ts` 里的 `trf(模板, [参数])`（例：`trf('还剩 {0} 天', [3])`），模板原文作为 `en-US.json` 的键。

「最近操作」里各个 `action` 的显示文案：

| action | 中文 | English |
| --- | --- | --- |
| `user_registered` | 注册了账号 | signed up |
| `user_created_by_admin` | 新建了用户 {target} | created user {target} |
| `password_changed` | 修改了密码 | changed their password |
| `password_reset` | 通过链接重置了密码 | reset their password via link |
| `reset_link_created` | 为 {target} 生成了重置链接 | created a reset link for {target} |
| `user_disabled` / `user_enabled` | 停用了 / 恢复了 {target} | disabled / enabled {target} |
| `admin_granted` / `admin_revoked` | 把 {target} 设为管理员 / 取消了 {target} 的管理员 | made {target} an admin / removed admin from {target} |
| `registration_mode_changed` | 把注册方式改为「{mode}」 | changed sign-ups to "{mode}" |
| `invite_created` / `invite_revoked` | 生成了 / 撤销了邀请码 ····{hint} | created / revoked invite ····{hint} |
| `email_changed`（U2） | 修改了邮箱 | changed their email |
| `account_deleted`（U3） | 删除了账号 #{id} | deleted account #{id} |

#### U1.7 验收

后端测试，新建 `tests/test_accounts_u1.py`，SQLite 和 PostgreSQL 各跑一次：
1. 用户名不区分大小写：已有 `Alice` 时，注册 `alice` 被拒；用 `ALICE` 或邮箱登录都能成功；显示的仍然是 `Alice`。
2. 迁移：库里有 `Bob` 和 `bob` 时，迁移失败，报错里列出这两个 ID。
3. 第一个注册的用户是管理员，第二个不是。模式为 `closed` 时，第一个用户仍然能注册。
4. `closed` 模式下注册返回 403。`invite` 模式下：没有邀请码、错误的邀请码、已过期的、已撤销的、已用完的都被拒；有效的能用，`used_count` 加 1。两个请求并发抢最后一次名额时，只成功一个（PostgreSQL）。
5. 修改密码：
   - 当前密码错误会计入失败次数，连续 5 次触发锁定；
   - 成功后，旧令牌在其他设备上返回 401；当前设备的新 Cookie 可以用；
   - 新旧密码相同被拒。
6. 重置链接：
   - 能用一次，第二次被拒；过期后被拒；
   - 生成新链接后，旧链接失效；
   - 重置成功后，所有设备退出，登录锁定被清除；
   - 数据库里没有令牌原文，日志里也没有。
7. 管理员接口：非管理员一律 403；不能停用或降级自己；不能去掉最后一个管理员；停用后该用户的令牌和 ChatGPT（MCP）访问都失效。
8. 命令行：`promote`、`reset-link`、`set-password`、`set-registration` 都能用，并且写了 `account_events`。
9. `public-config` 返回正确的 `registration_mode` 和 `first_user`。

前端测试：
- 登录页在三种注册模式下和 `first_user` 时的显示；
- `/reset-password` 读完 token 后，URL 里不再带 token；
- 账号分区修改密码的流程；
- 用户管理分区只对管理员显示。

浏览器检查（桌面和 390px，中英文）：
- 全新安装：注册第一个账号 → 成为管理员 → 改成「仅限邀请」→ 生成邀请码 → 在无痕窗口用邀请链接注册 → 管理员生成重置链接 → 在无痕窗口用链接改密码 → 用新密码登录。

### U2. 第 2 批：邮件（可选配置）

#### U2.1 配置

`config.py` 和 `.env.example` 新增以下配置，并核对 compose 有没有带上：

| 配置 | 默认 | 说明 |
| --- | --- | --- |
| `SMTP_HOST` | 空 | 为空时，所有邮件功能都关闭 |
| `SMTP_PORT` | 587 | |
| `SMTP_USERNAME` / `SMTP_PASSWORD` | 空 | |
| `SMTP_FROM` | 空 | 例如 `启问 <no-reply@example.com>` |
| `SMTP_SECURITY` | `starttls` | 取值 `starttls`、`ssl`、`none` |
| `SMTP_TIMEOUT_SECONDS` | 15 | |
| `EMAIL_RESET_TOKEN_MINUTES` | 30 | 邮件里重置链接的有效期 |
| `EMAIL_VERIFY_TOKEN_HOURS` | 48 | 验证链接的有效期 |

**邮件功能开启的条件**：`SMTP_HOST`、`SMTP_FROM`、`PUBLIC_BASE_URL` 三个都配了。
- 邮件里的链接**只能**用 `PUBLIC_BASE_URL` 拼接，不能用请求头里的 Host，避免 Host 头注入把链接指向攻击者的网站。
- `public-config` 新增 `email_enabled`。

#### U2.2 发信模块

- 新建 `services/mailer.py`，提供 `async send_mail(to, subject, text, html=None)`：
  - 用标准库 `smtplib` 和 `email.message.EmailMessage`，放在 `run_in_threadpool` 里执行，**不新增依赖**；
  - 失败时记 warning（只记收件域名和用途，不记令牌），然后抛出；调用方决定要不要告诉用户。
- 新建 `services/mail_templates.py`，中英两套模板。语言选择：优先用 `users.locale`（基础审计 L2，先于本批完成），没有时再看请求头 `X-Mnemox-Locale`。纯文本为主，HTML 版只做简单排版，不加载外部资源。
  - **重置密码**：主题「重置你的启问密码」/ "Reset your Maieutor password"。正文：说明链接 {n} 分钟内有效、只能用一次；如果不是本人操作，忽略这封邮件即可。
  - **验证邮箱**：主题「验证你的邮箱」/ "Verify your email"。
  - **修改邮箱（发到新邮箱）**：主题「确认你的新邮箱」/ "Confirm your new email"。
  - **安全提醒（发到旧邮箱或当前邮箱）**：密码已修改、邮箱修改已申请。正文最后都加一句：「如果不是你本人操作，请立即修改密码，并联系站点管理员。」

#### U2.3 数据库与接口

`users` 表新增两个字段：`email_verified_at` DateTime 可空，`pending_email` String(200) 可空。已有用户都算未验证。

| 接口 | 作用 | 规则 |
| --- | --- | --- |
| `POST /api/auth/password-reset/request`，请求体 `{login}`，不需要登录 | 发送重置邮件 | 邮件功能没开启：400「这个站点没有开启邮件找回，请联系管理员」。开启了：**不管账号存不存在，都返回 200**，`{ok: true}`。账号存在并且有邮箱时，生成 `password_reset` 令牌（有效期 `EMAIL_RESET_TOKEN_MINUTES`），发邮件到 `users.email`。同一个账号 1 小时内最多发 3 封，超过的静默丢弃。加进 `_AUTH_CREDENTIAL_PATHS` |
| `POST /api/auth/email/verify/send`，需要登录 | 发送验证邮件 | 已验证：400「邮箱已经验证过了」。1 小时最多 3 封，超过 429「发送太频繁，请稍后再试」 |
| `POST /api/auth/email/verify/confirm`，请求体 `{token}`，不需要登录 | 确认验证 | `email_verify` 令牌：`target_email` 必须等于用户当前的邮箱，然后写 `email_verified_at`。`email_change` 令牌：把 `pending_email` 设为正式邮箱，`email_verified_at = now`，清空 `pending_email`，此时再查一次邮箱是否被占用（被占用就 400「这个邮箱无法使用」）。令牌无效：400「链接无效或已过期，请重新获取」。加进 `_AUTH_CREDENTIAL_PATHS` |
| `POST /api/auth/email/change`，请求体 `{current_password, new_email}`，需要登录 | 修改邮箱 | 当前密码错误：400，计入失败次数。新邮箱和当前相同：400「新邮箱和当前邮箱相同」。已被占用：400「这个邮箱无法使用」。**邮件功能开启**：写 `pending_email`，发 `email_change` 令牌到新邮箱，给旧邮箱发安全提醒，返回 `{status: 'pending'}`。**没开启**：直接修改，`email_verified_at = null`，返回 `{status: 'changed'}`。事件 `email_changed` |
| `DELETE /api/auth/email/pending`，需要登录 | 取消待验证的新邮箱 | 清空 `pending_email`，作废对应的令牌 |
| `POST /api/admin/email/test`，管理员 | 发测试邮件 | 发到管理员自己的邮箱，失败时把 SMTP 的错误类型返回给管理员（不含密码） |

其他改动：
- 注册成功、而且邮件功能开启时，自动发一封验证邮件。发信失败不影响注册。
- 修改密码（U1.3）成功后，邮件功能开启时给账号邮箱发「密码已修改」的安全提醒。
- `GET /api/auth/me` 新增 `email_verified`（布尔值）、`pending_email`。
- `GET /api/admin/settings` 新增 `email_enabled`、`smtp_host`（只返回主机名）、`public_base_url_set`。

#### U2.4 前端

- 登录页的「找回密码」视图，在 `email_enabled` 为 true 时改成：
  - 字段「用户名或邮箱」，按钮「发送重置邮件」；
  - 发送后显示 `Notice`（success）：「如果这个账号存在并且填写过邮箱，重置链接已经发出，{n} 分钟内有效。没收到的话，看看垃圾邮件。」
  - 底部保留一行小字：「收不到邮件？也可以请管理员为你生成重置链接。」
- 新页面 `/verify-email`（`features/auth/VerifyEmailPage.tsx`，公开路由）：
  - 读 token、去掉 URL 里的 token、调用 `confirm`；
  - 成功：「邮箱已验证。」/「新邮箱已生效。」，按钮「继续」：已登录去 `/today`，没登录去 `/login`；
  - 失败：显示无效链接的提示。
- 账号分区的「邮箱」那一行：
  - 邮箱后面加 Badge「已验证」或「未验证」；
  - 未验证、并且邮件功能开启时，下方显示 `Notice`（info）：「邮箱还没有验证。验证后可以用邮件找回密码。」，加按钮「发送验证邮件」；
  - 有 `pending_email` 时显示：「待验证：{pending_email}」，加两个按钮「重新发送」「取消」；
  - 「修改邮箱」对话框：邮件功能开启时，提交后的提示改为「验证邮件已发到 {new}。点击邮件里的链接后，新邮箱才会生效。」
- 用户管理分区新增一组「邮件」：
  - Row「邮件服务」：「已配置（{host}）」，或「未配置：在 .env 里设置 SMTP_HOST、SMTP_FROM 等，然后重启。」
  - Row「站点地址 PUBLIC_BASE_URL」：「已设置」或「未设置：邮件里的链接需要它。」
  - 按钮「发送测试邮件」：成功 toast「测试邮件已发送到 {email}」，失败 toast 显示错误类型。
- 新增文案的英文：
  - 「发送重置邮件」→ "Send reset email"
  - 「如果这个账号存在并且填写过邮箱，重置链接已经发出，{0} 分钟内有效。没收到的话，看看垃圾邮件。」→ "If the account exists and has an email, we've sent a reset link. It expires in {0} minutes. Check your spam folder if it doesn't arrive."
  - 「收不到邮件？也可以请管理员为你生成重置链接。」→ "No email? The site admin can also create a reset link for you."
  - 「已验证 / 未验证」→ "Verified / Unverified"
  - 「邮箱还没有验证。验证后可以用邮件找回密码。」→ "Your email isn't verified yet. Verify it to reset your password by email."
  - 「发送验证邮件」→ "Send verification email"
  - 「待验证：{0}」→ "Pending: {0}"
  - 「验证邮件已发到 {0}。点击邮件里的链接后，新邮箱才会生效。」→ "We sent a verification link to {0}. Your new email takes effect once you click it."
  - 「邮箱已验证。」→ "Email verified."
  - 「新邮箱已生效。」→ "Your new email is now active."
  - 「继续」→ "Continue"
  - 「发送测试邮件」→ "Send test email"
  - 「这个站点没有开启邮件找回，请联系管理员」→ "Email reset isn't enabled on this site. Contact the admin."
  - 「这个邮箱无法使用」→ "This email can't be used"
  - 「发送太频繁，请稍后再试」→ "Too many requests. Please try again later."

#### U2.5 验收

- 测试里用 `aiosmtpd` 起一个本地假 SMTP 服务器（只加进测试依赖；Python 3.12 已经没有标准库的 `smtpd`），断言邮件内容和链接。
- 用例：
  - 找回密码时，不存在的账号也返回 200，并且不发信；同一账号 1 小时内第 4 封不发；
  - 邮件里的链接以 `PUBLIC_BASE_URL` 开头，伪造请求头 `Host: evil.example` 不影响链接；
  - 修改邮箱的完整流程，以及新邮箱在确认那一刻已被别人占用的情况；
  - SMTP 不可用时，注册照常成功；
  - 测试邮件接口。
- 浏览器检查：在本机用 MailHog 之类的工具收信，走一遍「忘记密码 → 收信 → 重置 → 登录」和「修改邮箱 → 验证」。

### U3. 第 3 批：导出全部数据与注销账号

#### U3.1 数据归属解析（导出和删除共用）

新建 `services/account_data_graph.py`，根据 `Base.metadata` 自动推出每张表的数据怎么归属到用户，**不手写表清单**：
1. 表里有 `user_id` 字段（不管有没有外键）：直接归属，条件是 `user_id = :uid`。
2. 没有 `user_id`，但有外键指向某张已归属的表：通过父表归属，条件是 `fk IN (父表中属于这个用户的 id)`。递归处理，比如 `chapters` 通过 `materials` 归属。
> **10-14 已核对完第 3、4 点**：结论见 `2026-10-14_learning-closure-technical-design.md` §6.1，以那里为准。要点：11 张经父表归属，都能自动推出；`output_evaluations` 的两个父外键都是 `SET NULL`，会变成无主数据，要加 `user_id`；`review_schedule_merge_audit` 要专门处理。下面第 3、4 点保留作记录。

3. 有几张表要人工确认归属：10-13 用元数据查到，下面这些既没有 `user_id`，也没有直接指向 `users` 的外键，实施时逐个确认它们走的是第 2 条，还是属于全局表：
   `ai_model_capabilities`、`projection_outbox_retry_policy`、`projection_outbox_worker_heartbeats`、`review_schedule_merge_audit`、`chapters`、`chat_project_materials`、`material_profiles`、`oauth_tokens`、`chat_messages`、`external_chat_turns`、`note_links`、`tasks`、`output_evaluations`、`conversations`、`quiz_records`。
4. **全局表白名单**（`GLOBAL_TABLES`），不属于任何用户：
   - 初步判断为 `users` 本身、`ai_model_capabilities`、`projection_outbox_retry_policy`、`projection_outbox_worker_heartbeats`、`system_settings`、`invite_codes`；
   - `review_schedule_merge_audit` 看字段再定，如果里面有用户数据，要写专门的处理；
   - `account_events` 不删，它的外键是 `SET NULL`，`detail` 里不放个人信息。
5. **守护测试** `test_every_table_is_classified`：每张表要么能解析出归属路径，要么在白名单里，否则测试失败。以后新加的表都必须分类，删除和导出就不会漏掉。
6. 删除顺序按外键的拓扑顺序倒过来，先删子表。同一张表内部有自引用外键的（如果有），先把自引用置空再删。

#### U3.2 导出全部数据

- 接口：
  - `POST /api/account/export`：创建导出任务。同一用户同时只能有 1 个进行中的任务；24 小时内最多 3 次，超过 429「导出太频繁，请稍后再试」。
  - `GET /api/account/export`：最近的导出记录，含 `status`、`size_bytes`、`expires_at`。
  - `GET /api/account/export/{id}/download`：只允许本人下载，状态必须是 `ready` 且没过期。用流式返回，文件名 `maieutor-export-{username}-{YYYYMMDD}.zip`。
- 新表 `account_exports`：
  - `id`；`user_id` 外键 `CASCADE`；
  - `status`：`pending`、`running`、`ready`、`failed`、`expired`；
  - `file_path`、`size_bytes`、`error`（只放错误类型）、`created_at`、`finished_at`、`expires_at`。
- 新配置 `ACCOUNT_EXPORT_RETENTION_HOURS: int = 24`。
- 后台执行：
  - 复用现有的进程内后台执行器（和 `chat_turn_enrichment_runner` 同一种做法），不新增任务队列；
  - 文件写到 `数据目录/exports/{user_id}/{uuid}.zip`；
  - 完成后发一条铃铛通知：`kind='account'`，标题「数据导出已完成」，正文「24 小时内可以在 设置 → 账号 里下载。」，`action_label='去下载'`；
  - 失败时也发一条：「数据导出失败，请稍后重试。」
- 压缩包内容：
  - `README.txt`：中英双语，说明每个目录是什么，以及「不包含密码、登录令牌和 API Key」；
  - `manifest.json`：`format_version: 1`、应用版本、导出时间、用户 ID 和用户名、每张表的行数；
  - `data/{table}.jsonl`：每张属于这个用户的表一个文件，一行一条记录。时间用 ISO 8601（UTC），二进制字段用 base64；
  - `notes/`：每条笔记另存一份 `{title}.md`，方便导入 Obsidian 等工具。
    - 文件名去掉非法字符，截到 80 字；同名时加 ` (2)`、` (3)`；
    - 文件开头写 YAML front matter，包含 `tags`、`created_at`、`updated_at`；
  - `files/materials/`：用户上传的资料原文件（按 `Material.file_path` 找到）；
  - `files/images/`：`uploads/images/{user_id}/` 下的图片。
- **排除的字段**（`EXPORT_DENY_COLUMNS`，按「表.字段」列出）：
  - `users.hashed_password`、`users.token_version`、`users.failed_login_count`、`users.login_failed_window_started_at`、`users.login_locked_until`；
  - `ai_provider_settings.api_key`，以及其他加密存储的密钥字段，导出为 `"***"`；
  - `oauth_*` 表里的令牌和哈希字段；
  - `account_tokens` 整张表、`revoked_session_tokens` 整张表。
  - 守护测试：任何字段名包含 `password`、`token`、`secret`、`api_key`、`hash` 的列，要么在排除清单里，要么在一个写明理由的允许清单里，否则测试失败。
- 过期清理：后台每小时检查一次，删除过期的文件，状态改为 `expired`。启动时也检查一次。

#### U3.3 注销账号（立即停用；成功以全部在线资源实际清理完毕为准，D4 已确认）

**10-14 用户决定**：不设冷静期，确认后立即停用账号并吊销会话；接着删除外部投影、SQL 和用户文件。任何一步失败，**持久记录清理阶段和失败类型，并持续重试/允许管理员 CLI 恢复**。未全部完成前不能对外称“账号和全部数据已删除”。上传和导出界面在删除前明确提示备份实际保留期限（最多 14 天）和“故障恢复时按注销记录重放”的处理。即使服务重启或从旧数据库快照恢复，也不能丢掉注销意图。详细契约见 `2026-10-14_learning-closure-technical-design.md` §6.3、§11。
- 接口 `POST /api/account/delete`，请求体 `{password, confirm_username}`：
  - 密码错误：400，计入失败次数；
  - `confirm_username` 和用户名不完全一致（区分大小写）：400「输入的用户名不一致」；
  - 是最后一个有效管理员、并且站点上还有其他用户：409「你是唯一的管理员。请先把其他用户设为管理员，再注销账号」。
- 管理员删除他人：`DELETE /api/admin/users/{id}`，请求体 `{password}`（管理员自己的密码）。不能删自己，要删自己走上面的接口。
- 命令行：`python -m app.cli.accounts delete <用户名> --yes`。
- 删除服务 `services/account_deletion.py` 的 `delete_account(user_id, actor_user_id)`，按下面的顺序执行。**在独立于被恢复 SQL 备份的持久日志/任务储存中**先写入并刷盘删除意图（user_id、users.created_at、内部 deletion_id、阶段及时间；不留用户名/邮箱）；同一用户重试仍认同一个删除作业，文件清理路径也需记录可恢复状态：
  1. `is_active = false`，`token_version + 1`，**单独提交**。之后这个用户的所有请求和 ChatGPT 访问都会立即失效。
  2. 删除 ChatGPT 授权：`oauth_grants`、`oauth_tokens`、`oauth_authorizations` 里这个用户的记录。
  3. 删除外部存储（各自开着才处理）：
     - Chroma：`where={"user_id": str(uid)}`；
     - Graphiti：删除 `graphiti_group_id(uid)` 对应的 group（`services/graphiti_shadow_service.py:61`、`graphiti_temporal_service.py:179`）；
     - Neo4j 投影：删除这个用户的节点。
     - **任何一步失败则返回可重试的删除未完成状态，不把账号恢复激活；作业记录具体阶段、可重试次数、下一次重试时间及错误类别。** 由后台或管理员 CLI 继续，执行幂等；每次重新进入外部清理要核验原 user_id 与 users.created_at，防止误删重新占用同一整数 ID 的账号。
  4. 收集要删的文件路径：这个用户的 `Material.file_path`、`uploads/images/{uid}/`、`exports/{uid}/`。
  5. 在**一个事务**里，按 U3.1 的顺序删除全部数据库数据，最后删除 `users` 这一行。写一条 `account_events`：`account_deleted`，`target_user_id` 为空，`detail` 只记 `{"user_id": uid}`，不记用户名和邮箱。
  6. SQL 事务提交后删除文件，但**文件删除失败不能只写 warning 然后宣布成功**：把未清理的原文件、图片、导出副本的受限根目录路径持久记录到独立删除作业，按幂等方式自动/管理员重试，并核对目录确实为空。SQL 里用户行可能已删除，此时清理重试不能依赖已不存在的 User 记录。
  6a. 最终检查 Chroma/Graphiti/Neo4j（在已启用的配置里）、SQL 用户归属表及文件均已清空，删除作业才从 `pending/running/partial_failed` 变为 `completed`；只有 `completed` 可返回“全部在线数据已删除”。恢复旧库后须在开放注册/应用写入前执行 `reapply-deletions`，避免把已注销账号恢复。
  7. 本人发起注销时，账号停用后立即清 Cookie 和本地授权信息，并退出登录；即使后台清理未完成也不得继续正常登录。界面用明确状态描述已停用、正在/等待清理，不应假装文件已删尽。
- 实施时检查有没有按用户缓存在内存里的东西（例如各种 runner、限流桶），在删除时一并清掉；如果没有，在提交说明里写「已检查」。

#### U3.4 前端

账号分区新增两组：
1. **你的数据**
   - Row「导出全部数据」，说明「打包你的学习记录、对话、笔记、资料文件等，生成后 24 小时内可以下载。不包含密码和 API Key。」，按钮「开始导出」。
   - 进行中：按钮换成 `Spinner` 加文字「正在打包…完成后会通知你。」
   - 完成：按钮「下载（{size}）」，旁边小字「{time} 前有效」。
   - 失败：小字「上次导出失败」，加按钮「重试」。
2. **危险操作**（放在最后）
   - Row「注销账号」，说明「永久删除账号和全部学习数据，无法恢复。建议先导出数据。」，按钮 `variant="danger"`「注销账号」。
   - 对话框：
     - 标题「注销账号」；
     - 正文「将永久删除：账号、学习记录、对话、笔记、资料文件、记忆，以及已连接应用的授权。此操作无法撤销。」；
     - 字段「当前密码」；字段「输入你的用户名 {username} 以确认」；
     - 按钮 danger「永久删除」，用户名输入一致之前禁用。
   - **注销请求被接受、账号已停用**：立即清理本地 IndexedDB、以 `mnemox_` 开头的本地存储、桌面登录信息并退出。仅清理作业 `completed` 时显示“账号和全部在线数据已删除”；若仍在清理（含重试中），显示“账号已停用，数据删除尚在进行，请稍后查询处理结果”，不可呈现错误的成功 toast。后台和管理员可用删除作业 ID 查看状态；不泄露个人信息。

用户管理分区的「⋯」菜单里加「删除账号」：
- 对话框正文「将永久删除 {username} 的账号和全部数据，无法恢复。」
- 字段「你的密码」，按钮 danger「永久删除」。

隐私说明（`public/privacy.md`、`PrivacyPage.tsx`）按已确认 D4 写清楚（中英文同步）：**确认注销立即停用账号并停止访问；在线数据分阶段清理，全部成功才算删除完成，失败自动或由管理员重试；仅用于整站灾难恢复的历史备份须按真实日龄在 14 天内到期删除；若恢复较早备份，先重放独立持久的注销记录，避免恢复已注销账号。** 不得只承诺“保留 14 份备份”，必须同时强制过期时间。实施文案采用技术方案 §6.3、§11，U3.5 验证到期清理和恢复顺序。

新增文案的英文：
- 「你的数据」→ "Your data"
- 「导出全部数据」→ "Export all data"
- 「打包你的学习记录、对话、笔记、资料文件等，生成后 24 小时内可以下载。不包含密码和 API Key。」→ "Packages your learning records, chats, notes, files and more. The download is available for 24 hours and excludes passwords and API keys."
- 「开始导出」→ "Start export"
- 「正在打包…完成后会通知你。」→ "Packaging… We'll notify you when it's ready."
- 「下载（{0}）」→ "Download ({0})"
- 「{0} 前有效」→ "Available until {0}"
- 「上次导出失败」→ "The last export failed"
- 「重试」→ "Retry"
- 「危险操作」→ "Danger zone"
- 「注销账号」→ "Delete account"
- 「永久删除账号和全部学习数据，无法恢复。建议先导出数据。」→ "Permanently deletes your account and all learning data. This can't be undone. Export your data first."
- 「将永久删除：账号、学习记录、对话、笔记、资料文件、记忆，以及已连接应用的授权。此操作无法撤销。」→ "This permanently deletes your account, learning records, chats, notes, files, memories, and connected app access. This can't be undone."
- 「输入你的用户名 {0} 以确认」→ "Type your username {0} to confirm"
- 「永久删除」→ "Delete permanently"
- 「账号和全部在线数据已删除」→ "Your account and all online data have been deleted"
- 「账号已停用，数据删除尚在进行，请稍后查询处理结果」→ "Your account is disabled. Data deletion is still in progress; check the status later."
- 「数据导出已完成」→ "Your data export is ready"
- 「数据导出失败，请稍后重试。」→ "Data export failed. Please try again later."
- 「去下载」→ "Download"
- 「输入的用户名不一致」→ "The username doesn't match"
- 「你是唯一的管理员。请先把其他用户设为管理员，再注销账号」→ "You're the only admin. Make someone else an admin before deleting your account."
- 「暂时无法删除全部数据，账号已停用，请稍后重试」→ "We couldn't delete all data yet. The account is disabled; please try again later."
- 「导出太频繁，请稍后再试」→ "Too many exports. Please try again later."
- 「将永久删除 {0} 的账号和全部数据，无法恢复。」→ "This permanently deletes {0}'s account and all data. This can't be undone."
- 「你的密码」→ "Your password"

#### U3.5 验收

1. `test_every_table_is_classified` 和导出敏感字段的守护测试都通过。
2. 构造两个用户，各自在**每张归属表**里都有数据：
   - 先用示例数据接口 `POST /api/system/demo-seed`（`routers/system.py:349`）或 `scripts/seed_showcase_account.py` 生成，再补齐种子覆盖不到的表；
   - 删除用户 A 后，A 在每张表里都是 0 行，B 的行数和删除前完全一样；
   - A 的上传文件和图片目录都不在了；
   - Chroma 里 A 的向量是 0 条（在开启了 Chroma 的测试配置里）。
3. 让 Chroma 的删除失败：返回可重试未完成状态，A 已停用，未经过核验前数据仍视为未全部删除；修好后后台/管理员 CLI 重试成功。另模拟**SQL 已删但文件清理失败**，作业不能标 completed；进程重启后凭持久作业继续清理，原路径不可越出用户数据根目录。
4. 导出：压缩包结构正确，`manifest.json` 里的行数和数据库一致，不含任何被排除的字段；笔记的 Markdown 文件名正确处理了非法字符和重名；别人的导出下载链接返回 404；过期后返回 404，文件也已删除。
5. 唯一管理员注销时返回 409；站点上只剩自己时可以注销。
6. SQLite 和 PostgreSQL 都要跑；PostgreSQL 再在恢复的线上数据副本上，删一个测试用户演练一次。
7. **D4（10-14 用户批准）**：注销 A 时写入并刷盘独立删除意图，在 SQL 清理前、后分别模拟断电；从注销前的备份恢复到临时库，**对外提供新写入之前**运行 `python -m app.cli.accounts reapply-deletions`，核验 A 不在、B 不变；同一 user_id 但 created_at 不同不得误删新用户。
8. **备份日龄**：模拟备份服务暂停超过 14 天再恢复，验证过期备份按真实创建日龄清理，而不只是“保留最新 14 份”；隐私说明的中英文与真实留存规则一致。

---

## 3. 待确认

1. ~~时间安排~~：**10-13 用户决定全部上线前做**。位置见文档开头。
2. **线上的管理员账号**：U1 部署后，要运行 `promote` 指定一个管理员。用哪个用户名，部署时由用户决定（上线清单 §5 第 11 项）。
3. **在线体验站的注册方式**：保持「开放注册」，推广时要让人能直接注册试用。
4. **线上邮件（SMTP）**：可选，见上线清单 §5 第 10 项。不配也能完整使用。
5. **不做的**（如果以后要，再单独设计）：修改用户名、两步验证、第三方登录（GitHub、Google）、登录设备列表、注销冷静期、管理员查看他人的学习数据。

---

## 附录 A：没人引用的 58 个文件（10-13，HEAD `4001b9e`）

```
src/components/agent/CoachNudgesPanel.tsx
src/components/agent/NorthStarMetricsCard.tsx
src/components/agent/ProactiveReviewChecksCard.tsx
src/components/agent/WeeklyLearningReportCard.tsx
src/components/AISettingsDrawer.tsx
src/components/ChatMessageBubble.tsx
src/components/ConversationSidebar.tsx
src/components/EpisodeRecall.tsx
src/components/GoalPlanModal.tsx
src/components/KnowledgeResolutionDrawer.tsx
src/components/Layout/BackendLoadingOverlay.tsx
src/components/Layout/GlobalNavRail.tsx
src/components/Layout/index.tsx
src/components/Layout/MotivationModal.tsx
src/components/Layout/rightSidebarLayout.ts
src/components/Layout/StatsModal.tsx
src/components/Layout/TodayFocusActions.tsx
src/components/MaterialsSidebar.tsx
src/components/MnemoxLogo.tsx
src/components/OnboardingModal.tsx
src/components/PageShell.tsx
src/components/Pomodoro/PomodoroStats.tsx
src/components/ProjectSettingsModal.tsx
src/components/ProtectedRoute.tsx
src/components/SettingsModal.tsx
src/components/SyncConflictModal.tsx
src/components/SyncStatusIndicator.tsx
src/components/ui/ActionButton.tsx
src/components/ui/FoldPanel.tsx
src/components/UnderstandingPanel.tsx
src/pages/AgentPage.tsx
src/pages/AnkiPage.tsx
src/pages/DashboardPage.tsx
src/pages/EDAReportPage.tsx
src/pages/GoalsTasksPage.tsx
src/pages/InterventionPage.tsx
src/pages/KnowledgeLabPage.tsx
src/pages/learnerModelDetailRequest.ts
src/pages/learnerModelDisplay.ts
src/pages/LoginPage.tsx
src/pages/MasteryMapPage.tsx
src/pages/MemoryPage.tsx
src/pages/NotesPage.tsx
src/pages/PlansPage.tsx
src/pages/PomodoroPage.tsx
src/pages/ProgressEnginePage.tsx
src/pages/PromptsPage.tsx
src/pages/ReviewPage.tsx
src/pages/UserProfilePage.tsx
src/pages/WrongQuestionsPage.tsx
src/prototype/data.ts
src/prototype/home/HomePage.tsx
src/prototype/main.tsx
src/prototype/PrototypeApp.tsx
src/prototype/shell/CommandPalette.tsx
src/prototype/shell/EvidencePanel.tsx
src/prototype/shell/Sidebar.tsx
src/services/noteDraftBuffer.ts
```

## 附录 B：只测死代码的 12 个测试

```
src/components/Layout/rightSidebarLayout.test.ts
src/components/PageShell.test.tsx
src/components/SettingsModal.test.tsx
src/components/UnderstandingPanel.test.tsx
src/pages/learnerModelDetailRequest.test.ts
src/pages/learnerModelDisplay.test.ts
src/pages/MemoryPage.test.tsx
src/pages/NotesPage.test.tsx
src/pages/PlansPageDrafts.test.tsx
src/pages/PlansPage.test.tsx
src/pages/UserProfilePage.test.tsx
src/services/noteDraftBuffer.test.ts
```

## 附录 C：可达分析脚本

在 `/tmp` 下的快照里运行，不改仓库。

```bash
rm -rf /tmp/fe-reach && mkdir -p /tmp/fe-reach
git archive HEAD frontend | tar -x -C /tmp/fe-reach
cd /tmp/fe-reach/frontend
ln -s "$REPO/frontend/node_modules" node_modules   # REPO 指向仓库根目录
cat > tsconfig.reach.json <<'EOF'
{ "extends": "./tsconfig.json",
  "compilerOptions": { "noEmit": true, "noUnusedLocals": false, "noUnusedParameters": false },
  "include": [], "files": ["src/main.tsx", "src/vite-env.d.ts"] }
EOF
./node_modules/.bin/tsc -p tsconfig.reach.json --listFilesOnly \
  | grep "/tmp/fe-reach/frontend/src/" | sed 's#/tmp/fe-reach/frontend/##' | sort > /tmp/fe-reach/reachable.txt
find src -type f \( -name '*.ts' -o -name '*.tsx' \) | sort > /tmp/fe-reach/all.txt
comm -23 /tmp/fe-reach/all.txt /tmp/fe-reach/reachable.txt \
  | grep -vE '\.test\.tsx?$|\.d\.ts$' > /tmp/fe-reach/dead.txt
wc -l /tmp/fe-reach/dead.txt
```

要找出只测死代码的测试：对每个测试文件，把 `files` 换成这个测试文件再跑一次 `--listFilesOnly`，看它引用到的文件和 `dead.txt` 有没有交集。
