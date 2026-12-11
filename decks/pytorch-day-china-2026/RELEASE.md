# PyTorch Day China 2026 v0.5.0

English conference and PenguinHarness editions. The 31-slide talk has 20 minutes of timed speaker notes. **Yaowei Zheng**, LlamaFactory Maintainer, PrismShadow CTO.

Slide 7 follows a Llama-style decoder into causal attention and the query projection. The diagram shows frozen quantized weights alongside the trainable low-rank update. Slide 16 reproduces the original Optimizer Agent and Evaluator Agents workflow from the [PenguinHarness workbench](https://penguin.ooo/#self-evolution). Slide 17 shows how the score determines which agent revision survives. Slide 18 shows tasks solved and total cost for three deployed stacks on the same 15 tasks.

The model training section includes a VRAM budget comparison. The routing experiment shows the decisions for all 300 held-out questions alongside the cost and accuracy trade-off. The public reference run uses Qwen3.5-0.8B. Both template editions are available in PowerPoint and PDF.
