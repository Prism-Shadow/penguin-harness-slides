"""Package one slide project and its registered templates for a GitHub release."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
DECKS = ROOT / "decks"
TEMPLATES = ROOT / "templates"
ID = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
VERSION = r"(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)"
TAG = re.compile(rf"deck/({ID.pattern})/v({VERSION})")
PPT = "{http://schemas.openxmlformats.org/presentationml/2006/main}"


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


def manifest(key):
    if not ID.fullmatch(key):
        raise ValueError("Deck IDs use lowercase letters, digits and hyphens.")
    spec = json.loads(contained_file(DECKS, f"{key}/deck.json").read_text())
    if not spec.get("title") or not spec.get("editions"):
        raise ValueError(f"Incomplete manifest: {key}")
    return spec


def validate(key):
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
        for entry in sorted(DECKS.glob("*/deck.json")):
            validate(entry.parent.name)
            print(entry.parent.name)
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
