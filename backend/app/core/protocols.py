"""모듈 간 의존성 역전용 Protocol 정의 (B/C/D 공통 계약)."""
from typing import Protocol

from app.core.internal_models import (
    AccountBundle,
    AnalysisFacts,
    AnalysisResult,
    CompanyRef,
    CompareRequest,
    CompareResult,
    Context,
    DetailResult,
    Evidence,
    Period,
    QueryPlan,
    SearchRequest,
    SearchResult,
)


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
