// Vitest assertion에 DOM 전용 매처(toBeInTheDocument 등) 확장 목적
// - @testing-library/jest-dom/vitest : expect 확장 매처 자동 등록
import '@testing-library/jest-dom/vitest';
// 테스트 간 DOM 잔여물 격리 목적
// - cleanup : 이전 테스트에서 마운트된 React 트리를 DOM에서 제거
import { cleanup } from '@testing-library/react';
// 각 테스트 종료 시점 훅 등록 목적
// - afterEach : 개별 테스트 완료 직후 정리 함수 실행
import { afterEach } from 'vitest';

/**
 * Vitest 전체 테스트 파일 실행 전 DOM 매처·브라우저 API 모의 객체를 등록하고 테스트 간 DOM 상태를 초기화하는 설정 모듈
 */

// jsdom 환경에 없는 ResizeObserver를 모의 등록해 Recharts ResponsiveContainer 렌더링 오류 방지
if (typeof globalThis.ResizeObserver === 'undefined') {
  globalThis.ResizeObserver = class ResizeObserver {
    observe() {}
    unobserve() {}
    disconnect() {}
  };
}

// 이전 테스트의 렌더링 결과가 다음 테스트 쿼리에 간섭하는 현상 방지
afterEach(() => {
  cleanup();
});

/**
 * 테스트 격리와 차트 컴포넌트 호환성을 위해 최소한의 전역 환경만 보완한 설정 모듈
 */