# VOC-AI-Analysis

**简体中文** · [English](README.en.md)

输入一个或多个消费品链接，生成带**提及率、评价原文和产品验证建议**的五页 VOC 报告。适合做品类初研、梳理用户场景，以及确定产品体验的验证优先级。

**[查看示范案例](examples/pocket-gimbal-case.md)** · **[分析新商品](#分析新商品)** · **[阅读报告](#如何阅读报告)**

## 先看示范案例

案例覆盖 DJI Osmo Pocket 3、Pocket 4 和 Insta360 Luna Ultra。淘系采集整理后有 **2,619 条输入评价，2,012 条纳入分析**。案例导览附有五页报告、采集快照、筛查明细、逐条证据、统计和自审。

克隆仓库后，可直接用浏览器打开 [报告首页](runs/pocket-gimbal-decision-voc-2026-11-30/report.html)。在 macOS 上也可以用下面的命令打开。

```sh
open runs/pocket-gimbal-decision-voc-2026-11-30/report.html
```

查看报告和[离线复跑](examples/pocket-gimbal-case.md#离线复跑)均无需 API Key。

## 分析新商品

建议先用 **Qovia + DeepSeek 云端 API** 跑一个天猫链接。命令从仓库根目录运行，需要 Python 3.9 或更新版本。核心流程仅使用 Python 标准库。

### 1. 在本机填写两把 Key

淘宝、天猫和京东的采集需要有相应平台权限的 [Qovia Key](https://www.qovia.ai/zh/use-cases/product-reviews/)。语义分析需要 [DeepSeek API Key](https://platform.deepseek.com/api_keys) 和该 API 账户的可用额度。乐天日本评价页可直接读取，分析仍需要模型服务。

首次配置时复制样例。

```sh
cp .env.example .env
```

如果已有 `.env`，保留现有文件，补齐下面四项。将两个 Key 的占位文字替换为你自己的 Key。程序直接读取仓库根目录的 `.env`，同名非空环境变量优先。

```dotenv
QOVIA_KEY=your-qovia-key
VOC_LLM_ENDPOINT=https://api.deepseek.com/chat/completions
VOC_LLM_MODEL=deepseek-flash
VOC_LLM_KEY=your-deepseek-api-key
```

- `VOC_LLM_ENDPOINT` 是 **Chat Completions 的完整接口地址**。
- `VOC_LLM_MODEL` 是 **模型 ID**。上面的 `deepseek-flash` 是官方 API 示例所用的模型 ID。
- `VOC_LLM_KEY` 填 **DeepSeek API Key**，用于模型服务鉴权。Qovia Key 用于采集。
- `.env` 已被 Git 忽略。开启模型分析后，评价正文及分析所需的上下文会发送给配置的模型服务。

[DeepSeek 官方快速开始](https://api-docs.deepseek.com/) · [JSON 输出要求](https://api-docs.deepseek.com/guides/json_mode/)

### 2. 采一页并生成报告

```sh
python3 voc_workflow.py 'https://detail.tmall.com/item.htm?id=901831026889' \
  --pages 1 --batch 6 --out runs/my-voc --title '天猫商品 VOC 验证'
open runs/my-voc/report.html
```

- **采集量按页限制。** 单页评价数由来源决定。此前此商品的一次实采返回了 20 条原文。Qovia 和 DeepSeek 分别计费。
- **同一个链接可使用原输出目录重跑。** 程序会复用已保存的采集。Qovia 增加页数时从已保存的页之后继续。想取新样本时使用新目录。
- **仅验证采集时加 `--no-model`。** 这会跳过模型调用。想用已有快照验证模型时，可改用 `--snapshot 路径` 并省略商品链接。
- **核对成功的标准。** 在 `report-data.json` 的 `coverage` 中确认 `accept` 大于 0，在 `audit.json` 中查看 `batch_errors` 和审计提示。首页应当能从洞见跳到原文证据。`conditional` 表示已有可复核的证据，结论应结合审计提示和样本范围解读。

### 3. 遇到故障先看哪份文件

| 现象 | 检查 |
| --- | --- |
| Qovia 返回 503 或原文为 0 条 | 查看 `collection-coverage.json` 的停止原因。上游繁忙时稍后用原目录重试。 |
| DeepSeek 返回 401、402 或 429 | 查看 `audit.json` 的 `batch_errors`。依次核对模型 Key、API 余额或请求限额。 |
| 模型输出达到长度上限 | 调小 `--batch` 后用原目录重试。已经保存的采集可复用。 |
| 有原文，`accept` 仍是 0 | 查看 `prepared.jsonl` 的 `decision` 和 `reason`、`audit.json` 的提示。程序会保存诊断报告，并以退出码 1 标记缺少有效证据。 |

[DeepSeek 官方错误码](https://api-docs.deepseek.com/quick_start/error_codes/)

### 云端 API 与可下载模型

以上方式使用 DeepSeek 托管的模型，运行时由 API 服务执行推理，无需下载权重。`VOC_LLM_ENDPOINT` 和 `VOC_LLM_MODEL` 分别是地址和名称，仓库未附带模型权重。

DeepSeek 单独发布了 [V4.1 Flash 权重](https://huggingface.co/deepseek-ai/DeepSeek-V4.1-Flash-1017)和 [V4 Pro 权重](https://huggingface.co/deepseek-ai/DeepSeek-V4-Pro-0813)，对应 API ID `deepseek-flash` 和 `deepseek-v4-pro`。发布页标注 MIT 许可。自行部署需要准备适合模型的算力和支持 JSON 对象输出的 Chat Completions 服务，再填写该服务的地址与模型 ID。上述完整权重并非本项目的安装依赖。

## 如何阅读报告

| 页面 | 回答的问题 |
| --- | --- |
| VOC 关键洞见 | 样本指向哪些产品机会或风险，下一步验证什么？ |
| 产品体验 | 用户反复提到哪些好评点、爽点、痛点和实际后果？ |
| 人群与场景 | 评价明确说出了哪些使用任务、场景和人群线索？ |
| 价格与产品定义 | 公开商品页能确认哪些标价和规格？ |
| 数据口径与证据 | 采了多少、纳入多少、为何停止，以及如何查回原文和复算？ |

**提及率**为同一商品样本中提到该主题的有效评价数，除以该商品全部有效评价数。每条评价在同一主题中计一次，同时可以支持多个主题。提及率用于判断样本中哪些问题更常被提到。不同链接、机型和套装的覆盖差异会影响比较。

报告目录保留筛查明细、逐条证据、主题、指标命中编号和自审记录。从有证据链接的比例可以打开原文。报价或规格缺失时标为未知。缺少可统计评价时输出诊断。自动报告按链接划分样本范围，跨链接机型归并和论坛交叉验证需补充。

## 测试与贡献

```sh
python3 -m unittest discover -s tests -v
```

测试使用已归档案例、合成样本和模拟模型接口，覆盖模型配置和证据生成，无需真实 API 密钥。代码结构和提交说明见[贡献指南](CONTRIBUTING.md)，密钥及评价数据的处理方法见[安全说明](SECURITY.md)。

## 其他运行方式

| 要做的事 | 入口 |
| --- | --- |
| 用已整理的案例数据生成报告 | [离线复跑](examples/pocket-gimbal-case.md#离线复跑) |
| 分析本地快照或只检查采集 | `voc_workflow.py --snapshot` 或 `--no-model`。完整参数见 `python3 voc_workflow.py --help`。 |
| 单独采集商品评价 | [Qovia 采集](collect_qovia_reviews.py)、[淘宝分批采集](collect_taobao_batch.py)、[乐天采集](collect_rakuten.py)。 |
| 试验浏览器采集 | [零售商评价采集](collect_reviews.mjs)、[影石商城采集](collect_insta360.mjs)，需本机 Chrome、Node.js 和 Playwright。 |
| 查看筛查、提取和复核规范 | [VOC 工作流说明](skills/voc-prepare/references/workflow.md) |
