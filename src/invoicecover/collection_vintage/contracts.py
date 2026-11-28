from dataclasses import dataclass
from enum import StrEnum


class Alarm(StrEnum):
    STABLE = "稳定"
    MONITOR = "观察"
    HOLD = "暂停自动执行"
    EMPTY = "无可比样本"


class Verdict(StrEnum):
    UNDERESTIMATED = "低估"
    NOT_UNDERESTIMATED = "未低估"
    INSUFFICIENT = "证据不足"
    EMPTY = "无可比样本"


@dataclass(frozen=True)
class PerformanceBin:
    lower: float
    upper: float
    reference: int
    current: int
    contribution: float


@dataclass(frozen=True)
class DriftReport:
    population_shift: float | None
    bins: tuple[PerformanceBin, ...]
    alarm: Alarm
    excluded: int


@dataclass(frozen=True)
class CashIntegrity:
    cents_in: int
    cents_paid: int
    cents_open: int
    cents_gap: int
    invoice_count: int


@dataclass(frozen=True)
class HoldoutObservation:
    debtor: str
    raw_probability: float | None
    matured: bool
    overdue: bool
    cured: bool


@dataclass(frozen=True)
class HoldoutAssessment:
    method: str
    observations: int
    actual_rate: float | None
    expected_rate: float | None
    underestimated: bool | None


@dataclass(frozen=True)
class UnderestimationReport:
    actual: HoldoutAssessment
    conservative: HoldoutAssessment
    verdict: Verdict
    observations: int
    cured: int
    excluded: int
