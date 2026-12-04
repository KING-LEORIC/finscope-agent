// 참조 코드: 실제 앱의 frontend/src/api/client.ts에 적용. wire 타입은 ../types.ts.
import type { HealthResult, SearchRequest, SearchResult, DetailResult, Evidence, CompareRequest, CompareResult, AnalyzeRequest, AnalysisResult, AgentRequest, AgentResponse, ErrorResponse, Value, Key, Period, Series } from '../types';
export class HttpError extends Error {
  constructor(public status: number, public body: ErrorResponse | null) {
    super(body?.error.message ?? `HTTP ${status}`);
  }
}
export class ContractError extends Error {}
// validator.ts의 createValidator를 주입한다. 타입 단언만 사용하지 않는다.
export type Validate = (model: string, data: unknown) => boolean;
export function createClient(validate: Validate, base = '', fetcher: typeof fetch = fetch) {
  async function request<T>(path: string, model: string, body?: unknown, signal?: AbortSignal): Promise<T> {
    const res = await fetcher(base + path, { method: body === undefined ? 'GET' : 'POST', signal,
      headers: body === undefined ? {} : { 'Content-Type': 'application/json' },
      ...(body === undefined ? {} : { body: JSON.stringify(body) }) });
    let data: unknown;
    try { data = await res.json(); } catch (e) {
      if (signal?.aborted || (e instanceof Error && e.name === 'AbortError')) throw e;
      if (!res.ok) throw new HttpError(res.status, null);
      throw new ContractError('JSON 응답이 아닙니다.');
    }
    if (!res.ok) throw new HttpError(res.status, validate('ErrorResponse', data) ? data as ErrorResponse : null);
    if (res.status !== 200 || !validate(model, data)) throw new ContractError(`${model} 응답 계약 불일치`);
    // 구조 및 업무 의미 검증 이후 경로/요청과 응답의 동일성도 확인한다.
    if (model === 'DetailResult' && (data as DetailResult).company.corp_code !== decodeURIComponent(path.split('/').pop()!)) throw new ContractError('기업코드 불일치');
    if (model === 'Evidence' && (data as Evidence).evidence_id !== decodeURIComponent(path.split('/').pop()!)) throw new ContractError('근거 ID 불일치');
    if (model === 'CompareResult' && JSON.stringify((data as CompareResult).companies.map(d=>d.company.corp_code)) !== JSON.stringify((body as CompareRequest).corp_codes)) throw new ContractError('비교 대상 불일치');
    if (model === 'AnalysisResult' && JSON.stringify((data as AnalysisResult).corp_codes) !== JSON.stringify((body as AnalyzeRequest).corp_codes)) throw new ContractError('분석 대상 불일치');
    return data as T;
  }
  return {
    health: (signal?: AbortSignal) => request<HealthResult>('/health', 'HealthResult', undefined, signal),
    search: (body: SearchRequest, signal?: AbortSignal) => request<SearchResult>('/api/v1/companies/search', 'SearchResult', body, signal),
    detail: (code: string, signal?: AbortSignal) => request<DetailResult>(`/api/v1/companies/${encodeURIComponent(code)}`, 'DetailResult', undefined, signal),
    evidence: (id: string, signal?: AbortSignal) => request<Evidence>(`/api/v1/evidence/${encodeURIComponent(id)}`, 'Evidence', undefined, signal),
    compare: (body: CompareRequest, signal?: AbortSignal) => request<CompareResult>('/api/v1/compare', 'CompareResult', body, signal),
    analyze: (body: AnalyzeRequest, signal?: AbortSignal) => request<AnalysisResult>('/api/v1/analyze', 'AnalysisResult', body, signal),
    agent: (body: AgentRequest, signal?: AbortSignal) => request<AgentResponse>('/api/v1/agent/query', 'AgentResponse', body, signal),
  };
}
export const periodNames: Record<Period, string> = { current: '당기', previous: '전기', two_back: '전전기' };
export const findValue = (values: Value[], key: Key, period: Period) => values.find(v => v.key === key && v.period === period);
export const displayValue = (v: Value | undefined): string => !v || v.status !== 'OK' || v.value === null ? 'N/A' : `${v.value}${v.unit === '%' ? '%' : ' ' + v.unit}`;
export function chartPoints(series: Series) {
  return series.points.map(v => { const n = v.status === 'OK' && v.value !== null ? Number(v.value) : NaN;
    return { period: v.period, label: v.period_label ?? periodNames[v.period], y: Number.isFinite(n) ? n : null, original: v }; });
}
export const pageState = (r: SearchResult) => r.total === 0 ? 'empty' : r.rows.length === 0 ? 'out_of_range' : 'success';
export function agentPanels(r: AgentResponse) {
  if (r.status === 'NEED_CLARIFICATION' || r.status === 'UNSUPPORTED') return [];
  return (['search', 'detail', 'comparison', 'analysis'] as const).filter(key => r[key] !== null);
}
