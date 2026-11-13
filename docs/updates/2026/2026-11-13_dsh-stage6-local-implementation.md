# 2026-11-13 阶段六 DSH 插件 · 本地实施记录

> 范围：主方案 §6 的 D1–D4 与前端设计 §7.1。用户明确批准在修复番茄钟后推进阶段六，但**没有授权**线上部署、数据库升级、公开 GitHub/npm 发布或真实计费模型调用。
>
> 状态：**本地候选实现完成；正式上线验收尚未全部满足。** 不进入阶段七。

## 同轮前置：番茄钟

- 已独立提交 `3e7738f`：开启后 5 秒内可直接取消，不填原因、不创建本地或在线专注记录；历史专注可「继续此任务」，沿用原 task ID 和 plannedDuration。
- 番茄钟相关 34 项测试通过；前端类型和代码规范检查通过。未部署。

## D1：DSH 插件

- 路径：`integrations/dsh-maieutor/`，Cordis bundle 包 `@local/dsh-maieutor`，`src/index.ts` 经 TypeScript 编译生成 `index.js`，`cordis.patch.yml` 注入 MCP 客户端与 bridge。
- **兼容性基线**：独立临时路径安装 DSH `0.2.2-rc.1`、Cordis `4.1.0`；核对 `agent/pre-step`、`session/event`、`turn/end`、Streamable HTTP/MCP header。临时 headless profile 的 `dsh plugin add <local path> --offline` 和 `--dump-config` 均成功；未对正在运行的 DSH / 系统 profile 进行任何改动。
- MCP 工具注册成 `mcp__maieutor__get_today_brief` 等；模型侧 MCP 客户端请求始终含 `X-Mnemox-Read-Only: 1`，后端强制去掉 sync scope，防止模型主动上传聊天。
- 首轮（真实用户输入）按用户当前证据拉取学习卡、无证据不注入、单卡 ≤ 600 字；后续仅匹配学习相关话题才查询，普通闲聊不打扰。
- 自动回合同步默认关闭（`MNEMOX_SYNC_ENABLED=false`）；开启后仅在完成的回合收集**用户输入和助手最终可见文字**，排除推理、工具调用与结果、系统/开发者内容、插件注入内容和附件。批量发送至既有 `sync_conversation`，带稳定 DSH session id，重试与去重。权限错误停止重试并提示重新配置。
- 重要限制：发送队列在**本地内存**（最多 80 回合，失败按退避重试）；崩溃后未送达回合不能可靠自动恢复。插件使用目标 DSH 的编译类型与模拟事件测试通过，但**尚未用真实 DSH 模型与生产网络跑通可视化 end-to-end**，不能宣称正式上线验收通过。

## D2：个人连接令牌

- 后端增加 `personal_access_tokens` 表及迁移 `20261113_68`（接在 `20261113_67` 后）：用户 FK/CASCADE、SHA256 哈希唯一、范围、期限、最近使用、撤销状态。
- API：`GET/POST /api/oauth/personal-tokens`，`DELETE /api/oauth/personal-tokens/{id}`。新密钥前缀 `mxp_`，明文仅创建返回一次，列表不包含明文；默认读+同步权限，90 天有效期；支持 30 / 90 / 永不过期。跨用户不能查看或撤销，撤销/过期/账号失效 401。
- MCP 接受现有 OAuth、个人令牌及显式受限的开发模式；普通网站登录 JWT 对 MCP 的兼容路径按设计退役。
- U3 数据归属纳入新表，导出遮盖 token_hash/token_hint，注销用户外键级联删除；OAuth 原有流程保留。
- 前端入口：设置 → 已连接应用 → 连接令牌；中英文新增创建/一次性复制/显示范围有效期/撤销二次确认。会话隔离，完整令牌不会出现在普通列表。
- 另提供请求级只读降权 `X-Mnemox-Read-Only: 1`，防止模型即使持有含同步权的 token 也能自行调用写工具。

## D3：只读 MCP 学习工具

- `get_today_brief`：沿用 `get_mcp_learning_state` 的真实任务/复习快照，按当前 user_id 读取上次 `OutputEvaluation` 的明确下一步；未能确认的内容不生成，最长 600 字。无模型/无 embedding 仍可运行。
- `get_due_reviews`：仅返回当前用户当日到期题名/概念/数量，不返回答案和评分细节；权限为 `mnemox.read`。
- 原 `search_context`、`get_learning_state`、`sync_conversation` 不改语义；OAuth SDK 与功能验收均检查新工具契约及范围。

## D4：发布候选

- `integrations/dsh-maieutor/README.md` 已描述三步配置、环境变量、同步默认关闭、隐私边界、最小权限、离线降级、撤销与排障、测试方式。
- **未执行** GitHub topic 添加、npm 发布、任何线上安装/推送，按主方案待另获授权。
- 尚未完成真实 1440/390 浏览器视觉截图、真实 DSH 回合钩子/流式端到端调试，因此只能称为「本地候选包」。

## 测试与证据（均在隔离开发环境）

| 项目 | 结果 |
| --- | --- |
| D2 + D3 新增后端专项（含读写范围、撤销、过期、账号失效、并发令牌创建/撤销、只读降权、空证据与脱敏） | **10 passed，退出码 0** |
| 既有 OAuth SDK/MCP/账号归属/事务架构全专项 | **69 passed，35 subtests passed，退出码 0** |
| 前端全量 | **107 个文件，639 passed，退出码 0** |
| 前端 tsc、全项目 ESLint、生产 build | **全部成功，退出码 0** |
| 前端中英文审计 | **2628 条 UI 文本、85 条 API 错误审计通过**；新增 18 条英文词条 |
| DSH 插件 TypeScript 与模拟事件测试 | **6 passed，退出码 0** |
| DSH 临时 profile `plugin add`、`--dump-config` | **退出码 0**；只证明安装/配置构成，不证明模型真实调用 |
| 独立 PostgreSQL 16 迁移 67 → 68 → 67 | **通过**；实际检查唯一 hash、用户删除 CASCADE；容器已停止 |
| 独立 SQLite 迁移 67 → 68 → 67 | **通过**；校验表与级联 FK |
| 全后端 `pytest -q` | **未完成**：在约 19% 阶段达到 240 秒环境超时；日志此前无失败输出。不可记为全量通过 |

## 正式上线前必须补齐

1. 在受控、无真实用户数据的 DSH 目标版本里**实际启动 Host 插件及一次完整真实回合**，验证前置卡 + 模型流式事件过滤、MCP 五工具发现、认证失败提示及对话同步最终进入启问的对应账号。未经另行许可不得调用收费模型。
2. 用 1440px/390px 及中/英两种界面进行真实浏览器视觉/键盘操作验收，并留演示截图。验收创建、复制、撤销、网络失败、权限不足、退出账号的处理。
3. 完整后端回归在更合理的分组/超时预算下复跑；大型真实 DSH 端到端、崩溃重启后的队列恢复属于待补覆盖。正式发行前特别评估**内存队列不跨进程持久化**限制。
4. 部署/线上迁移/公开发布及运行模型均须用户另行授权；本轮未实施。

## 协作边界

仅修改阶段六相关文件；保持另一位开发助手的未提交文件原状：`backend/app/ai/prompts.py`、`backend/app/routers/chat.py`、`backend/tests/test_adaptive_teaching_prompts.py`、`docs/learning/`。不 reset、checkout、push 或操作现有生产容器/线上数据库。
