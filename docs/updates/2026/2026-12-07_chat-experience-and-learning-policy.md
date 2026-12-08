# 2026-12-07：聊天体验与学习提醒优化

## 本周期目标与范围

让教练对话更顺畅、切换页面不轻易打断正在生成的回复，改善原文、图片和输入续接体验；减少明确日常学习进度的重复确认。

本记录区分三个事实：**功能实现、Docker 部署、Git 提交**。今日功能已分批部署，但当前仓库混有大量更早的未提交改造，不能把整个工作区或现网版本声称为“今日八个独立提交”。用户随后确认允许归档这些功能所需的必要历史依赖；混合文件按真实模块归档，不虚构修改前快照。

- 整理前基线：`main@af590c4`，提交时间为 2026-11-15。
- 整理开始时 `git status --short` 有 828 项，包含历史修改、未跟踪文件及删除；暂存区为空。
- 本地跟踪引用显示相对 `origin/main` 超前 184 个提交；本轮未 fetch，不据此判断远程最新分歧或直接推送。
- 不做：删除或回退既有 UI / 功能 / 动效、整仓打包提交、自动 push / merge / Release、批量修改存量错题时间。
- 尚无本轮前后对照的真人效率或性能指标，不宣称学习效果、首字速度或帧率达到某个量化提升。

## 已完成：按模块梳理

### 1. 思考强度与液态玻璃滑块

- 恢复液态玻璃滑块及玻璃发光、热度火焰表现，提供轻量、均衡、深入、极深、拉满五个界面档位，保存用户选择。
- 主聊天、快捷聊天和续跑请求透传 `reasoning_effort`；后端在 Provider、协议适配和工具循环中映射参数，拒绝不支持参数时按既有兼容机制降级。
- 关键文件：`frontend/src/ui/LiquidSlider.tsx`、`liquidSlider.module.css`，`frontend/src/features/coach/Composer.tsx`、`chatModelOptions.ts`，`frontend/src/services/chatApi.ts`，`backend/app/ai/request_params.py`、providers / codecs / `turn_runtime.py`，聊天及续跑路由。
- **能力边界**：五档是界面偏好，不代表所有供应商都有五个真实独立推理档位。当前 OpenAI 路径将 `xhigh` / `max` 保守映射为 `high`；Claude 思考预算还受最大输出限制。

### 2. 更平滑的流式输出

- 前端增加自适应 `requestAnimationFrame` 文本平滑器，积压变多时加速，停止 / 结束时清空缓冲；尊重减少动效设置。
- 流式期间延后代码高亮，减少每次小增量触发的渲染工作。
- 后端进度刷新窗口由 120ms 调为 35ms；已经持久化的文本拆为最多 32 字符的 SSE 帧，继续保持先落库再向客户端输出。
- 关键文件：`frontend/src/features/coach/streamSmoother.ts`、`useChatController.ts`，`frontend/src/ui/Prose.tsx`，`backend/app/routers/chat.py`、`backend/app/services/chat_stream_pump.py`。
- **验证边界**：自动化验证文本顺序、停止与持久化；没有真实浏览器性能剖析，不把 35ms 配置解释为用户端固定延迟保证。

### 3. 站内切页时保留正在生成的回复

- 新增 `backgroundStreamStore`，组件卸载后保留已经建立的 SSE；返回对话时恢复当前内容并接续实时更新。
- 保留主动停止、会话失效和账号隔离；不是把停止操作改成后台继续。
- 关键文件：`frontend/src/features/coach/backgroundStreamStore.ts`、`useChatController.ts` 及相关回归测试。
- **能力边界**：只在同一个浏览器页面运行期间保持流，不是独立服务端持久任务；不保证刷新、关页、断网之后仍持续生成。

### 4. 原文阅读器入口与拖拽

- 增强已有右侧阅读器：顶栏提供“对照原文”，右侧增加“原文”入口，方便从聊天返回资料。
- 拖动宽度时通过 rAF 更新 CSS 变量，松手后再提交 React state 并保存宽度，减少拖拽时整页重绘。
- 关键文件：`frontend/src/features/coach/CoachPage.tsx`、`SourceReaderPanel.tsx`、`sourceReader.module.css`。
- 这是既有阅读能力的入口和交互增强，不是从零新增完整阅读器。

### 5. 未发送文字的本地草稿

- 按用户、对话、主聊天 / 快捷聊天分别保存文字草稿，切页返回时继续输入；成功发送后清理对应草稿。
- 关键文件：`frontend/src/features/coach/Composer.tsx` 及其调用方。
- 草稿保存在当前浏览器 `localStorage`，不是云端多设备同步；不宣称附件和所有编辑上下文都被持久保存。

### 6. 当前对话内重新生成与编辑重发

- 新增 `POST /api/conversations/{conversation_id}/truncate` 及客户端接口。
- 重新生成、编辑重发会在当前对话中截断对应后续内容再发出，不再隐式创建分支；用户显式“创建分支”仍保留新对话语义。
- 服务端同步清理相关轮次、工具记录、UIBlock 和摘要，沿用归属及执行状态检查。
- 关键文件：`backend/app/routers/conversations.py`、`backend/tests/test_conversation_truncate.py`，`frontend/src/services/conversationApi.ts`、`frontend/src/features/coach/useChatController.ts`。
- **数据影响**：该操作会移除被截断的后续历史，不是保留旧回答的版本归档；需要保留旧路径时使用显式分支。

### 7. 图片引用、预览与大图

- 强化资料图片引用规则，原图链接支持悬停预览及点击查看大图。
- 修复预览卡片点击未绑定、Lightbox 层级与缩放问题，并补救 `[/api/materials/...png]` 一类裸路径显示。
- 关键文件：`backend/app/services/material_image_prompt.py` 及图片上下文调用点，`frontend/src/ui/Prose.tsx`、`ImageLightbox.tsx`、`imageLightbox.module.css`、`FigureExplainBlock.tsx`。
- 这是已有资料图片能力的修复与增强，不表示自动识图质量或所有历史图片路径均已完成真实场景验收。

### 8. 错题到期与学习进度记忆

- 新建错题首次到期改为**创建后满一天**，同时对齐错题行与复习排程；不是次日零点。后续仍使用现有 FSRS 优先、SM-2 兜底调度。
- 不批量回填已经存在的错题时间。
- 对用户明确说出的当前章节 / 学习进度，允许基于用户消息证据自动确认，并把旧进度与声明标记为被替代，保留历史链。
- 敏感内容、凭据、锁定事实、用户已拒绝的键、真正冲突及缺乏用户证据的推断继续受保护，不把所有长期目标或偏好静默覆盖。
- 移除无实际用途的进度夸奖 toast；不是关闭所有记忆通知、错误反馈或确认入口。
- 关键文件：`backend/app/routers/wrong_questions.py`、`backend/app/services/conversation_digest_service.py`、`memory_declaration_service.py`、`coach_remember.py`，对应错题和记忆测试，以及聊天进度反馈调用点。

## 验证结果

### 本轮整理时重新运行

| 验证对象 | 范围 | 结果 |
| --- | --- | --- |
| 当前工作区前端 | Composer、模型选项、平滑器、controller、CoachPage、原文面板、快捷聊天、chat API、Prose、FigureExplain、i18n | 11 文件 / 83 项通过 |
| 当前工作区前端 | `npx tsc --noEmit` | 通过 |
| 当前工作区后端 | 参数、思考强度、流生命周期、持久化、timeline、truncate、图片、错题、digest、remember，10 个测试文件 | 132 项通过、62 子测试通过、1 项失败 |
| `af590c4` 导出快照 + 仅错题路由和对应测试 | `test_learning_recommendations.py` | 8 项通过 |
| `af590c4` 导出快照 + 仅本轮进度记忆代码块及相关文件 | digest、remember、自动声明、审核门禁、时态生命周期、声明，6 个测试文件 | 49 项通过 |
| 已提交的 `89152c7` 干净导出快照 | 上述错题与记忆组合，7 个测试文件；不含其他工作区改动 | 57 项通过 |
| 前端必要依赖候选，最终提交至 `eb12924` | 干净导出的前端目录，全量 Vitest（含旧基线仍保留的测试） | 149 文件 / 897 项通过 |
| 同一前端候选 | `npm run build`，包含 TypeScript 检查与 Vite 生产构建 | 通过；提交后的 `frontend` Git tree 与已验证候选完全相同 |
| 后端必要依赖候选，最终提交至 `9566192` | 隔离数据库及数据目录，今日相关 10 个测试文件 | 132 项通过、62 子测试通过、1 项已知断言失败 |
| 已提交的 `9566192` 干净导出快照 | 上述 10 文件 + 自动记忆声明、审核门禁、时态生命周期、记忆声明、资料归档 / 文件，15 个测试文件 | 159 项通过、62 子测试通过、同一项已知断言失败 |
| 后端候选离线集成探针 | 六个必要 API 注册、动态接口、SQLite 空库及历史样本升级 | 通过；后端提交 tree 与测试候选完全相同 |

后端唯一失败为 `test_ai_request_params.py::ProviderWireTests::test_claude_stream_400_reads_body_and_shows_real_reason`：测试期望原始英文错误 `model name is invalid`，安全 formatter 返回中文安全摘要。此前已识别，不在整理提交时放宽安全输出或擅自修改断言；本组合不能写成“全部通过”。

后端隔离探针验证 `/api/ai/issues`、`/api/chat-skills`、执行历史、显式续跑、truncate 和侧窗路由已注册；`search_web(session_key=...)` 与 `RAGService.is_auto_vectorize_enabled(...)` 动态依赖存在。SQLite 空库至 `20261206_87`、带非敏感历史聊天样本的 70→87 均通过，每个场景重复升级通过；12 组表 / 列契约及 126 个 metadata 表检查通过，70→87 原聊天样本保留。未触及正式库、启动生产 lifespan、联网调用真实模型或运行 PostgreSQL。

前端运行环境为 Node `v26.14.0`。直接调用 Vitest 时，Node 原生 Web Storage 与 jsdom 冲突导致 `localStorage` 不可用，首轮 51 项失败；仅对测试进程设置 `NODE_OPTIONS=--no-experimental-webstorage` 后 83 项全部通过，未为此修改产品源码。

后续前端候选核对过程：

- 初版候选全量测试为 871 项通过、6 项失败，原因是 `quietNotifications.test.tsx` 与 `S7Localization.test.tsx` 仍是旧基线版本；归档工作区已有的配套回归测试后通过。未为了通过测试修改产品行为。
- 曾连同全局样式启动迁移验证到 150 文件 / 901 项通过；最终为避免夹带无关页面迁移，排除 `main.tsx` 与 `design/springs.ts` / 测试，最终数字为 149 文件 / 897 项，不能混用。
- `npm run css:audit` 仍报告 4 个历史名称：`--mx-bg`、`--mx-line`、`--mx-muted`、`--mx-accent`，位于旧 Agent、路线图、记忆列表、Today 页面样式。对仅含旧提交基线及同一审计脚本的导出快照检查，原本有 9 个未定义名称，包含这 4 个；不将它们当成本轮聊天回归，也不为消除报告静默纳入整套旧页面迁移。
- 完整工作区运行同一 CSS 审计为 141 个已定义 token、0 个未定义使用；它包含尚未归档的旧页面样式迁移，不能拿这个结果替代上述收窄候选的结果。
- 最终候选保留旧提交的全局 CSS 启动方式；工作区已有的全局 CSS 清理与无关页面改造继续留在工作区。因此这是可构建、可测试的聊天模块候选，不是现网完整界面的复刻或浏览器视觉验收。

可复验的前端命令（在 `frontend/` 下）：

```bash
NODE_OPTIONS=--no-experimental-webstorage npx vitest run \
  src/features/coach/ComposerSkills.test.tsx src/features/coach/chatModelOptions.test.ts \
  src/features/coach/streamSmoother.test.ts src/features/coach/useChatController.test.tsx \
  src/features/coach/CoachPage.test.tsx src/features/coach/SourceReaderPanel.test.tsx \
  src/features/companion/QuickChat.test.tsx src/services/chatApi.test.ts \
  src/ui/Prose.test.tsx src/ui/FigureExplainBlock.test.tsx src/i18n/i18n.test.ts
npx tsc --noEmit
```

后端工作区命令（在 `backend/` 下）：

```bash
venv/bin/python -m pytest -q \
  tests/test_ai_request_params.py tests/test_reasoning_effort.py \
  tests/test_stream_lifecycle_phase2.py tests/test_chat_stream_persistence.py \
  tests/test_turn_timeline_and_orb_prefs.py tests/test_conversation_truncate.py \
  tests/test_coach_material_images.py tests/test_learning_recommendations.py \
  tests/test_conversation_digest_s4.py tests/test_coach_remember_s15.py
```

### 今日实现阶段已有证据

- 多批前端专项、类型检查和 Docker 生产构建曾通过；最后原文面板拖拽专项为 2 文件 / 6 项通过。
- 后端分模块验收已报告：流式 32 项通过；truncate / 图片直接专项 13 项及 8 子测试通过、回归 44 项通过；错题相关 49 项及 25 子测试通过；记忆相关 102 项及 10 子测试通过。
- 上述批次范围重叠，不与本轮复验数字相加；也不替代全量前后端回归、真实供应商兼容及真实浏览器性能测试。

## 模块提交与历史边界

本轮先完成两个可独立验证的业务提交，再经用户确认归档必要历史依赖。下表中的前端依赖层以整组候选验收，不声称每个中间提交都是独立发布包：

| 模块 | 提交范围 | 状态 |
| --- | --- | --- |
| 新错题首次到期 | `wrong_questions.py` 与 `test_learning_recommendations.py`，无其他业务改动 | `43a0345`，隔离测试 8 项通过 |
| 有证据的章节进度记忆 | digest 的进度识别 / 替代代码块、声明服务、remember 说明及两份相关测试 | `89152c7`，隔离测试 49 项通过 |
| 首批日志与后续流程 | 本日志、维护说明、模板，以及导航 / 进度的本轮增量 | `b4afa89`；后续归档结果继续更新本日志 |
| 共享设计与富内容基础 | 39 文件：玻璃控件、设计 token、图片 / 图文 / 可视化渲染及构建依赖 | `e911d09`，历史基础与本轮增强混合归档 |
| 会话隔离、模型设置与 API 依赖 | 84 文件：服务契约、账号 / 同步 / 本地状态、模型设置、国际化及旧 store 迁移 | `9f3bdaa`，历史基础与本轮参数 / truncate 契约混合归档 |
| 项目阅读与原文集成 | 26 文件：项目 / 引用 / 资料阅读 / 人设组件及原文面板 | `f68870c`，保留已有阅读和交互基础 |
| 聊天与教练侧窗集成 | 71 文件：Composer、controller、页面 / 侧窗、必要 shell 与提醒依赖及回归 | `eb12924`，包含本轮草稿 / 平滑 / 后台流 / 原地重发 / 入口和拖拽增强 |
| 后端历史 schema 与共享契约 | 34 文件：17 条既有迁移、模型注册、配置、数据库和导出敏感列策略 | `87f3ca8`，保持迁移 71→87 单链，非今日新增功能声明 |
| 后端 AI 协议与 runtime | 29 文件：Provider / codecs / runtime、模型设置、工具契约、参数映射及测试 | `5766705`，历史基础与本轮思考强度混合归档 |
| 后端学习 / 资料图片 / 工具依赖 | 52 文件：学习上下文、租户 RAG、图片规则、联网工具、依赖锁及相关测试 | `f09fe9b`，知识投影只取必要用户范围函数 |
| 后端聊天执行集成 | 25 文件：持久化、流式 pump、timeline、技能、摘要、续跑、truncate 与路由 / 测试 | `9566192`，`main.py` 仅提交 10 行必要路由注册 |

首个隔离进度记忆提交特意不包含 `conversation_digest_service.py` 中已有的摘要调度、模型调用事务和批处理预算改造；这些必要历史依赖随后才经用户授权随后端聊天执行集成归档。导航及进度文档始终只提交本轮增量，不夹带 11 月已有的文档变更。

无法可靠整块提交的原因：

- `Composer.tsx` 相对旧 HEAD 为 695 行新增 / 48 行删除，`useChatController.ts` 为 1149 / 152，`chat.py` 为 580 / 864，不能把这些差异全归为今天。
- `LiquidSlider.tsx`、`ImageLightbox.tsx`、`SourceReaderPanel.tsx`、`chat_stream_pump.py` 等今日修改文件本来就尚未跟踪，缺少今天修改前的完整文件快照。
- `git diff` 能证明它们与旧 HEAD 不同，不能还原每行改动的日期；把完整文件暂存会同时纳入历史基线。

用户已确认纳入必要历史依赖，不授权整仓打包、推送、合并或改动无关功能。前端归档通过相对导入闭包、配套测试及干净构建核对，共 218 个新增 / 修改文件和 2 个既有删除；没有把全部前端、桌面端、部署脚本、演示资产或实验一起提交。

后端共归档 140 文件：74 新增、66 修改、无删除。其中 138 个是已经存在于工作区的完整文件版本，另两处精确提取历史依赖：

- `main.py` 仅取 AI issues、执行历史 / 续跑、聊天技能、侧窗的 10 行路由注册；不纳入连接器 / Vault worker 或其他运维改造。
- `knowledge_projection_service.py` 仅取 `invalidate_knowledge_embedding_configuration` 的用户范围逻辑；不纳入其余图 worker、租约及 IO-plan 改造。
- 迁移 75–77、85 虽非今日功能，却是当前线性链前置，只归档既有 schema 及必要 metadata 模型，不据此启用外部连接器或 Obsidian 调度。

合计 10 个业务 / 依赖提交，以及分批日志提交。对最终组合候选做验收，不把中间依赖层伪装为独立可发布版本。提交过程核对前后工作区文件散列：未重写这些源码、执行新的删除或回退 UI / 动效。

旧 `stores/chatStore.ts` 及其测试在整理前就已从工作区删除，当前代码由 controller 与会话隔离模块接管；保留旧测试会与新的 `Conversation.is_archived` 契约不兼容，因此将这两项既有删除随迁移归档。本轮不执行新的文件删除。`features/coach/ConversationList.tsx` 与 `src/index.css` 的既有删除仍未提交，未据“未引用”擅自扩大 UI 清理范围。

## 部署、数据与发布状态

- **Docker 部署**：今日功能已分批部署，最后一次仅重建前端用于拖拽优化；此前检查首页 HTTP 200、`/health` 返回 `{"status":"ok"}`。本轮整理不再次部署，也不把此前探测当成此刻的新健康检查。
- **Git**：本地提交按上表归档；未 push，未创建或合并 PR，未打 tag / GitHub Release。现网仍包含未进入 Git 的历史代码，不声称能仅由这些局部提交完整重建。前端 `package.json` 的既有 `2.2.0` 标记随依赖归档，不表示创建了对应 Release 或桌面安装包。
- **数据库**：本轮只归档既有迁移并在隔离 SQLite 验证，不执行错题回填或正式库升级；截断接口只在用户执行相应聊天操作时处理该对话历史。
- **隐私**：文字草稿保存在本地浏览器；后台流按账号 / 会话隔离。运行日志、隔离数据库、备份和真实密钥不提交。
- **回滚**：未实际执行。代码反向变更应在整理好的候选分支核验；当前脏工作区不执行批量恢复、重置或覆盖。部署回滚还需核对上一镜像及数据兼容，不能用旧 `af590c4` 冒充当前版本。

## 仍需单列的验收边界

- 后端安全错误文案断言仍失败；不通过暴露原始上游错误来消除失败。
- 静态核对另发现已有 JEV 连接测试异常分支缺陷：`backend/app/routers/ai_settings.py` 调用 `classify_ai_failure(exc, capability='jev_router')`，但该函数只接收 `exc`。该分支未在上述专项中触发；已登记待办，本轮不擅自修业务逻辑。
- PostgreSQL 迁移及 `pg_trgm` 扩展权限未验证；后端使用已有 venv，未重新安装全新环境或联网校验锁，开发依赖锁可能尚未覆盖当前 ddgs 等运行依赖。
- 全量后端、真实模型兼容、生产 lifespan / worker、前后端所有历史 API、刷新关页续跑保证、真实浏览器视觉 / 性能均不属于本轮通过声明。
- 无关历史改动仍保留工作区。正式候选仍需完整历史秘密扫描、远程同步核对、构建 / 部署可追溯性和发布验收；本地归档完成不等于允许推送、合并或公开发布。

## 可供后续发布说明提炼的短版

教练对话恢复五档思考强度选择，输出更平滑，站内切页时可保留正在生成的回复；原文对照、面板拖拽和图片大图查看更顺手，未发送文字支持本地草稿。重新生成与编辑重发留在当前对话内，显式分支仍可保留另一条路径。新错题创建满一天后再进入到期复习，明确的日常章节进度减少重复确认。

对外使用前仍需说明供应商档位映射、页内后台流和本地草稿边界，并完成候选提交、远程同步与发布验收；这段文案不是已经公开发布的声明。
