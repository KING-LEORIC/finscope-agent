"""백엔드 테스트 공용 Fake 구현체 및 FastAPI TestClient fixture."""

import json
from dataclasses import fields, is_dataclass
from decimal import ROUND_HALF_UP, Decimal, localcontext
from decimal import Context as DecimalContext
from pathlib import Path
from statistics import median
from types import UnionType
from typing import Any, Literal, get_args, get_origin, get_type_hints

import pytest
from fastapi.testclient import TestClient

from app.agent.service import AgentService
from app.api.deps import (
    get_agent_service,
    get_finance_service,
    get_generator,
    get_repository,
)
from app.core.errors import (
    CompanyNotFoundError,
    EvidenceNotFoundError,
    IncompatibleBasisError,
)
from app.core.internal_models import (
    AccountBundle,
    AnalysisFacts,
    AnalysisResult,
    AnalysisSection,
    Average,
    CompanyRef,
    CompareRequest,
    CompareResult,
    DetailResult,
    Difference,
    Evidence,
    Median,
    Period,
    SearchRequest,
    SearchResult,
    SearchRow,
    Value,
)
from app.core.semantic_rules import ALL_KEYS, METRIC_KEYS
from app.main import ReadyState, create_app, get_ready_state

MOCK_EXAMPLES_PATH = (
    Path(__file__).resolve().parents[2] / "docs" / "contracts" / "mock_examples.json"
)


def _decode_internal(tp: Any, obj: Any) -> Any:
    """검증된 합성 JSON을 내부 Decimal·dataclass 모델로 변환한다."""
    if obj is None:
        return None
    if tp is Decimal:
        return Decimal(obj)
    origin, args = get_origin(tp), get_args(tp)
    if origin is UnionType and type(None) in args:
        inner = next(t for t in args if t is not type(None))
        return _decode_internal(inner, obj)
    if origin is tuple:
        return tuple(_decode_internal(args[0], item) for item in obj)
    if is_dataclass(tp):
        hints = get_type_hints(tp)
        return tp(
            **{f.name: _decode_internal(hints[f.name], obj[f.name]) for f in fields(tp)}
        )
    return obj


class FakeRepository:
    """DataRepository Protocol을 구현하는 합성 데이터 저장소."""

    def __init__(
        self, details: list[DetailResult], evidence_by_id: dict[str, Evidence]
    ) -> None:
        self._details: dict[str, DetailResult] = {
            d.company.corp_code: d for d in details
        }
        self._evidence: dict[str, Evidence] = dict(evidence_by_id)

    def resolve(self, query: str) -> list[CompanyRef]:
        q = query.strip()
        if not q:
            return []
        companies = self.list_companies()
        exact_code = [c for c in companies if q in (c.corp_code, c.stock_code)]
        if exact_code:
            return exact_code
        exact_name = [c for c in companies if c.corp_name == q]
        if exact_name:
            return exact_name
        lowered = q.lower()
        return [c for c in companies if lowered in c.corp_name.lower()]

    def get_company(self, corp_code: str) -> CompanyRef:
        detail = self._details.get(corp_code)
        if detail is None:
            raise CompanyNotFoundError(corp_code=corp_code)
        return detail.company

    def get_accounts(self, corp_code: str) -> AccountBundle:
        detail = self._details.get(corp_code)
        if detail is None:
            raise CompanyNotFoundError(corp_code=corp_code)
        seen_ids = dict.fromkeys(eid for v in detail.accounts for eid in v.evidence_ids)
        ev_tuple = tuple(self.get_evidence(eid) for eid in seen_ids)
        return AccountBundle(
            company=detail.company,
            accounts=detail.accounts,
            evidence=ev_tuple,
            warnings=detail.warnings,
        )

    def list_companies(self) -> list[CompanyRef]:
        return [self._details[code].company for code in sorted(self._details)]

    def get_evidence(self, evidence_id: str) -> Evidence:
        ev = self._evidence.get(evidence_id)
        if ev is None:
            raise EvidenceNotFoundError(evidence_id=evidence_id)
        return ev


class FakeFinanceService:
    """FinanceService Protocol을 구현하는 테스트용 재무 서비스."""

    def __init__(self, details: list[DetailResult]) -> None:
        self._details: dict[str, DetailResult] = {
            d.company.corp_code: d for d in details
        }

    def detail(self, corp_code: str) -> DetailResult:
        result = self._details.get(corp_code)
        if result is None:
            raise CompanyNotFoundError(corp_code=corp_code)
        return result

    def screen(self, request: SearchRequest, *, rank_only: bool = False) -> SearchResult:
        ordered = [self._details[code] for code in sorted(self._details)]
        matched = [
            d
            for d in ordered
            if d.company.currency == request["currency"]
            and (request["fs_div"] is None or d.company.fs_div == request["fs_div"])
            and (
                not request["query"]
                or request["query"].lower() in d.company.corp_name.lower()
                or request["query"] in (d.company.corp_code, d.company.stock_code)
            )
        ]

        period = request["period"]
        rank_key = request["sort"]["key"]
        excluded_missing = 0
        all_rows: list[SearchRow] = []
        for d in matched:
            val_map = {(v.key, v.period): v for v in d.accounts + d.metrics}
            if rank_only and rank_key != "corp_name":
                point = val_map[rank_key, period]
                if point.status != "OK" or point.value is None or not point.evidence_ids:
                    excluded_missing += 1
                    continue
            row_values = tuple(val_map[key, period] for key in ALL_KEYS)
            row_series = tuple(
                s for s in d.series if s.key in ("revenue", "operating_income")
            )
            all_rows.append(
                SearchRow(company=d.company, values=row_values, series=row_series)
            )

        averages: list[Average] = []
        medians: list[Median] = []
        with localcontext(DecimalContext(prec=50, rounding=ROUND_HALF_UP)):
            for m_key in METRIC_KEYS:
                nums = [
                    v.value
                    for r in all_rows
                    for v in r.values
                    if v.key == m_key and v.value is not None
                ]
                count = len(nums)
                avg_val = sum(nums, Decimal(0)) / Decimal(count) if count else None
                med_val = median(nums) if count else None
                averages.append(Average(key=m_key, value=avg_val, count=count))
                medians.append(Median(key=m_key, value=med_val, count=count))

        start = (request["page"] - 1) * request["page_size"]
        end = start + request["page_size"]
        paged_rows = tuple(all_rows[start:end])

        return SearchResult(
            applied=request,
            universe_count=len(ordered),
            total=len(all_rows),
            excluded_missing=excluded_missing,
            page=request["page"],
            page_size=request["page_size"],
            rows=paged_rows,
            averages=tuple(averages),
            warnings=("UNIT_SCALE_UNVERIFIED",),
            medians=tuple(medians),
        )

    def compare(self, request: CompareRequest) -> CompareResult:
        companies = tuple(self.detail(code) for code in request["corp_codes"])
        base = companies[0].company
        for item in companies[1:]:
            c = item.company
            if (c.currency, c.fs_div, c.bsns_year, c.reprt_code) != (
                base.currency,
                base.fs_div,
                base.bsns_year,
                base.reprt_code,
            ):
                raise IncompatibleBasisError()

        period = request["period"]
        lookup: dict[tuple[str, str], Value] = {
            (d.company.corp_code, v.key): v
            for d in companies
            for v in d.accounts + d.metrics
            if v.period == period
        }
        differences: list[Difference] = []
        for target in companies[1:]:
            t_code = target.company.corp_code
            for key in ALL_KEYS:
                base_val = lookup[base.corp_code, key]
                target_val = lookup[t_code, key]
                delta = (
                    target_val.value - base_val.value
                    if base_val.value is not None and target_val.value is not None
                    else None
                )
                unit = "pp" if key in METRIC_KEYS else base.currency
                ev_ids = tuple(
                    dict.fromkeys((*base_val.evidence_ids, *target_val.evidence_ids))
                )
                differences.append(
                    Difference(
                        base_corp_code=base.corp_code,
                        target_corp_code=t_code,
                        key=key,
                        period=period,
                        delta=delta,
                        unit=unit,
                        evidence_ids=ev_ids,
                    )
                )

        return CompareResult(
            period=period,
            companies=companies,
            differences=tuple(differences),
            warnings=("UNIT_SCALE_UNVERIFIED", "PERIOD_BASIS_UNVERIFIED"),
        )


class FakeReportGenerator:
    """ReportGenerator Protocol을 구현하는 테스트용 분석 생성기."""

    def __init__(
        self,
        mode: Literal["llm", "fallback", "unavailable"] = "fallback",
        error: Exception | None = None,
    ) -> None:
        self.mode: Literal["llm", "fallback", "unavailable"] = mode
        self.error: Exception | None = error
        self.calls: list[dict[str, Any]] = []

    def generate(
        self, result: AnalysisFacts, question: str, period: Period, deadline: float
    ) -> AnalysisResult:
        self.calls.append(
            {
                "result": result,
                "question": question,
                "period": period,
                "deadline": deadline,
            }
        )
        if self.error is not None:
            raise self.error

        corp_codes = tuple(c.company.corp_code for c in result.companies)
        if self.mode == "unavailable":
            return AnalysisResult(
                mode="unavailable",
                corp_codes=corp_codes,
                period=period,
                summary="분석을 생성할 수 없습니다.",
                sections=(),
                warnings=("LLM_UNAVAILABLE",),
            )

        ev_ids: list[str] = []
        for comp in result.companies:
            for v in comp.accounts + comp.metrics:
                if v.period == period and v.evidence_ids:
                    ev_ids.extend(v.evidence_ids)
                    break
            if ev_ids:
                break

        return AnalysisResult(
            mode=self.mode,
            corp_codes=corp_codes,
            period=period,
            summary=f"{len(corp_codes)}개 기업({period}) 분석 결과입니다.",
            sections=(
                AnalysisSection(
                    title="요약",
                    text="제공된 재무 수치 기반 요약입니다.",
                    evidence_ids=tuple(dict.fromkeys(ev_ids)),
                ),
            ),
            warnings=("UNIT_SCALE_UNVERIFIED",),
        )


@pytest.fixture(scope="session")
def mock_examples() -> dict[str, Any]:
    return json.loads(MOCK_EXAMPLES_PATH.read_text(encoding="utf-8"))


@pytest.fixture
def fake_repository(mock_examples: dict[str, Any]) -> FakeRepository:
    raw_details = mock_examples["compare_response"]["companies"] + [
        mock_examples["detail_missing_response"]
    ]
    details = [_decode_internal(DetailResult, item) for item in raw_details]
    evidence = {
        eid: _decode_internal(Evidence, ev)
        for eid, ev in mock_examples["evidence_by_id"].items()
    }
    return FakeRepository(details=details, evidence_by_id=evidence)


@pytest.fixture
def fake_finance_service(mock_examples: dict[str, Any]) -> FakeFinanceService:
    raw_details = mock_examples["compare_response"]["companies"] + [
        mock_examples["detail_missing_response"]
    ]
    details = [_decode_internal(DetailResult, item) for item in raw_details]
    return FakeFinanceService(details=details)


@pytest.fixture
def fake_report_generator() -> FakeReportGenerator:
    return FakeReportGenerator()


@pytest.fixture
def ready_state() -> ReadyState:
    return ReadyState(dataset_hash="0" * 64, company_count=3)


@pytest.fixture
def app_unready():
    return create_app(run_startup=False)


@pytest.fixture
def app_ready(
    ready_state: ReadyState,
    fake_repository: FakeRepository,
    fake_finance_service: FakeFinanceService,
    fake_report_generator: FakeReportGenerator,
):
    application = create_app(run_startup=False)
    agent_service = AgentService(
        fake_repository, fake_finance_service, fake_report_generator
    )
    application.dependency_overrides[get_ready_state] = lambda: ready_state
    application.dependency_overrides[get_repository] = lambda: fake_repository
    application.dependency_overrides[get_finance_service] = lambda: fake_finance_service
    application.dependency_overrides[get_generator] = lambda: fake_report_generator
    application.dependency_overrides[get_agent_service] = lambda: agent_service
    yield application
    application.dependency_overrides.clear()


@pytest.fixture
def client(app_ready):
    with TestClient(app_ready) as test_client:
        yield test_client


@pytest.fixture
def unready_client(app_unready):
    with TestClient(app_unready) as test_client:
        yield test_client
