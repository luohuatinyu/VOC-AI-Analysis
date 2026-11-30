# 本地评价工作流和数据契约

需要跑完整工作流时，按整理 → 解读 → 归并 → 复核 → 统计与产品转化执行。读取对应文件并将结果传给后续阶段。

1. [评价整理](../SKILL.md)
2. [逐条解读](../../voc-read-review/SKILL.md)
3. [主题归并](../../voc-merge-themes/SKILL.md)
4. [质量复核](../../voc-audit/SKILL.md)
5. [统计与产品转化](../../voc-synthesize/SKILL.md)

可以只执行用户指定的阶段。后续阶段需要上游产物或等价、可验证的输入。涉及完整报告时先完成质量复核。一个研究批次使用同一输出目录，各阶段文件写完后校验再交接。记录来源快照、采集日期范围、规则和必要的模型版本。重跑时按原文、规则版本和模型版本判断是否可复用，避免重复推理。

## 整理输入及输出

现有消费品项目的采集快照是包含 `reviews` 数组的 JSON。评价常见字段为 `id`、`product`、`source`、`sku`、`variant`、`url`、`page`、`date`、`rating`、`rating_level`、`text`，部分还有 `followup_text`。优先使用用户指定的数据。当前项目的淘系文件可在 `runs/taobao-camera-voc/` 找到。目录中的 `coverage.json` 是采集汇总。本批快照经过采集时的关键词初筛，不能复查当时已丢弃的正文。现存渠道评级值 `good` 也不能用作正文情绪的判定。

`prepared.jsonl` 每行一条输入评价，至少有以下字段。

- `review_key` 是本次输入评价行的稳定标识。保留原始 `id` 和来源。跨文件重复行各有一个键，记录其保留项的键 `duplicate_of`。
- `product`、`source`、`text`、`decision` 必备。原始 `text` 保持可定位。仅当 `followup_text` 尚未包含在正文中时，把它作为可定位原话来源保存。
- `decision` 取 `accept`、`exclude`、`review`，附 `reason`。纳入记录的 `evidence_scope` 是数组，可含 `experience` 与 `purchase`。前者含实际使用或产品观察，后者为选购动机、关注或期待。两种都具备时两者都记。
- SKU、版本、日期、评级、链接等上游字段可得时保留，缺失填空值。可另存 `prepare-summary.json`，按机型和来源分别统计三种决定和主要原因。

有效样本分母只来自 `decision=accept` 的评价。按体验或选购专题统计时，明确是否仅纳入对应 `evidence_scope`。复核决定变化后，更新这个集合，再更新受影响的下游产物。

## 后续交接

- `observations.jsonl` 每行一条有证据的观察，必备 `observation_id`、`review_key`、`kind`、`quote`、`topic`、`detail`。`kind` 使用人群线索、场景、任务、选购动机、关注、期待、好评、爽点、痛点、后果、应对中的一项。`quote_field` 默认为 `text`，另有单独保存的追评时可指为 `followup_text`。原话必须是该字段的连续子串。需要互相关联时可记录同一评价中的其他 `observation_id`。附加属性未知用空值，推断另记并关联观察 ID。暂无可提取观察的纳入评价需要留下原因，交审计确认。
- `themes.jsonl` 每行一个主题，必备 `theme_id`、`label`、`parent_id`（根主题为空值）、`observation_ids`。报告可通过观察记录再回到评价原文。
- `audit.json` 保留 `release_status`（`pass`、`conditional`、`fail`）及 `findings`，写清通过范围或阻断项。
- 保留已生成的观察和主题 ID。新观察可由评价键、原文字段、片段位置和类型确定性生成。主题在同一字典内沿用 ID，拆分或合并时另记映射。
- 报告中每个主题按独立评价计数。同一评价多次提及同一主题只计一次，不同主题各自记一次。分母随产品、渠道、套装、场景和纳入条件变化，注明口径。允许展示单事件作为待验证证据，证据范围和样本代表性如实披露。
