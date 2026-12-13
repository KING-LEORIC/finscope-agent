"""v8.1: 합성 wire fixture -> 내부 Python 객체의 전달 형태 확인.
실제 앱, 원본 데이터, 계산 서비스 또는 범용 직렬화 구현이 아니다.
"""
import json
from dataclasses import fields, is_dataclass, MISSING
from decimal import Decimal
from pathlib import Path
from types import UnionType
from typing import get_args, get_origin, get_type_hints

from internal_contract import (
    AccountBundle, AgentResponse, AnalysisFacts, CompareResult, DataRepository,
    DetailResult, Evidence, SearchResult, AccountKey, Period, Median, MetricKey, QueryPlan, ValueLookup,
)


def decode(tp, obj):
    """이 참조 예제의 기존 검증된 JSON만 변환. 일반 입력 검증기 아님."""
    if obj is None:
        return None
    if tp is Decimal:
        return Decimal(obj)
    origin, args = get_origin(tp), get_args(tp)
    if origin is UnionType and type(None) in args:
        return decode(next(t for t in args if t is not type(None)), obj)
    if origin is tuple:
        return tuple(decode(args[0], v) for v in obj)
    if is_dataclass(tp):
        hints = get_type_hints(tp)
        return tp(**{f.name: decode(hints[f.name], obj[f.name]) for f in fields(tp) if f.name in obj or (f.default is MISSING and f.default_factory is MISSING)})
    return obj


class FakeRepository:
    """단일 기업 mock. 실제 resolve/조회 오류 정책의 구현은 아님."""
    def __init__(self, detail, evidence):
        self.detail, self.evidence = detail, evidence

    def get_accounts(self, corp_code):
        company = self.get_company(corp_code)
        ids = dict.fromkeys(i for v in self.detail.accounts for i in v.evidence_ids)
        return AccountBundle(company, self.detail.accounts,
                             tuple(self.get_evidence(i) for i in ids), self.detail.warnings)

    def get_company(self, corp_code):
        if corp_code != self.detail.company.corp_code:
            raise KeyError(corp_code)  # 예제만; 실제 도메인 오류 아님
        return self.detail.company

    def resolve(self, query):
        c = self.detail.company
        return [c] if query in (c.corp_code, c.stock_code, c.corp_name) else []

    def list_companies(self):
        return [self.detail.company]

    def get_evidence(self, evidence_id):
        return self.evidence[evidence_id]


def receive(repo: DataRepository, corp_code: str) -> AccountBundle:
    return repo.get_accounts(corp_code)


def main():
    mock = json.loads((Path(__file__).parent.parent / 'mock_examples.json').read_text(encoding='utf-8'))
    detail = decode(DetailResult, mock['detail_response'])
    evidence = {k: decode(Evidence, v) for k, v in mock['evidence_by_id'].items()}
    repo = FakeRepository(detail, evidence)
    bundle = receive(repo, detail.company.corp_code)
    assert len(bundle.accounts) == 27
    assert [(v.key, v.period) for v in bundle.accounts] == [
        (k, p) for k in get_args(AccountKey) for p in get_args(Period)]
    assert all(v.value is None or isinstance(v.value, Decimal) for v in bundle.accounts)
    assert all(repo.get_evidence(i).company == bundle.company for v in bundle.accounts for i in v.evidence_ids)
    assert len(detail.metrics) == 18 and len(detail.series) == 15
    search = decode(SearchResult, mock['search_initial_response'])
    assert search.applied['page_size'] == 20 and len(search.averages) == 6
    assert all(len(r.values) == 15 and len(r.series) == 2 for r in search.rows)
    # 외부 v8.0 fixture에는 medians가 없다. 기본값과 신규 필드 전달을 별도 합성 예제로 확인한다.
    assert search.medians == () if 'medians' not in mock['search_initial_response'] else len(search.medians) == 6
    enriched = {**mock['search_initial_response'], 'medians': [
        {'key': k, 'value': '0', 'count': 1} for k in get_args(MetricKey)]}
    with_medians = decode(SearchResult, enriched)
    assert len(with_medians.medians) == 6
    assert all(isinstance(m, Median) and m.value == Decimal('0') for m in with_medians.medians)
    plan = QueryPlan('READY', 'DETAIL', None, (detail.company.corp_code,), 'current', False, '',
                     value_lookup=ValueLookup('revenue', '매출액', 2024))
    assert not plan.rank_only and plan.value_lookup.period_in(2025) == 'previous'
    compare = decode(CompareResult, mock['compare_response'])
    assert len(compare.differences) == (len(compare.companies) - 1) * 15
    facts = AnalysisFacts(companies=compare.companies, comparison=compare)
    assert len(facts.companies) <= 5
    for name in ('agent_response', 'agent_detail_response', 'agent_compare_response',
                 'agent_analyze_response', 'agent_clarification_response', 'agent_unsupported_response',
                 'agent_partial_response', 'agent_search_analysis_response',
                 'agent_followup_add_200_response', 'agent_followup_clarify_200_response'):
        agent = decode(AgentResponse, mock[name])
        if agent.status in ('NEED_CLARIFICATION', 'UNSUPPORTED'):
            assert all(x is None for x in (agent.search, agent.detail, agent.comparison, agent.analysis))
        else:
            assert getattr(agent, {'SEARCH':'search','DETAIL':'detail','COMPARE':'comparison','ANALYZE':'analysis'}[agent.intent]) is not None
    print('PASS: AccountBundle 27, DetailResult 45/15, SearchResult, CompareResult, AnalysisFacts, AgentResponse 10 cases (mock only)')


if __name__ == '__main__':
    main()
