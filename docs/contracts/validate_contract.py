"""설계 계약과 합성 예시 검증. 실행: python -m pip install jsonschema; python validate_contract.py."""
from pathlib import Path
from copy import deepcopy
from semantic_rules import check_semantics
import json
from statistics import median
from decimal import Decimal, ROUND_HALF_UP, localcontext
from jsonschema import Draft202012Validator

root = Path(__file__).resolve().parent
api = json.loads((root / 'api_contract.json').read_text(encoding='utf-8'))
mock = json.loads((root / 'mock_examples.json').read_text(encoding='utf-8'))
schemas = api['components']['schemas']
checks = 0

def check(condition, message):
    global checks
    if not condition:
        raise AssertionError(message)
    checks += 1

def validator(schema):
    return Draft202012Validator({'$schema':'https://json-schema.org/draft/2020-12/schema', 'components':api['components'], **schema})

def validate(name, value):
    validator({'$ref':f'#/components/schemas/{name}'}).validate(value)
    check(True, name)

for name, schema in schemas.items():
    Draft202012Validator.check_schema(schema)
    check(True, name)
check(len(api['paths']) == 7, '7 endpoints')
# The four directions are normative in DATA SPEC and the internal interface.
from examples.internal_contract import TrendDirection
from typing import get_args
expected_directions = ('increasing', 'decreasing', 'any_decrease', 'no_decrease')
check(tuple(schemas['Trend']['properties']['direction']['enum']) == expected_directions, 'wire trend directions')
check(get_args(TrendDirection) == expected_directions, 'internal trend directions')
for direction in expected_directions:
    for key in ('revenue', 'operating_income'):
        trend = {'key': key, 'direction': direction}
        validate('Trend', trend)
        validate('SearchRequest', {'trends': [trend]})
        applied = deepcopy(mock['search_empty_response']['applied'])
        applied['trends'] = [trend]
        validate('AppliedSearch', applied)
        result = deepcopy(mock['search_empty_response'])
        result['applied'] = applied
        validate('SearchResult', result)
        check_semantics('SearchResult', result)
        context_search = {k: applied[k] for k in ('query', 'currency', 'fs_div', 'filters', 'trends', 'sort')}
        validate('ContextSearch', context_search)
        context = {'corp_codes': [], 'last_intent': 'SEARCH', 'last_period': applied['period'], 'last_search': context_search}
        validate('Context', context)
        validate('AgentRequest', {'question': '그 조건 그대로 전기로', 'context': context})
        check(not validator({'$ref': '#/components/schemas/SearchRequest'}).is_valid({'trends': [trend, trend]}), 'duplicate trend')
check(not validator({'$ref': '#/components/schemas/Trend'}).is_valid({'key': 'revenue', 'direction': 'unknown'}), 'unknown trend direction')
for path, methods in api['paths'].items():
    for operation in methods.values():
        if 'requestBody' in operation:
            body = operation['requestBody']['content']['application/json']
            validator(body['schema']).validate(body['example']); check(True, path)
        for status, response in operation['responses'].items():
            body = response['content']['application/json']
            validator(body['schema']).validate(body['example']); check(True, path + status)
            if status != '200':
                check(body['example']['error']['code'] in {'422':['VALIDATION_ERROR'],'404':['COMPANY_NOT_FOUND','EVIDENCE_NOT_FOUND'],'409':['INCOMPATIBLE_BASIS'],'503':['DATA_NOT_READY'],'500':['INTERNAL_ERROR']}[status], 'error code mapping')
for key, value in mock.items():
    if key.startswith('agent_') and key.endswith('_response'): validate('AgentResponse', value)
    elif key.startswith('detail_') and key.endswith('_response'): validate('DetailResult', value)
    elif key.startswith('search_') and key.endswith('_response'): validate('SearchResult', value)
    elif key.startswith('analysis_') and key.endswith('_response'): validate('AnalysisResult', value)
    elif key.startswith('error_'): validate('ErrorResponse', value)
for example in mock['negative_requests']:
    check(not validator({'$ref':f"#/components/schemas/{example['schema']}"}).is_valid(example['body']), 'negative request accepted')
A = schemas['AccountKey']['enum']; M = schemas['MetricKey']['enum']; K = A+M; P = ['two_back','previous','current']
evidence = mock['evidence_by_id']
for eid, e in evidence.items():
    validate('Evidence', e); check(eid == e['evidence_id'], 'evidence id')
    check(e['amount'] is None or Decimal(e['amount']) == Decimal(e['raw_amount']), 'raw amount')

def refs(value):
    if isinstance(value,dict):
        if 'evidence_ids' in value: check(all(e in evidence for e in value['evidence_ids']), 'unresolved evidence')
        for v in value.values(): refs(v)
    elif isinstance(value,list):
        for v in value: refs(v)
refs(mock)

def exact_metric(d, k, period):
    a = {(v['key'],v['period']): Decimal(v['value']) if v['value'] is not None else None for v in d['accounts']}
    prev = P[P.index(period)-1] if period != 'two_back' else None
    keys = {'operating_margin':[('operating_income',period),('revenue',period)], 'net_margin':[('net_income',period),('revenue',period)], 'debt_ratio':[('liabilities',period),('equity',period)], 'current_ratio':[('current_assets',period),('current_liabilities',period)], 'revenue_growth':[('revenue',period),('revenue',prev)], 'roe':[('net_income',period),('equity',period),('equity',prev)]}[k]
    vs = [a.get(key) for key in keys]
    if any(x is None for x in vs) or any(x <= 0 for x in vs[1:]): return None
    with localcontext() as ctx:
        ctx.prec = 50
        return (vs[0]-vs[1])/vs[1]*100 if k=='revenue_growth' else vs[0]*200/(vs[1]+vs[2]) if k=='roe' else vs[0]/vs[1]*100

def rounded(x): return x.quantize(Decimal('.01'), rounding=ROUND_HALF_UP) if x is not None else None

def number(v): return Decimal(v) if v is not None else None

all_details = mock['compare_response']['companies'] + [mock['detail_missing_response']]
for d in all_details:
    validate('DetailResult', d)
    check([(v['key'],v['period']) for v in d['accounts']] == [(k,t) for k in A for t in P], 'account slots')
    check([(v['key'],v['period']) for v in d['metrics']] == [(k,t) for k in M for t in P], 'metric slots')
    lookup = {(v['key'],v['period']):v for v in d['accounts']+d['metrics']}
    check([s['key'] for s in d['series']] == K, 'series keys')
    for s in d['series']:
        check(s['corp_code'] == d['company']['corp_code'] and s['points'] == [lookup[s['key'],t] for t in P], 'series consistency')
    for v in d['accounts']:
        check(v['unit']==d['company']['currency'], 'currency')
        for eid in v['evidence_ids']:
            e=evidence[eid];check(e['company']==d['company'] and e['period']==v['period'] and e['amount']==v['value'], 'source consistency')
    for v in d['metrics']:
        check(v['unit']=='%' and number(v['value']) == rounded(exact_metric(d,v['key'],v['period'])), 'ratio formula')
search=mock['search_response']; check(search['total']==len(all_details)==len(search['rows']), 'search count')
for row,d in zip(search['rows'],all_details):
    check(row['company']==d['company'] and row['values']==[v for v in d['accounts']+d['metrics'] if v['period']==search['applied']['period']], 'search rows')
    for s in row['series']:
        check(s in d['series'], 'search series')
    trend=next(s for s in row['series'] if s['key']=='operating_income')
    a,b,c=[Decimal(v['value']) for v in trend['points']];check(a>b>c, 'trend')
for avg in search['averages']:
    vals=[exact_metric(d,avg['key'],'current') for d in all_details];vals=[v for v in vals if v is not None]
    check(avg['count']==len(vals) and number(avg['value'])==rounded(sum(vals)/len(vals)),'average')
for med in search['medians']:
    vals=[exact_metric(d,med['key'],'current') for d in all_details]; vals=[v for v in vals if v is not None]
    check(med['count']==len(vals) and number(med['value'])==rounded(median(vals) if vals else None),'median')
compare=mock['compare_response'];check(len(compare['differences'])==15,'difference count')
for diff in compare['differences']:
    key=diff['key'];a,b=all_details[:2]
    if key in M: x,y=[exact_metric(d,key,'current') for d in (a,b)];delta=rounded(y-x) if x is not None and y is not None else None
    else: x,y=[number(next(v['value'] for v in d['accounts'] if v['key']==key and v['period']=='current')) for d in (a,b)];delta=y-x if x is not None and y is not None else None
    check(number(diff['delta'])==delta,'difference formula')
for k,v in mock.items():
    if not (k.startswith('agent_') and k.endswith('_response')): continue
    if v['status'] in ('NEED_CLARIFICATION','UNSUPPORTED'):
        check(all(v[x] is None for x in ('search','detail','comparison','analysis')), 'empty agent payload')
    else:
        field={'SEARCH':'search','DETAIL':'detail','COMPARE':'comparison','ANALYZE':'analysis'}[v['intent']]
        check(v[field] is not None,'agent primary payload')
print(f'PASS: {len(api["paths"])} endpoints, {len(schemas)} schemas, {len(evidence)} evidence records; {checks} static checks (not actual API/CSV/LLM tests).')
