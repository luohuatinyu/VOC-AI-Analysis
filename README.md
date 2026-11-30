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

核心流程需要 **Python 3.9 或更新版本**，仅使用 Python 标准库。下面的命令均从仓库根目录运行。

### 1. 配置采集和语义分析

| 服务 | 用途与配置 |
| --- | --- |
| Qovia 采集 | 适用于淘宝、天猫和京东标准商品链接。将开通了相应平台权限的个人 Key 填入本机 `.env` 的 `QOVIA_KEY`，或设置同名环境变量。乐天日本评价页可直接读取。 |
| 语义模型 | 在终端设置 `VOC_LLM_ENDPOINT` 和 `VOC_LLM_MODEL`。地址应是兼容 Chat Completions 的完整接口地址，服务需支持 JSON 对象输出。需要鉴权时设置 `VOC_LLM_KEY`。 |

首次配置 Qovia 时，用样例创建本地配置文件。实际密钥保存在本机，`.env` 已被 Git 忽略。

```sh
cp .env.example .env
```

### 2. 运行并打开报告

```sh
python3 voc_workflow.py 'https://detail.tmall.com/item.htm?id=744339596261' \
  --pages 2 --out runs/my-voc --title '口袋云台相机 VOC'
open runs/my-voc/report.html
```

- **分析多个商品**时，将各个链接依次放在参数前。每个链接单独采集和统计。
- **调整采集量**可用 `--pages`。默认每个链接最多 10 页，示例先试跑 2 页。采集和模型服务可能产生费用。
- **继续同次分析**时沿用原输出目录，程序会复用已保存的结果。Qovia 增加页数时从已保存的页之后继续。开启一轮新采集时使用新目录。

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

测试使用已归档的案例和构造的缺数据样本，无需调用采集或模型服务。代码结构和提交说明见[贡献指南](CONTRIBUTING.md)，密钥及评价数据的处理方法见[安全说明](SECURITY.md)。

## 其他运行方式

| 要做的事 | 入口 |
| --- | --- |
| 用已整理的案例数据生成报告 | [离线复跑](examples/pocket-gimbal-case.md#离线复跑) |
| 分析本地快照或只检查采集 | `voc_workflow.py --snapshot` 或 `--no-model`。完整参数见 `python3 voc_workflow.py --help`。 |
| 单独采集商品评价 | [Qovia 采集](collect_qovia_reviews.py)、[淘宝分批采集](collect_taobao_batch.py)、[乐天采集](collect_rakuten.py)。 |
| 试验浏览器采集 | [零售商评价采集](collect_reviews.mjs)、[影石商城采集](collect_insta360.mjs)，需本机 Chrome、Node.js 和 Playwright。 |
| 查看筛查、提取和复核规范 | [VOC 工作流说明](skills/voc-prepare/references/workflow.md) |
