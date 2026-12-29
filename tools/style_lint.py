#!/usr/bin/env python3
"""House style of the book's prose, enforced where a machine can decide.

English text replaces em dashes with verbs, so any em dash (U+2014) outside
code listings is reported with its file, line and context: in headings,
paragraphs, table cells, captions and diagram labels alike. Russian grammar
requires a dash between a nominal subject and a nominal predicate ("Агент —
цикл с бюджетом") and in place of an omitted verb, so the Russian locale is
checked for the two misuses a machine can decide: a pair of dashes that sets
off a parenthesis, and a dash without spaces around it.
A diagram referred to by number in the text ("диаграмма 3", "Diagram 15")
is reported too: the build numbers diagrams across the whole book, so a
number written by hand is wrong as soon as a chapter moves. So is a caption
whose text follows the diagram number without a space. A Russian chapter is
also checked for terms the glossary of CONTRIBUTING.md translates: the English
original may stand in brackets, in code and in the title of a source. Code
listings (<pre>…</pre>) and fenced Markdown code blocks are exempt.

Usage: tools/style_lint.py [source files…]
       (default: parts/, private/parts/ and the repository's Markdown documents)
Exit codes: 0 — clean; 8 — violations, report on stdout.
"""
from __future__ import annotations

import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
PRE = re.compile(r"<pre>.*?</pre>|^```.*?^```", re.S | re.M)
DOCUMENTS = ("README.md", "README.ru.md", "CONTRIBUTING.md")
DASH = "—"
DIAGRAM_NUMBER = re.compile(r"(?<![\w{])(?:[Дд]иаграм\w*|[Dd]iagrams?)\s+\d+|\{\{DIA\}\}\.</b>(?=\S)")
# The English locale uses British spelling. Lower-case American forms are
# reported outside code, attributes and the titles of cited sources; proper
# names are capitalised ("World Health Organization") and therefore pass.
AMERICAN = re.compile(
    r"\b(?:behavior\w*|organiz\w*|artifact\w*|modeling|modeled|catalogs?|analyz\w*|optimiz\w*"
    r"|prioritiz\w*|normaliz\w*|serializ\w*|summariz\w*|utiliz\w*|minimiz\w*|maximiz\w*|recogniz\w*"
    r"|standardiz\w*|centraliz\w*|authoriz\w*|categoriz\w*|visualiz\w*|customiz\w*|finaliz\w*"
    r"|initializ\w*|tokeniz\w*|favor\w*|color\w*|labeled|labeling|canceled|canceling|percent)\b")
AMERICAN_ALLOWED = ("AWS organization",)
# What may stand between two dashes of one Russian sentence: a clause boundary
# or the end of a block. Without either, the two dashes set off a parenthesis.
CLAUSE_END = re.compile(r"[.,;:!?…]|</(?:p|li|h[1-6]|td|th|dt|dd|text|summary|figcaption|div|b|title)>")
# English words and transliterations that have a Russian equivalent in the glossary.
UNTRANSLATED = re.compile(
    r"(?<![\w./@-])(?:pipelines?|retrieval|chunk(?:s|ing)?|rerank(?:er|ers|ing)|staffing|roadmap|squad|legacy"
    r"|governance|benchmarks?|replay|resume|principal|scoping|feature requests?|presales|tool calling|agent-assist"
    r"|red[- ]teaming|barge-in|streaming|chargeback|utili[sz]ation|on-prem|open-weights|self-reflection|co-building"
    r"|golden probe|release bundle|kill switch|confused deputy|allow-list|workflow|silos?|evals?|side effects?"
    r"|handover|hiring loop|frontier|endpoints?)(?![\w/-]|\.\w)"
    r"|\b(?:пайплайн|реранк|утилизаци|офицер|вендор|стаффинг|чанк|чарджбек|батч|бриф|инференс|промптинг|воркфло"
    r"|легаси|эндпоинт|аларм|бизнес-кейс|стриминг)\w*", re.I)
# Product names and the operation name of an OpenTelemetry span keep their spelling.
TERM_ALLOWED = ("Agent Retrieval", "Agent retrieval", "Platform Evals", "retrieval kb-consumer")
TERM_EXEMPT = re.compile(r'<!--.*?-->|<code>.*?</code>|<a class="src"[^>]*>.*?</a>|<span class="(?:file|en)">.*?</span>'
                         r'|\([^()<>]*\)|\s(?!aria-label=|data-caption=)[\w-]+="[^"]*"', re.S)
NOT_PROSE = re.compile(r'<pre>.*?</pre>|<code>.*?</code>|<a class="src"[^>]*>.*?</a>|<span class="file">.*?</span>'
                       r'|\s[\w-]+="[^"]*"', re.S)


def russian_dashes(masked: str) -> list[re.Match[str]]:
    """Dashes of a Russian text that lack spaces or close a parenthetical pair."""
    found: list[re.Match[str]] = []
    previous: re.Match[str] | None = None
    for m in re.finditer(DASH, masked):
        unspaced = not masked[m.start() - 1:m.start()].isspace() or not masked[m.end():m.end() + 1].isspace()
        paired = previous is not None and not CLAUSE_END.search(masked[previous.end():m.start()])
        if unspaced or paired:
            found.append(m)
        previous = None if paired else m
    return found


def violations(text: str, english: bool = False, russian: bool = False,
               terms: bool = True) -> list[tuple[int, str]]:
    """(line, context) for every hand-written diagram number and every misused em dash
    outside code (in a Russian file a grammatical dash passes, elsewhere none does), and,
    for an English file, every American spelling outside code and cited titles, and, for
    a Russian file, every term the glossary translates (unless terms is off)."""
    masked = PRE.sub(lambda m: re.sub(r"[^\n]", " ", m.group(0)), text)
    dashes = russian_dashes(masked.replace("&nbsp;", "     \u00a0")) if russian else list(re.finditer(DASH, masked))
    found = [*dashes, *DIAGRAM_NUMBER.finditer(masked)]
    if english:
        for allowed in AMERICAN_ALLOWED:
            masked = masked.replace(allowed, " " * len(allowed))
        prose = NOT_PROSE.sub(lambda m: re.sub(r"[^\n]", " ", m.group(0)), masked)
        found += list(AMERICAN.finditer(prose))
    if russian and terms:
        prose = TERM_EXEMPT.sub(lambda m: re.sub(r"[^\n]", " ", m.group(0)), masked)
        for allowed in TERM_ALLOWED:
            prose = prose.replace(allowed, " " * len(allowed))
        found += list(UNTRANSLATED.finditer(prose))
    out: list[tuple[int, str]] = []
    for m in sorted(found, key=lambda m: m.start()):
        line = masked.count("\n", 0, m.start()) + 1
        start = max(0, m.start() - 40)
        context = re.sub(r"<[^>]+>", "", text[start:m.end() + 30]).replace("\n", " ")
        out.append((line, context.strip()))
    return out


def default_files() -> list[pathlib.Path]:
    """Chapter sources of both builds plus the Markdown documents of the repository."""
    chapters = list((ROOT / "parts").glob("*/*.html")) + list((ROOT / "private" / "parts").glob("*/*.html"))
    return sorted(chapters) + [ROOT / name for name in DOCUMENTS if (ROOT / name).exists()]


def main() -> int:
    args = sys.argv[1:]
    files = [pathlib.Path(a) for a in args] if args else default_files()
    report: list[str] = []
    for f in files:
        english = "en" in f.parts and f.suffix == ".html"
        russian = ("ru" in f.parts and f.suffix == ".html") or f.name == "README.ru.md"
        for line, context in violations(f.read_text(encoding="utf-8"), english, russian, terms=f.suffix == ".html"):
            report.append(f"- {f.relative_to(ROOT) if f.is_absolute() else f}:{line}: …{context}…")
    if not report:
        print(f"style: ok ({len(files)} files)")
        return 0
    print("## Misused em dashes (English: replace with verbs; Russian: no parenthetical pairs), hand-written diagram numbers (refer to the section)"
          ", American spellings in the English locale (use British forms)"
          " or untranslated terms in the Russian locale (see the glossary in CONTRIBUTING.md)\n")
    print("\n".join(report))
    return 8


if __name__ == "__main__":
    sys.exit(main())
