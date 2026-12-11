# PyTorch Day China 2026 v0.6.0

Both English editions have 30 slides and 20 minutes of timed notes. Yaowei Zheng presents as LlamaFactory Maintainer, PrismShadow CTO.

The PenguinHarness section opens with code review and an operations queue. The file-editing architecture follows an agent change into the runtime. The tool comparison shows the published catalog of each harness. The self-improvement section starts with a question and follows the optimizer and parallel evaluators through the [official workflow](https://penguin.ooo/#self-evolution). Two bar charts compare tasks solved and total cost. The workbench example shows how hot reload handles a change to one plugin.

Slide 22 combines GitHub star history and open-source metrics with platform documentation from OpenAI, AMD, NVIDIA and AWS. The experiment follows two held-out requests through the router, shows a real labeled training example and compares learning rates at fixed rank and epoch count.

The closing results distinguish the rank-64 learning-rate sweep from the published rank-16 reference run. The test answering bill fell from CNY 14.76 to CNY 12.20, and correct answers fell from 217 to 212 out of 300. The resource table separates training time, GPU capacity, labeling usage and a separately timed workbench search. [Router Lab results](https://github.com/Prism-Shadow/penguin-harness-llm-dev/blob/bb0bb92fc061e81d1dac98d77bf16aaa70c373fb/router-lab/results/main.md)
