// Node 20+; pass tsc --outDir output path. No Ajv installed: structural schema tests are Python-only.
const assert = require('node:assert/strict');
const path = require('node:path');
const fs = require('node:fs');
const out = path.resolve(process.argv[2]);
const {validateSemantics,createValidator}=require(path.join(out,'examples/validator.js'));
const {createMockFetch}=require(path.join(out,'examples/mock_fetch.js'));
const {createClient,ContractError,HttpError}=require(path.join(out,'examples/response_client.js'));
const load=n=>JSON.parse(fs.readFileSync(path.join(__dirname,'..',n),'utf8'));
const m=load('mock_examples.json'),manifest=load('response_scenarios.json'),contract=load('api_contract.json');
const check=(ok,msg)=>assert.ok(ok,msg);
const {formatCurrencyAmount,toBaseAmount}=require(path.join(out,'examples/currency_format.js'));
(async()=>{
 let n=0;
 for(const s of manifest.scenarios){
  if(s.http_status!==200)continue;
  const model=contract.paths[s.path_template][s.method.toLowerCase()].responses['200'].content['application/json'].schema.$ref.split('/').pop();
  check(validateSemantics(model,m[s.mock_key]),s.id);n++;
 }
 const legacy=structuredClone(m.search_response);delete legacy.medians;check(validateSemantics('SearchResult',legacy),'legacy search');n++;
 for(const change of [x=>x.medians=null,x=>x.medians.pop(),x=>x.medians[1]=x.medians[0],x=>x.medians[0].count=x.total+1,x=>x.medians[0].value=null]){const x=structuredClone(m.search_response);change(x);check(!validateSemantics('SearchResult',x),'median mutation');n++;}
 const mutations=[['SearchResult','search_response',x=>x.page=2],['DetailResult','detail_response',x=>x.series[0].corp_code='99999999'],['DetailResult','detail_response',x=>x.accounts[1]=x.accounts[0]],['CompareResult','compare_response',x=>x.differences[0].target_corp_code='99999999'],['AgentResponse','agent_analyze_response',x=>x.analysis.corp_codes=['99999999']],['AgentResponse','agent_response',x=>x.search=null],['AnalysisResult','analysis_unavailable_response',x=>x.sections=m.analysis_response.sections],['SearchRequest','search_request',x=>x.trends=[{key:'revenue',direction:'increasing'},{key:'revenue',direction:'decreasing'}]]];
 for(const [model,key,mutate] of mutations){const x=structuredClone(m[key]);mutate(x);check(!validateSemantics(model,x),model);n++;}
 // v7.2 currency positives and negatives: independent from fixed 46 HTTP cases.
 for(const [currency,c] of Object.entries(load('currency_examples.json').cases)){
  check(validateSemantics('SearchResult',c.search_response),currency);n++;
  for(const d of c.details){check(validateSemantics('DetailResult',d),currency);n++;}
  if(c.compare_response){check(validateSemantics('CompareResult',c.compare_response),currency);n++;}
 }
 const extra=[
  ['SearchResult','search_response',x=>x.rows[0].series[0].points[0].unit='USD'],
  ['SearchResult','search_response',x=>x.applied.currency='USD'],
  ['DetailResult','detail_response',x=>x.accounts[0].unit='USD'],
  ['CompareResult','compare_response',x=>x.differences[0].unit='USD'],
  ['CompareResult','compare_response',x=>{const d=x.companies[1];d.company.currency='USD';d.accounts.forEach(v=>v.unit='USD');d.series.forEach(s=>s.points.forEach(v=>{if(v.unit==='KRW')v.unit='USD';}));}],
  ...[['SearchResult','search_response'],['DetailResult','detail_response'],['CompareResult','compare_response'],['AnalysisResult','analysis_response'],['AgentResponse','agent_response']].map(([model,key])=>[model,key,x=>x.warnings=x.warnings.filter(v=>v!=='UNIT_SCALE_UNVERIFIED')])
 ];
 for(const [model,key,mutate] of extra){const x=structuredClone(m[key]);mutate(x);check(!validateSemantics(model,x),model);n++;}
 for(const [currency,label] of [['KRW','원'],['USD','달러'],['CNY','위안'],['JPY','엔']]){
  assert.equal(formatCurrencyAmount('100000000',currency,'eok'),`1억 ${label}`);n++;
  assert.equal(formatCurrencyAmount('9007199254740993.25',currency),`9,007,199,254,740,993.25 ${label}`);n++;
 }
 assert.equal(formatCurrencyAmount(null,'KRW'),'N/A');n++;
 assert.equal(formatCurrencyAmount('0','KRW'),'0 원');n++;
 assert.equal(formatCurrencyAmount('-1250000','USD','man'),'-125만 달러');n++;
 assert.equal(formatCurrencyAmount('-150','USD','man'),'-0.02만 달러');n++;
 assert.equal(toBaseAmount('100','eok'),'10000000000');n++;
 assert.equal(toBaseAmount('1.2345678901234','jo'),'1234567890123.4');n++;
 assert.equal(toBaseAmount('-0.1','man'),'-1000');n++;
 assert.throws(()=>toBaseAmount('1e3','base'));n++;
 assert.throws(()=>toBaseAmount('1'.repeat(128),'jo'));n++;
 const fetcher=createMockFetch(manifest,m);
 for(const [id,e] of Object.entries(m.evidence_by_id)){const res=await fetcher('/api/v1/evidence/'+id);assert.equal(res.status,200);assert.deepEqual(await res.json(),e);n++;}
 assert.equal((await fetcher('/api/v1/evidence/not_registered')).status,404);n++;
 assert.equal((await fetcher('/api/v1/evidence/'+encodeURIComponent('bad\n'))).status,422);n++;
 for(const d of [...m.compare_response.companies,m.detail_missing_response]){const res=await fetcher('/api/v1/companies/'+d.company.corp_code);assert.deepEqual(await res.json(),d);n++;}
 const selected=createMockFetch(manifest,m,{'/api/v1/compare':'compare_409'});assert.equal((await selected('/api/v1/compare',{method:'POST'})).status,409);n++;
 const client=createClient(validateSemantics,'',fetcher);
 assert.deepEqual(await client.search({}),m.search_initial_response);n++;
 assert.deepEqual(await client.search(m.search_initial_response.applied),m.search_initial_response);n++;
 assert.deepEqual(await client.search(m.search_request),m.search_response);n++;
assert.deepEqual(await client.detail(m.detail_response.company.corp_code),m.detail_response);n++;
 await assert.rejects(client.evidence('not_registered'),HttpError);n++;
 const abort=new AbortController();abort.abort();await assert.rejects(client.health(abort.signal),{name:'AbortError'});n++;
 const wrong=createClient(validateSemantics,'',async()=>new Response(JSON.stringify(m.detail_response)));await assert.rejects(wrong.detail('99999999'),ContractError);n++;
 const fake=createValidator(contract,()=>()=>false);assert.equal(fake('DetailResult',m.detail_response),false);assert.equal(fake('Unknown',{}),false);n+=2;
 console.log(`PASS: ${n} Node reference checks (semantic, mock, client; Ajv structural validation not executed).`);
})().catch(e=>{console.error(e);process.exitCode=1;});
