# VOC-AI-Analysis

输入消费品链接，生成带评价原文、提及率和验证建议的五页 VOC 报告。核心流程使用 Python 3.9+，无需安装第三方 Python 库。

## 示范案例：口袋云台相机

[案例导览](examples/pocket-gimbal-case.md)收录 Pocket 3、Pocket 4 和 Insta360 Luna Ultra 的五页报告、原始采集快照、筛查记录、主题与指标以及复核材料。淘系报告分析了 2,012 条有效评价。克隆仓库后打开报告，或离线复跑，均无需 API Key。

```sh
open runs/pocket-gimbal-decision-voc-2026-11-30/report.html
```

## 配置新链接的采集与分析

国内平台采集需使用自己的 Qovia Key，并开通目标平台权限。复制样例文件，在本机编辑 `.env` 中的 `QOVIA_KEY`。也可设置同名环境变量。将实际密钥保存在本机。

```sh
cp .env.example .env
```

需要分析新评价时，设置 `VOC_LLM_ENDPOINT` 和 `VOC_LLM_MODEL`，以及服务需要的 `VOC_LLM_KEY` 环境变量。`VOC_LLM_ENDPOINT` 应填兼容 Chat Completions 的完整地址。Qovia 用于采集，语义分析由配置的模型服务完成。

## 从商品链接生成五页 VOC 报告

```sh
python3 voc_workflow.py 'https://detail.tmall.com/item.htm?id=744339596261' \
  --out runs/pocket-voc --title '口袋云台相机 VOC'
open runs/pocket-voc/report.html
```

可同时提供多个商品链接。当前支持淘宝、天猫、京东标准商品页和乐天日本评价页。国内平台需一次配置有相应平台权限的 `QOVIA_KEY`。语义分析需一次配置兼容 Chat Completions 的 `VOC_LLM_ENDPOINT`、`VOC_LLM_MODEL`，以及服务所需的 `VOC_LLM_KEY`。商品名和报告标题均可省略。采集页数默认每链接 10 页，可用 `--pages` 调整。Qovia 成功调用可能计费。

流程依次采集评价、过滤默认好评和重复等记录、批量提取带原话的人群线索、场景、任务、关注点、爽点与痛点，归并主题并复算统计。报告固定为 **VOC 关键洞见、产品体验、人群与场景、价格与产品定义、数据口径与证据** 五页。各页可追溯至原文、筛查记录和全部命中评价编号。分母为该商品范围内全部纳入的独立评价。

每个链接保留自己的采集范围。同一页包含多个机型时，可在方法页核对规格集中度。价格与规格读取公开结构化字段，缺失项显示为未知。论坛交叉验证和跨链接机型归并仍需补充。程序校验引用及分母，并生成可供人工盲审的抽样原文。缺少模型判定或源数据时保留诊断，完全没有有效证据时以退出码 1 标记。

同一输出目录复用已采集的页面及已验证的模型结果，Qovia 增加页数时从已保存的页之后继续。需要新一轮取样时使用新的输出目录。`--no-model` 可检查采集，`--snapshot` 可分析已有采集快照。下面的离线回放复用已有筛查与标签，无需调用采集或模型服务。

```sh
python3 voc_workflow.py --processed runs/taobao-voc-report-2026-11-30 \
  --out runs/voc-workflow-camera-replay --title '口袋云台相机 · 通用流程回放'
```

## DJI Osmo Pocket 3 精简复跑

```sh
python3 voc.py "DJI Osmo Pocket 3" --snapshot examples/pocket3.json --out runs/pocket3
open runs/pocket3/report.html
```

快照是 Codex 从零售评价和论坛自动查找后整理的本地交接文件，含短摘录、来源和语义标签。主题分母为相同来源下有实质标签的去重反馈。报告保存了采样方式、页面展示量和单品价格。这个例子用于验证系统链路，样本是定向挑选的。

## 本机直接读取评价页

```sh
python3 voc.py "商品名" --url 'https://example.com/product' --out runs/local
```

可重复使用 `--url`。采集器提取网页 JSON-LD 中的 Product 和 Review。搜索商品名匹配来源和各电商平台的专用评论分页仍需接入。缺少结构化内容或访问失败时报告会记录覆盖。自动识别同一型号在多个渠道的页面与跨渠道去重尚未实现。

为自动获取的评价设置 `VOC_LLM_ENDPOINT`（兼容 Chat Completions 的完整地址）、`VOC_LLM_MODEL` 和模型服务所需的 `VOC_LLM_KEY`。当前逐条调用并检查证据片段是否在原文中。跨评论统一主题和与你的盲测评估待验证。没有已标注评价时仍输出诊断报告，并以退出码 1 表示流程未获得可统计的标注结果。

每次运行使用独立的 `--out` 路径即可保留历史结果。同目录重跑会替换该次报告与数据库内容。

## 零售商评价页浏览器采集

本机安装 Chrome，使用 Node.js 和 Playwright。

```sh
npm install --no-save --no-package-lock playwright
node collect_reviews.mjs --url 'https://www.amazon.com/product-reviews/B0CG19FGQ5' \
  --product 'DJI Osmo Pocket 3 Creator Combo' --out runs/amazon-pocket3 --pages 10 --headed
```

脚本使用网页上的下一页控件，等待新的评论正文，以评价 ID 去重（缺失时按正文）。JSON 快照保存每页新增数量、评价正文、可读取的星级和日期，以及停止原因。至少有两页各产生新增评价时才返回成功；失败时也会保留诊断快照。B&H 可直接传评价页 URL。页面选择器需随站点页面更新维护。

Best Buy 美国站可传单一 SKU 的评价页。快照还保留实际显示的评价区间、已验证购买和激励评价标记。部分评价日期是网页显示的相对时间。

```sh
node collect_reviews.mjs \
  --url 'https://www.bestbuy.com/site/reviews/dji-osmo-pocket-3-3-axis-stabilized-4k-handheld-camera-with-rotatable-touchscreen-gray/6560933' \
  --product 'DJI Osmo Pocket 3' --out runs/bestbuy-pocket3 --pages 50 --headed
```

乐天日本可以直接读取商品评价页，默认覆盖 Pocket 3、Pocket 4 和 Luna Ultra 的五个店铺商品链接。影石商城通过 Chrome 打开评价列表，保留每条评价的实际商品变体。

```sh
python3 collect_rakuten.py --out runs/rakuten-cameras
node collect_insta360.mjs --out runs/insta360-brand-ca
```

不同平台、站点和套装的评价分别保存。合并统计前按商品核对变体、分辨共享评价，并保留地区、评分分布及激励标记的可用性。

## 国内评价接口试采

`collect_qovia_reviews.py` 使用 [Qovia 的商品评价接口](https://www.qovia.ai/zh/use-cases/product-reviews/)。
将试用 Key 写入项目根目录已忽略的 `.env`，格式为 `QOVIA_KEY=...`，也可使用同名环境变量。脚本根据京东、淘宝或天猫商品链接选择接口。每次最多请求指定的页数，接口标记末页、出现错误或没有新增评价时提前停止。服务商可能按成功调用计费，可在输出的每页 `charged_usd` 查看实报金额。

```sh
python3 collect_qovia_reviews.py --url 'https://item.jd.com/100070499618.html' \
  --product 'DJI Osmo Pocket 3 标准版' --pages 2 --out runs/qovia-jd-pocket3
```

`snapshot.json` 可交给现有 VOC 分析流程。它保留页码、独立评价 ID、正文、追评、日期、评分或好中差级别、规格和用量，另记完全相同的正文数量。脚本以至少两页都取得新增评价为分页试验的成功条件。

### 淘宝与天猫分批采集

`collect_taobao_batch.py` 接收机型和一个或多个已核对的商品链接，通过 Qovia 逐页采集。每页更新输出目录中的 `snapshot.json`，用相同参数重跑可以从未完成的页继续。保留含产品体验词的评价，按评价 ID 和正文去重。`--dedicated` 只用于已经核对为单一机型的商品链接，用于识别「标准套装」等未在规格中重复机型名的评价。

```sh
python3 collect_taobao_batch.py pocket3 'https://detail.tmall.com/item.htm?id=744339596261' \
  --target 2000 --page-cap 150 --out runs/taobao-pocket3
```
