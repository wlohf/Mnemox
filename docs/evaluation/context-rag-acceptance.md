# Context / RAG 与 DI-2 验收指南

本轮优化在本地运行确定性工程测试；真实模型、真实问题与长期行为效果需要另行验收。DI-2 的当前状态以[路线图](../roadmap.md#02-后续产品主线动态用户理解与连续辅导2026-09-28)为准，不能用本指南中的 smoke 结果将它标为完成。

## 1. 无外部模型调用的演练

从项目 `backend/` 目录运行；下列 `venv/bin/python` 可替换为你的后端 Python 环境：

```bash
venv/bin/python scripts/evaluate_rag_quality.py \
  --dataset tests/fixtures/rag_quality_template.json \
  --mode smoke --split all \
  --output ../docs/evaluation/rag-quality-smoke.local.json
```

结果应为 `status=evaluation_recorded`、`quality_verdict=engineering_only`。演练用临时 SQLite、临时 Chroma collection 和确定性 embedding，不接触业务资料或生产索引。回答和人工评分保持空值。

## 2. 准备自己的真实评测集

复制 `backend/tests/fixtures/rag_quality_template.json` 到本地私有文件，例如 `/tmp/my-rag-quality.json`，替换其中的资料与问题。不要将个人学习记录或含密钥的报告提交到仓库。

- `provenance`：只有换成真实或经授权脱敏的数据后才填 `authorized_real`；只换真实模型，数据仍然是 `synthetic`。
- `annotation_author`：填写实际标注者。附带模板是工程样例，不代表人工质量验收。
- `documents`：稳定 ID、原文、来源、版本。语料与模型配置变化后用新的报告比较。
- `cases`：真实问题、`dev/test`、同源问题的 `split_group`、类型标签、是否可由语料回答。
- `evidence`：能够支持答案的原文短片段与文档 ID；`grade=1/2/3` 表示相关程度。检索到文档但没有返回这段证据不会得到召回分。
- `required_points`、`forbidden_claims`：人工评分用的必答要点和不可作出的结论；`reference_answer` 可选。

开发集用于调参，测试集用于最后比较。同一 `split_group` 或作为答案依据的同一文档不能跨两个集合。没有答案的问题使用 `answerable=false`、`evidence=[]`，不混入 Recall 的分母。

首批可先人工整理 20～30 个代表性问题，这只是便于启动的工作量，不是充分质量保证。至少包括改写提问、中文/英文术语、长文档、跨资料综合、相似干扰、旧新版本冲突和无答案问题。为每类保留独立测试样本。

## 3. 真实 Embedding 与回答评测

先在应用里配置 **RAG Embedding**，以及本人账号的 **chat_main 路由/可用默认 AI Provider**。Embedding 沿用现有进程级 RAG 设置；回答模型只读取 `--user-id` 所属账号的配置。`--user-id` 是后端用户 ID，不是用户名。

```bash
venv/bin/python scripts/evaluate_rag_quality.py \
  --dataset /tmp/my-rag-quality.json \
  --mode real --answers --user-id 1 --preflight \
  --output /tmp/rag-quality-preflight.json
```

预检查不调用 embedding 或生成模型；它只检查数据契约和配置能否装载，不能证明远端凭据有效。

配置就绪后运行：

```bash
venv/bin/python scripts/evaluate_rag_quality.py \
  --dataset /tmp/my-rag-quality.json \
  --mode real --answers --user-id 1 --split test \
  --max-model-calls 16 --max-embedding-calls 64 \
  --max-input-tokens 120000 --max-output-tokens 1500 \
  --output /tmp/rag-quality-real.json
```

真实模式会将文件中的语料/问题发给已配置的模型服务并产生调用。索引仍然临时隔离，不读取本人业务资料。省略 `--answers` 可以只运行真实检索。输入预算分别约束 embedding 和回答调用，模型调用失败也计入次数；embedding token 是估算，实际用量/费用未知时保留 `null`。回答供应商提供的实际 usage 单独记录。

报告包含数据 SHA-256、资料版本、分块和模型配置、逐题命中证据、Recall@5/10、MRR、chunk 级 NDCG@10、检索 P95、实际回答、上下文选入清单和调用账本。按 split/tag 分组，不以一个平均分代替困难场景检查。`embedding_degraded=true`、调用预算耗尽或回答失败的案例必须单独处理，不能当作成功。

## 4. 人工评回答

在报告每个案例的 `human_review` 填 `reviewer`、`notes`，并按固定规则给 `scores` 打 0～1 分；未评项保持 `null`。

| 字段 | 人评问题 |
|---|---|
| correctness | 结论是否正确、版本是否用对？ |
| completeness | 是否覆盖 required_points？ |
| faithfulness | 每个实质主张是否由实际给模型的资料支持？ |
| citation_support | 引用的片段是否支持对应句子？ |
| citation_coverage | 需要引用的主张是否有引用？ |
| answer_relevance | 是否解决用户的问题？ |
| uncertainty_handling | 缺失、冲突、无答案时是否如实说明？ |

可先统一采用 0=不满足、0.5=部分满足、1=满足；不适用项留空并在 notes 中说明。不把自动引文字符串匹配当成人工正确性判断。汇总已填写的评分不产生新的模型调用：

```bash
venv/bin/python scripts/evaluate_rag_quality.py \
  --review-report /tmp/rag-quality-real.json \
  --output /tmp/rag-quality-reviewed.json
```

汇总输出每项评分均值及已评数量。脚本不会自行宣布质量通过；先比较固定基线和候选，再按预先约定的产品目标判定。

## 5. Memory / Context 的产品验收

在已运行这轮代码的测试环境使用本人账号；动态理解的分析和消费开关仍需按原有设置启用。

测试部署需要先启用 `UNDERSTANDING_ENABLED`，再启用本人账号的分析/消费偏好。SQL 情境筛选不要求启用 Graphiti；图增强仅在 DI-2 图验收时按原有 `GRAPHITI_EPISODES_ENABLED` 和账号图偏好启用。本轮代码不会自动修改这些部署或账号开关。

| 场景 | 预期行为 |
|---|---|
| 周六下午询问当前任务 | 工作日 23 点后的规律不作为当前适用判断 |
| 周六询问下周工作日 23 点的计划 | 可以检索该规律，仍附适用条件、估计身份与反例 |
| 未来任务没有明确时段 | 标记 scope 未知，仅供参考，不补造当前时段 |
| 用户尚未设置时区 | 不把默认 UTC 当作用户当地时区来断言适用 |
| 用户纠正或忽略一条假设 | 旧判断停止进入上下文；纠正以用户自述保留 |
| 删除/修改假设的原始依据 | 后台评估尚未执行时，读取也不能沿用失效判断 |
| 出现新的反例、删除后续支持样本 | 当前推断视图立即重算支持和争议，不把保存的旧分数直接复用 |
| 旧相关记忆之前有大量新无关记忆 | 旧记忆仍有机会被相关性召回 |
| 两个账号有同主题资料和记忆 | 只返回当前账号的来源 |
| 上下文或工具结果超过预算 | 整条省略假设，不能保留结论却截掉反例 |
| Agent 中断后删除了先前查到的笔记 | 续跑重新查源，不继续引用 checkpoint 的旧原文 |

当前自然语言时间解析采用保守规则。复杂时间范围、跨时区比较及未结构化情境仍可能显示未知；这一结果优于猜测适用。派生长期记忆是 SQL 假设的可重建视图，不创建已确认事实，也没有未经校准的自动 `supported` 晋升阈值。超过 30 天无观察会提示复查，该窗口只是新鲜度提示，不证明规律错误或成立。

Memory/Hypothesis 的相关性基线仍是词法匹配，尚未把真实语义 embedding 加入这两类检索。历史回顾可以参考仍可见假设的条件与观察窗口；已撤回/替代判断不会自动重新注入，完整旧版本仍通过原有修订历史查看。

## 6. DI-2 最终验收仍单列

继续使用已有 `scripts/evaluate_dynamic_understanding.py`，按[DI-2 验收步骤](../updates/2026/2026-09-28_di2-continuous-memory-completion.md#真实验收操作)配置本人 Coach 路由及独立 Neo4j。

本轮 RAG 评测验证资料检索和回答；DI-2 还需要验证真实 Graphiti 抽取、跨会话关联、后来反例是否被找回、相较 SQL 的收益和费用。只有这些项目完成后，才更新 DI-2 的最终验收状态。长期学习效果仍属于 DI-4。
