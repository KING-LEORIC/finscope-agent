"""v7.3 공통 계정 모델에서 6종 재무지표를 Decimal로 계산한다."""

import re
from decimal import ROUND_HALF_UP, Context, Decimal, localcontext
from typing import cast

from app.core.internal_models import (
    AccountBundle,
    AccountKey,
    MetricKey,
    Period,
    Status,
    Value,
)
from app.core.semantic_rules import METRIC_KEYS, PERIODS

_CURRENT_ACCOUNTS: dict[MetricKey, tuple[AccountKey, ...]] = {
    "operating_margin": ("operating_income", "revenue"),
    "net_margin": ("net_income", "revenue"),
    "debt_ratio": ("liabilities", "equity"),
    "current_ratio": ("current_assets", "current_liabilities"),
    "revenue_growth": ("revenue",),
    "roe": ("net_income", "equity"),
}
_PRIOR_ACCOUNT: dict[MetricKey, AccountKey] = {
    "revenue_growth": "revenue",
    "roe": "equity",
}
_FAILURE_ORDER: tuple[Status, ...] = (
    "UNAVAILABLE_PERIOD",
    "MISSING_ACCOUNT",
    "INVALID_AMOUNT",
    "AMBIGUOUS_ACCOUNT",
    "PERIOD_MISMATCH",
    "MISSING_AMOUNT",
    "INVALID_DENOMINATOR",
)
_TERM_LABEL = re.compile(r"제?([0-9]+)기")
_CALCULATION_CONTEXT = Context(prec=50, rounding=ROUND_HALF_UP)


def calculate_metrics(bundle: AccountBundle) -> tuple[Value, ...]:
    """기업 1곳의 지표 18개를 지표 정의 순서와 오래된 기간순으로 반환한다."""
    accounts = {(account.key, account.period): account for account in bundle.accounts}
    results = []
    with localcontext(_CALCULATION_CONTEXT):
        for key in cast(tuple[MetricKey, ...], METRIC_KEYS):
            for index, period in enumerate(cast(tuple[Period, ...], PERIODS)):
                current = tuple(
                    accounts[account, period] for account in _CURRENT_ACCOUNTS[key]
                )
                prior = None
                if key in _PRIOR_ACCOUNT and index > 0:
                    prior = accounts[_PRIOR_ACCOUNT[key], PERIODS[index - 1]]
                results.append(_derive_metric(key, period, current, prior))
    return tuple(results)


def normalize_period_label(label: str | None) -> int | str | None:
    """공백을 제거하고 명확한 기수만 숫자로 해석한다."""
    compact = "".join(label.split()) if label else ""
    match = _TERM_LABEL.fullmatch(compact)
    return int(match[1]) if match else compact or None


def _derive_metric(
    key: MetricKey,
    period: Period,
    current: tuple[Value, ...],
    prior: Value | None,
) -> Value:
    """입력의 기간과 금액을 확인하고 실패 시에도 근거와 경고를 보존한다."""
    inputs = (*current, prior) if prior is not None else current
    failures = {account.status for account in inputs if account.status != "OK"}
    if key in _PRIOR_ACCOUNT and prior is None:
        failures.add("UNAVAILABLE_PERIOD")

    # 계정이 없어서 생성된 슬롯은 기수 비교에 사용할 원문이 없다.
    labels = [
        account.period_label
        for account in current
        if account.status != "MISSING_ACCOUNT"
    ]
    normalized = [normalize_period_label(label) for label in labels]
    period_label = None
    if normalized:
        if normalized[0] is None or any(label != normalized[0] for label in normalized):
            failures.add("PERIOD_MISMATCH")
        else:
            period_label = labels[0]
    if prior is not None and prior.status != "MISSING_ACCOUNT" and normalized:
        current_term = normalize_period_label(period_label)
        prior_term = normalize_period_label(prior.period_label)
        consecutive = (
            isinstance(current_term, int)
            and isinstance(prior_term, int)
            and current_term == prior_term + 1
        )
        if not consecutive:
            failures.add("PERIOD_MISMATCH")

    # ROE는 평균 계산 전에 현재 자본과 직전 자본을 각각 검증한다.
    denominators = inputs[1:]
    if any(
        account.status == "OK" and account.value is not None and account.value <= 0
        for account in denominators
    ):
        failures.add("INVALID_DENOMINATOR")

    reasons = tuple(reason for reason in _FAILURE_ORDER if reason in failures)
    evidence_ids = tuple(
        dict.fromkeys(ev for account in inputs for ev in account.evidence_ids)
    )
    input_warnings = (warning for account in inputs for warning in account.warnings)
    warnings = tuple(dict.fromkeys((*reasons, *input_warnings)))
    value = None if reasons else _evaluate_formula(key, inputs)
    return Value(
        key=key,
        period=period,
        period_label=period_label,
        value=value,
        unit="%",
        status=reasons[0] if reasons else "OK",
        evidence_ids=evidence_ids,
        warnings=warnings,
    )


def _evaluate_formula(key: MetricKey, inputs: tuple[Value, ...]) -> Decimal:
    """검증된 금액으로 퍼센트를 계산하고 표시 반올림은 HTTP 계층에 맡긴다."""
    numerator = cast(Decimal, inputs[0].value)
    denominator = cast(Decimal, inputs[1].value)
    if key == "revenue_growth":
        numerator -= denominator
    elif key == "roe":
        denominator = (denominator + cast(Decimal, inputs[2].value)) / 2
    return numerator * 100 / denominator
