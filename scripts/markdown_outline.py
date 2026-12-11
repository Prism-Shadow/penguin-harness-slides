"""Parse the nested, slide-numbered Markdown used for public talk outlines."""
import re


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
            if not leaf or depth < 1:
                raise ValueError(f"{location}: place '**01. Page title** — Summary' under the talk or a section")
            node = {"slide": int(leaf[1]), "title": leaf[2], "summary": leaf[3]}
        else:
            node = {"title": text, "children": []}
        node["line"] = number
        (ancestors[-1]["children"] if ancestors else roots).append(node)
        if "children" in node:
            ancestors.append(node)
    if len(roots) != 1 or not roots[0].get("children"):
        raise ValueError(f"{path}: expected one presentation title with nested sections and slides")
    return roots[0]
