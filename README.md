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

## Analyze a product with Qovia and DeepSeek

The core workflow runs on **Python 3.9 or later** and uses the standard library. Run commands from the repository root.

### 1. Set up the two API keys

A [Qovia key](https://www.qovia.ai/zh/use-cases/product-reviews/) with access to the target platform is required for Taobao, Tmall, and JD. Review analysis uses a [DeepSeek API key](https://platform.deepseek.com/api_keys) and an API account with available credit. Rakuten Japan review pages are read directly and still need a model for analysis.

For first-time setup, copy the template.

```sh
cp .env.example .env
```

If you already have a `.env`, add the four settings below to that file. Replace the two placeholders with your own keys. The workflow reads the repository's `.env` directly. Nonempty shell environment variables take precedence.

```dotenv
QOVIA_KEY=your-qovia-key
VOC_LLM_ENDPOINT=https://api.deepseek.com/chat/completions
VOC_LLM_MODEL=deepseek-flash
VOC_LLM_KEY=your-deepseek-api-key
```

- `VOC_LLM_ENDPOINT` is the **full Chat Completions URL**.
- `VOC_LLM_MODEL` is the **model ID**. The official DeepSeek API example uses `deepseek-flash`.
- `VOC_LLM_KEY` authenticates with the model provider. Your Qovia key authorizes collection.
- Git ignores `.env`. When model analysis is enabled, the workflow sends review text and related context to the configured model provider.

[DeepSeek API quickstart](https://api-docs.deepseek.com/) · [JSON output requirements](https://api-docs.deepseek.com/guides/json_mode/)

### 2. Collect one page and generate a report

```sh
python3 voc_workflow.py 'https://detail.tmall.com/item.htm?id=901831026889' \
  --pages 1 --batch 6 --out runs/my-voc --title 'Tmall product VOC check'
```

Open `runs/my-voc/report.html` in your browser. The current report interface and analysis prompts use Chinese.

- **Collection is limited by page count.** One page of this listing previously returned 20 review texts. The source determines the actual count. Qovia and DeepSeek bill separately.
- **Reuse the same output directory for the same listing to reuse the collection.** Increasing the page limit resumes Qovia collection after saved pages. Use a new directory for a fresh sample.
- **Use `--no-model` to check collection alone.** Pass a saved snapshot with `--snapshot path` and omit listing URLs to test analysis without a new collection.
- **Check for usable results.** In `report-data.json`, check for `coverage` entries with `accept` above zero. Review `batch_errors` and the audit findings in `audit.json`. The report should link findings to review evidence. The `conditional` status indicates that the report can be used within the scope described by the audit.

### 3. Troubleshoot the first run

| Symptom | What to check |
| --- | --- |
| Qovia returns 503 or collects zero reviews | Inspect the stopping reason in `collection-coverage.json`. If the source is busy, try again later with the same output directory. |
| DeepSeek returns 401, 402, or 429 | Check `batch_errors` in `audit.json`. Check the model key, API balance, or request limits, respectively. |
| Model output reaches its length limit | Lower `--batch` and rerun with the same output directory to reuse collection. |
| Reviews exist and `accept` is still zero | Inspect `decision` and `reason` in `prepared.jsonl` and the findings in `audit.json`. The workflow saves a diagnostic report and exits with status 1 when evidence is unavailable. |

[DeepSeek API error codes](https://api-docs.deepseek.com/quick_start/error_codes/)

### Hosted API and downloadable weights

The setup above uses a hosted DeepSeek model and requires no weights download. `VOC_LLM_ENDPOINT` and `VOC_LLM_MODEL` name its address and ID. The repository ships configuration and workflow code.

DeepSeek publishes [V4.1 Flash weights](https://huggingface.co/deepseek-ai/DeepSeek-V4.1-Flash-1017) and [V4 Pro weights](https://huggingface.co/deepseek-ai/DeepSeek-V4-Pro-0813) under the MIT license shown on the model cards. The corresponding API IDs are `deepseek-flash` and `deepseek-v4-pro`. Self-hosting requires suitable compute and a Chat Completions service with JSON object output. Set the endpoint and model ID for that service. The full weights are optional for this project.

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

The tests exercise archived replay, the missing-evidence path, and model integration with simulated responses. They require no real API keys. See [Contributing](CONTRIBUTING.md) for the workflow and repository layout, and [Security](SECURITY.md) for credentials and reporting. For collection and analysis options, run `python3 voc_workflow.py --help`.
