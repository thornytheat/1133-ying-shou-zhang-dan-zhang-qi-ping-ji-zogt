from invoicecover.pipeline import run


def test_full_cycle_has_balanced_cash_and_auditable_holdbacks():
    result = run()
    assert len(result["stages"]) == 6
    assert result["stages"][-1]["cash"]["cents_gap"] == 0
    assert result["stages"][1]["quarantine"]
    assert result["metrics"]["未达评分支持"] >= 1
    assert len(result["series"]) >= 5


def test_capacity_changes_queue_but_preserves_posting_and_score():
    a = run(1)
    b = run(4)
    assert a["stages"][:4] == b["stages"][:4]
    assert a["metrics"]["进入复核"] <= 1
    assert b["metrics"]["进入复核"] >= 1


def test_holdout_review_reports_both_methods_and_flags_flip():
    holder = run()["stages"][-1]["holdout"]
    assert holder["结论"] == "证据不足"
    rows = {item["判法"]: item for item in holder["对照"]}
    assert rows["照实账"]["是否低估"] is False
    assert rows["一律当逾期"]["是否低估"] is True
    assert rows["照实账"]["原概率均值"] == rows["一律当逾期"]["原概率均值"]
    assert rows["一律当逾期"]["逾期率"] > rows["照实账"]["逾期率"]
    assert holder["催收结清户"] > 0


def test_holdout_review_is_independent_of_review_capacity():
    assert run(1)["stages"][-1]["holdout"] == run(100)["stages"][-1]["holdout"]

