# Research Analysis Assurance Prototype

这个目录验证的是访谈完成后的研究分析，而不是访谈提问能力。

## 设计原则

研究员看到的工作流保持为真实产品团队熟悉的四步：

```text
Transcript → Highlights → Themes → Insights → Report
```

后台使用更严格的 analysis primitives 和 quality gates，但不要求研究员执行一套完整的学术编码流程：

| 真实工作对象 | 后台 primitive | 后台保证 | 人工动作 |
| --- | --- | --- | --- |
| Highlight | passage codification | 原文 anchor 可唯一定位；保留 participant / turn mapping | 接受、编辑、删除 |
| Theme | bucket + lightweight codebook | 有 definition、inclusion、exclusion；减少重复但允许多重归属 | merge、split、rename、freeze |
| Insight | evidence-grounded synthesis | observation、interpretation、implication 分开；列出正反证据 | 接受或处理异常 |
| Report | approved-insight composition | `X of Y` 由程序计算；只消费通过审核的 insight | 调整叙事和优先级 |

这里没有把 GABRIEL 的“mutually exclusive buckets”原样照搬。真实 UXR 中，同一个 highlight 可能合理地支持多个主题；本方案要求主题边界清晰并解释重叠，而不是强制互斥。

## 五个 prompts

1. `01_highlight_extraction.md`：从单次访谈中提取可验证 highlights。
2. `02_theme_clustering.md`：跨访谈聚类，并生成隐藏在后台的 lightweight codebook 字段。
3. `03_insight_generation.md`：从已验证主题生成 observation / interpretation / implication。
4. `04_insight_judge.md`：只评估 insight，不改写它。
5. `05_report_composer.md`：只消费通过审核的 insights，输出接近真实工作交付的 synthesis report。

所有 prompt 输出都有对应 JSON Schema。生产接入时应使用支持严格 JSON Schema 的 structured output，而不是依赖模型“尽量输出 JSON”。

## 三层 assurance

### 1. Deterministic gates

`src/ai_ux_core/research_validation.py` 负责无需 LLM 的检查：

- source transcript、participant、turn 是否存在；
- `start_anchor` / `end_anchor` 能否在原文中唯一定位；
- theme / insight 引用的 ID 是否存在；
- participant count 是否按唯一参与者计算；
- 单人证据是否被写成群体性结论；
- report 是否引用未通过审核的 insight。

### 2. Semantic judge

LLM judge 只判断规则无法可靠覆盖的问题：

- 是否回答 research question；
- observation 是否忠于 evidence；
- interpretation 是否过度推理；
- 是否妥善处理反例；
- insight 是否具体并有决策价值。

Judge 返回 `pass / revise / reject / human_review` 和 failure codes，不直接重写 insight。

### 3. Exception-based human review

人工默认只处理：

- anchor 无法定位；
- 单一参与者被泛化；
- judge 判定 revise / reject / human_review；
- 高影响但弱证据的结论；
- 存在未解释的反例。

## Traceability contract

```text
Report section
  → approved insight_id
    → theme_id
      → highlight_id
        → transcript_id + participant_id + turn_id + resolved quote
```

`fixtures/valid_pipeline.json` 是一条完整的通过样例；`fixtures/invalid_pipeline.json` 包含伪造 anchor、错误计数和未经审核进入报告等失败情况。

## 运行验证

```powershell
$env:PYTHONPATH="src"
python -m unittest discover -s tests -v
```

这个 v0 验证的是架构约束和 prompt/data contract。它没有调用真实模型，因此不能声称已经验证某个模型的语义质量。接入模型后，下一步应建立固定 eval set，保存 prompt version、raw response 和 grader result，并对代表性样本做人工标注。
