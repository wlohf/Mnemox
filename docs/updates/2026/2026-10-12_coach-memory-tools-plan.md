# 2026-10-12 教练对话：多轮记忆、按需工具调用与模型适配层

状态：**方案已定（10-12 用户确认 §14 全部 6 项，并补充「上下文到 80% 自动压缩」），待实施。** 推广前必须完成（用户 10-12 决定：「这是基础的使用场景」）。
- 上线前计划里的编号是 **S**（见 `2026-10-10_prelaunch-fix-plan.md` 的 §1、§S、§4）。
- 实施方式与以前一样：按 §13 的顺序逐批做；每批先对照本文核实代码，再动手。
- 本文所有「各家接口规则」和「模型上限」都要在实施时**以官方文档为准**，表里的数值只是起点。

## 0. 用户决定（10-12）

| # | 问题 | 决定 |
| --- | --- | --- |
| 1 | 会话摘要 | 由 AI 针对当前对话分析、提炼，不再用截断拼接 |
| 2 | 上下文上限 | 默认 **258k**（258,000），用户可手动修改。**用到 80% 时自动压缩**：较早的内容进摘要，保留最新的消息（§3.3、§7.2） |
| 3 | 历史从哪来 | **从数据库读**，不再由前端带上来 |
| 4 | 跨对话记忆 | 现在基本没有，要设计并补上（§6） |
| 5 | 记忆要不要确认 | 重要的、大的结论要用户点击才生效；简短的事实和总结自动生效，不打扰用户。**没确认的记忆教练也能用**，但要标注「未确认」（方案 B） |
| 6 | 上一轮查到的东西 | 要能在后面几轮继续用（§7.4） |
| 7 | 输出上限 | 默认 **128k**，用户可手动修改。这只是上限，不是每次都输出这么多 |
| 8 | 工具调用 | 模型自己判断要不要查用户的数据、查什么；**最多 30 轮**。**不另设「单次回复 token 上限」**，靠 30 轮和 80% 自动压缩控制（§4） |
| 9 | 写入类工具 | 也要做：模型只能生成草案，用户点确认才写入。**本期只新建，不修改、不删除**已有数据 |
| 10 | 时间 | 推广前完成；**S1（适配层）排在 A（新手引导）之前** |
| 11 | 协议范围 | 先兼容三种：**Chat Completions、Responses、Anthropic Messages**。原生 Gemini 协议本期不做工具调用；Gemini 的 Key 走 Google 的 OpenAI 兼容端点（Chat Completions） |
| 12 | 跨对话 | 「教练可以参考我的其他对话」**默认开** |
| 13 | 记忆自动生效 | 用户自己明确说的事实，**即使重要（例如考试日期）也自动生效**；只有 AI 推断的结论、目标变更和敏感内容需要确认 |

**说明：这里的「工具」不是 MCP。**
- 本文的工具是给启问**自己的教练模型**调用的：模型运行在我们的后端，通过各家的函数调用（function calling / tool use）请求后端去查数据或生成草案。
- MCP 是另一个方向：让 **ChatGPT** 调用启问，现在开放了 3 个工具（`search_context`、`get_learning_state`、`sync_conversation`）。
- 两者以后可以共用同一张工具注册表（§5），但本次不改 MCP。

## 1. 现状（10-12 核实）

**每次发消息，模型现在看到的**
- 前端带上来的最近 100 条非空消息（`frontend/src/features/coach/useChatController.ts:50`）。
- 系统提示词里：人格与模式提示、对话「摘要」、其他对话最近的 3 条复习提示、已确认的记忆（最多 10 条）、学习画像、Agent 简报、阶段性理解、按标题匹配到的资料、关键词命中的 3 条笔记（`backend/app/routers/chat.py:444` 起的 `_resolve_materials_and_build_prompt`，以及 `chat_send`）。
- 唯一的工具是 `web_search`，最多 3 轮工具调用，第 4 轮强制作答。

**每轮结束后后台做的**（`chat.py:795` 起）
- `upsert_conversation_summary`：**不是 AI 摘要**，只是把最近 3 条提问各截 80 字、最近一条回答截 120 字拼起来（`backend/app/services/memory_service.py:285`）。总结的恰好是本来就在历史里的最新几条。
- `upsert_user_memories_from_turn`：**每一轮**都调一次模型提炼记忆，结果全部进「待确认」（`status="staged"`），用户不确认就永远不会被用到。
- `run_conversation_reflection`：每 10 条消息调一次模型，提炼困惑点、错误理解和复习提示。
- 错题自动检测、学习事件记录。

**问题汇总**

| # | 问题 | 位置 |
| --- | --- | --- |
| 1 | 摘要是占位实现 | `memory_service.py:285` |
| 2 | 上下文上限默认为空：不裁剪，100 条原样发出；填了上限才裁，裁掉的部分又没有摘要补上 | `chat.py:974` `_finalize_chat_context`；`ai_settings.max_context_tokens` 可为空 |
| 3 | 历史由前端带上来 | `ChatRequest.history`（`chat.py:661`） |
| 4 | 跨对话只有「其他对话最近 3 条复习提示」和已确认的记忆，没有办法找回以前聊过的内容 | `memory_service.py:236` `get_conversation_summary_text` |
| 5 | 对话里提炼的记忆全部要人工确认，否则不生效 | `memory_service.py:338` |
| 6 | 上一轮的搜索结果和工具调用不保存；界面上「参考了」的来源，刷新后也消失（只存在前端状态里） | `useChatController.ts` 的 `turn` |
| 7 | 模型调不到用户的数据：资料、笔记、记忆都是服务器**事先按关键词猜**好塞进提示词的；错题、复习、计划等的具体内容根本不在里面 | `chat.py:444` |
| 8 | 工具循环在三种协议里各写了一份，已经出过 3 个 400（Q0 第 1、2 点和下面这条） | `protocol_adapters.py`、`openai_provider.py` |
| 9 | **新发现**：Claude 搜索 3 轮后，第 4 轮调用 `chat_stream` 时没带 `tools`，但历史里已有 tool_use/tool_result 块，Anthropic 会拒绝；同一路径又对已经是 Anthropic 格式的消息再跑一次 `_convert_messages`，模型名里没有「claude」时会把工具块压成「[图片已省略…]」。没有测试覆盖 | `protocol_adapters.py:259` |
| 10 | 输出上限：没设置时普通模型只给 4096、推理模型 16000；设置页最多只能填 32000 | `backend/app/ai/request_params.py:59`；`backend/app/routers/ai_settings.py:799` |
| 11 | 已有 12 个只读工具（`backend/app/services/tool_registry.py`），但只给 Agent 页的「运行」用，而且走的是自己的 JSON 文本协议 | `backend/app/agents/agent_kernel.py` |
| 12 | 死代码：`chat.py` 的 `_build_provider_search_summary_prompt` 没有调用方；`openai_provider.py` 的 `chat_stream_with_web_search` 一组旧路径和 `_should_force_local_web_search` 只被它们使用 | — |

## 2. 总体结构

从下到上五层，每层只做一件事：

| 层 | 做什么 | 新文件（建议） |
| --- | --- | --- |
| 1 协议编解码 | 每种协议一个：组请求、把流式事件翻译成统一事件、把上一轮原样拼回去 | `backend/app/ai/codecs/{chat_completions,responses,messages}.py` |
| 2 模型能力档案 | 每个「Base URL + 模型」一份：上下文窗口、输出上限、是否支持工具、参数规则；出错时自动学习并记住 | `backend/app/ai/model_profile.py`、`backend/app/ai/model_catalog.py` |
| 3 工具循环 | 全项目只有一份：轮数和时长闸、循环中的上下文压缩、并行执行、最后一轮禁止调用、推送进度 | `backend/app/ai/tool_loop.py` |
| 4 工具注册表 | 只读工具和写入工具、参数校验、结果长度上限、按用户隔离 | 扩展 `backend/app/services/tool_registry.py`，执行放 `backend/app/services/chat_tools/` |
| 5 对话状态 | 从数据库读历史、组装上下文并在 80% 时自动压缩、AI 摘要、工具记录、跨对话回忆、记忆分级 | `backend/app/services/conversation_state.py`、`conversation_digest_service.py` |

**一次发送的完整流程（新）**
1. 前端发送 `{conversation_id, message, images, turn_id, material_ids, provider_name, model}`，**不再带 history**。
2. 后端解析模型能力档案（第 2 层），算出本次的有效上下文、压缩线和输出上限（§3.3）。
3. 从数据库读这个对话：AI 摘要、消息、每条回复的工具记录（第 5 层）。
4. 组装上下文（§7.2）：系统提示词、常驻信息、最近对话、本对话摘要（压缩过才有）、最近的消息、当前消息。
5. 工具循环（第 3 层）：模型边生成边推送；要调用工具就执行（只读的自动执行，写入的只生成草案），推送进度，再进入下一轮，直到模型给出回答或碰到闸。
6. 保存：用户消息、回复、工具记录、草案、记忆事件。
7. 后台：满足条件时更新本对话的 AI 摘要，并从中提炼记忆（§7.3、§8）。

**不支持工具调用的模型**（档案里 `supports_tools=false`）：走现在的「先检索、后提问」流程，行为不变。

## 3. 模型适配层（第 1、2 层）

### 3.1 统一的内部格式

**消息**：`role` 加若干内容块，块的类型有 `text`、`image`、`tool_call`、`tool_result`、`opaque`。
- `opaque` 指必须原样回传、但不展示给用户的内容：Claude 的 `thinking`（含签名）和 `redacted_thinking`、Responses 的 `reasoning` 项（含 `encrypted_content`），以及中转站返回的 `reasoning_content` 一类非标准字段。
- `opaque` 块记录产生它的「协议 + 模型」，**只回放给同一个协议和模型**。

**流式事件**：编解码器把各家的流式事件统一翻译成下面这些：

| 事件 | 字段 |
| --- | --- |
| `TextDelta` | `text` |
| `ToolCallStart` | `id`、`name` |
| `ToolCallArgsDelta` | `id`、`fragment` |
| `ToolCallDone` | `id`、`name`、`arguments`（已解析的对象） |
| `Opaque` | `raw`（原样保存） |
| `Usage` | `input_tokens`、`output_tokens`、`cached_input_tokens` |
| `Stop` | `reason`：`end`、`tool_use`、`max_tokens`、`content_filter` |

**两条回放规则**：
- **同一次回复内**（工具循环的各轮之间）：按协议原样回放，思考块、推理项一个都不能少，顺序不能变。
- **跨轮**（下一次发消息时）：只回放文字和工具记录摘要（§7.4），不回放协议格式。这样用户中途换模型、换协议也不会出错，Q0 第 1、2 点这类问题在跨轮时也不会再出现。

### 3.2 三个编解码器

接口（示意）：
```python
class ProtocolCodec(Protocol):
    protocol: str
    def build_request(self, turn: TurnRequest, profile: ModelProfile, *, tool_choice: str) -> dict: ...
    def stream(self, client, body: dict) -> AsyncIterator[NormalizedEvent]: ...
    def replay_assistant(self, turn: AssistantTurn) -> list[dict]: ...   # 原样回放上一轮
    def tool_results(self, results: list[ToolResult]) -> list[dict]: ...
```
- `tool_choice` 只有三个值：`auto`、`none`、`required`，由编解码器翻译成各家的写法。
- 内部格式转换成各家格式**只做一次**。不要再对已经转换过的消息做第二次转换（第 9 个问题的成因）。

**每个编解码器必须遵守的规则**（每条都要有契约测试，见 §12）：

**Messages（Claude）**
- 回复里的 `thinking`、`redacted_thinking` 块连同签名原样回放，位置在 `tool_use` 之前，顺序不变。
- 一轮里的多个工具结果，放进**同一条** user 消息，而且 `tool_result` 块排在这条消息内容的最前面。
- 历史里只要有 tool_use 或 tool_result，请求就**必须带 `tools`**。最后一轮用 `tool_choice: {"type": "none"}`，不要把 `tools` 删掉。
- `max_tokens` 必填，取值见 §3.3。
- 开启提示词缓存：在系统提示词和历史的最后一块上加 `cache_control`（最多 4 个断点）。

**Responses（OpenAI）**
- 默认无状态：上一轮返回的 `output` 全部原样拼回下一轮的 `input`，包括 `reasoning`、`function_call` 和 `message`。
- 请求带 `store: false` 和 `include: ["reasoning.encrypted_content"]`。中转站不认这两个参数时，按「不支持的参数」重试一次并记住。
- 不用 `previous_response_id`，因为中转站不一定支持。
- 工具结果用 `function_call_output`，`call_id` 对上。
- 最后一轮仍然带 `tools`，`tool_choice: "none"`。
- 用户在设置里选了「OpenAI 内置搜索」时，保留现在的托管搜索路径。

**Chat Completions（DeepSeek、通义、各类中转站）**
- 有工具调用的 assistant 消息带 `tool_calls`，`content` 可以为 `null`。工具结果用 `role: "tool"` 加 `tool_call_id`；有的中转站还要求带 `name`，统一带上。
- 支持并行调用。
- 最后一轮仍然带 `tools`，`tool_choice: "none"`。
- `reasoning_content` 一类非标准字段：同一次回复内原样回传，跨轮丢弃。各家要求不同，做成档案里的开关，按实测结果设置。

**Gemini**（10-12 已定）
- 本期只兼容上面三种协议。原生 Gemini 协议**不做**工具调用：已有的 Gemini 配置继续可用，走「先检索」流程。
- A 的「粘贴即用」识别到 `AIza` 开头的 Key 时，改用 Google 的 OpenAI 兼容端点（`https://generativelanguage.googleapis.com/v1beta/openai/`），协议选 Chat Completions，这样 Gemini 用户也能用工具。
- 实施时先实测这个端点的流式输出和工具调用；不通时退回原生协议，并告诉用户这个模型不能查数据。

### 3.3 模型能力档案与上下文、输出上限

**档案字段**：
- `context_window`：上下文窗口；
- `max_output`：最大输出；
- `supports_tools`、`supports_parallel_tools`、`supports_images`、`thinking`；
- 参数规则：沿用 `request_params.py` 现有的逻辑，不重写；
- `prompt_cache`：`anthropic`（需要显式开启）、`auto`（OpenAI 自动缓存）或 `none`；
- 每个字段的来源：用户设置、自动学到、供应商返回、内置表或默认值。

**取值顺序**（前面的优先）：
1. 用户在「AI 设置 → 高级」里填的值；
2. 从报错里学到的值（见下）；
3. 供应商 `/models` 返回的元数据（例如 OpenRouter 会返回上下文长度）；
4. 内置表 `model_catalog.py`：按模型家族的正则匹配，数值以官方文档为准；
5. 默认值：上下文 **258,000**，输出 **128,000**，工具支持情况未知（先试，失败后记住）。

**持久化**：新表 `ai_model_capabilities`，主键是 Base URL 的哈希加模型名，不存 Key。现在的 `tool_compat.py` 只记在进程内存里，重启就丢了，这次一并改成存表。

**从报错里学习**（扩展现有的 `request_with_parameter_retry`）。同一个请求里，每种错误最多重试一次：

| 报错 | 处理 |
| --- | --- |
| 不支持某个参数（已有） | 去掉这个参数，记住 |
| `max_tokens` 过大，报错里给出了上限 | 解析出上限写入 `max_output`，按新值重试 |
| 超出上下文长度，报错里给出了上限 | 解析出上限写入 `context_window`，按新窗口重新压缩后重试 |
| 不支持工具 | 记下 `supports_tools=false`，本次改走「先检索」流程 |

**本次请求实际用的值**（10-12 用户确认）：
```
有效上下文 = min(用户设置或 258k, 模型窗口)            # 模型窗口未知时只取用户设置或 258k
压缩线     = 有效上下文 × 80%                          # 输入达到这条线就自动压缩（§7.2）
压缩目标   = 有效上下文 × 50%                          # 压缩后输入降到这条线以下
输出上限   = min(用户设置或 128k, 模型最大输出, 有效上下文 − 本次实际输入 − 安全余量)
```
- **输出上限只是「最多可以输出多少」的声明，不是每次都输出这么多。** 平时的回复远远用不到它，它也不会让回复变长或变贵。
- 为什么声明值要随输入调低：OpenAI 和较新的 Claude 会检查「输入 + 声明的输出上限 ≤ 窗口」，超了直接 400，哪怕模型实际只打算回一句话。
  - 因为有 80% 压缩线，输入最多占 80%，剩下的 20% 永远留给输出。默认 258k 时约 51k。
  - 例子：DeepSeek 窗口 128k，有效上下文就是 128k，输入到 102k 时压缩；这时声明的输出上限是 `min(128k, 模型最大输出, 128k − 102k − 余量)`。
- 安全余量：工具定义占用的 token 加上 2%。
- **压缩用两个阈值**（达到 80% 才压，压到 50%）：避免对话一过线，之后每一轮都要再压一次。
- token 估算用现有的 `estimate_tokens`（`backend/app/services/context_builder.py:29`），再用上一轮返回的真实 `input_tokens` 校准。
- **后台任务**（摘要、记忆、错题检测等）用各自的小上限（例如 8k），不使用 128k 的默认值。

**设置页**：
- `max_context_tokens` 为空时表示默认 258k，允许范围 4k–2M；
- `max_output_tokens` 为空时表示默认 128k，允许范围 1k–1M（现在最多只能填 32000，要放开）；
- 前端界面见 §9.5。

## 4. 工具循环（第 3 层）

**接口（示意）**：
```python
async def run_turn(codec, profile, state, tools, limits, emit) -> TurnResult
```
教练对话、小球快捷对话和 `/api/chat/send-sync` 都调用它。Agent 页的 AgentKernel 推广后再迁过来（§13）。

**每一轮**
1. 带上工具发请求（`tool_choice: auto`），文字一到就推给前端。
2. 没有工具调用就结束。
3. 有工具调用时：
   - 先严格校验参数，不合法就把错误作为工具结果返回给模型，不中断；
   - **只读工具并行执行**，同时最多 4 个，每个都有超时；
   - **写入工具只生成草案**，返回给模型 `{"status": "draft_created", "draft_id": …, "note": "等待用户确认，尚未写入"}`；
   - 同一次回复里，工具名和参数完全相同的调用直接复用之前的结果，不重复执行；
   - 每个结果最多 8000 字符，超出就截断，并注明 `truncated`，提示模型可以用 `read_*` 工具带偏移量继续读；
   - 工具出错时把错误返回给模型。同一个工具连续失败 3 次，本次回复里不再提供它。
4. 推送进度事件（§9.1），并写入工具记录（§7.4）。

**三道闸**（每进入新一轮前检查）。10-12 用户决定**不另设「单次回复 token 上限」**，由轮数加 80% 压缩控制：

| 闸 | 默认值 | 可调位置 |
| --- | --- | --- |
| 轮数 | **30** | AI 设置 → 高级 |
| 工具阶段总时长 | 5 分钟。不限制最后作答的流式输出，长回答可能要几分钟 | 部署配置 |
| 用户点「停止」 | — | — |

**循环中的上下文压缩**：工具结果会一轮轮累积。每进入新一轮前估算输入，达到压缩线（80%）时：
1. 把**较早几轮**的工具结果换成它们的摘要加记录号，例如「错题 3 条：#12 #15 #19（记录 881，可用 `get_tool_result` 重读）」。最新一轮的结果保持完整。
   - 只改 `tool_result` / `function_call_output` / `role: tool` 里的**内容**，工具调用和结果的配对、思考块、推理项一律不动，以免违反 §3.2 的回放规则。
2. 还不够，就按 §7.2 压缩对话历史。
3. 仍然超过压缩线：不再提供工具，直接进入最后一轮作答，停止原因记为 `context_full`。

碰到任何一道闸，或者第 3 步的情况：
- 再请求最后一轮，**仍然声明工具，但 `tool_choice: none`**，并附一句系统提示：「查询已达上限，请基于已有结果回答，并说明还缺什么。」
- 把停止原因保存下来，界面上显示（§9.1）。

**其他**
- 工具执行期间每 15 秒发一次 SSE 注释（`: ping`），避免 nginx 的 `proxy_read_timeout 300s`（`frontend/nginx.conf:72`）把连接断掉。
- 用户中途停止时，已经收到的文字和工具记录都要保存。
- 提示词里的工具使用规则：
  - 需要用户的数据时先查再答；
  - 不要编造用户的数据，查不到就说查不到；
  - 写入只能生成草案；
  - 用到「未确认」的记忆时，语气要留余地（§8）。

## 5. 工具清单（第 4 层）

**注册表扩展**：`ToolSpec` 增加以下字段：
- `kind`：`read` 或 `write_draft`；
- `label`：界面上显示的短名，例如「查错题本」；
- `result_cap`：结果长度上限；
- `parallel_safe`：能否并行执行；
- `enabled_when`：在什么条件下提供，例如联网总开关关闭时不提供 `web_search`。

各家需要的 JSON Schema 由参数模型自动生成，`additionalProperties: false`。

**安全边界**：
- `user_id` 一律取自登录会话，模型传的参数里不能指定用户；
- 工具结果按「不可信外部内容」包装，沿用现有的 `wrap_untrusted_context`；
- 写入必须用户点击确认才执行；
- 本期**只新建，不修改、不删除**已有数据。

### 5.1 只读工具（自动执行）

| 工具 | 作用 | 来源 |
| --- | --- | --- |
| `search_notes` | 搜笔记 | 已有 |
| `search_materials` | 搜资料，返回片段、`material_id` 和位置 | 已有 |
| `read_material` | 按 `material_id` 加偏移量读资料原文的某一段。对应 ContextStore 当初设计的三层加载（标题 → 摘录 → 全文） | **新增** |
| `search_wrong_questions` | 搜错题，可按时间、是否已掌握筛选 | 已有，加筛选条件 |
| `search_memories` | 搜记忆，**包括未确认的**，并标出状态（§8） | 已有，改范围 |
| `search_conversations` | 搜历史对话，包括本对话里已经被压缩掉的部分（§6） | **新增** |
| `read_conversation` | 读某个对话的一段原文 | **新增** |
| `get_tool_result` | 重新读之前某次工具调用的完整结果（§7.4） | **新增** |
| `search_concepts`、`search_learner_state`、`concept_neighborhood` | 概念、掌握度、图谱邻域 | 已有 |
| `get_profile` | 学习画像 | 已有 |
| `get_today_tasks` | 今天的任务 | 已有 |
| `get_review_queue` | 到期和即将到期的复习 | **新增** |
| `get_goals_and_plans` | 目标、里程碑、本周计划 | **新增** |
| `get_study_stats` | 近 7 天或 30 天的专注时长、复习完成率、记住率、连续天数 | **新增** |
| `get_recent_feedback` | 最近对建议的反馈 | 已有 |
| `find_associations` | 旧知识联想 | 已有 |
| `web_search` | 联网搜索。遵守联网总开关，用户的 Tavily 设置照常生效 | 已有，移入注册表 |
| `fetch_url` | 读一个网页的正文 | **新增**，规则见下 |

- `context_retrieve` 和其他几个搜索工具功能重叠，不提供给教练对话，继续留给 Agent 用。
- **`fetch_url` 的规则**：
  - 只允许公网的 http 和 https 地址；
  - 解析 DNS 后检查 IP，挡掉内网、回环和链路本地地址；
  - 每次重定向都重新检查；
  - 最多读 2MB，只取正文；
  - **任何环境都强制执行**，不能像 AI 地址校验那样只在生产环境生效。网页里的内容可能诱导模型去访问内网地址。
  - 校验逻辑复用并扩展 `backend/app/utils/outbound_url.py`。

### 5.2 写入工具（只生成草案，用户确认后执行）

| 工具 | 写入什么 | 执行方式 |
| --- | --- | --- |
| `create_note` | 一条笔记 | 已有意图 `create_note` |
| `create_goal_tasks` | 在某个目标下建任务 | 已有意图 |
| `add_daily_plan_items` | 加入今天的计划 | 已有意图 |
| `create_review_cards` | 新建复习卡（正面、背面、出处） | **新增**意图，调用现有的卡片服务 |
| `add_wrong_question` | 记一道错题 | **新增**意图，调用现有的错题服务 |
| `remember` | 记住一条关于用户的信息 | **不走草案**，按 §8 的分级规则处理 |

- 执行时复用 `/api/agent/write/execute` 背后的执行函数（`backend/app/routers/agent.py` 约 1228 行起），新意图加在同一处。
- 草案存进新表 `chat_action_drafts`，字段有：`id`、`user_id`、`conversation_id`、`message_id`、`tool_call_id`、`intent`、`payload`、`status`（`pending` / `confirmed` / `dismissed` / `expired`）、`result_ref`、`created_at`、`decided_at`。
- 用户确认或放弃后，在对话里追加一条不显示的系统记录，例如「用户已确认：在『线性代数』下创建了 3 个任务」，下一轮模型就知道结果。
- 现在前端的关键词触发草案（`useChatController.ts:42` 的 `WRITE_TRIGGERS`），只在模型不支持工具时保留。

## 6. 跨对话记忆

**现状**：只有已确认的长期记忆，加上「其他对话最近 3 条复习提示」。新开一个对话问「上次你给我讲的换元法例子」，教练找不到。

**设计：三部分**
1. **每个对话都有 AI 摘要**（§7.3），包括标题、摘要、结论、待解决的问题、涉及的主题。
2. **常驻的「最近对话」块**：放进系统提示词，不超过 600 token。
   - 内容：最近 14 天内的 5 个其他对话，每个一行：日期 · 标题 · 一句话摘要 · 还没解决的问题。
   - 作用：教练能自然地接上「上次我们聊到……」。
3. **两个工具**：
   - `search_conversations(query, since?, limit≤10)`：返回对话 ID、标题、日期、命中的片段（含前后各 1 条消息）和该对话的摘要。
   - `read_conversation(conversation_id, around_message_id?, max_messages≤20)`：读原文。

**搜索怎么实现**：
- 第一版用 SQL 关键词检索：同时搜 `chat_messages.content` 和摘要字段，PostgreSQL 和 SQLite 都能跑。
  - 分词复用 `backend/app/services/context_policy.py` 的 `query_terms`；
  - 排序看命中词数，再按时间加权。
- 当前对话也在搜索范围内，这样被压缩掉的早期内容也能找回来。
- 从 ChatGPT 同步来的对话本来就存成普通对话（`backend/app/services/external_chat_service.py`），自动包含在内。
- 以后：如果用户配置了向量模型，再给摘要加向量检索。不在本期。

**隐私**：
- 设置里加一个开关「教练可以参考我的其他对话」，**默认开**（10-12 已确认）。关掉后，不放「最近对话」块，`search_conversations` 只搜当前对话。
- 删除对话后，它的内容和摘要一起消失（已有级联删除）。

## 7. 对话内：历史、上下文、摘要、工具记录

### 7.1 从数据库读历史

- `ChatRequest.history` 废弃：后端忽略它，按 `conversation_id` 从数据库读。
  - 保留这个字段一个版本，兼容旧的前端缓存；
  - 前端不再发送它，`chatHistory` 和 `HISTORY_LIMIT` 一并删除。
- 读哪些消息：
  - 本对话中已完成的消息；
  - 中断但有内容的回复也读；
  - 正在生成的这一轮不读。
- 前端发消息前一定会先建好对话（`ensureConversation`），所以任何时候都有 `conversation_id`。
- 重新生成、编辑后重问，现在是先分叉出一个新对话、复制前面的消息（`backend/app/routers/conversations.py:344`），所以直接按新对话的 ID 读就行。分叉时要同时复制这些消息的工具记录，并把摘要标为需要重算。
- 旧消息里的图片不再重发，用「[图片]」占位；只发送当前这一轮的图片。

### 7.2 上下文怎么组装

按优先级从高到低：

| 顺序 | 内容 | 上限 |
| --- | --- | --- |
| 1 | 人格、模式提示、工具使用规则、项目自定义指令 | 现有 |
| 2 | 工具定义 | — |
| 3 | 常驻信息：画像摘要、当前目标、今天的「这一件事」、最重要的已确认和自动生效记忆 | 约 2k token |
| 4 | 最近对话（§6） | 600 token |
| 5 | 本对话的 AI 摘要（只在发生过压缩时放入，覆盖被压缩掉的早期内容） | 约 2k token |
| 6 | 用户这次手动附加的资料 | 现有规则 |
| 7 | 最近的消息：未到压缩线时全部放入；到了压缩线时从新往旧保留到压缩目标。每条回复后面附上它的工具记录摘要（§7.4） | 剩余部分 |
| 8 | 当前消息 | — |

- **工具模式下不再事先塞进去的内容**：按标题匹配的资料、笔记、Agent 简报、阶段性假设。这些改成模型按需查。
  - 手动附加的资料仍然直接放进去，因为那是用户明确的选择。
  - 「先检索」模式（模型不支持工具）保持现状。
- **自动压缩（10-12 用户决定：到 80% 自动压缩，以最新为准）**：
  - 组装好的输入**低于压缩线**（有效上下文的 80%）：整个对话原样发送，不用摘要。
  - **达到压缩线**：从最新的消息往前保留，直到输入降到压缩目标（50%）以下；更早的消息不再原样发送，由本对话的 AI 摘要代替。
  - 摘要记录了它覆盖到哪一条消息（`covers_until_message_id`）。如果摘要覆盖的位置和第一条原样发送的消息之间有空档，说明有内容既没进摘要、也没被发送。这时**先同步补一次摘要再作答**，并推送 `context_compacted` 事件，前端显示「正在整理较早的对话…」。
  - **提前在后台压缩**：每次回复结束后，如果这个对话已经超过有效上下文的 70%，就在后台把摘要补到位。这样下一次发送时通常不用等。
  - 被压缩掉的原文并没有丢：模型需要细节时，可以用 `search_conversations` / `read_conversation` 去读本对话的早期原文（§6）。
  - 默认 258k 时，压缩线约 206k，只有很长的对话才会触发。

### 7.3 AI 会话摘要

把现在的三个后台任务（假摘要、每轮记忆提炼、每 10 条一次的反思）**合并成一个**：`conversation_digest`。

**什么时候触发**（满足任一条）：
- 距离上次摘要已有 4 轮新对话；
- 新增内容超过 8k token；
- 对话闲置 10 分钟（后台定时扫描）；
- §7.2 的同步补摘要。

用户明确说「记住……」时，模型当轮就会调用 `remember` 工具，不用等摘要。

**输入**：上一版摘要、上次摘要之后的新消息和它们的工具记录摘要。内容太长时分段处理。

**输出**（严格的 JSON Schema）：
```json
{
  "title": "仅在当前标题还是默认的“新对话”时给出，20 字以内",
  "summary": "累计摘要，600 字以内，每次整体重写",
  "key_points": [], "decisions": [], "open_questions": [],
  "confusions": [], "misconceptions": [], "review_prompts": [],
  "topics": [],
  "memory_candidates": [
    {"key": "", "value": "", "category": "preference|goal|weakness|style",
     "kind": "stated|inferred|plan", "importance": "low|high", "sensitive": false,
     "evidence_message_ids": []}
  ]
}
```

**用哪个模型**：新增路由场景 `conversation_digest`，用户可以在 AI 设置里指定一个便宜的模型；没指定就用对话的默认模型。输出上限 8k。

**写到哪里**：
- `conversation_summaries` 表：复用已有的 `summary`、`key_points`、`questions_asked`、`confusions`、`misconceptions`、`review_prompts`；
- 新增列：`covers_until_message_id`、`decisions`、`open_questions`、`topics`、`digest_model`、`digest_at`；
- 记忆候选按 §8 的规则处理。

**费用**：现在每一轮都有 1–2 次隐藏调用；改完以后，大约每 4 轮一次。

**错题自动检测**：本期保持不变。以后可以考虑并进这个任务。

### 7.4 工具记录跨轮使用

新表 `chat_tool_calls`：

| 字段 | 说明 |
| --- | --- |
| `id`、`user_id`、`conversation_id`、`message_id`、`turn_id` | `message_id` 在回复保存后回填 |
| `round`、`call_index` | 第几轮、本轮第几个 |
| `tool_name`、`args`（JSON） | — |
| `status` | `ok` / `error` / `draft` / `cached` |
| `result_text` | 完整结果，最多 32KB |
| `result_digest` | 300 字以内的摘要，**由每个工具按固定规则生成，不调用模型**。例如「错题 3 条：#12 定积分换元，#15 …，#19 …」 |
| `sources`（JSON） | 网页链接、本地对象（类型、ID、标题、页面路由） |
| `draft_id`、`duration_ms`、`created_at` | — |

**怎么用**：
- **同一次回复内**：由编解码器原样回放（§3.1）。
- **后面几轮**：重建历史时，最近 5 轮回复的文字后面各附一段不显示的记录，例如：
  > [本轮查询记录] web_search「Python 3.14 新特性」→ 3 个来源：docs.python.org/…、…；search_wrong_questions「积分」→ #12 #15 #19（记录 881）

  更早的回复只靠摘要。
- **再次读取**：模型可以调用 `get_tool_result(881)` 读完整结果，不用重新搜索。例如用户说「第二个来源展开说说」，模型可以读这条记录，或者对那个链接调用 `fetch_url`。
- **界面**：刷新后，「参考了」的来源和查询过程从这张表恢复（§9.1）。

## 8. 记忆分级

**原则**：规则写在后端，模型只负责给候选打标签（`kind`、`importance`、`sensitive`），由规则决定是否自动生效。

| 情况 | 处理 | 例子 |
| --- | --- | --- |
| 用户自己明确说的事实或偏好（`stated`），不敏感，不和已确认的记忆冲突。**即使很重要也自动生效**（10-12 已确认） | **自动生效**，标「自动记住」，可一键撤销 | 「我 11 月 20 日考六级」「我喜欢先看例子」「我晚上 9 点后才有空」 |
| 短期状态 | 自动生效，带过期时间（14–30 天） | 「这周在复习第三章」 |
| 会话摘要 | 不算记忆，总是自动生成 | — |
| AI 推断出来的结论（`inferred`） | **待确认** | 「你在条件概率上比较薄弱」「你适合早上学」 |
| 改变目标或计划（`plan`），或 `importance=high` | 待确认 | 「把目标从考研改成找工作」 |
| 和已确认的记忆冲突 | 走现有的冲突处理流程 | — |
| 敏感内容（健康、情绪、家庭、财务、身份） | 待确认，**永不自动生效** | — |

**怎么使用（方案 B）**：
- 已确认的和自动生效的记忆正常使用。
- 待确认的记忆**也能用**：常驻信息里不放，但 `search_memories` 的结果里会带上，并标出 `unconfirmed`。
- 这一轮如果把待确认的记忆返回给了模型，回答下方就显示：「这次参考了 1 条未确认的记忆：…… [确认] [不对]」（§9.3）。由工具结果直接决定，不需要从回答里解析标记。
- 已忽略或标为「不准确」的，永远不用。

**数据**：
- `user_memories` 新增 `confirmed_by`（`user` 或 `auto`）、`memory_kind`、`importance` 三列。
- 自动生效的记录 `review_status` 仍然写 `confirmed`。这样现有 6 处只读已确认记忆的查询不用改，自动记住的也能被用到。
- 审计历史用现有的 `record_automatic_memory_declaration`，来源记为 `auto_policy`。

## 9. 前端设计

**新组件**：`features/coach/TurnProcess.tsx`、`DraftCard.tsx`、`MemoryChips.tsx`。

`TurnContext` 扩展后，不再只是前端状态：读取对话详情时，后端为每条回复返回 `process`、`drafts`、`memory_events`。

### 9.1 查询过程

**进行中**：回答上方显示一行实时状态，例如：
> ⟳ 正在查错题本：积分换元 · 第 3 步

工具全部执行完、开始作答后，这一行消失。

**完成后**：沿用现在回答下方的「参考了」那一行（`features/coach/Turns.tsx` 的 `Consulted`），改成：
- 收起时：「查了 4 处 · 错题本、笔记、网页 ▸」，后面跟着来源小标签（和现在一样）。
- 展开后：每一步一行，依次是图标、工具短名、查询内容、结果摘要、耗时。
  - 网页来源是链接；
  - 本地对象可以点击跳转，例如 `/wrong?id=`、`/notes?id=`、`/materials?id=`。
- 碰到闸时，加一行灰字：
  - 轮数：「查询到上限（30 步），基于已有结果作答」；
  - 上下文满：「上下文快满了，基于已有结果作答」；
  - 超时：「查询时间到了，基于已有结果作答」。
- 刷新页面后，以上内容从后端数据恢复。

### 9.2 草案卡片

- 显示在这条回答里面、正文下方，每个草案一张卡片：
  - 标题，例如「要写入：3 个任务 → 线性代数」；
  - 内容预览；
  - 按钮 [确认写入] [编辑] [不要]。「编辑」打开现有的 `WriteDraftDialog`。
- 有 2 个及以上的草案时，额外显示「全部确认」。
- 确认后，卡片收起成「已写入 · 查看」；放弃后收起成「已放弃」。刷新后状态保持。

### 9.3 记忆提示

显示在回答下方、「参考了」那一行之后：
- 自动记住的：「已记住：晚上 9 点后才有空 · 撤销」；
- 用到了待确认记忆的：「这次参考了未确认的记忆：…… [确认] [不对]」。

记忆页的列表给每条加标签「自动记住」或「已确认」，并支持按标签筛选。

### 9.4 较早内容已整理

- 发生同步补摘要时，实时状态行显示「正在整理较早的对话…」。
- 可选（P2）：对话顶部加一行小字「较早的内容已整理成摘要 · 查看」。

### 9.5 设置

**AI 设置 → 高级**：
- 「上下文上限」：占位文字「默认 258k，用到 80% 时自动整理较早的内容」；
- 「单次输出上限」：占位文字「默认 128k，是上限，不是每次都输出这么多」；
- 「每次回复最多查询步数」：默认 30；
- 已知模型的实际上限时，在输入框下方提示，例如「该模型上下文 200k，实际取较小值」。
- 不设「每次回复 token 上限」（10-12 用户决定）。

**设置 → 记忆与隐私**：开关「教练可以参考我的其他对话」，默认开。

**所有新文字同时提供英文**，`i18n:audit` 不能新增缺失项。

## 10. 接口与数据库

**`POST /api/chat/send` 新增的 SSE 事件**：

| 事件 | 字段 |
| --- | --- |
| `tool_call_started` | `call_id`、`tool`、`label`、`preview` |
| `tool_call_finished` | `call_id`、`tool`、`status`、`summary`、`sources`、`duration_ms` |
| `loop_stopped` | `reason`（`max_rounds` / `context_full` / `time_budget`）、`rounds` |
| `draft_created` | `draft` |
| `memory_event` | `action`（`auto_saved` / `staged_used`）、`memory` |
| `context_compacted` | `summarized_messages` |

- 现有事件保留。`web_search_results` 和 `web_search_notice` 再兼容一个版本，之后由 `tool_call_finished` 的 `sources` 取代。
- 「先检索」模式下，`materials_detected`、`note_context_indicators`、`memory_indicators` 照旧发送。

**其他接口**：
- `GET /api/conversations/{id}`：每条回复增加 `process`、`drafts`、`memory_events`。
- `POST /api/chat/drafts/{id}/confirm`（允许带修改后的内容）、`POST /api/chat/drafts/{id}/dismiss`。
- `POST /api/memory/{id}/undo-auto`：撤销自动记住，等同于「忽略」并记入审计。

**迁移**（一个，编号接在 40 后面）：
- 新表 `chat_tool_calls`、`chat_action_drafts`、`ai_model_capabilities`；
- `conversation_summaries` 加列：见 §7.3；
- `user_memories` 加列：见 §8；
- 按部署流程，在恢复出来的线上数据副本上演练。

## 11. 删除和替换的旧代码

- `protocol_adapters.py` 里三份 `chat_stream_auto_web_search` 的循环 → 换成工具循环和编解码器。
- `openai_provider.py` 里的 `chat_stream_with_web_search`、`_chat_stream_with_local_web_search`、`_chat_stream_with_responses_local_web_search`、`_should_force_local_web_search`，以及 `chat.py` 的 `_build_provider_search_summary_prompt` 和它的辅助函数 → 删除。
- `memory_service.py` 的 `upsert_conversation_summary`（启发式），以及聊天后每轮调用的 `upsert_user_memories_from_turn`、`run_conversation_reflection` → 由 `conversation_digest` 取代。
- 前端的 `chatHistory`、`HISTORY_LIMIT`，以及发送时带的 history → 删除。
- **Q0 第 1、2 点的修复**（思考块、推理项）在新的编解码器里重新实现，原来的测试用例要搬进契约测试，一条都不能丢。

## 12. 测试与验收

**契约测试**（每种协议一个「严格的假服务器」，按各家的真实规则校验请求）：
- Messages：
  - 历史里有工具块时必须带 `tools`；
  - 思考块和签名原样、顺序正确；
  - 并行调用的结果放在同一条 user 消息里，`tool_result` 排在最前面；
  - 输入加 `max_tokens` 不超过窗口。
- Responses：
  - `reasoning` 项跟着 `function_call` 一起回传；
  - `call_id` 对得上；
  - `include` 和 `store` 不被支持时能自动重试。
- Chat Completions：
  - `tool_call_id` 对得上；
  - assistant 消息的 `content` 为 `null` 时也能处理；
  - 中转站只发半截事件时也能处理。
- 三个编解码器跑同一组场景：不调工具、调 1 轮、并行调用、30 轮触闸、中途停止。

**工具循环**：
- 碰到每一道闸时，最后一轮都不再调用工具；
- 重复调用复用结果；
- 工具连续出错 3 次后不再提供；
- 写入工具不会真的写入；
- 中途停止后，已收到的文字和工具记录都保存了。

**上下文**：
- 默认 258k；模型窗口更小时取窗口；
- 输入低于 80% 时整段发送；达到 80% 时压缩到 50% 以下，并且只压一次，下一轮不会再压；
- 回复后超过 70% 时，后台会提前补好摘要；
- 摘要和原样发送的消息之间有空档时，会同步补摘要，并发出 `context_compacted`；
- 工具循环中输入达到 80% 时：先把较早轮次的工具结果换成摘要（配对、思考块、推理项保持不变），还不够再压历史，仍然不够就以 `context_full` 停止并作答；
- 声明的输出上限 = min(128k, 模型最大输出, 有效上下文 − 输入 − 余量)，任何时候「输入 + 输出上限」都不超过窗口；
- 从报错里学到上限后，重试成功，下次直接用学到的值。

**记忆分级**：表里每一行至少一个用例。

**跨对话搜索**：SQLite 和 PostgreSQL 各跑一遍。

**真实 Key 验收**（需要 §5 的 YunRelay 测试 Key）：
- 协议覆盖：Claude（Messages）、gpt-5（Responses）、DeepSeek（Chat Completions）、Gemini（OpenAI 兼容端点）。
- 每种协议都走下面这些场景：
  1. 问「我最近错的积分题有什么共同点？」→ 调用 `search_wrong_questions`，回答里引用错题编号。
  2. 问「按我这周的学习情况，把下周计划排好加进去」→ 依次查统计、目标和计划 → 生成草案 → 确认 → 计划页能看到。
  3. 新开一个对话，问「上次那个换元法的例子再讲一遍」→ 调用 `search_conversations` 找到原对话。
  4. 长对话：把上下文上限临时调成 8k，聊到触发 80% 压缩（界面出现「正在整理较早的对话…」），再问一个很早之前聊过的细节 → 走摘要，或者调用 `read_conversation` 答出来。
  5. 联网搜索后问「第二个来源展开说说」→ 用工具记录作答，不重新搜索。
  6. 说「记住我晚上 9 点后才有空」→ 出现「已记住」；再问「你觉得我是不是不擅长概率」→ 推断进「待确认」。
  7. 用一个故意每轮都调用工具的假模型，验证第 30 轮停下来并正常作答。

**浏览器检查**：桌面和 390px 宽度，中文和英文，覆盖查询过程、草案卡片、记忆提示、设置页。

## 13. 执行顺序（推广前）

| 批次 | 内容 | 说明 |
| --- | --- | --- |
| S1 | 编解码器、模型能力档案、上下文和输出上限、契约测试 | 地基。顺带修掉第 9 个问题；A 的「粘贴即用」也要用档案 |
| S2 | 工具循环、注册表、只读工具接入教练对话、SSE 事件、前端查询过程 | 完成后「AI 自己查数据」就能用了 |
| S3 | 从数据库读历史、工具记录、上下文组装和 80% 自动压缩 | — |
| S4 | AI 会话摘要、记忆分级、记忆提示 | — |
| S5 | 跨对话：最近对话块、`search_conversations`、`read_conversation` | — |
| S6 | 写入工具、草案卡片 | — |
| S7 | 设置页、英文、真实 Key 验收、迁移演练、部署 | 和上线计划里的部署合并成一次 |

**和上线计划的关系**：
- S1 放在 A 之前（10-12 用户确认：「先完成适配层，这样方便用户去使用」）；
- 整个 S 放在 P（改名）发布之前；
- E 和 F 里写的各协议工具循环，由 S1、S2 取代。

**推广后再做**：
- AgentKernel 迁到统一的工具循环（JSON 协议保留为后备）；
- 通过 MCP 把同一套只读工具开放给 ChatGPT；
- 原生 Gemini 协议的工具调用；
- 对话摘要的向量检索；
- 错题自动检测并入摘要任务。

## 14. 已确认（10-12）

原来的 6 个待确认项，用户 10-12 全部答复，已写进上文：

1. **单次回复 token 上限：不设。** 由 30 轮和「到 80% 自动压缩」控制（§3.3、§4、§7.2）。输出上限 128k 只是声明的上限，不是每次都输出这么多。
2. 上下文默认 **258k**（258,000）。
3. 「教练可以参考我的其他对话」**默认开**。
4. 用户自己说的事实**即使重要也自动生效**；AI 推断的结论、目标变更和敏感内容需要确认。
5. 写入工具本期**只新建，不修改、不删除**。
6. 先兼容三种协议：Chat Completions、Responses、Anthropic Messages；Gemini 的 Key 走 Google 的 OpenAI 兼容端点，实测通过才改。
7. 执行顺序：**先做适配层（S1），再做 A。**

目前没有待确认项。实施中发现与本文不符的地方，先记在本节，再动手。

### 实施核对记录（2026-10-12）

- 在开始 S1 前核实：当前 `MessagesAdapter.chat_stream_auto_web_search` 的第 4 轮实际调用 `chat_stream`，导致未声明工具及重复转换，和 §1 第 9 项一致；本批修复并增加回归契约测试。
- 实施环境差异：服务器只有 `backend/venv/bin/python`，不是系统 `python`；原基线全量前端 Vitest 在并发资源限制下出现 3 个 worker 错误，需要用单 worker 复核，不能把它当成断言失败。
- 独立子代理服务暂时返回执行错误，改为直接修改和验证代码。
- 对接检查发现：现有 `chat._finalize_chat_context` 在 `max_context_tokens` 为 `None` 时完全跳过窗口约束，`AIProvider.__init__` 对未配置输出仍设旧默认 4096/16000；因此仅添加 profile/codec 文件不足以宣告 S1 完成，需要接入真实请求路径。
- 迁移决策：§10 预计 S7 用同一批迁移创建多表，而 §3.3 要求 S1 持久化自动学到的模型能力；先留兼容性数据模型和迁移设计，若提前迁移则与 §10 的单次迁移约定不同，应在 S3/S7 做升级顺序核验。
- S1 测试侧边界：无真实 YunRelay API Key，本批仅以严格模拟中转站和 SQLite 验收（四轮 Claude tools、Responses include/store、输出/上下文上限降额重试）；真实四模型联调保持待办，不宣称已通过。
- 为满足 S1 `ai_model_capabilities` 持久化要求，新建迁移 `20261012_41`；原 §10 想在 S7 一次建全部表，实施顺序调整为 S1 建能力表，S7 在此版本之后继续迁移。
- S1 上下文长度 400 降额重试在本次采用“未输出内容时只保留最近连续消息”的安全兜底；不能保留旧历史细节，S3 按 §7.2 改为摘要压缩。
- S1 的 Codec 现在绑定到 Provider，但现有单轮/联网执行链路仍由旧适配器驱动；S2 统一工具循环才能替换为 Codec.stream，并完成跨轮原样回放与 30 轮闸测试。
- 供应商 `/models` 对模型尺寸的元数据不一定存在：只有能解析出合法正整数时才记录为 `vendor`，不拿推测数据替代真实上限。

### S2–S7 开工核对（2026-10-12）

- S2：S1 的三个 Codec 已实现事件解析，但还没有统一工具循环；`ClaudeProvider` 目前使用带 DNS 安全传输的 `httpx` 流式客户端，不是 Anthropic SDK，不能直接把 Codec 的 SDK `stream(client, body)` 接到它上面。S2 应优先保留现有安全网络传输边界，并为工具循环做专门的协议事件桥接；否则会破坏现有出站安全配置。
- S2：现有 `agent_kernel._execute_tool` 是独立的 12 个只读工具执行器，`ToolSpec` 缺 UI 标签、kind 和结果限制；教练的新循环需要对模型参数严格校验，`user_id` 从认证会话取值而非模型请求。
- S2：S1 Codec 的 Messages 流式事件还不能完整重建签名思考块；Responses 的 `function_call` 完成项也未作为完整原始项统一回放。连接真实工具链时必须连同严格契约测试一起补齐，不能只测试消息形状。
- S3：`ChatRequest.history` 仍是当前教练主要历史入口，`ChatMessage` 有 `turn_id/status`，但工具记录表尚不存在；前端仍发 `chatHistory`。迁移要保留旧字段兼容一个版本，且只加载所有权校验后的持久记录。
- S4–S6：当前记忆后台仍按回合提炼与简单拼接摘要，`ConversationSummary` 没有摘要覆盖游标；暂无 `chat_action_drafts`，写入必须复用现有审核执行层、禁止模型直接执行写入。
- S7：之前的 `20261012_41` 已独立创建能力表，后续数据库迁移必须接在 41 之后；真实四模型 API 测试需要独立低额度 Key，未提供之前只能做模拟验证，不标记上线完成。

### S3 开始前核对（2026-10-12）

- `save_chat_progress` 会在打开 SSE 前创建本轮 user/assistant 两条 `chat_messages`，因此后端重读历史时必须用 `turn_id` 排除本次正在生成的两条，不能简单取所有已完成消息，否则会重复本次用户提问。
- `ChatMessage` 现有 `turn_id` 只有持久对话增量具备；手动追加和旧会话可能没有，读取时必须允许无 `turn_id` 的有效消息；并跳过空的 interrupted assistant。
- 工具日志尚未落库，`GET /api/conversations/{id}` 仅返回基本消息；S3 添加版本 42 的迁移和每条回复查询步骤恢复，S6 再迁移草案。此前 §10 的一次迁移约定因此进一步拆分，需在 S7 连续版本迁移测试。
- 旧 `_finalize_chat_context` 根据上下文窗口静默裁剪消息（而不是 80%→50% 并生成摘要）；S3 必须在它之前组织有覆盖游标的历史，避免把未摘要的消息遗漏。

### S4 开始前核对（2026-10-12）

- 当前 `_enrich_streamed_chat_turn` 每轮都调用拼接式 `upsert_conversation_summary` 与 LLM 记忆提取，每 10 轮调用反思；尚未做累计结构化 `conversation_digest`。替换时仍保留错题检测与学习事件，避免引入回归。
- S3 的 `covers_until_message_id` 专用于模型上下文中已压缩的早期消息；S4 新增独立 `digest_until_message_id` 游标记录周期摘要进度，避免刚总结的新消息在 80% 以下就被省略。
- UserMemory 已用 `status=active/staged/ignored` 及 `review_status=confirmed/staged/ignored` 控制读取；新增 `confirmed_by/memory_kind/importance` 不能把以前已确认的记忆默认变成自动记忆。重要的用户自述仍可自动生效，但 AI 对敏感性/真实性的判断可能失误，因此服务端必须核对原文证据，并将不确定信息按待确认处理。
- `conversation_digest` 路由场景、英文设置尚不存在；新增场景只增加可选路由，缺少配置则沿用 `chat_main`。闲置 10 分钟扫描尚无对应稳定定时器，先实现可复用的扫描函数并在 S7 接调度。

### S5 开始前核对（2026-10-12）

- 现有 `CoachPreference` 存储教练通知与自主性设置，尚无跨对话隐私开关；优先扩展此表而不是使用前端 localStorage，以便后端工具端真正强制执行。默认 true，增加迁移 44。
- `query_terms` 已提供中英关键词和中文 bigram，`ChatConversation`、`ConversationSummary`、`ChatMessage` 可用用户 ID 做 SQL 范围过滤；第一版按方案采用 owner-scoped SQL，再用关键词相关度和时间排序。
- 现有 `outbound_url.validate_ai_provider_url` 允许非生产环境访问私网，这是预期的本地 AI 模型场景，但不能复用于 `fetch_url`。对 `fetch_url` 必须新增无条件公网 DNS/IP 检查 + 连接时再次校验并锁定已验证地址、手动逐跳验证重定向，避免 SSRF/DNS rebinding。
- 原 AgentKernel 的 `search_memories` 只读已确认内容；教练版需单独覆盖查询，包括 staged 并明确标记 `unconfirmed`，不能改变 AgentKernel 原有行为。

### S6 开始前核对（2026-10-12）

- 当前 `/api/agent/write/execute` 的共用业务执行函数 `execute_agent_write_draft` 只支持 `create_note`、`create_goal_tasks`、`add_daily_plan_items`；Anki 卡片和错题各自已有含事件/复习排期/幂等保护的创建路由，应在确认后复用业务层而不是重建另一套不一致的实体创建逻辑。
- 现有 `WRITE_TRIGGERS` 会在用户发消息之前拦截并生成另一个草案，模型支持工具调用时会冲突；S6 改为按供应商工具能力决定是否保留旧拦截。对于不支持工具的模型必须保留原有编辑/确认功能。
- S2 工具执行器当前只接受 `name,args`。写入草案要关联 `tool_call_id` 并持久化，因此仅为 `kind=write_draft` 的执行额外传入 call_id，保留只读旧接口契约。
- 草案确认会真正修改学习数据，必须由明确的已认证 POST 单独触发，数据库用锁和状态机保证双击/重试不会重复写；模型工具调用阶段只能落审计草案，而不执行任何笔记、任务、卡片、错题写入。

### S7 开始前核对（2026-10-12）

- 供应商设置中 `max_context_tokens/max_output_tokens` 已可手动编辑，但占位符仍停留在 32k/16k 旧默认，缺少 258k/128k、新窗口限制解释和显示可调整的教练查询轮数。S7 更新显示、提供教练级别 1–30 的设置并在后端真正读取（不能仅做前端滑块）。
- S5 的跨对话开关已有后端 API，但 AI 设置页尚未使用；需要让用户看见默认开启的选项，且禁止仅 localStorage 的假开关。
- S2 新组件 `TurnProcess`、S4 `MemoryChips`、S6 `ActionDraftCards` 文案大多是中文；S7 提供英语文本路径并做基础构建和 UI 测试，完整产品翻译属于其他上线计划项。
- 目前 context compaction 只在进入模型调用前执行，模型多次工具调用的结果累积尚未在 80% 动态压缩；后台也缺 70% 提前整理、10 分钟空闲对话扫描和超过 15 秒工具执行的 SSE 心跳。S7 增加安全的分层兜底与测试，不删除历史证据。
- 真实 YunRelay 低额度测试 Key 当前未提供；不能完成 Claude/GPT/DeepSeek/Gemini 的真流式/工具联调。迁移 41–45 已拆分；先在空库及合成老库演练并保持原生产 PostgreSQL 完全不变。若没有可用的恢复数据库副本，不将迁移演练写成已完成的线上数据验证；本轮只 commit 不部署。

### S7 阶段验收记录（2026-10-12）

- 已提交代码 `7223059`：AI 设置页新增跨对话参考开关及 1–30 轮查询设置（后端强制），供应商输入框说明 258k/128k 默认预算；工具查询步骤、记忆提示、写入草案新增独立英语显示分支和界面单测。
- 工具运行时超过上下文 80% 时先保留调用 ID/推理块并缩短较早工具回执，再尝试 AI 整理历史文本；空间依旧不足时以 `context_full` 安全收尾。连续执行工具阶段每 15 秒发送 SSE 心跳注释，用户取消仍保留既有持久化行为。
- 后端完成回复后 70% 预摘要；PostgreSQL 进程启动按 60 秒轮询闲置 10 分钟的对话并生成结构化摘要（PG advisory lock 防多实例重复），SQLite 桌面版仅保留回合后摘要，禁用周期额外数据库写入。新增迁移 46 配置 `max_tool_rounds`。
- 全部前端 Vitest 80 文件 483 项通过；S7 本批核心后端 56 项通过，教练及记忆组合 57 项通过，协议出站测试 41 项通过，旧关联回归另 46 项通过；TypeScript + Vite 构建通过。
- 已在隔离 SQLite 运行所有 Alembic 升级并做 schema drift 检查；另从 41 构造带原始用户、历史消息及偏好的**合成老库**升级至 46，原记录与新默认值均保留。并未使用真实 PostgreSQL 生产备份副本。
- 整仓共发现 1233 项后端测试，第一次整库尝试在约 53% 超时并暴露了 17 项旧测试仍假设前端上传历史；这些测试的**替身**已修改为模拟后端可信历史，复验 17/17 通过。全仓尚未全部跑完，不能称整库通过。
- 发布阻断条件：四协议真实低额度 Key 测试、真实 PostgreSQL 备份恢复/迁移与回滚演练、桌面和 390px 浏览器中英 E2E、剩余后端 CI。没有执行生产部署或 GitHub push。
- 完整交接：`docs/updates/2026/2026-10-12_s2-s7_handoff.md`。本次仍保留不相关的 10-10 预上线方案工作树改动与 `scripts/import_jh_study_roadmap.py` 未跟踪文件。

### S6 阶段验收记录（2026-10-12）

- 新增迁移 45：`chat_action_drafts`。模型工具调用仅保存 `pending` 草案，并产生 `draft_created` SSE；不调用领域写入。独立的认证接口 `/api/chat/action-drafts/{id}/confirm|dismiss` 在用户点击后经所有权验证、结构化参数校验和数据库行锁执行，重复确认返回已有结果；未确认或撤销不写入。
- 新增五类工具草案 `create_note/create_goal_tasks/add_daily_plan_items/create_review_cards/add_wrong_question`；前 3 类复用原 Agent 写入业务服务；新复习卡和错题通过原有包含复习排期的创建路由。前端草案卡可确认、编辑、不要、批量确认，刷新后从已保存的 assistant 消息恢复草案。
- 原 `WRITE_TRIGGERS` 在供应商支持原生工具时让模型先自行判断；不支持工具或版本不兼容时仍使用原 Agent 预制草案，避免回退能力丢失。
- 验证：含 Chat Completions、Responses、Messages 的 draft SSE 契约、未确认无领域数据、重复确认幂等、他人草案无法确认、卡片确认后排期等，S6 邻近回归 25 项通过，前端 TypeScript 与构建通过。
- 与方案的差异：复习卡和错题的编辑暂通过结构化 JSON 弹窗提交，视觉和易用性不如笔记/任务的专用编辑器；真实 Key、用户端浏览器完整交互回归与数据迁移仍需 S7/发布前验收。

### S5 阶段验收记录（2026-10-12）

- 新增迁移 44：`coach_preferences.cross_conversation_enabled` 默认 true，后端 `GET/PUT /api/conversations/coach-privacy`。关闭后，最近对话块不生成，`search_conversations` 与 `read_conversation` 限制当前对话，`get_tool_result` 也不会绕开该限制。
- 最近 14 天其他对话最多 5 条、总预算约 600 token；SQL 关键词检索重用 `query_terms`，返回摘要和命中消息上下文，旧对话原文通过 `read_conversation` 返回，所有查询都按拥有者过滤。
- 新增 `read_material`、`get_tool_result`、`get_review_queue`、`get_goals_and_plans`、`get_study_stats`、`fetch_url`，加强 `search_wrong_questions` 筛选，教练专用 `search_memories` 包含 staged 且明确 `unconfirmed`；旧 AgentKernel 工具行为保持不变。
- `fetch_url` 的私网拒绝不取决于部署环境。URL 限定 HTTP(S)/标准端口，无账号密码、禁内部 DNS 和内网 IP；采用无代理、验证 DNS 后连接时再次校验并绑定 IP 的 HTTP client；逐跳手工校验重定向，超时和正文最多 2MB，HTML 仅输出文本。网络安全及搜索专项测试 20 项通过；生产环境真实公网网页访问尚未实测。
- 与原计划差异：跨对话检索第一版扫描近期最多 250 个会话、2500 条消息，可能漏掉极早的历史，需要后续引入全文索引并评估规模。

### S4 阶段验收记录（2026-10-12）

- 新增迁移 43，增量 `conversation_digest` 累计摘要（每四轮或新增内容达到 8k token），新路由场景 `conversation_digest`。旧每轮拼接摘要、每轮记忆提取和每十轮反思已从教练后处理链路移除，保留错题检测及学习事件。
- `digest_until_message_id` 与 S3 的上下文压缩游标相互独立。Digest 的模型输出用 Pydantic 严格解析，按完整的新消息分块处理后才推进游标；无可用模型或校验失败时不更新游标。
- 记忆自动生效需 `stated` + 用户消息 ID + 原文逐字证据 + 非敏感 + 非冲突；模型推断、敏感及冲突走现有待确认及声明审计；允许用户撤销自动记忆（`POST /api/memory/memories/{id}/undo-auto`）。新增 per-message `chat_memory_events`，刷新后显示自动记住/待确认提示卡。对高重要度的明确事实不额外阻断。
- 本批自动化验证包括敏感/冲突/虚构证据不能自动确认，专项与邻接回归 22 项通过、前端 TypeScript 构建通过。闲置 10 分钟扫描仍待 S7 加入进程级调度，AI 模型输出与英文界面真实联调仍待办。

### S3 阶段验收记录（2026-10-12）

- 后端已改由所有权校验后的 `chat_messages` 读取模型历史，不再信任客户端的历史参数；自动过滤当前回合和未完成空回复。前端停止携带历史负载，兼容字段仅保留在后端请求模型。
- 新增迁移 42：`chat_tool_calls`、摘要覆盖游标、`chat_turns.stop_reason`。工具记录与回复关联、按用户隔离、重新打开对话可恢复查询过程；分支会复制已完成回复的查询记录，摘要重新计算，不沿用旧摘要。
- 自动压缩：输入到有效上下文 80% 时，用 AI 累计整理较早的完整消息（含分段输入），先成功写入覆盖游标，再从模型原文上下文中移出这些消息，近期消息目标约 50%。失败时直接中止，不默默丢历史。已通过基础 SQLite 断言。尚未实现后台 70% 预压缩、工具循环中的结果压缩和完整跨模型长对话 E2E，列为后续合并验收项。
- 与 §7.1 的差异：早期对话复制时工具来源可保留，`loop_stopped` 的 stop_reason 不会自动复制到新分支，待最终验收补齐。

### S2 阶段验收记录（2026-10-12）

- 已将 S1 Codec 接入教练 `POST /api/chat/send` 的多轮调用路径；工具使用会产生 `tool_call_started`、`tool_call_finished`、`loop_stopped` SSE，前端可展开查询步骤。只读工具仍用经过验证的 AgentKernel 执行器，每次并发查询使用独立 DB 会话；同参数调用去重，输入参数严格验证，单轮 30 步、5 分钟查询闸及最终 `tool_choice:none` 已有模拟测试。
- Claude 继续使用原有 DNS 防护的 HTTP 传输而非未经审核的独立 SDK；补充签名 thinking 块流拼装与重播契约测试。工具回复按不可信上下文包装。
- 尚需在 S3/S5/S6 完成工具记录持久化与来源恢复、缺失的新增只读工具、草案写入工具。这里是 S2 的可测试运行基础，不把整个 §S 标记为已完成。

### §A 开始前核对（2026-10-12）

- 当前 `OnboardingDialog` 只有学习闭环步骤和示例路径，未有 AI 连接步骤。`CoachPage`/小球也没有共用 `ConnectAIPanel`；故按 §A 新增共享组件而非拆散旧页面。
- `chat._ai_configuration_error` 现有错误码为 `AI_PROVIDER_NOT_CONFIGURED`（HTTP 400），而 §A 新建议 `ai_not_configured`；本批应兼容旧码，不突然破坏老客户端。
- `AIProviderFactory` 用户级路由可能绑定 `chat_main`，只设置 `is_active` 不保证教练用到新模型；快速连接时须同步将主路由指向新供应商。
- `AI_SETUP_GUIDE_*` 等部署选项当前不存在；本批默认留空、公开配置隐藏营销卡片；只有部署者显式配置才显示。
- 模糊 `sk-` Key 若依方案直接跨多家外部供应商探测，可能把凭证提交给不相关的厂商。优先明确前缀或用户填写的 Base URL；不确定时必须要求用户手选或显式确认，避免无提示泄露密钥。

## 15. 10-12 复核结果（代码 `aa6df84`，推广前必须修完）

**怎么查的**：
- 全量测试：后端 1179 项通过、55 项跳过、**1 项失败**；前端 483 项通过，类型检查、lint、构建都通过。
- 自写的严格假服务器：用**真实的 OpenAI SDK 和 httpx** 加本机 HTTP，按各家真实规则和真实报错格式校验请求，直接驱动 `run_turn`。已提交的测试都是注入假数据流，绕过了 SDK 和 HTTP，所以下面 P0 的问题没有被发现。
- 隔离实例全链路：临时 SQLite 加 uvicorn，没碰线上。依次走了注册、示例数据、配置供应商、两轮对话（查询工具 + 写入草案）、刷新恢复、重复确认、跨用户访问。
- 脚本在 `output/s-verify-20261012/`（不进 git）：`strict_e2e.py`、`responses_e2e.py`、`full_e2e.py`。在 `backend/` 下用 `venv/bin/python ../output/s-verify-20261012/<脚本>` 运行。**修完后三个脚本必须全部通过**，并且要改写成仓库里的正式测试：用本机严格服务器加真实 SDK，不用注入的数据流。

**已确认正常的**：
- 三种协议的回放：Claude 带签名的思考块；Responses 的推理项排在函数调用前面一起回传。
- 最后一轮仍然声明工具，并设为 `none`。§1 第 9 个问题已修好。
- 30 轮上限（31 次请求，最后一次不调用工具）。
- 历史只从数据库读，前端伪造的 history 被忽略。
- 工具过程刷新后能恢复。
- 下一轮带上工具记录。
- 草案确认前不写入，重复确认只写一次。
- 其他用户读不到对话、也确认不了草案。
- `fetch_url` 的内网防护。
- 记忆分级规则。

### P0：不修的话，大部分用户第一条消息就失败

1. **Responses 协议完全不可用**。
   - 现象：`codecs/responses.py` 把 `stream: True` 放进请求体，再传给 `client.responses.stream(**options)`，SDK（3.20.0，旧版也一样）直接抛出 `TypeError: unexpected keyword argument 'stream'`。
   - 影响：所有官方 OpenAI Key（「粘贴即用」把 `sk-proj-` 识别为 Responses）的教练对话都会失败。
   - 修法：调用 `responses.stream()` 前去掉 `stream`。复核时在测试脚本里临时去掉它，完整流程就通过了。

2. **输出上限 128k 被原样声明给所有不在目录里的模型，失败后不会恢复**。
   - 目录（`model_catalog.py`）里只有 Claude 4.5 及以上和 gpt-5。其余模型都声明 `max_tokens=128000`。实测在 DeepSeek 风格（上限 8192）、GPT-4o 风格（上限 16384）、Claude Sonnet 4（上限 64000）的严格服务器上，第一条消息都是 400。
   - 无法自愈的三个原因：
     - 工具循环的请求绕过了 `request_with_parameter_retry`，没有任何重试；
     - 编解码器调用 `request_parameters(...)` 时没传 `base_url`，所以之前学到的「不支持的参数」也用不上；
     - `classify_capability_error` 对真实报错格式全部返回空，学不到上限。实测了四种格式：
       - DeepSeek：`valid range of max_tokens is [1, 8192]`
       - OpenAI：`supports at most 16384 completion tokens`
       - Anthropic：`max_tokens: 128000 > 64000, which is the maximum allowed …`
       - OpenAI：`maximum context length is 128000 tokens`
   - 修法：
     1. 编解码器的请求走同一个「失败一次 → 学习 → 重试一次 → 持久化」的包装，前提是还没有输出任何内容。至少覆盖 `max_tokens` 过大、上下文过大、不支持的参数（含 temperature）三类。
     2. `request_parameters` 传入 `base_url`。
     3. 识别规则至少覆盖上面四种格式，并补成测试用例。
     4. 目录补充常见家族，数值按官方文档：DeepSeek、通义、GPT-4o / 4.1、o 系列、Gemini 2.x / 3、Claude 3.x / 4.0 / 4.1、Grok、Kimi、GLM。
   - 用户的决定不变：默认上限仍是 128k，只是「声明值超过模型能力时自动降下来并记住」。

3. **端点不支持工具时，每条消息都失败**。
   - 旧代码会记住「不支持」并改走普通对话；新的工具循环直接把 400 抛给用户，下一条消息照样失败。
   - 修法：第一轮在还没有输出时，识别出「不支持工具」的 400 → 持久化 `supports_tools=false` → 本次改走「先检索」流程，并给前端一个提示事件。

### P1

4. **CI 会红**：`tests/test_transaction_ownership_architecture.py` 失败。下面 5 处服务函数内部提交了事务，但没有登记：
   - `coach_chat_store.persist_tool_receipts`、`coach_chat_store.prepare_context_window`；
   - `coach_drafts.create_action_draft`、`coach_drafts.decide_action_draft`；
   - `coach_idle_digest_worker.run_idle_digest_iteration`。

   按该测试的规则登记理由。其中 `prepare_context_window` 在请求中途提交了请求自己的会话，要重点说明理由，或者改成由调用方提交。
5. **英文缺失翻译从 27 条涨到 84 条**。其中 `ConnectAIPanel` 占 27 条，它在新手引导里，属于 Q3「前 3 分钟必须英文干净」的页面。其余主要在 `AISection`（21 条）、`SystemSection`（9 条）、`ActionDraftCards`（7 条）。按 §9 的要求补齐，并把 `i18n:audit` 加进 CI。
6. **Claude 工具循环出错时看不到原因**：`turn_runtime._messages_http_stream` 在 `raise_for_status()` 之前没有 `await response.aread()`。实测用户只能看到「400 Bad Request」，看不到上游给出的原因。这是 F4 在新路径上的回退。

### P2

7. **带进下一轮的工具记录没有内容**。现在是「search_wrong_questions: search_wrong_questions: 已返回结果 (记录 1)」：工具名重复，而且没有任何事实。§7.4 要求按工具生成带要点的摘要，例如「错题 3 条：#12 定积分换元…」。现在模型要先调用 `get_tool_result` 才知道上一轮查到了什么。
8. 刷新后，中文界面的查询过程显示英文工具名。`tool_process_for_messages` 把 `label` 设成了 `tool_name`，应该用注册表里的 `label`。
9. 没有实现 `remember` 工具。用户说「记住……」后，要等摘要任务才生效：每 4 轮或 8k token 一次；闲置扫描只在 PostgreSQL 上运行，桌面版 SQLite 没有。
10. `compact_plain_history_with_ai` 用 `'\\n'.join`，拼出来的是字面的反斜杠 n，不是换行。
11. `fetch_url` 遇到带 `#片段` 的网址直接拒绝。搜索结果里常有这类网址，应该去掉片段后再读。
12. 工具阶段 5 分钟的计时包含了模型思考时间，而方案写的是工具阶段。可以接受，但要在文档里写清楚。

**修完后的验收**：
- 上面三个脚本全部通过；
- 后端全量测试无失败；
- `i18n:audit` 不超过 27 条（Q3 的范围内为 0）；
- 再按 §12 用真实 Key 验收。

### §15 实施与复验记录（2026-10-12，修复 P0→P1→P2）

- **P0-1 Responses**：`ResponsesCodec.stream` 传入 SDK 时剔除 REST-only 的 `stream` 字段，保留 wire 体原样语义；正式 HTTP 测试真实运行 OpenAI SDK 3.20.0，验证签名推理项与函数调用次序。
- **P0-2 模型能力**：为三编解码器传入真实 `base_url` 作为参数兼容性缓存键；工具循环在**没有收到任何模型事件**时允许一次 400 更正/重试，调用原有观察器持久化上限和不支持的参数；补四种上游报错识别并扩充精确型号目录。128k 仍为全局输出上限，实际请求受到模型/来源上限约束。Claude 3.7 的旧 64k 输出上限仅用于仍在第三方中转可用的历史模型。
- **P0-3 无工具模型**：首轮明确的 `tools` 400 将 `supports_tools=false` 写入能力表并记入进程缓存，使用有权限的只读工具最多预检索两次后按普通对话重试，前端收到 `tool_fallback_notice`；不会把猜测的工具错误误判为不支持。
- **P1-4 事务**：新增四个服务提交所有权登记；`prepare_context_window` 改为 `flush`，由 `chat_send` 在释放/回滚流式请求会话前提交成功的摘要游标；另登记了 P2 `remember_direct_statement` 的独立事务。
- **P1-5 国际化**：补齐当前审计发现的 84 条及新增的 2 条；`npm run i18n:audit` **缺失 0 条**（阈值 ≤27，新手引导 0）。将该命令加入 `.github/workflows/ci.yml` 的 frontend job。
- **P1-6 Claude 报错**：`_messages_http_stream` 对 400/其他 HTTP 错误先 `await response.aread()` 再抛出，保留上游 JSON 详情供判断，避免仅显示 HTTP 状态。
- **P2-7/8**：跨轮工具摘要保留错题编号、标题、前三条事实与数量，缓存命中保留原有摘要和来源；移除重复工具名称；重开历史 UI 标签使用注册表中文描述。
- **P2-9 remember**：增加带严格参数 Schema 的 `remember` 工具；只接受当前有所有权的原始用户消息，需明确「记住……」意图和原文逐字证据，拒绝模型编造/否定语句；非敏感无冲突可直接记录，敏感/冲突进入确认并发出 `memory_created` SSE，保留记忆审计。此工具不授予任意领域写入权限。
- **P2-10/11**：历史 AI 摘要输入用真正 `\n` 分隔，不再发文字反斜杠；`fetch_url` 公网 URL 允许 `#fragment` 并在安全验证后剥离，仍拒绝私网和内网。
- **P2-12 时间口径**：当前 300 秒限制按**整个工具调用循环的墙钟时间**计算，包含模型生成/思考、工具执行、网络等待，并非仅统计工具函数自身的执行时间。目的为限制请求总耗时；如果以后需要单独累计工具用时，应另设独立指标与测试。

**正式仓库测试**：

- `backend/tests/test_coach_sdk_http_e2e.py`：真实 OpenAI SDK、127.0.0.1 严格 Uvicorn 端点，Chat Completions、Responses 和 Claude 专用 httpx；无 `stream_transport` 注入；保留签名 thinking/加密 reasoning 的协议复核。
- `backend/tests/test_coach_full_http_e2e.py`：真实 Uvicorn 隔离 FastAPI 应用 + 新建临时 SQLite + 本机模型 HTTP 服务；覆盖注册、模型配置、真实 SDK 工具请求、数据库历史重读、草案确认幂等和跨用户拒绝。
- `backend/tests/test_coach_remember_s15.py` 与 `backend/tests/test_coach_s15_regressions.py`：记忆证据/敏感性、模型 400 错误解析、目录上限、工具摘要和网址片段。
- 原始 `output/s-verify-20261012/` 三脚本保持原样，最终复跑均成功；正式仓库测试由 pytest 自动在 CI 运行。

**最终验收**：后端按全量 `tests/test_*.py` 文件四组执行（避免环境单次命令超时），分别 `319/316/297/280` 通过、`4/31/4/5` 跳过，合计 **1212 passed, 44 skipped, 0 failed**，另外 205 subtests 通过；前端 Vitest **483/483**，TypeScript/生产构建、ESLint 均通过；国际化缺失 **0**。模型目录的最终逐项校正另由专项 HTTP/目录回归复验；完整四组结果记录位于服务器 `/tmp/s15-backend-group-{0,1,2,3}.log`。

**发布范围**：只提交 Git，不部署、不迁移生产库、不 push；真实外部提供商 Key 的 §12 用户验收与恢复的真实 PostgreSQL 副本升级演练仍是独立上线前工作，不以本机严格测试冒充真实公网联调。

### 10-12 二次复核（代码 `9fbdcfc`）：§15 全部通过

- 后端全量单次运行：1213 项通过，55 项跳过，0 项失败。前端：483 项测试通过，类型检查、lint、构建都通过。`i18n:audit` 缺失 0 条：审计脚本没有改动，测试里也没有新增跳过标记。
- 原来的三个脚本全部通过。
- 新增 `output/s-verify-20261012/persist_e2e.py`：真实接口，两条消息，中间重启后端。验证通过的有：
  - 未知模型：输出上限第一次被拒（400）后，降到 8192 重试成功，写入 `ai_model_capabilities`（来源 learned），之后的消息和重启后直接用 8192；
  - 端点不支持工具：第一条消息自动回退，之后的消息和重启后都直接不带工具；
  - Claude 出错时，界面能显示上游给出的具体原因；
  - Key 错误时显示明确的提示。
- 还没做（上线前）：
  - 用真实 Key 验收（需要 YunRelay 测试 Key）；
  - 在线上数据库的恢复副本上演练迁移 41–46；
  - 桌面和 390px、中英文的浏览器检查；
  - 按部署流程上线。

## 16. 10-12 真实 Key 验收（代码 `9fbdcfc`）

**环境**：
- 隔离实例：临时 PostgreSQL 16 容器，迁移从空库跑到 `20261012_46`，后端运行当前代码；没碰线上，测完已删除容器和数据。
- 账号：新注册的 `coach_tester`，导入了示例数据。
- 模型：中转站 `api-al.xyleisure.site`，模型 `gpt-5.6-sol`（推理模型），先走 Chat Completions，再切到 Responses。
- 驱动脚本：`output/s-verify-20261012/realkey_e2e.py`（Key 从环境变量传入，不写进文件）。

**通过的**：

| 场景 | 结果 |
| --- | --- |
| 粘贴即用（填了 Base URL） | 识别为自定义中转站，选 Chat Completions，选中 `gpt-5.6-sol`，连接成功，工具调用可用 |
| 普通提问「费曼学习法是什么」 | 没有调用工具，正常流式输出 |
| 「我最近有哪些错题、有什么共同点」 | 调用 `search_wrong_questions`，回答基于真实数据 |
| 「按目标和这周情况把明天安排加进计划」 | 依次调用 `get_goals_and_plans`、`get_study_stats`、`get_review_queue`、`get_today_tasks`，最后生成 `add_daily_plan_items` 草案；确认后 `/api/plans/2026-10-13` 里有这两项 |
| 「记住：我每天晚上 9 点以后才有空」 | 调用 `remember`，作为自动记住生效（stated、importance=high、`confirmed_by=auto`），符合 §8 和 10-12 的决定 |
| 联网「Python 最新稳定版」 | 先 `web_search`，再 `fetch_url`，回答带来源 |
| 追问「第二个来源说了什么」 | 直接 `fetch_url` 读原网页，没有重新搜索 |
| 新开对话问「之前聊的错题共同点」 | 调用 `search_conversations`，准确复述了上一轮的结论 |
| Responses 协议：查错题加一轮追问 | 正常。真实中转站接受 `store` / `include` 和推理项回传 |

**延迟**：
- 首字常在 10–20 秒，涉及多步或联网时 45–90 秒。
- 对照测试：直接调用中转站（带同样 26 个工具），首字 10–15 秒；经过启问是 4–17 秒，两者在同一水平。所以慢在推理模型和中转站，不是程序开销。
- 以后可以考虑在设置里加「推理强度」选项，不在本期。

### 新发现（推广前要修）

1. **P0：对话压缩后会永久卡死**。
   - 复现：上下文上限设成 24000，先发一条短消息，再连发 3 条长笔记（每条约 5300 token）。第 3 轮触发了压缩（`context_compacted`）；**从第 4 轮起每条消息都直接返回「上下文空间已用完…请新建对话」**，第 5 轮只问了一句很短的话，也一样。
   - 原因：三套预算各算各的，互相对不上。
     - `prepare_context_window` 在 80% / 50% 时压缩，但估算里**不含**之后由 `_finalize_chat_context` 加进来的上下文（资料、笔记、记忆、画像等，最多约 1.2 万 token），也不含工具定义（26 个工具约 3400 token）。
     - `_finalize_chat_context` 还在按 100% 的 `max_context_tokens` 做旧式裁剪，同样不算工具。
     - `run_turn` 里的检查包含全部内容，按 80% 判断。它的应急办法 `compact_plain_history_with_ai` 遇到旧文字超过 `effective_context // 3` 时直接放弃，于是落到 `context_full`。
   - 默认 258k 时同样会发生：「不含附加上下文时低于 80%、含上时高于 80%」的那一段会卡住，直到又攒够内容、触发下一次压缩。上下文较小的模型更容易碰到。
   - 修法：
     - **只留一套预算**：压缩判断要算上最终发送的全部内容（系统提示词、附加上下文、工具定义、历史、当前消息）。附加上下文给一个占比上限，例如不超过有效上下文的 10%。
     - 循环里发现超线时，走和发送前**同一套**基于摘要的压缩（`digest_history_slice`），不能直接放弃。
     - 任何情况下都不能让一个对话永久不可用：压缩后仍然放不下时，应该减少附加上下文、只保留最新消息，而不是停止。
   - 验收：用上面的复现步骤，第 4、5 轮都能正常回复，第 5 轮能答出开头的那个细节（来自摘要或 `read_conversation`）。

2. **P1：系统提示词里没有当前日期和时间**。
   - 现象：模型不知道今天几号。联网追问时它说「如果当前日期早于该日期……依据不够严谨」，把自己正确的回答否定了。排计划那次日期是对的，是因为碰巧从工具结果里推出来了。
   - 修法：在教练的系统提示词里加入「当前时间：YYYY-MM-DD 星期几 HH:MM（用户时区）」。时区用 L 已经记录的浏览器时区；没有时按服务器时区，并注明。错题检测等后台提示词也一样。

3. **P1（需要用户决定）：后台的「错题自动检测」会写入假错题，而且不经确认**。
   - 现象：联网那轮用户只是提了个问题，`_detect_and_create_wrong_questions`（每轮调用一次模型，场景 `wrong_detect`）却把**模型自己**的自我纠正，记成了用户的错题：「将 Python 3.15.0 称为已经发布的稳定版…」，标为未掌握。后面「查错题」时，这条假错题被当成真实数据讲给用户听。
   - 这和「写入任何东西之前先问你」相冲突，而且每轮多一次隐藏的模型调用。这次的 S6 已经有了 `add_wrong_question` 草案工具，可以由教练在用户真答错时当场提出草案。
   - 建议：推广前**关闭后台自动写错题**，改由教练用草案工具提出；或者至少改成「待确认」，并要求证据必须逐字来自用户消息（和 §8 的规则一样）。
   - **10-13 用户决定：改成「待确认」**。方案见 §17.3。

**其他观察（不用改）**：模型拒绝把「学习暗号」存成长期记忆，因为它看起来像口令。这个判断合理。

## 17. 10-13 修复方案（§16 的三个问题）

状态：方案已定，**未实施**。代码基线 `9fbdcfc`，下面的行号都按这个提交，动手前先核对。
执行顺序：17.1 → 17.2 → 17.3。全部做完后，按 §17.4 的验收全部通过才算完成。

### 17.1 P0：一个对话只用一套上下文预算

**现在为什么会卡死**

| 位置 | 做了什么 | 问题 |
| --- | --- | --- |
| `services/coach_chat_store.py:163` `prepare_context_window` | 用到 80% 时压缩，压到 50% | 估算只算了「基础系统提示词 + 摘要 + 历史 + 当前消息」。之后才加进来的附加上下文（`ContextBuilder` 默认上限 12000 token）和工具定义（26 个工具约 3400 token）都没算 |
| `routers/chat.py:1015` `_finalize_chat_context` | 渲染附加上下文，再按 100% 裁剪历史 | 附加上下文的上限是 `min(12000, 上下文 − 系统提示词 − 当前消息)`，可以占满剩下的全部空间。工具只按 `min(1024, 上下文 / 20)` 估。历史用旧的 `_trim_messages_for_context_budget` 直接丢，丢掉的消息没有进摘要 |
| `ai/turn_runtime.py:397–428` `run_turn` | 把全部内容算进去，按 80% 判断 | 应急用的 `compact_plain_history_with_ai`，在旧文字超过 `effective_context // 3`、或者少于 3 条时直接放弃。总量到约 98% 时，返回「上下文空间已用完」 |
| `routers/chat.py:585–588` | 把「该对话已有摘要」放进附加上下文 | 和 `prepare_context_window` 放进系统提示词的那份摘要**重复**，同一份摘要占了两次 |
| `coach_chat_store.py:226`、`:229`，`services/conversation_digest.py:62`，`services/conversation_digest_service.py:206` | 摘要截到 600 字 | 长对话的累计摘要只剩 600 字，后面再问开头的细节基本答不出来 |

用 §16 的复现参数（上下文 24000）算一遍：
- 压缩把历史压到 50%，约 12000；
- 附加上下文再占最多 12000；
- 工具定义 3400；
- 合计约 27400，超过上限，于是在 `run_turn` 里落到「已用完」。

之后每一轮附加上下文都会重新填满，所以这个对话永远出不来。

**改法：发送前一次算清所有内容；循环里只处理本轮新增的工具结果**

1. **新增一个预算函数**，放在 `coach_chat_store.py`，例如 `plan_context_budget`。发送前和后台预压缩都只用它。
   - 输入：
     - 模型档案；
     - 本轮**实际要发送**的工具定义：用 `coach_tool_schema` 对本轮的 `enabled_tools` 生成后再估算。不支持工具时为 0。Anthropic 协议按 `run_turn` 的规则，声明全部工具。
   - 输出：
     - `effective`：`compute_budget` 的 `effective_context`；
     - `fixed`：基础系统提示词 + 当前消息 + 工具定义 + `safety_margin`。
       - 基础系统提示词包括：人格、模式提示、工具使用说明、近期对话块、§17.2 的当前时间行。
       - 当前消息带图片时，沿用现有的估算方式。
     - `extras_cap`：附加上下文的上限，取 `min(12000, effective × 10%, (effective × 80% − fixed) ÷ 2)`，小于 0 时按 0。这样小上下文的模型不会被附加上下文挤满。
   - 只有 `fixed > effective` 时才返回 422，也就是当前消息本身就放不下。文案保留「当前问题与必要指令超过上下文上限，请缩短问题或提高模型的上下文上限。」
2. **发送前的顺序**（`/send` 在 `chat.py:1444–1495`，`/send-sync` 在 `chat.py:1854–1884`，两处都改）：
   1. 拼好基础系统提示词，不含附加上下文；
   2. 先构建附加上下文：`builder.token_budget = extras_cap`，记下实际用了多少；
   3. 再判断历史：`fixed + 附加上下文 + 摘要 + 历史 ≥ effective × 80%` 时压缩，目标是总量 ≤ `effective × 50%`。
      - 也就是历史预算 = `effective × 50% − fixed − 附加上下文 − 摘要`。
      - 历史预算小于 0 时按 0 处理：除当前消息外，历史全部进摘要。
   4. `_finalize_chat_context` 只负责两件事：拼接，以及设置 `provider.max_context_tokens` 和 `provider.max_output_tokens`。
      - **不再**自己定附加上下文的上限，**不再**裁剪历史。
      - 计算输出上限时，`tool_tokens` 用真实的工具定义大小，不再用 `min(1024, …)`。
   5. 正常路径里不再调用 `_trim_messages_for_context_budget`。它只留给 `_lower_chat_context_from_error`，也就是收到上下文超限的 400 之后那一次重试。
3. **压缩不再报错卡住**（`prepare_context_window` 第 197–222 行）：
   - 当前消息以外的历史**可以全部**进摘要，`kept` 为空也可以。去掉「最新消息超过上下文压缩目标」这个 422。
   - 摘要生成失败（供应商报错或返回空）时，**不再返回 503**：
     - 这一轮只带放得下的最新几条消息，照常发送；
     - 覆盖游标 `covers_until_message_id` 不前进。原始消息都还在数据库里，下一轮会再试着摘要；
     - 系统提示词里加一句：「更早的对话这次没有整理进摘要；需要时用 read_conversation 查看。」
     - 记一条 warning 日志；
     - SSE 发 `{'type': 'context_compacted', 'phase': 'fallback_trim', 'summarized_messages': 0}`。前端现在不显示 `context_compacted`，这次也不用改前端。
   - 单条很长的历史消息不用特殊处理：`digest_history_slice` 已经会分块。
4. **工具循环里**（`run_turn` 第 397–428 行）。发送前已经保证不超过 80%，循环里变大只会是因为本轮的工具结果：
   1. 超过 80% 时，先 `compact_old_tool_results(keep_latest=2)`，和现在一样；
   2. 仍然超过：`keep_latest=0`，所有工具结果都缩成摘录，ID 和推理块都保留；
   3. 仍然超过：对历史里的普通文字，用**和发送前同一套**分块摘要 `digest_history_slice`，取代 `compact_plain_history_with_ai`，并去掉 `effective_context // 3` 和「少于 3 条」这两个放弃条件。最新一条用户消息不动；
   4. 仍然超过：停止调用工具（`context_full`），用已有的结果回答。这是正常结束，不是报错；
   5. 「上下文空间已用完」只留作最后的兜底：连不带工具的最终回答都放不下时才出现。按上面的预算，这种情况应该已经在发送前被 422 拦住了。文案改为「这次查到的内容太多，放不下了。原始结果已保存，可以把问题拆小一点再问。」，不再建议新建对话。
5. **后台预压缩**（`coach_chat_store.py:141` `proactive_compact_conversation`，70% 触发）：改用同一个预算函数。预留量 = 工具定义 + `extras_cap` + 2000（系统提示词的估计值）。不再用「你是学习教练。」这句短提示词来估算，否则 70% 的含义和前台对不上。
6. **摘要只放一份**：
   - 教练路径（`/send`、`/send-sync`）里，`get_conversation_summary_text`（`services/memory_service.py:236`）的结果去掉「该对话已有摘要：…」这一段，后面「其他对话的复习提示」保留；
   - 摘要只由 `prepare_context_window` 放进系统提示词，并且计入预算。
7. **摘要长度**：
   - 上面 4 处 `[:600]` 统一成一个常量 `DIGEST_MAX_CHARS = 3000`；
   - 生成摘要的提示词里如果写了字数要求，同步改；
   - 摘要按实际长度计入预算。

### 17.2 P1：系统提示词加入当前时间

- **时区**，按顺序取第一个有效的，都用 `normalize_coach_time_zone` 校验，非法值跳过：
  1. 浏览器时区。前端在请求头里带 `X-Mnemox-Time-Zone`，值为 `Intl.DateTimeFormat().resolvedOptions().timeZone`：
     - 加在 `frontend/src/services/apiClient.ts:134`，`X-Mnemox-Locale` 的旁边，所有请求都带；
     - `frontend/src/services/chatApi.ts:176` 发 `/api/chat/send` 的 `fetch` 没有经过 `apiFetch`，这里单独加。顺便补上它漏掉的 `X-Mnemox-Locale`。
  2. 用户已有的教练设置 `CoachPreference.time_zone`，只在这一行存在时才用（`services/behavior_evidence_service.py:33` 的 `resolve_analysis_time_zone`）；
  3. 都没有时用 UTC，并在提示词里注明。
- **新增一个函数**（放进已有的 `services/coach_time_service.py`），例如 `current_time_line(time_zone, locale)`：
  - 中文：`当前时间：2026-10-13 星期二 14:05（Asia/Shanghai）`；
  - 英文（locale 以 `en` 开头）：`Current time: 2026-10-13 Tuesday 14:05 (Asia/Shanghai)`；
  - 用的是 UTC 兜底时：`当前时间：2026-10-13 星期二 06:05（UTC；用户时区未知）`。
- **放在哪里**：
  - 教练的基础系统提示词里，在附加上下文之前。`/send` 和 `/send-sync` 都加，并计入 §17.1 的 `fixed`；
  - 后台的错题检测（§17.3）和对话摘要（`conversation_digest`）的提示词也各加一行，这样「下周五考试」这类相对日期能被换算成具体日期。后台没有请求头，按第 2、3 项取时区。
- 不做：把浏览器时区自动写回教练设置。这属于 L（时区），上线后再做。

### 17.3 P1：错题自动检测改为「待确认」（用户 10-13 决定）

**决定**：保留后台检测，但**不再直接写进错题本**。检测结果改成待确认的错题草案，用户点「确认」才收入。

**改法**（`routers/chat.py:102` `_detect_and_create_wrong_questions`）：
1. **只认用户自己的错误**：
   - 检测提示词要求每条结果都带 `evidence` 字段：**逐字摘自「用户消息」**的那句错误说法。
   - 提示词里写明：只有用户自己陈述的观点或给出的答案才算；以下都不算：
     - 用户只是在提问；
     - AI 自己的更正或补充；
     - AI 前面回答里的错误。
   - 服务端校验：`evidence` 和用户消息都去掉首尾空白、把连续空白合成一个之后，`evidence` 必须是用户消息的子串，并且至少 4 个字。不满足的那条直接丢掉。
2. **写成草案，不写错题**：
   - 删掉直接创建 `Question`、`WrongQuestion` 和复习排期的代码，第 158–215 行；
   - 改为调用 `services/coach_drafts.py:33` 的 `create_action_draft`，参数：`intent='add_wrong_question'`，`tool_call_id=f'auto_wrong:{序号}'`，`args` 取 `content`、`answer`、`explanation`；
   - `create_action_draft` 需要 `turn_id`：在 `chat.py:824` 的 `submit` 那里捕获 `str(body.turn_id)`，经 `_enrich_streamed_chat_turn` 传进来。草案挂在这一轮教练回复上；
   - 同一轮最多 2 条，和现在一样；
   - 用户点确认时，走已有的 `decide_action_draft` → `execute_agent_write_draft` → `create_wrong_question`。默认章节和复习排期都由 `create_wrong_question` 处理（`routers/wrong_questions.py`，已核对），效果和原来自动写入的一样。
   - `/send-sync` 没有调用错题检测，不用改。
3. **让用户看到**：
   - 草案挂在那一轮教练回复下面，重新打开对话就能看到。卡片用现有的 `ActionDraftCards`，确认、编辑、忽略的交互都不变。
   - 检测是在回复结束后才在后台跑的，当时页面上不会自动冒出卡片，所以同时发一条铃铛通知：
     ```python
     record_notification(db, user_id, kind='wrong_question',
         title='教练发现了可能的错题，等你确认',
         body='确认后才会收入错题本；说得不对就点「忽略」。',
         route=f'/conversations/{conversation_id}', action_label='去确认',
         dedupe_key=f'auto_wrong:{conversation_id}:{turn_id}')
     ```
     路径格式和 `frontend/src/services/conversationRoute.ts` 一致。
   - 铃铛的 `KIND_LABELS`（`features/notifications/NotificationBell.tsx:21`）加一项 `wrong_question: '待确认错题'`。
   - 英文条目都加进 `en-US.json`：
     - 「待确认错题」→ "Mistakes to review"；
     - 标题 → "The coach spotted a possible mistake";
     - 说明 → "It's added to your mistake book only after you confirm. Dismiss it if it's not right.";
     - 「去确认」→ "Review"。
   - 卡片上标出来源：`tool_call_id` 以 `auto_wrong:` 开头的草案，在卡片标题旁加一个小标签「对话后自动发现」/ "Found after the chat"，样式用现有的次要文字色 `--mx-text-3`。
4. **不做**：
   - 不清理旧数据；
   - 不改教练主动调用的 `add_wrong_question` 草案工具。

### 17.4 验收（三项全部做完后）

**自动化测试**：新增的测试要用严格的假上游服务器，按真实接口收发请求。不要只注入假的流，§15 就是因为只注入假流才漏掉了 3 个 P0。
1. 上下文设为 24000：
   - 先发 1 条短消息，再发 3 条约 5300 token 的长消息，然后再发 2 条短消息；
   - 第 4、5 轮都正常回复，**没有任何一轮**出现「上下文空间已用完」；
   - 第 5 轮发给模型的请求里带着摘要。
2. 每一轮实际发出的请求，按同一个估算函数算出的总量（系统提示词 + 附加上下文 + 工具定义 + 历史 + 当前消息）都 ≤ 有效上下文的 80%。
3. 让摘要请求返回 500：这一轮照常回复，`covers_until_message_id` 不变；下一轮摘要恢复正常后，游标前进。
4. 一轮里的工具结果很大，例如 `read_material` 返回 3 万字：工具结果被缩短，回答正常结束。
5. 发出的系统提示词里，「对话摘要」只出现一次，并且有一行「当前时间」。时区优先级按 §17.2：请求头 → 教练设置 → UTC；非法的时区名会被跳过。
6. 错题：
   - AI 回复里有更正的说法，但用户只是在提问：不产生草案；
   - 检测结果的 `evidence` 不在用户消息里：被丢弃；
   - 用户确实说错了一个概念：产生 1 条 `pending` 草案，`wrong_questions` 表**没有**新行，铃铛里多一条通知；
   - 确认后：错题本里出现这条，复习排期也有；
   - 忽略后：什么都不写。
7. 后端全量测试、前端测试、类型检查、lint、构建、`npm run i18n:audit` 全部通过。

**真实 Key**（用户提供 YunRelay Key，通过环境变量传入，不写进文件）：
1. 用 `output/s-verify-20261012/realkey_e2e.py` 按 §16 的复现步骤再跑一遍（上下文 24000）：第 4、5 轮正常回复，第 5 轮能答出第 1 轮的细节（来自摘要或 `read_conversation`）。
2. 问「今天几号？星期几？」，按浏览器时区答对。
3. 重复 §16 的联网提问「Python 最新稳定版」：错题本和草案里都**不应**出现「将 Python 3.15.0 称为…」这类条目。
