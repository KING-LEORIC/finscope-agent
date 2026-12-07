/// <reference types="vite/client" />
// React Router 내비게이션 링크 및 자식 라우트 슬롯 렌더링 목적
// - NavLink : 현재 활성 메뉴 강조 표시
// - Outlet : 선택된 페이지 컴포넌트 렌더링 영역
import { NavLink, Outlet } from 'react-router-dom';
// 금액 단위 미검증 안내 상수 참조 목적
// - UNVERIFIED_SCALE_NOTICE : 전 화면 상단에 동일한 원문 수치 경고 문구 표시
import { UNVERIFIED_SCALE_NOTICE } from '../utils/formatters';

/**
 * 상단 내비게이션(탐색·비교·Agent), Mock/실 API 모드 배지 및 공통 경고를 제공하는 앱 레이아웃
 */

type LayoutProps = {
  selectedCount: number;
};

/**
 * 상단 헤더 메뉴와 본문 컨테이너를 감싸는 공통 프레임 렌더링
 */
export function Layout({ selectedCount }: LayoutProps) {
  const isMock = import.meta.env.VITE_API_MODE === 'mock';

  // 활성 메뉴 여부에 따라 일관된 파란색 포인트 스타일 반환
  const navClass = ({ isActive }: { isActive: boolean }) =>
    `rounded-md px-3 py-1.5 text-sm font-medium transition-colors ${
      isActive ? 'bg-blue-600 text-white' : 'text-slate-700 hover:bg-slate-100'
    }`;

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900">
      <header className="border-b border-slate-200 bg-white">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-4 px-6 py-3">
          <div className="flex items-center gap-6">
            <span className="text-lg font-bold tracking-tight text-blue-700">FinSight AI</span>
            <nav aria-label="주 메뉴" className="flex items-center gap-2">
              <NavLink to="/" end className={navClass}>
                기업 탐색
              </NavLink>
              <NavLink to="/compare" className={navClass}>
                기업 비교{selectedCount > 0 ? ` (${selectedCount})` : ''}
              </NavLink>
              <NavLink to="/agent" className={navClass}>
                AI Agent
              </NavLink>
            </nav>
          </div>

          <div className="flex items-center gap-2 text-xs">
            <span className="rounded-full bg-amber-50 px-2.5 py-1 font-medium text-amber-800 border border-amber-200">
              {UNVERIFIED_SCALE_NOTICE}
            </span>
            {isMock && (
              <span className="rounded-full bg-indigo-50 px-2.5 py-1 font-medium text-indigo-700 border border-indigo-200">
                Mock 모드 (합성 예시 수치)
              </span>
            )}
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-7xl px-6 py-6">
        <Outlet />
      </main>
    </div>
  );
}

/**
 * 3개 핵심 메뉴와 데이터 한계·Mock 모드 고지를 모든 페이지에서 일관되게 유지하는 레이아웃 구조
 */