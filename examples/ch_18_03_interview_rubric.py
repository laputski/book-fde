from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from enum import StrEnum
from statistics import fmean

BAR = 2.5                                # проходной балл по каждому сигналу
DRIFT = 0.5                              # модуль смещения, начиная с которого нужна калибровка


class Signal(StrEnum):
    BUILDING = "разработка"
    OPERATING = "эксплуатация"
    JUDGEMENT = "работа с заказчиком"
    COMMUNICATION = "коммуникация"


ANCHORS: dict[Signal, tuple[str, str, str, str]] = {   # якоря для оценок 1, 2, 3, 4
    Signal.BUILDING: ("решение не работает", "работает на примере, граничные случаи не проверены",
                      "граничные случаи и ошибки обработаны, есть тест",
                      "как 3, и качество измерено"),
    Signal.OPERATING: ("не знает, что было после выпуска", "описывает инцидент, не называя причины",
                       "находит причину по трассам", "как 3, и меняет процесс"),
    Signal.JUDGEMENT: ("соглашается на любой объём работ", "видит конфликт, вариантов не предлагает",
                       "предлагает варианты и называет цену каждого",
                       "как 3, и сужает объём, сохраняя доверие"),
    Signal.COMMUNICATION: ("адресат не понимает решения", "понятно инженеру, но не руководителю",
                           "понятно обоим, вывод в начале", "как 3, и глубина по реакции адресата"),
}
STAGES = {"practical": Signal.BUILDING, "scenario": Signal.JUDGEMENT,
          "deep_dive": Signal.OPERATING, "collaboration": Signal.COMMUNICATION}


@dataclass(frozen=True)
class Score:
    candidate: str
    interviewer: str
    signal: Signal
    value: int
    evidence: str                        # наблюдение, по которому выбран якорь

    def __post_init__(self) -> None:
        if not 1 <= self.value <= len(ANCHORS[self.signal]):
            raise ValueError(f"оценка {self.value} вне шкалы 1–4")
        if not self.evidence.strip():
            raise ValueError("оценка без наблюдения не принимается")


def offsets(scores: list[Score]) -> dict[str, float]:
    """Среднее отклонение интервьюера от остальных интервьюеров на общих случаях."""
    items: defaultdict[tuple[str, Signal], dict[str, int]] = defaultdict(dict)
    for s in scores:
        items[(s.candidate, s.signal)][s.interviewer] = s.value
    deltas: defaultdict[str, list[float]] = defaultdict(list)
    for marks in items.values():
        for who, value in marks.items():
            others = [v for w, v in marks.items() if w != who]
            if others:                   # оценку поставил один человек: сравнивать не с кем
                deltas[who].append(value - fmean(others))
    return {who: round(fmean(d), 2) for who, d in sorted(deltas.items())}


def profile(scores: list[Score], candidate: str,
            shift: dict[str, float] | None = None) -> dict[Signal, float]:
    shift = shift or {}
    per_signal: defaultdict[Signal, list[float]] = defaultdict(list)
    for s in scores:
        if s.candidate == candidate:
            per_signal[s.signal].append(s.value - shift.get(s.interviewer, 0.0))
    return {sig: round(fmean(v), 2) for sig, v in per_signal.items()}


def decide(scores: list[Score], candidate: str, drift: dict[str, float]) -> str:
    raw = profile(scores, candidate)
    if missing := [str(sig) for sig in Signal if sig not in raw]:
        return "нет решения, не измерены сигналы: " + ", ".join(missing)
    adjusted = profile(scores, candidate, drift)
    if unstable := [str(sig) for sig in Signal if (raw[sig] >= BAR) != (adjusted[sig] >= BAR)]:
        return "измерить повторно: " + ", ".join(unstable)
    return "нанять" if min(raw.values()) >= BAR else "не нанимать"


if __name__ == "__main__":
    assert len(set(STAGES.values())) == len(STAGES) == len(Signal)   # этап = один сигнал
    panel = ["Анна", "Борис", "Вера", "Глеб"]
    calibration = [Score(rec, who, Signal.BUILDING, v, "запись упражнения")
                   for rec, values in (("rec-1", (2, 3, 2, 2)), ("rec-2", (3, 4, 3, 3)),
                                       ("rec-3", (1, 2, 1, 1)))
                   for who, v in zip(panel, values, strict=True)]
    offs = offsets(calibration)
    assert offs == {"Анна": -0.33, "Борис": 1.0, "Вера": -0.33, "Глеб": -0.33}
    drift = {who: o for who, o in offs.items() if abs(o) >= DRIFT}
    assert drift == {"Борис": 1.0}

    loop = [Score("К-41", "Борис", Signal.BUILDING, 3, "граничные случаи под тестом, метрики нет"),
            Score("К-41", "Глеб", Signal.OPERATING, 3, "нашёл причину по трассе"),
            Score("К-41", "Вера", Signal.JUDGEMENT, 4, "предложил варианты и назвал их цену"),
            Score("К-41", "Анна", Signal.COMMUNICATION, 3, "вывод в первой фразе"),
            Score("К-42", "Анна", Signal.BUILDING, 3, "граничные случаи обработаны"),
            Score("К-42", "Вера", Signal.JUDGEMENT, 3, "назвал цену лишнего объёма работ"),
            Score("К-42", "Анна", Signal.COMMUNICATION, 3, "понятно обоим")]
    assert decide(loop, "К-41", drift) == "измерить повторно: разработка"
    assert decide(loop, "К-42", drift) == "нет решения, не измерены сигналы: эксплуатация"
    loop.append(Score("К-42", "Глеб", Signal.OPERATING, 2, "описал инцидент, причину не назвал"))
    assert decide(loop, "К-42", drift) == "не нанимать"
    for bad in ((5, "наблюдение"), (3, " ")):
        try:
            Score("К-43", "Анна", Signal.BUILDING, *bad)
            raise AssertionError("недопустимая оценка принята")
        except ValueError:
            pass
    print("смещения интервьюеров:", offs, "· К-41:", decide(loop, "К-41", drift))
