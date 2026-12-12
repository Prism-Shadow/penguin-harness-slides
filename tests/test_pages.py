import contextlib
from html.parser import HTMLParser
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from urllib.parse import unquote, urlsplit
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import build_pages as pages


class Links(HTMLParser):
    def __init__(self, text):
        super().__init__()
        self.ids = set()
        self.urls = []
        self.feed(text)

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if "id" in attrs:
            self.ids.add(attrs["id"])
        for key in ("href", "src"):
            if key in attrs:
                self.urls.append(attrs[key])


def pptx(path, count):
    with ZipFile(path, "w") as package:
        ids = "".join(f'<p:sldId id="{256 + i}"/>' for i in range(count))
        package.writestr("ppt/presentation.xml",
                         f'<p:presentation xmlns:p="{pages.PPT[1:-1]}"><p:sldIdLst>{ids}</p:sldIdLst></p:presentation>')


class PagesTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.folder = self.root / "decks" / "conference-talk"
        docs = self.folder / "docs"
        docs.mkdir(parents=True)
        self.en, self.zh = docs / "outline.en.md", docs / "outline.md"
        self.english = (
            "- Example & test\n"
            "  - Opening\n"
            "    - Case study\n"
            "      - **01. Question** — A <script> tag.\n"
            "  - Result\n"
            "    - **02. Answer** — A second page."
        )
        self.chinese = (
            "- 示例\n"
            "  - 开场\n"
            "    - 案例\n"
            "      - **01. 问题** — 第一页。\n"
            "  - 结果\n"
            "    - **02. 答案** — 第二页。"
        )
        self.en.write_text(self.english, encoding="utf-8")
        self.zh.write_text(self.chinese, encoding="utf-8")
        for edition in ("conference", "branded"):
            pptx(self.folder / f"{edition}.pptx", 2)
        (self.folder / "deck.json").write_text(json.dumps({
            "editions": [{"file": "conference.pptx"}, {"file": "branded.pptx"}]
        }))
        self.outline = self.folder / "outline.json"
        self.outline.write_text(json.dumps({
            "sources": {"en": "docs/outline.en.md", "zh": "docs/outline.md"},
            "date": "2026-12", "date_type": "release", "event": {"zh": "示例会议", "en": "Example conference"}
        }))
        self.out = self.root / "site"

    def test_site_works_under_a_subpath(self):
        with contextlib.redirect_stdout(io.StringIO()):
            pages.build(self.root, self.out, "example/slides")
        pages_html = list(self.out.rglob("*.html"))
        self.assertEqual(len(pages_html), 9)
        self.assertEqual({p.suffix for p in self.out.rglob("*") if p.is_file()},
                         {".html", ".css", ".js", ".png", ""})
        for page in pages_html:
            parsed = Links(page.read_text())
            for link in parsed.urls:
                parts = urlsplit(link)
                if parts.netloc:
                    self.assertIn(parts.netloc, ("github.com", "raw.githubusercontent.com"))
                    continue
                self.assertFalse(parts.path.startswith("/"))
                target = (page.parent / unquote(parts.path)).resolve() if parts.path else page
                self.assertTrue(target.is_file() and target.is_relative_to(self.out), link)
                if parts.fragment:
                    self.assertIn(parts.fragment, Links(target.read_text()).ids, link)
        en = (self.out / "en/decks/conference-talk/index.html").read_text()
        self.assertIn('<html lang="en" data-language-route="en">', en)
        self.assertIn("Example &amp; test", en)
        self.assertIn("https://github.com/example/slides/edit/main/decks/conference-talk/docs/outline.en.md", en)
        self.assertEqual(en.count('id="slide-'), 2)
        for edition in ("conference", "branded"):
            self.assertIn(f"https://raw.githubusercontent.com/example/slides/main/decks/conference-talk/{edition}.pptx", en)
        self.assertIn('type="number" inputmode="numeric" min="1" max="2"', en)
        self.assertIn('class="slide-title">Question</span>', en)
        self.assertIn('href="../../../decks/conference-talk/index.html"', en)
        self.assertIn('class="group-heading">Opening</strong>', en)
        self.assertIn('<ul id="items-section-1">', en)
        self.assertIn('<li class="slide" id="slide-1">', en)
        self.assertNotIn('class="section-nav"', en)
        self.assertNotIn('type="checkbox"', en)
        self.assertNotIn('class="summary"', en)
        self.assertIn('https://github.com/example/slides/blob/main/decks/conference-talk/docs/outline.en.md', en)
        self.assertIn('class="view-link" href="notes/index.html"', en)
        notes = (self.out / "en/decks/conference-talk/notes/index.html").read_text()
        self.assertEqual(notes.count('id="slide-'), 2)
        self.assertIn('<p class="summary">A &lt;script&gt; tag.</p>', notes)
        self.assertIn('class="view-link" href="../index.html"', notes)
        self.assertNotIn("aria-expanded", (self.out / "assets/site.js").read_text())
        self.assertNotIn("<details", en)
        self.assertIn('hreflang="zh-CN" href="../../../zh/decks/conference-talk/index.html"', en)
        neutral = (self.out / "decks/conference-talk/index.html").read_text()
        self.assertIn('data-language-route="auto"', neutral)
        zh = (self.out / "zh/decks/conference-talk/index.html").read_text()
        self.assertIn("https://github.com/example/slides/edit/main/decks/conference-talk/docs/outline.md", zh)

    def test_list_links_to_talks_and_keeps_slide_text_in_search_index(self):
        with contextlib.redirect_stdout(io.StringIO()):
            pages.build(self.root, self.out)
        for lang, section, term in (("zh", "开场", "第一页。"), ("en", "Opening", "A <script> tag.")):
            html = (self.out / lang / "index.html").read_text()
            self.assertIn('class="talk-list"', html)
            self.assertIn('href="decks/conference-talk/index.html"', html)
            for omitted in ("<details", "#slide-", 'class="rail"', section, term, "gallery/index.html"):
                self.assertNotIn(omitted, html)
            search = (self.out / "assets" / f"search-{lang}.js").read_text()
            self.assertIn(term, search)
            self.assertIn(section, search)
            detail = (self.out / lang / "decks/conference-talk/index.html").read_text()
            self.assertIn(section, detail)

    def test_gallery_is_localized_and_links_to_a_valid_source_page(self):
        data = json.loads(self.outline.read_text())
        item = {"image": "exchange.png", "slide": 2, "title": {"zh": "原图", "en": "A & B"}}
        data["gallery"] = [item]
        self.outline.write_text(json.dumps(data))
        with contextlib.redirect_stdout(io.StringIO()):
            pages.build(self.root, self.out)
        self.assertEqual([path.name for path in (self.out / "assets/gallery").iterdir()], ["exchange.png"])
        for lang, title in (("zh", "原图"), ("en", "A &amp; B")):
            html = (self.out / lang / "index.html").read_text()
            self.assertIn('href="gallery/index.html"', html)
            self.assertNotIn('<figure', html)
            html = (self.out / lang / "gallery/index.html").read_text()
            self.assertIn(f'alt="{title}"', html)
            self.assertIn('href="../index.html"', html)
            self.assertIn('href="../decks/conference-talk/notes/index.html#slide-2"', html)
            self.assertIn('href="../../assets/gallery/exchange.png" download', html)
        for override in ({"slide": 0}, {"slide": 3}, {"slide": True}, {"image": "../penguinharness.png"},
                         {"image": "missing.png"}, {"title": {"zh": "缺少英文"}}):
            data["gallery"] = [{**item, **override}]
            self.outline.write_text(json.dumps(data))
            with self.subTest(override=override), self.assertRaises(ValueError):
                pages.read_deck(self.folder)

    def test_artwork_only_in_gallery_and_downloads_only_inside_talk(self):
        data = json.loads(self.outline.read_text())
        data["gallery"] = [{"image": "penguin.png", "slide": 1, "title": {"zh": "企鹅", "en": "Penguin"}}]
        self.outline.write_text(json.dumps(data))
        with contextlib.redirect_stdout(io.StringIO()):
            pages.build(self.root, self.out, "example/slides")
        html = (self.out / "en/index.html").read_text()
        self.assertNotIn("gallery/penguin.png", html)
        self.assertNotIn(".pptx", html)
        gallery = (self.out / "en/gallery/index.html").read_text()
        self.assertIn('aria-label="Next image"', gallery)
        self.assertIn('src="../../assets/gallery/penguin.png"', gallery)
        self.assertIn('hreflang="zh-CN" href="../../zh/gallery/index.html"', gallery)
        self.assertIn('data-language-route="auto"', (self.out / "gallery/index.html").read_text())
        talk = (self.out / "en/decks/conference-talk/index.html").read_text()
        self.assertIn('href="../../gallery/index.html"', talk)
        self.assertIn('data-copy="talk-title"', talk)
        self.assertIn("https://raw.githubusercontent.com/example/slides/main/decks/conference-talk/conference.pptx", talk)
        self.assertIn("branded.pptx", talk)

    def test_copy_and_edit_target_each_localized_markdown_title(self):
        self.en.write_text("\n" + self.english.replace("    - Case study", "\n    - Case study"))
        with contextlib.redirect_stdout(io.StringIO()):
            pages.build(self.root, self.out, "example/slides")
        for lang, file, leaf_line in (("en", "outline.en.md", 6), ("zh", "outline.md", 4)):
            text = (self.out / lang / "decks/conference-talk/index.html").read_text()
            self.assertEqual(text.count('data-copy='), 6)
            self.assertIn('data-copy="talk-title"', text)
            self.assertIn('data-copy="title-section-1-1-1"', text)
            self.assertIn(f'edit/main/decks/conference-talk/docs/{file}#L{leaf_line}"', text)
            self.assertIn('class="github-link" href="https://github.com/example/slides"', text)
            catalog = (self.out / lang / "index.html").read_text()
            self.assertNotIn("data-copy=", catalog)
            self.assertIn('class="github-link" href="https://github.com/example/slides"', catalog)

    def test_inline_outline_preserves_its_only_copy_of_the_notes(self):
        deck = pages.read_deck(self.folder)
        deck.sources = {}
        html = pages.outline_content(deck, "en", "example/slides", "en", notes=True)
        self.assertIn('<p class="summary">A &lt;script&gt; tag.</p>', html)
        self.assertNotIn('class="source-links"', html)

    def test_standalone_slides_and_nested_groups_share_one_list(self):
        for path, source, marker in ((self.en, self.english, "Question"), (self.zh, self.chinese, "问题")):
            first_leaf = next(line.strip() for line in source.splitlines() if marker in line)
            path.write_text("\n".join([source.splitlines()[0], "  " + first_leaf, *source.splitlines()[-2:]]))
        deck = pages.read_deck(self.folder)
        self.assertEqual(deck.groups[0]["slide"], 1)
        self.assertEqual(deck.groups[1]["children"][0]["slide"], 2)
        html = pages.outline_content(deck, "en", "example/slides", "en")
        self.assertIn('<ul class="outline"><li class="slide" id="slide-1">', html)
        self.assertEqual(html.count('id="slide-'), 2)

    def test_translation_structure_and_slide_order(self):
        self.en.write_text(self.english.replace("    - Case study\n      -", "    -"))
        with self.assertRaisesRegex(ValueError, "headings or slide numbers"):
            pages.read_deck(self.folder)
        for path, text in ((self.en, self.english), (self.zh, self.chinese)):
            path.write_text(text.replace("02.", "01."))
        with self.assertRaisesRegex(ValueError, "expected leaf for slide 2"):
            pages.read_deck(self.folder)

    def test_nested_list_validation(self):
        malformed = [
            self.english.replace("  - Opening", "   - Opening"),
            self.english.replace("  - Opening", "    - Opening"),
            self.english.replace("    - Case study", "    - **00. A leaf** — Cannot have children."),
            self.english + "\n- Second talk",
        ]
        for source in malformed:
            with self.subTest(source=source):
                self.en.write_text(source)
                with self.assertRaisesRegex(ValueError, "outline.en.md"):
                    pages.read_deck(self.folder)

    def test_source_count_checks_every_edition(self):
        pptx(self.folder / "branded.pptx", 3)
        with self.assertRaisesRegex(ValueError, "matching, nonzero slide count"):
            pages.read_deck(self.folder)
        pptx(self.folder / "conference.pptx", 3)
        with self.assertRaisesRegex(ValueError, "2 leaves for 3 source slides"):
            pages.read_deck(self.folder)

    def test_missing_and_malformed_outlines(self):
        self.en.write_text(self.english.replace("— A second page.", ""))
        with self.assertRaisesRegex(ValueError, r"outline.en.md:\d+"):
            pages.read_deck(self.folder)
        self.outline.unlink()
        with self.assertRaisesRegex(ValueError, r"conference-talk/outline.json"):
            pages.read_deck(self.folder)


if __name__ == "__main__":
    unittest.main()
