---
name: technical-talk-story
description: Plan or revise a LlamaFactory or PenguinHarness conference talk in this repository. Use when a product section needs a technical narrative, a program architecture diagram, and evidence the audience can inspect.
---

# Build a technical talk around a task

For each product capability, outline three beats in the speaker’s order. Write down the concrete task, the component that changes how it is done, and the observation that would show it worked. In the PyTorch Day talk each beat gets one slide. Adapt the pacing to the event and preserve the event master and the speaker’s approved figures.

| Beat | What the audience should learn | Choose a visual that carries the explanation |
| --- | --- | --- |
| Motivation | Who has the problem? Which action is difficult or unreliable? | Show one recognisable moment. A code diff and a support queue can make the needs of two teams immediately legible. A short illustrated case works when the problem happens before a UI opens. |
| Method | Which part of the system changes the outcome? | Draw the implementation boundaries. Name the file, interface, runtime or evaluator. Label arrows with what crosses a boundary. Include a feedback or fallback path when it explains the behavior. |
| Result | What happened for a specific input, and against which baseline? | Show an actual output, a current English UI crop, a measured training curve, or an editable comparison. State the denominator, units, configuration and trade-off that govern the claim. |

Carry the same example from problem to method to result when the evidence permits. For example, begin with a skill edit that fixes one support ticket and breaks another. Follow the edit through the optimizer and independent evaluators. Use a paired before/after run to measure the effect of the edit. If the available benchmark changes both the model and the harness, identify the two stacks and present that comparison as a separate result.

Choose the visual before writing the paragraph. An architecture diagram should let a reader trace one invocation. A result chart should let them find the baseline and outcome without reading the speaker notes. Put source details, version pins and deeper caveats in the notes. Keep estimates visibly marked and distinguish an illustrative prompt from a recorded one. When the speaker chooses a character style, carry it across the illustrated scenarios. In this deck, the customer, engineer and compact GPU use the same chibi vocabulary. For a real UI, capture the needed action at a legible zoom, retain enough chrome to identify the tool and cite its source.

For talks covering both projects, finish each project’s three capabilities before starting the joint experiment. In the experiment, name the actual model, dataset split and run behind each number. Keep a teaching example or separate parameter sweep identifiable throughout the story.

Use the same page sequence in the English deck, branded edition and both nested-list outlines. Preserve one outline leaf per slide. Check the exported PDF at presentation size and exercise links and QR codes in the release artifact. The repository’s [publishing guide](../../../CONTRIBUTING.md) describes the existing checks and release commands.
