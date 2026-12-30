# Adding or releasing a deck

Follow the [speaker approval rules](AGENTS.md) for every language and edition. Ask the speaker for the exact title of each changed or new slide before editing. For public talks only, store the SHA-256 of each confirmed UTF-8 title in `public-talk-title-digests.json`. Update only the entries confirmed by the speaker. Preserve whitespace and use null for text-free artwork. Keep private drafts, titles and release metadata out of this repository.

Ascend Open Source 2026 and PyTorch Day China 2026 are read-only archives. To reuse a talk, copy the material into a new deck directory and give it a new ID. Keep the archived editions, supporting files and their original URLs intact. The catalog checks each file against the SHA-256 digests in [archives.json](archives.json).

For technical talks, use the [technical-talk-story skill](.agents/skills/technical-talk-story/SKILL.md) to connect a concrete problem, the software architecture and an observed result. Its [conference examples](.agents/skills/technical-talk-story/references/conference-patterns.md) cover narrative, wording and diagram choices. The [review guide](.agents/skills/technical-talk-story/references/review.md) explains which checks need a rendered presentation. See the [PenguinHarness review](decks/penguinharness/docs/talk-review.zh.md) and [regression tests](tests/test_technical_talk.py) for a worked example.

1. Upload the original reusable PowerPoint to `templates/<template-id>/`. Keep the template separate from the completed presentation.
2. Create `decks/<deck-id>/` for the talk or customer audience. A deck ID uses lowercase letters, digits and hyphens. Create the finished slide edition in PowerPoint from its master and save the editable file in that directory. For several templates, author one edition per template. Keep all typography, diagrams, citations and presenter notes in the editable file.
3. Add a deck.json as below, a README for the audience and source materials, and RELEASE.md with notes for the release. Each edition names the template it uses. The publisher packages all declared editions, their templates and checksums, and renders a PDF for each finished PPTX.
4. Run the validation and build commands below. Open the exported slides, check the sources and confirm that the notes match the presentation. Update the README catalog when you add a new talk.

```json
{
  "title": "Example talk",
  "editions": [
    {"file": "Example.pptx", "template": "example/master.pptx"}
  ]
}
```

```sh
python3 scripts/catalog.py check
python3 scripts/catalog.py build example-talk --out dist/example-preview
# Include PDFs when LibreOffice Impress is installed
python3 scripts/catalog.py build example-talk --pdf --out dist/example-with-pdf
```

## Publish a deck from main

Keep each presentation in its own deck directory and increment only its own version. Update the deck's RELEASE.md and catalog entry before merging. Include only the intended deck, its template and the supporting files in the reviewed change.

1. Open a pull request against `main`. Wait for the required checks, merge it and verify the merged revision.
2. Fetch the remote branch and inspect the exact commit you intend to release. For a squash merge, use the resulting commit on `main`.
3. Tag that commit and push the deck tag. Pushing a tag alone does not update the default branch.

```sh
git fetch origin main
revision=$(git rev-parse origin/main)
git show --stat "$revision"
# Confirm that this is the reviewed revision before tagging.
tag=deck/example-talk/v0.1.0
git tag "$tag" "$revision" && git push origin "refs/tags/$tag"
```

Before reporting success, verify that the GitHub Release is published and its files match the reviewed build. Check that the remote branch contains the tagged revision, even if other changes have landed since publication.

```sh
git fetch origin main --tags
git merge-base --is-ancestor "$tag^{commit}" origin/main
```

If a release was tagged first, integrate the missing commits into `main` and verify the files there. Preserve the published tag and any unrelated working changes.

The release workflow checks out that tag, builds the named deck and publishes the PPTX, PDF, original template files and SHA256SUMS. A manual workflow run can retry the same tag. A published release stays fixed. Use a new patch tag to ship a correction. CI validates manifests on pull requests and main.

## Publish a bilingual outline

Each talk has one outline per language, shared by its template editions. Start with the [PyTorch Day metadata](decks/pytorch-day-china-2026/outline.json) and its [中文](decks/pytorch-day-china-2026/docs/slide-outline.md) and [English](decks/pytorch-day-china-2026/docs/slide-outline.en.md) Markdown sources. In `outline.json`, record the event date and conference or occasion in both languages. For a general introduction, use its release date and set `date_type` to `release`.

Write the outline as a single Markdown bullet list. Start with the talk title. Put a standalone slide directly under the title and group related slides under a shared topic. Indent two spaces per level. Each numbered leaf corresponds to one PowerPoint slide. Its title should state the problem, mechanism or measured result in a short line that makes sense on its own. The website keeps every section open. Readers can open the slide notes for a second, fully expanded view that adds one summary to each slide. Both views use the same page anchors. Readers can copy a title or the full nested outline. The pencil beside a title opens its source file for editing; Markdown-based outlines link to the corresponding line in the selected language. Match the nesting and page numbers across languages.

```md
- Example talk
  - Model training
    - Memory efficiency
      - **01. How much GPU memory does fine-tuning need?** — Compare the memory required for the two quantization settings.
    - **02. What changes in training?** — Identify the trainable matrices.
```

For editions with `match_outline_titles` in `deck.json`, edit the corresponding native PowerPoint title and the outline title together. The Ascend edition uses its Chinese outline. The validator reports the first mismatched slide number and both titles.

The landing page lists talks by date. Search matches talk and slide text, including summaries, and filters the list without expanding any chapters. Each talk opens on its outline. Switch to slide notes to read the summaries. Both views preserve slide anchors when changing language.

To feature a reusable image, save a public PNG under `scripts/site_assets/gallery/` and add a `gallery` list to the source deck’s `outline.json`. Each entry names the image, the slide it came from and a bilingual caption. For example,

```json
{"image": "exchange.png", "slide": 2, "title": {"zh": "碎杯换货", "en": "A broken mug"}}
```

When a slide changes, update its image and page number together. The builder checks the page, filename and captions and copies only registered images. The gallery links each image to its localized notes. The gallery has its own page at `/gallery/`, `/zh/gallery/` and `/en/gallery/`. Use the arrow keys to browse images in the full-size preview.

The list shows the date, event, slide count and talk title. Download links inside the talk follow the validated PPTX paths in `deck.json`, with the first edition shown as the primary download.

The root catalog and unprefixed deck URLs select a language using the reader’s saved choice or browser language. Share URLs beginning with `/zh/` or `/en/` for a specific language. Append `#slide-2` to link to page two.

Preview the catalog with `python3 scripts/build_pages.py --out dist/outlines-preview` using a new or empty output folder. Open its `index.html` locally. When you commit an outline to `main`, GitHub Actions checks the outline against the PowerPoint page count and republishes the site. You can also open a talk on the site and use its edit link to change the corresponding Markdown file on GitHub.
