from datetime import date
from invoicecover.aging_features.contracts import Vintage
from invoicecover.collection_vintage.contracts import HoldoutObservation, Verdict
from invoicecover.collection_vintage.engine import assess_holdout
from invoicecover.collection_vintage.service import (
    evidence,
    holdout_evidence,
    holdout_observations,
)
from invoicecover.repayment_clock.contracts import CashBook
from invoicecover.term_scorecard.contracts import DebtorScore


def row(probability, *, matured=True, overdue=False, cured=False, name="甲"):
    return HoldoutObservation(name, probability, matured, overdue, cured)


def observation(name, observed, overdue_ratio, target, raw=0.8):
    return Vintage(
        name,
        "渠道",
        observed,
        (0, 0, 0, 0),
        (0.5, overdue_ratio, 30, 40, 2, 1.0),
        0,
        target,
    )


def score(name, raw, probability):
    return DebtorScore(name, raw, probability, 0, "可评分", ())


def test_both_methods_agreeing_on_underestimation():
    result = assess_holdout([row(0.1, overdue=True) for _ in range(4)])
    assert result.verdict is Verdict.UNDERESTIMATED
    assert result.actual.underestimated and result.conservative.underestimated


def test_both_methods_agreeing_on_no_underestimation():
    result = assess_holdout([row(0.9) for _ in range(4)])
    assert result.verdict is Verdict.NOT_UNDERESTIMATED
    assert not result.actual.underestimated and not result.conservative.underestimated


def test_flip_between_methods_reports_insufficient_evidence():
    observations = [
        row(0.6, overdue=True),
        row(0.6, overdue=True),
        row(0.6, cured=True),
        row(0.6, cured=True),
    ]
    result = assess_holdout(observations)
    assert result.actual.actual_rate == 0.5
    assert result.conservative.actual_rate == 1.0
    assert result.actual.underestimated is False
    assert result.conservative.underestimated is True
    assert result.verdict is Verdict.INSUFFICIENT


def test_cured_rows_are_normal_under_actual_but_overdue_under_conservative():
    observations = [row(0.5, cured=True), row(0.5)]
    result = assess_holdout(observations)
    assert result.actual.actual_rate == 0.0
    assert result.conservative.actual_rate == 0.5
    assert result.cured == 1


def test_still_overdue_customers_count_in_both_methods():
    observations = [row(0.2, overdue=True, cured=True), row(0.4)]
    result = assess_holdout(observations)
    # 已逾期户在两种判法里都算逾期，cured 标记不会把它洗成正常。
    assert result.actual.actual_rate == 0.5
    assert result.conservative.actual_rate == 0.5


def test_unmatured_and_unsupported_month_rows_are_excluded_not_zeroed():
    observations = [
        row(0.5, overdue=True),
        row(0.5, matured=False),
        row(None),
        row(0.5),
    ]
    result = assess_holdout(observations)
    assert result.observations == 2
    assert result.excluded == 2
    assert result.actual.expected_rate == 0.5


def test_no_usable_rows_is_explicit_empty_not_undefined_underestimation():
    result = assess_holdout([row(None), row(0.5, matured=False)])
    assert result.verdict is Verdict.EMPTY
    assert result.observations == 0
    assert result.excluded == 2
    assert result.actual.actual_rate is None
    assert result.actual.expected_rate is None


def test_expected_rate_is_mean_of_raw_probability_not_calibrated():
    observations = [row(0.2, overdue=True), row(0.6, overdue=True)]
    result = assess_holdout(observations)
    assert result.actual.expected_rate == 0.4
    assert result.actual.actual_rate == 1.0


def test_holdout_observations_keep_only_scored_matured_months_after_split():
    periods = [
        observation("训练月", date(2026, 5, 1), 0.5, 1),
        observation("留出逾期", date(2026, 6, 1), 0.5, 1),
        observation("留出结清", date(2026, 7, 1), 0.2, 0),
        observation("未满期", date(2026, 8, 1), 0.2, None),
    ]
    scores = {
        "训练月": score("训练月", 0.7, 0.7),
        "留出逾期": score("留出逾期", 0.8, 0.9),
        "留出结清": score("留出结清", 0.3, 0.1),
        "未满期": score("未满期", 0.3, 0.1),
    }

    def predict(_card, record):
        return scores[record.debtor]

    observations = holdout_observations(
        periods, object(), date(2026, 6, 1), predict
    )
    assert [item.debtor for item in observations] == ["留出逾期", "留出结清", "未满期"]
    assert observations[0].raw_probability == 0.8
    assert observations[0].overdue is True
    assert observations[1].cured is True
    assert observations[2].matured is False


def test_out_of_support_month_has_no_raw_probability_and_is_excluded():
    periods = [observation("越界", date(2026, 6, 1), 0.5, 1)]
    observations = holdout_observations(
        periods, object(), date(2026, 6, 1), lambda _c, _r: score("越界", 0.99, None)
    )
    assert observations[0].raw_probability is None
    assert assess_holdout(observations).verdict is Verdict.EMPTY


def test_holdout_evidence_present_only_when_assessment_supplied():
    empty_cash = CashBook((), ())
    from invoicecover.collection_vintage.engine import cash_integrity, drift

    comparison = drift([0.2], [0.2])
    integrity = cash_integrity([], empty_cash)
    without = evidence(comparison, integrity, [], [])
    assert "holdout" not in without

    report = assess_holdout([row(0.6, cured=True)])
    document = evidence(comparison, integrity, [], [], report)
    assert document["holdout"]["结论"] == Verdict.INSUFFICIENT
    assert [item["判法"] for item in document["holdout"]["对照"]] == ["照实账", "一律当逾期"]
    assert "证据不足" in document["summary"]


def test_holdout_evidence_reports_excluded_and_cured_counts():
    report = assess_holdout(
        [row(0.5, overdue=True), row(None), row(0.5, matured=False), row(0.5, cured=True)]
    )
    document = holdout_evidence(report)
    assert document["剔除户月"] == 2
    assert document["催收结清户"] == 1
    assert document["有效户月"] == 2
