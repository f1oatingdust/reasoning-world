# 推理世界 / AI Reasoning World

**给 AI 做推理练习的动态世界。**

项目提供自然语言叙事、长程历史、主动调查、动态证据与独立评分。AI 可以在未知世界中接收观测、提出问题、验证假设，并在证据不足时保留未知。它不是 AI 模型，也不替代 AI 的推理过程。

## 启动 HTML 界面

需要 Python 3.9+，无需安装第三方库。

```sh
python3 server.py
```

浏览器访问 http://127.0.0.1:8765 。选择世界、发出请求、查看反馈、提交结论并导出轨迹。默认仅绑定本机。单独打开 HTML 不会启动评测后端。

## AI 接入

HTTP API v2（与旧版 HTTP 文本命令不兼容）：

1. `POST /api/start`，请求 `{"mode":"长程"}`，返回 `session` 和 `result`（公开状态、问题、合法操作定义及 revision）。
2. `POST /api/act`，请求 `{"session":"返回的会话标识","action":{"id":"inspect:入库记录","params":{},"revision":0}}`。返回 `result.feedback` 与 `result.state`。根据最新状态选择 `enabled=true` 的操作，参数严格按 fields 声明。拒绝过期 revision、非法参数和不可用操作；拒绝时不消耗预算。
3. `POST /api/close`，请求 `{"session":"会话标识"}`。

CLI 使用同一结构化协议：`python3 protocol.py 长程`，首行返回公开状态，其后逐行发送 action 对象。旧 `run_eval.py` 仍保留有限句式/旧二进制协议，供历史客户端使用。

界面无需自由语言命令：调查按钮、日期和历史批量输入、答案类型、数值、证据复选框及二进制实验均由后端声明。历史检索仅筛选已读数据。长程三题分别一次性提交，以提交时刻的观测评分，全部完成后结束；阶段评分即时返回，因此不作为严格防反馈泄漏的盲测。自主笔记只在浏览器内保存，导出时附入轨迹。

## 内容

- 长程、运输、账目、故障：自然语言动态推理练习。
- 二进制：未知结构专项。
- corpus：023–032 历史教学语料，32,646 条。
- historical_exam / historical_answers：历史独立考试及评测方答案，勿将答案目录提供给受测 AI。
- legacy：既有动态世界及专项程序。
- docs/EVAL-003.md：原版本技术说明。

## 验证

```sh
python3 test_longworld.py
python3 test_narrative.py
(cd legacy && python3 test_world.py)
python3 test_http.py
# 可选：安装 Playwright 和 Chromium 后运行
python3 test_browser.py
```

## 边界

旧 CLI 自然语言接口仍为有限句式，新 HTTP 和 HTML 使用结构化操作；10,800 条历史多数为背景干扰，不代表万步证明。网页通过本机服务调用独立进程，不是操作系统级安全沙箱。正式盲测须将源码和答案置于受测 AI 无法访问的独立权限域。未接入忘形 C 内核。未指定开源许可证，发布前需由所有者决定授权方式。

## UI-005：会话恢复与只读回放

刷新页面后自动恢复仍在运行的世界，服务端 `/api/resume` 接受 `{"session":"…"}`，返回 `result`（当前公开状态）和 `trace`（已取得观测与操作轨迹）。不消耗预算、不推进时间。会话关闭后不能恢复；服务器重启也会丢失内存中的世界与轨迹。请先导出 JSONL。浏览器 localStorage 保留笔记、会话令牌与合法表单草稿；不发送笔记给评测器。请勿在共享浏览器上保存敏感笔记。回放只读取历史快照，不执行世界操作；退出回放恢复实时视图。草稿不按历史时点回放。

测试：`python test_http.py`、`python test_resume.py`；可选 `python test_browser.py`（需要 Playwright 与 Chromium）。当前环境 Chromium 本机 HTTP 访问被管理员策略禁止，浏览器交互测试尚未完成。服务端轨迹保存在内存中，尚无持久化、容量治理或多客户端实时同步；严格盲测权限隔离仍待实施。

## UI-006：自主行动世界

默认界面新增「自主行动 · 样本回收」，此前五类世界、语料与接口保留。任务不是观看剧情：移动、搜索服务台、请求管理员解锁、开箱、检查、取出、放回、等待及交付都按当前状态生成。动作消耗预算并推进时段；第四时段未打开的绿箱会移至库房，提前开箱则阻止搬运。目标样本随机放在两箱之一，错误交付不会完成任务。未开启箱子内容不公开。`python protocol.py 行动` 可通过原结构化协议执行同样操作。

测试：`python test_active.py`、`python test_active_http.py`、`python test_http.py`、`python test_resume.py`。可选浏览器测试 `python test_browser006.py`（原生网络）与 `python test_browser_bridge.py`（测试桥接，真实后端，需 Playwright/Chromium）。桥接只用于测试 HTML 操作与真实后端联动，不测试浏览器原生网络与本地存储；正式程序无需它。当前环境原生导航被阻止。新动作模型仅覆盖一个样本回收场景，不宣称通用开放世界或自由自然语言理解。


## UI-006-AUDIT：动作与世界反馈一致性审计

已修复动作状态和反馈不一致、条件答案字段、未知评分及移动端可操作性问题。样本回收世界通过有限状态穷举；六类世界现有67种命名动作及等待参数实例均通过实际HTML控件调用真实HTTP后端的测试桥接。详见《审计报告.md》及 `validation_ui006_audit.json`，而非仅依据旧版本测试记录。

启动方式保持不变：`python3 server.py`，访问 http://127.0.0.1:8765 。协议中数字字段带 `when` 条件时，在条件不成立时可省略字段；旧客户端传合法数字占位也继续兼容。等待动作公开 `cost_rule`，正确的未知答案 `引用充分` 为 null（不适用）。

复现完整审计：`python3 test_action_audit.py`、`python3 test_protocol_audit.py`；浏览器可运行 `python3 test_browser_audit.py --group all`。本次原生网络被管理员策略阻塞，实际DOM+真实HTTP联动采用 `--bridge` 测试，不等同于生产验收。测试源码、审计轨迹和参考答案不应暴露给盲测中的AI。

## 仓库说明

本仓库只包含源码、语料与文档，**不含任何运行/测试产物**（`*.log`、`audit_*`、`validation*.json`、`__pycache__`、截图），这些都可以由 `test_*.py` 重新生成。

`historical_answers/`（评测方参考答案）**未随本仓库发布**——按上文盲测要求，答案目录不应与源码同处一个可被受测 AI 访问的域。需要时请自行放入本地。

## 许可

[MIT](LICENSE)
