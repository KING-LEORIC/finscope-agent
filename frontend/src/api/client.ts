/// <reference types="vite/client" />
// 7개 API 요청·응답 모델과 공통 오류 타입 참조 목적
// - HealthResult, SearchRequest 등 : 엔드포인트별 입출력 정적 타입 보장
import type {
  AgentRequest,
  AgentResponse,
  AnalysisResult,
  AnalyzeRequest,
  CompareRequest,
  CompareResult,
  DetailResult,
  ErrorResponse,
  Evidence,
  HealthResult,
  Key,
  Period,
  SearchRequest,
  SearchResult,
  Series,
  Value,
} from './types';
// 런타임 스키마·의미 검증기 주입 목적
// - validate : 서버 또는 Mock 응답이 계약과 일치하는지 실행 시점에 검증
import { validate } from './validator';
// 개발 모드 Mock 전환 지원 목적
// - mockFetch : VITE_API_MODE=mock 환경에서 네트워크 없이 픽스처 응답 반환
import { mockFetch } from './mock';

/**
 * 7개 API 호출, HTTP/계약 오류 변환, 요청-응답 동일성 검증 및 UI 데이터 추출 헬퍼를 제공하는 API 클라이언트
 */

/**
 * 서버가 반환한 4xx/5xx HTTP 오류 및 공통 ErrorResponse 본문을 전달하는 예외 클래스
 */
export class HttpError extends Error {
  constructor(public status: number, public body: ErrorResponse | null) {
    super(body?.error.message ?? `HTTP ${status}`);
  }
}

/**
 * 응답 형식이 JSON이 아니거나 OpenAPI 스키마·의미 규칙·요청 대상과 불일치할 때 발생하는 예외 클래스
 */
export class ContractError extends Error {}

export type Validate = (model: string, data: unknown) => boolean;

/**
 * 검증기·기본 경로·fetcher를 주입받아 7개 API 메서드를 생성하는 클라이언트 팩토리
 */
export function createClient(validateFn: Validate, base = '', fetcher: typeof fetch = fetch) {
  /**
   * 공통 HTTP 요청 전송, JSON 파싱, 계약 검증 및 요청-응답 ID 교차 확인 수행
   */
  async function request<T>(path: string, model: string, body?: unknown, signal?: AbortSignal): Promise<T> {
    const res = await fetcher(base + path, {
      method: body === undefined ? 'GET' : 'POST',
      signal,
      headers: body === undefined ? {} : { 'Content-Type': 'application/json' },
      ...(body === undefined ? {} : { body: JSON.stringify(body) }),
    });

    let data: unknown;
    try {
      data = await res.json();
    } catch (e) {
      // AbortController 취소에 의한 중단은 오류가 아닌 정상 취소 흐름으로 그대로 전파
      if (signal?.aborted || (e instanceof Error && e.name === 'AbortError')) throw e;
      if (!res.ok) throw new HttpError(res.status, null);
      throw new ContractError('JSON 응답이 아닙니다.');
    }

    if (!res.ok) {
      throw new HttpError(res.status, validateFn('ErrorResponse', data) ? (data as ErrorResponse) : null);
    }
    if (res.status !== 200 || !validateFn(model, data)) {
      throw new ContractError(`${model} 응답 계약 불일치`);
    }

    // 이전 요청 응답 혼입(stale response)이나 잘못된 대상 반환을 차단하기 위한 교차 확인
    if (model === 'DetailResult' && (data as DetailResult).company.corp_code !== decodeURIComponent(path.split('/').pop()!)) {
      throw new ContractError('기업코드 불일치');
    }
    if (model === 'Evidence' && (data as Evidence).evidence_id !== decodeURIComponent(path.split('/').pop()!)) {
      throw new ContractError('근거 ID 불일치');
    }
    if (
      model === 'CompareResult' &&
      JSON.stringify((data as CompareResult).companies.map((d) => d.company.corp_code)) !==
        JSON.stringify((body as CompareRequest).corp_codes)
    ) {
      throw new ContractError('비교 대상 불일치');
    }
    if (
      model === 'AnalysisResult' &&
      JSON.stringify((data as AnalysisResult).corp_codes) !== JSON.stringify((body as AnalyzeRequest).corp_codes)
    ) {
      throw new ContractError('분석 대상 불일치');
    }
    return data as T;
  }

  return {
    health: (signal?: AbortSignal) => request<HealthResult>('/health', 'HealthResult', undefined, signal),
    search: (body: SearchRequest, signal?: AbortSignal) =>
      request<SearchResult>('/api/v1/companies/search', 'SearchResult', body, signal),
    detail: (code: string, signal?: AbortSignal) =>
      request<DetailResult>(`/api/v1/companies/${encodeURIComponent(code)}`, 'DetailResult', undefined, signal),
    evidence: (id: string, signal?: AbortSignal) =>
      request<Evidence>(`/api/v1/evidence/${encodeURIComponent(id)}`, 'Evidence', undefined, signal),
    compare: (body: CompareRequest, signal?: AbortSignal) =>
      request<CompareResult>('/api/v1/compare', 'CompareResult', body, signal),
    analyze: (body: AnalyzeRequest, signal?: AbortSignal) =>
      request<AnalysisResult>('/api/v1/analyze', 'AnalysisResult', body, signal),
    agent: (body: AgentRequest, signal?: AbortSignal) =>
      request<AgentResponse>('/api/v1/agent/query', 'AgentResponse', body, signal),
  };
}

// 기간 슬롯 영문 키의 한글 기본 라벨 매핑
export const periodNames: Record<Period, string> = { current: '당기', previous: '전기', two_back: '전전기' };

/**
 * 계정·지표 배열에서 특정 키와 기간 슬롯에 해당하는 Value 추출
 */
export const findValue = (values: Value[], key: Key, period: Period) =>
  values.find((v) => v.key === key && v.period === period);

/**
 * 서버 Decimal 문자열 정밀도를 훼손하지 않고 화면 표시 문자열 생성(비정상/결측 시 N/A 반환)
 */
export const displayValue = (v: Value | undefined): string =>
  !v || v.status !== 'OK' || v.value === null ? 'N/A' : `${v.value}${v.unit === '%' ? '%' : ' ' + v.unit}`;

/**
 * Recharts 그래프 좌표 렌더링 전용으로만 유한 JS number 변환 수행(툴팁·근거용 원문 Value 보존)
 */
export function chartPoints(series: Series) {
  return series.points.map((v) => {
    const n = v.status === 'OK' && v.value !== null ? Number(v.value) : NaN;
    return { period: v.period, label: v.period_label ?? periodNames[v.period], y: Number.isFinite(n) ? n : null, original: v };
  });
}

/**
 * 검색 결과 0건(empty)과 페이지 범위 초과(out_of_range) 상태 구분
 */
export const pageState = (r: SearchResult) => (r.total === 0 ? 'empty' : r.rows.length === 0 ? 'out_of_range' : 'success');

/**
 * Agent 응답에서 실제 렌더링할 결과 패널 목록 추출(재질문/미지원 시 빈 배열 반환)
 */
export function agentPanels(r: AgentResponse) {
  if (r.status === 'NEED_CLARIFICATION' || r.status === 'UNSUPPORTED') return [];
  return (['search', 'detail', 'comparison', 'analysis'] as const).filter((key) => r[key] !== null);
}

// VITE_API_MODE 환경 변수에 따라 Mock 또는 실제 fetch 자동 선택
const fetcher = import.meta.env.VITE_API_MODE === 'mock' ? mockFetch() : fetch;

/**
 * 컴포넌트와 훅에서 바로 import해 사용하는 기본 API 클라이언트 인스턴스
 */
export const apiClient = createClient(validate, '', fetcher);

/**
 * 의존성 주입 가능한 createClient 구조로 단위 테스트·Mock·실서버 환경 전환을 깔끔하게 분리한 설계
 */