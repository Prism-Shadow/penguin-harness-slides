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

## Edit the projected slide

Let the viewer’s task determine the caption. On the workbench slide, “Position a text box” names the action and the selection handles show what moves. Drop the extra “Presenton · canvas editor” line. Put the product name, version and source link in the speaker notes. A hypothetical support case can open with the proposed refund rule itself. Identify it as hypothetical in the notes. For a metric slide, put the count and unit together and move supplementary contributor counts or source commentary into the notes.

At presentation size, read the title, look at the visual and read each line around it. Keep labels that identify an actor, operation, comparison, unit, estimate or condition that changes how a result should be read. Cut labels that only announce an example, describe the kind of graphic, or repeat a heading. Close the gap left by each deletion. Repeat this pass for each edition and its exported PDF.

Keep release status, links to the full talk, and download, copy or edit controls on the archive website. Apply this to editable previews as well as the distributed PowerPoint and PDF. The community slide may carry the project links and QR codes requested by the speaker.

Fix the title, body origin, and folio to the same guides on content slides. When a section compares two implementations, keep each implementation in the same column and use the same color on the overview, architecture and benchmark pages. Move the pieces of a diagram together so its internal relationships survive alignment.

## Draw the scene in the approved Q-style

Use the support-policy illustration on slide 16 of the [PyTorch Day deck](../../../decks/pytorch-day-china-2026/) as the character reference. Draw compact, two- to three-head-tall figures with rounded silhouettes, dark navy outlines and simple faces. Show emotion through the eyebrows, mouth and pose. Use a white background with mint, lavender and small coral accents. Give the character one legible action and only the props needed to recognize it. For instance, the engineer edits one instruction between a successful receipt check and a failed billing case.

Use this style across illustrated people and personified objects. For a software method, draw the actual components and label what crosses each boundary. For evidence, use an English UI crop showing the action, an editable chart or a table with the measured values. Keep enough UI chrome to recognize the tool and put its source in the notes.

For talks covering both projects, finish each project’s three capabilities before starting the joint experiment. In the experiment, name the actual model, dataset split and run behind each number. Keep a teaching example or separate parameter sweep identifiable throughout the story.

Use the same page sequence in the English deck, branded edition and both nested-list outlines. Preserve one outline leaf per slide. Check the exported PDF at presentation size and exercise links and QR codes in the release artifact. The repository’s [publishing guide](../../../CONTRIBUTING.md) describes the existing checks and release commands.
