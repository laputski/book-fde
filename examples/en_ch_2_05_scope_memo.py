from __future__ import annotations

from dataclasses import dataclass

WORD_LIMIT = 320          # one page the sponsor will read to the end


@dataclass(frozen=True)
class Metric:
    name: str
    baseline: str         # the value measured before the pilot
    target: str           # the acceptance threshold
    dataset: str          # what we measure on, so that the result can be reproduced

    def line(self) -> str:
        return f"{self.name}: {self.baseline} → {self.target}; dataset: {self.dataset}"


@dataclass(frozen=True)
class Memo:
    customer: str
    decision: str
    in_scope: tuple[str, ...]
    out_of_scope: tuple[str, ...]
    metrics: tuple[Metric, ...]
    constraints: tuple[str, ...]
    money: tuple[str, ...]
    approvers: tuple[str, ...]


def section(title: str, items: tuple[str, ...]) -> str:
    return title + "\n" + "\n".join(f"- {item}" for item in items)


def render(memo: Memo) -> str:
    return "\n\n".join([
        f"{memo.customer}. Decision: {memo.decision}",
        section("In the pilot:", memo.in_scope),
        section("Not in the pilot:", memo.out_of_scope),
        section("How we will check:", tuple(m.line() for m in memo.metrics)),
        section("Constraints:", memo.constraints),
        section("Money:", memo.money),
        section("Approvers:", memo.approvers),
    ])


def words(text: str) -> int:
    return sum(1 for w in text.split() if any(c.isalnum() for c in w))


if __name__ == "__main__":
    memo = Memo(
        customer="Nordbank Regional",
        decision="a pilot of answer suggestions in the cards queue: 20 operators from week 5, the whole queue from week 8",
        in_scope=("an answer suggested from the knowledge base inside the operator desktop",
                  "reading accounts and case history on behalf of the operator",
                  "a call summary the operator edits and stores in the CRM"),
        out_of_scope=("answering the customer without an operator", "writing to core banking",
                      "the card-block, mortgage and business queues"),
        metrics=(
            Metric("average handling time", "372 s", "at most 335 s",
                   "400 calls from the cards queue in March"),
            Metric("share of summaries accepted without edits", "0", "at least 0.80",
                   "200 calls labelled by a supervisor"),
            Metric("cost per case", "3.20 EUR", "at most 3.00 EUR",
                   "billing and call log for the fourth month of the roll-out"),
        ),
        constraints=("personal data is processed only inside the region "
                     "(chief information security officer)",
                     "a decision visible to the customer is confirmed by a human (compliance function)",
                     "core banking is unavailable from 02:00 to 04:00 (platform owner)"),
        money=("development 240,000 EUR, operation 11,000 EUR per month",
               "break-even in month four of the roll-out, with 70% coverage in month three"),
        approvers=("the chief technology officer as sponsor",
                   "the chief information security officer as owner of the perimeter",
                   "the head of the contact centre as owner of the metric"),
    )
    text = render(memo)
    assert words(text) <= WORD_LIMIT, words(text)
    for m in memo.metrics:
        assert all(v and v in text for v in (m.name, m.baseline, m.target, m.dataset))
    assert text.count("→") == len(memo.metrics)          # a baseline and a threshold for each metric
    assert all(memo.in_scope) and all(memo.out_of_scope)
    print(words(text), "words, metrics", len(memo.metrics), "· the pilot boundary is stated from both sides")
