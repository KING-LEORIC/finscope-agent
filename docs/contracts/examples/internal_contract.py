"""B/C/D 구현 전 합의용 내부 모델·Protocol. 실제 앱이나 계산 구현은 아니다.
core/internal_models.py 및 core/protocols.py로 이관한다. Python 3.11+.
"""
from dataclasses import dataclass
from decimal import Decimal
from typing import Literal, Protocol, TypedDict, NotRequired

Period = Literal['two_back', 'previous', 'current']
AccountKey = Literal['assets','liabilities','equity','current_assets','current_liabilities','revenue','operating_income','net_income','operating_cash_flow']
MetricKey = Literal['operating_margin','net_margin','debt_ratio','current_ratio','revenue_growth','roe']
Key = AccountKey | MetricKey
Currency = Literal['KRW','USD','CNY','JPY']
FsDiv = Literal['CFS','OFS']
Status = Literal['OK','MISSING_ACCOUNT','MISSING_AMOUNT','INVALID_AMOUNT','AMBIGUOUS_ACCOUNT','INVALID_DENOMINATOR','PERIOD_MISMATCH','UNAVAILABLE_PERIOD']
Intent = Literal['SEARCH','DETAIL','COMPARE','ANALYZE','UNSUPPORTED']
AgentStatus = Literal['OK','PARTIAL','NEED_CLARIFICATION','UNSUPPORTED']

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
    sj_div: Literal['BS','IS','CIS','CF']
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
    op: Literal['gte','lte','eq','gt','lt']
    value: str  # 검증된 DecimalString; 계산 시 Decimal(value)

class Trend(TypedDict):
    key: Literal['revenue','operating_income']
    direction: Literal['increasing','decreasing','any_decrease','no_decrease']

class Sort(TypedDict):
    key: Key | Literal['corp_name']
    direction: Literal['asc','desc']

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
    mode: Literal['llm','fallback','unavailable']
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
class QueryPlan:
    state: Literal['READY','NEED_CLARIFICATION','UNSUPPORTED']
    intent: Intent
    search_request: SearchRequest | None
    corp_codes: tuple[str, ...]
    period: Period
    needs_analysis: bool
    message: str

class ContextSearch(TypedDict):
    query: str
    currency: Currency
    fs_div: FsDiv | None
    filters: list[Filter]
    trends: list[Trend]
    sort: Sort

class Context(TypedDict):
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
    def screen(self, request: SearchRequest) -> SearchResult: ...
    def compare(self, request: CompareRequest) -> CompareResult: ...

class ReportGenerator(Protocol):
    def generate(self, result: AnalysisFacts, question: str, period: Period, deadline: float) -> AnalysisResult: ...

class LLMClient(Protocol):
    def complete_json(self, messages: list[dict[str, str]], schema: dict, deadline: float) -> dict: ...

class AgentPlanner(Protocol):
    def plan(self, question: str, context: Context, deadline: float) -> QueryPlan: ...
