import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from catalog import check_title_source, check_title_baseline


class TitleAlignmentTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.folder = Path(temporary.name)
        self.edition = {"file": "sample.pptx", "match_outline_titles": "zh"}
        (self.folder / "outline.json").write_text(json.dumps({"sources": {"zh": "outline.md"}}))
        self.outline = self.folder / "outline.md"
        self.outline.write_text("- 框架：RSI\n  - **01. 框架：RSI** — 封面\n  - 训练\n    - **02. 案例 A** — 结果\n")

        # The file names sort in the opposite order from the presentation manifest.
        p = "http://schemas.openxmlformats.org/presentationml/2006/main"
        r = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
        a = "http://schemas.openxmlformats.org/drawingml/2006/main"
        with ZipFile(self.folder / "sample.pptx", "w") as z:
            z.writestr("ppt/presentation.xml", f'<p:presentation xmlns:p="{p}" xmlns:r="{r}">'
                       '<p:sldIdLst><p:sldId r:id="cover"/><p:sldId r:id="case"/></p:sldIdLst></p:presentation>')
            z.writestr("ppt/_rels/presentation.xml.rels", f'<Relationships><Relationship Id="cover" Type="{r}/slide" '
                       f'Target="/ppt/slides/slide4.xml"/><Relationship Id="case" Type="{r}/slide" '
                       'Target="slides/slide1.xml"/></Relationships>')
            for part, props, paragraphs in [
                ("slide4", '<p:cNvPr name="Title"/>', ["框架：", "RSI"]),
                ("slide1", '<p:cNvPr name="标题 1"/><p:nvPr><p:ph type="title"/></p:nvPr>', ["案例 A"]),
            ]:
                text = "".join(f"<a:p><a:r><a:t>{line}</a:t></a:r></a:p>" for line in paragraphs)
                z.writestr(f"ppt/slides/{part}.xml", f'<p:sld xmlns:p="{p}" xmlns:a="{a}"><p:cSld><p:spTree>'
                           f'<p:sp><p:nvSpPr>{props}</p:nvSpPr><p:txBody>{text}</p:txBody></p:sp>'
                           '</p:spTree></p:cSld></p:sld>')

    def test_changed_or_added_title_requires_approval(self):
        approved = [hashlib.sha256(t.encode()).hexdigest() for t in ["A", "RSI 测试"]]
        check_title_baseline("zh", approved, ["A", "RSI 测试"])
        for draft in (["A", "RSI测试"], ["A", "RSI 测试", "B"], ["A"]):
            with self.assertRaisesRegex(ValueError, "speaker"):
                check_title_baseline("zh", approved, draft)

    def test_manifest_order_and_split_cover(self):
        check_title_source(self.folder, self.edition)

    def test_drift_reports_the_first_page_and_distinct_titles(self):
        self.outline.write_text(self.outline.read_text().replace("案例 A", "案例A"))
        with self.assertRaisesRegex(ValueError, "slide 2: PPTX '案例 A' != outline.md '案例A'"):
            check_title_source(self.folder, self.edition)

    def test_unconfigured_editions_remain_independent(self):
        check_title_source(self.folder, {"file": "unrelated.pptx"})
