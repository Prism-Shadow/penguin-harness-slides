"""Regression checks on the Chinese PenguinHarness talk. Run with unittest discovery."""
from copy import deepcopy
from decimal import Decimal
import json
from pathlib import Path
import re
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from talk_checks import A, C, P, REL, box, paired_values, points, read_slides, text

DECK = ROOT / "decks/penguinharness"
ROUTES = ("全用 hy4", "分流后")


def table(slide):
    return [[text(cell) for cell in row.findall(A + "tc")]
            for shape in slide.shapes for row in shape.iter(A + "tr")]


def check_routing(slide, run):
    """Compute from the experiment, before rounding the displayed prices to cents."""
    costs, counts = paired_values(slide, ROUTES)
    n = run["n"]
    policies = [run["policies"][p] for p in ("all_strong", "routed")]
    prices = [p["cost_cny"] for p in policies]
    correct = tuple(round(n * p["accuracy"]) for p in policies)
    if costs != tuple(round(p, 2) for p in prices) or counts != correct:
        raise ValueError("Chart data disagree with the held-out run")
    savings = (prices[0] - prices[1]) / prices[0]
    loss = correct[0] - correct[1]
    strong = round(n * policies[1]["strong_share"])
    for fact in (f"{n} 道", f"降低 {savings:.1%}", f"少答对 {loss} 题"):
        if fact not in slide.title:
            raise ValueError(f"Missing or incorrect trade-off in title: {fact}")
    for fact in ("回答费用（元）", f"共 {n} 道", f"节省 {prices[0] - prices[1]:.2f} 元",
                 f"−{savings:.1%}", f"−{loss} 题", f"{correct[0]/n:.1%} → {correct[1]/n:.1%}",
                 f"hy4-flash 回答 {n - strong} 题", f"hy4 回答 {strong} 题", "仅含回答模型"):
        if fact not in slide.body:
            raise ValueError(f"Missing or incorrect cost scope or denominator: {fact}")


class TechnicalTalkTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.slides = list(read_slides(DECK / "PenguinHarness.pptx"))
        cls.agendas = [s for s in cls.slides if s.title == "目录"]
        evidence = json.loads((DECK / "data/router-evidence.json").read_text(), parse_float=Decimal)
        cls.routed_run = evidence["metrics/s-lora16.test.json"]
        cls.kept = evidence["predictions/s-lora16/selection.json"]["kept"]

    def containing(self, *terms):
        matches = [s for s in self.slides if all(t in s.title + "\n" + s.body for t in terms)]
        self.assertEqual(len(matches), 1, f"{terms}: found slides {[s.number for s in matches]}")
        return matches[0]

    def test_motivation_and_chapter_questions_lead_into_the_right_cases(self):
        opening = self.containing("开源软件", "脚本", "换货")
        self.assertEqual(len(self.agendas), 4)
        self.assertLess(opening.number, self.agendas[0].number)
        starts = [s.number + 1 for s in self.agendas]
        ends = [s.number - 1 for s in self.agendas[1:]] + [self.slides[-1].number]
        cases = [("换货", "订单"), ("显存", "QLoRA"), ("退款", "重复扣款"), ("费用", "回答费用")]
        for page, agenda in enumerate(self.agendas):
            for row, (question, evidence) in enumerate(cases):
                with self.subTest(slide=agenda.number, part=row + 1):
                    prefix = f"Jump{row}-"
                    prompt = text(agenda.named(prefix + "question"))
                    self.assertIn(question, prompt)
                    self.assertTrue(prompt.endswith("？"))
                    self.assertTrue(any(starts[row] <= s.number <= ends[row] and evidence in s.body
                                        for s in self.slides))
                    self.assertEqual(text(agenda.named(prefix + "range")), f"{starts[row]:02}–{ends[row]:02}")
                    for field in ("index", "topic", "question", "range"):
                        shape = agenda.named(prefix + field)
                        links = shape.findall(f".//{A}hlinkClick")
                        self.assertTrue(links, field)
                        for link in links:
                            self.assertEqual(agenda.jumps[link.get(REL + "id")], starts[row])
                        self.assertEqual(text(shape), text(self.agendas[0].named(prefix + field)))
                    bold = agenda.named(prefix + "topic").find(f".//{A}r/{A}rPr").get("b")
                    self.assertEqual(bold in {"1", "true"}, page == row)

    def test_project_comparison_keeps_task_change_and_acceptance_aligned(self):
        slide = self.containing("LlamaFactory", "PenguinHarness", "如何验收")
        previous_y = 0
        for i, concepts in enumerate([("换货", "提交"), ("微调", "订单"), ("新案例", "申请记录")]):
            row = slide.named(f"Row {i}")
            y = box(row)[1]
            self.assertGreater(y, previous_y)
            previous_y = y
            right_edge = box(row)[0] + box(row)[2]
            for product, concept in zip(("LlamaFactory", "PenguinHarness"), concepts):
                cell = slide.named(f"{product} {i}")
                x, top, width, _ = box(cell)
                self.assertLessEqual(abs(top - y), 12700)  # one PowerPoint point
                self.assertGreaterEqual(x, right_edge)
                self.assertIn(concept, text(cell))
                right_edge = x + width

    def test_estimates_stay_distinct_from_the_recorded_cpu_run(self):
        estimate = self.containing("QLoRA", "30B")
        trial = self.containing("CPU", "适配器", "验证损失")
        self.assertLess(estimate.number, trial.number)
        self.assertIn("估算", estimate.title)
        self.assertIn("估算", table(estimate)[0][1])
        self.assertIn(dict(table(estimate))["2-bit QLoRA"], estimate.title)
        source = DECK.parent / "pytorch-day-china-2026/data/cli-smoke-run.json"
        run = json.loads(source.read_text())
        metrics = dict(table(trial))
        self.assertEqual(int(metrics["优化步数"]), run["optimizer_steps"])
        self.assertEqual(metrics["验证损失"], f'{run["metrics"]["eval_loss"]:.4f}')
        self.assertIn(f'rank-{run["recipe"]["lora_rank"]}', trial.body)
        self.assertIn("小型", trial.body)

    def test_regression_question_then_gate_then_hypothetical_decision(self):
        problem = self.containing("被拦下", "缺少收据")
        gate = self.containing("候选版本", "分数与轨迹")
        example = self.containing("验收用例", "先查核实记录")
        self.assertLess(problem.number, gate.number)
        self.assertLess(gate.number, example.number)
        for slide in (problem, gate, example):
            self.assertIn("重复扣款", slide.body)
            self.assertIn("收据", slide.body)
        self.assertIn("两张工单都要通过", gate.body)
        self.assertIn("假设", example.body)
        self.assertEqual(sum(text(s) == "请求补交收据" for s in example.shapes), 2)
        self.assertIn("进入退款流程", example.body)

    def test_feedback_diagram_has_a_labelled_return_path(self):
        slide = self.containing("候选版本", "分数与轨迹")
        arrows = []
        for direction, label in (("rightArrow", "候选版本"), ("leftArrow", "分数与轨迹")):
            arrow = slide.one(lambda s: s.find(f"{P}spPr/{A}prstGeom[@prst='{direction}']") is not None,
                              direction)
            x, y, w, h = box(arrow)
            self.assertNotIn(arrow.find(f"{P}spPr/{A}xfrm").get("flipH"), {"1", "true"})
            tx, ty, tw, th = box(slide.one(lambda s: text(s) == label, label))
            self.assertLessEqual(tx, x)
            self.assertGreaterEqual(tx + tw, x + w)
            if direction == "rightArrow":
                self.assertLessEqual(ty + th, y)
            else:
                self.assertGreaterEqual(ty, y + h)
            arrows.append((x, y, w, h))
        self.assertLess(arrows[0][1] + arrows[0][3], arrows[1][1])

    def test_stack_benchmark_keeps_confounder_and_denominator_on_screen(self):
        slide = self.containing("项数据分析任务", "总费用")
        completed, costs = paired_values(slide, ("PenguinHarness", "Claude Code", "Codex"))
        self.assertEqual(completed, (10, 8, 8))
        self.assertEqual(costs, tuple(map(Decimal, ("0.55", "38.48", "19.41"))))
        self.assertIn(f"完成 {completed[0]} 项", slide.title)
        self.assertIn("共 15 项", slide.body)
        self.assertIn("美元", slide.body)
        self.assertIn("同时更换了模型和 Harness", slide.body)

    def test_difficulty_example_can_be_recomputed(self):
        slide = self.containing("标准答案", "训练标签")
        gold = re.search(r"标准答案：\s*(\d+)", slide.body).group(1)
        trials = [text(s) for s in slide.shapes if text(s).isdigit() and s is not slide.named("Folio")]
        self.assertEqual(len(trials), 3)
        error_rate = sum(value != gold for value in trials) / len(trials)
        self.assertIn(f"{error_rate:.2f}", slide.body.splitlines())

    def test_sweep_and_reference_run_are_distinct(self):
        sweep = self.containing("学习率", "秩 64", "验证 AUC")
        reference = self.containing("检查点", "参考训练")
        result = self.containing("回答费用", "答对题数")
        self.assertLess(sweep.number, reference.number)
        self.assertLess(reference.number, result.number)
        self.assertIn("秩 64", sweep.body)
        scores = dict(table(sweep))
        before, after = scores["1 × 10⁻⁴"], scores["5 × 10⁻⁵"]
        self.assertGreater(Decimal(after), Decimal(before))
        self.assertIn(f"{before} → {after}", sweep.body)
        self.assertIn(f"从 {before} 升至 {after}", sweep.title)
        self.assertIn("独立", reference.title)
        self.assertIn("秩 16", reference.title)
        self.assertIn(f'第 {self.kept["step"]} 步', reference.title)
        self.assertIn("账单", reference.body)

    def test_selected_step_is_plotted_on_the_validation_loss_curve(self):
        slide = self.containing("检查点", "参考训练")
        chart, = slide.charts
        series = {points(s, "tx")[0]: s for s in chart.iter(C + "ser")}
        validation = series["验证损失"]
        self.assertEqual(points(validation, "cat"), points(series["区间训练损失"], "cat"))
        losses = dict(zip(points(validation, "cat"), points(validation, "val"), strict=True))
        self.assertEqual(Decimal(losses[str(self.kept["step"])]), round(self.kept["eval_loss"], 5))

    def test_route_uses_the_validation_threshold_on_the_test_set(self):
        decision = self.containing("路由阈值")
        result = self.containing("回答费用", "答对题数")
        self.assertLess(decision.number, result.number)
        tuning = self.routed_run["tuning"]
        self.assertEqual(tuning["on"], "val")
        self.assertGreaterEqual(tuning["chosen"]["accuracy"], tuning["val_all_strong_accuracy"] - tuning["max_acc_drop"])
        self.assertEqual(tuning["chosen"]["threshold"], self.routed_run["threshold"])
        self.assertIn(f'{self.routed_run["threshold"]:.3f}', decision.body.splitlines())
        scores = [Decimal(x) for x in re.findall(r"评分 (0\.\d+)", decision.body)]
        self.assertEqual(len(scores), 2)
        self.assertLessEqual(scores[0], self.routed_run["threshold"])
        self.assertGreater(scores[1], self.routed_run["threshold"])

    def test_held_out_headline_reports_savings_and_lost_correct_answers(self):
        check_routing(self.containing("回答费用", "答对题数"), self.routed_run)

    def test_content_titles_and_folios_share_guides(self):
        for slide in self.slides[1:]:
            with self.subTest(slide=slide.number):
                for name in ("Title", "Folio"):
                    guide = box(self.slides[1].named(name))
                    actual = box(slide.named(name))
                    self.assertLessEqual(max(abs(a - b) for a, b in zip(guide, actual)), 12700)

    def test_rejects_misleading_graphs_and_copy(self):
        # Break one thing at a time, without changing either the file or the source record.
        for mistake, message in [("flip colors", "colors"), ("wrong value", "Chart data"),
                                 ("reverse categories", "category order"),
                                 ("hide labels", "direct value"), ("truncate axis", "zero"),
                                 ("omit loss", "trade-off"), ("omit scope", "scope")]:
            with self.subTest(mistake=mistake):
                slide = deepcopy(self.containing("回答费用", "答对题数"))
                right = slide.charts[1]
                if mistake == "flip colors":
                    a, b = right.findall(f".//{C}dPt//{A}srgbClr")
                    a.attrib, b.attrib = b.attrib, a.attrib
                elif mistake == "wrong value":
                    right.find(f".//{C}val//{C}pt/{C}v").text = "218"
                elif mistake == "reverse categories":
                    right.find(f".//{C}catAx/{C}scaling/{C}orientation").set("val", "maxMin")
                elif mistake == "hide labels":
                    right.find(f".//{C}dLbls/{C}showVal").set("val", "0")
                elif mistake == "truncate axis":
                    right.find(f".//{C}valAx/{C}scaling/{C}min").set("val", "200")
                elif mistake == "omit loss":
                    for part in slide.named("Title").iter(A + "t"):
                        part.text = part.text.replace("少答对", "")
                else:
                    slide.shapes = [s for s in slide.shapes if "仅含回答模型" not in text(s)]
                with self.assertRaisesRegex(ValueError, message):
                    check_routing(slide, self.routed_run)
