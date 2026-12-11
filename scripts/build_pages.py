"""Build localized, static slide outlines. Run with --out dist/pages."""
from __future__ import annotations

import argparse
from dataclasses import dataclass
from datetime import date
from html import escape
import json
import os
from pathlib import Path
import posixpath
import re
import shutil
import sys
from urllib.parse import quote
from xml.etree import ElementTree
from zipfile import BadZipFile, ZipFile

from catalog import ID, PPT, contained_file

ROOT = Path(__file__).resolve().parents[1]
ASSETS = Path(__file__).resolve().parent / "site_assets"
LANGUAGES = {"zh": "zh-CN", "en": "en"}
COPY = {
    "en": {
        "library": "Presentation outlines", "date": "Date", "event": "Event", "talk": "Presentation",
        "release": "Released", "count": "{n} slides", "index_count": "{n} presentations",
        "contents": "Contents", "unknown": "Date unconfirmed", "switch": "Language",
        "edit": "Edit outline on GitHub", "skip": "Skip to content",
    },
    "zh": {
        "library": "演讲大纲", "date": "日期", "event": "会议 / 场合", "talk": "演讲标题",
        "release": "发布", "count": "{n} 页", "index_count": "共 {n} 份演讲",
        "contents": "章节目录", "unknown": "日期待定", "switch": "语言",
        "edit": "在 GitHub 编辑大纲", "skip": "跳到正文",
    },
}


@dataclass
class Deck:
    key: str
    title: dict
    event: dict
    date: str
    date_type: str
    groups: list
    count: int
    sources: dict


def load_json(path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError) as error:
        raise ValueError(f"{path}: {error}") from error


def bilingual(value, location):
    if not isinstance(value, dict):
        raise ValueError(f"{location}: expected an object with en and zh text")
    for lang in LANGUAGES:
        if not isinstance(value.get(lang), str) or not value[lang].strip():
            raise ValueError(f"{location}.{lang}: add a non-empty translation")
    return {lang: value[lang].strip() for lang in LANGUAGES}


def read_source_count(folder):
    spec = load_json(folder / "deck.json")
    counts = {}
    for edition in spec["editions"]:
        path = contained_file(folder, edition["file"])
        with ZipFile(path) as package:
            presentation = ElementTree.fromstring(package.read("ppt/presentation.xml"))
        ids = presentation.findall(f"{PPT}sldIdLst/{PPT}sldId")
        counts[edition["file"]] = len(ids)
    if not counts or 0 in counts.values() or len(set(counts.values())) != 1:
        raise ValueError(f"{folder}/deck.json: editions need a matching, nonzero slide count; got {counts}")
    return next(iter(counts.values()))


def read_markdown(path):
    """Read the two editable constructs and report invalid records at their source."""
    title = None
    groups = []
    stack = []
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        line = line.strip()
        if not line:
            continue
        location = f"{path}:{number}"
        heading = re.fullmatch(r"(#{1,4})\s+(.+)", line)
        if heading:
            level = len(heading[1])
            text = heading[2].strip()
            if level == 1:
                if title is not None:
                    raise ValueError(f"{location}: use one H1 presentation title")
                title = text
                continue
            if title is None or level > len(stack) + 2:
                raise ValueError(f"{location}: add the missing parent heading before this heading")
            group = {"title": text, "children": []}
            stack = stack[:level - 2]
            (stack[-1]["children"] if stack else groups).append(group)
            stack.append(group)
            continue
        leaf = re.fullmatch(r"-\s+\*\*(\d+)\.\s+(.+?)\*\*\s+—\s+(.+)", line)
        if leaf and stack:
            stack[-1]["children"].append({"slide": int(leaf[1]), "title": leaf[2], "summary": leaf[3]})
        elif title is None or stack or line.startswith(("#", "-", "*")):
            raise ValueError(f"{location}: use an H2–H4 group or '- **01. Page title** — Summary'")
        # An introductory speaker, date, or duration line may follow the H1.
    if title is None or not groups:
        raise ValueError(f"{path}: expected an H1 presentation title followed by H2 groups")
    return title, groups


def pair_nodes(zh, en, location):
    if len(zh) != len(en):
        raise ValueError(f"{location}: Chinese and English outlines have different numbers of children")
    result = []
    for i, (left, right) in enumerate(zip(zh, en), 1):
        place = f"{location} / item {i}"
        if ("slide" in left) != ("slide" in right) or left.get("slide") != right.get("slide"):
            raise ValueError(f"{place}: Chinese and English headings or slide numbers do not match")
        node = {"title": {"zh": left["title"], "en": right["title"]}}
        if "slide" in left:
            node.update(slide=left["slide"], summary={"zh": left["summary"], "en": right["summary"]})
        else:
            node["children"] = pair_nodes(left["children"], right["children"], place)
        result.append(node)
    return result


def read_deck(folder):
    if not ID.fullmatch(folder.name):
        raise ValueError(f"{folder}: invalid deck ID")
    path = folder / "outline.json"
    content = load_json(path)
    sources = {}
    if "sources" in content:
        names = bilingual(content["sources"], f"{path}.sources")
        titles, trees = {}, {}
        for lang, name in names.items():
            source = contained_file(folder, name)
            if source.suffix != ".md":
                raise ValueError(f"{source}: expected a Markdown source")
            titles[lang], trees[lang] = read_markdown(source)
            sources[lang] = source.relative_to(folder.resolve()).as_posix()
        content["title"] = titles
        content["groups"] = pair_nodes(trees["zh"], trees["en"], f"{folder}: {names['zh']} + {names['en']}")
    count = read_source_count(folder)
    pages = []

    def group(node, location):
        if not isinstance(node, dict) or "slide" in node:
            raise ValueError(f"{location}: expected a group with a title and children")
        name = bilingual(node.get("title"), f"{location}.title")
        rows = node.get("children")
        if not isinstance(rows, list) or not rows:
            raise ValueError(f"{location}.children: a group needs at least one slide or subgroup")
        first = len(pages) + 1
        children = []
        for i, row in enumerate(rows):
            field = f"{location}.children[{i}]"
            if isinstance(row, dict) and "slide" in row:
                expected = len(pages) + 1
                if "children" in row or type(row["slide"]) is not int or row["slide"] != expected:
                    raise ValueError(f"{field}: expected leaf for slide {expected}, got slide {row['slide']!r}")
                title = bilingual(row.get("title"), f"{field}.title")
                summary = bilingual(row.get("summary"), f"{field}.summary")
                children.append({"slide": expected, "title": title, "summary": summary})
                pages.append(expected)
            else:
                children.append(group(row, field))
        return {"title": name, "children": children, "first": first, "last": len(pages)}

    if not isinstance(content.get("groups"), list) or not content["groups"]:
        raise ValueError(f"{path}.groups: expected at least one top-level group")
    groups = [group(row, f"{path}.groups[{i}]") for i, row in enumerate(content["groups"])]
    if len(pages) != count:
        raise ValueError(f"{path}: found {len(pages)} leaves for {count} source slides; update the outline")
    when = content.get("date")
    if when != "":
        if not isinstance(when, str) or not re.fullmatch(r"\d{4}-\d\d(?:-\d\d)?", when):
            raise ValueError(f"{path}.date: expected YYYY-MM-DD, YYYY-MM or an empty string")
        try:
            date.fromisoformat(when if len(when) == 10 else when + "-01")
        except ValueError as error:
            raise ValueError(f"{path}.date: invalid calendar date {when!r}") from error
    if content.get("date_type") not in ("event", "release"):
        raise ValueError(f"{path}.date_type: expected event or release")
    return Deck(folder.name, bilingual(content.get("title"), f"{path}.title"),
                bilingual(content.get("event"), f"{path}.event"), when, content["date_type"], groups, count, sources)


def page_path(lang, deck=None):
    path = Path("en") if lang == "en" else Path()
    if deck:
        path = path / "decks" / deck.key
    return path / "index.html"


def relative(source, target):
    return posixpath.relpath(target.as_posix(), source.parent.as_posix())


def date_html(deck, lang):
    if not deck.date:
        return escape(COPY[lang]["unknown"])
    return f'<time datetime="{deck.date}">{deck.date}</time>'


def date_note(deck, lang):
    if deck.date_type == "release" and deck.date:
        return f'<small class="date-type">{COPY[lang]["release"]}</small>'
    return ""


def number_range(group):
    first, last = group["first"], group["last"]
    return f"{first:02d}–{last:02d}" if first != last else f"{first:02d}"


def index_content(decks, lang):
    copy = COPY[lang]
    rows = []
    for deck in decks:
        href = relative(page_path(lang), page_path(lang, deck))
        rows.append(f'''
<tr>
<td class="date">{date_html(deck, lang)}{date_note(deck, lang)}</td>
<td class="event">{escape(deck.event[lang])}</td>
<td class="talk"><a href="{href}">{escape(deck.title[lang])}<span class="next" aria-hidden="true">↗</span></a>
<span class="slide-count">{copy['count'].format(n=deck.count)}</span></td>
</tr>''')
    return f'''
<main id="main" class="shell index">
<div class="index-heading"><h1>{copy['library']}</h1><p>{copy['index_count'].format(n=len(decks))}</p></div>
<table><thead><tr><th scope="col">{copy['date']}</th><th scope="col">{copy['event']}</th>
<th scope="col">{copy['talk']}</th></tr></thead><tbody>{''.join(rows)}</tbody></table>
</main>'''


def render_group(group, lang, depth, anchor):
    heading = min(depth + 2, 6)
    items = []
    for i, node in enumerate(group["children"]):
        if "children" in node:
            items.append(render_group(node, lang, depth + 1, f"{anchor}-{i + 1}"))
            continue
        n = node["slide"]
        label = f"Slide {n}" if lang == "en" else f"第 {n} 页"
        leaf_heading = min(heading + 1, 6)
        items.append(f'''
<article class="slide" id="slide-{n}">
<a class="page-no" href="#slide-{n}" aria-label="{label}">{n:02d}</a>
<div><h{leaf_heading}>{escape(node["title"][lang])}</h{leaf_heading}>
<p>{escape(node["summary"][lang])}</p></div></article>''')
    return f'''
<details class="group" id="{anchor}" open><summary>
<h{heading}><span class="caret" aria-hidden="true"></span>{escape(group["title"][lang])}</h{heading}>
<span class="range">{number_range(group)}</span></summary>
<div class="children">{''.join(items)}</div></details>'''


def outline_content(deck, lang, repository):
    copy = COPY[lang]
    sections = []
    navigation = []
    for i, group in enumerate(deck.groups, start=1):
        anchor = f"section-{i}"
        navigation.append(f'<li><a href="#{anchor}"><span>{escape(group["title"][lang])}</span>'
                          f'<span class="range">{number_range(group)}</span></a></li>')
        sections.append(render_group(group, lang, 0, anchor))
    back = relative(page_path(lang, deck), page_path(lang))
    edit = ""
    if lang in deck.sources:
        url = f"https://github.com/{repository}/edit/main/decks/{deck.key}/{quote(deck.sources[lang])}"
        edit = f'<a class="edit" href="{escape(url)}">{copy["edit"]} ↗</a>'
    return f'''
<main id="main" class="shell">
<header class="talk-header"><a href="{back}" class="back">← {copy['library']}</a>
<h1>{escape(deck.title[lang])}</h1>
<p class="metadata"><span>{escape(deck.event[lang])}</span>
<span class="date">{date_html(deck, lang)} {date_note(deck, lang)}</span>
<span>{copy['count'].format(n=deck.count)}</span>{edit}</p></header>
<div class="outline">
<nav class="contents" aria-label="{copy['contents']}"><strong>{copy['contents']}</strong><ul>{''.join(navigation)}</ul></nav>
<div class="chapters">{''.join(sections)}</div></div></main>'''


def html_page(lang, deck, content):
    copy = COPY[lang]
    page = page_path(lang, deck)
    assets = Path("assets")
    logo = "penguinharness.png"
    links = []
    alternates = []
    for code, locale in LANGUAGES.items():
        url = relative(page, page_path(code, deck))
        alternates.append(f'<link rel="alternate" hreflang="{locale}" href="{url}">')
        selected = ' aria-current="page"' if code == lang else ""
        links.append(f'<a class="language" lang="{locale}" hreflang="{locale}" href="{url}"{selected}>'
                     f'{"中文" if code == "zh" else "English"}</a>')
    label = f"{deck.title[lang] if deck else copy['library']} · PenguinHarness"
    return f'''<!doctype html>
<html lang="{LANGUAGES[lang]}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{escape(label)}</title>{''.join(alternates)}
<link rel="stylesheet" href="{relative(page, assets / 'site.css')}">
<script src="{relative(page, assets / 'site.js')}" defer></script></head>
<body><a class="skip" href="#main">{copy['skip']}</a>
<div class="topbar"><div class="shell bar-inner">
<a href="{relative(page, page_path(lang))}" class="brand"><img src="{relative(page, assets / logo)}" alt="PenguinHarness"></a>
<nav class="languages" aria-label="{copy['switch']}">{''.join(links)}</nav></div></div>
{content}
</body></html>
'''


def build(root, out, repository="Prism-Shadow/penguin-harness-slides"):
    if not re.fullmatch(r"[A-Za-z0-9-]+/[A-Za-z0-9_.-]+", repository):
        raise ValueError(f"Expected --repository OWNER/NAME, got {repository!r}")
    folder = root.resolve() / "decks"
    if not folder.is_dir():
        raise ValueError(f"{folder}: missing deck directory")
    decks = []
    for project in sorted(folder.iterdir()):
        if not project.is_dir():
            continue
        if not (project / "deck.json").is_file():
            raise ValueError(f"{project}/deck.json: register the presentation before building its outline")
        decks.append(read_deck(project))
    if not decks:
        raise ValueError(f"{folder}: no registered slide projects")
    decks.sort(key=lambda d: d.date, reverse=True)
    if out.exists() and any(out.iterdir()):
        raise ValueError(f"{out}: choose an empty output directory to avoid publishing unrelated files")
    assets = out / "assets"
    assets.mkdir(parents=True, exist_ok=True)
    for name in ("site.css", "site.js", "penguinharness.png"):
        shutil.copyfile(ASSETS / name, assets / name)
    for lang in LANGUAGES:
        index = out / page_path(lang)
        index.parent.mkdir(parents=True, exist_ok=True)
        index.write_text(html_page(lang, None, index_content(decks, lang)), encoding="utf-8")
        for deck in decks:
            detail = out / page_path(lang, deck)
            detail.parent.mkdir(parents=True, exist_ok=True)
            detail.write_text(html_page(lang, deck, outline_content(deck, lang, repository)), encoding="utf-8")
    (out / ".nojekyll").touch()
    print(f"{len(decks)} presentations, {sum(d.count for d in decks)} slides, two languages -> {out}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT, help="Presentation repository")
    parser.add_argument("--repository", default=os.getenv("GITHUB_REPOSITORY", "Prism-Shadow/penguin-harness-slides"),
                        help="GitHub OWNER/NAME for Markdown editing links")
    parser.add_argument("--out", type=Path, required=True, help="New or empty static-site directory")
    args = parser.parse_args()
    try:
        build(args.root, args.out, args.repository)
    except (OSError, ValueError, KeyError, TypeError, ElementTree.ParseError, BadZipFile) as error:
        sys.exit(f"Outline build failed: {error}")
