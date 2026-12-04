// 고정 시나리오용. 기본 정상 시나리오도 실제 검색/계산을 대신하지 않는다.
import type { Evidence, ErrorResponse } from '../types';
type Scenario={id:string;method:string;path:string;path_template:string;http_status:number;mock_key:string;request_body:unknown};
type Manifest={scenarios:Scenario[]};
type Fixtures=Record<string,unknown> & {evidence_by_id:Record<string,Evidence>;error_evidence_404:ErrorResponse;error_detail_422:ErrorResponse;error_evidence_422:ErrorResponse;error_404:ErrorResponse};
export function createMockFetch(manifest:Manifest,fixtures:Fixtures,selected:Record<string,string>={}):typeof fetch {
  return async (input,init)=>{
    const request=new Request(typeof input==='string'?new URL(input,'http://localhost'):input,init);
    if(request.signal.aborted)throw new DOMException('Aborted','AbortError');
    const url=new URL(request.url), path=url.pathname, method=request.method;
    const response=(status:number,body:unknown)=>new Response(JSON.stringify(body),{status,headers:{'Content-Type':'application/json'}});
    const candidates=manifest.scenarios.filter(s=>s.method===method&&(s.path_template===path||(/^\/api\/v1\/(companies|evidence)\/[^/]+$/.test(path)&&s.path_template===path.replace(/[^/]+$/,s.path_template.endsWith('{corp_code}')?'{corp_code}':'{evidence_id}'))));
    const chosen=candidates.find(s=>s.id===selected[s.path_template]);
    if(chosen)return response(chosen.http_status,fixtures[chosen.mock_key]);
    if(method==='GET'&&path.startsWith('/api/v1/evidence/')){
      const id=decodeURIComponent(path.split('/').pop()!);
      if(!/^[A-Za-z0-9_-]{1,128}(?![\s\S])/.test(id))return response(422,fixtures.error_evidence_422);
      return Object.hasOwn(fixtures.evidence_by_id,id)?response(200,fixtures.evidence_by_id[id]):response(404,fixtures.error_evidence_404);
    }
    if(method==='POST'&&path==='/api/v1/companies/search'){
      let body:Record<string,unknown>;
      try{body=await request.json();}catch{return response(422,fixtures.error_search_422);}
      if(!body||typeof body!=='object'||Array.isArray(body))return response(422,fixtures.error_search_422);
      const initial=(fixtures.search_initial_response as {applied:Record<string,unknown>}).applied;
      const equal=(a:unknown,b:unknown):boolean=>{
        if(a===b)return true;
        if(!a||!b||typeof a!=='object'||typeof b!=='object'||Array.isArray(a)!==Array.isArray(b))return false;
        const x=a as Record<string,unknown>,y=b as Record<string,unknown>;
        return Object.keys(x).length===Object.keys(y).length&&Object.keys(x).every(k=>Object.hasOwn(y,k)&&equal(x[k],y[k]));
      };
      if(Object.entries(body).every(([k,v])=>Object.hasOwn(initial,k)&&equal(v,initial[k])))return response(200,fixtures.search_initial_response);
    }
    const normal=candidates.find(s=>s.http_status===200&&s.path===path);
    if(normal)return response(200,fixtures[normal.mock_key]);
    if(method==='GET'&&path.startsWith('/api/v1/companies/')){
      const code=decodeURIComponent(path.split('/').pop()!);
      if(!/^[0-9]{8}(?![\s\S])/.test(code))return response(422,fixtures.error_detail_422);
      const compare=fixtures.compare_response as {companies:Array<{company:{corp_code:string}}>};
      const missing=fixtures.detail_missing_response as {company:{corp_code:string}};
      const d=[...compare.companies,missing].find(x=>x.company.corp_code===code);
      return d?response(200,d):response(404,fixtures.error_404);
    }
    // 미등록 경로는 앱 계약의 범위 밖이다.
    return response(404,{message:'Mock route not found'});
  };
}
