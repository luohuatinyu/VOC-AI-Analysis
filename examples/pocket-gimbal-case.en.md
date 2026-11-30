# Pocket gimbal camera VOC case study

[简体中文](pocket-gimbal-case.md)

This case covers the DJI Osmo Pocket 3, DJI Osmo Pocket 4, and Insta360 Luna Ultra. The analysis screened 2,619 reviews from Taobao and Tmall and retained 2,012. The retained sample includes 1,589 Pocket 3 reviews, 121 Pocket 4 reviews, and 302 Luna Ultra reviews. Rakuten reviews and forum posts provide additional context. Use the findings to prioritize product validation. Pricing and target customer segments need separate validation.

## Key findings

- **Validate image quality, portability, and walking stabilization first.** Positive image and color mentions appeared in 59.4% (944/1,589) of Pocket 3 reviews, 50.4% (61/121) of Pocket 4 reviews, and 44.7% (135/302) of Luna Ultra reviews. [Product experience](../runs/pocket-gimbal-decision-voc-2026-11-30/experience.html)
- **Test capture and export interruptions separately.** Pocket 3 heat or hot-surface complaints appeared in 1.3% (21/1,589) of its accepted reviews. Individual reports also describe gimbal limits interrupting capture and repeated Pocket 4 app disconnections. Test sustained recording, file integrity, and exports under comparable conditions. [Key VOC insights](../runs/pocket-gimbal-decision-voc-2026-11-30/report.html)
- **Validate zoom and remote framing in specific tasks.** 8.3% (25/302) of Luna Ultra reviews praised zoom or telephoto performance. Screen and framing praise was broader at 13.9% (42/302). Test the detachable screen and telephoto features separately before deciding whether to include them in a premium model. [Product experience](../runs/pocket-gimbal-decision-voc-2026-11-30/experience.html)

Explicit use scenarios appeared in 5.3% (106/2,012) of accepted reviews. Travel and family recording are starting points for testing. Sample sizes and listing concentration differ by model, which limits direct comparisons. [Methodology and evidence](../runs/pocket-gimbal-decision-voc-2026-11-30/method.html)

## Read the report

After cloning the repository, open the report in your browser. The five pages are in Chinese. Click a linked percentage to inspect the supporting reviews.

- [Key VOC insights](../runs/pocket-gimbal-decision-voc-2026-11-30/report.html)
- [Product experience](../runs/pocket-gimbal-decision-voc-2026-11-30/experience.html)
- [Users and use cases](../runs/pocket-gimbal-decision-voc-2026-11-30/audience.html)
- [Pricing and product definition](../runs/pocket-gimbal-decision-voc-2026-11-30/market.html)
- [Methodology and evidence](../runs/pocket-gimbal-decision-voc-2026-11-30/method.html)

## Data and evidence

| Stage | Files |
| --- | --- |
| Taobao and Tmall snapshots | [Pocket 3, first store](../runs/taobao-pocket3/snapshot.json), [Pocket 3, second store](../runs/taobao-pocket3-official/snapshot.json), [Pocket 3, pilot collection](../runs/taobao-pocket3-raw/snapshot.json), [Pocket 4](../runs/taobao-pocket4/snapshot.json), [Luna Ultra](../runs/taobao-luna-ultra/snapshot.json) |
| Prepared inputs | [Coverage summary](../runs/taobao-camera-voc/coverage.json), [Inputs by model](../runs/taobao-camera-voc) |
| Screening and review analysis | [Screening decisions](../runs/taobao-voc-report-2026-11-30/prepared.jsonl), [Review-level evidence](../runs/taobao-voc-report-2026-11-30/observations.jsonl), [Themes](../runs/taobao-voc-report-2026-11-30/themes.jsonl), [Grouped statistics](../runs/taobao-voc-report-2026-11-30/statistics.json) |
| Quality checks | [Input checks](../runs/taobao-voc-report-2026-11-30/prepare-summary.json), [Audit](../runs/taobao-voc-report-2026-11-30/audit.json), [Audit sample](../runs/taobao-voc-report-2026-11-30/audit-sample.jsonl) |
| Cross-checks | [Rakuten snapshot](../runs/rakuten-cameras/snapshot.json), [Forum evidence](../runs/pocket-gimbal-category-voc-2026-11-30/forum.json), [Pricing and specifications](../runs/pocket-gimbal-category-voc-2026-11-30/market.json), [Category analysis](../runs/pocket-gimbal-category-voc-2026-11-30/report.html) |
| Report evidence | [Metrics and supporting review IDs](../runs/pocket-gimbal-decision-voc-2026-11-30/decision-metrics.json), [Evidence page](../runs/pocket-gimbal-decision-voc-2026-11-30/evidence.html), [Publication checks](../runs/pocket-gimbal-decision-voc-2026-11-30/self-review.json) |
| Reusable workflow | [Offline replay and outputs](../runs/voc-workflow-camera-replay), [VOC workflow reference](../skills/voc-prepare/references/workflow.md) |

Published snapshots omit the collection provider's request identifiers and trial quota fields.

## Rebuild offline

Run the following from the repository root to rebuild the five-page report from saved review data. This requires no network connection or model calls.

```sh
python3 voc_workflow.py --processed runs/taobao-voc-report-2026-11-30 \
  --out runs/case-replay --title 'Pocket gimbal camera VOC replay'
open runs/case-replay/report.html
```

On systems without `open`, open `runs/case-replay/report.html` in your browser.
