"""v8.1: 실제 core 내부 모델 및 Protocol의 독립 참조 사본. Python 3.11+. 앱 구현이 아니다."""
from dataclasses import dataclass
from decimal import Decimal
from typing import Literal, NotRequired, TypedDict, Protocol

Period = Literal['two_back', 'previous', 'current']
AccountKey = Literal[
    'assets',
    'liabilities',
    'equity',
    'current_assets',
    'current_liabilities',
    'revenue',
    'operating_income',
    'net_income',
    'operating_cash_flow',
]
MetricKey = Literal[
    'operating_margin',
    'net_margin',
    'debt_ratio',
    'current_ratio',
    'revenue_growth',
    'roe',
]
Key = AccountKey | MetricKey
Currency = Literal['KRW', 'USD', 'CNY', 'JPY']
FsDiv = Literal['CFS', 'OFS']
Status = Literal[
    'OK',
    'MISSING_ACCOUNT',
    'MISSING_AMOUNT',
    'INVALID_AMOUNT',
    'AMBIGUOUS_ACCOUNT',
    'INVALID_DENOMINATOR',
    'PERIOD_MISMATCH',
    'UNAVAILABLE_PERIOD',
]
Intent = Literal['SEARCH', 'DETAIL', 'COMPARE', 'ANALYZE', 'UNSUPPORTED']
AgentStatus = Literal['OK', 'PARTIAL', 'NEED_CLARIFICATION', 'UNSUPPORTED']


@dataclass(frozen=True)
class CompanyRef:
    corp_code: str
    stock_code: str
    corp_name: str
    rcept_no: str
    fs_div: FsDiv
    currency: Currency
    bsns_year: Literal[2025]
    reprt_code: Literal['11011']


@dataclass(frozen=True)
class Value:
    key: Key
    period: Period
    period_label: str | None
    value: Decimal | None
    unit: Currency | Literal['%']
    status: Status
    evidence_ids: tuple[str, ...]
    warnings: tuple[str, ...]


@dataclass(frozen=True)
class Evidence:
    evidence_id: str
    company: CompanyRef
    sj_div: Literal['BS', 'IS', 'CIS', 'CF']
    account_id: str
    account_nm: str
    account_detail: Literal['-']
    period: Period
    period_label: str | None
    amount: Decimal | None
    raw_amount: str
    source_row_ids: tuple[int, ...]


@dataclass(frozen=True)
class AccountBundle:
    company: CompanyRef
    accounts: tuple[Value, ...]  # 27개, 계정 순서 × 오래된 기간부터
    evidence: tuple[Evidence, ...]
    warnings: tuple[str, ...]


@dataclass(frozen=True)
class Series:
    corp_code: str
    key: Key
    points: tuple[Value, ...]  # 3개


@dataclass(frozen=True)
class DetailResult:
    company: CompanyRef
    accounts: tuple[Value, ...]
    metrics: tuple[Value, ...]
    series: tuple[Series, ...]
    warnings: tuple[str, ...]


class Filter(TypedDict):
    key: Key
    op: Literal['gte', 'lte', 'eq', 'gt', 'lt']
    value: str  # 검증된 DecimalString; 계산 시 Decimal(value)


TrendDirection = Literal['increasing', 'decreasing', 'any_decrease', 'no_decrease']


class Trend(TypedDict):
    key: Literal['revenue', 'operating_income']
    direction: TrendDirection


class Sort(TypedDict):
    key: Key | Literal['corp_name']
    direction: Literal['asc', 'desc']


class SearchRequest(TypedDict):  # API 입력 검증 및 기본값 적용 이후의 정규형
    query: str
    currency: Currency
    fs_div: FsDiv | None
    period: Period
    filters: list[Filter]
    trends: list[Trend]
    sort: Sort
    page: int
    page_size: int


@dataclass(frozen=True)
class SearchRow:
    company: CompanyRef
    values: tuple[Value, ...]
    series: tuple[Series, ...]


@dataclass(frozen=True)
class Average:
    key: MetricKey
    value: Decimal | None
    count: int


@dataclass(frozen=True)
class Median:
    """필터를 통과한 기업의 지표별 중앙값과 유효 표본 수."""

    key: MetricKey
    value: Decimal | None  # 유효 표본이 없을 때만 None이다. 0은 계산된 중앙값이다.
    count: int  # 검색 결과 전체 기업 수와 달리 이 지표에 유효값이 있는 기업만 센다.


@dataclass(frozen=True)
class SearchResult:
    applied: SearchRequest
    universe_count: int
    total: int
    excluded_missing: int
    page: int
    page_size: int
    rows: tuple[SearchRow, ...]
    averages: tuple[Average, ...]
    warnings: tuple[str, ...]
    # 필터를 통과한 전체 표본의 지표별 중앙값(HTTP wire 직렬화 시 비어 있으면 키 생략).
    medians: tuple[Median, ...] = ()


@dataclass(frozen=True)
class ScreenIndex:
    details: tuple[DetailResult, ...]  # 기업코드 오름차순, 불변 snapshot


class CompareRequest(TypedDict):
    corp_codes: list[str]
    period: Period


@dataclass(frozen=True)
class Difference:
    base_corp_code: str
    target_corp_code: str
    key: Key
    period: Period
    delta: Decimal | None
    unit: Currency | Literal['pp']
    evidence_ids: tuple[str, ...]


@dataclass(frozen=True)
class CompareResult:
    period: Period
    companies: tuple[DetailResult, ...]
    differences: tuple[Difference, ...]
    warnings: tuple[str, ...]


@dataclass(frozen=True)
class AnalysisSection:
    title: str
    text: str
    evidence_ids: tuple[str, ...]


@dataclass(frozen=True)
class AnalysisResult:
    mode: Literal['llm', 'fallback', 'unavailable']
    corp_codes: tuple[str, ...]
    period: Period
    summary: str
    sections: tuple[AnalysisSection, ...]
    warnings: tuple[str, ...]


@dataclass(frozen=True)
class AnalysisFacts:
    companies: tuple[DetailResult, ...]  # 최대 5개; 입력 순서
    comparison: CompareResult | None = None
    search_total: int | None = None


@dataclass(frozen=True)
class ValueLookup:
    """직접 조회할 지표와 사용자가 요청한 결산 연도를 담는다."""

    key: Key
    label: str
    requested_year: int | None = None
    allow_latest_fallback: bool = False

    def period_in(self, report_year: int) -> Period | None:
        """연차 사업보고서의 당기·전기·전전기 열을 결산 연도에 대응시킨다."""
        if self.requested_year is None:
            return None
        periods: dict[int, Period] = {0: 'current', 1: 'previous', 2: 'two_back'}
        return periods.get(report_year - self.requested_year)


@dataclass(frozen=True)
class QueryPlan:
    state: Literal['READY', 'NEED_CLARIFICATION', 'UNSUPPORTED']
    intent: Intent
    search_request: SearchRequest | None
    corp_codes: tuple[str, ...]
    period: Period
    needs_analysis: bool
    message: str
    # 순위 제외 정책은 Agent 내부 계획에서만 전달한다.
    rank_only: bool = False
    value_lookup: ValueLookup | None = None


class ContextSearch(TypedDict):
    """후속 질문 문맥에 보관하는 직전 검색 조건 요약 (기간·페이지 정보 제외)."""

    query: str
    currency: Currency
    fs_div: FsDiv | None
    filters: list[Filter]
    trends: list[Trend]
    sort: Sort


class Context(TypedDict):
    """채팅방별 누적 후속 질문 문맥. last_period/last_search는 생략 가능(null 금지)."""

    corp_codes: list[str]
    last_intent: Intent | None
    last_period: NotRequired[Period]
    last_search: NotRequired[ContextSearch]


class AgentRequest(TypedDict):
    question: str
    context: NotRequired[Context]


@dataclass(frozen=True)
class AgentResponse:
    """v7.1 보완: SDS의 run 반환형. HTTP 경계 전 내부 Decimal 유지."""
    intent: Intent
    status: AgentStatus
    message: str
    search: SearchResult | None
    detail: DetailResult | None
    comparison: CompareResult | None
    analysis: AnalysisResult | None
    suggestions: tuple[str, ...]
    context: Context
    warnings: tuple[str, ...]


class DataRepository(Protocol):
    def resolve(self, query: str) -> list[CompanyRef]: ...
    def get_company(self, corp_code: str) -> CompanyRef: ...
    def get_accounts(self, corp_code: str) -> AccountBundle: ...
    def list_companies(self) -> list[CompanyRef]: ...
    def get_evidence(self, evidence_id: str) -> Evidence: ...


class FinanceService(Protocol):
    def detail(self, corp_code: str) -> DetailResult: ...
    def screen(self, request: SearchRequest, *, rank_only: bool = False) -> SearchResult: ...
    def compare(self, request: CompareRequest) -> CompareResult: ...


class ReportGenerator(Protocol):
    def generate(
        self,
        result: AnalysisFacts,
        question: str,
        period: Period,
        deadline: float,
    ) -> AnalysisResult: ...


class LLMClient(Protocol):
    def complete_json(
        self,
        messages: list[dict[str, str]],
        schema: dict,
        deadline: float,
    ) -> dict: ...


class AgentPlanner(Protocol):
    def plan(
        self,
        question: str,
        context: Context,
        deadline: float,
    ) -> QueryPlan: ...
