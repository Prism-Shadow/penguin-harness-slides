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

from catalog import ID, PPT, check_title_source, contained_file
from markdown_outline import read_markdown

ROOT = Path(__file__).resolve().parents[1]
ASSETS = Path(__file__).resolve().parent / "site_assets"
LANGUAGES = {"zh": "zh-CN", "en": "en"}
COPY = {
    "en": {
        "previous": "Previous image", "next": "Next image", "read": "Read outline",
        "short_search": "Search", "gallery": "Gallery", "framework": "Outline", "summaries": "Show summaries", "search": "Search talks and slides", "empty": "No matching slides", "save": "Download PNG", "close": "Close", "general": "Introductions", "events": "Conference talks",
        "library": "Talk archive", "talks": "{n} talks", "release": "released", "count": "{n} slides",
        "unknown": "Date unconfirmed", "switch": "Language", "jump": "Go to slide", "download": "PPTX",
        "edit": "Edit outline", "skip": "Skip to content", "theme": "Appearance", "notes": "Slide notes", "section": "Slides",
        "copy": "Copy title", "copy_outline": "Copy outline", "edit_title": "Edit title", "brand_edition": "Brand edition",
    },
    "zh": {
        "previous": "上一张", "next": "下一张", "read": "查看大纲",
        "short_search": "搜索", "gallery": "素材画廊", "framework": "演讲框架", "summaries": "显示摘要", "search": "搜索演讲和幻灯片", "empty": "没有匹配的幻灯片", "save": "下载 PNG", "close": "关闭", "general": "通用分享", "events": "会议演讲",
        "library": "演讲目录", "talks": "{n} 份演讲", "release": "发布", "count": "{n} 页",
        "unknown": "日期待定", "switch": "语言", "jump": "跳至页码", "download": "PPTX",
        "edit": "编辑大纲", "skip": "跳到正文", "theme": "切换外观", "notes": "逐页摘要", "section": "演讲",
        "copy": "复制标题", "copy_outline": "复制大纲", "edit_title": "编辑标题", "brand_edition": "品牌版",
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
    title_lines: dict
    gallery: list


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
        check_title_source(folder, edition)
        path = contained_file(folder, edition["file"])
        with ZipFile(path) as package:
            presentation = ElementTree.fromstring(package.read("ppt/presentation.xml"))
        ids = presentation.findall(f"{PPT}sldIdLst/{PPT}sldId")
        counts[edition["file"]] = len(ids)
    if not counts or 0 in counts.values() or len(set(counts.values())) != 1:
        raise ValueError(f"{folder}/deck.json: editions need a matching, nonzero slide count; got {counts}")
    return list(counts), next(iter(counts.values()))


def pair_nodes(zh, en, location):
    if len(zh) != len(en):
        raise ValueError(f"{location}: Chinese and English outlines have different numbers of children")
    result = []
    for i, (left, right) in enumerate(zip(zh, en), 1):
        place = f"{location} / item {i}"
        if ("slide" in left) != ("slide" in right) or left.get("slide") != right.get("slide"):
            raise ValueError(f"{place}: Chinese and English headings or slide numbers do not match")
        node = {"title": {"zh": left["title"], "en": right["title"]}}
        node["lines"] = {"zh": left["line"], "en": right["line"]}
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
    sources, title_lines = {}, {}
    if "sources" in content:
        names = bilingual(content["sources"], f"{path}.sources")
        titles, trees = {}, {}
        for lang, name in names.items():
            source = contained_file(folder, name)
            if source.suffix != ".md":
                raise ValueError(f"{source}: expected a Markdown source")
            tree = read_markdown(source)
            titles[lang], trees[lang], title_lines[lang] = tree["title"], tree["children"], tree["line"]
            sources[lang] = source.relative_to(folder.resolve()).as_posix()
        content["title"] = titles
        content["groups"] = pair_nodes(trees["zh"], trees["en"], f"{folder}: {names['zh']} + {names['en']}")
    editions, count = read_editions(folder)
    pages = []

    def read_node(node, location):
        if not isinstance(node, dict):
            raise ValueError(f"{location}: expected a group or a slide")
        title = bilingual(node.get("title"), f"{location}.title")
        result = {"title": title, "lines": node.get("lines", {}) if sources else {}}
        if "slide" in node:
            expected = len(pages) + 1
            if "children" in node or type(node["slide"]) is not int or node["slide"] != expected:
                raise ValueError(f"{location}: expected leaf for slide {expected}, got slide {node['slide']!r}")
            summary = bilingual(node.get("summary"), f"{location}.summary")
            pages.append(expected)
            return {**result, "slide": expected, "summary": summary}
        rows = node.get("children")
        if not isinstance(rows, list) or not rows:
            raise ValueError(f"{location}.children: a group needs at least one slide or subgroup")
        children = [read_node(row, f"{location}.children[{i}]") for i, row in enumerate(rows)]
        return {**result, "children": children}

    if not isinstance(content.get("groups"), list) or not content["groups"]:
        raise ValueError(f"{path}.groups: expected at least one group or slide")
    groups = [read_node(row, f"{path}.groups[{i}]") for i, row in enumerate(content["groups"])]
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
    gallery = []
    if not isinstance(content.get("gallery", []), list):
        raise ValueError(f"{path}: expected a list of gallery items")
    for item in content.get("gallery", []):
        if not isinstance(item, dict):
            raise ValueError(f"{path}: expected a gallery item")
        image, slide = item.get("image"), item.get("slide")
        if (not isinstance(image, str) or not re.fullmatch(r"[a-z0-9-]+\.png", image)
                or type(slide) is not int or slide not in pages):
            raise ValueError(f"{path}: invalid gallery image or slide: {item}")
        contained_file(ASSETS / "gallery", image)
        gallery.append((image, slide, bilingual(item.get("title"), f"{path}.gallery")))
    return Deck(folder.name, bilingual(content.get("title"), f"{path}.title"),
                bilingual(content.get("event"), f"{path}.event"), when, content["date_type"], groups, count, sources, editions, title_lines, gallery)


def page_path(lang, deck=None, notes=False):
    path = Path(lang) if lang else Path()
    if deck:
        path = path / "decks" / deck.key
        if notes:
            path = path / "notes"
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


def icon(name):
    return f'<svg class="icon" aria-hidden="true" focusable="false"><use href="#i-{name}"/></svg>'


# One inline sprite per document keeps the row controls usable offline and under subpaths.
ICONS = '''<svg xmlns="http://www.w3.org/2000/svg" class="icons" aria-hidden="true">
<symbol id="i-copy" viewBox="0 0 24 24"><g fill="none" stroke="currentColor" stroke-width="1.7" stroke-linejoin="round"><rect x="8" y="8" width="12.5" height="13" rx="2"/><path d="M15.5 5.5V5A2 2 0 0 0 13.5 3H5a2 2 0 0 0-2 2v8.5a2 2 0 0 0 2 2h.5"/></g></symbol>
<symbol id="i-edit" viewBox="0 0 24 24"><g fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="m4 20 4.5-1 12-12a1.6 1.6 0 0 0 0-2.3l-1.2-1.2a1.6 1.6 0 0 0-2.3 0l-12 12L4 20ZM15 6l3 3"/></g></symbol>
<symbol id="i-github" viewBox="0 0 16 16"><path fill="currentColor" d="M8 0C3.58 0 0 3.58 0 8c0 3.54 2.29 6.53 5.47 7.59.4.07.55-.17.55-.38 0-.19-.01-.82-.01-1.49-2.01.37-2.53-.49-2.69-.94-.09-.23-.48-.94-.82-1.13-.28-.15-.68-.52-.01-.53.63-.01 1.08.58 1.23.82.72 1.21 1.87.87 2.33.66.07-.52.28-.87.51-1.07-1.78-.2-3.64-.89-3.64-3.95 0-.87.31-1.59.82-2.15-.08-.2-.36-1.02.08-2.12 0 0 .67-.21 2.2.82A7.65 7.65 0 0 1 8 3.86c.68 0 1.36.09 2 .27 1.53-1.04 2.2-.82 2.2-.82.44 1.1.16 1.92.08 2.12.51.56.82 1.27.82 2.15 0 3.07-1.87 3.75-3.65 3.95.29.25.54.73.54 1.48 0 1.07-.01 1.93-.01 2.2 0 .21.15.46.55.38A8.013 8.013 0 0 0 16 8c0-4.42-3.58-8-8-8Z"/></symbol></svg>'''


def source_path(deck, lang):
    return f'main/decks/{deck.key}/{quote(deck.sources.get(lang, "outline.json"))}'


def title_tools(title_id, title, lang, edit_url=None, line=None):
    copy = COPY[lang]
    label = escape(f'{copy["copy"]} · {title}')
    button = (f'<button class="copy-title" type="button" hidden data-copy="{title_id}" '
              f'aria-label="{label}" title="{copy["copy"]}">{icon("copy")}</button>')
    if edit_url:
        label = escape(f'{copy["edit_title"]} · {title}')
        fragment = f'#L{line}' if line else ""
        button += (f'<a class="edit-title" href="{edit_url}{fragment}" aria-label="{label}" '
                   f'title="{copy["edit_title"]}">{icon("edit")}</a>')
    return f'<span class="title-tools">{button}</span>'


def leaves(node):
    if "slide" in node:
        yield node
    else:
        for child in node["children"]:
            yield from leaves(child)


def framework(deck, lang, page):
    href = relative(page, page_path(lang, deck))
    notes = relative(page, page_path(lang, deck, True))
    chapters = []
    for node in deck.groups:
        rows = list(leaves(node))
        start, end = rows[0]["slide"], rows[-1]["slide"]
        numbers = f"{start:02}" if start == end else f"{start:02}–{end:02}"
        slides = []
        for row in rows:
            n = row["slide"]
            slides.append(f'<li><a href="{href}#slide-{n}" data-notes="{notes}#slide-{n}">'
                          f'<b>{n:02}</b>{escape(row["title"][lang])}</a>'
                          f'<p>{escape(row["summary"][lang])}</p></li>')
        title = escape(node["title"][lang])
        if "slide" in node:
            chapters.append(f'<ul class="standalone">{"".join(slides)}</ul>')
        else:
            chapters.append(f'<details><summary><b>{numbers}</b>{title}</summary><ul>{"".join(slides)}</ul></details>')
    return '<div class="framework">' + "".join(chapters) + '</div>'


def gallery_content(decks, lang, page):
    copy = COPY[lang]
    figures = []
    for deck in decks:
        for image, slide, title in deck.gallery:
            src = relative(page, Path("assets/gallery") / image)
            href = relative(page, page_path(lang, deck, True))
            caption = escape(title[lang])
            figures.append(f'''<figure>
<a class="preview" href="{src}" aria-label="{caption}"><img loading="lazy" src="{src}" alt="{caption}"></a>
<figcaption><strong>{caption}</strong><a href="{href}#slide-{slide}">{copy['notes']} · {slide:02} ↗</a>
<a href="{src}" download>{copy['save']}</a></figcaption></figure>''')
    if not figures:
        return ""
    return f'''<section id="gallery"><h2>{copy["gallery"]}</h2><div class="gallery">{"".join(figures)}</div>
<dialog aria-label="{copy['gallery']}">
<form method="dialog"><button type="button" class="previous" aria-label="{copy['previous']}">←</button>
<output></output><button type="button" class="next" aria-label="{copy['next']}">→</button>
<button class="close" aria-label="{copy['close']}" autofocus>×</button></form>
<figure><img alt=""></figure></dialog></section>'''


def index_content(decks, lang, repository, route):
    copy = COPY[lang]
    page = page_path(route)
    rows, nav = [], []
    gallery = gallery_content(decks, lang, page)
    if gallery:
        nav.append(f'<a class="gallery-link" href="#gallery">{copy["gallery"]} <span>↓</span></a>')
    for kind, group in (("release", "general"), ("event", "events")):
        entries = [deck for deck in decks if deck.date_type == kind]
        if not entries:
            continue
        nav.append(f'<h2>{copy[group]}</h2>')
        for deck in entries:
            href = relative(page, page_path(lang, deck))
            notes = relative(page, page_path(lang, deck, True))
            cover = Path("covers") / f"{deck.key}.png"
            image = ""
            # The first slide's illustration can stand alone at mobile sizes.
            cover_art = next((name for name, slide, _ in deck.gallery if slide == 1), None)
            primary = ""
            if cover_art:
                src = relative(page, Path("assets/gallery") / cover_art)
                image = f'<img class="cover-art" src="{src}" alt="" width="160" height="160">'
                download = f"https://raw.githubusercontent.com/{repository}/main/decks/{deck.key}/{quote(deck.editions[0])}"
                primary = (f'<div class="quick-links"><a href="{href}" data-notes="{notes}">{copy["read"]} →</a>'
                           f'<a class="download" href="{download}">PPTX</a></div>')
            elif (ASSETS / cover).is_file():
                src = relative(page, Path("assets") / cover)
                image = f'<img class="cover" src="{src}" alt="" width="160" height="90">'
            title_id = f'title-{deck.key}'
            title = escape(deck.title[lang])
            if cover_art:
                title = title.replace(": ", ": <br>", 1)
            event = escape(deck.event[lang])
            edit_url = f'https://github.com/{repository}/edit/{source_path(deck, lang)}'
            actions = title_tools(title_id, deck.title[lang], lang, edit_url, deck.title_lines.get(lang))
            nav.append(f'<a href="#{deck.key}">{event}<span>{deck.count}</span></a>')
            rows.append(f'''<article id="{deck.key}">
<div class="entry">{image}<div class="entry-body">
<div class="metadata"><strong>{event}</strong><span>{date_html(deck, lang)}</span><span>{copy["count"].format(n=deck.count)}</span></div>
<div class="title-row"><h2><a class="entry-link" href="{href}" data-notes="{notes}"><span id="{title_id}">{title}</span></a></h2>{actions}</div>
{primary}</div></div>{framework(deck, lang, page)}</article>''')
    return f'''<div class="shell layout">
<nav class="rail" aria-label="{copy["library"]}"><a href="#main">{copy["library"]}</a>{"".join(nav)}</nav>
<main id="main" class="index" tabindex="-1">
<div class="index-heading"><h1>{copy["library"]}</h1><span>{copy["talks"].format(n=len(decks))}</span></div>
<div class="index-tools" hidden>
<input type="search" aria-label="{copy["search"]}" placeholder="{copy["short_search"]}   /" aria-keyshortcuts="/">
<button type="button" class="toggle" aria-pressed="false"><span class="switch"></span>{copy["summaries"]}</button>
</div>
<p class="empty" role="status" hidden>{copy["empty"]}</p>
{"".join(rows)}{gallery}</main></div>'''


def render_node(node, lang, anchor, notes, edit_url):
    title = node["title"][lang]
    title_id = f'title-{anchor}'
    actions = title_tools(title_id, title, lang, edit_url, node["lines"].get(lang))
    if "slide" in node:
        n = node["slide"]
        label = f"Slide {n}" if lang == "en" else f"第 {n} 页"
        note = f'<p class="summary">{escape(node["summary"][lang])}</p>' if notes else ""
        return (f'<li class="slide" id="slide-{n}"><div class="title-row">'
                f'<a class="slide-link page-no" id="{anchor}" href="#slide-{n}" aria-label="{label}">{n:02d}</a>'
                f'<span id="{title_id}" class="slide-title">{escape(title)}</span>{actions}</div>{note}</li>')
    children = "".join(render_node(row, lang, f"{anchor}-{i}", notes, edit_url) for i, row in enumerate(node["children"], 1))
    return (f'<li class="group" id="{anchor}"><div class="title-row">'
            f'<strong id="{title_id}" class="group-heading">{escape(title)}</strong>{actions}</div>'
            f'<ul id="items-{anchor}">{children}</ul></li>')


def render_outline(deck, lang, notes, edit_url):
    nodes = [render_node(node, lang, f"section-{i}", notes, edit_url) for i, node in enumerate(deck.groups, 1)]
    return f'<div id="outline" class="outline-layout"><ul class="outline">{"".join(nodes)}</ul></div>'


def outline_content(deck, lang, repository, route, notes=False):
    copy = COPY[lang]
    page = page_path(route, deck, notes)
    path = source_path(deck, lang)
    edit_url = f'https://github.com/{repository}/edit/{path}'
    nodes = render_outline(deck, lang, notes, edit_url)
    downloads = []
    for i, file in enumerate(deck.editions):
        url = f"https://raw.githubusercontent.com/{repository}/main/decks/{deck.key}/{quote(file)}"
        if i == 0:
            label = copy["download"]
        elif Path(file).stem == "PenguinHarness-edition":
            label = copy["brand_edition"] + " PPTX"
        else:
            label = escape(Path(file).stem.replace("-", " "))
        downloads.append(f'<a class="download" href="{url}" title="{escape(Path(file).name)}">{label}</a>')
    source_links = ""
    if lang in deck.sources:
        source_links = f'<footer class="source-links"><a href="https://github.com/{repository}/blob/{path}">Markdown</a></footer>'
    chapters = "".join(
        f'<a href="#section-{i}">{escape(node["title"][lang])}</a>'
        for i, node in enumerate(deck.groups, 1) if "children" in node
    )
    cover = Path("covers") / f"{deck.key}.png"
    thumbnail = ""
    if (ASSETS / cover).is_file():
        src = relative(page, Path("assets") / cover)
        thumbnail = f'<img class="toc-cover" src="{src}" alt="" width="192" height="108">'
    heading_tools = title_tools("talk-title", deck.title[lang], lang)
    return f'''
<div class="shell layout">
<nav class="rail" aria-label="{copy['framework']}"><a class="back" href="{relative(page, page_path(lang))}">{copy['library']}</a>
{thumbnail}<h2>{copy['framework']}</h2>{chapters}</nav>
<main id="main" class="reading" tabindex="-1">
<div class="metadata"><a class="back" href="{relative(page, page_path(lang))}">{copy['library']}</a>
<span>{escape(deck.event[lang])}</span><span>{date_html(deck, lang)} {date_note(deck, lang)}</span><span>{copy['count'].format(n=deck.count)}</span></div>
<div class="talk-heading title-row"><h1 id="talk-title">{escape(deck.title[lang])}</h1>{heading_tools}</div>
<div class="tools"><div class="links">{"".join(downloads)}
<a class="view-link" href="{relative(page, page_path(lang, deck, not notes))}" data-active="{int(notes)}"><span class="switch"></span>{copy["summaries"]}</a>
<button class="copy-outline" type="button" hidden>{icon("copy")}{copy["copy_outline"]}</button>
<a class="edit-outline" href="{edit_url}">{icon("edit")}{copy["edit"]}</a></div>
<form class="jump-form" hidden><label for="jump-page">{copy["jump"]}</label>
<input id="jump-page" class="jump" type="number" inputmode="numeric" min="1" max="{deck.count}" placeholder="1–{deck.count}" required>
<button type="submit" aria-label="{copy["jump"]}">→</button></form></div>
{nodes}{source_links}</main></div>'''


def html_page(route, deck, content, repository, notes=False):
    lang = route or "zh"
    copy = COPY[lang]
    page = page_path(route, deck, notes)
    assets = Path("assets")
    logo = "penguinharness.png"
    links = []
    alternates = []
    for code, locale in LANGUAGES.items():
        url = relative(page, page_path(code, deck, notes))
        alternates.append(f'<link rel="alternate" hreflang="{locale}" href="{url}">')
        selected = ' aria-current="page"' if code == lang else ""
        links.append(f'<a class="language" lang="{locale}" hreflang="{locale}" href="{url}"{selected}>'
                     f'{"中文" if code == "zh" else "English"}</a>')
    default = relative(page, page_path(None, deck, notes))
    alternates.append(f'<link rel="alternate" hreflang="x-default" href="{default}">')
    label = f"{deck.title[lang] if deck else copy['library']} · PenguinHarness"
    if notes:
        label = f'{copy["notes"]} · {label}'
    return f'''<!doctype html>
<html lang="{LANGUAGES[lang]}" data-language-route="{route or 'auto'}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{escape(label)}</title>{''.join(alternates)}
<link rel="stylesheet" href="{relative(page, assets / 'site.css')}">
<script src="{relative(page, assets / 'site.js')}"></script></head>
<body>{ICONS}<a class="skip" href="#main">{copy['skip']}</a>
<header class="topbar"><div class="shell bar-inner">
<a href="{relative(page, page_path(lang))}" class="brand" aria-label="PenguinHarness · {copy['library']}"><img src="{relative(page, assets / logo)}" alt="PenguinHarness"><span>{copy["section"]}</span></a>
<nav class="languages" aria-label="{copy['switch']}">{''.join(links)}</nav>
<button type="button" class="theme" aria-label="{copy['theme']}" title="{copy['theme']}" hidden><span aria-hidden="true">◐</span></button>
<a class="github-link" href="https://github.com/{repository}" aria-label="GitHub · {repository}" title="GitHub">{icon("github")}<span>GitHub</span></a></div></header>
{content}<div class="copy-notice" role="status" aria-live="polite"></div>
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
        for image, _, _ in deck.gallery:
            (assets / "gallery").mkdir(exist_ok=True)
            shutil.copyfile(ASSETS / "gallery" / image, assets / "gallery" / image)
        cover = Path("covers") / f"{deck.key}.png"
        if (ASSETS / cover).is_file():
            (assets / cover).parent.mkdir(exist_ok=True)
            shutil.copyfile(ASSETS / cover, assets / cover)
    for route in (None, *LANGUAGES):
        lang = route or "zh"
        index = out / page_path(route)
        index.parent.mkdir(parents=True, exist_ok=True)
        index.write_text(html_page(route, None, index_content(decks, lang, repository, route), repository), encoding="utf-8")
        for deck in decks:
            for notes in (False, True):
                detail = out / page_path(route, deck, notes)
                detail.parent.mkdir(parents=True, exist_ok=True)
                content = outline_content(deck, lang, repository, route, notes)
                detail.write_text(html_page(route, deck, content, repository, notes), encoding="utf-8")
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
