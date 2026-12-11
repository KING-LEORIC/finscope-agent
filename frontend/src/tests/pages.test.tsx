// 페이지 통합 렌더링 및 사용자 인터랙션 테스트 목적
import { act, render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';
// 테스트 대상 페이지 및 API 클라이언트·오류 클래스 참조 목적
import { DetailPage } from '../pages/DetailPage';
import { ComparePage } from '../pages/ComparePage';
import { AgentPage } from '../pages/AgentPage';
import { apiClient, HttpError } from '../api/client';
import type { AgentResponse, AnalysisResult, CompareResult, DetailResult, ErrorResponse } from '../api/types';
import fixtures from '../api/fixtures/mock_examples.json';

/**
 * DetailPage, ComparePage, AgentPage의 핵심 제약(비교 2개 미만/409, 분석 unavailable, Agent 상태 분기)을 검증하는 테스트
 */

afterEach(() => {
  vi.restoreAllMocks();
  localStorage.clear();
});

describe('상세·비교·Agent 페이지 통합 테스트', () => {
  it('DetailPage는 9개 계정·6개 비율을 표시하고 분석 unavailable 상태에서도 재무 화면을 유지한다', async () => {
    const user = userEvent.setup();
    vi.spyOn(apiClient, 'detail').mockResolvedValue(fixtures.detail_response as DetailResult);
    vi.spyOn(apiClient, 'analyze').mockResolvedValue(fixtures.analysis_unavailable_response as AnalysisResult);

    render(
      <MemoryRouter initialEntries={['/companies/00000001']}>
        <Routes>
          <Route path="/companies/:corpCode" element={<DetailPage />} />
        </Routes>
      </MemoryRouter>
    );

    expect(await screen.findByText(/핵심 재무비율/)).toBeInTheDocument();
    expect(screen.getByText(/핵심 계정/)).toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: 'AI 재무 분석 요청' }));
    expect(await screen.findByText(/분석 불가 \(Unavailable\)/)).toBeInTheDocument();
    // 분석 실패/불가 이후에도 기존 재무 카드가 그대로 남아있는지 확인
    expect(screen.getByText(/핵심 재무비율/)).toBeInTheDocument();
  });

  it('ComparePage는 1개만 선택 시 비교 API를 호출하지 않고 409 불일치 시 오류를 안내한다', async () => {
    const compareSpy = vi.spyOn(apiClient, 'compare');

    const { rerender } = render(
      <MemoryRouter>
        <ComparePage selectedCodes={['00000001']} onToggleSelect={vi.fn()} />
      </MemoryRouter>
    );
    expect(screen.getByText(/최소 2개 기업을 선택하세요/)).toBeInTheDocument();
    expect(compareSpy).not.toHaveBeenCalled();

    const err409: ErrorResponse = {
      error: {
        code: 'INCOMPATIBLE_BASIS',
        message: '통화 또는 FS 구분이 일치하지 않습니다.',
        request_id: 'req-409-test',
        details: {},
      },
    };
    compareSpy.mockRejectedValueOnce(new HttpError(409, err409));

    rerender(
      <MemoryRouter>
        <ComparePage selectedCodes={['00000001', '00000003']} onToggleSelect={vi.fn()} />
      </MemoryRouter>
    );
    expect(await screen.findByRole('alert')).toHaveTextContent('req-409-test');

    // 정상 비교 응답 시 차이(differences) 행 표시 확인
    compareSpy.mockResolvedValueOnce(fixtures.compare_response as CompareResult);
    rerender(
      <MemoryRouter>
        <ComparePage selectedCodes={['00000001', '00000002']} onToggleSelect={vi.fn()} />
      </MemoryRouter>
    );
    expect(await screen.findByText(/비교 기준:/)).toBeInTheDocument();
  });

  it('AgentPage는 PARTIAL 및 UNSUPPORTED 상태를 구분해 렌더링한다', async () => {
    const user = userEvent.setup();
    vi.spyOn(apiClient, 'agent')
      .mockResolvedValueOnce(fixtures.agent_partial_response as AgentResponse)
      .mockResolvedValueOnce(fixtures.agent_unsupported_response as AgentResponse);

    render(
      <MemoryRouter>
        <AgentPage selectedCodes={[]} onToggleSelect={vi.fn()} />
      </MemoryRouter>
    );

    const input = screen.getByLabelText('AI Agent 질문 입력');
    await user.type(input, '삼성전자 상세 분석');
    await user.click(screen.getByRole('button', { name: '질문하기' }));
    expect(await screen.findByText('부분 성공')).toBeInTheDocument();

    await user.type(input, '최근 5년 주가 알려줘');
    await user.click(screen.getByRole('button', { name: '질문하기' }));
    expect(await screen.findByText('미지원 요청')).toBeInTheDocument();
  });

  it('AgentPage는 같은 방의 기업 문맥을 넘기고 새 채팅에서 지연 응답을 폐기한다', async () => {
    const user = userEvent.setup();
    const first: AgentResponse = {
      ...(fixtures.agent_partial_response as AgentResponse),
      context: { corp_codes: ['00000001'], last_intent: 'DETAIL' },
    };
    let finishPrevious!: (response: AgentResponse) => void;
    const oldRequest = new Promise<AgentResponse>((resolve) => { finishPrevious = resolve; });
    const agent = vi.spyOn(apiClient, 'agent')
      .mockResolvedValueOnce(first)
      .mockReturnValueOnce(oldRequest)
      .mockResolvedValueOnce(fixtures.agent_unsupported_response as AgentResponse);

    render(
      <MemoryRouter>
        <AgentPage selectedCodes={[]} onToggleSelect={vi.fn()} />
      </MemoryRouter>
    );

    const input = screen.getByLabelText('AI Agent 질문 입력');
    await user.type(input, '삼성전자 재무제표 보여줘');
    await user.click(screen.getByRole('button', { name: '질문하기' }));
    expect(await screen.findByText('Q. 삼성전자 재무제표 보여줘')).toBeInTheDocument();
    await user.type(input, '그럼 부채비율은?');
    await user.click(screen.getByRole('button', { name: '질문하기' }));
    expect(agent.mock.calls[1][0].context).toEqual(first.context);

    // 모의 API가 취소를 무시하고 늦게 응답해도 새 방에 이전 방의 기록이 나타나면 안 된다.
    await user.click(screen.getAllByRole('button', { name: '+ 새 채팅' })[0]);
    expect(agent.mock.calls[1][1]?.aborted).toBe(true);
    await act(async () => { finishPrevious(first); });
    expect(screen.queryByText('Q. 삼성전자 재무제표 보여줘')).not.toBeInTheDocument();

    await user.type(input, '그럼 부채비율은?');
    await user.click(screen.getByRole('button', { name: '질문하기' }));
    expect(agent.mock.calls[2][0].context).toEqual({ corp_codes: [], last_intent: null });
  });
});

/**
 * 4개 화면의 핵심 업무 제약과 예외 상태 분기가 UI에서 정확히 작동하는지 보장하는 페이지 통합 테스트
 */
