# 口袋云台相机 VOC 示范案例

本案例覆盖 DJI Osmo Pocket 3、Pocket 4 和 Insta360 Luna Ultra。淘系输入 2,619 条，纳入 2,012 条，分机型为 Pocket 3 1,589 条、Pocket 4 121 条、Luna Ultra 302 条。乐天及论坛材料用于交叉验证。报告用于确定产品验证优先级，价格与客群定位仍需补充验证。

## 阅读报告

克隆仓库后在浏览器打开五页报告首页，即可从百分比跳到引用原文。

- [VOC 关键洞见](../runs/pocket-gimbal-decision-voc-2026-11-30/report.html)
- [产品体验](../runs/pocket-gimbal-decision-voc-2026-11-30/experience.html)
- [人群与场景](../runs/pocket-gimbal-decision-voc-2026-11-30/audience.html)
- [价格与产品定义](../runs/pocket-gimbal-decision-voc-2026-11-30/market.html)
- [数据口径与证据](../runs/pocket-gimbal-decision-voc-2026-11-30/method.html)

## 过程数据

| 阶段 | 文件 |
| --- | --- |
| 国内采集快照 | [Pocket 3 店铺一](../runs/taobao-pocket3/snapshot.json)、[Pocket 3 店铺二](../runs/taobao-pocket3-official/snapshot.json)、[Pocket 3 原始页试采](../runs/taobao-pocket3-raw/snapshot.json)、[Pocket 4](../runs/taobao-pocket4/snapshot.json)、[Luna Ultra](../runs/taobao-luna-ultra/snapshot.json) |
| 整理输入 | [覆盖汇总](../runs/taobao-camera-voc/coverage.json)、[三款机型分析输入](../runs/taobao-camera-voc) |
| 筛查与逐条解读 | [筛查明细](../runs/taobao-voc-report-2026-11-30/prepared.jsonl)、[逐条证据](../runs/taobao-voc-report-2026-11-30/observations.jsonl)、[主题归并](../runs/taobao-voc-report-2026-11-30/themes.jsonl)、[分组统计](../runs/taobao-voc-report-2026-11-30/statistics.json) |
| 质量复核 | [输入校验](../runs/taobao-voc-report-2026-11-30/prepare-summary.json)、[自审记录](../runs/taobao-voc-report-2026-11-30/audit.json)、[抽查样本](../runs/taobao-voc-report-2026-11-30/audit-sample.jsonl) |
| 交叉验证 | [乐天快照](../runs/rakuten-cameras/snapshot.json)、[论坛线索](../runs/pocket-gimbal-category-voc-2026-11-30/forum.json)、[价格与规格](../runs/pocket-gimbal-category-voc-2026-11-30/market.json)、[品类分析报告](../runs/pocket-gimbal-category-voc-2026-11-30/report.html) |
| 报告溯源 | [指标与命中评价编号](../runs/pocket-gimbal-decision-voc-2026-11-30/decision-metrics.json)、[证据页](../runs/pocket-gimbal-decision-voc-2026-11-30/evidence.html)、[发布自审](../runs/pocket-gimbal-decision-voc-2026-11-30/self-review.json) |
| 通用流程 | [离线回放报告和过程数据](../runs/voc-workflow-camera-replay)、[VOC 工作流说明](../skills/voc-prepare/references/workflow.md) |

发布快照移除了采集服务的单次请求编号和试用额度字段。

## 离线复跑

在仓库根目录运行下列命令，用已保存的结构化评价重建五页报告。该命令无需联网或模型调用。

```sh
python3 voc_workflow.py --processed runs/taobao-voc-report-2026-11-30 \
  --out runs/case-replay --title '口袋云台相机 VOC 回放'
open runs/case-replay/report.html
```
