from __future__ import annotations

import heapq
from dataclasses import dataclass, field

ONLINE, BATCH = 0, 1                       # меньшее число извлекается раньше


@dataclass
class TokenBucket:
    """Ограничитель по токенам: скорость пополнения и ёмкость для всплесков."""
    rate: float                            # токенов в секунду: квота в минуту / 60
    burst: float                           # сколько можно потратить разом
    level: float = 0.0
    updated: float = 0.0

    def take(self, n: int, now: float, keep: float = 0.0) -> bool:
        self.level = min(self.burst, self.level + (now - self.updated) * self.rate)
        self.updated = now
        if self.level - n < keep:
            return False
        self.level -= n
        return True


@dataclass(order=True)
class Job:
    priority: int
    seq: int
    tokens: int = field(compare=False)
    name: str = field(compare=False)


@dataclass
class Scheduler:
    bucket: TokenBucket
    batch_limit: int                       # предел очереди документов, сверх него отказ
    online_reserve: float                  # токены ведра, недоступные документам
    heap: list[Job] = field(default_factory=list)
    seq: int = 0
    batch_waiting: int = 0

    def reserve_for(self, priority: int) -> float:
        return 0.0 if priority == ONLINE else self.online_reserve

    def submit(self, name: str, tokens: int, priority: int) -> bool:
        if tokens > self.bucket.burst - self.reserve_for(priority):
            raise ValueError(f"{name}: {tokens} токенов никогда не пройдут ограничитель")
        if priority == BATCH and self.batch_waiting >= self.batch_limit:
            return False                   # обратное давление: производитель ждёт
        self.seq += 1
        heapq.heappush(self.heap, Job(priority, self.seq, tokens, name))
        if priority == BATCH:
            self.batch_waiting += 1
        return True

    def dispatch(self, now: float) -> list[str]:
        sent: list[str] = []
        while self.heap:
            job = self.heap[0]
            if not self.bucket.take(job.tokens, now, self.reserve_for(job.priority)):
                break                      # голова очереди ждёт пополнения
            heapq.heappop(self.heap)
            if job.priority == BATCH:
                self.batch_waiting -= 1
            sent.append(job.name)
        return sent


if __name__ == "__main__":
    bucket = TokenBucket(rate=1_000, burst=12_000, level=12_000)
    sched = Scheduler(bucket, batch_limit=20, online_reserve=5_000)
    accepted = [sched.submit(f"b{i}", 1_200, BATCH) for i in range(30)]
    assert accepted.count(False) == 10                  # десять документов не приняты
    assert sched.dispatch(now=0.0) == [f"b{i}" for i in range(5)]
    assert bucket.level >= 5_000                        # резерв онлайн-запросов не тронут

    sched.submit("inspect-17", 3_500, ONLINE)           # запрос инженера у линии
    assert sched.dispatch(now=0.5)[0] == "inspect-17"   # раньше пятнадцати документов очереди

    sent, t = 5, 0.5
    while sched.heap:
        t += 1.0
        sent += len(sched.dispatch(now=t))
    assert (sent, t) == (20, 20.5)
    assert sched.submit("b30", 1_200, BATCH)            # очередь освободилась
    try:
        sched.submit("b-long", 8_000, BATCH)            # меньше ведра, но больше ведра без резерва
        raise AssertionError("документ, который не пройдёт никогда, принят в очередь")
    except ValueError:
        pass
    print(f"20 документов обработаны за {t:.1f} с, онлайн-запрос не ждал")
