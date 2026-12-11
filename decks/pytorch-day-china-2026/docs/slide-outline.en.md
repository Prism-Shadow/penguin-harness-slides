# RSI with LlamaFactory: Autonomous Qwen3.8 Post-Training on Domain Tasks

PyTorch Day China 2026 · 2026-12-12 · Yaowei Zheng · 20 minutes

## Opening · 0:00–0:25

- **01. RSI with LlamaFactory: Autonomous Qwen3.8 Post-Training on Domain Tasks** — Yaowei Zheng opens with two engineering questions. How can a team add a new model without rewriting its trainer, and how can it build a new agent without rewriting its runtime?

## LlamaFactory · 0:25–5:45

### One trainer across models, methods and hardware

- **02. How can one trainer support hundreds of models?** — Trace Figure 1 of the LlamaFactory paper from the Model Loader and Data Worker to the Trainer. Model-specific adapter placement, dataset alignment and device execution each have their own interface, so supervised fine-tuning and preference training can reuse them.

### Memory and usability

- **03. How does a 30B model fit on one GPU?** — In a Transformer attention projection, QLoRA freezes the quantized base weights and trains two small LoRA matrices. LlamaFactory estimates 16 GB for a 30B model at 2-bit precision and 24 GB at 4-bit precision.

- **04. Two ways to start the same training job** — A researcher chooses a model and dataset in LlamaBoard without writing code. Given a natural-language request, an agent prepares the data, writes a YAML recipe, launches the same job through the CLI and reads its logs.

### Recent integrations

- **05. Qwen4 and HyperParallel in LlamaFactory** — Qwen4-35B-A3B uses the existing supervised fine-tuning path, and the merged HyperParallel FSDP2 integration shards model state across devices. Further work covers tensor and expert parallelism.

## PenguinHarness · 5:45–11:25

### One runtime for many agents

- **06. How can one harness run different agents?** — A coding agent and an operations agent share one execution loop. Each agent can inspect and edit files that define its model, instructions and tools, then extend its capabilities through MCP, Skills or the CLI.

- **07. A smaller toolset reduces repeated input** — Seven built-in tools cover common file and shell operations. Loading extra tools on demand keeps requests short, and a stable prompt prefix can reduce repeated input costs when the provider serves a cache hit.

### Tuning and evaluating agents

- **08. Different agents propose and evaluate each change** — An optimizer proposes a change to a prompt, skill or tool, a target agent runs the same tasks, and an evaluator scores the outputs before a snapshot is accepted. Over 20 recursive self-improvement algorithms share this workflow, including OPRO, APE and ACE.

- **09. What does a better agent cost?** — On GDPevo, few-shot skill evolution raised held-out accuracy on a fixed DeepSeek setup from 43.58% to 48.79%. In a separate 15-task comparison, PenguinHarness with DeepSeek solved 10 tasks for $0.55, and Codex with GPT-5.5 solved 8 for $19.41.

### Custom agent applications

- **10. A personal OS for agent applications** — The presentation editor and the LlamaFactory training workbench give users two different interfaces on the same runtime. A new workbench installs as a plugin and can update its interface in place through hot module replacement (HMR).

## The open-source community · 11:25–12:15

- **11. An open-source community around both projects** — The December 12, 2026 snapshot lists 76.5k stars and 294 contributors for LlamaFactory, and 3.75k stars and 39 contributors for PenguinHarness. NVIDIA, AMD, AWS and Alibaba Cloud publish tools, examples or guides that use LlamaFactory.

## Autonomous post-training on domain tasks · 12:15–20:00

### Routing objective and training workflow

- **12. When is a question worth a stronger model call?** — A small Qwen router estimates the risk that hy4-flash will answer incorrectly, sending higher-risk questions to hy4 with thinking. Qwen3.8 is the post-training target, and the publicly measured reference checkpoint is Qwen3.5-0.8B.

- **13. The agent runs the post-training workflow** — Given a prepared GPU environment, the agent builds error-risk labels from three flash answers per question, downloads the checkpoint and trains rank-16 LoRA for three epochs. It uses 800 questions for training, 200 for validation and 300 for the held-out test.

### What the trials showed

- **14. Why the agent kept the original learning rate** — In the published workbench trial, halving the learning rate to 5e−5 gave a validation loss of 0.1684 and doubling it to 2e−4 gave 0.1687. The original 1e−4 setting had the lowest loss at 0.1647, so the agent kept it.

- **15. Routing cut test answering cost by 17.4%** — The router sent 88 of 300 test questions to flash, cutting answering cost from CNY 14.76 to 12.20. Test accuracy was 70.7% versus 72.3% with hy4 on every question (212 versus 217 correct), and validation accuracy was 85.0% versus 86.0%.

- **16. What the public run recorded** — On one 32 GB GPU, 150 training steps including validation took 4 min 14 s. Labeling consumed 9.99M tokens across 6,000 calls, and the separate learning-rate trial took 14 min. Training-split answering accuracy, peak VRAM, end-to-end time and orchestration-agent tokens were not reported.
