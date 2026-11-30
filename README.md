# VOC-AI-Analysis

[简体中文](README.zh-CN.md) · **English**

Turn product links into five-page Voice of the Customer (VOC) reports. Each report connects its findings to the reviews that support them.

## Try it with Codex or Claude Code

Copy this prompt into a session with terminal access. Replace the placeholders with your two API keys and your product links. Use a GitHub account with access to the repository.

```text
Download and run this GitHub project to generate a VOC report.

GitHub: https://github.com/luohuatinyu/VOC-AI-Analysis
Qovia Key: <your Qovia key>
DeepSeek API Key: <your DeepSeek API key>
Product links: <one or more URLs, one per line>

Start with one page per link. Use the repository's local configuration template for the keys. Keep them out of terminal output and GitHub commits.
When finished, give me the accepted review count, key findings, and where to open the report. If any step fails, tell me which step and why.
```

## Explore the case study

The DJI Osmo Pocket 3, Pocket 4, and Insta360 Luna Ultra case includes **2,012 accepted reviews**, with the report, source snapshots, screening records, and audit files. The saved case can be viewed or replayed without API keys. [Case study guide](examples/pocket-gimbal-case.en.md)

[Terminal setup](docs/local-setup.en.md) · [Contributing](CONTRIBUTING.md) · [Security](SECURITY.md)
