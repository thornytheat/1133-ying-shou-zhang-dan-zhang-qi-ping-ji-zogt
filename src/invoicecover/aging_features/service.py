from csv import DictReader
from datetime import date
from .contracts import FEATURES, Vintage
from .engine import aggregate, fit_scaler, scaled_features, support_distance


def _read_periods(path, prediction_date, keep_unmatured):
    batches = []
    with path.open(newline="", encoding="utf-8-sig") as source:
        for row in DictReader(source):
            observed = date.fromisoformat(row["observed"])
            outcome = date.fromisoformat(row["outcome"])
            matured = outcome <= prediction_date
            if not matured and not keep_unmatured:
                continue
            if outcome <= observed:
                raise ValueError("账龄目标观测日必须晚于特征日")
            numbers = tuple(
                float(row[f"feature_{index}"]) for index in range(len(FEATURES))
            )
            batches.append(
                Vintage(
                    row["debtor"],
                    row["channel"],
                    observed,
                    (0, 0, 0, 0),
                    numbers,
                    0,
                    int(row["late"]) if matured else None,
                )
            )
    return tuple(sorted(batches, key=lambda item: (item.as_of, item.debtor)))


def training_periods(path, prediction_date):
    return _read_periods(path, prediction_date, keep_unmatured=False)


def maturity_periods(path, prediction_date):
    """保留观察期未满的户月，标签置空以便复盘显式剔除而非误当正常。"""
    return _read_periods(path, prediction_date, keep_unmatured=True)


def evidence(vintages):
    detail = []
    for row in vintages:
        detail.append(
            {
                "经销商": row.debtor,
                "未到期（分）": row.amounts[0],
                "1–30 天（分）": row.amounts[1],
                "31–60 天（分）": row.amounts[2],
                "61 天以上（分）": row.amounts[3],
                "十日内到期（分）": row.due_soon,
            }
        )
    past_due = sum(sum(row.amounts[1:]) for row in vintages)
    return {
        "title": "账龄特征",
        "summary": f"逾期未结 {past_due / 100:,.2f} 元",
        "records": detail,
    }
