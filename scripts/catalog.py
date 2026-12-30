"""Package one slide project and its registered templates for a GitHub release."""
import argparse
import hashlib
import json
import os
import posixpath
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from zipfile import ZipFile

from markdown_outline import read_markdown

ROOT = Path(__file__).resolve().parents[1]
DECKS = ROOT / "decks"
ARCHIVED = json.loads((ROOT / "archives.json").read_text(encoding="utf-8"))
TEMPLATES = ROOT / "templates"
ID = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
VERSION = r"(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)"
TAG = re.compile(rf"deck/({ID.pattern})/v({VERSION})")
PPT = "{http://schemas.openxmlformats.org/presentationml/2006/main}"
DRAWING = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
REL = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"


def check_archive(folder):
    """Check the complete talk, including notes, evidence and all template editions."""
    expected = ARCHIVED.get(folder.name)
    if expected is None:
        return
    if folder.is_symlink() or not folder.is_dir():
        raise ValueError(f"Missing or redirected archive: {folder.name}")
    actual = {}
    for file in folder.rglob("*"):
        if file.is_symlink():
            raise ValueError(f"Unexpected symlink in archive: {file}")
        if file.is_file() and file.name != ".DS_Store" and not file.name.startswith("~$"):
            actual[file.relative_to(folder).as_posix()] = hashlib.sha256(file.read_bytes()).hexdigest()
    changed = sorted(k for k in actual.keys() | expected.keys() if actual.get(k) != expected.get(k))
    if changed:
        raise ValueError(f"Archived talk {folder.name} is read-only. Create a new talk for changes to {changed}")


def contained_file(parent, relative):
    path = (parent / relative).resolve()
    if not path.is_relative_to(parent.resolve()) or not path.is_file():
        raise ValueError(f"Missing file or path outside {parent.name}: {relative}")
    return path


def inspect_pptx(file):
    with ZipFile(file) as package:
        if package.testzip() is not None:
            raise ValueError(f"Damaged PowerPoint: {file.name}")
        data = ET.fromstring(package.read("ppt/presentation.xml"))
        slides = data.find(f"{PPT}sldIdLst")
        if slides is None or len(slides) == 0:
            raise ValueError(f"Empty presentation: {file.name}")
        size = data.find(f"{PPT}sldSz")
        return (int(size.get("cx")), int(size.get("cy")))


def internal_targets(package, part, kind):
    """Resolve internal relationships relative to their owning OOXML part."""
    base, name = posixpath.split(part)
    rels = ET.fromstring(package.read(posixpath.join(base, "_rels", name + ".rels")))
    return {
        rel.get("Id"): posixpath.normpath(posixpath.join("/", base, rel.get("Target"))).lstrip("/")
        for rel in rels if rel.get("Type", "").endswith("/" + kind)
        and rel.get("TargetMode") != "External" and rel.get("Target")
    }


def slide_parts(package):
    manifest = ET.fromstring(package.read("ppt/presentation.xml"))
    targets = internal_targets(package, "ppt/presentation.xml", "slide")
    for page, slide_id in enumerate(manifest.findall(f"{PPT}sldIdLst/{PPT}sldId"), 1):
        part = targets.get(slide_id.get(f"{REL}id"))
        if not part:
            raise ValueError(f"{package.filename}, slide {page}: missing slide relationship")
        yield part


def presentation_titles(source):
    with ZipFile(source) as package:
        for page, part in enumerate(slide_parts(package), 1):
            slide = ET.fromstring(package.read(part))
            titles = []
            # The conference templates use custom text boxes and artwork-only bookends.
            aiht = source.name == "AIHT2027-LlamaFactory-RSI.zh-CN.pptx"
            musa = source.name == "LlamaFactory-RSI-MUSA-2026.pptx"
            custom = []
            for shape in slide.iter(f"{PPT}sp"):
                props = shape.find(f"{PPT}nvSpPr/{PPT}cNvPr")
                ph = shape.find(f"{PPT}nvSpPr/{PPT}nvPr/{PPT}ph")
                name = props.get("name", "") if props is not None else ""
                named = name == "Title" or (aiht and name == "AIHT-title")
                if musa and page == 2 and name == "矩形 1":
                    named = True
                if aiht and name.startswith("NEW-"):
                    custom.append("".join(shape.itertext()))
                placeholder = ph is not None and ph.get("type") in {"title", "ctrTitle"}
                if named or placeholder:
                    # Line/paragraph breaks are layout choices. Preserve all authored spaces.
                    titles.append("".join(node.text or "" for node in shape.findall(
                        f"{PPT}txBody/{DRAWING}p/*/{DRAWING}t")))
            if not titles and custom:
                # In the redrawn examples the first custom text box is the heading.
                titles = custom[:1]
            if musa and page in (1, 36) and not titles and not slide.findall(f".//{DRAWING}t"):
                yield None
                continue
            if len(titles) != 1:
                raise ValueError(f"{source.name}, slide {page}: expected one native title, found {len(titles)}")
            yield titles[0]


def outline_leaves(nodes):
    for node in nodes:
        if "slide" in node:
            yield node["slide"], node["title"]
        else:
            yield from outline_leaves(node["children"])


def check_title_baseline(label, expected, actual):
    if len(actual) != len(expected):
        raise ValueError(f"{label}: slide count changed ({len(expected)} to {len(actual)}). Confirm each new slide with the speaker.")
    for number, (before, after) in enumerate(zip(expected, actual), 1):
        digest = hashlib.sha256(after.encode("utf-8")).hexdigest() if after is not None else None
        if before != digest:
            raise ValueError(f"{label}, slide {number}: title changed, ask the speaker for the exact wording")


def check_title_source(folder, edition):
    # Keep older outline captions and actual slide titles independent when they differ.
    if folder.parent.resolve() == DECKS.resolve() and folder.name not in ARCHIVED:
        baseline = json.loads((ROOT / "public-talk-title-digests.json").read_text()).get(folder.name)
        if not baseline or edition["file"] not in baseline["pptx"]:
            raise ValueError(f"{folder.name}: confirm all page titles before adding a new edition")
        names = json.loads((folder / "outline.json").read_text())["sources"]
        for lang, expected in baseline["outline"].items():
            tree = read_markdown(contained_file(folder, names[lang]))
            check_title_baseline(f"{folder.name}/{lang}", expected,
                                 [title for _, title in outline_leaves(tree["children"])])
        source = contained_file(folder, edition["file"])
        check_title_baseline(source.name, baseline["pptx"][source.name], list(presentation_titles(source)))
    language = edition.get("match_outline_titles")
    if language is None:
        return
    sources = json.loads((folder / "outline.json").read_text(encoding="utf-8"))["sources"]
    if language not in sources:
        raise ValueError(f"{folder.name}: missing outline for title language {language!r}")
    outline = contained_file(folder, sources[language])
    source = contained_file(folder, edition["file"])
    root = read_markdown(outline)
    title = root["title"]
    leaves = iter(outline_leaves(root["children"]))
    for page, actual in enumerate(presentation_titles(source), 1):
        leaf = next(leaves, None)
        if leaf is None:
            raise ValueError(f"{outline}: missing title for slide {page}")
        number, expected = leaf
        if number != page:
            raise ValueError(f"{outline}: expected slide {page}, found slide {number}")
        if actual != expected:
            raise ValueError(f"{source.name}, slide {page}: PPTX {actual!r} != {outline.name} {expected!r}")
        if page == 1 and actual != title:
            raise ValueError(f"{source.name}, slide 1: PPTX {actual!r} != outline heading {title!r}")
    extra = next(leaves, None)
    if extra is not None:
        raise ValueError(f"{outline}: slide {extra[0]} has no corresponding PowerPoint slide")


def manifest(key):
    if not ID.fullmatch(key):
        raise ValueError("Deck IDs use lowercase letters, digits and hyphens.")
    spec = json.loads(contained_file(DECKS, f"{key}/deck.json").read_text())
    if not spec.get("title") or not spec.get("editions"):
        raise ValueError(f"Incomplete manifest: {key}")
    return spec


def validate(key):
    if key in ARCHIVED:
        check_archive(DECKS / key)
    spec = manifest(key)
    outputs = set()
    for edition in spec["editions"]:
        template = contained_file(TEMPLATES, edition["template"])
        if template.suffix.lower() != ".pptx":
            raise ValueError(f"Expected a PPTX template: {template}")
        size = inspect_pptx(template)
        if spec.get("builder") == "investor":
            continue
        source = contained_file(DECKS / key, edition["file"])
        if source.suffix.lower() != ".pptx" or inspect_pptx(source) != size:
            raise ValueError(f"Template dimensions do not match {source.name}")
        if source.name in outputs:
            raise ValueError(f"Duplicate edition: {source.name}")
        check_title_source(DECKS / key, edition)
        outputs.add(source.name)
    return spec


def build(key, out, pdf):
    spec = validate(key)
    # Each invocation writes a new, isolated release directory.
    out.mkdir(parents=True, exist_ok=True)
    if any(out.iterdir()):
        raise ValueError(f"Choose an empty output directory: {out}")
    with tempfile.TemporaryDirectory(dir=out.parent) as scratch:
        stage = Path(scratch)
        if spec.get("builder") == "investor":
            command = [sys.executable, str(DECKS / key / "scripts/render.py"), "--out", str(stage)]
            subprocess.run(command if pdf else command + ["--pptx-only"], check=True)
        else:
            for edition in spec["editions"]:
                source = contained_file(DECKS / key, edition["file"])
                shutil.copyfile(source, stage / source.name)
                if pdf:
                    profile = (stage / "office-profile").resolve().as_uri()
                    subprocess.run([os.getenv("OFFICE", "libreoffice"), f"-env:UserInstallation={profile}",
                                    "--headless", "--convert-to", "pdf", "--outdir", str(stage),
                                    str(source)], check=True)
                    if not (stage / source.with_suffix(".pdf").name).is_file():
                        raise RuntimeError(f"PDF export failed: {source.name}")
        assets = [file for file in stage.iterdir() if file.is_file() and file.suffix in (".pptx", ".pdf")]
        for edition in spec["editions"]:
            template = contained_file(TEMPLATES, edition["template"])
            target = stage / f"template-{template.parent.name}-{template.name}"
            if target not in assets:
                shutil.copyfile(template, target)
                assets.append(target)
        checksums = "".join(f"{hashlib.sha256(f.read_bytes()).hexdigest()}  {f.name}\n"
                            for f in sorted(assets))
        (stage / "SHA256SUMS").write_text(checksums)
        for file in [*assets, stage / "SHA256SUMS"]:
            shutil.copy2(file, out / file.name)
    print(f"{key}: {len(assets)} files plus checksums in {out}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    subs = parser.add_subparsers(dest="command", required=True)
    subs.add_parser("check")
    package = subs.add_parser("build")
    package.add_argument("deck")
    package.add_argument("--out", required=True, type=Path)
    package.add_argument("--pdf", action="store_true")
    tag = subs.add_parser("resolve-tag")
    tag.add_argument("tag")
    args = parser.parse_args()
    if args.command == "check":
        registered = {entry.parent.name for entry in DECKS.glob("*/deck.json")}
        for key in sorted(registered | ARCHIVED.keys()):
            validate(key)
            print(key)
    elif args.command == "build":
        build(args.deck, args.out, args.pdf)
    else:
        match = TAG.fullmatch(args.tag)
        if not match:
            parser.error("Expected deck/<deck-id>/vMAJOR.MINOR.PATCH")
        validate(match[1])
        print(match[1])


if __name__ == "__main__":
    main()
