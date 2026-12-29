"""The icon is embedded in the page and repeats the mark of the top bar cell by cell."""
from __future__ import annotations

import base64
import re
import xml.etree.ElementTree as ET
from urllib.parse import unquote

from conftest import ROOT

HEAD = (ROOT / "parts" / "00-head.html").read_text(encoding="utf-8")


def mark_colours(head: str) -> list[str]:
    """The light-theme colour of every cell of the mark, in reading order."""
    light = dict(re.findall(r"--(\w+):\s*(#[0-9A-F]{6})", head.split("--tA", 1)[0]))
    rules = dict(re.findall(r"\.brand \.mark i(?:\.(\w+))?\{background:var\(--(\w+)\)", head))
    mark = re.search(r'<span class="mark"[^>]*>(.*?)</span>', head)[1]
    return [light[rules[name]] for name in re.findall(r'<i(?: class="(\w+)")?></i>', mark)]


def problems(head: str) -> list[str]:
    icons = dict(re.findall(r'<link rel="icon" type="([^"]+)"[^>]*href="([^"]+)"', head))
    if set(icons) != {"image/png", "image/svg+xml"}:
        return [f"icons: {sorted(icons)}"]
    external = [f"{kind}: not embedded" for kind, href in icons.items() if not href.startswith(f"data:{kind}")]
    if external:
        return external
    found = []
    if not base64.b64decode(icons["image/png"].split(",", 1)[1]).startswith(b"\x89PNG\r\n\x1a\n"):
        found.append("image/png: not a PNG")
    root = ET.fromstring(unquote(icons["image/svg+xml"].split(",", 1)[1]))
    if [cell.get("fill") for cell in root] != mark_colours(head):
        found.append("image/svg+xml: differs from the mark of the top bar")
    return found


def test_the_icon_is_embedded_and_repeats_the_mark():
    assert len(mark_colours(HEAD)) == 12
    assert problems(HEAD) == []


def test_bait_a_missing_an_external_and_a_different_icon_are_reported():
    assert problems(re.sub(r'<link rel="icon"[^>]*>', "", HEAD)) == ["icons: []"]
    assert problems(re.sub(r'href="data:image/png[^"]*"', 'href="favicon.png"', HEAD)) == ["image/png: not embedded"]
    changed = HEAD.replace('<i class="on"></i><i></i>', '<i></i><i class="on"></i>', 1)
    assert problems(changed) == ["image/svg+xml: differs from the mark of the top bar"]
