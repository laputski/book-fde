"""A narrow-screen rule is dead when an equally specific rule follows it."""
from __future__ import annotations

import re

from conftest import ROOT

HEAD = (ROOT / "parts" / "00-head.html").read_text(encoding="utf-8")


def rules(css: str) -> list[tuple[int, str, set[str]]]:
    return [(m.start(2), sel.strip(), {d.split(":", 1)[0].strip() for d in m[2].split(";") if ":" in d})
            for m in re.finditer(r"([^{}@]+)\{([^{}]*)\}", css) for sel in m[1].split(",")]


def dead_narrow_rules(head: str) -> list[str]:
    """Selector and property of every rule of a max-width block that a later top-level rule overrides."""
    css = re.sub(r"/\*.*?\*/", lambda m: " " * len(m[0]), "".join(re.findall(r"<style>(.*?)</style>", head, re.S)), flags=re.S)
    blocks = [(m.start(), m.end(), "max-width" in m[1], m[2])
              for m in re.finditer(r"@media([^{]*)\{((?:[^{}]*\{[^{}]*\})*[^{}]*)\}", css)]
    top = css
    for start, end, _, _ in blocks:
        top = top[:start] + " " * (end - start) + top[end:]
    base = rules(top)
    return [f"{sel}: {prop}" for _, end, narrow, body in blocks if narrow
            for _, sel, props in rules(body) for prop in sorted(props)
            if any(pos > end and other == sel and prop in declared for pos, other, declared in base)]


def test_no_narrow_rule_is_overridden():
    # Defect observed on 2026-12-29: at 375 px a long identifier in chapter 13 stretched the
    # page to 465 px, because the base rule of `code` followed the narrow one.
    assert dead_narrow_rules(HEAD) == []


def test_bait_base_rule_after_the_narrow_one():
    style = "<style>@media (max-width:620px){code{white-space:normal}}\ncode{color:red; white-space:nowrap}</style>"
    assert dead_narrow_rules(style) == ["code: white-space"]
    assert dead_narrow_rules("<style>code{white-space:nowrap}\n@media (max-width:620px){code{white-space:normal}}</style>") == []
