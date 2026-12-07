// React 노드 children 타입 정의 목적
// - ReactNode : 성공 상태일 때 감싸서 렌더링할 본문 타입 지정
import type { ReactNode } from 'react';

/**
 * loading, empty, out_of_range, error, success 화면 상태를 일관된 접근성 속성과 함께 렌더링하는 공통 래퍼
 */

export type RequestViewKind = 'idle' | 'loading' | 'success' | 'empty' | 'out_of_range' | 'error';

type RequestStateProps = {
  kind: RequestViewKind;
  errorMessage?: string;
  emptyMessage?: string;
  outOfRangeMessage?: string;
  onRetry?: () => void;
  onResetPage?: () => void;
  children?: ReactNode;
};

/**
 * 요청 상태에 따라 로딩·빈 결과·페이지 초과·오류·재시도 UI를 분기 표시
 */
export function RequestState({
  kind,
  errorMessage,
  emptyMessage = '조건에 맞는 결과가 없습니다.',
  outOfRangeMessage = '요청한 페이지 범위를 벗어났습니다.',
  onRetry,
  onResetPage,
  children,
}: RequestStateProps) {
  // 초기 대기 상태에서는 불필요한 플레이스홀더를 출력하지 않음
  if (kind === 'idle') return null;

  // 스크린 리더가 진행 상태를 인지하도록 role="status" 적용
  if (kind === 'loading') {
    return (
      <div
        role="status"
        aria-live="polite"
        className="rounded-lg border border-slate-200 bg-white p-8 text-center text-sm text-slate-600"
      >
        데이터를 불러오는 중입니다...
      </div>
    );
  }

  // HTTP/계약 오류 시 원인 메시지와 재시도 버튼 제공
  if (kind === 'error') {
    return (
      <div
        role="alert"
        className="flex flex-col items-center gap-3 rounded-lg border border-red-200 bg-red-50 p-6 text-center"
      >
        <p className="text-sm font-medium text-red-700">{errorMessage ?? '요청 처리 중 오류가 발생했습니다.'}</p>
        {onRetry && (
          <button
            type="button"
            onClick={onRetry}
            className="rounded-md bg-red-600 px-4 py-1.5 text-sm font-medium text-white hover:bg-red-700 focus:outline-none focus:ring-2 focus:ring-red-500"
          >
            다시 시도
          </button>
        )}
      </div>
    );
  }

  // 검색 결과 0건 상태 안내
  if (kind === 'empty') {
    return (
      <div className="rounded-lg border border-slate-200 bg-white p-8 text-center text-sm text-slate-600">
        {emptyMessage}
      </div>
    );
  }

  // 전체 건수는 있으나 요청 페이지가 범위를 넘은 경우 첫 페이지 복귀 유도
  if (kind === 'out_of_range') {
    return (
      <div className="flex flex-col items-center gap-3 rounded-lg border border-amber-200 bg-amber-50 p-6 text-center">
        <p className="text-sm text-amber-800">{outOfRangeMessage}</p>
        {onResetPage && (
          <button
            type="button"
            onClick={onResetPage}
            className="rounded-md bg-amber-600 px-4 py-1.5 text-sm font-medium text-white hover:bg-amber-700 focus:outline-none focus:ring-2 focus:ring-amber-500"
          >
            첫 페이지로 이동
          </button>
        )}
      </div>
    );
  }

  return <>{children}</>;
}

/**
 * 4개 화면이 동일한 상태 분기·재시도·접근성(aria-live) 규칙을 공유하도록 중앙화한 컴포넌트
 */