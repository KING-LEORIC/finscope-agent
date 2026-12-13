// 구조 검증은 Ajv 2020-12, 의미 검증은 이 파일. 컴파일러 주입으로 독립 시험 가능.
import type { DetailResult, SearchResult, CompareResult, AgentResponse, AnalysisResult, Value, Series, Key, Period, SearchRequest } from '../types';
const accounts: Key[] = ['assets','liabilities','equity','current_assets','current_liabilities','revenue','operating_income','net_income','operating_cash_flow'];
const metrics: Key[] = ['operating_margin','net_margin','debt_ratio','current_ratio','revenue_growth','roe'];
const keys = [...accounts,...metrics];
const periods: Period[] = ['two_back','previous','current'];
const eq = (a: unknown,b: unknown): boolean => {
  if (a===b) return true;
  if (Array.isArray(a) && Array.isArray(b)) return a.length===b.length && a.every((x,i)=>eq(x,b[i]));
  if (a && b && typeof a==='object' && typeof b==='object' && !Array.isArray(a) && !Array.isArray(b)) {
    const x=a as Record<string,unknown>, y=b as Record<string,unknown>;
    return Object.keys(x).length===Object.keys(y).length && Object.keys(x).every(k=>Object.hasOwn(y,k)&&eq(x[k],y[k]));
  }
  return false;
};
const unique = (a: string[]) => new Set(a).size===a.length;
const sameSet = (a: string[],b: string[]) => unique(a)&&a.length===b.length&&a.every(x=>b.includes(x));
const hasUnitWarning = (r: {warnings: string[]}) => r.warnings.includes('UNIT_SCALE_UNVERIFIED');
const slot = (v: Value) => `${v.key}:${v.period}`;
const seriesOK = (s: Series) => eq(s.points.map(v=>v.period),periods)&&s.points.every(v=>v.key===s.key);
const detailOK = (r: DetailResult) => {
  const all=[...r.accounts,...r.metrics];
  return hasUnitWarning(r) && eq(r.accounts.map(slot),accounts.flatMap(k=>periods.map(p=>`${k}:${p}`))) &&
    eq(r.metrics.map(slot),metrics.flatMap(k=>periods.map(p=>`${k}:${p}`))) &&
    r.accounts.every(v=>v.unit===r.company.currency) && r.metrics.every(v=>v.unit==='%') &&
    eq(r.series.map(s=>s.key),keys) && r.series.every(s=>seriesOK(s)&&s.corp_code===r.company.corp_code&&
      eq(s.points,periods.map(p=>all.find(v=>v.key===s.key&&v.period===p))));
};
const searchOK = (r: SearchResult) => {
  const a=r.applied;
  return hasUnitWarning(r) && unique(a.trends.map(t=>t.key)) && r.page===a.page && r.page_size===a.page_size &&
    r.total>=0 && r.total<=r.universe_count && r.excluded_missing>=0 && r.excluded_missing<=r.universe_count-r.total &&
    r.rows.length===Math.max(0,Math.min(r.page_size,r.total-(r.page-1)*r.page_size)) &&
    unique(r.rows.map(x=>x.company.corp_code)) && sameSet(r.averages.map(x=>x.key),metrics) &&
    r.averages.every(x=>x.count>=0&&x.count<=r.total&&(x.value===null)===(x.count===0)) &&
    (r.medians===undefined || (Array.isArray(r.medians) && sameSet(r.medians.map(x=>x.key),metrics) && r.medians.every(x=>x.count>=0&&x.count<=r.total&&(x.value===null)===(x.count===0)))) &&
    r.rows.every(row=>row.company.currency===a.currency && (a.fs_div===null||row.company.fs_div===a.fs_div) &&
      sameSet(row.values.map(slot),keys.map(k=>`${k}:${a.period}`)) &&
      row.values.every(v=>v.unit===(metrics.includes(v.key)?'%':row.company.currency)) &&
      sameSet(row.series.map(s=>s.key),['revenue','operating_income']) &&
      row.series.every(s=>seriesOK(s)&&s.points.every(v=>v.unit===row.company.currency)&&s.corp_code===row.company.corp_code&&
        eq(s.points.find(v=>v.period===a.period),row.values.find(v=>v.key===s.key))));
};
const compareOK = (r: CompareResult) => {
  const base=r.companies[0].company, codes=r.companies.map(d=>d.company.corp_code);
  const value=(code: string,k: Key)=>{const d=r.companies.find(x=>x.company.corp_code===code)!;return [...d.accounts,...d.metrics].find(v=>v.key===k&&v.period===r.period)!;};
  return hasUnitWarning(r) && unique(codes) && r.companies.every(d=>detailOK(d)&&d.company.currency===base.currency&&d.company.fs_div===base.fs_div&&d.company.bsns_year===base.bsns_year&&d.company.reprt_code===base.reprt_code) &&
    sameSet(r.differences.map(x=>`${x.target_corp_code}:${x.key}`),codes.slice(1).flatMap(c=>keys.map(k=>`${c}:${k}`))) &&
    r.differences.every(x=>x.base_corp_code===codes[0]&&x.period===r.period&&x.unit===(metrics.includes(x.key)?'pp':base.currency)&&
      (x.delta===null)===(value(codes[0],x.key).value===null||value(x.target_corp_code,x.key).value===null));
};
const analysisOK = (r: AnalysisResult) => r.mode==='unavailable'?r.sections.length===0:hasUnitWarning(r);
const agentOK = (r: AgentResponse) => {
  const fields=['search','detail','comparison','analysis'] as const;
  const present=fields.filter(k=>r[k]!==null);
  if(r.status==='NEED_CLARIFICATION'||r.status==='UNSUPPORTED') return present.length===0&&(r.intent==='UNSUPPORTED')===(r.status==='UNSUPPORTED');
  const ctx=r.context;
  if(r.search){const a=r.search.applied;
    if(ctx.last_period!==undefined&&ctx.last_period!==a.period)return false;
    if(ctx.last_search!==undefined){const c=ctx.last_search;
      if(c.query!==a.query||c.currency!==a.currency||c.fs_div!==a.fs_div||!eq(c.filters,a.filters)||!eq(c.trends,a.trends)||!eq(c.sort,a.sort))return false;
    }
  }else{
    if(ctx.last_search!==undefined)return false;
    if(ctx.last_period!==undefined&&((r.comparison&&ctx.last_period!==r.comparison.period)||(r.analysis&&ctx.last_period!==r.analysis.period)))return false;
  }
  const primary={SEARCH:'search',DETAIL:'detail',COMPARE:'comparison',ANALYZE:'analysis',UNSUPPORTED:null}[r.intent];
  if(!primary||!present.some(k=>k===primary)||present.some(k=>!(primary==='analysis'?['analysis','detail','comparison']:[primary,'analysis']).includes(k))||(r.detail&&r.comparison))return false;
  if((r.search&&!searchOK(r.search))||(r.detail&&!detailOK(r.detail))||(r.comparison&&!compareOK(r.comparison))||(r.analysis&&!analysisOK(r.analysis)))return false;
  if((r.search||r.detail||r.comparison||(r.analysis&&r.analysis.mode!=='unavailable'))&&!hasUnitWarning(r))return false;
  if(r.analysis){const a=r.analysis;
    if(r.detail&&!eq(a.corp_codes,[r.detail.company.corp_code]))return false;
    if(r.comparison&&(!eq(a.corp_codes,r.comparison.companies.map(d=>d.company.corp_code))||a.period!==r.comparison.period))return false;
    if(r.search&&(a.period!==r.search.applied.period||!a.corp_codes.every(c=>r.search!.rows.slice(0,5).some(x=>x.company.corp_code===c))))return false;
  }return true;
};
// 구조 검증을 통과한 값에만 호출. 프론트는 원본 Evidence나 내부 Decimal 계산까지 검증할 수 없다.
export function validateSemantics(model: string,data: unknown): boolean {
  try { switch(model){
    case 'DetailResult':return detailOK(data as DetailResult);
    case 'SearchResult':return searchOK(data as SearchResult);
    case 'CompareResult':return compareOK(data as CompareResult);
    case 'AgentResponse':return agentOK(data as AgentResponse);
    case 'AnalysisResult':return analysisOK(data as AnalysisResult);
    case 'SearchRequest':case 'AppliedSearch':return unique(((data as SearchRequest).trends??[]).map(t=>t.key));
    case 'Series':return seriesOK(data as Series);
    default:return true;
  }}catch{return false;}
}
export type Contract = {components:{schemas:Record<string,unknown>}};
export type Compile = (schema: object)=>(data: unknown)=>boolean;
export function createValidator(contract: Contract,compile: Compile){
  const cache=new Map<string,(data:unknown)=>boolean>();
  return (model:string,data:unknown):boolean=>{
    if(!Object.hasOwn(contract.components.schemas,model))return false;
    let check=cache.get(model);
    if(!check){check=compile({$schema:'https://json-schema.org/draft/2020-12/schema',components:contract.components,$ref:`#/components/schemas/${model}`});cache.set(model,check);}
    return check(data)&&validateSemantics(model,data);
  };
}
