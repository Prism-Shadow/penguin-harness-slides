"""Read projection evidence in the ungrouped, native shapes used by these talks."""
from dataclasses import dataclass
from decimal import Decimal
import xml.etree.ElementTree as ET
from zipfile import ZipFile

from catalog import DRAWING as A, PPT as P, REL, internal_targets, slide_parts

C = "{http://schemas.openxmlformats.org/drawingml/2006/chart}"


def text(node):
    return "".join(t.text or "" for t in node.iter(A + "t")).strip()


def box(shape):
    transform = shape.find(f".//{A}xfrm")
    if transform is None:  # Tables and charts use p:xfrm.
        transform = shape.find(P + "xfrm")
    origin, size = transform.find(A + "off"), transform.find(A + "ext")
    return (int(origin.get("x")), int(origin.get("y")), int(size.get("cx")), int(size.get("cy")))


@dataclass
class Slide:
    number: int
    shapes: list
    jumps: dict
    charts: list

    def one(self, predicate, description):
        matches = [shape for shape in self.shapes if predicate(shape)]
        if len(matches) != 1:
            raise AssertionError(f"Slide {self.number}: expected one {description}, found {len(matches)}")
        return matches[0]

    def named(self, name):
        return self.one(lambda s: s.find(f".//{P}cNvPr").get("name") == name, name)

    @property
    def title(self):
        return text(self.named("Title"))

    @property
    def body(self):
        title = self.named("Title")
        return "\n".join(text(s) for s in self.shapes if s is not title and text(s))


def projected_shapes(root, width, height):
    """Exclude notes, hidden shapes and off-canvas text. Rendering still needs visual review."""
    for shape in root.find(f"{P}cSld/{P}spTree"):
        if shape.tag not in {P + "sp", P + "graphicFrame"}:
            continue
        if shape.find(f".//{P}cNvPr").get("hidden") in {"1", "true"}:
            continue
        x, y, w, h = box(shape)
        if w > 0 and h > 0 and x < width and y < height and x + w > 0 and y + h > 0:
            yield shape


def read_slides(path):
    with ZipFile(path) as package:
        size = ET.fromstring(package.read("ppt/presentation.xml")).find(P + "sldSz")
        parts = list(slide_parts(package))
        numbers = {part: number for number, part in enumerate(parts, 1)}
        for number, part in enumerate(parts, 1):
            root = ET.fromstring(package.read(part))
            if root.get("show") in {"0", "false"}:
                continue
            shapes = list(projected_shapes(root, int(size.get("cx")), int(size.get("cy"))))
            jumps = {key: numbers[target] for key, target in internal_targets(package, part, "slide").items()}
            targets = internal_targets(package, part, "chart")
            charts = []
            for shape in sorted(shapes, key=lambda s: box(s)[0]):
                ref = shape.find(f".//{C}chart")
                if ref is not None:
                    charts.append(ET.fromstring(package.read(targets[ref.get(REL + "id")])))
            yield Slide(number, shapes, jumps, charts)


def points(series, field):
    nodes = series.findall(f"{C}{field}//{C}pt")
    indexed = {int(n.get("idx")): n.findtext(C + "v") for n in nodes}
    if not nodes or sorted(indexed) != list(range(len(nodes))):
        raise ValueError(f"Missing or duplicate {field} points")
    return tuple(indexed[i] for i in range(len(nodes)))


def comparison(chart):
    """Return the category, fill and value sequences of a directly labelled, single-series chart."""
    series = chart.findall(f".//{C}barChart/{C}ser")
    if len(series) != 1:
        raise ValueError("Expected a single series of bars")
    labels = chart.find(f".//{C}barChart/{C}dLbls/{C}showVal")
    if labels is None or labels.get("val") not in {"1", "true"}:
        raise ValueError("Missing direct value labels")
    order = chart.find(f".//{C}catAx/{C}scaling/{C}orientation")
    if order is not None and order.get("val") == "maxMin":
        raise ValueError("Reversed category order")
    scale = chart.find(f".//{C}valAx/{C}scaling")
    low = scale.find(C + "min")
    if low is None or Decimal(low.get("val")) != 0:
        raise ValueError("Bars must start at zero")
    categories = points(series[0], "cat")
    values = tuple(map(Decimal, points(series[0], "val")))
    high = scale.find(C + "max")
    if high is not None and max(values) > Decimal(high.get("val")):
        raise ValueError("A bar exceeds the axis limit")
    colors = {}
    for pt in series[0].findall(C + "dPt"):
        color = pt.find(f"{C}spPr/{A}solidFill/{A}srgbClr")
        if color is None:
            raise ValueError("Expected explicit comparison colors")
        colors[int(pt.find(C + "idx").get("val"))] = color.get("val")
    if len(values) != len(categories) or sorted(colors) != list(range(len(categories))):
        raise ValueError("Each category needs a value and a color")
    return categories, tuple(colors[i] for i in range(len(values))), values


def paired_values(slide, expected_order):
    if len(slide.charts) != 2:
        raise ValueError(f"Slide {slide.number}: expected two native charts")
    left, right = map(comparison, slide.charts)
    if left[0] != expected_order or right[0] != expected_order:
        raise ValueError("Inconsistent category order")
    if left[1] != right[1] or len(set(left[1])) < 2:
        raise ValueError("Inconsistent comparison colors")
    return left[2], right[2]
