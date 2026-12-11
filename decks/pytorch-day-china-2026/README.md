# RSI with LlamaFactory: Autonomous Qwen3.8 Post-Training on Domain Tasks

English. 30 slides with 20 minutes of timed speaker notes. Presenter: **Yaowei Zheng**, LlamaFactory Maintainer, PrismShadow CTO.

[中文逐页大纲](docs/slide-outline.md) · [English slide outline](docs/slide-outline.en.md) · [Event details](https://pytorch.org/event/pytorch-day-china-2026/)

Download **PyTorch-Day-China-2026.pptx** for the conference or its PDF for submission. The PenguinHarness edition uses the project template and follows the same talk.

LlamaFactory and PenguinHarness each begin with an engineering problem, show the architecture and work through an example. The domain-routing experiment begins on slide 23. Qwen3.8 is the post-training target. The public reference run uses Qwen3.5-0.8B, with 85.0% validation answering accuracy, 70.7% held-out test answering accuracy and 17.4% lower test answering-model cost than always using hy4. [Router Lab evidence](https://github.com/Prism-Shadow/penguin-harness-llm-dev/tree/bb0bb92fc061e81d1dac98d77bf16aaa70c373fb/router-lab)

## Speaker timing

| Slides | Time | Subject |
| --- | --- | --- |
| 1–2 | 0:00–1:00 | Why general models and agents need domain tuning |
| 3–12 | 1:00–7:10 | LlamaFactory: a unified interface, memory efficiency, ease of use, then HyperParallel and Qwen4 |
| 13–21 | 7:10–12:40 | PenguinHarness: a shared runtime, agent self-improvement and a personal OS |
| 22 | 12:40–13:40 | Open-source reach, contributors and public platform examples |
| 23–29 | 13:40–19:35 | Routing objective, environment, dataset, autonomous trials, measured outcomes and resource use |
| 30 | 19:35–20:00 | PenguinHarness and Awesome RSI homepages, LlamaFactory and the community QR code |

## Source notes

Slide 4 redraws the data, model and training interfaces as an editable diagram based on the [LlamaFactory paper](https://aclanthology.org/2024.acl-demos.38/). The [hardware table](https://github.com/hiyouga/LlamaFactory/blob/6f0ec85c4aca070985c00aaf9f4984f6d84bc759/README.md#hardware-requirement) provides the full-tuning estimates across model sizes and the 16 GB estimate for 2-bit QLoRA on a 30B model.

Slide 7 traces a Llama-style decoder and enlarges the query projection to show the trainable adapter. [LLaMA](https://arxiv.org/abs/2302.13971) · [LoRA](https://arxiv.org/abs/2106.09685) · [QLoRA](https://arxiv.org/abs/2305.14314)

Slide 16 illustrates a manual prompt change that fixes one case and introduces a regression in another. Slide 17 follows the optimizer and parallel evaluators through the [official self-evolution workbench](https://penguin.ooo/#self-evolution) and names the methods available to install. Slide 18 compares complete stacks on the [15-task benchmark](https://github.com/Prism-Shadow/penguin-harness/blob/2306e538311dbc24abc4b1b516a18d13f2f8fcd8/packages/landing/src/lib/benchmark-data.ts).

Slide 5 graphs the reported mean training loss over steps 1–5 and 26–30. Slide 11 pairs an example coding-agent instruction with a [recorded CLI smoke run](data/cli-smoke-run.json).

LlamaFactory's public Qwen4 recipes include native full SFT and LoRA on Ascend. The matched 16-device comparison ran BF16 full SFT for 30 steps, with TP and EP disabled for that model. [Qwen4 model integration](https://github.com/hiyouga/LlamaFactory/pull/11064) · [HyperParallel comparison](https://github.com/hiyouga/LlamaFactory/pull/11083)

Slide 22 combines project reach with four published platform examples. The [GitHub star series](data/github-stars.csv) reconstructs counts from the star dates of users still starring each repository at the December 12, 2026 snapshot (Shanghai time). The dates in the CSV are UTC. Older counts exclude users who had removed their stars before the snapshot.

The project-reported figures in the talk are 3M+ downloads, 500+ supported models, 13,000+ community-trained models and a No. 1 daily GitHub Trending appearance. Platform sources include the OpenAI gpt-oss resource list, an AMD ROCm notebook, the NVIDIA RTX AI Toolkit and an AWS SageMaker HyperPod case study. [OpenAI](https://github.com/openai/gpt-oss/blob/main/awesome-gpt-oss.md) · [AMD](https://github.com/ROCm/gpuaidev/blob/main/docs/notebooks/fine_tune/llama_factory_llama3.ipynb) · [NVIDIA](https://github.com/NVIDIA/RTX-AI-Toolkit) · [AWS](https://aws.amazon.com/blogs/machine-learning/how-apoidea-group-enhances-visual-information-extraction-from-banking-documents-with-multimodal-models-using-llama-factory-on-amazon-sagemaker-hyperpod/)

Slide 25 pairs a data preparation prompt with a [real training example](https://github.com/Prism-Shadow/penguin-harness-llm-dev/blob/bb0bb92fc061e81d1dac98d77bf16aaa70c373fb/router-lab/data/llamafactory/router_train.json#L668-L673). Slide 26 uses the [three-epoch, rank-64 research sweep](https://github.com/Prism-Shadow/penguin-harness-llm-dev/blob/bb0bb92fc061e81d1dac98d77bf16aaa70c373fb/router-lab/results/sweep.md) to compare three learning rates. Slides 27–28 report checkpoint selection and the held-out answering bill for the separate rank-16 reference run.

The [training log](https://github.com/Prism-Shadow/penguin-harness-llm-dev/blob/bb0bb92fc061e81d1dac98d77bf16aaa70c373fb/router-lab/results/predictions/s-lora16/trainer_log.jsonl) records 4 min 14 s. The GPU capacity was 32 GB. Across 6,000 labeling calls, the [answer records](https://github.com/Prism-Shadow/penguin-harness-llm-dev/blob/bb0bb92fc061e81d1dac98d77bf16aaa70c373fb/router-lab/data/answers.jsonl) contain 1,454,496 prompt tokens and 8,533,156 completion tokens. The separate [workbench learning-rate comparison](https://github.com/Prism-Shadow/penguin-harness-llm-dev/blob/bb0bb92fc061e81d1dac98d77bf16aaa70c373fb/router-lab/manual/src/slides/en/a-retrain-compare.json) took 14 minutes.

The public release omits training-split answering accuracy, whole-pipeline elapsed time, peak VRAM and total orchestration-agent token use. Each slide's notes identify its metric and source.

Edit both [conference and branded editions](.) together. The [original conference master](../../templates/pytorch-day-china-2026/official.pptx) remains available for new editions.
