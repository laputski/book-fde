from __future__ import annotations

import hashlib
import json
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any


def idempotency_key(session_id: str, step: int, tool: str, args: dict[str, Any]) -> str:
    payload = json.dumps({"s": session_id, "n": step, "t": tool, "a": args},
                         sort_keys=True, ensure_ascii=False)
    return hashlib.blake2b(payload.encode("utf-8"), digest_size=16).hexdigest()


@dataclass
class IdempotencyStore:
    """Stored results by key, each with a retention period."""
    now: Callable[[], float]
    ttl_s: float = 24 * 3600
    rows: dict[str, tuple[float, str]] = field(default_factory=dict)
    in_flight: set[str] = field(default_factory=set)

    def run(self, key: str, action: Callable[[], str]) -> str:
        entry = self.rows.get(key)
        if entry and self.now() - entry[0] < self.ttl_s:
            return entry[1]                          # a retry: a read instead of the action
        if key in self.in_flight:
            raise RuntimeError("the outcome of the action is not known yet: check the system of record")
        self.in_flight.add(key)
        result = action()                            # after a failure the key stays in flight
        self.rows[key] = (self.now(), result)
        self.in_flight.discard(key)
        return result


if __name__ == "__main__":
    clock = {"t": 0.0}
    created: list[str] = []

    def create_dispute() -> str:
        created.append(f"D-{len(created) + 1}")
        return created[-1]

    def lost_answer() -> str:
        create_dispute()
        raise TimeoutError("the adapter got no answer")

    store = IdempotencyStore(now=lambda: clock["t"])
    key = idempotency_key("sess-9", 4, "create_dispute", {"tx": "tx-42", "reason": "double charge"})
    first = store.run(key, create_dispute)
    second = store.run(key, create_dispute)             # a retry after a timeout
    assert first == second == "D-1" and created == ["D-1"]
    other = idempotency_key("sess-9", 5, "create_dispute", {"tx": "tx-42", "reason": "double charge"})
    assert store.run(other, create_dispute) == "D-2"    # a new step: a new intent
    clock["t"] += 25 * 3600
    assert store.run(key, create_dispute) == "D-3"      # the key has expired: a new action
    lost = idempotency_key("sess-9", 6, "create_dispute", {"tx": "tx-43", "reason": "double charge"})
    for attempt in (lost_answer, create_dispute):
        try:
            store.run(lost, attempt)
        except (TimeoutError, RuntimeError):
            pass
    assert created == ["D-1", "D-2", "D-3", "D-4"]      # unknown outcome: no repeat
    print("a retry within the retention period returns the stored result")
