# VOC-AI-Analysis

[简体中文](README.zh-CN.md) · **English**

Turn consumer product reviews into a five-page Voice of the Customer (VOC) report. Each measured theme includes a mention rate and a path back to the source reviews. Use the report to identify usage scenarios, prioritize product problems, and plan validation.

## Explore the case study

The pocket gimbal camera study covers the DJI Osmo Pocket 3, Pocket 4, and Insta360 Luna Ultra. It includes **2,012 accepted reviews from 2,619 Taobao and Tmall review records**, along with collection snapshots, screening decisions, quotes, theme counts, and audit records.

- [English case study guide](examples/pocket-gimbal-case.en.md)
- [Five-page report](runs/pocket-gimbal-decision-voc-2026-11-30/report.html) (Chinese HTML)

After cloning the repository, open the report in a browser. On macOS:

```sh
open runs/pocket-gimbal-decision-voc-2026-11-30/report.html
```

Viewing the case and replaying its saved data work offline without API keys.

## Analyze a product

The core workflow runs on **Python 3.9 or later** and uses the standard library. Run commands from the repository root.

### Configure the services

| Service | Setup |
| --- | --- |
| Review collection | Taobao, Tmall, and JD require your own Qovia key with access to the selected platform. Copy [`.env.example`](.env.example) to `.env` and set `QOVIA_KEY`, or export it in your shell. Rakuten Japan review URLs are read directly. |
| Review analysis | Export `VOC_LLM_ENDPOINT` and `VOC_LLM_MODEL`. Use the full Chat Completions-compatible endpoint with JSON object support. Set `VOC_LLM_KEY` if the provider requires authentication. |

### Generate a report

```sh
python3 voc_workflow.py 'https://detail.tmall.com/item.htm?id=744339596261' \
  --pages 2 --out runs/my-voc --title 'Pocket gimbal camera VOC'
```

Open `runs/my-voc/report.html` in a browser. The current report interface and analysis prompts use Chinese.

- Pass multiple URLs before the options to analyze separate listings in one run.
- Collection defaults to at most 10 pages per listing. Start with a lower `--pages` limit to check the source and control provider costs.
- Reuse the output directory to reuse cached work. Increasing the limit resumes Qovia collection after saved pages. Use a new directory for a fresh sample.

## Read the results

| Page | What it covers |
| --- | --- |
| Key VOC findings | Product opportunities and risks, with validation steps |
| Product experience | Praise, friction, and consequences reported by reviewers |
| People and scenarios | Explicit tasks, contexts, and reviewer clues |
| Price and product definition | Listed prices and specifications available on product pages |
| Scope and evidence | Sample inclusion, exclusions, collection limits, and source review links |

A **mention rate** is the number of accepted reviews in a listing that mention a theme, divided by all accepted reviews for that listing. A review counts once per theme and can contribute to multiple themes. These rates describe the collected sample. Compare listings with attention to differences in sample coverage and product variants.

The workflow marks unavailable price and specification fields as unknown and produces a diagnostic report when no usable evidence is available. The collector groups reviews by listing. Cross-listing model reconciliation and forum triangulation require separate work.

## Test and contribute

```sh
python3 -m unittest discover -s tests -v
```

The tests replay archived data and check the missing-evidence path without external API calls. See [Contributing](CONTRIBUTING.md) for the workflow and repository layout, and [Security](SECURITY.md) for credentials and reporting. For collection and analysis options, run `python3 voc_workflow.py --help`.
