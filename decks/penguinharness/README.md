# PenguinHarness: Agent 应用的统一自进化底座

[中文讲稿与可编辑幻灯片](PenguinHarness.pptx) · [中文大纲](docs/slide-outline.md) · [English outline](docs/slide-outline.en.md) · [逐页评审](docs/talk-review.zh.md)

面向开发者与产品团队的通用技术分享。全程约 20 分钟，短讲可用第 1–6、11–18、28、30 页。第 3、7、11、22 页使用同一份可点击的目录，蓝色标出当前部分。每页备注包含讲述提示和适用的资料链接。

| 页码 | 讲述重点 |
| --- | --- |
| 1–2 | 为什么做开源产品要从用户的痛点出发 |
| 3–6 | 从一张换货工单看模型、工具与验收的分工 |
| 7–10 | LlamaFactory 的训练接口、显存估算和 [CPU 试跑记录](../pytorch-day-china-2026/data/cli-smoke-run.json) |
| 11–14 | 让不同业务共享执行环境，按需接入外部服务 |
| 15–18 | 用两张假设的工单设计回归测试，再看独立的 [15 项数据分析任务对照](https://github.com/Prism-Shadow/penguin-harness/blob/2306e538311dbc24abc4b1b516a18d13f2f8fcd8/packages/landing/src/lib/benchmark-data.ts) |
| 19–21 | 应用工作台的交互、更新与安装 |
| 22–29 | [Router Lab](https://github.com/Prism-Shadow/penguin-harness-llm-dev/tree/bb0bb92fc061e81d1dac98d77bf16aaa70c373fb/router-lab) 的数据、训练、回答费用与正确率 |
| 30 | 开发与社区入口 |

演讲沿用 [PyTorch Day](../pytorch-day-china-2026/) 的技术主线，以及[昇腾版](../ascend-open-source-2026/)的品牌母版、插画、界面和部分技术图。第 18 页比较完整系统，模型和 Harness 均有变化。第 26 页的学习率对照采用秩 64，第 27–28 页的检查点和测试费用来自独立的秩 16 参考训练。第 29 页分开列出标注、训练与搜索开销。
