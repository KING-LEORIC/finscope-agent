// Vitest 단위 테스트 함수 및 단언문 참조 목적
// - describe, expect, it : API 클라이언트 시나리오별 검증 블록 구성
import { describe, expect, it } from 'vitest';
// 테스트 대상 클라이언트·예외 클래스 참조 목적
// - ContractError, HttpError, createClient : HTTP/계약 오류 및 정상 응답 검증
import { ContractError, HttpError, createClient } from '../api/client';
// 런타임 스키마·의미 검증기 참조 목적
// - validate : 정상 응답 통과 및 변이(negative) 데이터 차단 확인
import { validate } from '../api/validator';
// 46개 시나리오 Mock fetcher 생성기 참조 목적
// - mockFetch : 네트워크 없이 상태별(200/404/409/422/500/503) 응답 재현
import { mockFetch } from '../api/mock';
// Mock 응답 픽스처 원본 참조 목적
// - fixtures : 변이 테스트용 정상 응답 복제 원본
import fixtures from '../api/fixtures/mock_examples.json';

/**
 * 7개 API 엔드포인트 정상 응답, HTTP 오류(4xx/5xx), 요청 취소, ID 불일치 및 계약 변이를 검증하는 테스트 스위트
 */

describe('API 클라이언트 및 계약 검증', () => {
  it.each(['any_decrease', 'no_decrease'])('Agent의 감소 횟수 조건 %s를 받아들인다', (direction) => {
    const trend = { key: 'operating_income', direction };
    const response = structuredClone(fixtures.agent_response);
    response.search.applied.trends = [trend];
    expect(validate('SearchRequest', { trends: [trend] })).toBe(true);
    expect(validate('AgentResponse', response)).toBe(true);
  });

  it('7개 엔드포인트의 정상 200 응답과 초기 목록({})을 통과시킨다', async () => {
    const client = createClient(validate, '', mockFetch());

    const health = await client.health();
    expect(health.status).toBe('ready');

    const initial = await client.search({});
    expect(initial.applied.currency).toBe('KRW');
    expect(initial.rows.length).toBeGreaterThan(0);

    const detail = await client.detail('00000001');
    expect(detail.company.corp_code).toBe('00000001');

    const evidence = await client.evidence('mock-00000001-operating_income-current');
    expect(evidence.evidence_id).toBe('mock-00000001-operating_income-current');

    const compare = await client.compare({ corp_codes: ['00000001', '00000002'], period: 'current' });
    expect(compare.companies).toHaveLength(2);

    const analyze = await client.analyze({ corp_codes: ['00000001'], period: 'current', question: '영업이익 추세 분석' });
    expect(analyze.corp_codes).toEqual(['00000001']);

    const agent = await client.agent({ question: '영업이익률 10% 이상 기업 찾아줘' });
    expect(agent.status).toBe('OK');
  });

  it('422/404/409/503/500 HTTP 오류 시 ErrorResponse를 포함한 HttpError를 발생시킨다', async () => {
    const cases: Array<{ path: string; scenario: string; status: number; call: (c: ReturnType<typeof createClient>) => Promise<unknown> }> = [
      { path: '/api/v1/companies/search', scenario: 'search_422', status: 422, call: (c) => c.search({}) },
      { path: '/api/v1/companies/{corp_code}', scenario: 'detail_404', status: 404, call: (c) => c.detail('99999999') },
      { path: '/api/v1/compare', scenario: 'compare_409', status: 409, call: (c) => c.compare({ corp_codes: ['00000001', '00000002'] }) },
      { path: '/health', scenario: 'health_503', status: 503, call: (c) => c.health() },
      { path: '/api/v1/agent/query', scenario: 'agent_500', status: 500, call: (c) => c.agent({ question: '테스트' }) },
    ];

    for (const tc of cases) {
      const client = createClient(validate, '', mockFetch({ [tc.path]: tc.scenario }));
      await expect(tc.call(client)).rejects.toMatchObject({
        name: 'Error',
        status: tc.status,
      });
      try {
        await tc.call(client);
      } catch (e) {
        expect(e).toBeInstanceOf(HttpError);
        expect((e as HttpError).body?.error.request_id).toBeTruthy();
      }
    }
  });

  it('AbortController로 취소된 요청은 AbortError를 그대로 전파한다', async () => {
    const client = createClient(validate, '', mockFetch());
    const controller = new AbortController();
    controller.abort();

    await expect(client.search({}, controller.signal)).rejects.toMatchObject({ name: 'AbortError' });
  });

  it('요청한 기업코드·근거 ID와 응답 대상이 다르면 ContractError를 발생시킨다', async () => {
    // URL의 기업코드(00000002)와 다른 기업코드(00000001) 응답을 반환해 stale 혼입 방어 검증
    const wrongDetailFetch: typeof fetch = async () =>
      new Response(JSON.stringify(fixtures.detail_response), {
        status: 200,
        headers: { 'Content-Type': 'application/json' },
      });
    const client = createClient(validate, '', wrongDetailFetch);

    await expect(client.detail('00000002')).rejects.toBeInstanceOf(ContractError);
  });

  it('비정상 JSON 또는 계약 변이(개행·지수표기·unavailable 섹션·Agent 주 패널 누락)를 거부한다', async () => {
    const badJsonFetch: typeof fetch = async () => new Response('not-json', { status: 200 });
    const badClient = createClient(validate, '', badJsonFetch);
    await expect(badClient.health()).rejects.toBeInstanceOf(ContractError);

    // 1) corp_code 개행 포함 변이 거부
    const mutatedHealth = structuredClone(fixtures.detail_response);
    mutatedHealth.company.corp_code = '00000001\n';
    expect(validate('DetailResult', mutatedHealth)).toBe(false);

    // 2) DecimalString 지수 표기(1e5) 변이 거부
    const mutatedDecimal = structuredClone(fixtures.detail_response);
    mutatedDecimal.accounts[0].value = '1e5';
    expect(validate('DetailResult', mutatedDecimal)).toBe(false);

    // 3) unavailable 모드에서 sections 비어있지 않은 변이 거부
    const mutatedUnavailable = structuredClone(fixtures.analysis_unavailable_response) as Record<string, unknown>;
    mutatedUnavailable.sections = [{ title: '금지', text: '금지', evidence_ids: [] }];
    expect(validate('AnalysisResult', mutatedUnavailable)).toBe(false);

    // 4) Agent OK 상태에서 주 패널(search) null 변이 거부
    const mutatedAgent = structuredClone(fixtures.agent_response) as Record<string, unknown>;
    mutatedAgent.search = null;
    expect(validate('AgentResponse', mutatedAgent)).toBe(false);
  });
});

/**
 * 실제 백엔드 없이도 Mock 및 변이 픽스처만으로 API 클라이언트 계약 안정성을 상시 검증하는 단위 테스트
 */
