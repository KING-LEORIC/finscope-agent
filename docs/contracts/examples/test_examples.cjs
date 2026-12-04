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
(async()=>{
 let n=0;
 for(const s of manifest.scenarios){
  if(s.http_status!==200)continue;
  const model=contract.paths[s.path_template][s.method.toLowerCase()].responses['200'].content['application/json'].schema.$ref.split('/').pop();
  check(validateSemantics(model,m[s.mock_key]),s.id);n++;
 }
 const mutations=[['SearchResult','search_response',x=>x.page=2],['DetailResult','detail_response',x=>x.series[0].corp_code='99999999'],['DetailResult','detail_response',x=>x.accounts[1]=x.accounts[0]],['CompareResult','compare_response',x=>x.differences[0].target_corp_code='99999999'],['AgentResponse','agent_analyze_response',x=>x.analysis.corp_codes=['99999999']],['AgentResponse','agent_response',x=>x.search=null],['AnalysisResult','analysis_unavailable_response',x=>x.sections=m.analysis_response.sections],['SearchRequest','search_request',x=>x.trends=[{key:'revenue',direction:'increasing'},{key:'revenue',direction:'decreasing'}]]];
 for(const [model,key,mutate] of mutations){const x=structuredClone(m[key]);mutate(x);check(!validateSemantics(model,x),model);n++;}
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
