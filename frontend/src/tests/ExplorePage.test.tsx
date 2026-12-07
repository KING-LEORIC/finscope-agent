// StrictMode 동시성 테스트 및 Testing Library 유틸 참조 목적
import { StrictMode } from 'react';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
// Vitest 테스트·스파이·정리 훅 참조 목적
import { afterEach, describe, expect, it, vi } from 'vitest';
// 테스트 대상 탐색 페이지 및 API 클라이언트/오류 클래스 참조 목적
import { ExplorePage } from '../pages/ExplorePage';
import { apiClient, HttpError } from '../api/client';
import type { ErrorResponse, SearchResult } from '../api/types';
import fixtures from '../api/fixtures/mock_examples.json';

/**
 * ExplorePage의 최초 진입 자동 POST {}, 빈 목록, 503 재시도 및 StrictMode stale 응답 방어를 검증하는 테스트
 */

afterEach(() => {
  vi.restoreAllMocks();
});

describe('ExplorePage', () => {
  it('최초 진입 시 자동으로 POST {}를 호출해 목록·건수·평균 표본 수를 표시한다', async () => {
    const searchSpy = vi
      .spyOn(apiClient, 'search')
      .mockResolvedValue(fixtures.search_initial_response as SearchResult);

    render(
      <MemoryRouter>
        <ExplorePage selectedCodes={[]} onToggleSelect={vi.fn()} />
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(searchSpy).toHaveBeenCalledWith({}, expect.any(AbortSignal));
    });
    expect(await screen.findByText(/검색 결과/)).toBeInTheDocument();
    expect(screen.getAllByText(/유효 표본/).length).toBe(6);
  });

  it('0건 응답 시 빈 목록 안내를 표시한다', async () => {
    vi.spyOn(apiClient, 'search').mockResolvedValue(fixtures.search_empty_response as SearchResult);

    render(
      <MemoryRouter>
        <ExplorePage selectedCodes={[]} onToggleSelect={vi.fn()} />
      </MemoryRouter>
    );

    expect(await screen.findByText(/조건에 해당하는 기업이 없습니다/)).toBeInTheDocument();
  });

  it('503 오류 시 request_id와 재시도 버튼을 표시하고 재시도 클릭으로 복구한다', async () => {
    const user = userEvent.setup();
    const errBody: ErrorResponse = {
      error: {
        code: 'DATA_NOT_READY',
        message: '데이터 준비 중',
        request_id: 'req-503-test',
        details: {},
      },
    };
    const searchSpy = vi
      .spyOn(apiClient, 'search')
      .mockRejectedValueOnce(new HttpError(503, errBody))
      .mockResolvedValueOnce(fixtures.search_initial_response as SearchResult);

    render(
      <MemoryRouter>
        <ExplorePage selectedCodes={[]} onToggleSelect={vi.fn()} />
      </MemoryRouter>
    );

    const alert = await screen.findByRole('alert');
    expect(alert).toHaveTextContent('req-503-test');

    await user.click(screen.getByRole('button', { name: '다시 시도' }));
    expect(await screen.findByText(/검색 결과/)).toBeInTheDocument();
    expect(searchSpy).toHaveBeenCalledTimes(2);
  });

  it('StrictMode 중복 마운트 시 취소된 이전 요청 응답은 무시하고 최신 응답만 반영한다', async () => {
    let callCount = 0;
    vi.spyOn(apiClient, 'search').mockImplementation(async (_req, signal) => {
      callCount += 1;
      const myCall = callCount;
      // 첫 번째(취소될) 요청은 늦게 도착하도록 지연해 stale 응답 역전 상황 재현
      await new Promise((r) => setTimeout(r, myCall === 1 ? 40 : 5));
      if (signal?.aborted) {
        throw new DOMException('Aborted', 'AbortError');
      }
      return fixtures.search_initial_response as SearchResult;
    });

    render(
      <StrictMode>
        <MemoryRouter>
          <ExplorePage selectedCodes={[]} onToggleSelect={vi.fn()} />
        </MemoryRouter>
      </StrictMode>
    );

    expect(await screen.findByText(/검색 결과/)).toBeInTheDocument();
    expect(callCount).toBe(2);
  });
});

/**
 * 초기 자동 조회, 오류 복구 및 StrictMode race condition 방어가 실제 페이지 컴포넌트에서 동작함을 보장하는 테스트
 */