# Mnemox ChatGPT MCP 学习桥接：需求与技术方案

> 日期：2026-09-29
>
> 状态：**方向已确认，待 PoC 验证后实施**
>
> 目标入口：**ChatGPT 普通聊天模式 + Mnemox MCP / Plugin**
>
> 关联文档：[需求基线](../../requirements.md) · [路线图](../../roadmap.md) · [技术基线](../../technical.md) · [笔记、上下文与记忆边界](2026-08-13-note-context-memory-architecture.md) · [动态用户理解与连续辅导](2026-09-28-dynamic-user-understanding.md)

## 1. 决策摘要

Mnemox 增加一个面向 ChatGPT 等外部 AI 客户端的 MCP 学习桥接层，使用户可以继续使用 ChatGPT **普通聊天模式**完成学习对话，同时复用 Mnemox 的资料检索、长期记忆、学习状态、概念图谱和学习行为闭环。

本方向不把 ChatGPT 当成 Mnemox 的数据源或规范存储，而把它视为一个可替换的智能交互入口：

```text
ChatGPT 普通聊天
        │
        │ MCP
        ▼
Mnemox MCP Adapter
        │
        ├── RetrievalRouter / Context
        ├── Learner State
        ├── Conversation Ingest
        └── Memory Candidate Ingest
        │
        ▼
Mnemox Domain Services
        │
        ├── SQL canonical data
        ├── Chroma / retrieval projections
        ├── Knowledge / Concept Graph
        ├── Memory
        └── Learning Events
```

核心原则：

1. **只同步明确使用 Mnemox 的学习对话，不同步用户全部 ChatGPT 历史。**
2. **Mnemox 保持数据所有权。** ChatGPT 负责推理和生成，Mnemox 负责规范存储、检索、记忆、学习状态与可追溯证据。
3. **外部聊天复用原生 `ChatConversation / ChatMessage`。** 同步后必须能直接通过现有 Mnemox 会话页面正常打开和渲染，不建立另一套“外部聊天日志 UI”。
4. **允许重复上报，禁止重复落库。** 同步协议必须幂等；网络重试、模型重复调用、滚动窗口重叠都不得产生重复消息。
5. **允许短暂漏同步，并支持后续补洞。** 不要求 ChatGPT 每轮一定调用 MCP；后续 MCP 调用可以携带最近若干完整 turn，由服务端做序列对齐并补齐中间缺失 turn。
6. **读取与同步解耦。** `search_context` 按需调用；`sync_chat_state` 负责会话同步，不能把“是否检索”当成“是否保存”的唯一触发条件。
7. **记忆候选尽量在 ChatGPT 本轮推理中一并产生。** MCP 路径默认不为同一轮聊天再次调用 LLM 做记忆抽取，从而减少额外 API 开销。
8. **模型输出仍是候选，不是事实。** memory candidates、learning signals、mistake candidates 必须经过 Mnemox 现有校验、来源、staged/review/confirmed 等边界，不能直接变成已确认长期事实或掌握度。
9. **知识图谱继续以 Mnemox Web 为完整体验。** ChatGPT 内可后置增加轻量 MCP Apps 图谱预览，但不替代 Mnemox 的完整图谱、Claim、Evidence、审核和编辑能力。
10. **不以绕过平台限制为目标。** 当前 ChatGPT App/MCP 是否能在普通聊天中连续无确认写入，必须先通过真实 PoC；若平台权限或确认流程导致每轮都需要人工操作，则自动同步目标视为未通过。

## 2. 用户问题与产品目标

### 2.1 当前问题

Mnemox 原生聊天可以完整接入 RAG、记忆、学习状态和 Agent，但如果主要推理依赖外部模型 API，会产生持续模型费用。

与此同时，ChatGPT 普通聊天模式已经提供较充足的订阅内推理能力，但默认无法：

- 读取 Mnemox 的个人资料、笔记、记忆和学习状态；
- 把学习过程持续写回 Mnemox；
- 让 Mnemox 的长期记忆和学习模型继续从外部聊天中获得数据；
- 在 Mnemox 中以原生会话方式查看这些学习对话。

目标不是“把 Mnemox 变成 ChatGPT 的聊天备份工具”，而是：

> 让 ChatGPT 成为 Mnemox 的一个可选智能入口；用户在 ChatGPT 中学习，Mnemox 继续承担长期上下文、知识、记忆和学习状态的职责。

### 2.2 目标体验

理想体验：

```text
用户新建 ChatGPT 对话
        ↓
本轮选择 / 使用 Mnemox
        ↓
Mnemox 提供相关学习上下文
        ↓
ChatGPT 正常回答
        ↓
回答同时形成 memory / learning candidates
        ↓
同步最近对话窗口到 Mnemox
        ↓
后续即使偶尔 1～2 轮未调用 Mnemox
        ↓
下一次 MCP 调用自动补齐缺失 turn
        ↓
Mnemox 中始终只有一条对应 Conversation
        ↓
打开 /conversations/:id 即为正常聊天页面
```

用户不应该需要每轮手动点击“保存到 Mnemox”。

## 3. 明确范围

### 3.1 第一阶段必须支持

- ChatGPT 普通聊天模式连接 Mnemox MCP。
- 身份认证和用户隔离。
- 从 Mnemox 查询相关学习上下文。
- 获取当前学习状态的精简快照。
- 将外部 ChatGPT 会话映射为一个 Mnemox `ChatConversation`。
- 将 user / assistant turn 写入现有 `ChatMessage`。
- 最近 N 个 turn 的滚动同步、重叠识别、漏 turn 补齐。
- 重试和重复上报不重复写入。
- 对话列表和详情页能像原生聊天一样显示外部会话。
- 可标识来源为 ChatGPT / external MCP，但来源标识不能改变原生聊天读取协议。
- 同步 memory candidates，并进入现有 staged/review 记忆生命周期。
- 同步基础 learning signals，但不能仅凭模型自述直接提升 mastery。
- MCP 同步失败不阻断用户继续聊天，下一次调用可恢复。

### 3.2 后续可选

- ChatGPT 内的轻量知识图谱 Widget。
- 相关概念、Claim、Evidence 卡片。
- 学习路径预览。
- 复习建议、错题和任务卡片。
- MCP Apps fullscreen 图谱浏览。
- Claude、Codex 或其他 MCP 客户端复用同一桥接协议。

### 3.3 明确不做

- 不同步用户全部 ChatGPT 历史。
- 不扫描或监听没有调用 Mnemox 的普通对话。
- 不依赖浏览器脚本、网页抓取或未授权手段读取 ChatGPT 历史。
- 不把 ChatGPT 会话当作 Mnemox 的唯一事实来源。
- 不把 MCP 工具直接映射成 SQL CRUD。
- 不让外部模型绕过 user scope、审核、删除、失效和来源追踪。
- 不为了 ChatGPT 内展示而复制一套完整 Mnemox Web。
- 不假设一次选择 Mnemox 后平台会永久把 App 挂载到整个 ChatGPT Conversation。

## 4. 当前平台事实与限制

以下平台边界按 2026-09-29 官方文档记录，实施前仍需复核：

1. ChatGPT 可以连接远程 MCP / Plugin，并由 MCP Server 提供工具、认证和可选 UI。
2. ChatGPT 工具调用会提供 `_meta["openai/session"]`，它是匿名 conversation id，可用于关联同一 ChatGPT session 内的多次 MCP 调用。
3. `openai/session` 只在 MCP tool call 发生时可见，它不是被动聊天监听接口。
4. 普通 ChatGPT 中，App selection 当前作用于**使用它的那一条消息**，不是自动永久作用于整条 Conversation；后续需要新数据或动作时可能需要再次调用 / @mention。
5. 写入 / 修改动作的可用范围与确认行为受 ChatGPT 套餐、组织权限和工具上下文影响；平台可能要求用户确认。
6. MCP Apps 可以返回 iframe Widget，因此未来可以在 ChatGPT 内展示轻量图谱或学习状态卡片。

由此得出一个重要约束：

> V1 不能依赖“每轮一定调用 MCP”来保证完整性，必须通过“滚动窗口重放 + 服务端幂等合并”实现最终补齐。

## 5. 总体架构

```text
                         ChatGPT 普通聊天
                                │
                                │ Streamable HTTP MCP
                                ▼
┌────────────────────────────────────────────────────────────┐
│                    Mnemox MCP Adapter                      │
│                                                            │
│  Read tools                      Sync / write tools         │
│  ──────────                      ─────────────────          │
│  search_context                  sync_chat_state            │
│  get_learning_state             (later: explicit actions)  │
│  get_related_concepts(optional)                            │
│                                                            │
│  Auth / User Scope / Rate Limit / Audit / Schema Validate  │
└──────────────────────┬─────────────────────────────────────┘
                       │
                       │ 仅调用领域服务，不直接写任意 SQL
                       ▼
┌────────────────────────────────────────────────────────────┐
│                  Mnemox Domain Services                    │
│                                                            │
│ RetrievalRouter   Conversation Ingest   Memory Lifecycle    │
│ LearnerModel      Learning Events       Knowledge Services  │
└──────────────┬───────────────┬──────────────┬──────────────┘
               │               │              │
               ▼               ▼              ▼
          SQL canonical     Chroma        Graph projection
```

## 6. MCP 工具契约

第一版工具必须少而稳定，按用户目标设计，不做 REST API 的一对一镜像。

### 6.1 `search_context`

目的：让 ChatGPT 在回答前按需检索 Mnemox 上下文。

内部直接复用现有 `RetrievalRouter`，可检索：

- material
- note
- memory
- concept
- learner_state

建议输入：

```json
{
  "query": "RAG 评测最近学到哪里",
  "source_types": ["memory", "concept", "learner_state", "note"],
  "top_k": 8
}
```

返回必须保留稳定来源标识、标题、摘录、相关度和必要 metadata，不直接返回无法追溯的模型总结。

### 6.2 `get_learning_state`

目的：给 ChatGPT 一个低成本、结构化的当前学习快照，避免每轮都做宽检索。

建议返回：

```json
{
  "current_focus": "...",
  "recent_topics": [],
  "weak_concepts": [],
  "due_reviews": [],
  "active_goals": [],
  "recent_learning_signals": []
}
```

这是一份派生快照，不替代 SQL 中的规范事件与状态。

### 6.3 `sync_chat_state`

目的：将当前 ChatGPT 会话的最近完整 turn 滚动同步到 Mnemox，并一并提交记忆/学习候选。

关键规则：

- Tool handler 从 MCP request `_meta` 读取 `openai/session`，不让模型自己伪造 external session id。
- 每次调用携带“最近若干个完整 turn”，而不是只提交当前一句。
- 服务端做重叠匹配、去重和缺口补齐。
- 模型可以重复提交同一窗口，服务端必须返回成功而不是重复写。
- 当前轮 assistant text 作为待展示回复传入；工具说明要求模型在工具成功后复用同一回复文本。
- 如果未来平台能提供稳定 message / turn id，优先升级为官方 id 对齐；V1 不假设存在该字段。

建议输入：

```json
{
  "recent_turns": [
    {
      "user": "Recall 和 Precision 有什么区别？",
      "assistant": "Recall 看应该找出的内容找出了多少……"
    },
    {
      "user": "那 MRR 呢？",
      "assistant": "MRR 更关注第一个相关结果出现的位置……"
    }
  ],
  "memory_candidates": [
    {
      "category": "learning_progress",
      "key": "rag_metric_progress",
      "value": "用户已经能区分 Recall 与 Precision，正在学习 MRR。",
      "confidence": 0.84
    }
  ],
  "learning_signals": [
    {
      "concept": "MRR",
      "signal": "learning",
      "confidence": 0.8
    }
  ]
}
```

建议返回：

```json
{
  "conversation_id": 891,
  "received_turns": 2,
  "inserted_turns": 1,
  "duplicate_turns": 1,
  "gap_recovered": true,
  "sync_cursor": "opaque-server-cursor",
  "memory_candidates_staged": 1
}
```

`sync_cursor` 是可选优化；即使调用方丢失 cursor，也必须能依靠滚动窗口做降级对齐。

## 7. 会话映射

### 7.1 外部 Session → 原生 Conversation

新增轻量映射表，外部会话内容本身仍存现有 `chat_conversations / chat_messages`。

建议：

```text
external_chat_sessions
────────────────────────────────
id
user_id
provider                 # chatgpt
external_subject         # 可选，仅关联/审计，不作为授权依据
external_session_id
conversation_id
status
created_at
last_synced_at
```

唯一约束：

```text
UNIQUE(user_id, provider, external_session_id)
```

认证仍由 Mnemox token / OAuth 身份完成；`openai/subject`、`openai/session` 只用于关联，不得作为授权凭据。

### 7.2 原生页面复用

外部会话创建后：

```text
ChatGPT session abc
      ↓
external_chat_sessions
      ↓
ChatConversation #891
      ↓
ChatMessage(user)
ChatMessage(assistant)
      ↓
现有 /conversations/891
```

前端只增加可选来源标识，例如“ChatGPT”，聊天正文、Markdown 渲染、分页和历史加载继续复用现有逻辑。

## 8. 幂等、去重与补洞协议

这是整个方案的核心工程约束。

### 8.1 目标

必须同时满足：

- 同一个 sync 请求重复调用 2 次，不增加重复消息。
- 上一次请求服务端已成功但客户端超时，重试不重复。
- 每次都提交最近 4～8 个 turn，重叠内容不重复。
- 中间漏掉 1～2 个 MCP 调用，后续窗口能够补齐。
- 用户真实重复问同一句话时，不能因为内容相同而被误判为旧消息。

### 8.2 为什么不能只用消息文本 Hash

仅做：

```text
hash("Recall 是什么？")
```

会把用户后面真实重复提出的同一句问题误判为重复，因此内容 fingerprint 只能作为对齐信号，不能单独作为全局唯一身份。

### 8.3 V1：滚动窗口 + 序列对齐

每次 `sync_chat_state` 提交最近 N 个完整 user/assistant turn。

服务端为每个 turn 计算规范化 fingerprint：

```text
turn_fingerprint =
  H(normalize(user_text) + separator + normalize(assistant_text))
```

但去重不是“数据库里出现过这个 fingerprint 就跳过”，而是：

1. 读取该 external session 最近一段已保存 turn。
2. 对“已保存序列后缀”和“本次上报序列前缀”求最大可靠重叠。
3. 重叠部分视为已同步。
4. 重叠之后的 turn 才追加。
5. 如果完全找不到可靠 overlap，但服务器知道此前已有会话，则标记 `alignment_ambiguous`，不要静默把整窗再次追加。
6. 对重复文本 turn，利用其前后序列位置区分；例如已有 `[A]`、收到 `[A,A]` 时，重叠第一个 A，只追加第二个 A。

示例：

```text
服务端已有：
A B C

本次收到：
    B C D E

最大重叠：
    B C

最终：
A B C D E
```

### 8.4 服务端分配内部 turn id

对新追加的每个外部 turn，由 Mnemox 生成内部 `turn_id`，然后复用现有约束：

```text
UNIQUE(conversation_id, turn_id, role)
```

因此同一内部 turn 的 user/assistant 写入具备数据库级幂等保护。

建议增加同步账本：

```text
external_chat_turns
────────────────────────────────
id
external_session_row_id
conversation_id
sequence_no
internal_turn_id
turn_fingerprint
created_at
```

约束：

```text
UNIQUE(external_session_row_id, sequence_no)
UNIQUE(conversation_id, internal_turn_id)
```

`sequence_no` 由服务端在对齐后分配，不信任模型自行提供的绝对序号。

### 8.5 可选 Cursor

服务端每次返回 opaque `sync_cursor`，调用方后续可以带回以快速确认起点。

Cursor 是优化，不是正确性的唯一来源：

- cursor 正确：快速增量追加；
- cursor 缺失：滚动窗口对齐；
- cursor 过期/冲突：回退序列对齐；
- 无法可靠对齐：返回显式冲突，不重复写入。

### 8.6 最终原则

> **ChatGPT 宁可重复提交；Mnemox 必须保证只保存一次。**

## 9. 记忆与学习信号

### 9.1 为什么在 ChatGPT 本轮直接形成候选

现有 Mnemox 聊天在完成回复后，会再次调用模型提取长期记忆。外部 ChatGPT 场景中，同一模型已经完整理解本轮问题和回答，再额外调用一次 API 重新阅读同一内容属于重复推理成本。

MCP 路径改为：

```text
ChatGPT 一次推理
      │
      ├── assistant reply
      ├── memory candidates
      ├── learning signals
      └── optional mistake candidates
              │
              ▼
       sync_chat_state
              │
              ▼
       Mnemox 校验与入库
```

### 9.2 硬边界

- memory candidate 默认进入现有 staged/review 生命周期。
- 不能因为 ChatGPT 说“用户掌握了 X”就直接更新 mastery。
- 用户自述、模型观察、客观答题结果必须区分证据类型。
- 候选必须能回链到 external session、conversation、turn 和原始文本。
- 被用户忽略、纠正、删除或锁定的记忆不能被下一次同步静默恢复。
- 普通知识内容不能错误写入“关于用户的长期记忆”。

### 9.3 MCP 路径的模型调用策略

默认：

- Conversation summary：继续使用现有确定性/启发式逻辑。
- Memory extraction：优先使用 `memory_candidates`，不再调用第二次 LLM。
- Learning signal：按来源类型进入事件/候选链，不直接改 mastery。
- Reflection / mistake detection：第一版不要求全部迁到 ChatGPT；只有经过清晰契约后才逐项替代现有二次模型调用。

如果候选为空，第一版可以选择：

1. 不生成新长期记忆；或
2. 只运行现有无模型 heuristic fallback。

不因为“候选为空”自动重新调用付费 LLM。

## 10. 知识图谱与 ChatGPT UI

### 10.1 Mnemox Web 仍是完整图谱入口

现有：

- Concept Graph
- Claim
- Evidence
- Association
- Learning Path
- Review / Edit

继续在 Mnemox Web 中正常展示和操作。

MCP 只提供额外入口，不改变图谱的规范来源和投影边界。

### 10.2 ChatGPT 内的轻量图谱

后续可增加：

```text
get_related_concepts
render_graph_preview
```

利用 MCP Apps UI 在 ChatGPT 中展示一个小规模、当前任务相关的互动图谱。

建议范围：

- 只展示当前问题相关的少量节点和关系；
- 点击可查看概念摘要、Claim 或来源；
- 提供“在 Mnemox 中打开完整图谱”；
- 不把完整管理后台、审核页和大规模图谱嵌入 ChatGPT。

第一版同步 PoC 不依赖该 UI。

## 11. 认证与安全

### 11.1 身份

当前 Mnemox 已支持 Bearer JWT / HttpOnly Cookie。MCP 接入需要独立的外部客户端认证适配层。

原则：

- 生产方案优先采用 MCP / ChatGPT 支持的标准 OAuth 流程和最小权限 scope。
- PoC 可以使用受限测试身份，但不得把长期主账号密码、数据库凭据或通用管理员 token 写入配置。
- `openai/subject` 和 `openai/session` 不作为认证凭据。

### 11.2 权限

至少拆分：

```text
context.read
learning.read
conversation.write
memory.candidate.write
graph.read (optional)
```

Tool 层和领域服务层都必须校验当前用户，不能只靠 Prompt。

### 11.3 输入安全

- 限制单次最近 turn 数量、单条消息长度和总 payload。
- 检索内容继续按 untrusted context 处理。
- Tool description 不能授权模型绕过 Mnemox 的审核、删除或用户隔离。
- 外部同步不得写任意 SQL、文件路径或系统设置。
- 日志不得记录 token、密码或完整敏感凭据。

## 12. 失败与降级

### 12.1 检索失败

```text
search_context 失败
    ↓
ChatGPT 可以继续回答
    ↓
明确本轮没有获得新的 Mnemox 上下文
```

不能伪装成“已经读取 Mnemox”。

### 12.2 同步失败

```text
sync_chat_state 失败
    ↓
不阻断聊天主流程
    ↓
下一次 MCP 调用继续提交最近窗口
    ↓
服务端补齐
```

### 12.3 平台每轮要求确认

如果真实 ChatGPT 普通聊天环境下，低风险会话写入仍持续要求人工逐轮确认，则：

- PoC 判定“自动同步体验未达标”；
- 不通过 UI 伪装或其他方式绕过确认；
- 保留 read-only MCP 能力；
- 再评估用户可接受的低频批量同步或平台后续能力。

## 13. PoC 验证门禁

正式修改主聊天链路前，先做一个最小 MCP PoC。

只实现：

```text
search_context
sync_chat_state
```

用 ChatGPT **普通聊天模式**连续真实测试不少于一个完整学习会话，重点记录以下事实：

| 验证项 | 通过条件 |
| --- | --- |
| MCP 连接 | 普通聊天模式能稳定连接并调用 |
| Session 稳定性 | 同一 ChatGPT 会话的多次 tool call 可通过 `openai/session` 关联 |
| 写入可用性 | 当前账号/套餐实际允许目标写动作 |
| 确认体验 | 不出现“每一轮都必须手工批准”导致无法自动同步 |
| 滚动窗口 | 后续调用能携带最近多轮上下文 |
| 补洞 | 人为漏掉 1～2 次调用后，下一次可补齐 |
| 去重 | 同一窗口连续提交多次，最终数据库没有重复 turn |
| 原生渲染 | 同步后的 Conversation 可直接在现有聊天页正常打开 |
| 失败恢复 | 模拟超时/重试后数据仍然只保存一次 |
| 成本 | 同步本身不触发额外 LLM；memory candidate 路径默认无二次模型调用 |

任何涉及平台能力的假设都必须以这次真实 PoC 为准，而不是只根据文档或模型推断。

## 14. 实施阶段

### MCP-0：平台 PoC

- 最小远程 MCP。
- ChatGPT 普通聊天接入。
- `openai/session` 验证。
- 写权限与确认行为验证。
- 最近 turn 窗口、重试、漏调用实验。

**退出条件**：确认普通聊天模式下该体验具备现实可用性。

### MCP-1：只读上下文

- `search_context`
- `get_learning_state`
- 用户认证和 scope
- RetrievalRouter 复用
- 可观察的降级状态

**退出条件**：ChatGPT 能稳定读取当前用户的学习上下文，且不跨用户。

### MCP-2：会话桥接

- `external_chat_sessions`
- `external_chat_turns`
- `sync_chat_state`
- 窗口对齐、补洞、幂等
- 原生 `ChatConversation / ChatMessage`
- 前端来源标记

**退出条件**：重复提交、断点重试、漏 1～2 轮、页面加载全部通过。

### MCP-3：结构化记忆交接

- memory candidates
- learning signals
- evidence / source
- staged lifecycle
- MCP 路径默认关闭二次记忆 LLM
- 现有锁定、忽略、纠正、删除语义复用

**退出条件**：候选不会绕过审核，且真实测试证明没有明显记忆污染或重复抽取。

### MCP-4：可选 UI

- 相关概念卡片
- 轻量知识图谱 Widget
- “在 Mnemox 中打开”深链接

**退出条件**：UI 对学习任务有明确价值；无 UI 时所有核心工具仍可正常工作。

## 15. 测试与验收

### 15.1 确定性回归

至少覆盖：

1. 新 external session 创建一条 Conversation。
2. 同一 session 后续调用复用该 Conversation。
3. 同一窗口提交两次，不新增重复消息。
4. 服务端成功但客户端模拟超时后重试，不重复。
5. 已有 `A B C`、收到 `B C D E`，最终为 `A B C D E`。
6. 已有 `A`、收到 `A A`，第二个真实重复 A 能被追加。
7. 无可靠 overlap 时返回冲突，不整窗重复追加。
8. 多用户相同 external session 字符串不能串数据。
9. memory candidate 重放不重复生成同一未审核声明。
10. 用户已忽略/锁定/纠正记忆后，不被同步静默覆盖。
11. 同步后的 Conversation 通过现有 API 和前端正常加载。
12. 删除 external Conversation 时，映射与候选来源遵循现有删除语义。

### 15.2 真实 ChatGPT 验收

必须人工记录：

- 10～20+ 轮学习对话中 MCP 实际被调用的频率；
- 多少轮自然未调用；
- 后续是否能补齐；
- 是否出现重复 turn；
- 写工具确认频率；
- assistant text 与 Mnemox 存储内容的一致性；
- memory candidates 的有效率、过度记忆率和漏记率；
- 使用体验是否真的比 Mnemox 原生 API 聊天更省操作。

## 16. 可观测性

至少记录：

- provider / external session mapping 创建次数；
- 每次 sync 的 received / inserted / duplicate / recovered 数量；
- alignment ambiguity 次数；
- sync latency；
- payload size；
- auth / permission failure；
- memory candidates received / staged / rejected；
- MCP 路径额外模型调用次数，目标默认应为 0；
- 外部会话总量、活跃量和最近同步时间。

日志使用内部 ID 或脱敏 ID，不记录凭据。

## 17. 与现有代码的复用关系

当前代码已有可直接复用基础：

| 现有能力 | MCP 方案复用 |
| --- | --- |
| `RetrievalRouter` | `search_context` |
| `ChatConversation / ChatMessage` | 外部聊天原生存储 |
| `ChatMessage.turn_id` + 唯一约束 | 内部 turn 幂等保护 |
| `/conversations/:id` | 原生会话展示 |
| `upsert_conversation_summary` | 外部聊天确定性摘要 |
| Memory Declaration / staged review | memory candidates |
| LearnerModel / learning events | learning signals 的受控落点 |
| Concept / Claim / Graph | ChatGPT 查询和后续 Widget 数据源 |
| Bearer / user scope | MCP Auth Adapter 的现有认证基础 |

需要重构的一点：

> 不应让 MCP 直接调用当前 chat router 中的私有后处理函数。应把“保存完整 turn + 摘要 + 候选写入 + learning event”抽成可被 Mnemox 原生聊天和 MCP 共同调用的领域服务。

## 18. 成本原则

目标成本结构：

```text
ChatGPT subscription inference
        ↓
Mnemox MCP
        ↓
SQL / Retrieval / Graph
        ↓
必要时 embedding / projection
```

MCP 同步链路本身不得新增聊天 LLM 调用。

优先减少：

- 对同一 turn 的二次 memory extraction LLM；
- 可由 ChatGPT 当前推理顺带产生的结构化候选；
- 无必要的 reflection / classification 重复推理。

但 embedding、Knowledge Extraction 或其他用户主动启用的模型能力仍按各自预算管理，不因为接入 MCP 就假装为零成本。

## 19. 最终产品边界

Mnemox 不与 ChatGPT 争夺“谁是最好用的聊天框”。

Mnemox 的长期价值是：

```text
Knowledge
+ Memory
+ Learner State
+ Learning Evidence
+ Retrieval
+ Graph
+ Review / Scheduling
+ Agent / Coach Logic
```

ChatGPT、Mnemox 原生 AI、Claude、Codex 等只是可以替换的智能入口。

本功能成功后的产品关系应是：

```text
                 ChatGPT
                    │
          ┌─────────┴─────────┐
          │                   │
     Read Context        Sync Learning
          │                   │
          └─────────┬─────────┘
                    ▼
                  Mnemox
                    │
       ┌────────────┼────────────┐
       ▼            ▼            ▼
    Memory       Knowledge     Learning
```

因此，本决策不是“给 Mnemox 加一个导入 ChatGPT 聊天记录的功能”，而是：

> **把 Mnemox 建成模型无关的 Personal Learning Context / Memory Runtime，并允许 ChatGPT 普通聊天成为其中一个低摩擦入口。**

## 20. 官方能力参考

实施时优先复核官方文档：

- ChatGPT Developer mode / MCP Apps：<https://help.openai.com/en/articles/12584461-developer-mode-and-mcp-apps-in-chatgpt>
- OpenAI Plugin / MCP Reference：<https://developers.openai.com/plugins/reference>
- Build an MCP Server：<https://developers.openai.com/plugins/build/mcp-server>
- Authentication：<https://developers.openai.com/plugins/build/auth>
- Add UI to MCP Server：<https://developers.openai.com/plugins/build/chatgpt-ui>
- Plugin Architecture：<https://developers.openai.com/plugins/concepts/plugins>

平台行为可能变化；涉及“普通聊天是否持续调用 App、写入确认频率、套餐权限”的结论必须以实现时的实际账户 PoC 为最终依据。
