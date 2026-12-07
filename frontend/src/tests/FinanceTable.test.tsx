// React Testing Library 렌더링·사용자 클릭 시뮬레이션 목적
// - render, screen : 테이블 셀 텍스트 및 근거 버튼 렌더링 검증
// - userEvent : 근거 버튼 클릭 이벤트 발생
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
 * FinanceTable의 Decimal 문자열 정밀도 유지, null/결측 N/A 및 사유 표기, 근거 버튼 동작을 검증하는 테스트
 */

describe('FinanceTable', () => {
  it('정밀 Decimal 문자열을 변환 없이 표시하고 null/결측 사유와 근거 버튼을 렌더링한다', async () => {
    const user = userEvent.setup();
    const onInspect = vi.fn();

    // 정상 행 1건과 결측(MISSING_AMOUNT) 값 1건을 포함한 테스트 행 구성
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

    render(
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

    // JS number 반올림이나 지수 표기 없이 원문 문자열 그대로 표시되는지 확인
    expect(screen.getByText('333605938000000 KRW')).toBeInTheDocument();
    // 결측값은 N/A와 함께 한글 사유가 표시되는지 확인
    expect(screen.getByText('N/A')).toBeInTheDocument();
    expect(screen.getByText('금액 공란')).toBeInTheDocument();

    // 근거 버튼 클릭 시 evidence_ids 콜백이 호출되는지 확인
    const evidenceButtons = screen.getAllByRole('button', { name: '근거' });
    expect(evidenceButtons.length).toBeGreaterThan(0);
    await user.click(evidenceButtons[0]);
    expect(onInspect).toHaveBeenCalledTimes(1);
  });
});

/**
 * 표 렌더링 계층에서 수치 정밀도 손실과 결측 사유 누락을 방지하는 UI 단위 테스트
 */