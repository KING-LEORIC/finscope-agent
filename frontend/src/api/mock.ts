// Mock 응답 시나리오 및 픽스처 타입 일치 보장 목적
// - Evidence, ErrorResponse : ID 기반 근거 조회 및 오류 응답 형식 정의
import type { ErrorResponse, Evidence } from './types';
// 46개 HTTP 응답 시나리오 매니페스트 로드 목적
// - manifest : 경로·메서드·상태별 시나리오 매핑 테이블
import manifest from './fixtures/response_scenarios.json';
// 합성 응답 본문 픽스처 로드 목적
// - fixtures : 시나리오별 JSON 응답 및 근거 데이터 모음
import fixtures from './fixtures/mock_examples.json';

/**
 * 백엔드 완성 전 프론트엔드 병렬 개발 및 상태별 UI 테스트를 위한 fetch 대체 Mock 어댑터
 */

type Scenario = {
  id: string;
  method: string;
  path: string;
  path_template: string;
  http_status: number;
  mock_key: string;
  request_body: unknown;
};
type Manifest = { scenarios: Scenario[] };
type Fixtures = Record<string, unknown> & {
  evidence_by_id: Record<string, Evidence>;
  error_evidence_404: ErrorResponse;
  error_detail_422: ErrorResponse;
  error_evidence_422: ErrorResponse;
  error_404: ErrorResponse;
};

/**
 * 시나리오 매니페스트와 픽스처를 바탕으로 브라우저 fetch 인터페이스를 흉내 내는 함수 생성
 */
export function createMockFetch(
  manifestData: Manifest,
  fixturesData: Fixtures,
  selected: Record<string, string> = {}
): typeof fetch {
  return async (input, init) => {
    // jsdom(Vitest)과 Node undici 간 AbortSignal 인스턴스 불일치 방지를 위해 Request 생성 전 취소 여부 직접 확인
    if (init?.signal?.aborted || (input instanceof Request && input.signal?.aborted)) {
      throw new DOMException('Aborted', 'AbortError');
    }
    const requestInit: RequestInit | undefined = init
      ? { method: init.method, headers: init.headers, body: init.body }
      : undefined;
    const request = new Request(typeof input === 'string' ? new URL(input, 'http://localhost') : input, requestInit);

    const url = new URL(request.url);
    const path = url.pathname;
    const method = request.method;
    const response = (status: number, body: unknown) =>
      new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } });

    const candidates = manifestData.scenarios.filter(
      (s) =>
        s.method === method &&
        (s.path_template === path ||
          (/^\/api\/v1\/(companies|evidence)\/[^/]+$/.test(path) &&
            s.path_template ===
              path.replace(/[^/]+$/, s.path_template.endsWith('{corp_code}') ? '{corp_code}' : '{evidence_id}')))
    );

    // 테스트나 개발 화면에서 특정 오류/예외 시나리오를 강제 지정한 경우 우선 반환
    const chosen = candidates.find((s) => s.id === selected[s.path_template]);
    if (chosen) return response(chosen.http_status, fixturesData[chosen.mock_key]);

    // 근거 단건 조회 시 ID 형식(422)과 등록 여부(200/404)를 순차 판별
    if (method === 'GET' && path.startsWith('/api/v1/evidence/')) {
      const id = decodeURIComponent(path.split('/').pop()!);
      if (!/^[A-Za-z0-9_-]{1,128}(?![\s\S])/.test(id)) return response(422, fixturesData.error_evidence_422);
      return Object.hasOwn(fixturesData.evidence_by_id, id)
        ? response(200, fixturesData.evidence_by_id[id])
        : response(404, fixturesData.error_evidence_404);
    }

    // 초기 진입({}) 또는 기본 조건 검색 요청 시 초기 목록 전용 픽스처(search_initial_200) 분기 처리
    if (method === 'POST' && path === '/api/v1/companies/search') {
      let body: Record<string, unknown>;
      try {
        body = await request.json();
      } catch {
        return response(422, fixturesData.error_search_422);
      }
      if (!body || typeof body !== 'object' || Array.isArray(body)) {
        return response(422, fixturesData.error_search_422);
      }
      const initial = (fixturesData.search_initial_response as { applied: Record<string, unknown> }).applied;
      const equal = (a: unknown, b: unknown): boolean => {
        if (a === b) return true;
        if (!a || !b || typeof a !== 'object' || typeof b !== 'object' || Array.isArray(a) !== Array.isArray(b)) {
          return false;
        }
        const x = a as Record<string, unknown>;
        const y = b as Record<string, unknown>;
        return Object.keys(x).length === Object.keys(y).length && Object.keys(x).every((k) => Object.hasOwn(y, k) && equal(x[k], y[k]));
      };
      if (Object.entries(body).every(([k, v]) => Object.hasOwn(initial, k) && equal(v, initial[k]))) {
        return response(200, fixturesData.search_initial_response);
      }
    }

    const normal = candidates.find((s) => s.http_status === 200 && s.path === path);
    if (normal) return response(200, fixturesData[normal.mock_key]);

    // 기업 상세 조회 시 8자리 코드 형식(422) 및 픽스처 내 기업 존재 여부(200/404) 판별
    if (method === 'GET' && path.startsWith('/api/v1/companies/')) {
      const code = decodeURIComponent(path.split('/').pop()!);
      if (!/^[0-9]{8}(?![\s\S])/.test(code)) return response(422, fixturesData.error_detail_422);
      const compare = fixturesData.compare_response as { companies: Array<{ company: { corp_code: string } }> };
      const missing = fixturesData.detail_missing_response as { company: { corp_code: string } };
      const d = [...compare.companies, missing].find((x) => x.company.corp_code === code);
      return d ? response(200, d) : response(404, fixturesData.error_404);
    }

    // 계약 외 미등록 경로 접근 차단
    return response(404, { message: 'Mock route not found' });
  };
}

/**
 * 번들된 시나리오와 픽스처를 기본 주입한 즉시 사용 가능한 Mock fetch 생성기
 */
export const mockFetch = (selected: Record<string, string> = {}) =>
  createMockFetch(manifest as Manifest, fixtures as Fixtures, selected);

/**
 * 실제 fetch와 동일한 시그니처를 유지해 client.ts 코드 변경 없이 Mock/실서버 전환이 가능하도록 한 설계
 */