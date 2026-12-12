"""HTTP 경계 Pydantic v2 스키마, Decimal 직렬화 및 내부↔Wire 변환기.

단일 기준: docs/contracts/api_contract.json (OpenAPI 3.1, 40개 스키마(v8.0 ContextSearch·Median 포함)) 및 docs/04_API_SPEC.md.
"""
import re
from decimal import ROUND_HALF_UP, Decimal, localcontext
from typing import Annotated, Any, Literal

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    Field,
    SerializerFunctionWrapHandler,
    ValidationError,
    WithJsonSchema,
    model_serializer,
    model_validator,
)

from app.core import internal_models
from app.core.errors import ErrorCode as DomainErrorCode
from app.core.errors import InternalDomainError
from app.core.semantic_rules import ALL_KEYS, METRIC_KEYS, check_semantics

_DECIMAL_RE = re.compile(r"-?(0|[1-9][0-9]*)(\.[0-9]+)?")
_CORP_CODE_RE = re.compile(r"[0-9]{8}")
_EVIDENCE_ID_RE = re.compile(r"[A-Za-z0-9_-]{1,128}")
_STOCK_CODE_RE = re.compile(r"[0-9A-Z]{6}")
_RCEPT_NO_RE = re.compile(r"[0-9]{14}")
_DATASET_HASH_RE = re.compile(r"[a-f0-9]{64}")
_NON_WHITESPACE_RE = re.compile(r"\S")


def _validate_decimal_string(v: str) -> str:
    if len(v) > 128 or _DECIMAL_RE.fullmatch(v) is None:
        raise ValueError("올바른 DecimalString 형식이 아닙니다.")
    return v


def _validate_corp_code(v: str) -> str:
    if _CORP_CODE_RE.fullmatch(v) is None:
        raise ValueError("기업코드는 8자리 숫자여야 합니다.")
    return v


def _validate_evidence_id(v: str) -> str:
    if _EVIDENCE_ID_RE.fullmatch(v) is None:
        raise ValueError("근거 ID 형식이 올바르지 않습니다.")
    return v


def _validate_stock_code(v: str) -> str:
    if _STOCK_CODE_RE.fullmatch(v) is None:
        raise ValueError("종목코드는 6자리 영숫자(대문자)여야 합니다.")
    return v


def _validate_rcept_no(v: str) -> str:
    if _RCEPT_NO_RE.fullmatch(v) is None:
        raise ValueError("공시번호는 14자리 숫자여야 합니다.")
    return v


def _validate_dataset_hash(v: str) -> str:
    if _DATASET_HASH_RE.fullmatch(v) is None:
        raise ValueError("dataset_hash는 64자리 소문자 hex여야 합니다.")
    return v


def _ensure_unique(items: list[Any], field_name: str) -> list[Any]:
    if len(set(items)) != len(items):
        raise ValueError(f"{field_name}에는 중복 항목을 허용하지 않습니다.")
    return items


DecimalString = Annotated[
    str,
    AfterValidator(_validate_decimal_string),
    WithJsonSchema(
        {
            "type": "string",
            "pattern": r"^-?(0|[1-9][0-9]*)(\.[0-9]+)?(?![\s\S])",
            "maxLength": 128,
        }
    ),
]
CorpCode = Annotated[
    str,
    AfterValidator(_validate_corp_code),
    WithJsonSchema({"type": "string", "pattern": r"^[0-9]{8}(?![\s\S])"}),
]
EvidenceId = Annotated[
    str,
    AfterValidator(_validate_evidence_id),
    WithJsonSchema({"type": "string", "pattern": r"^[A-Za-z0-9_-]{1,128}(?![\s\S])"}),
]
StockCode = Annotated[
    str,
    AfterValidator(_validate_stock_code),
    WithJsonSchema({"type": "string", "pattern": r"^[0-9A-Z]{6}(?![\s\S])"}),
]
RceptNo = Annotated[
    str,
    AfterValidator(_validate_rcept_no),
    WithJsonSchema({"type": "string", "pattern": r"^[0-9]{14}(?![\s\S])"}),
]
DatasetHash = Annotated[
    str,
    AfterValidator(_validate_dataset_hash),
    WithJsonSchema({"type": "string", "pattern": r"^[a-f0-9]{64}(?![\s\S])"}),
]
WarningStr = Annotated[str, Field(min_length=1)]

Period = Literal["current", "previous", "two_back"]
Currency = Literal["KRW", "USD", "CNY", "JPY"]
FsDiv = Literal["CFS", "OFS"]
AccountKey = Literal[
    "assets",
    "liabilities",
    "equity",
    "current_assets",
    "current_liabilities",
    "revenue",
    "operating_income",
    "net_income",
    "operating_cash_flow",
]
MetricKey = Literal[
    "operating_margin",
    "net_margin",
    "debt_ratio",
    "current_ratio",
    "revenue_growth",
    "roe",
]
Key = AccountKey | MetricKey
Status = Literal[
    "OK",
    "MISSING_ACCOUNT",
    "MISSING_AMOUNT",
    "INVALID_AMOUNT",
    "AMBIGUOUS_ACCOUNT",
    "INVALID_DENOMINATOR",
    "PERIOD_MISMATCH",
    "UNAVAILABLE_PERIOD",
]
Intent = Literal["SEARCH", "DETAIL", "COMPARE", "ANALYZE", "UNSUPPORTED"]
AgentStatus = Literal["OK", "PARTIAL", "NEED_CLARIFICATION", "UNSUPPORTED"]
ErrorCode = DomainErrorCode

SortKey = Key | Literal["corp_name"]
FilterOp = Literal["gte", "lte", "eq", "gt", "lt"]
TrendKey = Literal["revenue", "operating_income"]
TrendDirection = internal_models.TrendDirection
SortDirection = Literal["asc", "desc"]
SjDiv = Literal["BS", "IS", "CIS", "CF"]
ValueUnit = Currency | Literal["%"]
DifferenceUnit = Currency | Literal["pp"]
AnalysisMode = Literal["llm", "fallback", "unavailable"]


class StrictModel(BaseModel):
    """모든 HTTP 요청·응답 모델의 공통 기반 클래스."""

    model_config = ConfigDict(extra="forbid", strict=True)


class CompanyRef(StrictModel):
    corp_code: CorpCode
    stock_code: StockCode
    corp_name: Annotated[str, Field(min_length=1)]
    rcept_no: RceptNo
    fs_div: FsDiv
    currency: Currency
    bsns_year: Literal[2025]
    reprt_code: Literal["11011"]


class Value(StrictModel):
    key: Key
    period: Period
    period_label: str | None
    value: DecimalString | None
    unit: ValueUnit
    status: Status
    evidence_ids: list[EvidenceId]
    warnings: list[WarningStr]

    @model_validator(mode="after")
    def _validate_value_contract(self) -> "Value":
        _ensure_unique(self.evidence_ids, "evidence_ids")
        _ensure_unique(self.warnings, "warnings")
        if self.status == "OK":
            if self.value is None:
                raise ValueError("status가 OK일 때 value는 null일 수 없습니다.")
            if len(self.evidence_ids) < 1:
                raise ValueError("status가 OK일 때 evidence_ids는 1개 이상이어야 합니다.")
        elif self.value is not None:
            raise ValueError("status가 OK가 아닐 때 value는 null이어야 합니다.")
        return self


class Evidence(StrictModel):
    evidence_id: EvidenceId
    company: CompanyRef
    sj_div: SjDiv
    account_id: str
    account_nm: str
    account_detail: Literal["-"]
    period: Period
    period_label: str | None
    amount: DecimalString | None
    raw_amount: str
    source_row_ids: list[Annotated[int, Field(ge=1)]] = Field(min_length=1)

    @model_validator(mode="after")
    def _validate_unique_rows(self) -> "Evidence":
        _ensure_unique(self.source_row_ids, "source_row_ids")
        return self


class Series(StrictModel):
    corp_code: CorpCode
    key: Key
    points: list[Value] = Field(min_length=3, max_length=3)

    @model_validator(mode="after")
    def _validate_series_semantics(self) -> "Series":
        check_semantics("Series", self.model_dump(mode="python"))
        return self


class Filter(StrictModel):
    key: Key
    op: FilterOp
    value: DecimalString


class Trend(StrictModel):
    key: TrendKey
    direction: TrendDirection


class Sort(StrictModel):
    key: SortKey
    direction: SortDirection


class SearchRequest(StrictModel):
    query: Annotated[str, Field(max_length=100)] = ""
    currency: Currency = "KRW"
    fs_div: FsDiv | None = None
    period: Period = "current"
    filters: list[Filter] = Field(default_factory=list, max_length=10)
    trends: list[Trend] = Field(default_factory=list, max_length=2)
    sort: Sort = Field(default_factory=lambda: Sort(key="revenue", direction="desc"))
    page: Annotated[int, Field(ge=1, le=1_000_000)] = 1
    page_size: Annotated[int, Field(ge=1, le=100)] = 20

    @model_validator(mode="after")
    def _validate_search_request(self) -> "SearchRequest":
        check_semantics("SearchRequest", self.model_dump(mode="python"))
        return self

    def to_internal(self) -> internal_models.SearchRequest:
        return {
            "query": self.query,
            "currency": self.currency,
            "fs_div": self.fs_div,
            "period": self.period,
            "filters": [{"key": f.key, "op": f.op, "value": f.value} for f in self.filters],
            "trends": [{"key": t.key, "direction": t.direction} for t in self.trends],
            "sort": {"key": self.sort.key, "direction": self.sort.direction},
            "page": self.page,
            "page_size": self.page_size,
        }


class AppliedSearch(StrictModel):
    query: Annotated[str, Field(max_length=100)]
    currency: Currency
    fs_div: FsDiv | None
    period: Period
    filters: list[Filter] = Field(max_length=10)
    trends: list[Trend] = Field(max_length=2)
    sort: Sort
    page: Annotated[int, Field(ge=1, le=1_000_000)]
    page_size: Annotated[int, Field(ge=1, le=100)]

    @model_validator(mode="after")
    def _validate_applied_search(self) -> "AppliedSearch":
        check_semantics("AppliedSearch", self.model_dump(mode="python"))
        return self


class SearchRow(StrictModel):
    company: CompanyRef
    values: list[Value] = Field(min_length=15, max_length=15)
    series: list[Series] = Field(min_length=2, max_length=2)

    @model_validator(mode="after")
    def _validate_row_slots(self) -> "SearchRow":
        value_keys = [v.key for v in self.values]
        if len(set(value_keys)) != 15 or set(value_keys) != set(ALL_KEYS):
            raise ValueError("SearchRow.values는 15개 계정/지표 키를 각 1개씩 포함해야 합니다.")
        series_keys = [s.key for s in self.series]
        if len(set(series_keys)) != 2 or set(series_keys) != {"revenue", "operating_income"}:
            raise ValueError("SearchRow.series는 revenue, operating_income 각 1개씩 포함해야 합니다.")
        return self


class Average(StrictModel):
    key: MetricKey
    value: DecimalString | None
    count: Annotated[int, Field(ge=0)]


class Median(StrictModel):
    """검색 조건을 통과한 기업 표본의 지표별 중앙값과 유효 표본 수."""

    key: MetricKey
    value: DecimalString | None
    count: Annotated[int, Field(ge=0)]


def _customize_search_result_schema(schema: dict[str, Any]) -> None:
    """SearchResult JSON Schema에서 선택 medians 필드의 null 타입과 default를 제거한다."""
    props = schema.get("properties", {})
    med = props.get("medians")
    if isinstance(med, dict):
        med.pop("default", None)
        if "anyOf" in med:
            non_null = [item for item in med["anyOf"] if item != {"type": "null"}]
            if len(non_null) == 1:
                props["medians"] = non_null[0]


class SearchResult(StrictModel):
    """기업 탐색 HTTP 응답 모델 (v8.0 하위 호환을 위해 medians 미설정 시 키 자체를 생략한다)."""

    model_config = ConfigDict(
        extra="forbid",
        strict=True,
        json_schema_extra=_customize_search_result_schema,
    )

    applied: AppliedSearch
    universe_count: Annotated[int, Field(ge=0)]
    total: Annotated[int, Field(ge=0)]
    excluded_missing: Annotated[int, Field(ge=0)]
    page: Annotated[int, Field(ge=1)]
    page_size: Annotated[int, Field(ge=1, le=100)]
    rows: list[SearchRow] = Field(max_length=100)
    averages: list[Average] = Field(min_length=6, max_length=6)
    medians: list[Median] | None = Field(default=None, min_length=6, max_length=6)
    warnings: list[WarningStr]

    @model_validator(mode="before")
    @classmethod
    def _reject_null_medians(cls, data: Any) -> Any:
        # 구버전 fixture 호환을 위해 키 생략은 허용하되, 명시적 null 입력은 계약 위반으로 거부한다.
        if isinstance(data, dict) and "medians" in data and data["medians"] is None:
            raise ValueError("medians는 생략할 수 있지만 null은 허용되지 않습니다.")
        return data

    @model_validator(mode="after")
    def _validate_search_result(self) -> "SearchResult":
        _ensure_unique(self.warnings, "warnings")
        check_semantics("SearchResult", self.model_dump(mode="python"))
        return self

    @model_serializer(mode="wrap")
    def _serialize_omit_unset_medians(
        self,
        handler: SerializerFunctionWrapHandler,
    ) -> dict[str, Any]:
        # 미설정 시 null 대신 키 자체를 생략해 api_contract.json(additionalProperties: false)과 일치시킨다.
        data: dict[str, Any] = handler(self)
        if self.medians is None:
            data.pop("medians", None)
        return data


class DetailResult(StrictModel):
    company: CompanyRef
    accounts: list[Value] = Field(min_length=27, max_length=27)
    metrics: list[Value] = Field(min_length=18, max_length=18)
    series: list[Series] = Field(min_length=15, max_length=15)
    warnings: list[WarningStr]

    @model_validator(mode="after")
    def _validate_detail_result(self) -> "DetailResult":
        _ensure_unique(self.warnings, "warnings")
        check_semantics("DetailResult", self.model_dump(mode="python"))
        return self


class CompareRequest(StrictModel):
    corp_codes: list[CorpCode] = Field(min_length=2, max_length=5)
    period: Period = "current"

    @model_validator(mode="after")
    def _validate_unique_codes(self) -> "CompareRequest":
        _ensure_unique(self.corp_codes, "corp_codes")
        return self

    def to_internal(self) -> internal_models.CompareRequest:
        return {"corp_codes": list(self.corp_codes), "period": self.period}


class Difference(StrictModel):
    base_corp_code: CorpCode
    target_corp_code: CorpCode
    key: Key
    period: Period
    delta: DecimalString | None
    unit: DifferenceUnit
    evidence_ids: list[EvidenceId]

    @model_validator(mode="after")
    def _validate_unique_evidence(self) -> "Difference":
        _ensure_unique(self.evidence_ids, "evidence_ids")
        return self


class CompareResult(StrictModel):
    period: Period
    companies: list[DetailResult] = Field(min_length=2, max_length=5)
    differences: list[Difference] = Field(min_length=15, max_length=60)
    warnings: list[WarningStr]

    @model_validator(mode="after")
    def _validate_compare_result(self) -> "CompareResult":
        _ensure_unique(self.warnings, "warnings")
        check_semantics("CompareResult", self.model_dump(mode="python"))
        return self


class AnalyzeRequest(StrictModel):
    corp_codes: list[CorpCode] = Field(min_length=1, max_length=5)
    period: Period = "current"
    question: Annotated[str, Field(max_length=1000)] = ""

    @model_validator(mode="after")
    def _validate_unique_codes(self) -> "AnalyzeRequest":
        _ensure_unique(self.corp_codes, "corp_codes")
        return self


class AnalysisSection(StrictModel):
    title: str
    text: str
    evidence_ids: list[EvidenceId]

    @model_validator(mode="after")
    def _validate_unique_evidence(self) -> "AnalysisSection":
        _ensure_unique(self.evidence_ids, "evidence_ids")
        return self


class AnalysisResult(StrictModel):
    mode: AnalysisMode
    corp_codes: list[CorpCode] = Field(min_length=1, max_length=5)
    period: Period
    summary: str
    sections: list[AnalysisSection]
    warnings: list[WarningStr]

    @model_validator(mode="after")
    def _validate_analysis_result(self) -> "AnalysisResult":
        _ensure_unique(self.corp_codes, "corp_codes")
        _ensure_unique(self.warnings, "warnings")
        check_semantics("AnalysisResult", self.model_dump(mode="python"))
        return self


class ContextSearch(StrictModel):
    """후속 질문 문맥에 저장하는 직전 검색 조건 요약 (6개 필드 모두 필수).

    period, page, page_size는 제외해 유입 시 extra='forbid'로 422를 반환한다.
    """

    query: Annotated[str, Field(max_length=100)]
    currency: Currency
    fs_div: FsDiv | None
    filters: list[Filter] = Field(max_length=10)
    trends: list[Trend] = Field(max_length=2)
    sort: Sort

    @model_validator(mode="after")
    def _validate_context_search(self) -> "ContextSearch":
        check_semantics("ContextSearch", self.model_dump(mode="python"))
        return self

    def to_internal(self) -> internal_models.ContextSearch:
        """HTTP ContextSearch를 내부 TypedDict로 변환한다."""
        return {
            "query": self.query,
            "currency": self.currency,
            "fs_div": self.fs_div,
            "filters": [{"key": f.key, "op": f.op, "value": f.value} for f in self.filters],
            "trends": [{"key": t.key, "direction": t.direction} for t in self.trends],
            "sort": {"key": self.sort.key, "direction": self.sort.direction},
        }


def _customize_context_schema(schema: dict[str, Any]) -> None:
    """Context JSON Schema에서 선택 필드의 null 타입을 제거하고 dependentRequired를 명시한다."""
    props = schema.get("properties", {})
    for field_name in ("last_period", "last_search"):
        prop = props.get(field_name)
        if isinstance(prop, dict):
            prop.pop("default", None)
            if "anyOf" in prop:
                non_null = [item for item in prop["anyOf"] if item != {"type": "null"}]
                if len(non_null) == 1:
                    props[field_name] = non_null[0]
    schema["dependentRequired"] = {"last_search": ["last_period"]}


class Context(StrictModel):
    """채팅방별 누적 후속 질문 문맥.

    last_period와 last_search는 생략 가능하나 명시적 null 입력은 422로 거부하며,
    직렬화 시 미설정 키 자체를 생략한다.
    """

    model_config = ConfigDict(
        extra="forbid",
        strict=True,
        json_schema_extra=_customize_context_schema,
    )

    corp_codes: list[CorpCode] = Field(min_length=0, max_length=5)
    last_intent: Intent | None
    last_period: Period | None = None
    last_search: ContextSearch | None = None

    @model_validator(mode="before")
    @classmethod
    def _reject_null_optional_context_fields(cls, data: Any) -> Any:
        # 구버전 호환을 위해 키 생략은 허용하되, 명시적 null 입력은 계약 위반(422)으로 거부한다.
        if isinstance(data, dict):
            if "last_period" in data and data["last_period"] is None:
                raise ValueError("last_period는 생략할 수 있지만 null은 허용되지 않습니다.")
            if "last_search" in data and data["last_search"] is None:
                raise ValueError("last_search는 생략할 수 있지만 null은 허용되지 않습니다.")
        return data

    @model_validator(mode="after")
    def _validate_context_contract(self) -> "Context":
        _ensure_unique(self.corp_codes, "corp_codes")
        # dependentRequired: 검색 조건만 단독으로 존재하면 기간 해석 기준이 모호해진다.
        if self.last_search is not None and self.last_period is None:
            raise ValueError("last_search가 있으면 last_period가 필수입니다.")
        return self

    @model_serializer(mode="wrap")
    def _serialize_omit_unset_optional_fields(
        self,
        handler: SerializerFunctionWrapHandler,
    ) -> dict[str, Any]:
        # 라우트에 response_model_exclude_none=True를 쓰면 AgentResponse.search: null 등
        # 필수 null 필드까지 사라지므로, Context 전용 serializer로 미설정 선택 키만 생략한다.
        data: dict[str, Any] = handler(self)
        if self.last_period is None:
            data.pop("last_period", None)
        if self.last_search is None:
            data.pop("last_search", None)
        return data


def _strip_null_from_context_schema(schema: dict[str, Any]) -> None:
    props = schema.get("properties", {})
    ctx = props.get("context")
    if isinstance(ctx, dict) and "anyOf" in ctx:
        non_null = [item for item in ctx["anyOf"] if item != {"type": "null"}]
        if len(non_null) == 1:
            props["context"] = non_null[0]


class AgentRequest(StrictModel):
    model_config = ConfigDict(
        extra="forbid",
        strict=True,
        json_schema_extra=_strip_null_from_context_schema,
    )

    question: Annotated[str, Field(min_length=1, max_length=1000)]
    context: Context | None = None

    @model_validator(mode="before")
    @classmethod
    def _reject_null_context(cls, data: Any) -> Any:
        if isinstance(data, dict) and "context" in data and data["context"] is None:
            raise ValueError("context는 생략할 수 있지만 null은 허용되지 않습니다.")
        return data

    @model_validator(mode="after")
    def _validate_question_non_whitespace(self) -> "AgentRequest":
        if _NON_WHITESPACE_RE.search(self.question) is None:
            raise ValueError("question은 공백만 입력할 수 없습니다.")
        return self

    def to_internal(self) -> internal_models.AgentRequest:
        """HTTP AgentRequest를 내부 TypedDict로 변환한다 (선택 문맥 필드 손실 없이 보존)."""
        req: internal_models.AgentRequest = {"question": self.question}
        if self.context is not None:
            ctx: internal_models.Context = {
                "corp_codes": list(self.context.corp_codes),
                "last_intent": self.context.last_intent,
            }
            if self.context.last_period is not None:
                ctx["last_period"] = self.context.last_period
            if self.context.last_search is not None:
                ctx["last_search"] = self.context.last_search.to_internal()
            req["context"] = ctx
        return req


class AgentResponse(StrictModel):
    intent: Intent
    status: AgentStatus
    message: str
    search: SearchResult | None
    detail: DetailResult | None
    comparison: CompareResult | None
    analysis: AnalysisResult | None
    suggestions: list[str] = Field(max_length=5)
    context: Context
    warnings: list[WarningStr]

    @model_validator(mode="after")
    def _validate_agent_response(self) -> "AgentResponse":
        _ensure_unique(self.warnings, "warnings")
        check_semantics("AgentResponse", self.model_dump(mode="python"))
        return self


class HealthResult(StrictModel):
    status: Literal["ready"]
    dataset_hash: DatasetHash
    company_count: Annotated[int, Field(ge=0)]


class ErrorDetail(StrictModel):
    code: ErrorCode
    message: str
    request_id: str
    details: dict[str, Any]

    @model_validator(mode="after")
    def _validate_validation_issues(self) -> "ErrorDetail":
        if self.code != "VALIDATION_ERROR":
            return self
        issues = self.details.get("issues")
        if not isinstance(issues, list) or len(issues) < 1:
            raise ValueError("VALIDATION_ERROR의 details.issues는 1개 이상의 배열이어야 합니다.")
        for issue in issues:
            if not isinstance(issue, dict) or set(issue.keys()) != {"loc", "message"}:
                raise ValueError("issues 항목은 loc, message 키만 가져야 합니다.")
            loc = issue["loc"]
            if not isinstance(loc, list) or any(
                isinstance(part, bool) or not isinstance(part, (str, int)) for part in loc
            ):
                raise ValueError("issues[].loc는 str 또는 int 배열이어야 합니다.")
            if not isinstance(issue["message"], str):
                raise TypeError("issues[].message는 문자열이어야 합니다.")
        return self


class ErrorResponse(StrictModel):
    error: ErrorDetail


def format_amount(value: Decimal | None) -> str | None:
    """내부 Decimal 금액을 고정 소수점 문자열로 직렬화한다 (-0은 0 정규화)."""
    if value is None:
        return None
    if not isinstance(value, Decimal) or not value.is_finite():
        raise ValueError("금액은 유한한 Decimal이어야 합니다.")
    normalized = Decimal(0) if value == 0 else value
    text = format(normalized, "f")
    return _validate_decimal_string(text)


def format_ratio(value: Decimal | None) -> str | None:
    """내부 Decimal 비율/pp를 소수 2자리 ROUND_HALF_UP 문자열로 직렬화한다 (-0.00은 0.00 정규화)."""
    if value is None:
        return None
    if not isinstance(value, Decimal) or not value.is_finite():
        raise ValueError("비율은 유한한 Decimal이어야 합니다.")
    with localcontext() as ctx:
        ctx.prec = 50
        quantized = value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    if quantized == 0:
        quantized = Decimal("0.00")
    text = format(quantized, "f")
    return _validate_decimal_string(text)


def to_wire_company_ref(company: internal_models.CompanyRef) -> CompanyRef:
    return CompanyRef(
        corp_code=company.corp_code,
        stock_code=company.stock_code,
        corp_name=company.corp_name,
        rcept_no=company.rcept_no,
        fs_div=company.fs_div,
        currency=company.currency,
        bsns_year=company.bsns_year,
        reprt_code=company.reprt_code,
    )


def to_wire_value(v: internal_models.Value) -> Value:
    formatted = format_ratio(v.value) if v.unit == "%" else format_amount(v.value)
    return Value(
        key=v.key,
        period=v.period,
        period_label=v.period_label,
        value=formatted,
        unit=v.unit,
        status=v.status,
        evidence_ids=list(v.evidence_ids),
        warnings=list(v.warnings),
    )


def to_wire_series(s: internal_models.Series) -> Series:
    return Series(
        corp_code=s.corp_code,
        key=s.key,
        points=[to_wire_value(p) for p in s.points],
    )


def to_wire_applied_search(req: internal_models.SearchRequest) -> AppliedSearch:
    return AppliedSearch(
        query=req["query"],
        currency=req["currency"],
        fs_div=req["fs_div"],
        period=req["period"],
        filters=[Filter(key=f["key"], op=f["op"], value=f["value"]) for f in req["filters"]],
        trends=[Trend(key=t["key"], direction=t["direction"]) for t in req["trends"]],
        sort=Sort(key=req["sort"]["key"], direction=req["sort"]["direction"]),
        page=req["page"],
        page_size=req["page_size"],
    )


def to_wire_search_row(row: internal_models.SearchRow) -> SearchRow:
    return SearchRow(
        company=to_wire_company_ref(row.company),
        values=[to_wire_value(v) for v in row.values],
        series=[to_wire_series(s) for s in row.series],
    )


def to_wire_average(avg: internal_models.Average) -> Average:
    return Average(
        key=avg.key,
        value=format_ratio(avg.value),
        count=avg.count,
    )


def to_wire_median(med: internal_models.Median) -> Median:
    """내부 Median(Decimal)을 소수 2자리 ROUND_HALF_UP 문자열 wire 모델로 변환한다."""
    return Median(
        key=med.key,
        value=format_ratio(med.value),
        count=med.count,
    )


def to_wire_difference(diff: internal_models.Difference) -> Difference:
    formatted = format_ratio(diff.delta) if diff.key in METRIC_KEYS else format_amount(diff.delta)
    return Difference(
        base_corp_code=diff.base_corp_code,
        target_corp_code=diff.target_corp_code,
        key=diff.key,
        period=diff.period,
        delta=formatted,
        unit=diff.unit,
        evidence_ids=list(diff.evidence_ids),
    )


def to_wire_analysis_section(sec: internal_models.AnalysisSection) -> AnalysisSection:
    return AnalysisSection(
        title=sec.title,
        text=sec.text,
        evidence_ids=list(sec.evidence_ids),
    )


def to_wire_context(ctx: internal_models.Context) -> Context:
    """내부 Context를 HTTP wire Context 모델로 변환한다 (미설정 키는 None 전달 대신 생략)."""
    kwargs: dict[str, Any] = {
        "corp_codes": list(ctx["corp_codes"]),
        "last_intent": ctx["last_intent"],
    }
    if "last_period" in ctx:
        kwargs["last_period"] = ctx["last_period"]
    if "last_search" in ctx:
        ls = ctx["last_search"]
        kwargs["last_search"] = ContextSearch(
            query=ls["query"],
            currency=ls["currency"],
            fs_div=ls["fs_div"],
            filters=[Filter(key=f["key"], op=f["op"], value=f["value"]) for f in ls["filters"]],
            trends=[Trend(key=t["key"], direction=t["direction"]) for t in ls["trends"]],
            sort=Sort(key=ls["sort"]["key"], direction=ls["sort"]["direction"]),
        )
    return Context(**kwargs)


def _build_detail_result(detail: internal_models.DetailResult) -> DetailResult:
    return DetailResult(
        company=to_wire_company_ref(detail.company),
        accounts=[to_wire_value(v) for v in detail.accounts],
        metrics=[to_wire_value(v) for v in detail.metrics],
        series=[to_wire_series(s) for s in detail.series],
        warnings=list(detail.warnings),
    )


def _build_search_result(result: internal_models.SearchResult) -> SearchResult:
    kwargs: dict[str, Any] = {
        "applied": to_wire_applied_search(result.applied),
        "universe_count": result.universe_count,
        "total": result.total,
        "excluded_missing": result.excluded_missing,
        "page": result.page,
        "page_size": result.page_size,
        "rows": [to_wire_search_row(r) for r in result.rows],
        "averages": [to_wire_average(a) for a in result.averages],
        "warnings": list(result.warnings),
    }
    if result.medians:
        kwargs["medians"] = [to_wire_median(m) for m in result.medians]
    return SearchResult(**kwargs)


def _build_compare_result(result: internal_models.CompareResult) -> CompareResult:
    return CompareResult(
        period=result.period,
        companies=[_build_detail_result(c) for c in result.companies],
        differences=[to_wire_difference(d) for d in result.differences],
        warnings=list(result.warnings),
    )


def _build_analysis_result(result: internal_models.AnalysisResult) -> AnalysisResult:
    return AnalysisResult(
        mode=result.mode,
        corp_codes=list(result.corp_codes),
        period=result.period,
        summary=result.summary,
        sections=[to_wire_analysis_section(s) for s in result.sections],
        warnings=list(result.warnings),
    )


def to_wire_evidence(ev: internal_models.Evidence) -> Evidence:
    try:
        return Evidence(
            evidence_id=ev.evidence_id,
            company=to_wire_company_ref(ev.company),
            sj_div=ev.sj_div,
            account_id=ev.account_id,
            account_nm=ev.account_nm,
            account_detail=ev.account_detail,
            period=ev.period,
            period_label=ev.period_label,
            amount=format_amount(ev.amount),
            raw_amount=ev.raw_amount,
            source_row_ids=list(ev.source_row_ids),
        )
    except (ValidationError, ValueError) as exc:
        raise InternalDomainError(message="응답 계약 검증에 실패했습니다.") from exc


def to_wire_detail_result(detail: internal_models.DetailResult) -> DetailResult:
    try:
        return _build_detail_result(detail)
    except (ValidationError, ValueError) as exc:
        raise InternalDomainError(message="응답 계약 검증에 실패했습니다.") from exc


def to_wire_search_result(result: internal_models.SearchResult) -> SearchResult:
    try:
        return _build_search_result(result)
    except (ValidationError, ValueError) as exc:
        raise InternalDomainError(message="응답 계약 검증에 실패했습니다.") from exc


def to_wire_compare_result(result: internal_models.CompareResult) -> CompareResult:
    try:
        return _build_compare_result(result)
    except (ValidationError, ValueError) as exc:
        raise InternalDomainError(message="응답 계약 검증에 실패했습니다.") from exc


def to_wire_analysis_result(result: internal_models.AnalysisResult) -> AnalysisResult:
    try:
        return _build_analysis_result(result)
    except (ValidationError, ValueError) as exc:
        raise InternalDomainError(message="응답 계약 검증에 실패했습니다.") from exc


def to_wire_agent_response(resp: internal_models.AgentResponse) -> AgentResponse:
    try:
        return AgentResponse(
            intent=resp.intent,
            status=resp.status,
            message=resp.message,
            search=_build_search_result(resp.search) if resp.search is not None else None,
            detail=_build_detail_result(resp.detail) if resp.detail is not None else None,
            comparison=_build_compare_result(resp.comparison) if resp.comparison is not None else None,
            analysis=_build_analysis_result(resp.analysis) if resp.analysis is not None else None,
            suggestions=list(resp.suggestions),
            context=to_wire_context(resp.context),
            warnings=list(resp.warnings),
        )
    except (ValidationError, ValueError) as exc:
        raise InternalDomainError(message="응답 계약 검증에 실패했습니다.") from exc
