# AI UX Tool — Interview Prototype v0.2.1 Offline

> 新增：访谈后的 `Transcript → Highlights → Themes → Insights → Report`
> assurance prototype 见 [`research_analysis/README.md`](research_analysis/README.md)。它与当前访谈追问引擎解耦。

这是两人 Prototype 的第二个可运行切片：保留稳定的访谈引擎数据契约，
并在外层加入无供应商依赖的 API 和 Participant 浏览器页面。

```text
Participant Answer
→ Answer Interpretation / Knowledge Retrieval
→ Probe Decision
→ Question Guardrail
→ Follow-up / Next Guide Question / End
```

本版本暂不接 ASR、数据库或真实 LLM。它用确定性逻辑验证以下架构约束：

- `Generic` 与 `Knowledge-enhanced` 两种模式使用同一 Orchestrator；
- Knowledge 无命中或不可用时必须安全回退；
- 只有 `approved` Knowledge Cards 能进入追问；
- 知识增强追问必须记录 Card、假设、信息缺口和追问目的；
- 发给受访者的问题必须经过中性与泄密 Guardrail；
- 每个回答都形成独立 Interview Turn，不能只保存完整 Transcript。
- 页面和未来 ASR 都只向 API 提交 `final_transcript`；
- API 返回下一问、Session 状态和可追溯 Decision Trace；
- 受访者默认看不到内部信号、假设和 Knowledge Card。

## 目录

```text
src/ai_ux_core/
  application.py     # Session store 与应用服务
  models.py          # 核心对象与稳定接口
  retrieval.py       # v0 轻量 Knowledge Card 检索
  guardrail.py       # 中性、术语与泄密检查
  planner.py         # Generic / Mechanism-aware 追问决策
  orchestrator.py    # 访谈状态机
  web.py             # 标准库 HTTP API 与静态页面服务
knowledge/
  fridge_cards.json  # 冰箱场景示例 Knowledge Pack
static/
  index.html          # Participant 访谈页面
  app.js              # 浏览器端会话逻辑
  styles.css          # Prototype UI
tests/
  test_core.py       # Golden-path 与 fallback 测试
  test_web.py        # API 与浏览器入口端到端测试
demo.py              # 可直接运行的小型演示
```

## 运行

```bash
cd interview-core-v0
PYTHONPATH=src python3 -m unittest discover -s tests -v
PYTHONPATH=src python3 demo.py
PYTHONPATH=src python3 -m ai_ux_core.web
```

然后打开：

- Participant：`http://127.0.0.1:8000`
- Researcher 调试视图：`http://127.0.0.1:8000/?debug=1`

## Windows + VS Code 运行

1. 在 VS Code 中选择 `File → Open Folder`，只打开 `interview-core-v0`。
2. 不需要运行 `pip install`，也不需要访问 PyPI。
3. 在 VS Code 集成终端执行：

```powershell
$env:PYTHONPATH="src"
python -m ai_ux_core.web
```

4. 打开 `http://127.0.0.1:8000/?debug=1`。

也可以直接双击根目录的 `START_WINDOWS.bat`。如果已安装 Microsoft
Python Debugger 扩展，也可以按 `F5` 选择 `Run Interview Prototype`。
测试可运行：

```powershell
$env:PYTHONPATH="src"
python -m unittest discover -s tests -v
```

## API

| Method | Path | 用途 |
| --- | --- | --- |
| `GET` | `/api/health` | 服务状态 |
| `GET` | `/api/study` | 当前 Research Brief 与 Guide |
| `POST` | `/api/sessions` | 创建访谈 Session |
| `GET` | `/api/sessions/{id}` | 获取 Session、逐轮记录与当前问题 |
| `POST` | `/api/sessions/{id}/answers` | 提交一轮 `final_transcript` 并取得下一问 |

提交回答：

```json
{
  "final_transcript": "后面的菜经常冻住，但是门边饮料不够冷。"
}
```

## 当前边界

- Session 仅保存在进程内；重启服务后清空。
- API 使用 Python 标准库实现，避免 Prototype 被框架选型阻塞。
- 页面当前为文字输入；下一步将浏览器语音转录的 final transcript 接入同一 API。
- `?debug=1` 仅用于演示 Knowledge / Generic 路径和证据链，不属于 Participant 正式体验。

## 下一步接入

1. 做 Streaming ASR Spike，并把 final transcript 提交到现有 Answers API；
2. 加 Researcher Live View 与下一问 Override；
3. 将 `ProbePlanner.plan()` 的候选问题生成替换为结构化 LLM 调用；
4. 将 JSON Knowledge Pack 换成 Connector 返回的数据；
5. 将进程内 Session Store 替换为持久化存储。
