"""동일 보고 기준의 기업을 비교하고 항목별 차이를 계산한다."""

from collections.abc import Callable
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Context, Decimal, localcontext
from typing import cast

from app.core.errors import IncompatibleBasisError, ValidationDomainError
from app.core.internal_models import (
    CompanyRef,
    CompareRequest,
    CompareResult,
    DetailResult,
    Difference,
    Key,
    Period,
    Value,
)
from app.core.semantic_rules import ALL_KEYS, UNIT_WARNING

_BASIS_FIELDS = ("currency", "fs_div", "bsns_year", "reprt_code")
_COMPARISON_CONTEXT = Context(prec=50, rounding=ROUND_HALF_UP)
_PERIOD_WARNING = "PERIOD_BASIS_UNVERIFIED"


@dataclass(frozen=True)
class RankedValue:
    """동일 항목의 기업별 값과 비교 가능한 값 사이에서의 순위."""

    company: CompanyRef
    point: Value  # 순위 산정에서 제외된 경우에도 원래 상태와 근거를 보존한다.
    value: Decimal | None  # 순위 산정에 사용할 수 있는 원값만 담는다.
    rank: int | None  # 유효값이 한 개뿐이면 값은 표시하되 순위를 매기지 않는다.


def rank_comparison(comparison: CompareResult) -> dict[Key, tuple[RankedValue, ...]]:
    """비교가 승인된 기업 전체의 값을 같은 기간과 항목으로 묶어 순위를 매긴다."""
    # 통화와 보고 기준은 compare_financials에서 검증한다. 기업코드는 동률의 표시 순서를 고정한다.
    companies = sorted(
        comparison.companies, key=lambda detail: detail.company.corp_code
    )
    values = [
        (detail.company, _values_for_period(detail, comparison.period))
        for detail in companies
    ]
    return {
        key: _rank_values([(company, points[key]) for company, points in values])
        for key in cast(tuple[Key, ...], ALL_KEYS)
    }


def _rank_values(values: list[tuple[CompanyRef, Value]]) -> tuple[RankedValue, ...]:
    """근거가 있는 값을 Decimal 원값으로 정렬하고 결측 기업도 남긴다."""
    available: list[tuple[Decimal, CompanyRef, Value]] = []
    missing = []
    for company, point in values:
        if (
            point.status == "OK"
            and point.value is not None
            and point.value.is_finite()
            and point.evidence_ids
        ):
            available.append((point.value, company, point))
        else:
            missing.append(RankedValue(company, point, None, None))

    # 표시용으로 반올림하기 전의 Decimal 값으로 정렬한다. 동률이면 1, 1, 3처럼 순위를 매긴다.
    available.sort(key=lambda item: item[0], reverse=True)
    ranked = []
    previous = None
    rank = 0
    for index, (value, company, point) in enumerate(available, 1):
        if value != previous:
            rank = index
        ranked.append(
            RankedValue(company, point, value, rank if len(available) > 1 else None)
        )
        previous = value
    return (*ranked, *missing)


def compare_financials(
    request: CompareRequest, get_detail: Callable[[str], DetailResult]
) -> CompareResult:
    """입력 순서를 유지하고 첫 기업 대비 각 대상의 15개 항목 차이를 반환한다."""
    corp_codes = request["corp_codes"]
    _validate_selection(corp_codes)
    base, *targets = (get_detail(code) for code in corp_codes)
    _validate_basis(base.company, tuple(target.company for target in targets))

    period = request["period"]
    base_values = _values_for_period(base, period)
    differences: list[Difference] = []
    with localcontext(_COMPARISON_CONTEXT):
        for target in targets:
            target_values = _values_for_period(target, period)
            differences.extend(
                _difference(
                    base.company, target.company, base_values[key], target_values[key]
                )
                for key in cast(tuple[Key, ...], ALL_KEYS)
            )

    companies = (base, *targets)
    # 보고서 기준이 같아도 실제 결산기간과 통화 단위 배율은 확인되지 않았다.
    warnings = dict.fromkeys(
        warning for company in companies for warning in company.warnings
    )
    warnings.update(dict.fromkeys((UNIT_WARNING, _PERIOD_WARNING)))
    return CompareResult(
        period=period,
        companies=companies,
        differences=tuple(differences),
        warnings=tuple(warnings),
    )


def _validate_selection(corp_codes: list[str]) -> None:
    """내부 호출에서도 저장소 조회 전에 선택 개수와 중복을 검증한다."""
    if not 2 <= len(corp_codes) <= 5:
        message = "비교할 기업을 2~5개 선택해야 합니다."
    elif len(set(corp_codes)) != len(corp_codes):
        message = "비교할 기업코드는 중복될 수 없습니다."
    else:
        return
    raise ValidationDomainError(
        message=message, issues=[{"loc": ["corp_codes"], "message": message}]
    )


def _validate_basis(base: CompanyRef, targets: tuple[CompanyRef, ...]) -> None:
    """각 대상의 비교 기준을 확인하고 불일치 필드와 기업코드를 모은다."""
    mismatches = []
    for target in targets:
        fields = [
            field
            for field in _BASIS_FIELDS
            if getattr(target, field) != getattr(base, field)
        ]
        if fields:
            mismatches.append({"corp_code": target.corp_code, "fields": fields})
    if mismatches:
        raise IncompatibleBasisError(
            details={"base_corp_code": base.corp_code, "mismatches": mismatches}
        )


def _values_for_period(detail: DetailResult, period: Period) -> dict[Key, Value]:
    """상세 응답에서 비교 요청의 기간에 해당하는 계정과 지표를 꺼낸다."""
    return {
        point.key: point
        for point in detail.accounts + detail.metrics
        if point.period == period
    }


def _difference(
    base: CompanyRef, target: CompanyRef, baseline: Value, point: Value
) -> Difference:
    """정밀도를 유지해 대상에서 기준을 빼고 양쪽의 근거 ID를 합친다."""
    delta = None
    if point.value is not None and baseline.value is not None:
        delta = point.value - baseline.value
    return Difference(
        base_corp_code=base.corp_code,
        target_corp_code=target.corp_code,
        key=baseline.key,
        period=baseline.period,
        delta=delta,
        unit="pp" if baseline.unit == "%" else base.currency,
        evidence_ids=tuple(
            dict.fromkeys((*baseline.evidence_ids, *point.evidence_ids))
        ),
    )
