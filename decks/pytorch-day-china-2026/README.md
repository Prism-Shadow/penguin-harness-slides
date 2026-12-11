# RSI with LlamaFactory: Autonomous Qwen3.8 Post-Training on Domain Tasks

English. 16 slides with 20 minutes of timed speaker notes. Presenter: **Yaowei Zheng**.

[中文逐页大纲](docs/slide-outline.md) · [English slide outline](docs/slide-outline.en.md) · [Event details](https://pytorch.org/event/pytorch-day-china-2026/)

Download **PyTorch-Day-China-2026.pptx** for the conference or its PDF for submission. The PenguinHarness edition uses the project template and follows the same talk.

LlamaFactory and PenguinHarness each begin with an engineering problem, show the architecture and work through an example. The domain-routing experiment begins on slide 12. Qwen3.8 is the post-training target. The public reference run uses Qwen3.5-0.8B, with 85.0% validation answering accuracy, 70.7% held-out test answering accuracy and 17.4% lower test answering-model cost than always using hy4. [Router Lab evidence](https://github.com/Prism-Shadow/penguin-harness-llm-dev/tree/bb0bb92fc061e81d1dac98d77bf16aaa70c373fb/router-lab)

## Speaker timing

| Slides | Time | Subject |
| --- | --- | --- |
| 1–5 | 0:00–5:45 | LlamaFactory architecture, QLoRA, Web UI and CLI, Qwen4 and HyperParallel |
| 6–10 | 5:45–11:25 | File-centered agent management, caching, RSI and custom apps |
| 11 | 11:25–12:15 | Open-source projects and integrations |
| 12–16 | 12:15–20:00 | Routing task, data preparation, autonomous trials, results and resource use |

## Source notes

The architecture figure is from the [LlamaFactory paper, Figure 1](https://aclanthology.org/2024.acl-demos.38.pdf#page=3). The [hardware table](https://github.com/hiyouga/LlamaFactory/blob/6f0ec85c4aca070985c00aaf9f4984f6d84bc759/README.md#hardware-requirement) lists 16 GB for 2-bit and 24 GB for 4-bit QLoRA on a 30B model.

The [training log](https://github.com/Prism-Shadow/penguin-harness-llm-dev/blob/bb0bb92fc061e81d1dac98d77bf16aaa70c373fb/router-lab/results/predictions/s-lora16/trainer_log.jsonl) records 4 min 14 s. The GPU capacity was 32 GB. Across 6,000 labeling calls, the [answer records](https://github.com/Prism-Shadow/penguin-harness-llm-dev/blob/bb0bb92fc061e81d1dac98d77bf16aaa70c373fb/router-lab/data/answers.jsonl) contain 1,454,496 prompt tokens and 8,533,156 completion tokens. The separate [workbench learning-rate comparison](https://github.com/Prism-Shadow/penguin-harness-llm-dev/blob/bb0bb92fc061e81d1dac98d77bf16aaa70c373fb/router-lab/manual/src/slides/en/a-retrain-compare.json) took 14 minutes.

The public release omits training-split answering accuracy, whole-pipeline elapsed time, peak VRAM and total orchestration-agent token use. Each slide's notes identify its metric and source.

Edit both [conference and branded editions](.) together. The [original conference master](../../templates/pytorch-day-china-2026/official.pptx) remains available for new editions.
