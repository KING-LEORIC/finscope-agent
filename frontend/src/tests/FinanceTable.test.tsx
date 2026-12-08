// React Testing Library 렌더링·사용자 클릭 시뮬레이션 목적
import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
// Link 컴포넌트 렌더링용 라우터 컨텍스트 제공 목적
import { MemoryRouter } from 'react-router-dom';
// Vitest 단언문 및 mock 함수 생성 목적
import { describe, expect, it, vi } from 'vitest';
// 테스트 대상 재무 테이블 컴포넌트
import { FinanceTable } from '../components/FinanceTable';
// 테스트 입력 픽스처 타입 및 합성 데이터 참조 목적
import type { SearchRow } from '../api/types';
import fixtures from '../api/fixtures/mock_examples.json';

/**
 * FinanceTable의 천 단위 콤마 정밀 표시, 조/억 단위 반올림, 결측 사유 및 근거 버튼 동작을 검증하는 테스트
 */

describe('FinanceTable', () => {
  it('정밀 Decimal 문자열에 천 단위 콤마를 적용해 표시하고 null/결측 사유와 근거 버튼을 렌더링한다', async () => {
    const user = userEvent.setup();
    const onInspect = vi.fn();

    const baseRow = structuredClone(fixtures.search_initial_response.rows[0]) as SearchRow;
    const revIdx = baseRow.values.findIndex((v) => v.key === 'revenue' && v.period === 'current');
    baseRow.values[revIdx].value = '333605938000000';
    const roeIdx = baseRow.values.findIndex((v) => v.key === 'roe' && v.period === 'current');
    baseRow.values[roeIdx] = {
      ...baseRow.values[roeIdx],
      value: null,
      status: 'MISSING_AMOUNT',
      evidence_ids: [],
    };

    const { rerender } = render(
      <MemoryRouter>
        <FinanceTable
          rows={[baseRow]}
          period="current"
          selectedCodes={[]}
          onToggleSelect={vi.fn()}
          onInspectEvidence={onInspect}
        />
      </MemoryRouter>
    );

    // 원문 정밀도를 손실 없이 보존한 천 단위 콤마 표기 확인
    expect(screen.getByText('333,605,938,000,000 원')).toBeInTheDocument();
    expect(screen.getByText('N/A')).toBeInTheDocument();
    expect(screen.getByText('금액 공란')).toBeInTheDocument();

    // 조 단위 선택 시 소수 2자리 HALF_UP 표기 확인
    rerender(
      <MemoryRouter>
        <FinanceTable
          rows={[baseRow]}
          period="current"
          selectedCodes={[]}
          scale="jo"
          onToggleSelect={vi.fn()}
          onInspectEvidence={onInspect}
        />
      </MemoryRouter>
    );
    expect(screen.getByText('333.61조 원')).toBeInTheDocument();

    const evidenceButtons = screen.getAllByRole('button', { name: '근거' });
    expect(evidenceButtons.length).toBeGreaterThan(0);
    await user.click(evidenceButtons[0]);
    expect(onInspect).toHaveBeenCalledTimes(1);
  });
});

/**
 * 천 단위 콤마, 조/억 단위 변환 및 결측 사유가 정밀도 손실 없이 렌더링되는지 검증하는 UI 단위 테스트
 */