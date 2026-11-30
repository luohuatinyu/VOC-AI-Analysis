# VOC-AI-Analysis

**简体中文** · [English](README.en.md)

给出商品链接，生成可追溯到评价原文的五页 VOC 报告。报告包含关键洞见、产品体验、人群与场景、价格与产品定义，以及数据口径与证据。

## 用 Codex 或 Claude Code 跑一次

把下面这段复制到能运行终端的 Codex 或 Claude Code 会话，换成你自己的两把 Key 和商品链接。多个链接可以每行填一个。访问私有仓库时，使用有权限的 GitHub 账号。

```text
请下载并运行这个 GitHub 项目，生成商品 VOC 报告。

GitHub：https://github.com/luohuatinyu/VOC-AI-Analysis
Qovia Key：<填你的 Qovia Key>
DeepSeek API Key：<填你的 DeepSeek API Key>
商品链接：<填商品链接，多个链接可逐行填写>

先对每个链接采一页。按仓库模板在本机配置两把 Key，不要回显或提交到 GitHub。
完成后告诉我有效评价条数、关键洞见和报告位置。如遇失败，请注明发生在哪一步及具体原因。
```

## 看示范案例

案例覆盖 Pocket 3、Pocket 4 和 Insta360 Luna Ultra，纳入 **2,012 条有效评价**。案例导览包含报告、采集快照、筛查明细和审计记录。浏览已有报告和离线回放均无需 Key。 [案例导览](examples/pocket-gimbal-case.md)

[终端手动运行](docs/local-setup.md) · [贡献指南](CONTRIBUTING.md) · [密钥与数据安全](SECURITY.md)
