from dataclasses import asdict
from .contracts import HoldoutObservation, UnderestimationReport
from .engine import assess_holdout, cash_integrity, drift, group_terms


def evidence(comparison, integrity, vintages, decisions, underestimation=None):
    details = [
        {
            "风险下界": row.lower,
            "风险上界": row.upper,
            "历史": row.reference,
            "当前": row.current,
            "变化量": round(row.contribution, 5),
        }
        for row in comparison.bins
    ]
    channel_evidence = [
        {"渠道": channel, "决定": term, "户数": count, "余额（分）": exposure}
        for channel, term, count, exposure in group_terms(vintages, decisions)
    ]
    summary = f"{comparison.alarm}，账款差额 {integrity.cents_gap} 分"
    document = {
        "title": "回款复盘",
        "summary": summary,
        "records": details,
        "cash": asdict(integrity),
        "terms_by_channel": channel_evidence,
        "psi": comparison.population_shift,
        "unsupported": comparison.excluded,
    }
    if underestimation is not None:
        document["holdout"] = holdout_evidence(underestimation)
        document["summary"] = f"{summary}，留出期低估：{underestimation.verdict}"
    return document


def historical_probabilities(model):
    return tuple(row.probability for row in model.bands for _ in range(row.loans))


def underestimation(observations):
    return assess_holdout(observations)


def holdout_observations(periods, card, split, predict):
    """留出期户月 → 低估核查观测。

    `periods` 保留观察期未满的户月（标签为空），由核查环节显式剔除。特征取自
    户月快照，在出分日冻结：出分日后才入账的晚到回款不会回填账龄，避免特征
    泄漏。原始概率用未校准的线性得分——保序校准的分箱正是在留出期上拟合，直接
    用校准概率会自证。
    """
    observations = []
    for record in periods:
        if record.as_of < split:
            continue
        score = predict(card, record)
        # 超出训练包络则没有原始概率，显式剔除。
        raw = score.percentile if score.probability is not None else None
        matured = record.target is not None
        overdue = record.target == 1
        # 观察时已有逾期未结、最终却未逾期：到期前催收后按期结清。
        cured = record.target == 0 and record.values[1] > 0
        observations.append(
            HoldoutObservation(record.debtor, raw, matured, overdue, cured)
        )
    return tuple(observations)


def holdout_evidence(report: UnderestimationReport):
    def row(assessment):
        return {
            "判法": assessment.method,
            "有效户月": assessment.observations,
            "逾期率": _ratio(assessment.actual_rate),
            "原概率均值": _ratio(assessment.expected_rate),
            "是否低估": assessment.underestimated,
        }

    return {
        "结论": report.verdict,
        "有效户月": report.observations,
        "催收结清户": report.cured,
        "剔除户月": report.excluded,
        "对照": [row(report.actual), row(report.conservative)],
    }


def _ratio(value):
    return None if value is None else round(value, 5)
