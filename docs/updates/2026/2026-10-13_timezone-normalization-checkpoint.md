# 2026-10-13 时间与时区统一：第 5.5 步实施及验收记录

> 当前状态：**T1–T7 代码与自动化验收已完成，浏览器人工/真实端到端验收仍未完成。**
> 此记录仅描述本次提交。正式验收口径见 `2026-10-13_foundation-audit-time-language-ops.md`。
> 未执行线上部署、生产库迁移或 GitHub 推送。

## 实施内容

- **T1（UTC 时钟）**：消除后端无时区 `datetime.now()`、`utcnow()`、`date.today()` 等时钟调用，统一 `utc_now_db()`；六小时去重桶、轮换编号改用与时区无关的 POSIX epoch。新增 AST 时钟守护测试。
- **T2（用户“今天”）**：Agent 简报/草案、教练今日任务、目标周计划、Demo、预测、目标上下文统一读取账户保存的 IANA 时区；后台每日模型额度仍使用 UTC 日，以注释说明。
- **T3（时区归属）**：Alembic 47 新增 `coach_preferences.time_zone_auto`；新旧记录默认自动跟随浏览器，手工设置关闭自动模式；登录及页面恢复会检测时区变化。切换成功时刷新依赖日期的查询。
- **T4（时间格式）**：新增 Pydantic `UtcDateTime` UTC 序列化类型，修复注册、资料、对话、项目、复习、会话、记忆、知识/图谱、提示词、学习画像等手写时间字段。North Star 统计保留当地墙钟含明确 `±hh:mm` 偏移。所有受测 JSON API 响应均被 `backend/tests/conftest.py` 响应钩子递归检查，无时区的 ISO 时间直接报错；纯日期保持 `YYYY-MM-DD`。前端使用 `parseServerTime()` 处理服务端时刻；ESLint 禁止绝大多数含变量的裸 `new Date(value)`。
- **T5/T6（前端日历）**：番茄钟按当地日期分组；复习纯日期不会在美洲倒退一天；计划前后一天与日期差使用日历计算，不再依赖 24 小时等长假设。
- **T7（PG UTC）**：应用连接和 Alembic asyncpg 会话使用 `server_settings.timezone=UTC`；隔离 PostgreSQL 容器默认 `Asia/Shanghai` 的首次迁移演练升级到版本 47，通过真实 `server_default=now()` 写入核验（与 UTC 偏差约 0.012 秒），已销毁测试容器。

## 自动化验收结果

| 验证 | 结果 |
| --- | --- |
| 后端全量 `pytest -q --disable-warnings`（包括全局 HTTP 格式钩子） | 1,224 passed，55 skipped，0 failed，205 subtests passed |
| `TZ=Asia/Shanghai` 后端时钟/复习/Agent/指标/偏好专项 | 16 passed，49 subtests passed |
| 新增 UTC API 契约与 Pydantic 序列化测试 | 通过 |
| 前端全量 Vitest | 460 passed，69 files |
| 前端 TypeScript、ESLint、i18n:audit、build | 全部通过；2,521 条翻译检查 |
| 上海 07:30、纽约跨日和 DST 边界测试 | 通过 |
| PostgreSQL 非 UTC 默认会话 + 47 版迁移 + 默认时间写入 | 通过 |
| `git diff --check` | 通过 |

## 尚未关闭的验收风险

1. **真实浏览器端到端验证**：本机 Playwright 包已存在，但 Chromium 二进制未安装；因此尚未执行真实 UI 的上海 07:30、纽约以及通知/对话/提示词页面巡检。单元测试不能代替实机验收。
2. **账户手动时区与浏览器时区不同时**：后端“今天”按保存的账户时区计算，部分前端本地日历组件仍用浏览器时区计算。需要单独进行产品口径校验并统一，不应在发布前忽略。
3. **HTTP 契约覆盖范围**：测试钩子对所有受测 HTTP JSON 响应生效，但未被全量用例调用的极少数接口仍需实际浏览器巡检或补充 API 用例。

本次保持在代码、测试和迁移演练范围内。后续语言 L1–L7 与运维部署项单独处理；生产部署与 GitHub 推送须另行授权。
