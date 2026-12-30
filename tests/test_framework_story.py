"""Run with unittest discovery, one Chinese event deck, or a matched ZH/EN pair."""
from dataclasses import dataclass, replace
from decimal import Decimal
from pathlib import Path
import re
import sys
import unittest
import xml.etree.ElementTree as ET
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from catalog import DECKS, internal_targets, slide_parts
from talk_checks import A, C, P, REL, box, paired_values, points, read_slides, text


COMMUNITY_IMAGES = ("https://penguin.ooo/", "https://prism-shadow.github.io/awesome-rsi/",
                    "https://qying.site/join")
PROJECTS = {"https://github.com/hiyouga/LlamaFactory",
            "https://github.com/Prism-Shadow/penguin-harness"}


def check_community(images, links):
    if not all(images.get(url) for url in COMMUNITY_IMAGES):
        raise ValueError("Missing a linked website screenshot or community QR code")
    if len({images[url] for url in COMMUNITY_IMAGES}) != 3:
        raise ValueError("Use distinct pictures for the two websites and QR code")
    if not PROJECTS.issubset(links):
        raise ValueError("Missing a GitHub project link")


def check_last_page(path, number):
    with ZipFile(path) as package:
        part = list(slide_parts(package))[number - 1]
        page = ET.fromstring(package.read(part))
        rel_path = Path(part).parent / "_rels" / (Path(part).name + ".rels")
        rels = ET.fromstring(package.read(rel_path.as_posix()))
        urls = {r.get("Id"): r.get("Target") for r in rels if r.get("TargetMode") == "External"}
        media = internal_targets(package, part, "image")
        size = ET.fromstring(package.read("ppt/presentation.xml")).find(P + "sldSz")
        images = {}
        for pic in page.iter(P + "pic"):
            meta = pic.find(".//" + P + "cNvPr")
            click = meta.find(A + "hlinkClick")
            if click is None or meta.get("hidden") in ("1", "true"):
                continue
            x, y, w, h = box(pic)
            if not (0 <= x < x + w <= int(size.get("cx")) and 0 <= y < y + h <= int(size.get("cy"))):
                continue
            asset = media.get(pic.find(".//" + A + "blip").get(REL + "embed"))
            if asset in package.namelist():
                images[urls.get(click.get(REL + "id"))] = package.read(asset)
        links = {urls.get(click.get(REL + "id")) for click in page.iter(A + "hlinkClick")}
        check_community(images, links)


@dataclass(frozen=True)
class Beat:
    page: int
    header: str
    back: int


def destination(slide, name):
    targets = {slide.jumps.get(ref.get(REL + "id"))
               for ref in slide.named(name).iter(A + "hlinkClick")}
    if len(targets) != 1 or None in targets:
        raise ValueError(f"Page {slide.number} has no unique target for {name}")
    return targets.pop()


def check_section(framework, agenda, prompts, beats, phases):
    if len(prompts) != 3 or len(beats) != 9:
        raise ValueError(f"{framework} needs three questions and nine pages")
    seen = set()
    for i, (question, target) in enumerate(prompts):
        if not question.endswith(("?", "？")) or question in seen:
            raise ValueError(f"Missing or repeated question on page {agenda}")
        seen.add(question)
        first = agenda + 1 + 3 * i
        if target != first:
            raise ValueError(f"Question {i+1} on page {agenda} must link to {first}")
        topics = set()
        for j, phase in enumerate(phases):
            beat = beats[3 * i + j]
            if beat.page != first + j or beat.back != agenda:
                raise ValueError(f"Wrong order or return target on page {beat.page}")
            brand, topic, role = map(str.strip, beat.header.split("/"))
            if brand != framework or topic.split()[0] != f"{i+1:02}" or role != phase:
                raise ValueError(f"Expected {framework} question {i+1}, {phase} on page {beat.page}")
            topics.add(topic)
        if len(topics) != 1:
            raise ValueError(f"Topic changed inside question {i+1}")


# Specific to the six-question talk. Keep reusable story checks separate from
# the implementation names and measurements that can change in a future talk.
METHODS = {
    "LlamaFactory": (r"模块化训练接口|模型与数据解耦|modular training", r"\bQLoRA\b",
                     r"LlamaBoard.*CLI|Docker.*开发者.*Agent.*接口"),
    "PenguinHarness": (r"(?:透明.*自研|our transparent).*harness.*(?:自我改进|adapt)", r"agent.*\bRSI\b",
                       r"(?:模块热替换|hot module replacement).*\bHMR\b"),
}


def check_titles(brand, question, context, method, result):
    titles = (context, method, result)
    if len(set(titles)) != 3 or any(not t or t.endswith(("?", "？")) for t in titles):
        raise ValueError("Ask the question on the agenda and give each phase its own title")
    if not re.search(METHODS[brand][question], method, re.IGNORECASE):
        raise ValueError(f"Missing method name in {brand} question {question + 1}: {method}")
    if brand == "PenguinHarness" and question == 1:
        if not re.search(r"手工|手动|manual|by hand", context, re.IGNORECASE):
            raise ValueError("Explain the work involved in manual tuning before showing scores")
        if re.search(r"GPT|Codex", result, re.IGNORECASE):
            raise ValueError("Keep the system benchmark separate from the tuning conclusion")


def check_integration(method, result):
    if not all(token in method for token in ("AGENTS.md", "SKILL.md", "system_config.yaml", "edit_file")):
        raise ValueError("Show editable instructions, skills and settings")
    if not re.search(r"−\s*\S[^\n]*\s+\+\s*\S", method):
        raise ValueError("Show both sides of the rule change")
    if not all(token in result for token in ("MCP", "Gmail", "Slack")):
        raise ValueError("Missing cross-system integration example")


def columns(chart):
    bars = chart.find(".//" + C + "barChart")
    if bars is None or bars.find(C + "barDir").get("val") != "col":
        raise ValueError("Use native column charts for the self-improvement results")
    if bars.find(C + "grouping").get("val") != "clustered":
        raise ValueError("Use grouped columns for independent measurements")
    axis = chart.find(f".//{C}valAx/{C}scaling/{C}min")
    if axis is None or float(axis.get("val")) != 0:
        raise ValueError("Start both charts at zero")
    if bars.find(f"{C}dLbls/{C}showVal").get("val") != "1":
        raise ValueError("Label measured values on the columns")
    series = bars.findall(C + "ser")
    cats = points(series[0], "cat")
    if any(points(s, "cat") != cats for s in series):
        raise ValueError("Category order changed across series")
    values = [tuple(map(int, points(s, "val"))) for s in series]
    if any(len(v) != len(cats) for v in values):
        raise ValueError("Missing column values")
    return [points(s, "tx")[0] for s in series], list(zip(cats, *values))


def check_decision(rows, finding, body):
    # The three cases in assets/videos/demo-measurements.md, in presentation order.
    scores = [(int(a), int(b)) for _, a, b in rows]
    if scores != [(100, 100), (57, 100), (95, 100)]:
        raise ValueError("Decision scores differ from the same-model demo")
    means = [sum(column) // len(scores) for column in zip(*scores)]
    if re.findall(r"\d+", finding) != [str(x) for x in means] + ["43"] or "+43" not in finding:
        raise ValueError("Mean or procurement delta is missing")
    if "DeepSeek Flash" not in body or not any(t in body for t in ("开发集", "development set")):
        raise ValueError("Missing fixed model or development-set scope")


def check_systems(rows, body):
    expected = [("PenguinHarness\nDeepSeek V4 Pro", 10), ("Codex\nGPT-5.5", 8)]
    if rows != expected:
        raise ValueError("Wrong model pairing or data analysis benchmark")
    if not re.search(r"15 项|data tasks solved out of 15", body, re.I) or not re.search(r"\$0\.55.*\$19\.41", body):
        raise ValueError("Missing suite size or costs")
    if not any(t in body for t in ("模型和框架均不同", "both the model and the harness")):
        raise ValueError("Identify the two variables that changed in the system comparison")


def check_suite_costs(completed, costs, body):
    if completed != (10, 8, 8) or costs != tuple(map(Decimal, ("0.55", "38.48", "19.41"))):
        raise ValueError("Incorrect DATA_BENCH counts or total costs")
    pairs = ("PenguinHarness + DeepSeek V4 Pro", "Claude Code + Opus 4.8", "Codex + GPT-5.5")
    if not all(pair in body for pair in pairs) or "模型和框架均不同" not in body:
        raise ValueError("Identify the model and harness in each benchmark system")
    if not all(token in body for token in ("15 项数据分析任务", "总费用（美元）", "调用费约 0.15 美元")):
        raise ValueError("Separate the estimated demo fee from the 15-task suite total in USD")


def check_opening(body):
    if re.search(r"[?？]|换货|工单", body):
        raise ValueError("Keep examples and questions for the technical sections")
    if not all(term in body for term in ("模型调优", "Agent 调优", "框架", "LlamaFactory", "PenguinHarness")):
        raise ValueError("Introduce both tuning goals and the frameworks")


def check_paths(slide):
    # Reconstruct the actual endpoints of the original unrotated PowerPoint paths.
    for step in range(2):
        for i in range(3):
            for j in range(3):
                left = box(slide.named(f"Option {step}-{i}"))
                right = box(slide.named(f"Option {step+1}-{j}"))
                edge = slide.named(f"Combination {step}-{i}-{j}")
                x, y, w, h = box(edge)
                line = edge.find(f".//{A}path")
                if line is None or edge.find(f".//{A}ln/{A}solidFill") is None:
                    raise ValueError("Missing visible connection")
                points_xy = [(x + int(p.get("x")) * w / int(line.get("w")),
                              y + int(p.get("y")) * h / int(line.get("h")))
                             for p in line.iter(A + "pt")]
                expected = [(left[0]+left[2], left[1]+left[3]/2), (right[0], right[1]+right[3]/2)]
                if len(points_xy) != 2 or any(abs(a-b) > 9525 for pair, target in zip(points_xy, expected)
                                             for a, b in zip(pair, target)):
                    raise ValueError(f"Disconnected model/algorithm/device path {step}-{i}-{j}")


def check_experiment(slides, baseline):
    """Compare in presentation order. PowerPoint part numbers differ between decks."""
    if len(slides) != 35 or len(baseline) != 35:
        raise ValueError("Keep the experiment on pages 28–34 and the community on page 35")
    for current, original in zip(slides[27:], baseline[27:]):
        if (current.number, current.title, current.body) != (original.number, original.title, original.body):
            raise ValueError(f"Changed experiment or community page {original.number}")
        if [ET.tostring(c) for c in current.charts] != [ET.tostring(c) for c in original.charts]:
            raise ValueError(f"Changed chart on page {original.number}")


def check_adaptation_claim(title, evidence):
    if "统一适配" not in title or "Qwen4" not in title or not re.search(r"快速|更快|一周|[七7]天", title):
        raise ValueError("Explain how unified adaptation helped the team support Qwen4 quickly")
    if not all(t in evidence for t in ("复用", "昇腾算子", "全参微调", "LoRA", "提交", "合入", "#11064")):
        raise ValueError("Show reuse, both training runs and the PR timing boundary")


def check_product_claim(cover, title, body):
    claim = "好的开源软件首先是产品，要解决用户的实际难题"
    if title.rstrip("。") != claim or "好的开源软件" in cover or claim in body:
        raise ValueError("Use the product claim only as the page 2 title")


def check_event(path, slides):
    check_product_claim(slides[0].title + slides[0].body, slides[1].title, slides[1].body)
    if "我们为模型调优和 Agent 调优开发开源框架" in slides[0].body:
        raise ValueError("Describe the two tuning goals on page 2")
    motivation = slides[3].title
    if re.search(r"[?？]", motivation) or not all(term in motivation for term in ("模型", "智能体", "业务", "调优")):
        raise ValueError("State why business requirements call for tuning in the page 4 title")
    check_adaptation_claim(slides[8].title, slides[8].body)
    original, = (DECKS / "ascend-open-source-2026").glob("*.pptx")
    check_experiment(slides, list(read_slides(original)))
    required = {
        10: ("8B", "BF16", "16 GB", "128 GB", "AdamW"),
        11: ("QLoRA", "长序列", "FlashAttention", "Fused Cross Entropy Kernel"),
        14: ("Docker", "LlamaBoard 面向开发者", "CLI 面向 Agent"),
        16: ("社区近期动态", "HyperParallel", "Qwen4"),
        18: ("LangGraph", "成本"),
        19: ("以文件为中心", "新会话复测"),
        24: ("DSH", "冲突", "PPT", "export"),
        26: ("PPT 编辑器", "LlamaFactory 工作台"),
        27: ("LlamaFactory", "PenguinHarness", "76,501 Stars", "3,782 Stars", "294 位贡献者", "39 位贡献者"),
    }
    for page, terms in required.items():
        slide = slides[page - 1]
        for term in terms:
            if term not in slide.title + slide.body:
                raise ValueError(f"Missing {term} on page {page}")
    with ZipFile(path) as package:
        parts = list(slide_parts(package))
        for number in (18, 24, 26):
            part = parts[number - 1]
            media = internal_targets(package, part, "image")
            root = ET.fromstring(package.read(part))
            assets = {media[pic.find(f".//{A}blip").get(REL + "embed")]
                      for pic in root.iter(P + "pic") if box(pic)[2] >= 300 * 9525}
            if len(assets) < 2:
                raise ValueError(f"Keep the paired screenshots on page {number}")
    reach = slides[26]
    if [int(points(chart.find(f".//{C}ser"), "val")[-1]) for chart in reach.charts] != [76501, 3782]:
        raise ValueError("Both project histories must agree with the displayed Star counts")
    if destination(slides[5], "CommunityNews") != 16 or destination(slides[16], "CommunityReach") != 27:
        raise ValueError("Keep the links to project updates and open-source results")
    if [destination(reach, f"lab-nav-{i}") for i in range(4)] != [28, 29, 31, 33]:
        raise ValueError("Check the experiment links on page 27")


def check_deck(path, phases):
    slides = list(read_slides(path))
    full_suite = slides[0].title == "PenguinHarness：面向 RSI 研究的统一高效自进化框架"
    if full_suite:
        check_event(path, slides)
        check_opening(slides[1].title + slides[1].body)
        for slide in slides[1:]:
            if text(slide.named("Folio")) != str(slide.number):
                raise ValueError(f"Wrong page number on slide {slide.number}")
            crumb = slide.one(lambda s: s.find(f".//{P}cNvPr").get("name") in ("Section", "Back"),
                              "section breadcrumb")
            x, y, w, h = box(crumb)
            if x+w < 0.8*9144000 or y+h > 0.1*5143500:
                raise ValueError(f"Breadcrumb off the upper right on slide {slide.number}")
    starts = []
    for brand in ("LlamaFactory", "PenguinHarness"):
        index, = [i for i, page in enumerate(slides) if page.title == brand and
                  any(s.get("name") == "q0b" for sh in page.shapes
                      for s in sh.findall(".//{*}cNvPr"))]
        agenda = slides[index]
        prompts = [(text(agenda.named(f"q{j}b")), destination(agenda, f"q{j}b")) for j in range(3)]
        pages = slides[index+1:index+10]
        beats = [Beat(s.number, text(s.named("Back")), destination(s, "Back")) for s in pages]
        check_section(brand, agenda.number, prompts, beats, phases)
        if full_suite and brand == "LlamaFactory":
            check_paths(pages[0])
        for i in range(3):
            check_titles(brand, i, *(s.title for s in pages[3*i:3*i+3]))
        starts.append(agenda.number)
        if brand == "PenguinHarness":
            check_integration(pages[1].body, pages[2].body)
            result = pages[5]
            # The RSI event edition restores the complete three-system cost comparison.
            if len(result.charts) != (3 if full_suite else 2):
                raise ValueError("Missing tuning, system comparison or event cost chart")
            legend, decision = columns(result.charts[0])
            if legend not in (["调优前", "调优后"], ["Before", "After"]):
                raise ValueError("Wrong before/after order")
            if [x[0] for x in decision] not in (["售后处理", "采购验收", "上线审批"],
                                                 ["After-sales", "Procurement", "Approval"]):
                raise ValueError("Wrong case labels in the tuning chart")
            findings = [text(sh) for sh in sorted(result.shapes, key=lambda s: box(s)[0])
                        if sh.find(f".//{P}cNvPr").get("name") == "Finding"]
            check_decision(decision, findings[0], result.body)
            if full_suite:
                suite = replace(result, charts=result.charts[1:])
                if any(c.find(f".//{C}barDir[@val='col']") is None for c in suite.charts):
                    raise ValueError("Use columns for both suite metrics")
                counts, costs = paired_values(suite, ("DeepSeek", "Opus", "GPT"))
                check_suite_costs(counts, costs, result.body)
            else:
                _, systems = columns(result.charts[1])
                check_systems(systems, result.body)
    if full_suite and starts != [6, 17]:
        raise ValueError("Keep the two framework agendas on slides 6 and 17")
    if not full_suite and starts[1] != starts[0] + 10:
        raise ValueError("Finish all LlamaFactory questions before PenguinHarness")
    check_last_page(path, slides[-1].number)
    return starts, len(slides)


class FrameworkStoryTest(unittest.TestCase):
    def setUp(self):
        self.phases = ("背景", "方法", "效果")
        self.prompts = [("适配？", 7), ("显存？", 10), ("启动？", 13)]
        self.beats = [Beat(7+i, f"LlamaFactory / {i//3+1:02} 主题 / {self.phases[i%3]}", 6)
                      for i in range(9)]

    def check(self):
        check_section("LlamaFactory", 6, self.prompts, self.beats, self.phases)

    def test_three_complete_questions(self):
        self.check()

    def test_product_claim_is_the_first_content_title(self):
        claim = "好的开源软件首先是产品，要解决用户的实际难题"
        summary = "模型调优和 Agent 调优都需要好的框架。"
        check_product_claim("PenguinHarness", claim, summary)
        for cover, title, body in ((claim, claim, summary), ("", summary, claim), ("", claim, claim)):
            with self.assertRaisesRegex(ValueError, "page 2"):
                check_product_claim(cover, title, body)

    def test_qwen_support_alone_does_not_establish_adaptation_speed(self):
        claim = "借助统一适配框架，我们快速支持了 Qwen4 微调"
        evidence = "复用昇腾算子，跑通全参微调和 LoRA。PR #11064 从提交到合入用了一周。"
        check_adaptation_claim(claim, evidence)
        with self.assertRaisesRegex(ValueError, "unified adaptation"):
            check_adaptation_claim("现已支持 Qwen4-35B-A3B 的训练", evidence)
        with self.assertRaisesRegex(ValueError, "timing boundary"):
            check_adaptation_claim(claim, "复用昇腾算子，跑通全参微调和 LoRA，各训练 30 步。")

    def test_preserve_experiment_running_order_and_figures(self):
        original, = (DECKS / "ascend-open-source-2026").glob("*.pptx")
        slides = list(read_slides(original))
        check_experiment(slides, slides)
        with self.assertRaisesRegex(ValueError, "28–34"):
            check_experiment(slides[:-1], slides)
        moved = slides.copy()
        moved[28], moved[29] = moved[29], moved[28]
        with self.assertRaisesRegex(ValueError, "page 29"):
            check_experiment(moved, slides)
        changed = slides.copy()
        changed[32] = replace(slides[32], charts=[])
        with self.assertRaisesRegex(ValueError, "chart on page 33"):
            check_experiment(changed, slides)

    def test_declarative_opening(self):
        intro = "模型调优和 Agent 调优都需要好的框架。LlamaFactory 与 PenguinHarness"
        check_opening(intro)
        with self.assertRaisesRegex(ValueError, "examples"):
            check_opening(intro + "换货工单提交了吗？")
        with self.assertRaisesRegex(ValueError, "goals"):
            check_opening(intro.replace("Agent 调优", ""))

    def test_community_needs_pictures_even_when_text_links_work(self):
        images = dict(zip(COMMUNITY_IMAGES, ("homepage", "map", "qr")))
        links = PROJECTS.union(COMMUNITY_IMAGES)
        check_community(images, links)
        with self.assertRaisesRegex(ValueError, "screenshot"):
            check_community({COMMUNITY_IMAGES[-1]: "qr"}, links)
        with self.assertRaisesRegex(ValueError, "distinct"):
            check_community(dict.fromkeys(COMMUNITY_IMAGES, "qr"), links)
        with self.assertRaisesRegex(ValueError, "GitHub"):
            check_community(images, set(COMMUNITY_IMAGES))

    def test_question_skips_context(self):
        self.prompts[1] = ("显存？", 11)
        with self.assertRaisesRegex(ValueError, "link"):
            self.check()

    def test_result_replaces_method(self):
        self.beats[4] = replace(self.beats[4], header=self.beats[5].header)
        with self.assertRaisesRegex(ValueError, "方法"):
            self.check()

    def test_result_changes_subject(self):
        self.beats[8] = replace(self.beats[8], header="LlamaFactory / 03 其他主题 / 效果")
        with self.assertRaisesRegex(ValueError, "Topic"):
            self.check()

    def test_same_average_cannot_hide_a_changed_baseline(self):
        rows = [("售后", 100, 100), ("采购", 57, 100), ("审批", 95, 100)]
        scope = "DeepSeek Flash 开发集"
        finding = "均分从 84 到 100 分，采购 +43 分"
        check_decision(rows, finding, scope)
        with self.assertRaisesRegex(ValueError, "scores"):
            check_decision([("售后", 99, 100), ("采购", 58, 100), rows[2]], finding, scope)
        with self.assertRaisesRegex(ValueError, "scope"):
            check_decision(rows, finding, "DeepSeek Flash")

    def test_use_a_method_name_for_the_reload(self):
        for method in ("工作台模块热替换（HMR）", "Hot Module Replacement (HMR) for workbenches"):
            check_titles("PenguinHarness", 2, "单独升级有难度", method, "保留历史记录")
        with self.assertRaisesRegex(ValueError, "method name"):
            check_titles("PenguinHarness", 2, "Shared runtime", "How one workbench reloads", "Reports survive")

    def test_context_names_the_work_and_result_stays_in_scope(self):
        args = ("PenguinHarness", 1, "手工调优工作量大", "多 Agent 协同调优与 RSI 算法集成")
        check_titles(*args, "改进流程提高决策得分")
        with self.assertRaisesRegex(ValueError, "manual"):
            check_titles(*args[:2], "采购验收 57 分", args[-1], "决策得分提高")
        with self.assertRaisesRegex(ValueError, "system benchmark"):
            check_titles(*args, "调优后的 DeepSeek 超过 GPT")

    def test_costs_belong_to_the_correct_experiment_and_system(self):
        body = ("PenguinHarness + DeepSeek V4 Pro  Claude Code + Opus 4.8  Codex + GPT-5.5\n"
                "模型和框架均不同。15 项数据分析任务，总费用（美元）。开发集调用费约 0.15 美元。")
        costs = tuple(map(Decimal, ("0.55", "38.48", "19.41")))
        check_suite_costs((10, 8, 8), costs, body)
        with self.assertRaisesRegex(ValueError, "total costs"):
            check_suite_costs((10, 8, 8), (costs[0], costs[2], costs[1]), body)
        with self.assertRaisesRegex(ValueError, "demo fee"):
            check_suite_costs((10, 8, 8), costs, body.replace("0.15", "0.55"))

    def test_benchmark_is_a_different_pairing(self):
        rows = [("PenguinHarness\nDeepSeek V4 Pro", 10), ("Codex\nGPT-5.5", 8)]
        scope = "15 项任务，总费用分别为 $0.55 和 $19.41。"
        check_systems(rows, scope + "模型和框架均不同")
        with self.assertRaisesRegex(ValueError, "two variables"):
            check_systems(rows, scope + "调优前后")
        rows[0] = ("PenguinHarness\nDeepSeek Flash", 10)
        with self.assertRaisesRegex(ValueError, "pairing"):
            check_systems(rows, scope + "模型和框架均不同")

    def test_show_what_the_agent_can_edit(self):
        files = "AGENTS.md\nSKILL.md\nsystem_config.yaml\nedit_file\n"
        rule = "−\n开票即可付款\n+\n验收后付款"
        connection = "MCP connects Gmail and Slack"
        check_integration(files + rule, connection)
        with self.assertRaisesRegex(ValueError, "both sides"):
            check_integration(files, connection)
        with self.assertRaisesRegex(ValueError, "integration"):
            check_integration(files + rule, "Gmail")

    def test_harness_is_the_method_and_review_is_the_example(self):
        check_titles("PenguinHarness", 0, "业务不断变化", "透明的自研 Harness 随业务自我改进", "新规则生效")
        with self.assertRaisesRegex(ValueError, "method name"):
            check_titles("PenguinHarness", 0, "业务不断变化", "Skill 定义审阅流程，长期记忆保存企业规则", "新规则生效")

    def test_column_chart_does_not_hide_the_baseline(self):
        chart = ET.fromstring(f'<chart xmlns="{C[1:-1]}"><barChart><barDir val="col"/>'
                              '<grouping val="clustered"/></barChart>'
                              '<valAx><scaling><min val="50"/></scaling></valAx></chart>')
        with self.assertRaisesRegex(ValueError, "zero"):
            columns(chart)
        with self.assertRaisesRegex(ValueError, "native column"):
            columns(ET.Element("table"))


if __name__ == "__main__":
    if len(sys.argv) == 2 and sys.argv[1].lower().endswith(".pptx"):
        starts, count = check_deck(sys.argv[1], ("背景", "方法", "效果"))
        print(f"Checked Chinese deck, chapter starts {starts}, {count} pages")
    elif len(sys.argv) == 3 and all(p.lower().endswith(".pptx") for p in sys.argv[1:]):
        zh = check_deck(sys.argv[1], ("背景", "方法", "效果"))
        en = check_deck(sys.argv[2], ("CONTEXT", "METHOD", "RESULT"))
        if zh != en:
            raise ValueError(f"Deck structures differ: {zh} vs {en}")
        print(f"Checked both decks, chapter starts {zh[0]}, {zh[1]} pages each")
    else:
        unittest.main()
