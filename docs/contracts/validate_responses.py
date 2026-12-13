"""v4 응답 fixture 및 endpoint별 상태/요청/의미 계약 검증. 실제 API 호출 아님."""
import json, re
from pathlib import Path
from jsonschema import Draft202012Validator
from semantic_rules import check_semantics
root = Path(__file__).resolve().parent
load = lambda n: json.loads((root/n).read_text(encoding='utf-8'))
api, mock, manifest = map(load, ('api_contract.json','mock_examples.json','response_scenarios.json'))
schemas=api['components']['schemas']; scenarios=manifest['scenarios']; checks=0

def check(ok,msg):
    global checks
    if not ok: raise AssertionError(msg)
    checks+=1

def valid(schema,v):
    return Draft202012Validator({'$schema':'https://json-schema.org/draft/2020-12/schema','components':api['components'],**schema}).is_valid(v)

def agent(r):
    fields={'search','detail','comparison','analysis'}; present={k for k in fields if r[k] is not None}
    if r['status'] in ('NEED_CLARIFICATION','UNSUPPORTED'):
        check(not present,'agent no panels');check((r['intent']=='UNSUPPORTED')==(r['status']=='UNSUPPORTED'),'agent unsupported');return
    primary={'SEARCH':'search','DETAIL':'detail','COMPARE':'comparison','ANALYZE':'analysis'}[r['intent']]
    check(primary in present,'agent primary');check(present <= ({primary,'analysis'} if primary!='analysis' else {'analysis','detail','comparison'}),'agent permitted panels')
    if primary=='analysis':
        check(not {'detail','comparison'}<=present,'one secondary panel')
        if 'detail' in present:check(len(r['analysis']['corp_codes'])==1 and r['detail']['company']['corp_code']==r['analysis']['corp_codes'][0],'analysis detail target')
        if 'comparison' in present:check(r['analysis']['corp_codes']==[x['company']['corp_code'] for x in r['comparison']['companies']],'analysis compare target')
    if primary=='search' and r['analysis']:
        check(set(r['analysis']['corp_codes'])<={x['company']['corp_code'] for x in r['search']['rows'][:5]},'search analysis targets')

def search(r):
    check(r['page']==r['applied']['page'] and r['page_size']==r['applied']['page_size'],'applied pagination')
    check(0<=r['total']<=r['universe_count'] and len(r['rows'])==max(0,min(r['page_size'],r['total']-(r['page']-1)*r['page_size'])),'search pagination')
    check(len({x['company']['corp_code'] for x in r['rows']})==len(r['rows']),'search unique companies')
    for avg in r['averages']:check(0<=avg['count']<=r['total'] and ((avg['value'] is None)==(avg['count']==0)),'average validity')
    for med in r.get('medians', []):check(0<=med['count']<=r['total'] and ((med['value'] is None)==(med['count']==0)),'median validity')
    for row in r['rows']:
        check({(v['key'],v['period']) for v in row['values']}=={(k,r['applied']['period']) for k in schemas['Key']['enum']},'search key/period coverage')

def recursive(r):
    if isinstance(r,dict):
        if 'evidence_ids' in r:check(all(e in mock['evidence_by_id'] for e in r['evidence_ids']),'evidence references')
        if set(schemas['Value']['required'])==set(r):check((r['status']=='OK')==(r['value'] is not None) and (r['status']!='OK' or bool(r['evidence_ids'])),'value null/status')
        if set(schemas['SearchResult']['required']) <= set(r):search(r)
        if set(schemas['AgentResponse']['required'])==set(r):agent(r)
        if set(schemas['AnalysisResult']['required'])==set(r) and r['mode']=='unavailable':check(r['sections']==[],'unavailable sections')
        for v in r.values():recursive(v)
    elif isinstance(r,list):
        for v in r:recursive(v)

coverage=set(); ids=set()
for s in scenarios:
    check(s['id'] not in ids,'unique scenario');ids.add(s['id'])
    path,method,status=s['path_template'],s['method'].lower(),str(s['http_status']);op=api['paths'][path][method];coverage.add((path,method,status))
    response=load(s['response_file']);check(response==mock[s['mock_key']],s['id']+' source equality')
    check(valid(op['responses'][status]['content']['application/json']['schema'],response),s['id']+' response schema')
    if 'requestBody' in op:check(valid(op['requestBody']['content']['application/json']['schema'],s['request_body'])==(status!='422'),s['id']+' request validity')
    else:check(s['request_body'] is None,'GET no body')
    for param in op.get('parameters',[]):
        if param['in']!='path':continue
        prefix,suffix=path.split('{'+param['name']+'}');actual=s['path'];check(actual.startswith(prefix) and actual.endswith(suffix),'path template')
        value=actual[len(prefix):len(actual)-len(suffix) if suffix else None]
        check(valid(param['schema'],value)==(status!='422'),'path parameter validity')
        if status=='200':check(value==(response['company']['corp_code'] if param['name']=='corp_code' else response['evidence_id']),'path response identity')
    if status=='200':
        recursive(response)
        model=op['responses'][status]['content']['application/json']['schema']['$ref'].rsplit('/',1)[-1]
        check_semantics(model,response);check(True,'response semantics')
        if path.endswith('/agent/query'):
            ctx=response['context']; prior=s['request_body'].get('context',{'corp_codes':[],'last_intent':None})
            if response['status'] in ('NEED_CLARIFICATION','UNSUPPORTED'):
                check(ctx==prior,'clarification preserves valid context fixture')
            else:
                check('last_period' in ctx,'successful context period')
                if response['search']:
                    a=response['search']['applied'];check(ctx['last_period']==a['period'] and ctx['last_search']=={k:a[k] for k in ('query','currency','fs_div','filters','trends','sort')},'applied search context')
                else:
                    check('last_search' not in ctx,'non-search context clears search')
                    if response['comparison']:check(ctx['last_period']==response['comparison']['period'],'comparison context period')
                    if response['analysis']:check(ctx['last_period']==response['analysis']['period'],'analysis context period')
        if path.endswith('/search'):
            defaults={k:v['default'] for k,v in schemas['SearchRequest']['properties'].items()}
            check(response['applied']=={**defaults,**s['request_body']},'search applied request/defaults')
        if path.endswith('/compare'):check(s['request_body']['corp_codes']==[x['company']['corp_code'] for x in response['companies']],'compare request order')
        if path.endswith('/analyze'):check(s['request_body']['corp_codes']==response['corp_codes'],'analyze request scope')
    else:
        code=response['error']['code'];allowed={'422':{'VALIDATION_ERROR'},'404':{'EVIDENCE_NOT_FOUND'} if path.endswith('{evidence_id}') else {'COMPANY_NOT_FOUND'},'409':{'INCOMPATIBLE_BASIS'},'503':{'DATA_NOT_READY'},'500':{'INTERNAL_ERROR'}}
        check(code in allowed[status],'status/code')
        if status=='422':check(response['error']['details']['issues'][0]['loc'][0]==('body' if method=='post' else 'path'),'validation location')
expected={(p,m,s) for p,ops in api['paths'].items() for m,op in ops.items() for s in op['responses']}
check(coverage==expected,'all endpoint/status combinations covered')
check({x.name for x in (root/'responses').glob('*.json')}=={Path(s['response_file']).name for s in scenarios},'fixture inventory')
print(f'PASS: {len(scenarios)} response scenarios; {len(coverage)} endpoint/status combinations; {checks} static checks (not live API/CSV/LLM).')
