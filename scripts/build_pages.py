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
        "library": "Presentation library", "nav": "Slides", "release": "Released", "count": "{n} slides",
        "talks": "{n} talks", "unknown": "Date unconfirmed", "switch": "Language", "outline": "Slide outline",
        "jump": "Jump to slide", "download": "Download PPTX", "edit": "Edit outline", "skip": "Skip to content",
        "theme": "Appearance", "back": "All presentations", "sections": "Sections", "brand_edition": "Brand edition",
    },
    "zh": {
        "library": "演讲资料库", "nav": "演讲", "release": "发布", "count": "{n} 页",
        "talks": "{n} 场演讲", "unknown": "日期待定", "switch": "语言", "outline": "逐页大纲",
        "jump": "跳到指定页", "download": "下载 PPTX", "edit": "编辑大纲", "skip": "跳到正文",
        "theme": "切换外观", "back": "全部演讲", "sections": "章节导航", "brand_edition": "品牌版",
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
    editions: list[str]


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


def read_editions(folder):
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
    return list(counts), next(iter(counts.values()))


def read_markdown(path):
    """Read the two editable constructs and report invalid records at their source."""
    roots = []
    ancestors = []
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        location = f"{path}:{number}"
        item = re.fullmatch(r"( *)- (\S.*)", line.rstrip())
        if not item or len(item[1]) % 2:
            raise ValueError(f"{location}: use a '- ' list item, indented two spaces per level")
        depth = len(item[1]) // 2
        if depth > len(ancestors):
            raise ValueError(f"{location}: a list item must be exactly one level below its parent")
        ancestors = ancestors[:depth]
        text = item[2]
        if text.startswith("**"):
            leaf = re.fullmatch(r"\*\*(\d+)\. (.+?)\*\* — (.+)", text)
            if not leaf or depth < 2:
                raise ValueError(f"{location}: place '**01. Page title** — Summary' under a section")
            node = {"slide": int(leaf[1]), "title": leaf[2], "summary": leaf[3]}
        else:
            node = {"title": text, "children": []}
        (ancestors[-1]["children"] if ancestors else roots).append(node)
        if "children" in node:
            ancestors.append(node)
    if len(roots) != 1 or not roots[0].get("children"):
        raise ValueError(f"{path}: expected one presentation title with nested sections and slides")
    return roots[0]["title"], roots[0]["children"]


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
    editions, count = read_editions(folder)
    pages = []

    def group(node, location):
        if not isinstance(node, dict) or "slide" in node:
            raise ValueError(f"{location}: expected a group with a title and children")
        name = bilingual(node.get("title"), f"{location}.title")
        rows = node.get("children")
        if not isinstance(rows, list) or not rows:
            raise ValueError(f"{location}.children: a group needs at least one slide or subgroup")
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
        return {"title": name, "children": children}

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
                bilingual(content.get("event"), f"{path}.event"), when, content["date_type"], groups, count, sources, editions)


def page_path(lang, deck=None):
    path = Path(lang) if lang else Path()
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


def cover(deck, page):
    filename = f"{deck.key}.png"
    if (ASSETS / "covers" / filename).is_file():
        src = relative(page, Path("assets/covers") / filename)
        return f'<div class="cover"><img src="{src}" width="800" height="450" alt=""></div>'
    return ""


def index_content(decks, lang, route):
    copy = COPY[lang]
    page = page_path(route)
    rows = []
    for deck in decks:
        href = relative(page, page_path(lang, deck))
        rows.append(f'''
<li><a class="catalog-entry" href="{href}">
<span class="entry-date">{date_html(deck, lang)} {date_note(deck, lang)}</span>
{cover(deck, page)}
<div class="entry-info"><h2>{escape(deck.title[lang])}</h2>
<p class="entry-meta"><span>{escape(deck.event[lang])}</span>
<span aria-hidden="true">·</span> {copy['count'].format(n=deck.count)}</p></div>
<span class="entry-arrow" aria-hidden="true">→</span></a></li>''')
    return f'''
<main id="main" class="shell index" tabindex="-1"><div class="catalog-heading">
<h1>{copy['library']}</h1><span>{copy['talks'].format(n=len(decks))}</span></div>
<ul class="catalog">{"".join(rows)}</ul></main>'''


def render_group(group, lang, anchor):
    items = []
    for i, node in enumerate(group["children"], 1):
        if "children" in node:
            items.append(render_group(node, lang, f"{anchor}-{i}"))
        else:
            n = node["slide"]
            title = escape(node["title"][lang])
            summary = escape(node["summary"][lang])
            label = f"Slide {n}" if lang == "en" else f"第 {n} 页"
            items.append(f'<li class="slide" id="slide-{n}"><a href="#slide-{n}" aria-label="{label}: {title}">'
                         f'<span class="page-no">{n:02d}</span><span class="slide-title">{title}</span></a>'
                         f'<p>{summary}</p></li>')
    return (f'<li class="group" id="{anchor}"><strong class="group-heading">{escape(group["title"][lang])}</strong>'
            f'<ul id="items-{anchor}">{"".join(items)}</ul></li>')


def outline_content(deck, lang, repository, route):
    copy = COPY[lang]
    page = page_path(route, deck)
    sections = [render_group(group, lang, f"section-{i}") for i, group in enumerate(deck.groups, 1)]
    section_links = "".join(
        f'<li><a href="#section-{i}">{escape(group["title"][lang])}</a></li>'
        for i, group in enumerate(deck.groups, 1)
    )
    downloads = []
    for i, path in enumerate(deck.editions):
        url = f"https://raw.githubusercontent.com/{repository}/main/decks/{deck.key}/{quote(path)}"
        if i == 0:
            label = copy["download"]
        elif Path(path).stem == "PenguinHarness-edition":
            label = copy["brand_edition"] + " PPTX"
        else:
            label = escape(Path(path).stem.replace("-", " ")) + " PPTX"
        downloads.append(f'<a class="download" href="{url}" title="{escape(Path(path).name)}">'
                         f'<span aria-hidden="true">↓</span> {label}</a>')
    edit = ""
    if lang in deck.sources:
        url = f"https://github.com/{repository}/edit/main/decks/{deck.key}/{quote(deck.sources[lang])}"
        edit = f'<a class="edit" href="{escape(url)}">{copy["edit"]} ↗</a>'
    return f'''
<main id="main" class="shell reading" tabindex="-1">
<a class="breadcrumb" href="{relative(page, page_path(lang))}">← {copy["back"]}</a>
<header class="talk-header"><div class="talk-info">
<p class="event">{escape(deck.event[lang])}</p><h1>{escape(deck.title[lang])}</h1>
<p class="entry-meta"><span class="date">{date_html(deck, lang)} {date_note(deck, lang)}</span>
<span class="divider">·</span> {copy['count'].format(n=deck.count)}</p>
<div class="actions">{"".join(downloads)}{edit}</div></div>{cover(deck, page)}</header>
<div class="outline-bar"><h2>{copy["outline"]}</h2><form class="jump-form" hidden>
<label for="jump-page">{copy["jump"]}</label>
<input id="jump-page" class="jump" type="number" inputmode="numeric" min="1" max="{deck.count}" placeholder="1–{deck.count}" required>
<button type="submit" aria-label="{copy["jump"]}">→</button></form></div>
<div class="reader"><ul class="outline">{"".join(sections)}</ul>
<nav class="section-nav" aria-label="{copy['sections']}"><p>{copy['sections']}</p>
<ul>{section_links}</ul></nav></div></main>'''


def html_page(route, deck, content):
    lang = route or "zh"
    copy = COPY[lang]
    page = page_path(route, deck)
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
    default = relative(page, page_path(None, deck))
    alternates.append(f'<link rel="alternate" hreflang="x-default" href="{default}">')
    label = f"{deck.title[lang] if deck else copy['library']} · PenguinHarness"
    return f'''<!doctype html>
<html lang="{LANGUAGES[lang]}" data-language-route="{route or 'auto'}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{escape(label)}</title>{''.join(alternates)}
<link rel="stylesheet" href="{relative(page, assets / 'site.css')}">
<script src="{relative(page, assets / 'site.js')}"></script></head>
<body><a class="skip" href="#main">{copy['skip']}</a>
<header class="topbar"><div class="shell bar-inner">
<a href="{relative(page, page_path(lang))}" class="brand"><img src="{relative(page, assets / logo)}" alt="PenguinHarness"><span>{copy["nav"]}</span></a>
<nav class="languages" aria-label="{copy['switch']}">{''.join(links)}</nav>
<button type="button" class="theme" aria-label="{copy['theme']}" title="{copy['theme']}" hidden><span aria-hidden="true">◐</span></button></div></header>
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
    for deck in decks:
        image = ASSETS / "covers" / f"{deck.key}.png"
        if image.is_file():
            (assets / "covers").mkdir(exist_ok=True)
            shutil.copyfile(image, assets / "covers" / image.name)
    for route in (None, *LANGUAGES):
        lang = route or "zh"
        index = out / page_path(route)
        index.parent.mkdir(parents=True, exist_ok=True)
        index.write_text(html_page(route, None, index_content(decks, lang, route)), encoding="utf-8")
        for deck in decks:
            detail = out / page_path(route, deck)
            detail.parent.mkdir(parents=True, exist_ok=True)
            detail.write_text(html_page(route, deck, outline_content(deck, lang, repository, route)), encoding="utf-8")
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
