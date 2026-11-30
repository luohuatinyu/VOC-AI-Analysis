# Contributing

日常维护以 `main` 为准。修改流程或报告时，请运行离线测试，并在提交中说明对统计口径或证据链的影响。

## Development

Run the offline tests from the repository root with Python 3.9 or later.

```sh
python3 -m unittest discover -s tests -v
```

The core workflow has no third-party Python dependencies. The test suite uses the checked-in case and synthetic input. It does not need a Qovia key, a model endpoint, or a browser.

| Path | Purpose |
| --- | --- |
| `voc_workflow.py` | Main CLI for listing URLs, saved snapshots, and offline replay |
| `voc_workflow_market.py`, `voc_workflow_report.py` | Public listing metadata and five-page report rendering |
| `collect_*.py`, `collect_*.mjs` | Source-specific collectors and collection experiments |
| `voc_taobao_*.py`, `voc_*_report.py` | Case analysis and report generation |
| `examples/`, `runs/` | Case guides and versioned example artifacts. Fresh runs are ignored by Git. |
| `skills/` | Screening, evidence extraction, thematic analysis, and audit guidelines |
| `tests/` | Offline regression tests |

## Changes and reviews

- Open changes against `main`. Edit the Chinese `README.md` and English `README.en.md` together when usage changes. The `zh-CN` and `en` branches track the same implementation with a localized root README.
- In a bug report, include the command, Python version, platform, and enough non-sensitive output to reproduce the issue.
- In a pull request, describe the behavior change, the checks run, and any change to sample inclusion, denominators, or evidence links.
- Use fixtures or existing case data for tests. Review submitted files for credentials and unintended review metadata. See [Security](SECURITY.md).
