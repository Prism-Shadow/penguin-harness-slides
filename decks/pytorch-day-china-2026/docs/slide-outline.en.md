# RSI with LlamaFactory: Autonomous Qwen3.8 Post-Training on Domain Tasks

PyTorch Day China 2026 · 2026-12-12 · Yaowei Zheng · 20 minutes

Opening 0:00–1:00 · LlamaFactory 1:00–7:10 · PenguinHarness 7:10–12:40 · Open source 12:40–13:40 · AutoResearch 13:40–19:35 · Closing 19:35–20:00

## Title slide

- **01. RSI with LlamaFactory: Autonomous Qwen3.8 Post-Training on Domain Tasks** — Yaowei Zheng presents LlamaFactory and PenguinHarness, two open-source projects for tuning models and the agents that operate them.

## The problem: models and agents need tuning, yet environments are hard to configure and algorithms are hard to reproduce

- **02. Domain tasks expose gaps in models and agents** — A model may miss a support team’s escalation rule and an agent may call the wrong tool, yet reproducing a fix requires the same examples, training environment, algorithm and evaluation criteria.

## LlamaFactory: unified, efficient and easy-to-use model fine-tuning

### One interface for models, algorithms and hardware

- **03. Custom training code breaks across combinations** — When model loading, data conversion and device execution share one training script, every new combination of model, tuning method and hardware introduces another path to test and maintain.

- **04. One training stack for 500+ models** — The Model Loader, Data Worker and Trainer separate model details and data formats from the training loop, so 500+ supported models can reuse methods such as SFT, DPO and ORPO and optimization options such as Adam, Muon and GaLore.

- **05. Qwen4 uses the same training interface** — Full fine-tuning and LoRA use the same recipe interface after Qwen4 is integrated, and the published Qwen4-35B-A3B supervised fine-tuning run demonstrates the Ascend path.

### Reducing memory use with quantization and LoRA

- **06. Why full fine-tuning runs out of memory** — Each trainable parameter needs space for its weight, gradient and optimizer state, and the training run also needs memory for the activations it will use in backpropagation.

- **07. Inside a Transformer with QLoRA** — A Transformer projection combines frozen quantized weights with a trainable low-rank update, while fused kernels can combine operations and reduce the temporary data moved through GPU memory.

- **08. A 30B model on a 16 GB GPU** — LlamaFactory’s hardware table estimates 16 GB for a 30B model with 2-bit QLoRA and 24 GB with 4-bit QLoRA, with actual needs depending on sequence length and microbatch size.

### Easier fine-tuning through a visual interface and CLI

- **09. The work before the first training step** — Before a first run, the user must match drivers and dependencies, format the dataset and choose compatible settings for the model, adapter and training method.

- **10. One Docker image, two ways to train** — The Docker image supplies the training environment, LlamaBoard lets a researcher configure and launch a run without code, and the CLI lets an agent rerun the saved recipe.

- **11. Vibe fine-tuning with a coding agent** — Given a request such as “fine-tune this model on our support examples,” a coding agent prepares the data, writes the recipe, launches training and reads the logs to identify the next change.

### Recent updates

- **12. Qwen4 and HyperParallel on Ascend** — HyperParallel adds FSDP2, with TP and EP integration under way and EP validated on Qwen3, while the reported 16-device Qwen4-35B-A3B run took 4.71 seconds per step versus 17.38 with native training, with TP and EP disabled in that run.

## PenguinHarness: a continuously evolving Harness OS

### A shared foundation for agent apps at lower cost

- **13. Every team needs a different agent** — A coding agent needs repositories and tests while an operations agent needs mail and messaging, yet both teams end up rebuilding the loop that selects a model, calls tools and records results.

- **14. An agent can edit its own harness** — A stable agent loop reads editable files for models, instructions and tools, so an agent can create a variant of itself or extend what it can do through Skills, CLI commands and MCP servers.

- **15. Connect your agent to enterprise tools** — An agent can generate a Skill or MCP connector for Gmail, Slack or Feishu on demand, while seven built-in tools and a reusable prompt prefix keep repeated calls smaller and eligible for caching.

### Easier agent tuning through self-improvement

- **16. Did that prompt change really help?** — Trying prompts and skills by hand takes repeated runs, and an apparent gain on a familiar example can disappear on new tasks unless candidates face the same evaluation.

- **17. One loop for 20+ RSI algorithms** — The optimizer proposes a change, the target agent runs it and the evaluator scores it across 20+ RSI algorithms, while the GDPevo paper shows how a multi-agent pipeline generates training and evaluation tasks.

- **18. What improved, and what did it cost?** — Few-shot skill evolution raised held-out GDPevo accuracy from 43.58% to 48.79% on a fixed DeepSeek stack, while in a separate 15-task comparison PenguinHarness with DeepSeek solved 10 for $0.55 and Codex with GPT-5.5 solved 8 for $19.41.

### A personal OS for building the apps you imagine

- **19. A chat box cannot serve every workflow** — Editing a slide calls for a canvas and reviewing a training run calls for curves and logs, yet delivering either through an SDK can mean building a new interface and wiring up the runtime again.

- **20. An installable workbench for each task** — PenguinHarness acts as a small OS for agents by isolating workbench plugins and hot-updating each interface in place, a design the project reports has supported more than 100 workbenches.

- **21. A slide editor and a training workbench** — The app store offers a presentation editor with a slide canvas and a LlamaFactory workbench with training controls, and users can build and install their own applications the same way.

## Open-source achievements

- **22. What the open-source community has built** — LlamaFactory reports 3M+ downloads, 500+ supported models, 13k+ community-trained models and a GitHub Trending number-one appearance, with 76.5k stars and 294 contributors compared with 3.75k stars and 39 contributors for PenguinHarness.

- **23. Where teams use LlamaFactory** — OpenAI lists a LlamaFactory fine-tuning example among its gpt-oss resources, alongside documented LlamaFactory tools, examples or guides from AMD ROCm, NVIDIA RTX, AWS SageMaker and Alibaba Cloud.

## An AutoResearch experiment in autonomous model post-training

### Training objective

- **24. When is a stronger model worth calling?** — The public experiment trains a Qwen3.5-0.8B router to send low-risk questions to hy4-flash and high-risk questions to hy4 with thinking, allowing the trade-off between answer quality and cost to be measured against always using hy4.

### Training workflow

#### Environment setup

- **25. Give the agent a GPU and a workbench** — In the workbench setup, DeepSeek V4.1 Flash drives the PenguinHarness agent, which can fetch models, call the LlamaFactory CLI and inspect results inside a pinned training container on one GPU.

#### Prepare and validate the dataset

- **26. Build the dataset from six public sources** — The agent draws questions from SuperGPQA, MMLU-Pro, MATH-500, AIME 2025, Big-Math and WebInstruct, grades three flash samples per question against verifiable answers, then uses 800 training, 200 validation and 300 held-out test items.

#### Train, validate, adjust and retrain

- **27. How the agent tested three learning rates** — In a workbench trial, the agent halved the baseline rate of 1e−4, saw validation loss rise from 0.1647 to 0.1684, then tried 2e−4 and saw 0.1687, so it kept the original setting.

#### Training results

- **28. Which training checkpoint did we keep?** — With rank-16 LoRA, a 1e−4 learning rate and three epochs, the published run ended at step 150 with training-interval loss 0.1547 and validation loss 0.1633, and selected the checkpoint from step 125.

- **29. Routing cut test answering cost by 17.4%** — Sending 88 of 300 test questions to flash cut answering cost from CNY 14.76 to 12.20 and correct answers from 217 to 212 (72.3% to 70.7%), with validation accuracy at 85.0% versus 86.0% for always using hy4.

- **30. What one run consumed** — The trainer took 4 min 14 s including validation on one 32 GB GPU, 6,000 labeling calls used 9.99M tokens and the separate learning-rate trials took 14 min, while peak memory, total elapsed time and agent token use were unreported.

## Closing slide

- **31. Build RSI infrastructure with us** — Explore the LlamaFactory and PenguinHarness GitHub projects or scan the PenguinHarness WeChat group QR code to share a training recipe, contribute an evaluation task or discuss a new agent application.
